"""Full synthetic history, no actual provider/network or private VPS files."""
from contextlib import closing
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from time import monotonic
import unittest
from unittest.mock import patch

from backend.security.budget import BudgetDenied
from backend.agent.llm_adapter import Prepared, build_body
from backend.llm.agent_transport import wire_body
from experiments import agent_semantic_live as live
from experiments import agent_semantic_runner as runner
from experiments import agent_metadata_sync as sync
from experiments import agent_metadata_adaptation as adapted
from experiments import agent_wire_integration as integration
from experiments import agent_durable_query as durable
from experiments import agent_tenth_query as tenth
from experiments.agent_benchmark_fixtures import model_proposals
from test_agent_tenth_query import fixture as ninth_fixture, permission as tenth_permission
import hashlib


def fixture(root):
    ninth_fixture(root)
    tenth.migrate(root,tenth.MIGRATE)
    with tenth.TenthLease(root,tenth_permission()) as lease:
        stamp=tenth.first.utc()
        body=wire_body(Prepared(None,"structured",build_body("interpret","structured",adapted.ROUTE,"fixture",{})),adapted.ROUTE)
        digest=hashlib.sha256(body).hexdigest()
        a,q=lease.observe("interpret",sync.fixture_payloads(tenth.HISTORY),stamp,digest)
        assert a["accepted"]
        rid,_=durable.accounting.reserve(lease,"interpret",quote=q,input_bound=16000,output_bound=1500,request_hash=digest)
        lease.stage_deadline=monotonic()+60
        lease.stage_quote_at=stamp
        c,g=adapted.responses("interpret",'{"content":"{}"}',"observed_shape")
        c["id"]=g["data"]["id"]="gen-fixture-tenth-archive"
        c["usage"].update(cost="0.000028296",prompt_tokens=531,completion_tokens=108,total_tokens=639)
        g["data"].update(total_cost="0.000028296",native_tokens_prompt=531,tokens_completion=110,native_tokens_completion=108)
        lease.dispatch(rid,body,lambda _:None)
        lease.record_completion(rid,c,semantic_valid=True)
        result=lease.settle(rid,g)
        assert result["proposal_may_continue"],result
        for tool,stage in zip(tenth.first.population.REQUIRED,tenth.deterministic.LOCAL_STAGES):
            lease.mcp_attempt(tool)
            lease.local_complete(stage)
    assert tenth.inspect(root)["spent_nano_usd"]==live.HISTORY


def permission(case="Q01"):
    return live.permission(case,tenth.first.utc(),monotonic(),live.consent(case))


def refresh(key,permit):
    assert key=="fixture-not-a-key"
    return sync.fixture_payloads(live.HISTORY),tenth.first.utc(),monotonic()


def wire(case="Q01",fault=None,proposal_case=None):
    raw=json.dumps({"role":"assistant","content":json.dumps(model_proposals()[proposal_case or case]),"tool_calls":[]})
    c,g=adapted.responses("interpret",raw,"observed_shape")
    c["id"]=g["data"]["id"]="gen-fixture-semantic-scope"
    return integration.ScriptedWire(c,g,fault)


class LiveSemanticTests(unittest.TestCase):
    def setUp(self):
        temp=TemporaryDirectory(prefix="ine-eighth-draft-")
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        fixture(self.root)

    def migrate(self,case="Q01"):
        return live.migrate(self.root,case,live.MIGRATE+" "+case)

    def run_case(self,case="Q01",fault=None,proposal_case=None,refresh_fn=refresh):
        w=wire(case,fault,proposal_case)
        result=live.run(self.root,permission(case),"fixture-not-a-key",factory=w,refresh=refresh_fn,pause=lambda _:None)
        return result,w

    def audit(self,usage):
        return live.audit(self.root,lambda:sync.fixture_payloads(usage)[0])

    def test_migration_and_archives(self):
        state=self.migrate()
        self.assertEqual((state["schema_version"],state["scope_state"],state["spent_nano_usd"],state["reserved_nano_usd"]), (11,"fresh",621744,1500000))
        with closing(sqlite3.connect(self.root/"budget.sqlite")) as db:
            self.assertEqual(len(live._rows(db,"local_journal_tenth")),5)
            self.assertEqual(live._rows(db,live.BINDING),[runner.request("Q01")[0]])
            for table in ("semantic_case_binding","journal_tenth"):
                with self.assertRaises(sqlite3.IntegrityError):
                    db.execute("DELETE FROM "+table)
        with self.assertRaises(BudgetDenied): self.migrate()

    def test_consent_case_and_old_permission(self):
        self.migrate()
        with self.assertRaises(BudgetDenied):
            live.permission("Q01",tenth.first.utc(),monotonic(),live.consent("Q04"))
        with self.assertRaises(BudgetDenied): live.Lease(self.root,permission("Q04"))
        with self.assertRaises(BudgetDenied): live.Lease(self.root,tenth_permission())
        self.assertEqual(live.inspect(self.root)["scope_state"],"fresh")

    def test_success_and_audit(self):
        self.migrate()
        r,w=self.run_case()
        self.assertEqual(r["status"],"matched_stopped",r)
        self.assertEqual(w.methods,["POST","GET"])
        self.assertEqual(r["ledger"]["spent_nano_usd"],655536)
        self.assertEqual(r["ledger"]["reserved_nano_usd"],1500000)
        self.assertTrue(self.audit(655536)["final_aggregate_matches_confirmed"])
        self.assertFalse(self.audit(live.HISTORY)["final_aggregate_matches_confirmed"])
        self.assertFalse(r["plan_released"])
        with self.assertRaises(BudgetDenied): live.Lease(self.root,permission())

    def test_mismatch_settles_without_release(self):
        self.migrate()
        r,w=self.run_case(proposal_case="Q04")
        self.assertEqual(r["status"],"blocked",r)
        self.assertEqual(r["settlement"],"settled_stopped")
        self.assertEqual(r["query_spent_nano_usd"],33792)
        self.assertFalse(r["plan_released"])

    def test_metadata_denied_no_post(self):
        self.migrate()
        def bad(key,p):
            return sync.fixture_payloads(live.HISTORY+1),tenth.first.utc(),monotonic()
        r,w=self.run_case(refresh_fn=bad)
        self.assertEqual(w.methods,[])
        self.assertEqual(r["ledger"]["scope_state"],"closed")
        self.assertEqual(r["ledger"]["spent_nano_usd"],live.HISTORY)

    def test_delayed_lookup(self):
        self.migrate("Q17")
        r,w=self.run_case("Q17",fault="delayed_lookup")
        self.assertEqual(r["status"],"matched_stopped",r)
        self.assertEqual(w.methods,["POST","GET","GET"])

    def test_ambiguous_post_holds(self):
        self.migrate()
        r,w=self.run_case(fault="post_timeout")
        self.assertEqual(w.methods,["POST"])
        self.assertEqual(r["ledger"]["reserved_nano_usd"],3000000)
        self.assertFalse(self.audit(live.HISTORY)["final_aggregate_matches_confirmed"])
        with self.assertRaises(BudgetDenied): live.Lease(self.root,permission())

    def test_lookup_recovery_terminal(self):
        self.migrate()
        r,w=self.run_case(fault="lookup_unavailable")
        self.assertEqual(w.methods.count("POST"),1)
        self.assertEqual(w.methods.count("GET"),7)
        self.assertEqual(r["ledger"]["reserved_nano_usd"],3000000)
        recovered=tenth.first._recover(self.root,lookup=lambda _:w.generation,lease_factory=live.Lease)
        self.assertEqual(recovered["status"],"settled_stopped",recovered)
        self.assertFalse(recovered["proposal_may_continue"])
        self.assertEqual(live.inspect(self.root)["reserved_nano_usd"],1500000)

    def test_execute_needs_consent_before_key(self):
        with patch.object(live,"PRIVATE",self.root),patch.object(live,"read_key") as key:
            with self.assertRaises(BudgetDenied): live.execute("Q01")
            key.assert_not_called()
        self.migrate()
        with patch.object(live,"PRIVATE",self.root),patch.object(live.sys.stdin,"isatty",return_value=True),patch.object(live.sys.stdout,"isatty",return_value=True),patch("builtins.input",return_value="NO"),patch("builtins.print"),patch.object(live,"read_key") as key:
            with self.assertRaises(BudgetDenied): live.execute("Q01")
            key.assert_not_called()

    def test_no_mcp_and_wrong_case_hash(self):
        self.migrate()
        with live.Lease(self.root,permission()) as lease:
            with self.assertRaises(BudgetDenied): lease.mcp_attempt("anything")
            with self.assertRaises(BudgetDenied): lease.observe("interpret",sync.fixture_payloads(live.HISTORY),tenth.first.utc(),runner.request("Q04")[0][2])
