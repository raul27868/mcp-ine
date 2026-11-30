"""Pruebas offline: servidor y datos ficticios; no requieren instalar MCP."""

import asyncio
from contextlib import asynccontextmanager
import json
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch

from experiments import mcp_explorer as app


TOOL = {"name": "ficticia", "description": "Solo prueba", "inputSchema": {"type": "object"},
        "outputSchema": {"type": "object"}}
INIT = {"serverInfo": {"name": "servidor-ficticio", "version": "0-test"},
        "protocolVersion": "protocolo-ficticio", "capabilities": {"tools": {}, "resources": {}},
        "instructions": "Datos de prueba, no resultados INE."}


class Model:
    def __init__(self, data):
        self.data = data

    def model_dump(self, *, mode, by_alias):
        assert mode == "json" and by_alias
        return self.data


class ParsingTests(unittest.TestCase):
    def test_commands(self):
        for command in ("info", "tools", "resources", "history", "save", "help", "exit"):
            self.assertEqual(app.parse_command(f"  {command}  "), (command, None))
        self.assertEqual(app.parse_command("schema ficticia"), ("schema", "ficticia"))
        self.assertEqual(app.parse_command("read test://recurso"), ("read", "test://recurso"))
        self.assertEqual(app.parse_command("  "), ("", None))

    def test_json_preserves_spaces_and_unicode(self):
        self.assertEqual(app.parse_command('call ficticia {"texto": "España con espacios", "n": 2}'),
                         ("call", ("ficticia", {"texto": "España con espacios", "n": 2})))

    def test_invalid_commands_and_json(self):
        for line in ("desconocido", "info extra", "schema", "read", "schema a b", "call",
                     "call ficticia", "call ficticia []", "call ficticia null", "call ficticia 1",
                     "call ficticia {", 'call ficticia {"n": NaN}', 'call ficticia {"n": 1e999}'):
            with self.subTest(line=line), self.assertRaises(ValueError):
                app.parse_command(line)

    def test_timeout_validation(self):
        self.assertEqual(app.positive_timeout("0.5"), 0.5)
        for value in ("0", "-1", "inf", "nan"):
            with self.subTest(value=value), self.assertRaises(app.argparse.ArgumentTypeError):
                app.positive_timeout(value)

    def test_terminal_escapes_are_not_executed(self):
        self.assertEqual(app.console_text("España\x1b[2J\rfin"), "España\\u001b[2J\\u000dfin")

    def test_commit_missing(self):
        with patch.object(app.subprocess, "run", side_effect=FileNotFoundError):
            self.assertIsNone(app.official_commit(Path("/ficticio")))


class ExplorerTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.output = []
        self.explorer = app.Explorer(output=self.output.append)
        self.session = SimpleNamespace(
            initialize=AsyncMock(return_value=Model(INIT)),
            list_tools=AsyncMock(return_value=Model({"tools": [TOOL], "nextCursor": None})),
            list_resources=AsyncMock(return_value=Model({"resources": [], "nextCursor": None})),
            call_tool=AsyncMock(return_value=Model({"content": [{"type": "text", "text": "España"}],
                                                  "structuredContent": {"n": 2}, "isError": False})),
            read_resource=AsyncMock(return_value=Model({"contents": [{"text": "ficticio"}]})),
        )
        self.explorer.session = self.session
        await self.explorer.initialize()

    async def test_info_includes_initialization_and_version(self):
        await self.explorer.execute("info")
        info = json.loads(self.output[-1])
        self.assertEqual(info["initialization"], INIT)
        self.assertEqual(info["explorer_version"], app.VERSION)

    async def test_success_full_result_and_latency(self):
        # find_tool no consume el reloj simulado fuera de sus propias operaciones.
        with patch.object(app.time, "perf_counter", side_effect=[10, 10.5, 20, 20.25]):
            await self.explorer.execute('call ficticia {"n": 2}')
        entry = self.explorer.record["operations"][-1]
        self.assertEqual(entry["tool"], "ficticia")
        self.assertEqual(entry["arguments"]["arguments"], {"n": 2})
        self.assertEqual(entry["duration_seconds"], 0.25)
        self.assertEqual(entry["result"]["structuredContent"], {"n": 2})
        self.assertEqual(entry["result"]["content"][0]["text"], "España")
        self.assertEqual(entry["status"], "ok")
        self.assertTrue(entry["at_utc"].endswith("+00:00"))
        self.assertIn("ficticia: ok", self.output[-2])

    async def test_mcp_error_is_not_success(self):
        self.session.call_tool.return_value = Model({"content": [], "isError": True})
        await self.explorer.execute("call ficticia {}")
        entry = self.explorer.record["operations"][-1]
        self.assertEqual(entry["status"], "mcp_error")
        self.assertTrue(entry["isError"])

    async def test_communication_error(self):
        self.session.call_tool.side_effect = OSError("fallo ficticio")
        with self.assertRaises(OSError):
            await self.explorer.execute("call ficticia {}")
        entry = self.explorer.record["operations"][-1]
        self.assertEqual(entry["status"], "communication_error")
        self.assertEqual(entry["error"]["message"], "fallo ficticio")
        self.assertIsNone(entry["isError"])

    async def test_unknown_tool_does_not_call(self):
        with self.assertRaisesRegex(ValueError, "inexistente"):
            await self.explorer.execute("call inexistente {}")
        self.session.call_tool.assert_not_awaited()

    async def test_schema_and_read(self):
        await self.explorer.execute("schema ficticia")
        self.assertEqual(json.loads(self.output[-1])["outputSchema"], TOOL["outputSchema"])
        await self.explorer.execute("read test://recurso")
        self.session.read_resource.assert_awaited_once_with("test://recurso")

    async def test_completion_names_follow_latest_discovery(self):
        self.assertEqual(self.explorer.tool_names, set())
        await self.explorer.execute("tools")
        self.assertEqual(self.explorer.tool_names, {"ficticia"})
        self.session.list_tools.return_value = Model({"tools": [{"name": "otra"}]})
        await self.explorer.execute("tools")
        self.assertEqual(self.explorer.tool_names, {"otra"})
        self.session.list_tools.side_effect = OSError("fallo ficticio")
        with self.assertRaises(OSError):
            await self.explorer.execute("tools")
        self.assertEqual(self.explorer.tool_names, set())

    async def test_no_output_schema(self):
        self.session.list_tools.return_value = Model({"tools": [{k: v for k, v in TOOL.items()
                                                                 if k != "outputSchema"}]})
        await self.explorer.execute("schema ficticia")
        self.assertIsNone(json.loads(self.output[-1])["outputSchema"])

    async def test_history_only_tool_calls(self):
        await self.explorer.execute("call ficticia {}")
        await self.explorer.execute("history")
        history = json.loads(self.output[-1])
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["tool"], "ficticia")

    async def test_export_complete_private_unique_json(self):
        await self.explorer.execute("call ficticia {}")
        with tempfile.TemporaryDirectory() as directory:
            self.explorer.results_dir = Path(directory) / "resultados"
            await self.explorer.execute("save")
            first = next(self.explorer.results_dir.glob("*.json"))
            second = self.explorer.save()
            self.assertNotEqual(first, second)
            self.assertEqual(first.stat().st_mode & 0o777, 0o600)
            raw = first.read_text(encoding="utf-8")
            self.assertIn("España", raw)
            saved = json.loads(raw)
            self.assertEqual(saved["operations"], self.explorer.record["operations"])
            self.assertEqual(saved["initialization"], INIT)
            self.assertIn("saved_at_utc", saved)

    async def test_cursor_pagination_tools_and_resources(self):
        for kind in ("tools", "resources"):
            cursors = []

            async def listing(cursor=None):
                cursors.append(cursor)
                return Model({kind: [{"name": str(cursor)}], "nextCursor": "page2" if cursor is None else None})

            setattr(self.session, f"list_{kind}", listing)
            values = await self.explorer.list_all(kind)
            self.assertEqual(len(values), 2)
            self.assertEqual(cursors, [None, "page2"])

    async def test_params_pagination_sdk2(self):
        cursors = []

        async def listing(*, params=None):
            cursor = params.cursor if params else None
            cursors.append(cursor)
            return Model({"tools": [TOOL], "nextCursor": "page2" if cursor is None else None})

        self.session.list_tools = listing
        self.explorer.pagination_type = SimpleNamespace
        self.assertEqual(len(await self.explorer.list_all("tools")), 2)
        self.assertEqual(cursors, [None, "page2"])

    async def test_repeated_cursor(self):
        self.session.list_tools.return_value = Model({"tools": [], "nextCursor": "loop"})
        with self.assertRaisesRegex(ValueError, "repite"):
            await self.explorer.list_all("tools")

    async def test_capabilities_absent(self):
        self.explorer.capabilities = {}
        await self.explorer.execute("resources")
        await self.explorer.execute("read test://recurso")
        await self.explorer.execute("tools")
        self.session.list_resources.assert_not_awaited()
        self.session.read_resource.assert_not_awaited()
        self.session.list_tools.assert_not_awaited()
        self.assertTrue(any("puede continuar" in line for line in self.output))

    async def test_unimplemented_resources_continues(self):
        self.session.list_resources.side_effect = RuntimeError("Method not found (ficticio)")
        reader = AsyncMock(side_effect=["resources", "info", "exit"])
        await self.explorer.console(reader)
        self.assertTrue(any("Method not found" in line for line in self.output))
        self.assertEqual(reader.await_count, 3)

    async def test_timeout_recorded(self):
        async def slow(*args, **kwargs):
            await asyncio.Event().wait()

        self.session.call_tool.side_effect = slow
        self.explorer.timeout = 0.01
        with self.assertRaises(TimeoutError):
            await self.explorer.execute("call ficticia {}")
        entry = self.explorer.record["operations"][-1]
        self.assertEqual(entry["error"]["type"], "TimeoutError")
        self.assertGreater(entry["duration_seconds"], 0)

    async def test_console_survives_errors(self):
        reader = AsyncMock(side_effect=["desconocido", "call ficticia []", "call ausente {}", "help", "exit"])
        await self.explorer.console(reader)
        self.assertEqual(reader.await_count, 5)
        self.session.call_tool.assert_not_awaited()

    async def test_lifecycle_one_process_for_two_calls_and_exit_paths(self):
        args = SimpleNamespace(timeout=1, results_dir=Path("/ficticio"),
                               mcp_dir=Path("/servidor-ficticio"), uv=Path("/uv-ficticio"))
        for ending in ("exit", EOFError(), KeyboardInterrupt(), asyncio.CancelledError()):
            with self.subTest(ending=ending):
                events = []
                session = self.session

                @asynccontextmanager
                async def transport(params):
                    self.assertEqual(params.args, ["run", "--directory", "/servidor-ficticio", "--no-sync", "ine-mcp"])
                    events.append("start")
                    try:
                        yield ("read", "write")
                    finally:
                        events.append("stop")

                @asynccontextmanager
                async def session_type(read, write):
                    events.append("session_open")
                    try:
                        yield session
                    finally:
                        events.append("session_close")

                explorer = app.Explorer(output=lambda value: None)
                reader = AsyncMock(side_effect=["call ficticia {}", "call ficticia {}", ending])
                sdk = (session_type, SimpleNamespace, transport, SimpleNamespace, "ficticio")
                with patch.object(app, "official_commit", return_value="commit-ficticio"), \
                     patch.object(app.asyncio, "to_thread", new=AsyncMock(side_effect=lambda fn, *a: fn(*a))):
                    if isinstance(ending, asyncio.CancelledError):
                        with self.assertRaises(asyncio.CancelledError):
                            await app.run(args, explorer, sdk, reader)
                    else:
                        await app.run(args, explorer, sdk, reader)
                self.assertEqual(events, ["start", "session_open", "session_close", "stop"])
                self.assertIsNone(explorer.session)
                self.assertIsNotNone(explorer.record["closed_at_utc"])
                self.assertEqual(explorer.record["official_commit"], "commit-ficticio")
                calls = [e for e in explorer.record["operations"] if e["method"] == "tools/call"]
                self.assertEqual(len(calls), 2)

    async def test_cancelled_tool_call_recorded(self):
        self.session.call_tool.side_effect = asyncio.CancelledError
        with self.assertRaises(asyncio.CancelledError):
            await self.explorer.execute("call ficticia {}")
        self.assertEqual(self.explorer.record["operations"][-1]["status"], "interrupted")

    async def test_async_pipe_input_and_eof(self):
        read_fd, write_fd = os.pipe()
        os.write(write_fd, "info\nEspaña\n".encode())
        os.close(write_fd)
        with os.fdopen(read_fd, encoding="utf-8") as stream:
            with patch.object(app.sys, "stdin", stream), patch("builtins.print"):
                self.assertEqual(await app.read_line("ine-mcp> "), "info")
                self.assertEqual(await app.read_line("ine-mcp> "), "España")
                with self.assertRaises(EOFError):
                    await app.read_line("ine-mcp> ")

    async def test_async_input_cancel_removes_reader(self):
        read_fd, write_fd = os.pipe()
        try:
            with os.fdopen(read_fd, encoding="utf-8") as stream:
                with patch.object(app.sys, "stdin", stream), patch("builtins.print"):
                    task = asyncio.create_task(app.read_line("ine-mcp> "))
                    await asyncio.sleep(0)
                    task.cancel()
                    with self.assertRaises(asyncio.CancelledError):
                        await task
                    self.assertFalse(asyncio.get_running_loop().remove_reader(read_fd))
        finally:
            os.close(write_fd)


if __name__ == "__main__":
    unittest.main()
