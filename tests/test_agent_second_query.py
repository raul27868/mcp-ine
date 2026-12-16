import asyncio
from contextlib import closing, asynccontextmanager
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from types import SimpleNamespace
from unittest.mock import patch, AsyncMock

from backend.security.budget import Budget, BudgetDenied
from experiments import agent_second_query as second
from experiments import agent_first_query as first
from experiments import agent_production_gate as gate
from experiments import agent_durable_query as durable
from experiments import agent_metadata_adaptation as adapted
from experiments import agent_wire_integration as integration
from experiments import agent_mcp_population as population


def fixture(root):
    gate._fixture_ledger(root)
    gate.migrate(root,gate.MIGRATE_CONFIRM)
    stamp=first.utc()
    permit=gate.permission(gate._fixture_payloads(),observed_at=stamp,metadata_started_at=stamp,confirmation=gate.TRIAL_CONFIRM)
    with gate._ProductionLease(root,permit) as lease:
        rid,_=durable.accounting.reserve(lease,"interpret",quote=permit.quote,input_bound=16000,output_bound=1500)
        lease.mark_attempted(rid)
        c,g=adapted.responses("interpret",'{"content":"{}"}',"observed_shape")
        c["id"]=g["data"]["id"]="gen-fixture-prior"
        lease.record_completion(rid,c,semantic_valid=False)
    first._recover(root,lookup=lambda _:g)


def permission():
    payloads=gate._fixture_payloads()
    payloads[0]["data"].update(usage="0.000034752",limit_remaining="1.999965248")
    stamp=first.utc()
    return second.permission(payloads,stamp,stamp,second.CONSENT)


class SecondTests(unittest.TestCase):
    def setUp(self):
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        fixture(self.root)

    def migrate(self):
        return second.migrate(self.root,second.MIGRATE)

    def test_prior(self):
        self.assertEqual(second.inspect(self.root)["spent_nano_usd"],34752)
        self.assertEqual(second.inspect(self.root)["schema_version"],1)

    def test_migration(self):
        state=self.migrate()
        self.assertEqual(state,dict(schema_version=2,scope_state="fresh",scope_stopped=True,
                    journal_rows=0,post_markers=0,spent_nano_usd=34752,reserved_nano_usd=0,stopped=True))
        self.assertEqual((self.root/second.BACKUP).stat().st_mode & 0o777,0o600)
        with self.assertRaises(BudgetDenied):
            first.fresh(self.root)

    def test_wrong_confirmation(self):
        with self.assertRaises(BudgetDenied):
            second.migrate(self.root,"")
        self.assertFalse((self.root/second.BACKUP).exists())

    def test_no_repeat(self):
        self.migrate()
        with self.assertRaises(BudgetDenied):
            self.migrate()

    def test_archive_tamper(self):
        self.migrate()
        with closing(sqlite3.connect(self.root/gate.DATABASE)) as db:
            db.execute("UPDATE journal_first SET issues='[]'")
            db.commit()
        with self.assertRaises(BudgetDenied):
            second.inspect(self.root)

    def test_history_tamper(self):
        self.migrate()
        with closing(sqlite3.connect(self.root/gate.DATABASE)) as db:
            db.execute("UPDATE calls SET actual=0 WHERE actual=33792")
            db.commit()
        with self.assertRaises(BudgetDenied):
            second.inspect(self.root)

    def test_old_usage_denied(self):
        stamp=first.utc()
        with self.assertRaises(BudgetDenied):
            second.permission(gate._fixture_payloads(),stamp,stamp,second.CONSENT)

    def test_old_phrase_denied(self):
        stamp=first.utc()
        with self.assertRaises(BudgetDenied):
            second.permission(gate._fixture_payloads(),stamp,stamp,gate.TRIAL_CONFIRM)

    def test_one_scope(self):
        self.migrate()
        p=permission()
        with second.SecondLease(self.root,p) as lease:
            self.assertEqual(lease.status()["historical_spent_nano_usd"],34752)
        with self.assertRaises(BudgetDenied):
            second.SecondLease(self.root,p)
        self.assertEqual(second.inspect(self.root)["scope_state"],"closed")

    def test_admin_stop(self):
        self.migrate()
        Budget(self.root/gate.DATABASE).stop()
        with self.assertRaises(BudgetDenied):
            second.SecondLease(self.root,permission())

    def test_offline_flow(self):
        self.migrate()
        p=permission()
        records=integration.records()
        calls=[]
        wires=[]
        async def call(tool,args):
            payload=json.dumps(records[len(calls)])
            calls.append(tool)
            return {"tool":tool,"status":"ok","isError":False,"result":{
                "structuredContent":{"result":payload},"content":[{"type":"text","text":payload}]}}
        class Driver(second.SecondDriver):
            def protocol(self,stage,raw,digest):
                c,g=adapted.responses(stage,raw,"observed_shape")
                self.factory=integration.ScriptedWire(c,g,None)
                wires.append(self.factory)
                return super().protocol(stage,raw,digest)
        report=population.new_report()
        with second.SecondLease(self.root,p) as lease:
            driver=Driver(lease,p,"fixture-not-a-key",pause=lambda _:None)
            try:
                asyncio.run(population.flow(call,report,proposal_handler=driver))
            finally:
                driver.close()
        self.assertEqual(report["status"],"answered")
        self.assertEqual(len(calls),5)
        self.assertEqual(sum(w.methods.count("POST") for w in wires),6)
        state=second.inspect(self.root)
        self.assertEqual(state["spent_nano_usd"],34752+202752)
        self.assertEqual(state["reserved_nano_usd"],0)
        self.assertEqual(state["scope_state"],"closed")
        with self.assertRaises(BudgetDenied):
            second.SecondLease(self.root,p)


    def test_terminal_recovery(self):
        self.migrate()
        p=permission()
        with second.SecondLease(self.root,p) as lease:
            rid,_=durable.accounting.reserve(lease,"interpret",quote=p.quote,input_bound=16000,output_bound=1500)
            lease.mark_attempted(rid)
            c,g=adapted.responses("interpret",'{"content":"{}"}',"observed_shape")
            lease.record_completion(rid,c,semantic_valid=False)
        recovered=first._recover(self.root,lookup=lambda _:g,lease_factory=second.SecondLease)
        self.assertEqual(recovered["status"],"settled_stopped")
        self.assertFalse(recovered["proposal_may_continue"])
        self.assertEqual(second.inspect(self.root)["spent_nano_usd"],34752+33792)
        self.assertEqual(second.inspect(self.root)["reserved_nano_usd"],0)

    def test_old_permission_denied(self):
        self.migrate()
        stamp=first.utc()
        p=gate.permission(gate._fixture_payloads(),observed_at=stamp,metadata_started_at=stamp,confirmation=gate.TRIAL_CONFIRM)
        with self.assertRaises(BudgetDenied):
            second.SecondLease(self.root,p)

    def test_replayed_generation_denied(self):
        self.migrate()
        p=permission()
        with second.SecondLease(self.root,p) as lease:
            rid,_=durable.accounting.reserve(lease,"interpret",quote=p.quote,input_bound=16000,output_bound=1500)
            lease.mark_attempted(rid)
            c,_=adapted.responses("interpret",'{"content":"{}"}',"observed_shape")
            c["id"]="gen-fixture-prior"
            with self.assertRaises(BudgetDenied):
                lease.record_completion(rid,c,semantic_valid=False)
        self.assertEqual(second.inspect(self.root)["reserved_nano_usd"],1500000)

    def test_full_runner(self):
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
        class Driver(second.SecondDriver):
            def protocol(self,stage,raw,digest):
                c,g=adapted.responses(stage,raw,"observed_shape")
                self.factory=integration.ScriptedWire(c,g,None)
                self.pause=lambda _:None
                wires.append(self.factory)
                return super().protocol(stage,raw,digest)
        pins=[{"input_sha256":i,"output_sha256":o} for i,o in population.DIGESTS]
        with patch.object(population.mcp_explorer,"official_commit",return_value=population.COMMIT),patch.object(population,"summarize",return_value=pins):
            r=asyncio.run(first._run(self.root,p,"fixture-not-a-key",args=first.fixed_args(self.root),
                    driver_factory=Driver,lease_factory=second.SecondLease,inspect=second.inspect,history=second.HISTORY,
                    sdk=(session_type,SimpleNamespace,transport,SimpleNamespace,population.SDK)))
        self.assertEqual(r["status"],"answered")
        self.assertEqual(r["query_spent_nano_usd"],202752)
        self.assertEqual(r["ledger"]["spent_nano_usd"],237504)
        self.assertEqual(r["post_attempt_markers"],6)
        self.assertEqual(session.call_tool.await_count,5)
        self.assertTrue(all(w.methods==["POST","GET"] for w in wires))

    def test_declined_no_key_or_network(self):
        self.migrate()
        with patch.object(second,"PRIVATE",self.root),patch.object(second.sys.stdin,"isatty",return_value=True),patch.object(second.sys.stdout,"isatty",return_value=True),patch("builtins.input",return_value="NO"),patch.object(second,"read_key") as key,patch.object(first,"metadata") as get:
            with self.assertRaises(BudgetDenied):
                second.execute()
        key.assert_not_called()
        get.assert_not_called()
        self.assertEqual(second.inspect(self.root)["scope_state"],"fresh")
