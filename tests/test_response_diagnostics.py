"""Pruebas offline con datos sintéticos, sin SDK ni red."""
import copy
import json
import unittest

from experiments import response_diagnostics as d


def entry(tool=d.OPERATIONS, payload=None):
    raw = json.dumps({"operations": [{"Id": 1}]} if payload is None else payload)
    return {"tool": tool, "method": "tools/call", "status": "ok",
            "duration_seconds": 0.1, "isError": False, "error": None,
            "arguments": {"name": tool, "arguments": {"params": {"queries": ["Ficticia"]}}},
            "result": {"isError": False, "content": [{"type": "text", "text": raw}],
                       "structuredContent": {"result": raw}}}


class DiagnosticsTests(unittest.TestCase):
    def test_success_and_immutability(self):
        e = entry()
        before = copy.deepcopy(e)
        result = d.diagnose(e)
        self.assertEqual(result["classification"], "SUCCESS")
        self.assertEqual(result["equivalent_channels"], 2)
        self.assertGreater(result["response_bytes"], result["normalized_payload_bytes"])
        self.assertEqual(e, before)

    def test_blocked_precedence(self):
        result = d.diagnose(entry(d.DATA, {"next_step": "genérico", "results": [
            {"table_id": 1, "error": "BLOCKED: ficticio", "required_step": 4,
             "next_step": "específico"}]}))
        self.assertEqual(result["classification"], "BLOCKED")
        self.assertEqual(result["errors"][0]["required_step"], 4)
        self.assertEqual(result["errors"][0]["next_step"], "específico")
        self.assertEqual(result["errors"][0]["path"], "$.results[0].error")

    def test_functional_error(self):
        self.assertEqual(d.diagnose(entry(d.TABLES, {"results_by_operation": [
            {"operation_id": 1, "error": "Fallo ficticio"}]}))["classification"], "FUNCTIONAL_ERROR")

    def test_partial_mixed_results(self):
        result = d.diagnose(entry(d.DATA, {"results": [
            {"table_id": 1, "results": [{"Data": [{"Valor": 0}, {"Valor": None}]}]},
            {"table_id": 2, "error": "BLOCKED", "required_step": 3}]}))
        self.assertEqual(result["classification"], "PARTIAL")
        self.assertEqual((result["series"], result["observations"]), (1, 2))
        self.assertEqual(result["errors"][0]["table_id"], 2)

    def test_truncation_coverage(self):
        result = d.diagnose(entry(d.TABLES, {"results_by_operation": [
            {"operation_id": "1", "total_tables": 20, "matches": 10,
             "truncated": True, "tables": [{"Id": 1}]}]}))
        self.assertEqual(result["classification"], "PARTIAL")
        self.assertEqual(result["truncations"], [{
            "path": "$.results_by_operation[0].truncated", "operation_id": "1",
            "returned": 1, "reported_counts": {"total_tables": 20, "matches": 10}}])

    def test_transport_classes(self):
        for status, error_type, expected in [
            ("interrupted", "CancelledError", "INTERRUPTED"),
            ("communication_error", "TimeoutError", "TIMEOUT"),
            ("communication_error", "OSError", "COMMUNICATION_ERROR"),
            ("mcp_error", None, "MCP_ERROR")]:
            with self.subTest(expected=expected):
                e = entry()
                e.update(status=status, error={"type": error_type} if error_type else None)
                self.assertEqual(d.diagnose(e)["classification"], expected)

    def test_inner_mcp_error(self):
        e = entry()
        e["result"]["isError"] = True
        self.assertEqual(d.diagnose(e)["classification"], "MCP_ERROR")

    def test_divergence(self):
        e = entry()
        e["result"]["structuredContent"]["result"] = '{"operations":[]}'
        result = d.diagnose(e)
        self.assertEqual(result["classification"], "UNEXPECTED_RESPONSE")
        self.assertTrue(result["divergent_channels"])

    def test_malformed_and_unknown(self):
        for e in [entry(payload={"operations": None}),
                  entry(d.TABLES, {"results_by_operation": [{"tables": "wrong"}]}),
                  entry("unknown")]:
            self.assertEqual(d.diagnose(e)["classification"], "UNEXPECTED_RESPONSE")

    def test_single_channel(self):
        e = entry()
        del e["result"]["structuredContent"]
        self.assertEqual(d.diagnose(e)["equivalent_channels"], 1)

    def test_counts_are_not_literal_total_observations(self):
        result = d.diagnose(entry(d.DATA, {"results": [{"table_id": 1,
            "total_observations": 1, "results": [{"Data": [{"Valor": i} for i in range(13)]}]}]}))
        self.assertEqual((result["series"], result["observations"]), (1, 13))
