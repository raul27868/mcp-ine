from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import unittest

from backend.llm.diagnostic_metadata import counter,completion_summary,label
from backend.security.budget import BudgetDenied
from experiments import agent_query_diagnostics as diag
from experiments import agent_production_gate as gate
from experiments import agent_durable_query as durable
from experiments import agent_first_query as first
from experiments import agent_wire_integration as integration


class DiagnosticsTests(unittest.TestCase):
    def setUp(self):
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        gate._fixture_ledger(self.root)
        gate.migrate(self.root,gate.MIGRATE_CONFIRM)

    def settle(self):
        now=datetime.now(timezone.utc)
        permit=gate.permission(gate._fixture_payloads(),observed_at=now,metadata_started_at=now,confirmation=gate.TRIAL_CONFIRM)
        with gate._ProductionLease(self.root,permit) as lease:
            rid,_=durable.accounting.reserve(lease,"interpret",quote=permit.quote,input_bound=16000,output_bound=1500)
            lease.mark_attempted(rid)
            c,g=durable.accounting.fixture("interpret",route=durable.CANDIDATE)
            lease.record_completion(rid,c,semantic_valid=True)
        first._recover(self.root,lookup=lambda _:g)
        return g

    def test_demo_exact_scenario(self):
        r=diag.demo()
        self.assertTrue(r["ledger_unchanged"])
        self.assertEqual(r["local"]["actual_nano_usd"],33792)
        self.assertIsNone(r["local"]["accounted_prompt"])
        self.assertTrue(r["generation"]["token_cost_scenarios_at_historical_rates"]["generation_native"]["matches_reported_cost_exactly"])
        self.assertFalse(r["generation"]["token_cost_match_proves_no_extra_charges"])
        self.assertFalse(r["spending_authorized"])

    def test_fresh_scope_denied_without_lookup(self):
        with self.assertRaises(BudgetDenied):
            diag.diagnose(self.root,lookup=lambda _:self.fail("network"))

    def test_inspection_no_network_and_no_id(self):
        g=self.settle()
        r=diag.diagnose(self.root)
        self.assertIsNone(r["generation"])
        self.assertEqual(r["network_calls"],0)
        self.assertNotIn(g["data"]["id"],json.dumps(r))

    def test_lookup_no_id_or_raw_metadata_output(self):
        g=self.settle()
        g["data"]["user_agent"]="sensitive-fixture"
        g["data"]["provider_responses"]={"body":"sensitive-fixture"}
        calls=[]
        r=diag.diagnose(self.root,lookup=lambda id:(calls.append(id),g)[1])
        self.assertEqual(calls,[g["data"]["id"]])
        self.assertNotIn("sensitive-fixture",json.dumps(r))
        self.assertNotIn(g["data"]["id"],json.dumps(r))
        self.assertTrue(r["ledger_unchanged"])
        self.assertTrue(r["generation"]["cost_matches_completion_exactly"])

    def test_mismatch_id_blocks(self):
        g=self.settle()
        g["data"]["id"]="gen-other"
        with self.assertRaises(BudgetDenied):
            diag.diagnose(self.root,lookup=lambda _:g)

    def test_cost_mismatch_not_authorized(self):
        g=self.settle()
        g["data"]["total_cost"]="0.01"
        r=diag.diagnose(self.root,lookup=lambda _:g)
        self.assertFalse(r["generation"]["cost_matches_completion_exactly"])
        self.assertFalse(r["policy_relaxed"])
        self.assertEqual(r["ledger"]["spent_nano_usd"],60960)

    def test_nullable_and_absent_distinct(self):
        g=self.settle()
        g["data"]["num_fetches"]=None
        del g["data"]["num_search_results"]
        r=diag.diagnose(self.root,lookup=lambda _:g)
        fields=r["generation"]["extra_fields"]
        self.assertEqual(fields["num_fetches"]["state"],"null")
        self.assertEqual(fields["num_search_results"]["state"],"absent")
        self.assertEqual(fields["num_media_prompt"]["state"],"zero")

    def test_no_invented_prompt_when_missing(self):
        g=self.settle()
        g["data"]["native_tokens_prompt"]=None
        r=diag.diagnose(self.root,lookup=lambda _:g)
        self.assertIsNone(r["generation"]["token_cost_scenarios_at_historical_rates"]["generation_native"])

    def test_validated_model_labels(self):
        self.assertEqual(label("qwen/qwen4-35b-a3b",model=True),"qwen/qwen4-35b-a3b")
        self.assertIsNone(label("sk-or-v1-fixture"))
        self.assertIsNone(label("https://example.com",model=True))
        self.assertIsNone(label("bad\nlabel"))

    def test_counter_rejects_bool_and_negative(self):
        self.assertEqual(counter({"x":True},"x")["state"],"invalid")
        self.assertEqual(counter({"x":-1},"x")["state"],"invalid")
        self.assertEqual(counter({},"x")["state"],"absent")

    def test_completion_summary_no_content(self):
        r=completion_summary({"id":"gen-secret","model":"fixture/model","provider":"Fixture","choices":[{"message":{"content":"private text"}}],
                              "usage":{"prompt_tokens":12,"completion_tokens":2,"total_tokens":14}})
        self.assertEqual(r["usage"]["prompt_tokens"]["value"],12)
        self.assertNotIn("private text",json.dumps(r))
        self.assertNotIn("gen-secret",json.dumps(r))
