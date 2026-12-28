"""Successive permits with a synthetic reconstruction of the Q01 checkpoint."""
from contextlib import closing
import sqlite3
import json
from time import monotonic
import unittest
from unittest.mock import patch
from synthetic_checkpoint import SyntheticCheckpointMixin

from backend.security.budget import BudgetDenied
from experiments import agent_semantic_sequence as seq
from experiments import agent_semantic_live as live
from experiments import agent_metadata_sync as sync
from experiments import agent_tenth_query as tenth
from test_agent_semantic_live import fixture as v10_fixture, permission, wire, refresh


def fixture(root):
    v10_fixture(root)
    live.migrate(root,"Q01",live.MIGRATE+" Q01")
    w=wire("Q01")
    w.completion["id"]=w.generation["data"]["id"]="gen-fixture-q01"
    w.completion["usage"].update(cost="0.000051360",prompt_tokens=1420,completion_tokens=120,total_tokens=1540)
    w.generation["data"].update(total_cost="0.000051360",native_tokens_prompt=1420,
                                tokens_completion=120,native_tokens_completion=120)
    r=live.run(root,permission("Q01"),"fixture-not-a-key",factory=w,refresh=refresh,pause=lambda _:None)
    assert r["status"]=="matched_stopped",r
    assert r["ledger"]["spent_nano_usd"]==673104,r


class SequenceTests(SyntheticCheckpointMixin, unittest.TestCase):
    fixture_builder = staticmethod(fixture)

    def prepare(self,case,observed=None):
        value=seq.inspect(self.root)["spent_nano_usd"] if observed is None else observed
        return seq.prepare(self.root,case,seq.PREPARE+" "+case,lambda:sync.fixture_payloads(value)[0])

    def run_case(self,case,fault=None,proposal_case=None,gen=None,observed=None,transform=None):
        baseline=seq.inspect(self.root)["baseline_nano_usd"]
        w=wire(case,fault,proposal_case)
        if transform is not None: transform(w)
        w.completion["id"]=w.generation["data"]["id"]=gen or "gen-fixture-"+case.lower()
        def fresh(key,p):
            return sync.fixture_payloads(baseline if observed is None else observed),tenth.first.utc(),monotonic()
        r=seq.run(self.root,permission(case),"fixture-not-a-key",factory=w,refresh=fresh,pause=lambda _:None)
        return r,w

    def test_prepare_preserves_q01(self):
        r=self.prepare("Q17")
        self.assertEqual((r["schema_version"],r["case"],r["scope_state"],r["spent_nano_usd"],r["reserved_nano_usd"]),
                         (12,"Q17","fresh",673104,1500000))
        self.assertEqual(r["archived_cases"],["Q01"])
        self.assertEqual(r["post_markers"],0)
        with closing(sqlite3.connect(self.root/"budget.sqlite")) as db:
            self.assertEqual(seq._rows(db,"semantic_case_binding_q01")[0][0],"Q01")
            self.assertEqual(len(seq._rows(db,"journal_q01")),1)
            for table in ("journal_q01","semantic_transition","semantic_case_binding_q01"):
                with self.assertRaises(sqlite3.IntegrityError): db.execute("DELETE FROM "+table)

    def test_skip_replay_and_prior_lag_rejected(self):
        with self.assertRaises(BudgetDenied): self.prepare("Q19")
        with self.assertRaises(BudgetDenied): self.prepare("Q01")
        with self.assertRaises(BudgetDenied): self.prepare("Q17",621744)
        self.assertEqual(seq.inspect(self.root)["schema_version"],11)
        self.assertFalse(seq._backup(self.root,"Q01").exists())
        self.prepare("Q17")
        with self.assertRaises(BudgetDenied): self.prepare("Q17")
        with self.assertRaises(BudgetDenied): self.prepare("Q19")

    def test_old_permission_and_mcp_denied(self):
        self.prepare("Q17")
        with self.assertRaises(BudgetDenied): seq.Lease(self.root,permission("Q01"))
        with seq.Lease(self.root,permission("Q17")) as lease:
            with self.assertRaises(BudgetDenied): lease.mcp_attempt("anything")
        with self.assertRaises(BudgetDenied): seq.Lease(self.root,permission("Q17"))

    def test_full_sequence(self):
        expected=673104
        for case in seq.ORDER[1:]:
            state=self.prepare(case)
            self.assertEqual(state["baseline_nano_usd"],expected)
            r,w=self.run_case(case)
            self.assertEqual(r["status"],"matched_stopped",r)
            self.assertEqual(w.methods,["POST","GET"])
            expected+=33792
            self.assertEqual(r["ledger"]["spent_nano_usd"],expected)
            self.assertTrue(seq.audit(self.root,lambda:sync.fixture_payloads(expected)[0])["final_aggregate_matches_confirmed"])
        self.assertIsNone(seq.inspect(self.root)["next_case"])
        self.assertEqual(seq.inspect(self.root)["archived_cases"],list(seq.ORDER[:-1]))

    def test_pending_blocks_next(self):
        self.prepare("Q17")
        r,w=self.run_case("Q17",fault="post_timeout")
        self.assertEqual(w.methods,["POST"])
        self.assertEqual(r["ledger"]["reserved_nano_usd"],3000000)
        with self.assertRaises(BudgetDenied): self.prepare("Q19")

    def test_semantic_mismatch_can_advance(self):
        self.prepare("Q17")
        r,w=self.run_case("Q17",proposal_case="Q04")
        self.assertEqual(r["settlement"],"settled_stopped")
        self.assertEqual(r["query_spent_nano_usd"],33792)
        self.assertFalse(r["semantic_match"])
        self.assertFalse(r["plan_released"])
        state=self.prepare("Q19")
        self.assertEqual(state["scope_state"],"fresh")
        self.assertEqual(state["case_results"][-2]["settlement"],"settled_stopped")
        self.assertFalse(state["case_results"][-2]["journal_semantic_accepted"])
        self.assertTrue(state["case_results"][-2]["aggregate_audited_for_transition"])

    def test_contract_rejected_can_advance_only_after_exact_audit(self):
        self.prepare("Q17")
        def invalid_terminal(w):
            msg=w.completion["choices"][0]["message"]
            proposal=json.loads(msg["content"])
            proposal["indicator"]="unemployment_rate"
            msg["content"]=json.dumps(proposal)
            w.completion["usage"].update(cost="0.000045960",prompt_tokens=1195,
                                        completion_tokens=120,total_tokens=1315)
            w.generation["data"].update(total_cost="0.000045960",native_tokens_prompt=1195,
                                        tokens_completion=120,native_tokens_completion=120)
        r,w=self.run_case("Q17",transform=invalid_terminal)
        self.assertEqual((r["reason"],r["contract_valid"],r["semantic_match"]),
                         ("terminal_query_fields",False,False))
        self.assertEqual(r["ledger"]["spent_nano_usd"],719064)
        self.assertEqual(r["ledger"]["reserved_nano_usd"],1500000)
        self.assertEqual(w.methods,["POST","GET"])
        with self.assertRaises(BudgetDenied): self.prepare("Q19",673104)
        self.assertFalse(seq._backup(self.root,"Q17").exists())
        with closing(sqlite3.connect(self.root/"budget.sqlite")) as db:
            prior=seq._rows(db,"journal")
        state=self.prepare("Q19")
        self.assertEqual((state["case"],state["scope_state"],state["post_markers"],
                          state["spent_nano_usd"],state["reserved_nano_usd"]),
                         ("Q19","fresh",0,719064,1500000))
        with closing(sqlite3.connect(self.root/"budget.sqlite")) as db:
            self.assertEqual(seq._rows(db,"journal_q17"),prior)
            with self.assertRaises(sqlite3.IntegrityError):
                db.execute("UPDATE journal_q17 SET semantic_ok=1")
        self.assertFalse(seq.inspect(self.root)["case_results"][-2]["journal_semantic_accepted"])
        self.run_case("Q19")
        self.prepare("Q04")  # recursive verification of the failed Q17 archive
        self.assertFalse(seq.inspect(self.root)["case_results"][1]["journal_semantic_accepted"])

    def test_semantic_and_economic_failure_blocks_next(self):
        self.prepare("Q17")
        def wrong_generation_identity(w):
            w.generation["data"]["provider_name"]="Other"
        r,w=self.run_case("Q17",proposal_case="Q04",transform=wrong_generation_identity)
        self.assertEqual(r["settlement"],"settled_stopped")
        self.assertIn("identity_mismatch",r["issues"])
        self.assertIn("invalid_proposal_or_usage",r["issues"])
        with self.assertRaises(BudgetDenied): self.prepare("Q19")
        self.assertFalse(seq._backup(self.root,"Q17").exists())

    def test_replayed_generation_blocked(self):
        self.prepare("Q17")
        r,w=self.run_case("Q17",gen="gen-fixture-q01")
        self.assertEqual(r["status"],"blocked")
        self.assertEqual(w.methods,["POST"])
        self.assertEqual(r["ledger"]["reserved_nano_usd"],3000000)

    def test_initial_metadata_mismatch_no_post(self):
        self.prepare("Q17")
        r,w=self.run_case("Q17",observed=621744)
        self.assertEqual(w.methods,[])
        self.assertEqual(r["ledger"]["scope_state"],"closed")

    def test_backup_tamper_detected(self):
        self.prepare("Q17")
        with open(seq._backup(self.root,"Q01"),"ab") as f: f.write(b"x")
        with self.assertRaises(BudgetDenied): seq.inspect(self.root)

    def test_consent_before_key(self):
        self.prepare("Q17")
        with patch.object(seq,"PRIVATE",self.root),patch.object(seq.sys.stdin,"isatty",return_value=True),patch.object(seq.sys.stdout,"isatty",return_value=True),patch("builtins.input",return_value="NO"),patch("builtins.print"),patch.object(seq,"read_key") as key:
            with self.assertRaises(BudgetDenied): seq.execute("Q17")
            key.assert_not_called()
