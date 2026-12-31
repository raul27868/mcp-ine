"""A.5.6A: full synthetic v12 chain, never reads a real ledger."""
from contextlib import closing
from dataclasses import replace
from datetime import timedelta
import json
from pathlib import Path
import socket
import sqlite3
from tempfile import TemporaryDirectory
from time import monotonic
import unittest
from unittest.mock import patch

from backend.security.budget import Budget, BudgetDenied
from experiments import agent_semantic_candidate_wire as wire
from experiments import agent_semantic_candidate_successor as successor
from experiments import agent_semantic_sequence as seq
from experiments import agent_metadata_sync as sync
from experiments.agent_benchmark_fixtures import model_proposals
from synthetic_checkpoint import SyntheticCheckpointMixin
from test_agent_semantic_sequence import fixture as q01_fixture
from test_agent_semantic_live import permission, wire as old_wire


def full_v12(root):
    """Fabricated calls reproduce reported costs and verdict flags, not lost proposals."""
    q01_fixture(root)
    baseline=673104
    for case,cost,match in zip(successor.ORDER[1:],successor.COSTS[1:],successor.MATCHES[1:]):
        seq.prepare(root,case,seq.PREPARE+" "+case,lambda:sync.fixture_payloads(baseline)[0])
        fake=old_wire(case,proposal_case=None if match else "Q01" if case=="Q04" else "Q04")
        fake.completion["id"]=fake.generation["data"]["id"]="gen-fixture-original-"+case.lower()
        p,c=cost//24-6*120,120
        amount=f"0.{cost:09d}"
        fake.completion["usage"].update(cost=amount,prompt_tokens=p,completion_tokens=c,total_tokens=p+c)
        fake.generation["data"].update(total_cost=amount,native_tokens_prompt=p,
                                        tokens_completion=c,native_tokens_completion=c)
        def fresh(key,permit):
            assert key=="fixture-not-a-key"
            return sync.fixture_payloads(baseline),seq.tenth.first.utc(),monotonic()
        result=seq.run(root,permission(case),"fixture-not-a-key",factory=fake,refresh=fresh,pause=lambda _:None)
        baseline+=cost
        assert result["ledger"]["spent_nano_usd"]==baseline,result
        assert result["semantic_match"]==match,result
    assert seq.inspect(root)["spent_nano_usd"]==successor.HISTORICAL


class WireTests(unittest.TestCase):
    def test_six_frozen_wires(self):
        manifest,digest=wire.verify_manifest()
        self.assertEqual(len(manifest["cases"]),6)
        self.assertEqual(len(digest),64)
        self.assertTrue(manifest["equal_except_system_suffix"])
        for case in successor.ORDER:
            with self.subTest(case=case):
                binding,raw=wire.request(case)
                old_binding,old_raw=seq.runner.request(case)
                old,new=json.loads(old_raw),json.loads(raw)
                self.assertEqual(new["messages"][0]["content"],old["messages"][0]["content"]+wire.candidate.SUFFIX)
                new["messages"][0]["content"]=old["messages"][0]["content"]
                self.assertEqual(old,new)
                self.assertNotEqual(binding,old_binding)
    def test_manifest_tamper(self):
        with TemporaryDirectory() as d:
            p=Path(d)/"manifest.json"
            data=wire.build_manifest()
            data["cases"][0]["candidate_wire_sha256"]="0"*64
            p.write_text(json.dumps(data))
            with patch.object(wire,"MANIFEST",p):
                with self.assertRaises((ValueError,RuntimeError)): wire.verify_manifest()


class SuccessorTests(SyntheticCheckpointMixin, unittest.TestCase):
    fixture_builder=staticmethod(full_v12)

    def setUp(self):
        super().setUp()
        # Copy generated fixture only; constructor has no external path or network.
        import shutil
        self.network=patch.object(socket.socket,"connect",side_effect=AssertionError("network forbidden"))
        self.network.start()
        self.addCleanup(self.network.stop)
        self.s=successor.SyntheticSuccessor(lambda root:shutil.copytree(self.root,root,dirs_exist_ok=True))
        self.addCleanup(self.s.temp.cleanup)

    def run_case(self,case="Q01",**kwargs):
        return self.s.run(self.s.permit(case),**kwargs)

    def test_all_six(self):
        old=self.s.sources.copy()
        for i,case in enumerate(successor.ORDER):
            if i: self.s.prepare(case)
            r=self.run_case(case)
            self.assertEqual(r["status"],"matched_stopped",r)
            self.assertTrue(r["aggregate_audited"])
            self.assertEqual((r["fixture_post_attempts"],r["fixture_get_attempts"]),(1,1))
            self.assertEqual(r["fixture_ledger"]["spent_nano_usd"],successor.HISTORICAL+(i+1)*33792)
            self.assertEqual(r["fixture_ledger"]["historical_hold_nano_usd"],successor.HOLD)
            for flag in ("network_calls","real_llm_calls","real_mcp_calls","spending_authorized","live_ready","ledger_used"):
                self.assertFalse(r[flag])
        self.assertTrue(self.s.inspect()["complete"])
        self.assertIsNone(self.s.inspect()["next_case"])
        self.assertEqual(successor._fingerprints(self.s.root),old)
        self.assertEqual(seq.inspect(self.s.root)["schema_version"],12)

    def test_old_authority_closed_and_common_lock(self):
        with self.assertRaises(BudgetDenied): seq.Lease(self.s.root,permission("Q10"))
        with self.assertRaises(BudgetDenied): seq.prepare(self.s.root,"Q17",seq.PREPARE+" Q17",lambda:sync.fixture_payloads(successor.HISTORICAL)[0])
        with self.assertRaises(BudgetDenied): Budget(self.s.root/seq.gate.DATABASE).reserve(1,authorized=True,provider_remaining=100)
        p=self.s.permit("Q01")
        with successor._Lease(self.s,p) as lease:
            with self.assertRaises((BudgetDenied,BlockingIOError)): self.s.permit("Q01")
            with self.assertRaises((BudgetDenied,BlockingIOError)):
                with seq.live._lock(self.s.root): pass
            with self.assertRaises(BudgetDenied): lease.mcp_attempt("anything")
        with self.assertRaises(BudgetDenied): self.s.run(p)

    def test_skip_replay_binding_and_stale(self):
        with self.assertRaises(BudgetDenied): self.s.prepare("Q17")
        with self.assertRaises(BudgetDenied): self.s.permit("Q17")
        p=self.s.permit("Q01")
        with self.assertRaises(BudgetDenied): self.s.run(replace(p,scope_nonce="unknown"))
        with self.assertRaises(BudgetDenied): self.s.run(replace(p,binding=p.binding[:-1]+("0"*64,)))
        with self.assertRaises(BudgetDenied): self.s.run(replace(p,expires_at=p.observed_at-timedelta(seconds=1)))
        self.assertEqual(self.s.inspect()["post_markers"],0)
        self.s.run(p)
        with self.assertRaises(BudgetDenied): self.s.run(p)
        self.s.prepare("Q17")
        with self.assertRaises(BudgetDenied): self.s.run(p)

    def test_terminal_failure_diagnostic_and_transition(self):
        self.run_case()
        self.s.prepare("Q17")
        proposal=model_proposals()["Q17"]
        proposal["indicator"]="unemployment_rate"
        r=self.run_case("Q17",proposal=proposal)
        self.assertEqual(r["status"],"semantic_failed_stopped",r)
        self.assertEqual(r["reason"],"terminal_query_fields")
        self.assertEqual(r["contract_diagnostic"]["status"],"available")
        self.assertNotIn("unemployment_rate",json.dumps(r))
        self.s.prepare("Q19")
        self.assertEqual(self.s.inspect()["audited_cases"],["Q01","Q17"])

    def test_period_failure(self):
        for i,c in enumerate(successor.ORDER[:3]):
            if i:self.s.prepare(c)
            self.run_case(c)
        self.s.prepare("Q04")
        proposal=model_proposals()["Q04"]
        proposal["periods"][0]["value"]="2025T1"
        r=self.run_case("Q04",proposal=proposal)
        self.assertEqual(r["reason"],"period_format",r)
        self.assertTrue(r["aggregate_audited"])
        self.assertNotIn("2025T1",json.dumps(r))

    def test_audit_delta_blocks(self):
        r=self.run_case(audit_delta=1)
        self.assertFalse(r["aggregate_audited"])
        self.assertEqual(r["fixture_ledger"]["query_reserved_nano_usd"],0)
        with self.assertRaises(BudgetDenied): self.s.prepare("Q17")

    def test_ambiguous_post_retains_hold(self):
        r=self.run_case(fault="post_timeout")
        self.assertEqual(r["fixture_post_attempts"],1)
        self.assertEqual(r["fixture_get_attempts"],0)
        self.assertEqual(r["fixture_ledger"]["reserved_nano_usd"],2*successor.HOLD)
        self.assertFalse(r["aggregate_audited"])
        with self.assertRaises(BudgetDenied): self.s.prepare("Q17")

    def test_wrong_identity_blocks(self):
        r=self.run_case(fault="wrong_generation_model")
        self.assertFalse(r["aggregate_audited"])
        with self.assertRaises(BudgetDenied): self.s.prepare("Q17")

    def test_semantic_and_economic_failure_blocks(self):
        r=self.run_case(fault="wrong_generation_model",proposal=model_proposals()["Q04"])
        self.assertFalse(r["aggregate_audited"])
        self.assertFalse(r["semantic_match"])
        with self.assertRaises(BudgetDenied): self.s.prepare("Q17")

    def test_charge_mismatch_holds(self):
        r=self.run_case(fault="charge_mismatch")
        self.assertEqual(r["fixture_ledger"]["reserved_nano_usd"],2*successor.HOLD)
        self.assertFalse(r["aggregate_audited"])

    def test_generation_replay(self):
        r=self.run_case(generation="gen-fixture-original-q10")
        self.assertEqual(r["fixture_post_attempts"],1)
        self.assertEqual(r["fixture_ledger"]["reserved_nano_usd"],2*successor.HOLD)
        self.assertFalse(r["aggregate_audited"])

    def test_candidate_generation_replay(self):
        self.run_case()
        self.s.prepare("Q17")
        r=self.run_case("Q17",generation="gen-fixture-candidate-q01")
        self.assertFalse(r["aggregate_audited"])
        self.assertEqual(r["fixture_ledger"]["reserved_nano_usd"],2*successor.HOLD)

    def test_metadata_lag(self):
        metadata=sync.fixture_payloads(successor.HISTORICAL-1)
        r=self.run_case(metadata=metadata)
        self.assertEqual(r["fixture_post_attempts"],0)
        self.assertFalse(r["aggregate_audited"])
        self.assertEqual(r["fixture_ledger"]["scope_state"],"closed")

    def test_changed_route_no_post(self):
        metadata=sync.fixture_payloads(successor.HISTORICAL)
        metadata[2]["data"]["endpoints"][0]["tag"]="other/route"
        r=self.run_case(metadata=metadata)
        self.assertEqual(r["fixture_post_attempts"],0)
        self.assertFalse(r["aggregate_audited"])

    def test_expired_actual_permission(self):
        p=self.s.permit("Q01")
        with self.assertRaises(BudgetDenied): self.s.permit("Q01")
        with patch.object(seq.tenth,"time_left",return_value=-1):
            with self.assertRaises(BudgetDenied): self.s.run(p)
        self.assertEqual(self.s.inspect()["post_markers"],0)

    def test_durable_marker_precedes_post(self):
        original=successor.integration.ScriptedWire.__call__
        seen=[]
        def factory(fake,*args,**kwargs):
            if not fake.methods:
                with closing(sqlite3.connect(self.s.path)) as db:
                    seen.append(db.execute("SELECT state,attempted FROM journal").fetchone())
            return original(fake,*args,**kwargs)
        with patch.object(successor.integration.ScriptedWire,"__call__",factory):
            self.assertTrue(self.run_case()["aggregate_audited"])
        self.assertEqual(len(seen),1)
        self.assertEqual(seen[0][0],"attempted")
        self.assertIsNotNone(seen[0][1])

    def test_cost_overrun_stops_but_records_charge(self):
        r=self.run_case(fault="cost_overrun")
        self.assertFalse(r["aggregate_audited"])
        self.assertEqual(r["fixture_ledger"]["spent_nano_usd"],successor.HISTORICAL+1500001)
        with self.assertRaises(BudgetDenied): self.s.prepare("Q17")

    def test_invalid_usage_not_semantic_only(self):
        r=self.run_case(fault="invalid_usage")
        self.assertFalse(r["evaluable"])
        self.assertFalse(r["aggregate_audited"])
        with self.assertRaises(BudgetDenied): self.s.prepare("Q17")

    def test_native_bound_exceeded(self):
        r=self.run_case(fault="native_bound_exceeded")
        self.assertFalse(r["aggregate_audited"])
        with self.assertRaises(BudgetDenied): self.s.prepare("Q17")

    def test_diagnostic_failure_does_not_change_verdict(self):
        self.run_case()
        self.s.prepare("Q17")
        bad=model_proposals()["Q17"]
        bad["indicator"]="unemployment_rate"
        with patch.object(wire.candidate.diag,"diagnose",side_effect=RuntimeError("not retained")):
            r=self.run_case("Q17",proposal=bad)
        self.assertTrue(r["aggregate_audited"])
        self.assertEqual(r["reason"],"terminal_query_fields")
        self.assertEqual(r["contract_diagnostic"]["status"],"unavailable")

    def test_lock_replacement_denied(self):
        lock=self.s.root/seq.gate.LOCK
        tmp=lock.with_name("old-lock")
        lock.rename(tmp)
        lock.touch(mode=0o600)
        with self.assertRaises(BudgetDenied): self.s.inspect()

    def test_candidate_archive_call_day_tamper(self):
        self.run_case()
        self.s.prepare("Q17")
        with closing(sqlite3.connect(self.s.path)) as db:
            db.execute("UPDATE calls SET day='1999-01-01' WHERE id IN (SELECT id FROM journal_candidate_q01)")
            db.commit()
        with self.assertRaises(BudgetDenied): self.s.inspect()

    def test_unavailable_generation_bounded(self):
        r=self.run_case(fault="lookup_unavailable")
        self.assertEqual((r["fixture_post_attempts"],r["fixture_get_attempts"]),(1,7))
        self.assertFalse(r["aggregate_audited"])
        self.assertEqual(r["fixture_ledger"]["reserved_nano_usd"],2*successor.HOLD)

    def test_delayed_generation(self):
        r=self.run_case(fault="delayed_lookup")
        self.assertEqual((r["fixture_post_attempts"],r["fixture_get_attempts"]),(1,2))
        self.assertTrue(r["aggregate_audited"])

    def test_immutable_history_and_tamper_detection(self):
        with closing(sqlite3.connect(self.s.path)) as db:
            for t in ("journal_q10","candidate_series","candidate_bindings"):
                with self.assertRaises(sqlite3.IntegrityError): db.execute("DELETE FROM "+t)
            db.execute("UPDATE calls SET actual=actual+1 WHERE actual IS NOT NULL")
            db.commit()
        with self.assertRaises(BudgetDenied): self.s.inspect()

    def test_source_tamper(self):
        with open(seq._backup(self.s.root,"Q01"),"ab") as stream: stream.write(b"x")
        with self.assertRaises(BudgetDenied): self.s.inspect()


if __name__=="__main__":
    unittest.main()
