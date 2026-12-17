from tempfile import TemporaryDirectory
from pathlib import Path
import hashlib
from time import monotonic
import unittest
from unittest.mock import Mock
from contextlib import closing
import sqlite3

from backend.agent.llm_adapter import Prepared, build_body
from backend.llm.agent_transport import wire_body
from backend.security.budget import BudgetDenied
from experiments import agent_metadata_sync as sync
from experiments import agent_fifth_query as fifth
from experiments import agent_first_query as first
from experiments import agent_production_gate as gate
from experiments import agent_durable_query as durable
from experiments import agent_metadata_adaptation as adapted
from test_agent_fifth_query import fixture, permission, payloads


class SyncTests(unittest.TestCase):
    def test_all_scenarios(self):
        r=sync.demo()
        self.assertEqual(r["matched"],r["scenarios"])
        self.assertEqual(r["post_attempts"],0)
        self.assertFalse(r["real_ledger_used"])

    def test_previous_checkpoint_only(self):
        for value,eligible in [(sync.PREVIOUS,True),(sync.PREVIOUS-1,False),(sync.PREVIOUS+1,False),
                               (sync.EXPECTED,False),(sync.EXPECTED+1,False)]:
            p=sync.fixture_payloads(value)
            a=sync.assess(p,sync.EXPECTED,sync.PREVIOUS)
            self.assertEqual(a["retry_eligible"],eligible)
            self.assertEqual(a["exact_match"],value==sync.EXPECTED)

    def test_no_rounding(self):
        p=sync.fixture_payloads(sync.EXPECTED)
        p[0]["data"]["usage"]="0.0002164801"
        a=sync.assess(p,sync.EXPECTED,sync.PREVIOUS)
        self.assertFalse(a["retry_eligible"])
        self.assertFalse(a["exact_match"])

    def test_cap_and_hold(self):
        p=sync.fixture_payloads(sync.PREVIOUS)
        p[0]["data"]["limit_remaining"]="0.011499999"
        a=sync.assess(p,sync.EXPECTED,sync.PREVIOUS)
        self.assertIn("key_remaining_covers_cap_and_hold",a["failed_checks"])
        self.assertFalse(a["retry_eligible"])

    def test_rates_diagnostic(self):
        p=sync.fixture_payloads(sync.PREVIOUS)
        rates=p[2]["data"]["endpoints"][0]["pricing"]
        rates["prompt"]="0.000000025"
        rates["request"]="0"
        a=sync.assess(p,sync.EXPECTED,sync.PREVIOUS)
        self.assertIn("historical_rate_fields_and_values_match",a["failed_checks"])
        self.assertEqual(a["changed_historical_rate_fields"],["prompt"])
        self.assertEqual(a["additional_rate_field_count"],1)
        self.assertFalse(a["retry_eligible"])

    def test_exact_cannot_bypass_other_checks(self):
        p=sync.fixture_payloads(sync.EXPECTED)
        p[0]["data"]["limit_reset"]="daily"
        a=sync.assess(p,sync.EXPECTED,sync.PREVIOUS)
        self.assertFalse(a["exact_match"])
        self.assertIn("key_nonrenewing",a["failed_checks"])

    def test_explicit_bad_prompt_limit(self):
        p=sync.fixture_payloads(sync.PREVIOUS)
        p[2]["data"]["endpoints"][0]["max_prompt_tokens"]=1000
        a=sync.assess(p,sync.EXPECTED,sync.PREVIOUS)
        self.assertIn("explicit_prompt_limit_valid_or_absent",a["failed_checks"])
        self.assertFalse(a["retry_eligible"])

    def test_old_evidence_not_renewed(self):
        p=sync.fixture_payloads(sync.PREVIOUS)
        time=[26]
        def pause(s): time[0]+=s
        def get(timeout):
            self.assertEqual(timeout,1)
            time[0]+=2
            return sync.fixture_payloads(sync.EXPECTED)[0]
        r=sync.synchronize(p,sync.EXPECTED,sync.PREVIOUS,evidence_start=0,authorization_deadline=180,
                          clock=lambda:time[0],pause=pause,key_get=get)
        self.assertEqual(r["status"],"insufficient_dispatch_window")
        self.assertFalse(r["ready"])

    def test_authorization_not_renewed(self):
        p=sync.fixture_payloads(sync.PREVIOUS)
        get=Mock()
        r=sync.synchronize(p,sync.EXPECTED,sync.PREVIOUS,evidence_start=150,authorization_deadline=180,
                          clock=lambda:150,pause=lambda _:None,key_get=get)
        self.assertEqual(r["status"],"insufficient_dispatch_window")
        get.assert_not_called()


class DiagnosticTests(unittest.TestCase):
    def setUp(self):
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        fixture(self.root)
        fifth.migrate(self.root,fifth.MIGRATE)

    def close_fifth(self):
        p=permission()
        with fifth.FifthLease(self.root,p) as lease:
            quote=gate._permission(payloads(187608),observed_at=first.utc(),metadata_started_at=first.utc(),
                  confirmation="fixture",expected_confirmation="fixture",history=187608).quote
            wire=wire_body(Prepared(None,"structured",build_body("interpret","structured",adapted.ROUTE,"fixture",{})),adapted.ROUTE)
            rid,_=durable.accounting.reserve(lease,"interpret",quote=quote,input_bound=16000,output_bound=1500,
                                            request_hash=hashlib.sha256(wire).hexdigest())
            lease.stage_deadline=monotonic()+60
            lease.stage_quote_at=first.utc()
            c,g=adapted.responses("interpret",'{"content":"{}"}',"observed_shape")
            c["id"]=g["data"]["id"]="gen-fixture-fifth-diagnostic"
            c["usage"].update(cost="0.000028872",prompt_tokens=531,completion_tokens=112,total_tokens=643)
            g["data"].update(total_cost="0.000028872",native_tokens_prompt=531,
                             tokens_completion=112,native_tokens_completion=112)
            lease.dispatch(rid,wire,lambda _:None)
            lease.record_completion(rid,c,semantic_valid=True)
            assert lease.settle(rid,g)["status"]=="settled"

    def test_fresh_no_get(self):
        get=Mock()
        with self.assertRaises(BudgetDenied): sync.diagnose(self.root,get)
        get.assert_not_called()

    def test_read_only(self):
        self.close_fifth()
        get=Mock(return_value=sync.fixture_payloads(sync.EXPECTED))
        r=sync.diagnose(self.root,get)
        get.assert_called_once_with()
        self.assertEqual(r["ledger"]["reserved_nano_usd"],1500000)
        self.assertTrue(r["ledger_unchanged"])
        self.assertTrue(r["current_metadata"]["exact_match"])
        self.assertFalse(r["original_metadata_failure_recoverable"])
        self.assertFalse(r["reservation_release_authorized"])

    def test_local_no_network(self):
        self.close_fifth()
        r=sync.diagnose(self.root)
        self.assertEqual(r["network_calls"],0)
        self.assertIsNone(r["current_metadata"])

    def test_tampered_anchor_blocked(self):
        self.close_fifth()
        with closing(sqlite3.connect(self.root/gate.DATABASE)) as db:
            db.execute("UPDATE journal SET semantic_ok=0")
            db.commit()
        get=Mock()
        with self.assertRaises(BudgetDenied): sync.diagnose(self.root,get)
        get.assert_not_called()
