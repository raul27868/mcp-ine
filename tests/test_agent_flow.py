import json
import unittest
from unittest.mock import patch

from experiments.agent_flow import (
    run_case,run_demo,SCENARIOS,EXPECTED,Limits,FlowError,TOOLS,FixtureMCP,
    OPERATIONS,TABLES,VALUES,DATA,TV,SOURCE
)
from experiments.agent_context import to_values, value_proposal, submit

class FlowTests(unittest.TestCase):
    def test_all_scenarios_match(self):
        r=run_demo()
        self.assertEqual(r["scenarios"],len(SCENARIOS))
        self.assertEqual(r["matched"],len(SCENARIOS))
        self.assertEqual(set(SCENARIOS),set(EXPECTED))

    def test_success_calls_and_evidence(self):
        r=run_case("success")
        self.assertEqual(r["status"],"answered")
        self.assertEqual((r["llm_fixture_calls"],r["mcp_fixture_calls"]),(6,5))
        self.assertEqual([x["tool"] for x in r["trace"] if "tool" in x],list(TOOLS))
        self.assertEqual(r["evidence"]["filters"],TV)
        self.assertEqual(r["evidence"]["value"],1234)
        self.assertEqual(r["evidence"]["source_ref"],SOURCE)
        self.assertIn("SIMULACIÓN",r["response"])

    def test_invented_text_never_rendered(self):
        r=run_case("invented_text")
        self.assertEqual(r["response"],run_case("success")["response"])
        self.assertNotIn("999999",r["response"])

    def test_negative_never_returns_evidence_or_answer(self):
        for case in SCENARIOS:
            if case in ("success","invented_text"):continue
            with self.subTest(case=case):
                r=run_case(case)
                self.assertIsNone(r["response"])
                self.assertIsNone(r["evidence"])

    def test_terminal_intents_zero_mcp(self):
        for case in ("clarify","abstain"):
            r=run_case(case)
            self.assertEqual(r["mcp_fixture_calls"],0)
            self.assertEqual(r["llm_fixture_calls"],1)

    def test_reject_bad_tool_before_data(self):
        r=run_case("bad_tool")
        self.assertEqual(r["reason"],"tool_not_allowed_in_stage")
        self.assertEqual(r["mcp_fixture_calls"],4)
        self.assertNotIn(DATA,[x["tool"] for x in r["trace"] if "tool" in x])

    def test_unknown_operation_before_tables(self):
        r=run_case("unknown_operation")
        self.assertEqual(r["mcp_fixture_calls"],1)
        self.assertEqual(r["reason"],"unknown_or_foreign_reference")

    def test_wrong_group_before_data(self):
        for case in ("wrong_group","missing_group"):
            r=run_case(case)
            self.assertEqual(r["mcp_fixture_calls"],4)
            self.assertNotIn(DATA,[x["tool"] for x in r["trace"] if "tool" in x])

    def test_mcp_failure_no_retry(self):
        for case in ("partial","partial_error","blocked","functional_error","mcp_error","timeout",
                     "communication_error","divergent_channels","unexpected_response","missing_fk","interrupted"):
            r=run_case(case)
            self.assertEqual(r["mcp_fixture_calls"],4)
            self.assertEqual(r["llm_fixture_calls"],4)

    def test_invalid_evidence_before_response_proposal(self):
        for case in ("wrong_period","wrong_unit","wrong_source","wrong_filters","wrong_table",
                     "bad_value","wrong_territory","wrong_quality","wrong_scale"):
            r=run_case(case)
            self.assertEqual((r["mcp_fixture_calls"],r["llm_fixture_calls"]),(5,5))
            self.assertFalse(any(x.get("stage")=="respond" for x in r["trace"]))

    def test_unknown_evidence_no_render(self):
        r=run_case("unknown_evidence")
        self.assertEqual(r["reason"],"unknown_or_foreign_reference")
        self.assertIsNone(r["response"])

    def test_budget_limits_no_additional_calls(self):
        r=run_case("success",limits=Limits(llm=1))
        self.assertEqual((r["reason"],r["llm_fixture_calls"],r["mcp_fixture_calls"]),("llm_limit",1,1))
        r=run_case("success",limits=Limits(mcp=1))
        self.assertEqual((r["reason"],r["llm_fixture_calls"],r["mcp_fixture_calls"]),("mcp_limit",2,1))

    def test_invalid_limits(self):
        for kwargs in ({"llm":11},{"mcp":13},{"seconds":91},{"llm":0},{"llm":True}):
            with self.assertRaises(FlowError):
                Limits(**kwargs)

    def test_elapsed_time_after_mock_call(self):
        ticks=iter([0,0,90])
        r=run_case("success",clock=lambda:next(ticks,90))
        self.assertEqual((r["reason"],r["llm_fixture_calls"],r["mcp_fixture_calls"]),("time_limit",1,0))
        self.assertTrue(r["context_closed"])

    def test_elapsed_time_before_call(self):
        r=run_case("time_limit")
        self.assertEqual((r["llm_fixture_calls"],r["mcp_fixture_calls"]),(0,0))

    def test_every_case_closes(self):
        for case in SCENARIOS:
            r=run_case(case)
            self.assertTrue(r["context_closed"])
            self.assertTrue(r["fixture_mcp_closed"])

    def test_no_real_io(self):
        with patch("socket.create_connection",side_effect=AssertionError), \
             patch("http.client.HTTPSConnection",side_effect=AssertionError), \
             patch("sqlite3.connect",side_effect=AssertionError), \
             patch("subprocess.Popen",side_effect=AssertionError):
            r=run_demo()
        self.assertEqual((r["network_calls"],r["real_mcp_calls"],r["real_llm_calls"]),(0,0,0))
        self.assertFalse(r["ledger_used"])

    def test_fake_tool_sequence(self):
        mcp=FixtureMCP("success")
        with self.assertRaisesRegex(FlowError,"fixture_sequence_violation"):
            mcp.call(TABLES,{})
        self.assertEqual(mcp.calls,[])

    def test_fake_rejects_unexpected_arguments(self):
        mcp=FixtureMCP("success")
        with self.assertRaisesRegex(FlowError,"fixture_arguments_mismatch"):
            mcp.call(OPERATIONS,{"shell":"not permitted"})
        self.assertEqual(mcp.calls,[])

    def test_fake_closed(self):
        mcp=FixtureMCP("success")
        mcp.close()
        with self.assertRaises(FlowError):
            mcp.call(OPERATIONS,{"terms":["Población ficticia"]})

    def test_accepted_proposal_copy(self):
        c,*_=to_values()
        intent=c.accepted_proposal("interpret")
        intent["operation_queries"].clear()
        self.assertTrue(c.accepted_proposal("interpret")["operation_queries"])

    def test_selected_sources_copy(self):
        c,*_=to_values()
        sources=c.selected_sources("operations")
        sources[0]["source_id"]="wrong"
        self.assertNotEqual(c.selected_sources("operations")[0]["source_id"],"wrong")

    def test_no_actual_usage_measurements(self):
        r=run_case("success")
        self.assertIsNone(r["real_cost_usd"])
        self.assertEqual(r["real_llm_calls"],0)
        self.assertEqual(r["real_mcp_calls"],0)
