"""Offline-only checks for fixed-query deterministic responsibilities."""
import asyncio
from copy import deepcopy
import json
import unittest
from unittest.mock import patch

from backend.agent.llm_adapter import AdapterError
from experiments import agent_deterministic_flow as app
from experiments import agent_mcp_population as population
from experiments import agent_delegated_flow as delegated
from experiments import agent_eighth_query as eighth


def run(case):
    return asyncio.run(app.run(case))


def group_view():
    table = {"kind": "tables", "ref": "table_00000001", "label": population.TABLE_NAME}
    candidates = [{"kind": "groups", "ref": f"group_{i:08d}", "parent_ref": table["ref"], "label": label}
                  for i, label in enumerate(population.GROUP_CHOICES, 1)]
    return {"stage": "groups", "selected": [table], "candidates": candidates}


class DeterministicTests(unittest.TestCase):
    def test_demo_cases(self):
        r = app.demo()
        self.assertEqual(r["matched"], 29)
        self.assertEqual(r["answered"], 3)
        self.assertEqual(r["abstained"], 26)
        self.assertFalse(r["production_policy_enabled"])
        self.assertFalse(r["real_ledger_used"])
        self.assertEqual(r["network_calls"], 0)

    def test_single_interpret_and_five_python_stages(self):
        r = run("total")
        self.assertEqual(r["status"], "answered")
        self.assertEqual([x["owner"] for x in r["stage_trace"]], ["llm_fixture"]+["python"]*5)
        self.assertEqual(r["llm_fixture_calls"], 1)
        self.assertEqual(r["get_fixture_calls"], 1)
        self.assertEqual(r["mcp_fixture_calls"], 5)
        self.assertEqual(r["fixture_ledger"]["post_markers"], 1)
        self.assertTrue(r["fixture_ledger"]["stopped"])
        self.assertEqual(r["synthetic_value"], 1234)
        self.assertEqual(len(r["scope_notes"]), 3)

    def test_model_only_ever_invoked_for_interpret(self):
        with patch.object(delegated.Driver, "protocol", autospec=True, side_effect=delegated.Driver.protocol) as protocol:
            r = run("total")
        self.assertEqual(r["status"], "answered")
        self.assertEqual(protocol.call_count, 1)
        self.assertEqual(protocol.call_args.args[1], "interpret")

    def test_bad_intent_stops_before_mcp(self):
        for case in ("subset", "wrong_date", "wrong_indicator", "wrong_territory", "clarify", "abstain"):
            with self.subTest(case=case):
                r = run(case)
                self.assertEqual(r["status"], "abstain")
                self.assertEqual(r["mcp_fixture_calls"], 0)
                self.assertEqual(r["python_stages_accepted"], 0)
                self.assertIsNone(r["synthetic_value"])

    def test_economic_identity_and_charge_gate(self):
        for case in ("wrong_model", "extra_nonzero"):
            with self.subTest(case=case):
                r = run(case)
                self.assertEqual(r["status"], "abstain")
                self.assertEqual(r["mcp_fixture_calls"], 0)
                self.assertTrue(r["fixture_ledger"]["scope_stopped"])

    def test_group_selection_covers_all_labels_and_parents(self):
        view = group_view()
        proposal = app.local_proposal("groups", view)
        self.assertEqual(len(proposal["selected_groups"]), 3)
        for candidate, row in zip(view["candidates"], proposal["selected_groups"]):
            self.assertEqual(row["group_ref"], candidate["ref"])
            self.assertEqual(row["table_ref"], candidate["parent_ref"])
            self.assertEqual(row["value_queries"], population.GROUP_CHOICES[candidate["label"]][1] or [])

    def test_local_group_ambiguity_fails_closed(self):
        for mutate in (lambda v: v["candidates"].pop(),
                       lambda v: v["candidates"][0].update(label="unknown"),
                       lambda v: v["candidates"][0].update(parent_ref="table_99999999"),
                       lambda v: v["candidates"].append(deepcopy(v["candidates"][0]))):
            view = group_view()
            mutate(view)
            with self.assertRaisesRegex(AdapterError, "local_selection_unverified"):
                app.local_proposal("groups", view)

    def test_incomplete_or_ambiguous_mcp_does_not_get_corrected(self):
        for case, calls in (("ambiguous_operation", 1), ("ambiguous_table", 2),
                            ("missing_group_data", 3), ("changed_group_label", 3),
                            ("ambiguous_value", 4), ("missing_value_group", 4)):
            with self.subTest(case=case):
                r = run(case)
                self.assertEqual(r["status"], "abstain")
                self.assertEqual(r["mcp_fixture_calls"], calls)
                self.assertEqual(r["llm_fixture_calls"], 1)
                self.assertIsNone(r["synthetic_value"])

    def test_bad_statistics_never_rendered(self):
        for case in ("wrong_source", "wrong_period", "wrong_unit", "wrong_quality", "wrong_categories", "wrong_value"):
            with self.subTest(case=case):
                r = run(case)
                self.assertEqual(r["status"], "abstain")
                self.assertEqual(r["mcp_fixture_calls"], 5)
                self.assertFalse(r["scope_notes"])
                self.assertIsNone(r["synthetic_value"])
                self.assertNotIn("respond", [x["stage"] for x in r["stage_trace"]])

    def test_projection_mismatch_aborts(self):
        original = app.local_proposal
        def wrong(stage, view):
            proposal = original(stage, view)
            if stage == "groups":
                proposal["selected_groups"].pop()
            return proposal
        with patch.object(app, "local_proposal", side_effect=wrong):
            r = run("total")
        self.assertEqual(r["reason"], "local_projection_mismatch")
        self.assertEqual(r["mcp_fixture_calls"], 3)
        self.assertIsNone(r["synthetic_value"])

    def test_production_runner_not_changed(self):
        self.assertEqual(eighth.EighthDriver.prompt_profile, "delegated-final-v2")
        self.assertNotEqual(app.PROFILE, eighth.EighthDriver.prompt_profile)
        self.assertFalse(hasattr(app, "migrate"))
        self.assertFalse(hasattr(app, "execute"))

    def test_diagnostics_no_model_text(self):
        result = run("inject_operation_queries")
        self.assertNotIn("fixture-private-text", json.dumps(result))
        self.assertFalse(result["spending_authorized"])


if __name__ == "__main__":
    unittest.main()
