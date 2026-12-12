"""Editor de una línea, privado y cancelable, para terminales Linux."""

import asyncio
import codecs
import os
from pathlib import Path
import shutil
import stat
import sys
import termios
import tty
import unicodedata

COMMANDS = ("info", "tools", "schema", "resources", "read", "call",
            "history", "save", "help", "exit", "last", "session", "next", "prev", "page", "stats", "diagnose", "replay")
# Nunca persistir argumentos, JSON, URI o consultas potencialmente privadas.
PERSISTABLE = frozenset(("info", "tools", "resources", "history", "save", "help", "exit"))
MAX_HISTORY = 200
MAX_LINE = 16384


def history_path():
    return Path.home() / ".mcp-ine-explorer" / "commands.txt"


def private_directory(path):
    path.parent.mkdir(mode=0o700, exist_ok=True)
    st = path.parent.lstat()
    if not stat.S_ISDIR(st.st_mode) or st.st_uid != os.getuid() or st.st_mode & 0o077:
        raise PermissionError("Directorio de historial no privado.")


def open_private(path, flags):
    fd = os.open(path, flags | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    st = os.fstat(fd)
    if not stat.S_ISREG(st.st_mode) or st.st_uid != os.getuid() or st.st_mode & 0o077:
        os.close(fd)
        raise PermissionError("Fichero de historial no privado.")
    return fd


class CommandHistory:
    def __init__(self, path=None):
        self.path = path
        self.entries = []
        if path is not None:
            private_directory(path)
            try:
                with os.fdopen(open_private(path, os.O_RDONLY), encoding="utf-8") as stream:
                    for line in stream:
                        value = line.strip()
                        if value in PERSISTABLE:
                            self._remember(value)
            except FileNotFoundError:
                pass

    def _remember(self, line):
        if line.strip() and (not self.entries or self.entries[-1] != line):
            self.entries.append(line)
            self.entries = self.entries[-MAX_HISTORY:]

    def add(self, line):
        self._remember(line)
        if self.path is not None and line.strip() in PERSISTABLE:
            # Append con bloqueo: no sobrescribir el historial de otra sesión.
            import fcntl
            with os.fdopen(open_private(self.path, os.O_RDWR | os.O_CREAT),
                           "r+", encoding="utf-8") as stream:
                fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
                values = [x.strip() for x in stream if x.strip() in PERSISTABLE]
                value = line.strip()
                if not values or values[-1] != value:
                    values.append(value)
                stream.seek(0)
                stream.write("".join(x + "\n" for x in values[-MAX_HISTORY:]))
                stream.truncate()
                stream.flush()

    @staticmethod
    def clear(path):
        private_directory(path)
        try:
            # Un enlace se elimina sin seguirlo.
            path.unlink()
        except FileNotFoundError:
            pass


def width(text):
    return sum(0 if unicodedata.combining(c) else
               2 if unicodedata.east_asian_width(c) in ("W", "F") else 1 for c in text)


def candidates(line, cursor, tools):
    prefix = line[:cursor]
    # No completar dentro de JSON ni sustituir texto a la derecha del cursor.
    if cursor != len(line):
        return []
    if not any(c.isspace() for c in prefix):
        return [x for x in COMMANDS if x.startswith(prefix)]
    parts = prefix.split(maxsplit=1)
    if parts and parts[0] in ("call", "schema"):
        tail = parts[1] if len(parts) == 2 else ""
        if not any(c.isspace() for c in tail):
            return [parts[0] + " " + x for x in sorted(tools)
                    if x.isascii() and all(c.isalnum() or c in "_-." for c in x)
                    and x.startswith(tail)]
    return []


class Line:
    def __init__(self, history, tools, complete=candidates):
        self.history = history
        self.tools = tools
        self.complete = complete
        self.text = ""
        self.cursor = 0
        self.index = len(history.entries)
        self.draft = ""
        self.escape = ""
        self.pasting = False
        self.overflow = False

    def insert(self, char):
        if char.isprintable() and len(self.text) + len(char) > MAX_LINE:
            self.overflow = True
            return
        if char.isprintable():
            self.text = self.text[:self.cursor] + char + self.text[self.cursor:]
            self.cursor += len(char)

    def move_history(self, delta):
        if self.index == len(self.history.entries):
            self.draft = self.text
        self.index = max(0, min(len(self.history.entries), self.index + delta))
        self.text = (self.draft if self.index == len(self.history.entries)
                     else self.history.entries[self.index])
        self.cursor = len(self.text)

    def key(self, char):
        if self.escape:
            self.escape += char
            seq = self.escape
            if len(seq) == 2 and char not in "[O":
                self.escape = ""
                return None
            if len(seq) > 2 and ("@" <= char <= "~"):
                self.escape = ""
                if seq == "\x1b[200~":
                    self.pasting = True
                elif seq == "\x1b[201~":
                    self.pasting = False
                elif not self.pasting:
                    self.special(seq)
            elif len(seq) > 64:
                self.escape = ""
            return None
        if char == "\x1b":
            self.escape = char
            return None
        if self.pasting:
            self.insert(" " if char in "\r\n\t" else char)
            return None
        if char in "\r\n":
            return "overflow" if self.overflow else "submit"
        if char == "\x04":
            if not self.text:
                return "eof"
            self.special("\x1b[3~")
        elif char in ("\x7f", "\x08"):
            if self.cursor:
                self.text = self.text[:self.cursor-1] + self.text[self.cursor:]
                self.cursor -= 1
        elif char == "\t":
            matches = self.complete(self.text, self.cursor, self.tools())
            if matches:
                common = os.path.commonprefix(matches)
                completed = common + (" " if len(matches) == 1 else "")
                if len(completed) > MAX_LINE:
                    self.overflow = True
                    return None
                self.text = completed
                self.cursor = len(self.text)
                if len(matches) > 1:
                    return matches
        elif char == "\x01":
            self.cursor = 0
        elif char == "\x05":
            self.cursor = len(self.text)
        else:
            self.insert(char)
        return None

    def special(self, seq):
        if seq in ("\x1b[A", "\x1bOA"):
            self.move_history(-1)
        elif seq in ("\x1b[B", "\x1bOB"):
            self.move_history(1)
        elif seq in ("\x1b[C", "\x1bOC"):
            self.cursor = min(len(self.text), self.cursor + 1)
        elif seq in ("\x1b[D", "\x1bOD"):
            self.cursor = max(0, self.cursor - 1)
        elif seq in ("\x1b[H", "\x1bOH", "\x1b[1~", "\x1b[7~"):
            self.cursor = 0
        elif seq in ("\x1b[F", "\x1bOF", "\x1b[4~", "\x1b[8~"):
            self.cursor = len(self.text)
        elif seq == "\x1b[3~":
            self.text = self.text[:self.cursor] + self.text[self.cursor+1:]


class TerminalEditor:
    def __init__(self, history, tools, complete=candidates):
        self.history = history
        self.tools = tools
        self.complete = complete

    async def read(self, prompt):
        fd = sys.stdin.fileno()
        original = termios.tcgetattr(fd)
        loop = asyncio.get_running_loop()
        ready = loop.create_future()
        line = Line(self.history, self.tools, self.complete)
        decoder = codecs.getincrementaldecoder(sys.stdin.encoding or "utf-8")(errors="replace")
        output = sys.stdout

        def emit(text):
            output.write(text)
            output.flush()

        def redraw():
            room = max(1, shutil.get_terminal_size((80, 24)).columns - width(prompt) - 1)
            start = line.cursor
            while start and width(line.text[start-1:line.cursor]) < room:
                start -= 1
            end = start
            while end < len(line.text) and width(line.text[start:end+1]) <= room:
                end += 1
            visible = line.text[start:end]
            back = width(line.text[line.cursor:end])
            emit("\r\x1b[2K" + prompt + visible + (f"\x1b[{back}D" if back else ""))

        def readable():
            try:
                data = os.read(fd, 1)
                if not data:
                    ready.set_exception(EOFError())
                    loop.remove_reader(fd)
                    return
                for char in decoder.decode(data):
                    action = line.key(char)
                    if action == "submit":
                        ready.set_result(line.text)
                        loop.remove_reader(fd)
                        return
                    if action == "overflow":
                        ready.set_exception(ValueError("Comando demasiado largo; no se ha ejecutado."))
                        loop.remove_reader(fd)
                        return
                    if action == "eof":
                        ready.set_exception(EOFError())
                        loop.remove_reader(fd)
                        return
                    if isinstance(action, list):
                        emit("\r\n" + "  ".join(action) + "\r\n")
                    if not line.pasting:
                        redraw()
            except Exception as exc:
                loop.remove_reader(fd)
                if not ready.done():
                    ready.set_exception(exc)

        try:
            tty.setcbreak(fd)
            emit("\x1b[?2004h")
            redraw()
            loop.add_reader(fd, readable)
            value = await ready
        finally:
            loop.remove_reader(fd)
            try:
                termios.tcsetattr(fd, termios.TCSANOW, original)
            finally:
                emit("\x1b[?2004l\r\n")
        try:
            self.history.add(value)
        except OSError:
            emit("Aviso: no se pudo guardar el historial privado.\n")
        return value
