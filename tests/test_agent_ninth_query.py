"""D.3.20: ninth runner with synthetic full historical chain; no real network."""
import asyncio
from contextlib import closing, asynccontextmanager
import hashlib
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from time import monotonic
from types import SimpleNamespace
import unittest
from unittest.mock import patch, AsyncMock

from backend.agent.llm_adapter import Prepared, build_body
from backend.llm.agent_transport import wire_body
from backend.security.budget import BudgetDenied
from experiments import agent_ninth_query as ninth
from experiments import agent_eighth_query as eighth
from experiments import agent_first_query as first
from experiments import agent_deferred_economics as deferred
from experiments import agent_durable_query as durable
from experiments import agent_metadata_adaptation as adapted
from experiments import agent_metadata_sync as sync
from experiments import agent_wire_integration as integration
from experiments import agent_delegated_flow as delegated
from experiments import agent_deterministic_flow as deterministic
from experiments import agent_mcp_population as population
from test_agent_eighth_query import fixture as seventh_fixture, permission as eighth_permission


def fixture(root):
    seventh_fixture(root)
    eighth.migrate(root,eighth.MIGRATE)
    costs=(27720,23328,23592,35112)
    inputs=(531,474,527,683)
    outputs=(104,83,76,130)
    observed=(454536,454536,482256,482256)
    with eighth.EighthLease(root,eighth_permission()) as lease:
        for i,stage in enumerate(eighth.STAGES[:4]):
            stamp=first.utc()
            body=wire_body(Prepared(None,"structured",build_body(stage,"structured",adapted.ROUTE,"fixture",{})),adapted.ROUTE)
            digest=hashlib.sha256(body).hexdigest()
            a,q=lease.observe(stage,sync.fixture_payloads(observed[i]),stamp,digest)
            assert a["accepted"]
            rid,_=durable.accounting.reserve(lease,stage,quote=q,input_bound=16000,output_bound=1500,request_hash=digest)
            lease.stage_deadline=monotonic()+60
            lease.stage_quote_at=stamp
            c,g=adapted.responses(stage,'{"content":"{}"}',"observed_shape")
            cost=deferred.decimal_nano(costs[i])
            c["id"]=g["data"]["id"]="gen-fixture-eighth-archive-"+stage
            c["usage"].update(cost=cost,prompt_tokens=inputs[i],completion_tokens=outputs[i],total_tokens=inputs[i]+outputs[i])
            # Only aggregate accounted completion is known. Synthetic normalized
            # distribution reproduces 407 without pretending to recover raw usage.
            g["data"].update(total_cost=cost,native_tokens_prompt=inputs[i],tokens_completion=outputs[i]+(14 if i==3 else 0),native_tokens_completion=outputs[i])
            lease.dispatch(rid,body,lambda _:None)
            lease.record_completion(rid,c,semantic_valid=i<3)
            assert lease.settle(rid,g)["status"]==("settled" if i<3 else "settled_stopped")


def permission():
    return ninth.permission(first.utc(),monotonic(),ninth.CONSENT)


class NinthTests(unittest.TestCase):
    def setUp(self):
        temp=TemporaryDirectory(prefix="ine-eighth-draft-")
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        fixture(self.root)

    def migrate(self):
        return ninth.migrate(self.root,ninth.MIGRATE)

    def test_migration(self):
        self.assertEqual(self.migrate(),dict(schema_version=9,scope_state="fresh",scope_stopped=True,
                        journal_rows=0,post_markers=0,spent_nano_usd=564288,reserved_nano_usd=1500000,
                        historical_hold_nano_usd=1500000,query_reserved_nano_usd=0,mcp_attempt_markers=0,
                        local_stages_completed=0,stopped=True))
        with closing(sqlite3.connect(self.root/"budget.sqlite")) as db:
            self.assertEqual([r[0] for r in ninth._rows(db,ninth.OBS_ARCHIVE)],list(ninth.STAGES[:4]))
            self.assertEqual(ninth._rows(db,ninth.OBS_TABLE),[])
            with self.assertRaises(sqlite3.IntegrityError):
                db.execute("DELETE FROM aggregate_observation_eighth")
        with self.assertRaises(BudgetDenied): self.migrate()

    def test_old_permission_denied(self):
        self.migrate()
        with self.assertRaises(BudgetDenied): ninth.NinthLease(self.root,eighth_permission())

    def test_execute_needs_migration_and_consent(self):
        with patch.object(ninth,"PRIVATE",self.root),patch.object(ninth,"read_key") as key:
            with self.assertRaises(BudgetDenied): ninth.execute()
            key.assert_not_called()
        self.migrate()
        with patch.object(ninth,"PRIVATE",self.root),patch.object(ninth.sys.stdin,"isatty",return_value=True),patch.object(ninth.sys.stdout,"isatty",return_value=True),patch("builtins.input",return_value="NO"),patch("builtins.print"),patch.object(ninth,"read_key") as key:
            with self.assertRaises(BudgetDenied): ninth.execute()
            key.assert_not_called()

    def test_local_gate_before_settlement_and_terminal_recovery(self):
        self.migrate()
        with ninth.NinthLease(self.root,permission()) as lease:
            with self.assertRaises(BudgetDenied): lease.mcp_attempt(population.REQUIRED[0])
            stamp=first.utc()
            body=wire_body(Prepared(None,"structured",build_body("interpret","structured",adapted.ROUTE,"fixture",{})),adapted.ROUTE)
            digest=hashlib.sha256(body).hexdigest()
            a,q=lease.observe("interpret",sync.fixture_payloads(ninth.HISTORY),stamp,digest)
            self.assertTrue(a["accepted"])
            rid,_=durable.accounting.reserve(lease,"interpret",quote=q,input_bound=16000,output_bound=1500,request_hash=digest)
            lease.stage_deadline=monotonic()+60
            lease.stage_quote_at=stamp
            c,g=adapted.responses("interpret",'{"content":"{}"}',"observed_shape")
            c["id"]=g["data"]["id"]="gen-fixture-ninth-anchored"
            lease.dispatch(rid,body,lambda _:None)
            lease.record_completion(rid,c,semantic_valid=True)
            with self.assertRaises(BudgetDenied): lease.mcp_attempt(population.REQUIRED[0])
        with ninth.NinthLease(self.root) as lease:
            result=lease.recover(rid,g)
            self.assertEqual(result["status"],"settled_stopped")
            self.assertFalse(result["proposal_may_continue"])
            with self.assertRaises(BudgetDenied): lease.mcp_attempt(population.REQUIRED[0])
        state=ninth.inspect(self.root)
        self.assertEqual(state["spent_nano_usd"],598080)
        self.assertEqual(state["reserved_nano_usd"],1500000)
        self.assertEqual(state["mcp_attempt_markers"],0)

    def test_expired_answer_removed(self):
        with patch.object(ninth,"time_left",return_value=0):
            r=ninth.finish_result({"status":"answered","response":"fixture","evidence":{"value":1234}},permission())
        self.assertEqual(r["status"],"abstain")
        self.assertIsNone(r["response"])
        self.assertIsNone(r["evidence"])
        self.assertEqual(r["scope_notes"],[])

    def exercise(self,case):
        self.migrate()
        p=permission()
        replies=[{"structuredContent":{"result":json.dumps(x)},"content":[{"type":"text","text":json.dumps(x)}],"isError":False}
                 for x in deterministic.records_for(case)]
        session=SimpleNamespace(initialize=AsyncMock(return_value={"capabilities":{"tools":{}}}),
            list_tools=AsyncMock(return_value={"tools":[{"name":n} for n in population.REQUIRED]}),
            call_tool=AsyncMock(side_effect=replies))
        @asynccontextmanager
        async def transport(params):
            yield None,None
        @asynccontextmanager
        async def session_type(*args):
            yield session
        wires=[]
        class Driver(ninth.NinthDriver):
            def __init__(self,*args):
                super().__init__(*args,factory=integration.ScriptedWire({}, {}, None),pause=lambda _:None)
            def protocol(self,stage,raw,digest):
                c,g=adapted.responses(stage,raw,"observed_shape")
                c["id"]=g["data"]["id"]="gen-fixture-ninth-"+stage
                msg=c["choices"][0]["message"]
                msg["content"]=json.dumps(delegated.fixture_proposal(stage,json.loads(msg["content"]),case))
                self.factory=integration.ScriptedWire(c,g,"post_timeout" if case=="ambiguous_post" else None)
                wires.append(self.factory)
                usage=ninth.HISTORY+1 if case=="unexpected_usage" else ninth.HISTORY
                with patch.object(ninth,"refresh",return_value=(sync.fixture_payloads(usage),first.utc(),monotonic())):
                    return super().protocol(stage,raw,digest)
        pins=[{"input_sha256":i,"output_sha256":o} for i,o in population.DIGESTS]
        with patch.object(population.mcp_explorer,"official_commit",return_value=population.COMMIT),patch.object(population,"summarize",return_value=pins):
            r=asyncio.run(ninth.run(self.root,p,"fixture-not-a-key",args=first.fixed_args(self.root),
                    driver_factory=Driver,sdk=(session_type,SimpleNamespace,transport,SimpleNamespace,population.SDK)))
        self.assertEqual(r["ledger"]["mcp_attempt_markers"],session.call_tool.await_count)
        self.assertEqual(r["ledger"]["post_markers"],sum(w.methods.count("POST") for w in wires))
        self.assertTrue(r["ledger"]["stopped"])
        with self.assertRaises(BudgetDenied): ninth.NinthLease(self.root,permission())
        return r

    def test_single_success(self):
        r=self.exercise("total")
        self.assertEqual(r["status"],"answered")
        self.assertEqual(r["evidence"]["value"],1234)
        self.assertEqual(r["ledger"]["spent_nano_usd"],598080)
        self.assertEqual(r["ledger"]["post_markers"],1)
        self.assertEqual(r["ledger"]["local_stages_completed"],5)
        self.assertEqual(r["ledger"]["reserved_nano_usd"],1500000)
        self.assertEqual(len(r["scope_notes"]),3)
        audit=ninth.audit(self.root,lambda:sync.fixture_payloads(598080)[0])
        self.assertEqual(audit["relation"],"exact_confirmed_total")
        with patch.object(ninth,"PRIVATE",self.root),patch.object(ninth,"read_key") as key:
            recovery=ninth.recover()
            key.assert_not_called()
        self.assertEqual(recovery["status"],"nothing_pending")

    def test_group_data_failure_spend_stays_settled(self):
        r=self.exercise("missing_group_data")
        self.assertEqual(r["status"],"abstain")
        self.assertEqual(r["ledger"]["spent_nano_usd"],598080)
        self.assertEqual(r["ledger"]["local_stages_completed"],2)
        self.assertEqual(r["ledger"]["mcp_attempt_markers"],3)
        self.assertEqual(r["ledger"]["post_markers"],1)
        self.assertIsNone(r["evidence"])

    def test_ambiguous_post_preserves_hold(self):
        r=self.exercise("ambiguous_post")
        self.assertEqual(r["status"],"abstain")
        self.assertEqual(r["ledger"]["post_markers"],1)
        self.assertEqual(r["ledger"]["mcp_attempt_markers"],0)
        self.assertEqual(r["ledger"]["query_reserved_nano_usd"],1500000)
        self.assertEqual(r["ledger"]["reserved_nano_usd"],3000000)

    def test_aggregate_mismatch_never_posts(self):
        r=self.exercise("unexpected_usage")
        self.assertEqual(r["status"],"abstain")
        self.assertEqual(r["ledger"]["post_markers"],0)
        self.assertEqual(r["ledger"]["mcp_attempt_markers"],0)
        self.assertEqual(r["ledger"]["reserved_nano_usd"],1500000)

    def test_bad_intent_never_mcp(self):
        r=self.exercise("wrong_date")
        self.assertEqual(r["status"],"abstain")
        self.assertEqual(r["ledger"]["post_markers"],1)
        self.assertEqual(r["ledger"]["mcp_attempt_markers"],0)
        self.assertEqual(r["ledger"]["spent_nano_usd"],598080)


if __name__=="__main__":
    unittest.main()
