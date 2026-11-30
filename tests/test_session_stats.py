"""Pruebas offline de métricas y replay exclusivamente local."""
import copy
import json
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock
from experiments import mcp_explorer as app
from experiments import response_diagnostics as d
from experiments import session_stats as s
from test_response_diagnostics import entry


class StatsTests(unittest.TestCase):
    def test_empty(self):
        result = s.stats({"operations": []})
        self.assertEqual(result["tool_calls"], 0)
        self.assertIsNone(result["call_latency"]["mean_seconds"])

    def test_counts_and_latency(self):
        good = entry(d.DATA, {"results": [{"results": [{"Data": [{"Valor": 1}, {"Valor": 2}]}]}]})
        bad = entry(d.DATA, {"results": [{"error": "BLOCKED"}]})
        bad["duration_seconds"] = 0.2
        record = {"operations": [{"method": "tools/list", "duration_seconds": 0.5},
                                 good, bad, copy.deepcopy(good)]}
        before = copy.deepcopy(record)
        result = s.stats(record)
        self.assertEqual(result["tool_calls"], 3)
        self.assertEqual(result["auxiliary_operations"], 1)
        self.assertEqual(result["classes"], {"SUCCESS": 2, "BLOCKED": 1})
        self.assertAlmostEqual(result["call_latency"]["sum_seconds"], 0.4)
        self.assertEqual(result["auxiliary_latency"]["sum_seconds"], 0.5)
        self.assertEqual((result["series_returned"], result["observations_returned"]), (2, 4))
        self.assertEqual(result["calls_with_blocked"], 1)
        self.assertEqual(record, before)

    def test_missing_latency(self):
        e = entry()
        del e["duration_seconds"]
        self.assertEqual(s.stats({"operations": [e]})["call_latency"]["measured"], 0)

    def test_replay_roundtrip(self):
        e = entry()
        e["arguments"]["arguments"] = {"params": {"queries": ["España\nficticia"]}}
        record = {"session_id": "ficticia", "operations": [{"method": "initialize"}, e]}
        self.assertEqual(s.replay_list(record)[0]["number"], 1)
        self.assertEqual(s.replay_preview(record, 1)["source_session"], "ficticia")
        command = s.replay_command(record, 1)
        self.assertNotIn("\n", command)
        self.assertEqual(app.parse_command(command), ("call", (e["tool"], e["arguments"]["arguments"])))

    def test_replay_rejects_uncertain_and_unknown(self):
        for status, tool in [("interrupted", d.OPERATIONS), ("communication_error", d.OPERATIONS),
                             ("mcp_error", d.OPERATIONS), ("ok", "unknown")]:
            e = entry(tool)
            e["status"] = status
            with self.assertRaises(ValueError):
                s.replay_command({"operations": [e]}, 1)

    def test_replay_range(self):
        for n in (0, 2, -1):
            with self.assertRaises(ValueError):
                s.replay_preview({"operations": [entry()]}, n)

    def test_invalid_commands(self):
        for command in ("replay", "replay 0", "replay preview", "replay preview -1", "stats x", "diagnose x"):
            with self.assertRaises(ValueError):
                app.parse_command(command)


class LocalTests(unittest.IsolatedAsyncioTestCase):
    async def test_no_network_no_mutation(self):
        output = []
        explorer = app.Explorer(output=output.append)
        explorer.session = SimpleNamespace(call_tool=AsyncMock(), list_tools=AsyncMock())
        explorer.record["operations"].append(entry())
        before = copy.deepcopy(explorer.record)
        for command in ("stats", "diagnose", "replay list", "replay preview 1", "replay 1"):
            await explorer.execute(command)
        self.assertEqual(explorer.record, before)
        explorer.session.call_tool.assert_not_awaited()
        explorer.session.list_tools.assert_not_awaited()
        self.assertTrue(output[-1].startswith("call "))
