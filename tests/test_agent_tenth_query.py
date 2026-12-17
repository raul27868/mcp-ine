"""D.3.23: tenth runner with synthetic full historical chain; no real network."""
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
from backend.llm import agent_transport
from backend.security.budget import BudgetDenied
from experiments import agent_ninth_query as ninth
from experiments import agent_tenth_query as tenth
from experiments import agent_generation_wait as waiting
from backend.llm.openrouter import ProviderError
from test_agent_ninth_query import fixture as eighth_fixture, permission as ninth_permission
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
    eighth_fixture(root)
    ninth.migrate(root,ninth.MIGRATE)
    with ninth.NinthLease(root,ninth_permission()) as lease:
        stamp=first.utc()
        body=wire_body(Prepared(None,"structured",build_body("interpret","structured",adapted.ROUTE,"fixture",{})),adapted.ROUTE)
        digest=hashlib.sha256(body).hexdigest()
        a,q=lease.observe("interpret",sync.fixture_payloads(ninth.HISTORY),stamp,digest)
        assert a["accepted"]
        rid,_=durable.accounting.reserve(lease,"interpret",quote=q,input_bound=16000,output_bound=1500,request_hash=digest)
        lease.stage_deadline=monotonic()+60
        lease.stage_quote_at=stamp
        c,g=adapted.responses("interpret",'{"content":"{}"}',"observed_shape")
        c["id"]=g["data"]["id"]="gen-fixture-ninth-archive"
        c["usage"].update(cost="0.000029160",prompt_tokens=531,completion_tokens=114,total_tokens=645)
        g["data"].update(total_cost="0.000029160",native_tokens_prompt=531,tokens_completion=121,native_tokens_completion=114)
        lease.dispatch(rid,body,lambda _:None)
        lease.record_completion(rid,c,semantic_valid=True)
        lease.uncertain(rid,"lookup_unavailable")
    recovered=first._recover(root,lookup=lambda _:g,lease_factory=ninth.NinthLease)
    assert recovered["status"]=="settled_stopped",recovered
    assert recovered["ledger"]["spent_nano_usd"]==tenth.HISTORY,recovered
    assert recovered["ledger"]["accounted_completion_tokens"]==121,recovered


def permission():
    return tenth.permission(first.utc(),monotonic(),tenth.CONSENT)


class OwnerTraceTests(unittest.TestCase):
    def test_owner_is_real_only_for_production_configuration(self):
        for root,factory,key,expected in (
            (tenth.PRIVATE,tenth.verified_connection,"synthetic-not-an-api-key","llm_real"),
            (Path("/tmp/ine-eighth-draft-fixture"),integration.ScriptedWire({}, {}, None),
             "fixture-not-a-key","llm_fixture"),
        ):
            with self.subTest(expected=expected):
                # Merely exercise the trace projector; no real driver or I/O.
                class Driver:
                    def __init__(self):
                        self.lease=SimpleNamespace(root=root)
                        self.factory=factory
                        self.key=key
                        self.trace=[]
                    def __call__(self,*args):
                        self.trace.append({"downstream_released":True})
                d=Driver()
                handler=tenth.Handler(d)
                handler(SimpleNamespace(stage="interpret"),"interpret","structured","fixture")
                self.assertEqual(handler.trace,[{"stage":"interpret","owner":expected,"accepted":True}])

    def test_owner_does_not_authorize_continuation(self):
        class Driver:
            lease=SimpleNamespace(root=tenth.PRIVATE)
            factory=staticmethod(tenth.verified_connection)
            key="synthetic-not-an-api-key"
            trace=[]
            def __call__(self,*args): pass
        h=tenth.Handler(Driver())
        with self.assertRaisesRegex(tenth.AdapterError,"economic_gate"):
            h(SimpleNamespace(stage="interpret"),"interpret","structured","fixture")
        self.assertEqual(h.trace,[{"stage":"interpret","owner":"llm_real","accepted":False}])


class TenthTests(unittest.TestCase):
    def setUp(self):
        temp=TemporaryDirectory(prefix="ine-eighth-draft-")
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        fixture(self.root)

    def migrate(self):
        return tenth.migrate(self.root,tenth.MIGRATE)

    def test_migration(self):
        self.assertEqual(self.migrate(),dict(schema_version=10,scope_state="fresh",scope_stopped=True,
                        journal_rows=0,post_markers=0,spent_nano_usd=593448,reserved_nano_usd=1500000,
                        historical_hold_nano_usd=1500000,query_reserved_nano_usd=0,mcp_attempt_markers=0,
                        local_stages_completed=0,stopped=True))
        with closing(sqlite3.connect(self.root/"budget.sqlite")) as db:
            self.assertEqual([r[0] for r in tenth._rows(db,"aggregate_observation_ninth")],["interpret"])
            self.assertEqual(tenth._rows(db,tenth.OBS_TABLE),[])
            with self.assertRaises(sqlite3.IntegrityError):
                db.execute("DELETE FROM aggregate_observation_ninth")
        with self.assertRaises(BudgetDenied): self.migrate()

    def test_old_permission_denied(self):
        self.migrate()
        with self.assertRaises(BudgetDenied): tenth.TenthLease(self.root,eighth_permission())

    def test_execute_needs_migration_and_consent(self):
        with patch.object(tenth,"PRIVATE",self.root),patch.object(tenth,"read_key") as key:
            with self.assertRaises(BudgetDenied): tenth.execute()
            key.assert_not_called()
        self.migrate()
        with patch.object(tenth,"PRIVATE",self.root),patch.object(tenth.sys.stdin,"isatty",return_value=True),patch.object(tenth.sys.stdout,"isatty",return_value=True),patch("builtins.input",return_value="NO"),patch("builtins.print"),patch.object(tenth,"read_key") as key:
            with self.assertRaises(BudgetDenied): tenth.execute()
            key.assert_not_called()

    def test_local_gate_before_settlement_and_terminal_recovery(self):
        self.migrate()
        with tenth.TenthLease(self.root,permission()) as lease:
            with self.assertRaises(BudgetDenied): lease.mcp_attempt(population.REQUIRED[0])
            stamp=first.utc()
            body=wire_body(Prepared(None,"structured",build_body("interpret","structured",adapted.ROUTE,"fixture",{})),adapted.ROUTE)
            digest=hashlib.sha256(body).hexdigest()
            a,q=lease.observe("interpret",sync.fixture_payloads(tenth.HISTORY),stamp,digest)
            self.assertTrue(a["accepted"])
            rid,_=durable.accounting.reserve(lease,"interpret",quote=q,input_bound=16000,output_bound=1500,request_hash=digest)
            lease.stage_deadline=monotonic()+60
            lease.stage_quote_at=stamp
            c,g=adapted.responses("interpret",'{"content":"{}"}',"observed_shape")
            c["id"]=g["data"]["id"]="gen-fixture-tenth-anchored"
            lease.dispatch(rid,body,lambda _:None)
            lease.record_completion(rid,c,semantic_valid=True)
            with self.assertRaises(BudgetDenied): lease.mcp_attempt(population.REQUIRED[0])
        with tenth.TenthLease(self.root) as lease:
            result=lease.recover(rid,g)
            self.assertEqual(result["status"],"settled_stopped")
            self.assertFalse(result["proposal_may_continue"])
            with self.assertRaises(BudgetDenied): lease.mcp_attempt(population.REQUIRED[0])
        state=tenth.inspect(self.root)
        self.assertEqual(state["spent_nano_usd"],627240)
        self.assertEqual(state["reserved_nano_usd"],1500000)
        self.assertEqual(state["mcp_attempt_markers"],0)

    def test_expired_answer_removed(self):
        with patch.object(tenth,"time_left",return_value=0):
            r=tenth.finish_result({"status":"answered","response":"fixture","evidence":{"value":1234}},permission())
        self.assertEqual(r["status"],"abstain")
        self.assertIsNone(r["response"])
        self.assertIsNone(r["evidence"])
        self.assertEqual(r["scope_notes"],[])

    def exercise(self,case):
        self.migrate()
        p=permission()
        replies=[{"structuredContent":{"result":json.dumps(x)},"content":[{"type":"text","text":json.dumps(x)}],"isError":False}
                 for x in deterministic.records_for("total" if case in ("delayed","persistent_404","scope_short","charge_mismatch") else case)]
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
        offset=[0]
        def virtual(): return monotonic()+offset[0]
        class Driver(tenth.TenthDriver):
            def __init__(self,*args):
                super().__init__(*args,factory=integration.ScriptedWire({}, {}, None),pause=lambda _:None)
            def protocol(self,stage,raw,digest):
                c,g=adapted.responses(stage,raw,"observed_shape")
                c["id"]=g["data"]["id"]="gen-fixture-tenth-"+stage
                msg=c["choices"][0]["message"]
                msg["content"]=json.dumps(delegated.fixture_proposal(stage,json.loads(msg["content"]), "total" if case in ("delayed","persistent_404","scope_short","charge_mismatch") else case))
                self.factory=integration.ScriptedWire(c,g,"post_timeout" if case=="ambiguous_post" else "lookup_unavailable" if case in ("persistent_404","scope_short") else None)
                if case=="charge_mismatch":
                    g["data"]["total_cost"]="0.000033793"
                if case in ("delayed","persistent_404","scope_short"):
                    self.factory.fault="lookup_unavailable"
                    def pause(seconds):
                        offset[0]+=seconds if case!="scope_short" else 150
                        if case=="delayed" and self.factory.gets>=6: self.factory.fault=None
                    self.pause=pause
                wires.append(self.factory)
                usage=tenth.HISTORY+1 if case=="unexpected_usage" else tenth.HISTORY
                with patch.object(tenth,"refresh",return_value=(sync.fixture_payloads(usage),first.utc(),virtual())):
                    return super().protocol(stage,raw,digest)
        pins=[{"input_sha256":i,"output_sha256":o} for i,o in population.DIGESTS]
        with patch.object(population.mcp_explorer,"official_commit",return_value=population.COMMIT),patch.object(population,"summarize",return_value=pins),patch.object(tenth,"monotonic",side_effect=virtual),patch.object(agent_transport,"monotonic",side_effect=virtual),patch.object(tenth.fifth,"monotonic",side_effect=virtual):
            r=asyncio.run(tenth.run(self.root,p,"fixture-not-a-key",args=first.fixed_args(self.root),
                    driver_factory=Driver,sdk=(session_type,SimpleNamespace,transport,SimpleNamespace,population.SDK)))
        self.assertEqual(r["ledger"]["mcp_attempt_markers"],session.call_tool.await_count)
        self.assertEqual(r["ledger"]["post_markers"],sum(w.methods.count("POST") for w in wires))
        self.assertTrue(r["ledger"]["stopped"])
        with self.assertRaises(BudgetDenied): tenth.TenthLease(self.root,permission())
        return r

    def test_single_success(self):
        r=self.exercise("total")
        self.assertEqual(r["status"],"answered")
        self.assertEqual([x["owner"] for x in r["local_stage_trace"]],["llm_fixture"]+["python"]*5)
        self.assertEqual(r["evidence"]["value"],1234)
        self.assertEqual(r["ledger"]["spent_nano_usd"],627240)
        self.assertEqual(r["ledger"]["post_markers"],1)
        self.assertEqual(r["ledger"]["local_stages_completed"],5)
        self.assertEqual(r["ledger"]["reserved_nano_usd"],1500000)
        self.assertEqual(len(r["scope_notes"]),3)
        audit=tenth.audit(self.root,lambda:sync.fixture_payloads(627240)[0])
        self.assertEqual(audit["relation"],"exact_confirmed_total")
        with patch.object(tenth,"PRIVATE",self.root),patch.object(tenth,"read_key") as key:
            recovery=tenth.recover()
            key.assert_not_called()
        self.assertEqual(recovery["status"],"nothing_pending")

    def test_group_data_failure_spend_stays_settled(self):
        r=self.exercise("missing_group_data")
        self.assertEqual(r["status"],"abstain")
        self.assertEqual(r["ledger"]["spent_nano_usd"],627240)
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
        self.assertEqual(r["ledger"]["spent_nano_usd"],627240)


    def test_delayed_get_integrated(self):
        r=self.exercise("delayed")
        self.assertEqual(r["status"],"answered")
        self.assertEqual(r["ledger"]["local_stages_completed"],5)
        self.assertEqual([x["http_status"] for x in r["stage_trace"][0]["generation_lookup_trace"]],[404]*6+[200])
        self.assertGreaterEqual(r["stage_trace"][0]["generation_lookup_trace"][-1]["elapsed_s"],62)

    def test_persistent_get_terminal(self):
        r=self.exercise("persistent_404")
        self.assertEqual(r["reason"],"wire_lookup_failed")
        self.assertEqual(r["ledger"]["mcp_attempt_markers"],0)
        self.assertEqual(r["ledger"]["query_reserved_nano_usd"],1500000)
        self.assertEqual(len(r["stage_trace"][0]["generation_lookup_trace"]),7)


    def test_scope_margin_blocks_before_second_get(self):
        r=self.exercise("scope_short")
        self.assertEqual(r["reason"],"wire_lookup_failed")
        self.assertEqual(r["ledger"]["mcp_attempt_markers"],0)
        self.assertEqual(len(r["stage_trace"][0]["generation_lookup_trace"]),1)
        self.assertEqual(r["ledger"]["query_reserved_nano_usd"],1500000)

    def test_charge_mismatch_blocks(self):
        r=self.exercise("charge_mismatch")
        self.assertEqual(r["status"],"abstain")
        self.assertEqual(r["ledger"]["mcp_attempt_markers"],0)
        self.assertEqual(r["ledger"]["query_reserved_nano_usd"],1500000)

    def test_archive_ninth_local_guards(self):
        self.migrate()
        with closing(sqlite3.connect(self.root/"budget.sqlite")) as db:
            for table in ("mcp_journal_ninth","local_journal_ninth"):
                with self.assertRaises(sqlite3.IntegrityError):
                    db.execute(f"INSERT INTO {table} VALUES (1,'operations','fixture')")
            with self.assertRaises(sqlite3.IntegrityError):
                db.execute("UPDATE journal_ninth SET semantic_ok=0")


if __name__=="__main__":
    unittest.main()
