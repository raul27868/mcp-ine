"""Pruebas offline del editor, sin MCP ni INE."""

import asyncio
import os
import pty
import tempfile
import termios
from pathlib import Path
import unittest
from unittest.mock import patch
from experiments.terminal_editor import CommandHistory, Line, TerminalEditor, candidates


class EditorTests(unittest.TestCase):
    def setUp(self):
        self.history = CommandHistory()
        self.line = Line(self.history, lambda: {"ficticia", "ficticia2"})

    def feed(self, text):
        return [self.line.key(c) for c in text]

    def test_unicode_json_and_edit(self):
        self.feed('call ficticia {"texto":"España"}')
        self.feed("\x1b[D\x1b[D")
        self.feed("!")
        self.assertEqual(self.line.text, 'call ficticia {"texto":"España!"}')
        self.feed("\x1b[H\x1b[3~")
        self.assertEqual(self.line.text, 'all ficticia {"texto":"España!"}')
        self.feed("\x1b[F\x7f")
        self.assertTrue(self.line.text.endswith('"'))

    def test_history_draft_and_no_auto_submit(self):
        self.history.add("info")
        self.history.add("tools")
        self.history.add("tools")
        self.line = Line(self.history, lambda: set())
        self.feed("draft")
        self.assertEqual(len(self.history.entries), 2)
        self.assertNotIn("submit", self.feed("\x1b[A"))
        self.assertEqual(self.line.text, "tools")
        self.feed("\x1b[A")
        self.assertEqual(self.line.text, "info")
        self.feed("\x1b[B\x1b[B")
        self.assertEqual(self.line.text, "draft")

    def test_completion_dynamic(self):
        self.feed("sch\t")
        self.assertEqual(self.line.text, "schema ")
        self.feed("fict\t")
        self.assertEqual(self.line.text, "schema ficticia")
        self.assertEqual(candidates("call fic", 8, {"ficticia"}), ["call ficticia"])
        self.assertEqual(candidates("call fic", 8, set()), [])
        self.assertEqual(candidates("call ficticia {}", 16, {"ficticia"}), [])

    def test_bracketed_paste_and_mouse_sequences(self):
        self.assertNotIn("submit", self.feed("\x1b[200~info\nexit\x1b[201~"))
        self.assertEqual(self.line.text, "info exit")
        self.feed("\x1b[<2;40;3M")
        self.assertEqual(self.line.text, "info exit")

    def test_overlong_line_is_not_submitted(self):
        with patch("experiments.terminal_editor.MAX_LINE", 4):
            self.assertNotIn("submit", self.feed("infos"))
            self.assertEqual(self.line.key("\r"), "overflow")

    def test_private_history(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "private" / "commands.txt"
            hist = CommandHistory(path)
            hist.add("tools")
            hist.add("tools")
            hist.add('call ficticia {"texto":"privado"}')
            self.assertEqual(path.read_text(), "tools\n")
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            self.assertEqual(CommandHistory(path).entries, ["tools"])
            CommandHistory.clear(path)
            self.assertFalse(path.exists())

    def test_reject_symlink_and_public_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "commands.txt"
            path.write_text("tools\n")
            path.chmod(0o644)
            with self.assertRaises(PermissionError):
                CommandHistory(path)
            path.unlink()
            path.symlink_to("/dev/null")
            with self.assertRaises(OSError):
                CommandHistory(path)


class TerminalTests(unittest.IsolatedAsyncioTestCase):
    async def test_real_pty_submit_and_cancel_restore(self):
        master, slave = pty.openpty()
        try:
            with os.fdopen(slave, "r", encoding="utf-8") as stream:
                original = termios.tcgetattr(stream.fileno())
                editor = TerminalEditor(CommandHistory(), lambda: set())
                with patch("sys.stdin", stream), patch("sys.stdout"):
                    task = asyncio.create_task(editor.read("test> "))
                    await asyncio.sleep(0)
                    os.write(master, b"info\r")
                    self.assertEqual(await asyncio.wait_for(task, 2), "info")
                    self.assertEqual(termios.tcgetattr(stream.fileno()), original)
                    task = asyncio.create_task(editor.read("test> "))
                    await asyncio.sleep(0)
                    os.write(master, b"\x04")
                    with self.assertRaises(EOFError):
                        await asyncio.wait_for(task, 2)
                    self.assertEqual(termios.tcgetattr(stream.fileno()), original)
                    task = asyncio.create_task(editor.read("test> "))
                    await asyncio.sleep(0)
                    task.cancel()
                    with self.assertRaises(asyncio.CancelledError):
                        await task
                    self.assertEqual(termios.tcgetattr(stream.fileno()), original)
                    self.assertFalse(asyncio.get_running_loop().remove_reader(stream.fileno()))
        finally:
            os.close(master)
