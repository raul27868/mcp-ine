"""One-POST fixture economics, durability and immutable local sequence."""
import asyncio
import hashlib
import multiprocessing as mp
import os
import sqlite3
import unittest

from backend.agent.llm_adapter import Prepared, build_body
from backend.llm.agent_transport import wire_body
from backend.security.budget import BudgetDenied
from experiments import agent_durable_query as durable
from experiments import agent_metadata_adaptation as adapted
from experiments import agent_metadata_sync as sync
from experiments import agent_mcp_population as population
from experiments import agent_single_inference_budget as app
from experiments import agent_timing_rehearsal as timing


def run(case):
    return asyncio.run(app.run(case))


def anchored(lease, *, settle=False):
    body=wire_body(Prepared(None,"structured",build_body("interpret","structured",adapted.ROUTE,"fixture",{})),adapted.ROUTE)
    digest=hashlib.sha256(body).hexdigest()
    q=lease.observe(sync.fixture_payloads(app.BASELINE),digest,0)
    rid,_=durable.accounting.reserve(lease,"interpret",quote=q,input_bound=16000,output_bound=1500,request_hash=digest)
    lease.dispatch(rid,body,lambda _:None)
    c,g=adapted.responses("interpret",'{"content":"{}"}',"observed_shape")
    lease.record_completion(rid,c,semantic_valid=True)
    if settle:
        assert lease.settle(rid,g)["status"]=="settled"
    return rid,g


def interrupted_worker(root,nonce):
    lease=app.Lease(root,nonce,timing.Clock(),"success",grant=True)
    anchored(lease,settle=True)
    lease.mcp_attempt(population.REQUIRED[0])
    lease.local_complete("operations")
    lease.mcp_attempt(population.REQUIRED[1])
    os._exit(0)


class SingleBudgetTests(unittest.TestCase):
    def test_demo(self):
        r=app.demo()
        self.assertEqual(r["matched"],20)
        self.assertEqual(r["answered"],3)
        self.assertEqual(r["abstained"],17)
        self.assertEqual(r["network_calls"],0)
        self.assertFalse(r["real_ledger_used"])

    def test_success_one_inference_five_local(self):
        r=run("success")
        s=r["fixture_ledger"]
        self.assertEqual(s["spent_nano_usd"],app.BASELINE+app.COST)
        self.assertEqual(s["post_markers"],1)
        self.assertEqual(s["initial_observations"],1)
        self.assertEqual(s["local_stages"],list(app.STAGES))
        self.assertEqual(s["mcp_attempt_markers"],5)
        self.assertEqual(s["reserved_nano_usd"],app.HOLD)
        self.assertEqual(s["query_reserved_nano_usd"],0)
        self.assertTrue(r["retry_denied"])

    def test_preflight_faults_never_dispatch(self):
        for case in ("unexpected_usage","low_credit","changed_pricing","expired_authorization","stale_evidence"):
            with self.subTest(case=case):
                s=run(case)["fixture_ledger"]
                self.assertEqual(s["post_markers"],0)
                self.assertEqual(s["mcp_attempt_markers"],0)
                self.assertEqual(s["reserved_nano_usd"],app.HOLD)

    def test_post_ambiguity_retains_new_reservation(self):
        for case in ("ambiguous_post","lookup_unavailable","charge_mismatch","late_before_marker"):
            with self.subTest(case=case):
                r=run(case)
                self.assertEqual(r["status"],"abstain")
                self.assertEqual(r["fixture_ledger"]["query_reserved_nano_usd"],app.NEW_CAP)
                self.assertEqual(r["fixture_ledger"]["reserved_nano_usd"],app.HOLD+app.NEW_CAP)
                self.assertTrue(r["retry_denied"])

    def test_local_fault_keeps_settled_cost(self):
        for case in ("missing_group_data","wrong_value","local_failure","expired_after_mcp","expired_before_answer"):
            with self.subTest(case=case):
                r=run(case)
                self.assertEqual(r["status"],"abstain")
                self.assertEqual(r["fixture_ledger"]["query_spent_nano_usd"],app.COST)
                self.assertEqual(r["fixture_ledger"]["query_reserved_nano_usd"],0)
                self.assertIsNone(r["synthetic_value"])

    def test_terminal_aggregate_never_authorizes(self):
        for case,relation in (("success","exact_confirmed_total"),("terminal_lag","confirmed_prefix_lag"),
                              ("terminal_foreign","unexpected_usage"),("ambiguous_post","pending_or_unverified_cost")):
            with self.subTest(case=case):
                a=run(case)["terminal_aggregate"]
                self.assertEqual(a["relation"],relation)
                self.assertFalse(a["spending_authorized"])
                self.assertFalse(a["reservation_release_authorized"])

    def test_local_requires_confirmation_and_sequence(self):
        with app.Fixture(timing.Clock(),"success") as f:
            with f.lease(grant=True) as lease:
                with self.assertRaises(BudgetDenied): lease.mcp_attempt(population.REQUIRED[0])
                anchored(lease,settle=True)
                with self.assertRaises(BudgetDenied): lease.local_complete("operations")
                with self.assertRaises(BudgetDenied): lease.mcp_attempt(population.REQUIRED[1])
                lease.mcp_attempt(population.REQUIRED[0])
                with self.assertRaises(BudgetDenied): lease.mcp_attempt(population.REQUIRED[0])
                lease.local_complete("operations")
                with self.assertRaises(BudgetDenied): lease.local_complete("operations")

    def test_reject_second_reservation_and_sql_insert(self):
        with app.Fixture(timing.Clock(),"success") as f:
            with f.lease(grant=True) as lease:
                anchored(lease,settle=True)
                with self.assertRaises(BudgetDenied):
                    lease.observe(sync.fixture_payloads(app.BASELINE+app.COST),"a"*64,0)
                with self.assertRaises(sqlite3.IntegrityError):
                    with lease.budget.transaction() as db:
                        db.execute("INSERT INTO journal(id,stage,request_hash,state,input_bound,output_bound,created,quote_time) VALUES ('fake','operations','x','reserved',1,1,'t','t')")
                self.assertEqual(lease.snapshot()["post_markers"],1)

    def test_local_journal_immutable(self):
        with app.Fixture(timing.Clock(),"success") as f:
            with f.lease(grant=True) as lease:
                anchored(lease,settle=True)
                lease.mcp_attempt(population.REQUIRED[0])
                lease.local_complete("operations")
                for statement in ("DELETE FROM local_journal","DELETE FROM mcp_journal",
                                  "UPDATE observation SET observed=0","DELETE FROM journal","UPDATE journal SET stage='operations'"):
                    with self.assertRaises(sqlite3.IntegrityError):
                        with lease.budget.transaction() as db:
                            db.execute(statement)
            with f.lease() as lease:
                with self.assertRaises(BudgetDenied): lease.mcp_attempt(population.REQUIRED[1])
                self.assertEqual(lease.snapshot()["local_stages_completed"],1)

    def test_anchored_terminal_recovery_no_continuation(self):
        with app.Fixture(timing.Clock(),"success") as f:
            with f.lease(grant=True) as lease:
                rid,g=anchored(lease)
            with f.lease() as lease:
                self.assertEqual(lease.snapshot()["query_reserved_nano_usd"],app.NEW_CAP)
                r=lease.recover(rid,g)
                self.assertEqual(r["status"],"settled_stopped")
                self.assertFalse(r["proposal_may_continue"])
                s=lease.snapshot()
                self.assertEqual(s["query_spent_nano_usd"],app.COST)
                self.assertEqual(s["query_reserved_nano_usd"],0)
                self.assertEqual(s["reserved_nano_usd"],app.HOLD)
                self.assertEqual(s["mcp_attempt_markers"],0)
                with self.assertRaises(BudgetDenied): lease.mcp_attempt(population.REQUIRED[0])
            self.assertTrue(durable.denied_grant(f))

    def test_process_interruption_after_settlement_preserves_audit(self):
        with app.Fixture(timing.Clock(),"success") as f:
            child=mp.get_context("spawn").Process(target=interrupted_worker,args=(f.root,f.nonce))
            child.start()
            child.join(15)
            if child.is_alive():
                child.kill()
                child.join()
                self.fail("fixture child timed out")
            self.assertEqual(child.exitcode,0)
            with f.lease() as lease:
                s=lease.snapshot()
                self.assertEqual(s["closed_reason"],"interrupted")
                self.assertEqual(s["query_spent_nano_usd"],app.COST)
                self.assertEqual(s["local_stages_completed"],1)
                self.assertEqual(s["mcp_attempt_markers"],2)
                self.assertEqual(s["reserved_nano_usd"],app.HOLD)
            self.assertTrue(durable.denied_grant(f))

    def test_scope_and_phase_offline_only(self):
        self.assertFalse(hasattr(app,"execute"))
        self.assertFalse(hasattr(app,"migrate"))
        with app.Fixture(timing.Clock(),"success") as f:
            self.assertTrue(f.root.name.startswith("ine-durable-fixture-"))
            with f.lease(grant=True) as lease:
                self.assertEqual(lease.engine.cap,app.NEW_CAP)
                self.assertEqual(lease.engine.input_cap,16000)
                self.assertEqual(lease.engine.output_cap,1500)


if __name__=="__main__":
    unittest.main()
