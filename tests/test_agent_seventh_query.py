"""Production-shaped seventh runner; all network and ledger fixtures isolated."""
import asyncio
from contextlib import closing, asynccontextmanager
import hashlib
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from time import monotonic
import unittest
from types import SimpleNamespace
from unittest.mock import patch, AsyncMock, Mock

from backend.agent.llm_adapter import Prepared, build_body
from backend.llm.agent_transport import wire_body
from backend.security.budget import Budget, BudgetDenied
from experiments import agent_seventh_query as seventh
from experiments import agent_sixth_query as sixth
from experiments import agent_first_query as first
from experiments import agent_production_gate as gate
from experiments import agent_durable_query as durable
from experiments import agent_metadata_adaptation as adapted
from experiments import agent_wire_integration as integration
from experiments import agent_delegated_flow as delegated
from experiments import agent_mcp_population as population
from experiments import agent_metadata_sync as sync
from test_agent_sixth_query import fixture as fifth_fixture, permission as sixth_permission


def fixture(root):
    fifth_fixture(root)
    sixth.migrate(root,sixth.MIGRATE)
    p=sixth_permission()
    with sixth.SixthLease(root,p) as lease:
        quote=gate._permission(sync.fixture_payloads(216480),observed_at=first.utc(),metadata_started_at=first.utc(),
                  confirmation="fixture",expected_confirmation="fixture",history=216480).quote
        wire=wire_body(Prepared(None,"structured",build_body("interpret","structured",adapted.ROUTE,"fixture",{})),adapted.ROUTE)
        rid,_=durable.accounting.reserve(lease,"interpret",quote=quote,input_bound=16000,output_bound=1500,
                                        request_hash=hashlib.sha256(wire).hexdigest())
        lease.stage_deadline=monotonic()+60
        lease.stage_quote_at=first.utc()
        c,g=adapted.responses("interpret",'{"content":"{}"}',"observed_shape")
        c["id"]=g["data"]["id"]="gen-fixture-sixth-diagnostic"
        c["usage"].update(cost="0.000025128",prompt_tokens=531,completion_tokens=86,total_tokens=617)
        g["data"].update(total_cost="0.000025128",native_tokens_prompt=531,
                         tokens_completion=86,native_tokens_completion=86)
        lease.dispatch(rid,wire,lambda _:None)
        lease.record_completion(rid,c,semantic_valid=True)
        assert lease.settle(rid,g)["status"]=="settled"


def permission():
    return seventh.permission(first.utc(),monotonic(),seventh.CONSENT)


class SeventhTests(unittest.TestCase):
    def setUp(self):
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        fixture(self.root)

    def migrate(self):
        return seventh.migrate(self.root,seventh.MIGRATE)

    def test_migration(self):
        self.assertEqual(self.migrate(),dict(schema_version=7,scope_state="fresh",scope_stopped=True,
                        journal_rows=0,post_markers=0,spent_nano_usd=241608,reserved_nano_usd=1500000,
                        historical_hold_nano_usd=1500000,query_reserved_nano_usd=0,stopped=True))
        self.assertEqual((self.root/seventh.BACKUP).stat().st_mode & 0o777,0o600)
        with self.assertRaises(BudgetDenied): self.migrate()

    def test_old_phrase_denied(self):
        with self.assertRaises(BudgetDenied): seventh.migrate(self.root,sixth.MIGRATE)

    def test_old_permit_denied(self):
        self.migrate()
        with self.assertRaises(BudgetDenied): seventh.SeventhLease(self.root,sixth_permission())

    def test_prior_reservation_immutable(self):
        self.migrate()
        with closing(sqlite3.connect(self.root/gate.DATABASE)) as db:
            rid=db.execute("SELECT id FROM journal_fourth WHERE stage='groups'").fetchone()[0]
        with self.assertRaises(sqlite3.IntegrityError): Budget(self.root/gate.DATABASE).reconcile(rid,0)
        self.assertEqual(seventh.inspect(self.root)["reserved_nano_usd"],1500000)

    def test_archives_and_observation_guards(self):
        self.migrate()
        with closing(sqlite3.connect(self.root/gate.DATABASE)) as db:
            with self.assertRaises(sqlite3.IntegrityError): db.execute("UPDATE journal_sixth SET issues='[]'")
            db.execute("DROP TRIGGER aggregate_observation_update_immutable")
            db.commit()
        with self.assertRaises(BudgetDenied): seventh.inspect(self.root)

    def test_backup_tamper(self):
        self.migrate()
        with closing(sqlite3.connect(self.root/seventh.BACKUP)) as db:
            db.execute("UPDATE journal SET semantic_ok=0")
            db.commit()
        with self.assertRaises(BudgetDenied): seventh.inspect(self.root)

    def test_reservation_without_observation_denied(self):
        self.migrate()
        p=permission()
        with seventh.SeventhLease(self.root,p) as lease:
            with self.assertRaises(BudgetDenied):
                durable.accounting.reserve(lease,"interpret",input_bound=16000,output_bound=1500)
        self.assertEqual(seventh.inspect(self.root)["post_markers"],0)

    def test_ticket_bound_to_request(self):
        self.migrate()
        with seventh.SeventhLease(self.root,permission()) as lease:
            a,q=lease.observe("interpret",sync.fixture_payloads(241608),first.utc(),"a"*64)
            self.assertTrue(a["accepted"])
            with self.assertRaises(BudgetDenied):
                durable.accounting.reserve(lease,"interpret",quote=q,input_bound=16000,output_bound=1500,request_hash="b"*64)
        self.assertEqual(seventh.inspect(self.root)["journal_rows"],0)

    def test_no_repeat(self):
        self.migrate()
        p=permission()
        with seventh.SeventhLease(self.root,p): pass
        with self.assertRaises(BudgetDenied): seventh.SeventhLease(self.root,p)

    def test_declined_no_key_or_network(self):
        self.migrate()
        with patch.object(seventh,"PRIVATE",self.root),patch.object(seventh.sys.stdin,"isatty",return_value=True),patch.object(seventh.sys.stdout,"isatty",return_value=True),patch("builtins.input",return_value="NO"),patch.object(seventh,"read_key") as key,patch.object(seventh,"refresh") as get:
            with self.assertRaises(BudgetDenied): seventh.execute()
        key.assert_not_called();get.assert_not_called()

    def exercise(self,case):
        self.migrate()
        p=permission()
        replies=[{"structuredContent":{"result":json.dumps(x)},"content":[{"type":"text","text":json.dumps(x)}],"isError":False}
                 for x in integration.records()]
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
        drivers=[]
        class Driver(seventh.SeventhDriver):
            def __init__(self,*args):
                super().__init__(*args)
                self.pause=lambda _:None
                drivers.append(self)
            def protocol(self,stage,raw,digest):
                i=len(wires)
                c,g=adapted.responses(stage,raw,"charge_mismatch" if case=="bad_charge" and i==1 else "observed_shape")
                c["id"]=g["data"]["id"]="gen-fixture-seventh-"+stage
                if case=="replay" and i==0: c["id"]=g["data"]["id"]="gen-fixture-sixth-diagnostic"
                msg=c["choices"][0]["message"]
                msg["content"]=json.dumps(delegated.fixture_proposal(stage,json.loads(msg["content"]),"total"))
                self.factory=integration.ScriptedWire(c,g,"post_timeout" if case=="ambiguous" and i==3 else None)
                wires.append(self.factory)
                usage=241608+i*33792
                if case in ("persistent","ambiguous","bad_charge","price","net_credit"): usage=241608
                if case=="partial": usage=241608+max(0,i-2)*33792
                if case=="regress" and i==2: usage=241608
                if case=="foreign" and i==1: usage+=1
                if case=="initial_lag" and i==0: usage=216480
                data=sync.fixture_payloads(usage)
                if case=="price" and i==1: data[2]["data"]["endpoints"][0]["pricing"]["prompt"]="0.01"
                if case=="net_credit" and i==1: data[0]["data"]["limit_remaining"]="0.011533791"
                with patch.object(seventh,"refresh",return_value=(data,first.utc(),monotonic()-29 if case=="stale" and i==1 else monotonic())):
                    return super().protocol(stage,raw,digest)
        pins=[{"input_sha256":i,"output_sha256":o} for i,o in population.DIGESTS]
        with patch.object(population.mcp_explorer,"official_commit",return_value=population.COMMIT),patch.object(population,"summarize",return_value=pins):
            r=asyncio.run(first._run(self.root,p,"fixture-not-a-key",args=first.fixed_args(self.root),
                    driver_factory=Driver,lease_factory=seventh.SeventhLease,inspect=seventh.inspect,history=seventh.HISTORY,
                    historical_reserved=seventh.HOLD,query_timeout=180,
                    sdk=(session_type,SimpleNamespace,transport,SimpleNamespace,population.SDK)))
        return r,wires,session,drivers[0].refresh_trace

    def test_persistent_lag_full_flow(self):
        r,wires,session,trace=self.exercise("persistent")
        self.assertEqual(r["status"],"answered")
        self.assertEqual(r["ledger"]["spent_nano_usd"],444360)
        self.assertEqual(r["ledger"]["reserved_nano_usd"],1500000)
        self.assertEqual(session.call_tool.await_count,5)
        self.assertTrue(all(w.methods==["POST","GET"] for w in wires))
        self.assertEqual([x["assessment"]["unreflected_confirmed_cost_nano_usd"] for x in trace],[33792*i for i in range(6)])
        self.assertTrue(all(x["metadata_get_count"]==3 for x in trace))
        get=Mock(return_value=sync.fixture_payloads(241608)[0])
        a=seventh.audit(self.root,get)
        self.assertEqual(a["relation"],"confirmed_prefix_lag")
        self.assertFalse(a["final_aggregate_matches_confirmed"])
        get.assert_called_once_with()
        a=seventh.audit(self.root,lambda:sync.fixture_payloads(444360)[0])
        self.assertTrue(a["final_aggregate_matches_confirmed"])
        self.assertTrue(a["ledger_unchanged"])

    def test_partial_full_flow(self):
        r,*_=self.exercise("partial")
        self.assertEqual(r["status"],"answered")

    def test_exact_full_flow(self):
        r,*_=self.exercise("exact")
        self.assertEqual(r["status"],"answered")

    def test_audit_fresh_denied_before_get(self):
        self.migrate()
        get=Mock()
        with self.assertRaises(BudgetDenied): seventh.audit(self.root,get)
        get.assert_not_called()

    def test_ambiguous_keeps_both_holds(self):
        r,wires,session,trace=self.exercise("ambiguous")
        self.assertEqual(r["post_attempt_markers"],4)
        self.assertEqual(r["ledger"]["reserved_nano_usd"],3000000)
        a=seventh.audit(self.root,lambda:sync.fixture_payloads(r["ledger"]["spent_nano_usd"])[0])
        self.assertEqual(a["relation"],"pending_or_unverified_cost")
        self.assertFalse(a["final_aggregate_matches_confirmed"])
        get=Mock()
        recovered=first._recover(self.root,lookup=get,lease_factory=seventh.SeventhLease)
        self.assertEqual(recovered["status"],"ambiguous_without_recoverable_anchor")
        get.assert_not_called()

    def test_bad_charge_keeps_new_hold(self):
        r,*_=self.exercise("bad_charge")
        self.assertEqual(r["post_attempt_markers"],2)
        self.assertEqual(r["ledger"]["reserved_nano_usd"],3000000)

    def test_audit_regression_and_foreign(self):
        r,*_=self.exercise("exact")
        self.assertEqual(r["status"],"answered")
        a=seventh.audit(self.root,lambda:sync.fixture_payloads(241608)[0])
        self.assertEqual(a["relation"],"regression")
        a=seventh.audit(self.root,lambda:sync.fixture_payloads(444361)[0])
        self.assertEqual(a["relation"],"unexpected_usage")
        self.assertFalse(a["final_aggregate_matches_confirmed"])

    def test_replayed_sixth_generation_stops(self):
        r,*_=self.exercise("replay")
        self.assertEqual(r["status"],"abstain")
        self.assertEqual(r["post_attempt_markers"],1)
        self.assertEqual(r["ledger"]["reserved_nano_usd"],3000000)

    def test_recovery_with_anchor_cannot_continue(self):
        self.migrate()
        with seventh.SeventhLease(self.root,permission()) as lease:
            stamp=first.utc()
            a,q=lease.observe("interpret",sync.fixture_payloads(241608),stamp,"a"*64)
            rid,_=durable.accounting.reserve(lease,"interpret",quote=q,input_bound=16000,output_bound=1500,request_hash="a"*64)
            lease.mark_attempted(rid)
            c,g=adapted.responses("interpret",'{"content":"{}"}',"observed_shape")
            c["id"]=g["data"]["id"]="gen-fixture-seventh-recover"
            lease.record_completion(rid,c,semantic_valid=False)
        get=Mock(return_value=g)
        r=first._recover(self.root,lookup=get,lease_factory=seventh.SeventhLease)
        get.assert_called_once_with("gen-fixture-seventh-recover")
        self.assertEqual(r["status"],"settled_stopped")
        self.assertFalse(r["proposal_may_continue"])
        self.assertEqual(seventh.inspect(self.root)["reserved_nano_usd"],1500000)

    def test_observation_tampering_detected(self):
        self.migrate()
        with seventh.SeventhLease(self.root,permission()) as lease:
            lease.observe("interpret",sync.fixture_payloads(241608),first.utc(),"a"*64)
        with closing(sqlite3.connect(self.root/gate.DATABASE)) as db:
            with self.assertRaises(sqlite3.IntegrityError):
                db.execute("UPDATE aggregate_observation SET observed=0")
            db.execute("INSERT INTO aggregate_observation VALUES ('operations',241608,241608,0,100000000,?,?)",
                       ("b"*64,first.utc().isoformat()))
            db.commit()
        with self.assertRaises(BudgetDenied): seventh.inspect(self.root)


def denied(case,markers):
    def test(self):
        r,wires,session,trace=self.exercise(case)
        self.assertEqual(r["status"],"abstain")
        self.assertEqual(r["post_attempt_markers"],markers)
        self.assertEqual(wires[-1].methods,[])
        self.assertEqual(r["ledger"]["reserved_nano_usd"],1500000)
    return test

for case,markers in (("regress",2),("foreign",1),("initial_lag",0),("price",1),("net_credit",1),("stale",1)):
    setattr(SeventhTests,"test_denied_"+case,denied(case,markers))
