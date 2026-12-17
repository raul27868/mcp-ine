"""D.3.16 tests; only private temporary fixtures and fake HTTP."""
import asyncio
from contextlib import closing, asynccontextmanager
from datetime import timedelta
import hashlib
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from time import monotonic
from types import SimpleNamespace
import unittest
from unittest.mock import patch, AsyncMock

from backend.agent.context import QueryContext
from backend.agent.llm_adapter import Prepared, build_body, AdapterError
from backend.llm.agent_transport import wire_body
from backend.security.budget import BudgetDenied
from experiments import agent_eighth_query as eighth
from experiments import agent_seventh_query as seventh
from experiments import agent_first_query as first
from experiments import agent_deferred_economics as deferred
from experiments import agent_durable_query as durable
from experiments import agent_metadata_adaptation as adapted
from experiments import agent_metadata_sync as sync
from experiments import agent_wire_integration as integration
from experiments import agent_delegated_flow as delegated
from experiments import agent_mcp_population as population
from test_agent_seventh_query import fixture as sixth_fixture, permission as seventh_permission


def fixture(root):
    sixth_fixture(root)
    seventh.migrate(root,seventh.MIGRATE)
    costs=(28872,22032,23448,44472,51048,43056)
    inputs=(531,474,527,683,879,804)
    outputs=(112,74,75,195,208,165)
    observed=(241608,241608,241608,292512,292512,360432)
    with seventh.SeventhLease(root,seventh_permission()) as lease:
        for i,stage in enumerate(eighth.STAGES):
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
            c["id"]=g["data"]["id"]="gen-fixture-seventh-archive-"+stage
            c["usage"].update(cost=cost,prompt_tokens=inputs[i],completion_tokens=outputs[i],total_tokens=inputs[i]+outputs[i])
            g["data"].update(total_cost=cost,native_tokens_prompt=inputs[i],tokens_completion=outputs[i],native_tokens_completion=outputs[i])
            lease.dispatch(rid,body,lambda _:None)
            lease.record_completion(rid,c,semantic_valid=i<5)
            assert lease.settle(rid,g)["status"]==("settled" if i<5 else "settled_stopped")


def permission():
    return eighth.permission(first.utc(),monotonic(),eighth.CONSENT)


class EighthTests(unittest.TestCase):
    def setUp(self):
        temp=TemporaryDirectory(prefix="ine-eighth-draft-")
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        fixture(self.root)

    def migrate(self):
        return eighth.migrate(self.root,eighth.MIGRATE)

    def test_migration(self):
        self.assertEqual(self.migrate(),dict(schema_version=8,scope_state="fresh",scope_stopped=True,
                        journal_rows=0,post_markers=0,spent_nano_usd=454536,reserved_nano_usd=1500000,
                        historical_hold_nano_usd=1500000,query_reserved_nano_usd=0,stopped=True))
        with closing(sqlite3.connect(self.root/"budget.sqlite")) as db:
            self.assertEqual([r[0] for r in eighth._rows(db,eighth.OBS_ARCHIVE)],list(eighth.STAGES))
            self.assertEqual(eighth._rows(db,eighth.OBS_TABLE),[])
            with self.assertRaises(sqlite3.IntegrityError):
                db.execute("DELETE FROM aggregate_observation_seventh")
        with self.assertRaises(BudgetDenied): self.migrate()

    def test_prior_scope_not_reusable(self):
        self.migrate()
        with self.assertRaises(BudgetDenied): eighth.EighthLease(self.root,seventh_permission())

    def test_timing_shared_deadline(self):
        p=permission()
        ctx=QueryContext("fixture-owner","fixture-query")
        s=eighth.DeadlineSession(ctx,population.QUESTION,adapted.ROUTE,p)
        s.started=s.clock()-100
        s._time()
        with patch.object(eighth,"time_left",return_value=0):
            with self.assertRaises(AdapterError): s._time()
        s.close()

    def test_execute_denied_before_consent_when_not_fresh(self):
        with patch.object(eighth,"PRIVATE",self.root),patch.object(eighth,"read_key") as key,patch.object(eighth,"refresh") as refresh:
            with self.assertRaises(BudgetDenied): eighth.execute()
            key.assert_not_called()
            refresh.assert_not_called()

    def test_execute_rejects_bad_consent_before_key(self):
        self.migrate()
        with patch.object(eighth,"PRIVATE",self.root),patch.object(eighth.sys.stdin,"isatty",return_value=True),patch.object(eighth.sys.stdout,"isatty",return_value=True),patch("builtins.input",return_value="NO"),patch("builtins.print"),patch.object(eighth,"read_key") as key,patch.object(first,"_run",new_callable=AsyncMock) as run:
            with self.assertRaises(BudgetDenied): eighth.execute()
            key.assert_not_called()
            run.assert_not_called()
        self.assertEqual(eighth.inspect(self.root)["scope_state"],"fresh")

    def test_execute_fixed_report_and_budget_parameters(self):
        self.migrate()
        fake={"status":"answered","response":"fixture","evidence":{"value":1234}}
        with patch.object(eighth,"PRIVATE",self.root),patch.object(eighth.sys.stdin,"isatty",return_value=True),patch.object(eighth.sys.stdout,"isatty",return_value=True),patch("builtins.input",return_value=eighth.CONSENT),patch("builtins.print"),patch.object(eighth,"read_key",return_value="fixture-not-a-real-key") as key,patch.object(first,"_run",new_callable=AsyncMock,return_value=fake) as run:
            r=eighth.execute()
            key.assert_called_once_with(self.root/"openrouter.key")
            self.assertEqual(run.await_args.args[0],self.root)
            self.assertEqual(run.await_args.kwargs["history"],454536)
            self.assertEqual(run.await_args.kwargs["historical_reserved"],1500000)
            self.assertLessEqual(run.await_args.kwargs["query_timeout"],180)
            self.assertEqual(r["status"],"answered")
            self.assertEqual(len(r["scope_notes"]),3)
            self.assertEqual(Path(r["report_saved"]).parent,self.root/"f4-4d3-eighth")

    def test_finish_after_expiry_does_not_expose_answer(self):
        with patch.object(eighth,"time_left",return_value=0):
            r=eighth.finish_result({"status":"answered","response":"fixture","evidence":{"value":1234}},permission())
        self.assertEqual(r["status"],"abstain")
        self.assertIsNone(r["response"])
        self.assertIsNone(r["evidence"])
        self.assertEqual(r["scope_notes"],[])

    def test_refresh_delegates_to_existing_get_only_path(self):
        p=permission()
        with patch.object(seventh,"refresh",return_value=("fixture",None,None)) as refresh:
            with self.assertRaises(BudgetDenied): eighth.refresh("fixture-not-a-key",p)
            refresh.assert_not_called()
            self.assertEqual(eighth.refresh("mocked-nonreal-key",p),("fixture",None,None))
            refresh.assert_called_once_with("mocked-nonreal-key",p)

    def exercise(self,review):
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
        class Driver(eighth.EighthDriver):
            def __init__(self,*args):
                super().__init__(*args,factory=integration.ScriptedWire({}, {}, None),pause=lambda _:None)
            def protocol(self,stage,raw,digest):
                c,g=adapted.responses(stage,raw,"observed_shape")
                c["id"]=g["data"]["id"]="gen-fixture-eighth-"+stage
                msg=c["choices"][0]["message"]
                proposal=delegated.fixture_proposal(stage,json.loads(msg["content"]),"total")
                if stage=="respond":
                    proposal={"decision":"abstain" if review else "confirm",
                              "evidence_refs":proposal["evidence_refs"],"calculation_refs":[],
                              "limitations":["requires_review"] if review else ["single_date","total_only"]}
                msg["content"]=json.dumps(proposal)
                self.factory=integration.ScriptedWire(c,g,None)
                wires.append(self.factory)
                with patch.object(eighth,"refresh",return_value=(sync.fixture_payloads(eighth.HISTORY),first.utc(),monotonic())):
                    return super().protocol(stage,raw,digest)
        pins=[{"input_sha256":i,"output_sha256":o} for i,o in population.DIGESTS]
        with patch.object(population.mcp_explorer,"official_commit",return_value=population.COMMIT),patch.object(population,"summarize",return_value=pins):
            r=asyncio.run(first._run(self.root,p,"fixture-not-a-key",args=first.fixed_args(self.root),
                    driver_factory=Driver,lease_factory=eighth.EighthLease,inspect=eighth.inspect,history=eighth.HISTORY,
                    historical_reserved=eighth.HOLD,query_timeout=180,
                    sdk=(session_type,SimpleNamespace,transport,SimpleNamespace,population.SDK)))
        r=eighth.finish_result(r,p)
        self.assertEqual(r["ledger"]["spent_nano_usd"],657288)
        self.assertEqual(r["ledger"]["reserved_nano_usd"],1500000)
        self.assertEqual(r["post_attempt_markers"],6)
        self.assertEqual(session.call_tool.await_count,5)
        self.assertTrue(all(w.methods==["POST","GET"] for w in wires))
        return r

    def test_respond_scope_notes(self):
        r=self.exercise(False)
        self.assertEqual(r["status"],"answered")
        self.assertEqual(r["evidence"]["value"],1234)
        self.assertEqual(len(r["scope_notes"]),3)
        before=eighth.inspect(self.root)
        audit=eighth.audit(self.root,lambda:sync.fixture_payloads(before["spent_nano_usd"])[0])
        self.assertEqual(audit["relation"],"exact_confirmed_total")
        self.assertFalse(audit["historical_hold_released"])
        self.assertTrue(audit["ledger_unchanged"])
        with patch.object(eighth,"PRIVATE",self.root),patch.object(eighth,"read_key") as key:
            recovery=eighth.recover()
            key.assert_not_called()
        self.assertEqual(recovery["status"],"nothing_pending")
        self.assertEqual(eighth.inspect(self.root),before)

    def test_respond_review_blocks(self):
        r=self.exercise(True)
        self.assertEqual(r["status"],"abstain")
        self.assertEqual(r["reason"],"final_review_required")
        self.assertIsNone(r["response"])
        self.assertIsNone(r["evidence"])
        self.assertEqual(r["scope_notes"],[])


if __name__=="__main__":
    unittest.main()

