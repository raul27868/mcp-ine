import asyncio
from contextlib import closing, asynccontextmanager
import hashlib
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from types import SimpleNamespace
from unittest.mock import patch, AsyncMock

from backend.agent.llm_adapter import Prepared, build_body
from backend.llm.agent_transport import wire_body
from backend.security.budget import Budget, BudgetDenied
from experiments import agent_third_query as third
from experiments import agent_second_query as second
from experiments import agent_first_query as first
from experiments import agent_production_gate as gate
from experiments import agent_durable_query as durable
from experiments import agent_metadata_adaptation as adapted
from experiments import agent_wire_integration as integration
from experiments import agent_semantic_refinement as semantic
from experiments import agent_semantic_policy as policy
from experiments import agent_mcp_population as population
from test_agent_second_query import fixture as first_fixture, permission as second_permission


def fixture(root):
    first_fixture(root)
    second.migrate(root,second.MIGRATE)
    p=second_permission()
    with second.SecondLease(root,p) as lease:
        wire=wire_body(Prepared(None,"structured",build_body("interpret","structured",adapted.ROUTE,"fixture",{})),adapted.ROUTE)
        rid,_=durable.accounting.reserve(lease,"interpret",quote=p.quote,input_bound=16000,output_bound=1500,
                                        request_hash=hashlib.sha256(wire).hexdigest())
        c,g=adapted.responses("interpret",'{"content":"{}"}',"observed_shape")
        c["id"]=g["data"]["id"]="gen-fixture-second"
        c["usage"].update(cost="0.000033216",prompt_tokens=628,completion_tokens=126,total_tokens=754)
        g["data"].update(total_cost="0.000033216",tokens_completion=129,native_tokens_completion=126)
        lease.dispatch(rid,wire,lambda _:None)
        lease.record_completion(rid,c,semantic_valid=False)
        outcome=lease.settle(rid,g)
        assert outcome["status"]=="settled_stopped" and outcome["actual_nano_usd"]==33216


def permission():
    payloads=gate._fixture_payloads()
    payloads[0]["data"].update(usage="0.000067968",limit_remaining="1.999932032")
    stamp=first.utc()
    return third.permission(payloads,stamp,stamp,third.CONSENT)


class ThirdTests(unittest.TestCase):
    def setUp(self):
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        fixture(self.root)

    def migrate(self):
        return third.migrate(self.root,third.MIGRATE)

    def test_prior(self):
        self.assertEqual(third.inspect(self.root)["spent_nano_usd"],67968)
        self.assertEqual(third.inspect(self.root)["scope_state"],"closed")

    def test_migration(self):
        self.assertEqual(self.migrate(),dict(schema_version=3,scope_state="fresh",scope_stopped=True,
                    journal_rows=0,post_markers=0,spent_nano_usd=67968,reserved_nano_usd=0,stopped=True))
        self.assertEqual((self.root/third.BACKUP).stat().st_mode & 0o777,0o600)
        with self.assertRaises(BudgetDenied): second.inspect(self.root)
        with self.assertRaises(BudgetDenied): first.fresh(self.root)

    def test_denied_confirmation(self):
        with self.assertRaises(BudgetDenied): third.migrate(self.root,second.MIGRATE)
        self.assertFalse((self.root/third.BACKUP).exists())

    def test_no_repeat(self):
        self.migrate()
        with self.assertRaises(BudgetDenied): self.migrate()

    def test_first_archive_tamper(self):
        self.migrate()
        with closing(sqlite3.connect(self.root/gate.DATABASE)) as db:
            db.execute("UPDATE journal_first SET issues='[]'")
            db.commit()
        with self.assertRaises(BudgetDenied): third.inspect(self.root)

    def test_second_archive_tamper(self):
        self.migrate()
        with closing(sqlite3.connect(self.root/gate.DATABASE)) as db:
            db.execute("UPDATE journal_second SET issues='[]'")
            db.commit()
        with self.assertRaises(BudgetDenied): third.inspect(self.root)

    def test_backup_tamper(self):
        self.migrate()
        with closing(sqlite3.connect(self.root/third.BACKUP)) as db:
            db.execute("UPDATE journal SET accounted_completion=128")
            db.commit()
        with self.assertRaises(BudgetDenied): third.inspect(self.root)

    def test_prior_second_anchor_mismatch(self):
        with closing(sqlite3.connect(self.root/gate.DATABASE)) as db:
            db.execute("UPDATE journal SET semantic_ok=1")
            db.commit()
        with self.assertRaises(BudgetDenied): self.migrate()

    def test_old_usage_denied(self):
        payloads=gate._fixture_payloads()
        payloads[0]["data"]["usage"]="0.000034752"
        stamp=first.utc()
        with self.assertRaises(BudgetDenied): third.permission(payloads,stamp,stamp,third.CONSENT)

    def test_old_phrase_denied(self):
        stamp=first.utc()
        with self.assertRaises(BudgetDenied): third.permission(gate._fixture_payloads(),stamp,stamp,second.CONSENT)

    def test_old_permit_denied(self):
        self.migrate()
        with self.assertRaises(BudgetDenied): third.ThirdLease(self.root,second_permission())

    def test_single_scope(self):
        self.migrate()
        p=permission()
        with third.ThirdLease(self.root,p) as lease:
            self.assertEqual(lease.status()["historical_spent_nano_usd"],67968)
        with self.assertRaises(BudgetDenied): third.ThirdLease(self.root,p)

    def test_manual_stop(self):
        self.migrate()
        Budget(self.root/gate.DATABASE).stop()
        with self.assertRaises(BudgetDenied): third.ThirdLease(self.root,permission())

    def test_prior_generations_blocked(self):
        self.migrate()
        p=permission()
        with third.ThirdLease(self.root,p) as lease:
            rid,_=durable.accounting.reserve(lease,"interpret",quote=p.quote,input_bound=16000,output_bound=1500)
            lease.mark_attempted(rid)
            c,_=adapted.responses("interpret",'{"content":"{}"}',"observed_shape")
            for identifier in ("gen-fixture-prior","gen-fixture-second"):
                c["id"]=identifier
                with self.assertRaises(BudgetDenied): lease.record_completion(rid,c,semantic_valid=False)
        self.assertEqual(third.inspect(self.root)["reserved_nano_usd"],1500000)

    def test_recovery(self):
        self.migrate()
        p=permission()
        with third.ThirdLease(self.root,p) as lease:
            rid,_=durable.accounting.reserve(lease,"interpret",quote=p.quote,input_bound=16000,output_bound=1500)
            lease.mark_attempted(rid)
            c,g=adapted.responses("interpret",'{"content":"{}"}',"observed_shape")
            lease.record_completion(rid,c,semantic_valid=False)
        result=first._recover(self.root,lookup=lambda _:g,lease_factory=third.ThirdLease)
        self.assertEqual(result["status"],"settled_stopped")
        self.assertFalse(result["proposal_may_continue"])
        self.assertEqual(third.inspect(self.root)["spent_nano_usd"],67968+33792)
        self.assertEqual(third.inspect(self.root)["reserved_nano_usd"],0)

    def exercise(self,case,match=True):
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
        class Driver(third.ThirdDriver):
            def protocol(self,stage,raw,digest):
                c,g=adapted.responses(stage,raw,"observed_shape")
                msg=c["choices"][0]["message"]
                msg["content"]=json.dumps(semantic.mutate(stage,json.loads(msg["content"]),case))
                if case=="equivalent" and stage=="interpret":
                    proposal=json.loads(msg["content"])
                    proposal["operation_queries"]=["POBLACION RESIDENTE"]
                    msg["content"]=json.dumps(proposal)
                self.factory=integration.ScriptedWire(c,g,None)
                self.pause=lambda _:None
                wires.append(self.factory)
                return super().protocol(stage,raw,digest)
        pins=[{"input_sha256":i,"output_sha256":o} for i,o in population.DIGESTS] if match else []
        with patch.object(population.mcp_explorer,"official_commit",return_value=population.COMMIT),patch.object(population,"summarize",return_value=pins):
            r=asyncio.run(first._run(self.root,p,"fixture-not-a-key",args=first.fixed_args(self.root),
                    driver_factory=Driver,lease_factory=third.ThirdLease,inspect=third.inspect,history=third.HISTORY,
                    sdk=(session_type,SimpleNamespace,transport,SimpleNamespace,population.SDK)))
        return r,wires,session

    def test_actual_runner_variant_success(self):
        r,wires,session=self.exercise("equivalent")
        self.assertEqual(r["status"],"answered")
        self.assertEqual(r["query_spent_nano_usd"],202752)
        self.assertEqual(r["ledger"]["spent_nano_usd"],270720)
        self.assertEqual(r["post_attempt_markers"],6)
        self.assertEqual(session.call_tool.await_count,5)
        self.assertTrue(all(w.methods==["POST","GET"] for w in wires))
        self.assertEqual(session.call_tool.await_args_list[0].kwargs["arguments"]["params"]["queries"],["población residente"])
        self.assertTrue(all(t["proposal_shape"]["shape_status"]=="object" for t in r["stage_trace"]))

    def test_actual_runner_missing_field_stops(self):
        r,wires,session=self.exercise("empty_operation_queries")
        self.assertEqual(r["reason"],"query_fields_missing")
        self.assertEqual(r["stage_trace"][0]["proposal_shape"]["query_fields_missing"],["operation_queries"])
        self.assertEqual(session.call_tool.await_count,0)
        self.assertEqual(r["ledger"]["reserved_nano_usd"],0)
        self.assertEqual(r["ledger"]["spent_nano_usd"],101760)

    def test_changed_pins(self):
        r,wires,session=self.exercise("equivalent",match=False)
        self.assertEqual(r["status"],"abstain")
        self.assertEqual(r["post_attempt_markers"],0)
        self.assertEqual(session.call_tool.await_count,0)
        self.assertEqual(wires,[])

    def test_declined_no_key_or_network(self):
        self.migrate()
        with patch.object(third,"PRIVATE",self.root),patch.object(third.sys.stdin,"isatty",return_value=True),patch.object(third.sys.stdout,"isatty",return_value=True),patch("builtins.input",return_value="NO"),patch.object(third,"read_key") as key,patch.object(first,"metadata") as get:
            with self.assertRaises(BudgetDenied): third.execute()
        key.assert_not_called();get.assert_not_called()
        self.assertEqual(third.inspect(self.root)["scope_state"],"fresh")

    def test_canonical_terms_rejects_unapproved(self):
        from backend.agent.contracts import ContractError
        with self.assertRaises(ContractError):
            policy.canonical_operation_queries(["población residente","fixture-unapproved"],["población residente"])
