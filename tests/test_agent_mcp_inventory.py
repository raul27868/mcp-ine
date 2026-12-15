"""F4.4A metadata-only tests; no real process or network."""
from contextlib import asynccontextmanager
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch

from experiments import agent_mcp_inventory as app

def tools():
    return [{"name": n, "inputSchema": {"type": "object"},
             "outputSchema": {"type": "object"}} for n in app.REQUIRED]


class SchemaTests(unittest.TestCase):
    def test_inventory(self):
        rows = app.summarize(tools() + [{"name": "unrelated"}])
        self.assertEqual(len(rows), 5)
        self.assertEqual(len(rows[0]["input_sha256"]), 64)

    def test_optional_output(self):
        entries = tools()
        del entries[0]["outputSchema"]
        self.assertIsNone(app.summarize(entries)[0]["output_sha256"])

    def test_bad_inventory(self):
        for entries in (tools()[:-1], tools() + [tools()[0]], tools() + [None],
                        [{"name": app.REQUIRED[0], "inputSchema": []}] + tools()[1:]):
            with self.subTest(entries=entries), self.assertRaises(app.InventoryError):
                app.summarize(entries)

    def test_digest_order_independent(self):
        self.assertEqual(app.schema_digest({"a": 1, "b": 2}), app.schema_digest({"b": 2, "a": 1}))


class Model:
    def __init__(self, value):
        self.value = value

    def model_dump(self, **kwargs):
        return self.value


class LifecycleTests(unittest.IsolatedAsyncioTestCase):
    async def exercise(self, pages, official_commit="fixture-commit"):
        events = []
        session = SimpleNamespace(
            initialize=AsyncMock(return_value=Model({"capabilities": {"tools": {}}})),
            list_tools=AsyncMock(side_effect=pages), call_tool=AsyncMock(),
            list_resources=AsyncMock(), read_resource=AsyncMock())

        @asynccontextmanager
        async def transport(params):
            events.append("process_open")
            try:
                yield None, None
            finally:
                events.append("process_closed")

        @asynccontextmanager
        async def session_type(*args):
            events.append("session_open")
            try:
                yield session
            finally:
                events.append("session_closed")

        with tempfile.TemporaryDirectory() as directory:
            args = SimpleNamespace(timeout=2, results_dir=Path(directory),
                                   uv=Path("/fixture/uv"), mcp_dir=Path("/fixture/mcp"))
            sdk = (session_type, SimpleNamespace, transport, SimpleNamespace, "fixture")
            with patch.object(app.mcp_explorer, "official_commit", return_value=official_commit):
                result = await app.inventory(args, sdk)
            snapshot = Path(result["snapshot"])
            raw = json.loads(snapshot.read_text())
            self.assertEqual(snapshot.stat().st_mode & 0o777, 0o600)
            self.assertIsNotNone(raw["closed_at_utc"])
        self.assertEqual(events, ["process_open", "session_open", "session_closed", "process_closed"])
        session.call_tool.assert_not_awaited()
        session.list_resources.assert_not_awaited()
        session.read_resource.assert_not_awaited()
        return result

    async def test_complete_metadata(self):
        result = await self.exercise([Model({"tools": tools(), "nextCursor": None})])
        self.assertEqual(result["status"], "inventory_ready")
        self.assertFalse(result["schema_compatibility_verified"])

    async def test_pagination(self):
        result = await self.exercise([Model({"tools": tools()[:2], "nextCursor": "next"}),
                                      Model({"tools": tools()[2:]})])
        self.assertEqual(result["list_pages"], 2)

    async def test_missing_tool(self):
        result = await self.exercise([Model({"tools": tools()[:-1]})])
        self.assertEqual(result["status"], "inventory_incomplete")

    async def test_unknown_commit(self):
        result = await self.exercise([Model({"tools": tools()})], official_commit=None)
        self.assertEqual(result["issue"], "official_commit_unavailable")
