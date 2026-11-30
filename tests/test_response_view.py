"""Fixtures sintéticas; ninguna llamada a MCP real."""
import copy
import json
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock
from experiments import response_view as view
from experiments import mcp_explorer as app


def entry(tool, payload):
    raw = json.dumps(payload)
    return {"tool": tool, "method": "tools/call", "status": "ok",
            "duration_seconds": 0.1, "isError": False, "error": None,
            "result": {"isError": False, "content": [{"type": "text", "text": raw}],
                       "structuredContent": {"result": raw}}}


class ViewTests(unittest.TestCase):
    def test_operations_channels_and_original(self):
        e = entry(view.OPERATIONS, {"operations": [{"Id": 1, "Nombre": "Ficticia"}]})
        before = copy.deepcopy(e)
        summary = view.summarize(e)
        self.assertEqual(len(summary.rows), 1)
        self.assertIn("Canales equivalentes: 2", "\n".join(summary.header))
        self.assertEqual(e, before)

    def test_tables_truncation_and_group_identity(self):
        e = entry(view.TABLES, {"results_by_operation": [
            {"operation_id": "1", "truncated": True, "matches": 2, "tables": [{"Id": 3, "Nombre": "A"}]},
            {"operation_id": "2", "tables": [{"Id": 4, "Nombre": "B"}]}]})
        summary = view.summarize(e)
        self.assertIn("truncated=true", "\n".join(summary.header))
        self.assertIn("operation_id=2", summary.rows[1])

    def test_groups_and_values(self):
        for tool, key, nested in [(view.GROUPS, "results_by_table", "selected_variables"),
                                  (view.VALUES, "results", "selected_values")]:
            summary = view.summarize(entry(tool, {key: [
                {"table_id": 1, "group_id": 2, nested: [{"Id": 3, "Nombre": "A", "FK_Variable": 4}]}]}))
            self.assertIn("Id=3", summary.rows[0])
            if tool == view.VALUES:
                self.assertIn("filtro=4:3", summary.rows[0])

    def test_data_counts_and_literal_units(self):
        payload = {"results": [{"table_id": 1, "total_observations": 1, "source": {"url": "ficticia"},
                    "results": [{"COD": "X", "Unidad": {"Nombre": "Tasas"}, "Escala": {"Factor": "1E0"},
                                 "Data": [{"Fecha": "2025-01-01", "Valor": 0, "Periodo": {"Nombre": "T1"}},
                                          {"Fecha": "2025-04-01", "Valor": None}]}]}]}
        summary = view.summarize(entry(view.DATA, payload))
        self.assertEqual(len(summary.rows), 2)
        self.assertIn("Series devueltas: 1 | Observaciones temporales: 2", summary.header)
        self.assertIn("unidad=Tasas", summary.rows[0])
        self.assertIn("Valor=0", summary.rows[0])
        self.assertIn("Valor=no informado", summary.rows[1])
        self.assertNotIn("%", summary.rows[0])

    def test_blocked_error(self):
        summary = view.summarize(entry(view.DATA, {"results": [
            {"table_id": 1, "error": "BLOCKED", "required_step": 4}]}))
        self.assertIn("error detectado", "\n".join(summary.header))
        self.assertIn("required_step: 4", "\n".join(summary.header))

    def test_divergence_and_unknown(self):
        e = entry(view.OPERATIONS, {"operations": []})
        e["result"]["structuredContent"]["result"] = '{"operations":[{}]}'
        self.assertIn("Canales divergentes", "\n".join(view.summarize(e).header))
        self.assertIn("sin resumen específico", "\n".join(view.summarize(entry("ficticia", {})).header))

    def test_pagination_all_rows_and_limits(self):
        pager = view.Pager(2)
        first = pager.load(view.Summary(["AVISO"], ["a", "b", "c"]))
        self.assertIn("Página local 1/2", first)
        self.assertIn("c", pager.move(2))
        with self.assertRaises(ValueError):
            pager.move(3)
        self.assertEqual(pager.index, 2)
        self.assertIn("Página local 1/1", pager.resize(3))
        with self.assertRaises(ValueError):
            pager.resize(0)

    def test_session_empty_version_preserved(self):
        record = {"initialization": {"serverInfo": {"version": ""}, "protocolVersion": "ficticio"}}
        self.assertEqual(view.session_view(record, True)["serverInfo"]["version"], "")


class LocalCommandsTests(unittest.IsolatedAsyncioTestCase):
    async def test_no_new_operations_or_mutation(self):
        output = []
        explorer = app.Explorer(output=output.append)
        explorer.session = SimpleNamespace(call_tool=AsyncMock(), list_tools=AsyncMock())
        e = entry(view.OPERATIONS, {"operations": [{"Id": i} for i in range(3)]})
        explorer.record["operations"].append(e)
        before = copy.deepcopy(explorer.record)
        for command in ["last", "page size 1", "next", "prev", "page 3", "last full", "session"]:
            await explorer.execute(command)
        self.assertEqual(explorer.record, before)
        explorer.session.call_tool.assert_not_awaited()
        explorer.session.list_tools.assert_not_awaited()
        await explorer.execute("last full")
        self.assertEqual(json.loads(output[-1]), e["result"])

    async def test_no_previous_call(self):
        output = []
        explorer = app.Explorer(output=output.append)
        await explorer.execute("last")
        self.assertIn("Todavía no", output[-1])

    def test_invalid_page_and_last(self):
        for command in ("page", "page -1", "page size x", "last extra", "session x"):
            with self.assertRaises(ValueError):
                app.parse_command(command)
