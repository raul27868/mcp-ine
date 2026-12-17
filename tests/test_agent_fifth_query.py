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
from backend.llm.openrouter import ProviderError
from backend.security.budget import Budget, BudgetDenied
from experiments import agent_fourth_query as fourth
from experiments import agent_fifth_query as fifth
from experiments import agent_first_query as first
from experiments import agent_production_gate as gate
from experiments import agent_durable_query as durable
from experiments import agent_metadata_adaptation as adapted
from experiments import agent_wire_integration as integration
from experiments import agent_delegated_flow as delegated
from experiments import agent_mcp_population as population
from test_agent_fourth_query import fixture as third_fixture, permission as fourth_permission


def fixture(root):
    third_fixture(root)
    fourth.migrate(root,fourth.MIGRATE)
    p=fourth_permission()
    with fourth.FourthLease(root,p) as lease:
        for stage,cost,n_i,n_o,normalized_o in (
                ("interpret","0.000029592",531,117,119),
                ("operations","0.000022176",474,75,77),
                ("tables","0.000023880",527,78,79),
                ("groups",None,0,0,0)):
            wire=wire_body(Prepared(None,"structured",build_body(stage,"structured",adapted.ROUTE,"fixture",{})),adapted.ROUTE)
            rid,_=durable.accounting.reserve(lease,stage,quote=p.quote,input_bound=16000,output_bound=1500,
                                            request_hash=hashlib.sha256(wire).hexdigest())
            if cost is None:
                def fail(_): raise ProviderError("fixture_timeout")
                try: lease.dispatch(rid,wire,fail)
                except ProviderError: pass
                break
            c,g=adapted.responses(stage,'{"content":"{}"}',"observed_shape")
            c["id"]=g["data"]["id"]="gen-fixture-fourth-"+stage
            c["usage"].update(cost=cost,prompt_tokens=n_i,completion_tokens=n_o,total_tokens=n_i+n_o)
            g["data"].update(total_cost=cost,native_tokens_prompt=n_i,tokens_completion=normalized_o,native_tokens_completion=n_o)
            lease.dispatch(rid,wire,lambda _:None)
            lease.record_completion(rid,c,semantic_valid=True)
            assert lease.settle(rid,g)["status"]=="settled"


def permission():
    return fifth.permission(first.utc(),monotonic(),fifth.CONSENT)


def payloads(spent):
    p=gate._fixture_payloads()
    n=2*10**9-spent
    p[0]["data"].update(usage=f"{spent//10**9}.{spent%10**9:09d}",limit_remaining=f"{n//10**9}.{n%10**9:09d}")
    return p


class FifthTests(unittest.TestCase):
    def setUp(self):
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        fixture(self.root)

    def migrate(self):
        return fifth.migrate(self.root,fifth.MIGRATE)

    def test_migration(self):
        self.assertEqual(self.migrate(),dict(schema_version=5,scope_state="fresh",scope_stopped=True,
                        journal_rows=0,post_markers=0,spent_nano_usd=187608,reserved_nano_usd=1500000,
                        historical_hold_nano_usd=1500000,query_reserved_nano_usd=0,stopped=True))
        self.assertEqual((self.root/fifth.BACKUP).stat().st_mode & 0o777,0o600)
        with self.assertRaises(BudgetDenied): self.migrate()

    def test_hold_cannot_be_reconciled(self):
        self.migrate()
        with closing(sqlite3.connect(self.root/gate.DATABASE)) as db:
            rid=db.execute("SELECT id FROM journal_fourth WHERE stage='groups'").fetchone()[0]
        with self.assertRaises(sqlite3.IntegrityError): Budget(self.root/gate.DATABASE).reconcile(rid,0)
        self.assertEqual(fifth.inspect(self.root)["reserved_nano_usd"],1500000)

    def test_archives_immutable(self):
        self.migrate()
        with closing(sqlite3.connect(self.root/gate.DATABASE)) as db:
            for suffix in fifth.SUFFIXES:
                with self.assertRaises(sqlite3.IntegrityError): db.execute("UPDATE journal_"+suffix+" SET issues='[]'")
            db.execute("DROP TRIGGER journal_fourth_update_immutable")
            db.commit()
        with self.assertRaises(BudgetDenied): fifth.inspect(self.root)

    def test_backup_tamper(self):
        self.migrate()
        with closing(sqlite3.connect(self.root/fifth.BACKUP)) as db:
            db.execute("UPDATE journal SET issues='[]' WHERE stage='groups'")
            db.commit()
        with self.assertRaises(BudgetDenied): fifth.inspect(self.root)

    def test_old_phrase_denied(self):
        with self.assertRaises(BudgetDenied): fifth.migrate(self.root,fourth.MIGRATE)
        self.assertFalse((self.root/fifth.BACKUP).exists())

    def test_old_permit_denied(self):
        self.migrate()
        with self.assertRaises(BudgetDenied): fifth.FifthLease(self.root,fourth_permission())

    def test_manual_stop(self):
        self.migrate()
        Budget(self.root/gate.DATABASE).stop()
        with self.assertRaises(BudgetDenied): fifth.FifthLease(self.root,permission())

    def test_no_repeat(self):
        self.migrate()
        p=permission()
        with fifth.FifthLease(self.root,p) as lease:
            self.assertEqual(lease.status()["reserved_nano_usd"],1500000)
        with self.assertRaises(BudgetDenied): fifth.FifthLease(self.root,p)

    def test_no_marker_when_margin_low(self):
        self.migrate()
        p=permission()
        with fifth.FifthLease(self.root,p) as lease:
            wire=wire_body(Prepared(None,"structured",build_body("interpret","structured",adapted.ROUTE,"fixture",{})),adapted.ROUTE)
            quote=gate._permission(payloads(187608),observed_at=first.utc(),metadata_started_at=first.utc(),
                 confirmation="fixture",expected_confirmation="fixture",history=187608).quote
            rid,_=durable.accounting.reserve(lease,"interpret",quote=quote,input_bound=16000,output_bound=1500,request_hash=hashlib.sha256(wire).hexdigest())
            lease.stage_deadline=monotonic()+1
            lease.stage_quote_at=first.utc()
            send=Mock()
            with self.assertRaises(BudgetDenied): lease.dispatch(rid,wire,send)
            send.assert_not_called()
        s=fifth.inspect(self.root)
        self.assertEqual(s["post_markers"],0)
        self.assertEqual(s["query_reserved_nano_usd"],1500000)

    def test_prior_generations_blocked(self):
        self.migrate()
        p=permission()
        with fifth.FifthLease(self.root,p) as lease:
            quote=gate._permission(payloads(187608),observed_at=first.utc(),metadata_started_at=first.utc(),
                confirmation="fixture",expected_confirmation="fixture",history=187608).quote
            rid,_=durable.accounting.reserve(lease,"interpret",quote=quote,input_bound=16000,output_bound=1500)
            lease.mark_attempted(rid)
            c,_=adapted.responses("interpret",'{"content":"{}"}',"observed_shape")
            for gen in ("gen-fixture-prior","gen-fixture-second","gen-fixture-third","gen-fixture-fourth-tables"):
                c["id"]=gen
                with self.assertRaises(BudgetDenied): lease.record_completion(rid,c,semantic_valid=False)

    def test_declined_no_key_or_network(self):
        self.migrate()
        with patch.object(fifth,"PRIVATE",self.root),patch.object(fifth.sys.stdin,"isatty",return_value=True),patch.object(fifth.sys.stdout,"isatty",return_value=True),patch("builtins.input",return_value="NO"),patch.object(fifth,"read_key") as key,patch.object(fifth,"refresh") as get:
            with self.assertRaises(BudgetDenied): fifth.execute()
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
        class Driver(fifth.FifthDriver):
            def protocol(self,stage,raw,digest):
                c,g=adapted.responses(stage,raw,"observed_shape")
                c["id"]=g["data"]["id"]="gen-fixture-fifth-"+stage
                msg=c["choices"][0]["message"]
                msg["content"]=json.dumps(delegated.fixture_proposal(stage,json.loads(msg["content"]),"total"))
                self.factory=integration.ScriptedWire(c,g,"post_timeout" if case=="ambiguous" and stage=="groups" else None)
                self.pause=lambda _:None
                wires.append(self.factory)
                def get(key,permit):
                    data=payloads(self.lease.status()["spent_nano_usd"])
                    if case=="changed_usage" and stage=="groups": data[0]["data"]["usage"]="0.01"
                    refreshes.append(stage)
                    return data,first.utc(),monotonic()-29 if case=="stale" and stage=="groups" else monotonic()
                with patch.object(fifth,"refresh",side_effect=get):
                    return super().protocol(stage,raw,digest)
        pins=[{"input_sha256":i,"output_sha256":o} for i,o in population.DIGESTS]
        with patch.object(population.mcp_explorer,"official_commit",return_value=population.COMMIT),patch.object(population,"summarize",return_value=pins):
            r=asyncio.run(first._run(self.root,p,"fixture-not-a-key",args=first.fixed_args(self.root),
                    driver_factory=Driver,lease_factory=fifth.FifthLease,inspect=fifth.inspect,history=fifth.HISTORY,
                    historical_reserved=fifth.HOLD,query_timeout=180,
                    sdk=(session_type,SimpleNamespace,transport,SimpleNamespace,population.SDK)))
        return r,wires,session,refreshes

    def test_integrated_success_with_hold(self):
        r,wires,session,refreshes=self.exercise("complete")
        self.assertEqual(r["status"],"answered")
        self.assertEqual(r["query_spent_nano_usd"],202752)
        self.assertEqual(r["ledger"]["spent_nano_usd"],390360)
        self.assertEqual(r["ledger"]["reserved_nano_usd"],1500000)
        self.assertEqual(r["ledger"]["query_reserved_nano_usd"],0)
        self.assertEqual(r["post_attempt_markers"],6)
        self.assertEqual(session.call_tool.await_count,5)
        self.assertEqual(len(refreshes),6)
        self.assertTrue(all(w.methods==["POST","GET"] for w in wires))

    def test_changed_usage_stops_before_new_marker(self):
        r,wires,session,refreshes=self.exercise("changed_usage")
        self.assertEqual(r["status"],"abstain")
        self.assertEqual(r["post_attempt_markers"],3)
        self.assertEqual(wires[-1].methods,[])
        self.assertEqual(r["ledger"]["reserved_nano_usd"],1500000)

    def test_stale_stops_before_new_marker(self):
        r,wires,session,refreshes=self.exercise("stale")
        self.assertEqual(r["status"],"abstain")
        self.assertEqual(r["post_attempt_markers"],3)
        self.assertEqual(wires[-1].methods,[])

    def test_ambiguous_preserves_both_holds(self):
        r,wires,session,refreshes=self.exercise("ambiguous")
        self.assertEqual(r["status"],"abstain")
        self.assertEqual(r["post_attempt_markers"],4)
        self.assertEqual(r["ledger"]["reserved_nano_usd"],3000000)
        get=Mock()
        recovered=first._recover(self.root,lookup=get,lease_factory=fifth.FifthLease)
        self.assertEqual(recovered["status"],"ambiguous_without_recoverable_anchor")
        get.assert_not_called()

    def test_refresh_gets_three_only(self):
        p=permission()
        data=payloads(187608)
        with patch.object(fifth,"get_json",side_effect=data) as get:
            found,started,mono=fifth.refresh("fixture-not-a-key",p)
        self.assertEqual(found,list(data))
        self.assertEqual([x.args[0] for x in get.call_args_list],["key","models","endpoints"])

    def test_recover_current_anchor_retains_historical_hold(self):
        self.migrate()
        p=permission()
        with fifth.FifthLease(self.root,p) as lease:
            quote=gate._permission(payloads(187608),observed_at=first.utc(),metadata_started_at=first.utc(),
                  confirmation="fixture",expected_confirmation="fixture",history=187608).quote
            rid,_=durable.accounting.reserve(lease,"interpret",quote=quote,input_bound=16000,output_bound=1500)
            lease.mark_attempted(rid)
            c,g=adapted.responses("interpret",'{"content":"{}"}',"observed_shape")
            c["id"]=g["data"]["id"]="gen-fixture-fifth-recover"
            lease.record_completion(rid,c,semantic_valid=False)
        get=Mock(return_value=g)
        r=first._recover(self.root,lookup=get,lease_factory=fifth.FifthLease)
        get.assert_called_once_with("gen-fixture-fifth-recover")
        self.assertEqual(r["status"],"settled_stopped")
        self.assertFalse(r["proposal_may_continue"])
        self.assertEqual(fifth.inspect(self.root)["reserved_nano_usd"],1500000)

    def test_expired_permission(self):
        self.migrate()
        p=permission()
        from dataclasses import replace
        p=replace(p,deadline=monotonic()-1)
        with self.assertRaises(BudgetDenied): fifth.FifthLease(self.root,p)
