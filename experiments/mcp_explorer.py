#!/usr/bin/env python3
"""Consola experimental MCP stdio. Solo SDK oficial y biblioteca estándar."""

from __future__ import annotations

import argparse
import asyncio
import importlib.metadata
import inspect
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import time
import unicodedata
import uuid
from datetime import datetime, timezone

if __package__:
    from . import response_view, response_diagnostics, session_stats
else:
    import response_view
    import response_diagnostics
    import session_stats

VERSION = "0.1.1.dev2"
DEFAULT_RESULTS = Path(__file__).resolve().parent / "results"
HELP = """info                 Versión, servidor, protocolo, capacidades e instrucciones
tools                Enumerar herramientas reales
schema NOMBRE        Esquemas de entrada y salida
resources            Enumerar recursos
read URI             Leer un recurso
call NOMBRE JSON     Invocar con un objeto JSON (sin comillas externas)
history              Llamadas, estado y latencia
last [full]          Resumen o respuesta original de la última llamada
session              Identidad y estado de sesión
stats                Métricas locales de la sesión
diagnose             Diagnóstico detallado de la última llamada
replay list          Enumerar llamadas de la sesión
replay preview N     Revisar argumentos y diagnóstico
replay N             Mostrar comando para copia manual (no ejecuta)
next / prev          Navegar por páginas locales
page N               Ir a página local N
page size N          Tamaño de página (1–100)
save                 Guardar una instantánea JSON privada
help                 Mostrar ayuda
exit                 Cerrar cliente y servidor"""


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def as_data(value):
    """Serializar modelos del SDK preservando alias del protocolo y campos extra."""
    if hasattr(value, "model_dump"):
        return value.model_dump(mode="json", by_alias=True)
    return value


def json_text(value):
    return json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False)


def console_text(value):
    # Los datos originales se conservan en JSON; la terminal no ejecuta escapes.
    return "".join(
        f"\\u{ord(char):04x}"
        if unicodedata.category(char).startswith("C") and char not in "\n\t"
        else char for char in str(value)
    )


def reject_constant(value):
    raise ValueError(f"Constante no válida en JSON: {value}")


def parse_command(line):
    parts = line.strip().split(maxsplit=1)
    if not parts:
        return "", None
    command = parts[0]
    tail = parts[1] if len(parts) == 2 else ""
    if command == "call":
        args = tail.split(maxsplit=1)
        if len(args) != 2:
            raise ValueError("Uso: call NOMBRE {\"argumento\": \"valor\"}")
        payload = json.loads(args[1], parse_constant=reject_constant)
        if not isinstance(payload, dict):
            raise ValueError("Los argumentos deben ser un objeto JSON.")
        # También rechaza números que desbordan a infinito, como 1e999.
        json_text(payload)
        return command, (args[0], payload)
    if command in {"schema", "read"}:
        if not tail or len(tail.split()) != 1:
            raise ValueError(f"Uso: {command} {'NOMBRE' if command == 'schema' else 'URI'}")
        return command, tail
    if command == "last":
        if tail not in ("", "full"):
            raise ValueError("Uso: last [full]")
        return command, tail
    if command == "replay":
        args = tail.split()
        if args == ["list"]:
            return command, ("list", None)
        if len(args) in (1, 2) and (len(args) == 1 or args[0] == "preview"):
            number = args[-1]
            if number.isascii() and number.isdigit() and int(number) > 0:
                return command, ("preview" if len(args) == 2 else "command", int(number))
        raise ValueError("Uso: replay list | replay preview N | replay N")
    if command == "page":
        args = tail.split()
        if len(args) == 1 and args[0].isascii() and args[0].isdigit():
            return command, ("number", int(args[0]))
        if len(args) == 2 and args[0] == "size" and args[1].isascii() and args[1].isdigit():
            return command, ("size", int(args[1]))
        raise ValueError("Uso: page N o page size N")
    if command not in {"info", "tools", "resources", "history", "save", "help", "exit",
                       "session", "next", "prev", "stats", "diagnose"}:
        raise ValueError(f"Comando desconocido: {command}. Consulte help.")
    if tail:
        raise ValueError(f"{command} no admite argumentos.")
    return command, None


async def read_line(prompt):
    """Lectura cancelable en Ubuntu, sin hilos bloqueados esperando una TTY."""
    print(prompt, end="", flush=True)
    loop = asyncio.get_running_loop()
    fd = sys.stdin.fileno()
    ready = loop.create_future()
    buffer = bytearray()

    def readable():
        try:
            char = os.read(fd, 1)
            if char in (b"", b"\n"):
                if char == b"" and not buffer:
                    ready.set_exception(EOFError())
                else:
                    ready.set_result(buffer.decode(sys.stdin.encoding or "utf-8", errors="replace"))
                loop.remove_reader(fd)
            else:
                buffer.extend(char)
        except Exception as exc:
            loop.remove_reader(fd)
            ready.set_exception(exc)

    try:
        loop.add_reader(fd, readable)
    except PermissionError:
        # epoll no acepta ficheros regulares; su lectura no espera entrada humana.
        line = await asyncio.to_thread(sys.stdin.readline)
        if not line:
            raise EOFError
        return line.rstrip("\n")
    try:
        return await ready
    finally:
        loop.remove_reader(fd)


def official_commit(directory):
    try:
        result = subprocess.run(
            ["git", "-C", str(directory), "rev-parse", "HEAD"],
            capture_output=True, text=True, timeout=5, check=True,
        )
        return result.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return None


def load_sdk():
    """Comprobar la API instalada; no instalar ni actualizar dependencias."""
    try:
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client
        try:
            from mcp.types import PaginatedRequestParams
        except ImportError:  # SDK 2 separa los tipos del protocolo.
            from mcp_types import PaginatedRequestParams
        sdk_version = importlib.metadata.version("mcp")
        for method in ("initialize", "list_tools", "list_resources", "read_resource", "call_tool"):
            if not callable(getattr(ClientSession, method, None)):
                raise RuntimeError(f"SDK incompatible: falta ClientSession.{method}")
        listing = inspect.signature(ClientSession.list_tools).parameters
        if not {"cursor", "params"}.intersection(listing):
            raise RuntimeError("SDK incompatible: paginación desconocida.")
    except ImportError as exc:
        raise RuntimeError("Ejecute con .venv/bin/python del repositorio oficial; falta su SDK MCP.") from exc
    return ClientSession, StdioServerParameters, stdio_client, PaginatedRequestParams, sdk_version


class Explorer:
    def __init__(self, timeout=30.0, results_dir=DEFAULT_RESULTS, output=print):
        self.timeout = timeout
        self.results_dir = Path(results_dir)
        self.output = output
        self.session = None
        self.pagination_type = None
        self.capabilities = {}
        self.tool_names = set()
        self.pager = response_view.Pager()
        self.record = {
            "session_id": str(uuid.uuid4()), "explorer_version": VERSION,
            "started_at_utc": utc_now(), "official_commit": None,
            "sdk_version": None, "initialization": None, "operations": [],
            "closed_at_utc": None,
        }

    def show(self, value):
        self.output(console_text(value if isinstance(value, str) else json_text(value)))

    async def operation(self, method, arguments, invoke):
        entry = {
            "method": method, "arguments": arguments, "at_utc": utc_now(),
            "status": "interrupted", "result": None, "isError": None, "error": None,
        }
        if method == "tools/call":
            entry["tool"] = arguments["name"]
        start = time.perf_counter()
        try:
            async with asyncio.timeout(self.timeout):
                result = as_data(await invoke())
            entry["result"] = result
            entry["isError"] = result.get("isError", False) if isinstance(result, dict) else None
            entry["status"] = "mcp_error" if entry["isError"] else "ok"
            return result
        except asyncio.CancelledError:
            entry["error"] = {"type": "CancelledError", "message": "Operación interrumpida"}
            raise
        except Exception as exc:
            entry["status"] = "communication_error"
            entry["error"] = {"type": type(exc).__name__, "message": str(exc)}
            raise
        finally:
            entry["duration_seconds"] = time.perf_counter() - start
            self.record["operations"].append(entry)
            if method == "tools/call":
                self.show(f"{entry['tool']}: {entry['status']} — {entry['duration_seconds']:.3f} s")

    async def initialize(self):
        result = await self.operation("initialize", {}, self.session.initialize)
        self.record["initialization"] = result
        self.capabilities = result.get("capabilities", {})
        self.tool_names.clear()

    def require(self, capability):
        if self.capabilities.get(capability) is None:
            self.show(f"El servidor no anuncia la capacidad {capability}; puede continuar.")
            return False
        return True

    async def list_all(self, kind):
        if kind == "tools":
            self.tool_names.clear()
        if not self.require(kind):
            return []
        method = getattr(self.session, f"list_{kind}")
        cursor = None
        seen = set()
        values = []
        # El timeout cubre el recorrido completo, además de cada petición.
        async with asyncio.timeout(self.timeout):
            while True:
                if "params" in inspect.signature(method).parameters:
                    kwargs = {"params": self.pagination_type(cursor=cursor)} if cursor else {}
                else:
                    kwargs = {"cursor": cursor} if cursor else {}
                page = await self.operation(f"{kind}/list", {"cursor": cursor}, lambda: method(**kwargs))
                values.extend(page[kind])
                cursor = page.get("nextCursor")
                if not cursor:
                    if kind == "tools":
                        self.tool_names = {v["name"] for v in values if isinstance(v.get("name"), str)}
                    return values
                if cursor in seen:
                    raise ValueError("El servidor repite un cursor de paginación.")
                seen.add(cursor)

    async def find_tool(self, name):
        tools = await self.list_all("tools")
        for tool in tools:
            if tool["name"] == name:
                return tool
        raise ValueError(f"Herramienta inexistente: {name}. Consulte tools.")

    def save(self):
        self.results_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
        path = self.results_dir / f"session-{self.record['session_id']}-{uuid.uuid4().hex[:8]}.json"
        snapshot = dict(self.record, saved_at_utc=utc_now())
        # Creación exclusiva, 0600 y sin seguir enlaces ni sobreescribir sesiones.
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(json_text(snapshot) + "\n")
        return path

    def last_call(self):
        return next((e for e in reversed(self.record["operations"])
                     if e["method"] == "tools/call"), None)

    def show_last(self, full=False):
        entry = self.last_call()
        if entry is None:
            self.show("Todavía no hay llamadas a herramientas.")
        elif full:
            self.show(entry["result"] if entry["result"] is not None else entry)
        else:
            self.show(self.pager.load(response_view.summarize(entry)))

    async def execute(self, line):
        command, value = parse_command(line)
        if command == "exit":
            return False
        if command == "help":
            self.show(HELP)
        elif command == "info":
            self.show({key: self.record[key] for key in (
                "session_id", "explorer_version", "sdk_version", "official_commit", "initialization"
            )})
        elif command == "tools":
            self.show(await self.list_all("tools"))
        elif command == "schema":
            tool = await self.find_tool(value)
            self.show({"name": value, "inputSchema": tool["inputSchema"],
                       "outputSchema": tool.get("outputSchema")})
        elif command == "resources":
            self.show(await self.list_all("resources"))
        elif command == "read" and self.require("resources"):
            self.show(await self.operation("resources/read", {"uri": value},
                                           lambda: self.session.read_resource(value)))
        elif command == "call":
            name, arguments = value
            await self.find_tool(name)
            try:
                await self.operation("tools/call", {"name": name, "arguments": arguments},
                                     lambda: self.session.call_tool(name, arguments=arguments))
            except Exception:
                self.pager.view = None
                raise
            self.show_last()
        elif command == "last":
            self.show_last(full=value == "full")
        elif command == "session":
            self.show(response_view.session_view(self.record, self.session is not None))
        elif command in {"next", "prev"}:
            self.show(self.pager.move(self.pager.index + (1 if command == "next" else -1)))
        elif command == "page":
            mode, number = value
            self.show(self.pager.resize(number) if mode == "size" else self.pager.move(number))
        elif command == "stats":
            self.show(session_stats.stats(self.record))
        elif command == "diagnose":
            entry = self.last_call()
            self.show(response_diagnostics.diagnose(entry) if entry else "Todavía no hay llamadas.")
        elif command == "replay":
            mode, number = value
            if mode == "list":
                self.show(session_stats.replay_list(self.record))
            elif mode == "preview":
                self.show(session_stats.replay_preview(self.record, number))
            else:
                recovered = session_stats.replay_command(self.record, number)
                self.show("Solo copia manual. No se ha ejecutado. Use otra sesión MCP independiente, "
                          "repita sus prerrequisitos y valide filtros actuales antes de ejecutar.")
                self.show(recovered)
        elif command == "history":
            self.show([{key: entry[key] for key in ("tool", "at_utc", "status", "duration_seconds")}
                       for entry in self.record["operations"] if entry["method"] == "tools/call"])
        elif command == "save":
            path = await asyncio.to_thread(self.save)
            self.show(f"Sesión guardada: {path}")
        return True

    async def console(self, reader=read_line):
        self.show(f"MCP Explorer v{VERSION}. Escriba help. Guardado solo mediante save.")
        while True:
            try:
                line = await reader("ine-mcp> ")
                if not await self.execute(line):
                    return
            except (EOFError, KeyboardInterrupt):
                return
            except Exception as exc:
                self.show(f"Error ({type(exc).__name__}): {exc}")


async def run(args, explorer=None, sdk=None, reader=None):
    session_type, params_type, transport, pagination_type, sdk_version = sdk or load_sdk()
    explorer = explorer or Explorer(args.timeout, args.results_dir)
    explorer.pagination_type = pagination_type
    explorer.record["sdk_version"] = sdk_version
    explorer.record["official_commit"] = await asyncio.to_thread(official_commit, args.mcp_dir)
    params = params_type(command=str(args.uv), args=[
        "run", "--directory", str(args.mcp_dir), "--no-sync", "ine-mcp"
    ])
    try:
        # Los contextos permanecen en la misma tarea (requisito de los cancel scopes del SDK).
        async with transport(params) as (read, write):
            async with session_type(read, write) as session:
                explorer.session = session
                await explorer.initialize()
                if reader is None:
                    reader = select_reader(args, explorer)
                await explorer.console(reader)
    finally:
        explorer.session = None
        explorer.tool_names.clear()
        explorer.record["closed_at_utc"] = utc_now()
    return explorer


def editor_module():
    if __package__:
        from . import terminal_editor
    else:
        import terminal_editor
    return terminal_editor


def select_reader(args, explorer):
    if not sys.stdin.isatty() or not sys.stdout.isatty() or getattr(args, "basic_input", False):
        return read_line
    try:
        editor = editor_module()
    except ImportError:
        explorer.show("Editor avanzado no disponible; entrada básica.")
        return read_line
    path = editor.history_path() if getattr(args, "command_history", False) else None
    try:
        history = editor.CommandHistory(path)
    except (OSError, UnicodeError):
        explorer.show("Historial privado no disponible; se utiliza memoria.")
        history = editor.CommandHistory()
    explorer.show("Editor: flechas, Inicio/Fin, Tab. Ejecute tools para descubrir nombres.")
    return editor.TerminalEditor(history, lambda: explorer.tool_names).read


def positive_timeout(value):
    number = float(value)
    if not math.isfinite(number) or number <= 0:
        raise argparse.ArgumentTypeError("El timeout debe ser positivo y finito.")
    return number


def main():
    parser = argparse.ArgumentParser(description=f"Cliente experimental MCP Explorer v{VERSION}")
    parser.add_argument("--version", action="version", version=f"%(prog)s {VERSION}")
    parser.add_argument("--uv", type=Path, default=Path("/opt/mcp-ine/bin/uv"))
    parser.add_argument("--mcp-dir", type=Path, default=Path("/opt/mcp-ine/ine-mcp"))
    parser.add_argument("--results-dir", type=Path, default=DEFAULT_RESULTS)
    parser.add_argument("--timeout", type=positive_timeout, default=30.0, help="Segundos por operación MCP")
    parser.add_argument("--check-sdk", action="store_true", help="Comprobar API instalada sin iniciar el servidor")
    parser.add_argument("--basic-input", action="store_true", help="Usar el lector básico")
    parser.add_argument("--command-history", action="store_true", help="Persistir solo comandos sin argumentos")
    parser.add_argument("--clear-command-history", action="store_true", help="Borrar historial privado sin iniciar MCP")
    args = parser.parse_args()
    try:
        if args.clear_command_history:
            editor = editor_module()
            editor.CommandHistory.clear(editor.history_path())
            print("Historial privado borrado.")
        elif args.check_sdk:
            *_, version = load_sdk()
            print(f"SDK MCP {version}: API requerida disponible (sin iniciar servidor).")
        else:
            args.mcp_dir = args.mcp_dir.expanduser().resolve()
            args.uv = args.uv.expanduser().resolve()
            if not args.mcp_dir.is_dir() or not args.uv.is_file() or not os.access(args.uv, os.X_OK):
                parser.error("Compruebe --mcp-dir y la ruta ejecutable --uv.")
            asyncio.run(run(args))
    except KeyboardInterrupt:
        print("\nSesión cerrada.")
    except Exception as exc:
        print(console_text(f"Error: {exc}"), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
