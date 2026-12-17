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
from experiments import agent_sixth_query as sixth
from experiments import agent_fifth_query as fifth
from experiments import agent_first_query as first
from experiments import agent_production_gate as gate
from experiments import agent_durable_query as durable
from experiments import agent_metadata_adaptation as adapted
from experiments import agent_wire_integration as integration
from experiments import agent_delegated_flow as delegated
from experiments import agent_mcp_population as population
from experiments import agent_metadata_sync as sync
from test_agent_fifth_query import fixture as fourth_fixture, permission as fifth_permission, payloads


def fixture(root):
    fourth_fixture(root)
    fifth.migrate(root,fifth.MIGRATE)
    p=fifth_permission()
    with fifth.FifthLease(root,p) as lease:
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


def permission():
    return sixth.permission(first.utc(),monotonic(),sixth.CONSENT)


class SixthTests(unittest.TestCase):
    def setUp(self):
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        fixture(self.root)

    def migrate(self):
        return sixth.migrate(self.root,sixth.MIGRATE)

    def test_migration(self):
        self.assertEqual(self.migrate(),dict(schema_version=6,scope_state="fresh",scope_stopped=True,
                        journal_rows=0,post_markers=0,spent_nano_usd=216480,reserved_nano_usd=1500000,
                        historical_hold_nano_usd=1500000,query_reserved_nano_usd=0,stopped=True))
        self.assertEqual((self.root/sixth.BACKUP).stat().st_mode & 0o777,0o600)
        with self.assertRaises(BudgetDenied): self.migrate()

    def test_hold_cannot_be_reconciled(self):
        self.migrate()
        with closing(sqlite3.connect(self.root/gate.DATABASE)) as db:
            rid=db.execute("SELECT id FROM journal_fourth WHERE stage='groups'").fetchone()[0]
        with self.assertRaises(sqlite3.IntegrityError): Budget(self.root/gate.DATABASE).reconcile(rid,0)
        self.assertEqual(sixth.inspect(self.root)["reserved_nano_usd"],1500000)

    def test_archives_immutable(self):
        self.migrate()
        with closing(sqlite3.connect(self.root/gate.DATABASE)) as db:
            for suffix in sixth.SUFFIXES:
                with self.assertRaises(sqlite3.IntegrityError): db.execute("UPDATE journal_"+suffix+" SET issues='[]'")
            db.execute("DROP TRIGGER journal_fifth_update_immutable")
            db.commit()
        with self.assertRaises(BudgetDenied): sixth.inspect(self.root)

    def test_backup_tamper(self):
        self.migrate()
        with closing(sqlite3.connect(self.root/sixth.BACKUP)) as db:
            db.execute("UPDATE journal SET semantic_ok=0")
            db.commit()
        with self.assertRaises(BudgetDenied): sixth.inspect(self.root)

    def test_old_phrase_denied(self):
        with self.assertRaises(BudgetDenied): sixth.migrate(self.root,fifth.MIGRATE)
        self.assertFalse((self.root/sixth.BACKUP).exists())

    def test_old_permit_denied(self):
        self.migrate()
        with self.assertRaises(BudgetDenied): sixth.SixthLease(self.root,fifth_permission())

    def test_manual_stop(self):
        self.migrate()
        Budget(self.root/gate.DATABASE).stop()
        with self.assertRaises(BudgetDenied): sixth.SixthLease(self.root,permission())

    def test_no_repeat(self):
        self.migrate()
        p=permission()
        with sixth.SixthLease(self.root,p) as lease:
            self.assertEqual(lease.checkpoint("interpret"),(216480,216480))
            with self.assertRaises(BudgetDenied): lease.checkpoint("operations")
        with self.assertRaises(BudgetDenied): sixth.SixthLease(self.root,p)

    def test_prior_generations_blocked(self):
        self.migrate()
        p=permission()
        with sixth.SixthLease(self.root,p) as lease:
            quote=gate._permission(payloads(216480),observed_at=first.utc(),metadata_started_at=first.utc(),
                confirmation="fixture",expected_confirmation="fixture",history=216480).quote
            rid,_=durable.accounting.reserve(lease,"interpret",quote=quote,input_bound=16000,output_bound=1500)
            lease.mark_attempted(rid)
            c,_=adapted.responses("interpret",'{"content":"{}"}',"observed_shape")
            for gen in ("gen-fixture-prior","gen-fixture-second","gen-fixture-third",
                        "gen-fixture-fourth-tables","gen-fixture-fifth-diagnostic"):
                c["id"]=gen
                with self.assertRaises(BudgetDenied): lease.record_completion(rid,c,semantic_valid=False)

    def test_declined_no_key_or_network(self):
        self.migrate()
        with patch.object(sixth,"PRIVATE",self.root),patch.object(sixth.sys.stdin,"isatty",return_value=True),patch.object(sixth.sys.stdout,"isatty",return_value=True),patch("builtins.input",return_value="NO"),patch.object(sixth,"read_key") as key,patch.object(sixth,"refresh") as get:
            with self.assertRaises(BudgetDenied): sixth.execute()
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
        refreshes=[]
        key_reads=[]
        drivers=[]
        class Driver(sixth.SixthDriver):
            def __init__(self,*args):
                super().__init__(*args)
                self.pause=lambda _:None
                drivers.append(self)
            def protocol(self,stage,raw,digest):
                c,g=adapted.responses(stage,raw,"observed_shape")
                c["id"]=g["data"]["id"]="gen-fixture-sixth-"+stage
                msg=c["choices"][0]["message"]
                msg["content"]=json.dumps(delegated.fixture_proposal(stage,json.loads(msg["content"]),"total"))
                self.factory=integration.ScriptedWire(c,g,"post_timeout" if case=="ambiguous" and stage=="groups" else None)
                wires.append(self.factory)
                expected,previous=self.lease.checkpoint(stage)
                def get(key,permit):
                    data=payloads(expected)
                    if stage=="operations" and case in ("lag","persistent","retry_higher","lag_changed_price","lag_stale"):
                        data=payloads(previous)
                    if stage=="operations" and case=="higher": data=payloads(expected+1)
                    if stage=="operations" and case=="unknown_lower": data=payloads(previous-1)
                    if stage=="interpret" and case=="first_stale": data=payloads(187608)
                    if stage=="operations" and case=="lag_changed_price":
                        data[2]["data"]["endpoints"][0]["pricing"]["prompt"]="0.01"
                    refreshes.append(stage)
                    return data,first.utc(),monotonic()-29 if case=="lag_stale" and stage=="operations" else monotonic()
                def get_key(resource,key,**kwargs):
                    self.assert_fixture_key=key
                    assert resource=="key" and key=="fixture-not-a-key"
                    key_reads.append(stage)
                    usage=previous if case=="persistent" else expected+1 if case=="retry_higher" else expected
                    return payloads(usage)[0]
                with patch.object(sixth,"refresh",side_effect=get),patch.object(sixth,"get_json",side_effect=get_key):
                    return super().protocol(stage,raw,digest)
        pins=[{"input_sha256":i,"output_sha256":o} for i,o in population.DIGESTS]
        with patch.object(population.mcp_explorer,"official_commit",return_value=population.COMMIT),patch.object(population,"summarize",return_value=pins):
            r=asyncio.run(first._run(self.root,p,"fixture-not-a-key",args=first.fixed_args(self.root),
                    driver_factory=Driver,lease_factory=sixth.SixthLease,inspect=sixth.inspect,history=sixth.HISTORY,
                    historical_reserved=sixth.HOLD,query_timeout=180,
                    sdk=(session_type,SimpleNamespace,transport,SimpleNamespace,population.SDK)))
        return r,wires,session,refreshes,key_reads,drivers[0].refresh_trace

    def test_integrated_lag_recovery_and_success(self):
        r,wires,session,refreshes,reads,trace=self.exercise("lag")
        self.assertEqual(r["status"],"answered")
        self.assertEqual(r["query_spent_nano_usd"],202752)
        self.assertEqual(r["ledger"]["spent_nano_usd"],419232)
        self.assertEqual(r["ledger"]["reserved_nano_usd"],1500000)
        self.assertEqual(r["ledger"]["query_reserved_nano_usd"],0)
        self.assertEqual(r["post_attempt_markers"],6)
        self.assertEqual(session.call_tool.await_count,5)
        self.assertEqual(len(refreshes),6)
        self.assertEqual(reads,["operations"])
        self.assertEqual(trace[1]["metadata_get_count"],4)
        self.assertEqual(trace[1]["sync"]["key_retry_count"],1)
        self.assertTrue(all(w.methods==["POST","GET"] for w in wires))

    def test_persistent_lag_stops_before_marker(self):
        r,wires,session,refreshes,reads,trace=self.exercise("persistent")
        self.assertEqual(r["status"],"abstain")
        self.assertEqual(r["post_attempt_markers"],1)
        self.assertEqual(reads,["operations"]*3)
        self.assertEqual(trace[-1]["status"],"retry_exhausted")
        self.assertEqual(wires[-1].methods,[])
        self.assertEqual(r["ledger"]["reserved_nano_usd"],1500000)

    def test_unexpected_higher_denied(self):
        r,wires,session,refreshes,reads,trace=self.exercise("higher")
        self.assertEqual(r["post_attempt_markers"],1)
        self.assertEqual(reads,[])
        self.assertEqual(trace[-1]["status"],"metadata_denied")

    def test_unknown_lower_denied(self):
        r,wires,session,refreshes,reads,trace=self.exercise("unknown_lower")
        self.assertEqual(r["post_attempt_markers"],1)
        self.assertEqual(reads,[])

    def test_first_stage_no_historical_lag_retry(self):
        r,wires,session,refreshes,reads,trace=self.exercise("first_stale")
        self.assertEqual(r["post_attempt_markers"],0)
        self.assertEqual(reads,[])
        self.assertEqual(trace[-1]["previous_checkpoint_nano_usd"],216480)

    def test_other_discrepancy_denies_lag(self):
        r,wires,session,refreshes,reads,trace=self.exercise("lag_changed_price")
        self.assertEqual(r["post_attempt_markers"],1)
        self.assertEqual(reads,[])
        self.assertIn("historical_rate_fields_and_values_match",trace[-1]["sync"]["trace"][0]["assessment"]["failed_checks"])

    def test_margin_not_renewed(self):
        r,wires,session,refreshes,reads,trace=self.exercise("lag_stale")
        self.assertEqual(r["post_attempt_markers"],1)
        self.assertEqual(reads,[])
        self.assertEqual(trace[-1]["status"],"insufficient_dispatch_window")

    def test_retry_higher_denied(self):
        r,wires,session,refreshes,reads,trace=self.exercise("retry_higher")
        self.assertEqual(r["post_attempt_markers"],1)
        self.assertEqual(reads,["operations"])
        self.assertEqual(trace[-1]["status"],"metadata_denied")

    def test_ambiguous_preserves_both_holds(self):
        r,wires,session,refreshes,reads,trace=self.exercise("ambiguous")
        self.assertEqual(r["post_attempt_markers"],4)
        self.assertEqual(r["ledger"]["reserved_nano_usd"],3000000)
        get=Mock()
        recovered=first._recover(self.root,lookup=get,lease_factory=sixth.SixthLease)
        self.assertEqual(recovered["status"],"ambiguous_without_recoverable_anchor")
        get.assert_not_called()

    def test_recover_current_anchor_retains_historical_hold(self):
        self.migrate()
        p=permission()
        with sixth.SixthLease(self.root,p) as lease:
            quote=gate._permission(payloads(216480),observed_at=first.utc(),metadata_started_at=first.utc(),
                  confirmation="fixture",expected_confirmation="fixture",history=216480).quote
            rid,_=durable.accounting.reserve(lease,"interpret",quote=quote,input_bound=16000,output_bound=1500)
            lease.mark_attempted(rid)
            c,g=adapted.responses("interpret",'{"content":"{}"}',"observed_shape")
            c["id"]=g["data"]["id"]="gen-fixture-sixth-recover"
            lease.record_completion(rid,c,semantic_valid=False)
        get=Mock(return_value=g)
        r=first._recover(self.root,lookup=get,lease_factory=sixth.SixthLease)
        get.assert_called_once_with("gen-fixture-sixth-recover")
        self.assertEqual(r["status"],"settled_stopped")
        self.assertFalse(r["proposal_may_continue"])
        self.assertEqual(sixth.inspect(self.root)["reserved_nano_usd"],1500000)
