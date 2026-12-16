import asyncio
from contextlib import asynccontextmanager
from datetime import timedelta
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch

from backend.security.budget import BudgetDenied
from backend.llm.openrouter import ProviderError
from experiments import agent_first_query as app
from experiments import agent_production_gate as gate
from experiments import agent_durable_query as durable
from experiments import agent_mcp_population as population
from experiments import agent_wire_integration as integration


class FixtureMixin:
    def setUp(self):
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        gate._fixture_ledger(self.root)
        gate.migrate(self.root,gate.MIGRATE_CONFIRM)

    def permit(self):
        now=app.utc()
        return gate.permission(gate._fixture_payloads(),observed_at=now,
                               metadata_started_at=now,confirmation=gate.TRIAL_CONFIRM)

    def pending(self,anchor=True,attempt=True):
        with gate._ProductionLease(self.root,self.permit()) as lease:
            rid,_=durable.accounting.reserve(lease,"interpret",quote=self.permit().quote,input_bound=16000,output_bound=1500)
            if attempt:
                lease.mark_attempted(rid)
            c,g=durable.accounting.fixture("interpret",route=durable.CANDIDATE)
            if anchor:
                lease.record_completion(rid,c,semantic_valid=True)
        return g

class EntryTests(FixtureMixin,unittest.TestCase):
    def test_read_only_fresh(self):
        self.assertEqual(app.fresh(self.root)["post_markers"],0)

    def test_recover_unconsumed_scope_denied(self):
        with self.assertRaises(BudgetDenied):
            app._recover(self.root,lookup=lambda _:self.fail("network"))

    def test_recover_anchor(self):
        g=self.pending()
        recovered=app._recover(self.root,lookup=lambda identifier:g)
        self.assertEqual(recovered["status"],"settled_stopped")
        self.assertFalse(recovered["proposal_may_continue"])
        self.assertEqual(recovered["ledger"]["spent_nano_usd"],60960)
        self.assertEqual(recovered["ledger"]["reserved_nano_usd"],0)
        self.assertEqual(app._recover(self.root,lookup=lambda _:self.fail("network"))["status"],"nothing_pending")

    def test_no_anchor_no_get(self):
        self.pending(anchor=False)
        result=app._recover(self.root,lookup=lambda _:self.fail("network"))
        self.assertEqual(result["status"],"ambiguous_without_recoverable_anchor")
        self.assertEqual(result["ledger"]["reserved_nano_usd"],1500000)

    def test_no_marker_no_get(self):
        self.pending(anchor=False,attempt=False)
        result=app._recover(self.root,lookup=lambda _:self.fail("network"))
        self.assertEqual(result["status"],"ambiguous_without_recoverable_anchor")

    def test_lookup_failure_retains(self):
        self.pending()
        def fail(_): raise ProviderError("fixture")
        result=app._recover(self.root,lookup=fail)
        self.assertEqual(result["status"],"lookup_unavailable_stopped")
        self.assertEqual(result["ledger"]["reserved_nano_usd"],1500000)

    def test_recovery_mismatch_retains(self):
        g=self.pending()
        g["data"]["total_cost"]="0.01"
        self.assertEqual(app._recover(self.root,lookup=lambda _:g)["status"],"uncertain_stopped")
        self.assertEqual(gate.inspect(self.root)["reserved_nano_usd"],1500000)

    def test_recovery_get_only(self):
        c,g=durable.accounting.fixture("interpret",route=durable.CANDIDATE)
        wire=integration.ScriptedWire(c,g,None)
        with patch.object(app,"verified_connection",wire):
            self.assertEqual(app._lookup("fixture-not-a-key",c["id"]),g)
        self.assertEqual(wire.methods,["GET"])

    def test_consent_noninteractive(self):
        with patch.object(app.sys.stdin,"isatty",return_value=False):
            with self.assertRaises(BudgetDenied):
                app._consent()

    def test_declined_no_key_or_network(self):
        with patch.object(app,"PRIVATE",self.root),patch.object(app,"_consent",side_effect=BudgetDenied("no")),patch.object(app,"read_key") as key,patch.object(app,"metadata") as get:
            with self.assertRaises(BudgetDenied):
                app.execute()
        key.assert_not_called(); get.assert_not_called()

    def test_same_key_for_metadata_and_runner(self):
        key="fixture-not-a-key"
        now=app.utc()
        with patch.object(app,"PRIVATE",self.root),patch.object(app,"_consent",return_value=(now,gate.TRIAL_CONFIRM)),patch.object(app,"read_key",return_value=key) as reader,patch.object(app,"metadata",return_value=(gate._fixture_payloads(),now)) as get,patch.object(app,"_run",new_callable=AsyncMock,return_value={"status":"abstain"}) as run:
            app.execute()
        reader.assert_called_once_with(self.root/"openrouter.key")
        get.assert_called_once_with(key)
        self.assertIs(run.await_args.args[2],key)

    def test_metadata_three_gets_same_key(self):
        data=gate._fixture_payloads()
        with patch.object(app,"get_json",side_effect=data) as get:
            result,_=app.metadata("fixture-not-a-key")
        self.assertEqual(result,list(data))
        self.assertEqual([c.args for c in get.call_args_list],[(s,"fixture-not-a-key") for s in ("key","models","endpoints")])

    def test_old_manual_evidence_denied_before_runner(self):
        now=app.utc()
        with patch.object(app,"PRIVATE",self.root),patch.object(app,"_consent",return_value=(now-timedelta(seconds=61),gate.TRIAL_CONFIRM)),patch.object(app,"read_key",return_value="fixture"),patch.object(app,"metadata",return_value=(gate._fixture_payloads(),now)),patch.object(app,"_run",new_callable=AsyncMock) as run:
            with self.assertRaises(BudgetDenied):
                app.execute()
        run.assert_not_called()
        self.assertEqual(gate.inspect(self.root)["scope_state"],"fresh")

    def test_report_exclusive(self):
        path=app._save_report(self.root,{"status":"fixture"})
        self.assertEqual(path.stat().st_mode & 0o777,0o600)
        with self.assertRaises(FileExistsError): app._save_report(self.root,{})

    def test_demo(self):
        r=app.demo()
        self.assertEqual(r["matched"],4)
        self.assertEqual(r["network_calls"],0)


class RunnerTests(FixtureMixin,unittest.TestCase):
    def exercise(self,match=True,fault=None):
        data=integration.records()
        replies=[{"structuredContent":{"result":json.dumps(p)},"content":[{"type":"text","text":json.dumps(p)}],"isError":False} for p in data]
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
        class Scripted(gate.ProductionDriver):
            def protocol(self,stage,raw,digest):
                c,g=durable.accounting.fixture(stage,route=durable.CANDIDATE)
                c["choices"]=[{"index":0,"finish_reason":"stop","message":json.loads(raw)}]
                if fault=="unknown_usage": g["data"]["num_media_prompt"]=None
                if fault=="identity_and_lookup_failure": c["model"]="fixture/other"
                wire=integration.ScriptedWire(c,g,"lookup_unavailable" if fault=="identity_and_lookup_failure" else None)
                wires.append(wire)
                self.factory=wire
                self.pause=lambda _:None
                return super().protocol(stage,raw,digest)
        pins=[{"input_sha256":i,"output_sha256":o} for i,o in population.DIGESTS] if match else []
        with patch.object(population.mcp_explorer,"official_commit",return_value=population.COMMIT),patch.object(population,"summarize",return_value=pins):
            result=asyncio.run(app._run(self.root,self.permit(),"fixture-not-a-key",args=app.fixed_args(self.root),
                    driver_factory=Scripted,sdk=(session_type,SimpleNamespace,transport,SimpleNamespace,population.SDK)))
        return result,wires,session.call_tool.await_count

    def test_runner_full_fixed_flow(self):
        r,wires,calls=self.exercise()
        self.assertEqual(r["status"],"answered")
        self.assertEqual(r["post_attempt_markers"],6)
        self.assertEqual(calls,5)
        self.assertEqual(r["ledger"]["spent_nano_usd"],360960)
        self.assertEqual(r["ledger"]["scope_state"],"closed")
        self.assertTrue(all(w.methods==["POST","GET"] for w in wires))

    def test_runner_pin_change_no_post(self):
        r,wires,calls=self.exercise(match=False)
        self.assertEqual(r["status"],"abstain")
        self.assertEqual(r["post_attempt_markers"],0)
        self.assertEqual(calls,0)
        self.assertEqual(wires,[])
        self.assertEqual(r["ledger"]["scope_state"],"closed")

    def test_runner_unknown_usage_no_mcp(self):
        r,wires,calls=self.exercise(fault="unknown_usage")
        self.assertEqual(r["status"],"abstain")
        self.assertEqual(r["post_attempt_markers"],1)
        self.assertEqual(calls,0)
        self.assertEqual(r["ledger"]["spent_nano_usd"],60960)
        self.assertEqual(r["ledger"]["scope_state"],"closed")


    def test_trace_preserves_failure_before_lookup(self):
        r,wires,calls=self.exercise(fault="identity_and_lookup_failure")
        self.assertEqual(r["status"],"abstain")
        self.assertEqual(r["reason"],"wire_lookup_failed")
        self.assertEqual(calls,0)
        trace=r["stage_trace"][0]
        self.assertEqual(trace["proposal_validation_code"],"reported_identity_mismatch")
        self.assertEqual(trace["completion_metadata"]["model"],"fixture/other")
        self.assertEqual(trace["lookup_http_status"],404)
        self.assertEqual(trace["lookup_attempts"],3)
        self.assertFalse(trace["downstream_released"])
