import hashlib
import json
import subprocess
import sys
import unittest
from unittest.mock import patch

from backend.agent.contracts import ContractError
from experiments import agent_real_evaluation_plan as plan
from experiments import agent_semantic_runner as runner
from experiments import agent_query_budget as accounting
from experiments import agent_durable_query as durable


class SemanticRunnerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = runner.demo()

    def test_all_cases(self):
        self.assertEqual(self.report["matched"], 21)
        self.assertEqual(self.report["scenarios"], 21)

    def test_wire_packet(self):
        for case in plan.PILOT:
            binding, raw = runner.request(case)
            packet = plan.packet(case)
            self.assertEqual(binding, (case, packet["content_sha256"], hashlib.sha256(raw).hexdigest()))
            body = json.loads(raw)
            for key, value in packet["content"].items():
                self.assertEqual(body[key], value)
            self.assertEqual(body["model"], plan.MODEL)
            self.assertEqual(body["provider"]["only"], [plan.ROUTE])
            self.assertFalse(body["provider"]["allow_fallbacks"])
            self.assertEqual(body["max_tokens"], 1500)
            self.assertEqual(body["reasoning"], {"enabled":False})
            self.assertNotIn("tools", body)

    def test_no_later_or_holdout(self):
        for case in ("Q13", "Q02", "fake"):
            with self.assertRaises(ContractError):
                runner.request(case)

    def test_pins_failure(self):
        with patch.object(plan, "verify_pins", side_effect=ContractError("frozen_input_changed")):
            with self.assertRaises(ContractError):
                runner.request("Q01")

    def test_pilot_results(self):
        self.assertEqual([r["case"] for r in self.report["pilot"]], list(plan.PILOT))
        for r in self.report["pilot"]:
            self.assertTrue(r["contract_valid"])
            self.assertTrue(r["semantic_match"])
            self.assertEqual(r["settlement"], "settled")
            self.assertEqual(r["fixture_ledger"]["query_spent_nano_usd"], 33792)
            self.assertEqual(r["fixture_ledger"]["reserved_nano_usd"], 0)

    def test_semantic_mismatch_settles_without_release(self):
        r = self.report["faults"]["semantic_mismatch"]
        self.assertTrue(r["contract_valid"])
        self.assertFalse(r["semantic_match"])
        self.assertEqual(r["settlement"], "settled_stopped")
        self.assertEqual(r["fixture_ledger"]["query_spent_nano_usd"], 33792)

    def test_no_retry_after_failed_post(self):
        for fault in ("post_timeout", "post_redirect", "bad_json"):
            r = self.report["faults"][fault]
            self.assertEqual(r["fixture_post_attempts"], 1)
            self.assertEqual(r["fixture_get_attempts"], 0)
            self.assertEqual(r["fixture_ledger"]["reserved_nano_usd"], runner.CAP)

    def test_lookup_retries_only_404(self):
        f = self.report["faults"]
        self.assertEqual(f["lookup_unavailable"]["fixture_get_attempts"], 7)
        self.assertEqual(f["lookup_error"]["fixture_get_attempts"], 1)
        self.assertEqual([r["http_status"] for r in f["delayed_lookup"]["lookup_trace"]], [404,200])
        self.assertEqual(f["lookup_unavailable"]["fixture_ledger"]["reserved_nano_usd"], runner.CAP)

    def test_economic_mismatch_not_accepted(self):
        for fault in ("wrong_generation_model","unrelated_tokens","native_bound_exceeded","charge_mismatch","extra_nonzero"):
            self.assertEqual(self.report["faults"][fault]["status"],"blocked")

    def test_no_authorization_or_raw_proposal(self):
        for r in self.report["pilot"]+list(self.report["faults"].values()):
            self.assertEqual(r["fixture_post_attempts"],1)
            self.assertEqual(r["fixture_ledger"]["scope_state"],"closed")
            self.assertTrue(r["fixture_ledger"]["stopped"])
            self.assertTrue(r["fixture_connections_closed"])
            for key in ("real_ledger_used","spending_authorized","live_ready","proposal_retained",
                        "plan_released","aggregate_verified","exact_route_verified","maximum_real_cost_verified"):
                self.assertFalse(r[key])
            for key in ("network_calls","real_llm_calls","real_mcp_calls"):
                self.assertEqual(r[key],0)

    def reserve(self, lease, digest, **overrides):
        params=dict(quote=accounting.quote(model=plan.MODEL,input_per_million="0.03",
                    output_per_million="0.20",extra_upper_usd="0.00072"),
                    input_bound=16000,output_bound=1500,request_hash=digest)
        params.update(overrides)
        return accounting.reserve(lease,"interpret",**params)

    def test_wrong_hash_denied(self):
        with runner.SemanticFixture("Q01") as f, f.lease(grant=True) as lease:
            with self.assertRaises(durable.BudgetDenied):
                self.reserve(lease,"0"*64)

    def test_second_reservation_denied(self):
        with runner.SemanticFixture("Q01") as f, f.lease(grant=True) as lease:
            self.reserve(lease,f.binding[2])
            with self.assertRaises(durable.BudgetDenied):
                self.reserve(lease,f.binding[2])

    def test_closed_permit_not_reusable(self):
        with runner.SemanticFixture("Q01") as f:
            with f.lease(grant=True):
                pass
            with self.assertRaises(durable.BudgetDenied):
                f.lease(grant=True)

    def test_execute_disabled(self):
        p=subprocess.run([sys.executable,"-m","experiments.agent_semantic_runner","--execute"],
                         capture_output=True,text=True)
        self.assertEqual(p.returncode,1)
        self.assertEqual(json.loads(p.stdout)["status"],"production_disabled")
        self.assertEqual(json.loads(p.stdout)["post_attempts"],0)
