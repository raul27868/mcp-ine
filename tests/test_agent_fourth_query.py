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
from test_agent_third_query import fixture as second_fixture, permission as third_permission
from experiments import agent_fourth_query as fourth
from experiments import agent_delegated_flow as delegated_flow


def fixture(root):
    second_fixture(root)
    third.migrate(root,third.MIGRATE)
    p=third_permission()
    with third.ThirdLease(root,p) as lease:
        wire=wire_body(Prepared(None,"structured",build_body("interpret","structured",adapted.ROUTE,"fixture",{})),adapted.ROUTE)
        rid,_=durable.accounting.reserve(lease,"interpret",quote=p.quote,input_bound=16000,output_bound=1500,
                                        request_hash=hashlib.sha256(wire).hexdigest())
        c,g=adapted.responses("interpret",'{"content":"{}"}',"observed_shape")
        c["id"]=g["data"]["id"]="gen-fixture-third"
        c["usage"].update(cost="0.000043992",prompt_tokens=819,completion_tokens=169,total_tokens=988)
        g["data"].update(total_cost="0.000043992",native_tokens_prompt=819,tokens_completion=176,native_tokens_completion=169)
        lease.dispatch(rid,wire,lambda _:None)
        lease.record_completion(rid,c,semantic_valid=False)
        outcome=lease.settle(rid,g)
        assert outcome["status"]=="settled_stopped" and outcome["actual_nano_usd"]==43992


def permission():
    payloads=gate._fixture_payloads()
    payloads[0]["data"].update(usage="0.000111960",limit_remaining="1.99988804")
    stamp=first.utc()
    return fourth.permission(payloads,stamp,stamp,fourth.CONSENT)


class FourthTests(unittest.TestCase):
    def setUp(self):
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        fixture(self.root)

    def migrate(self):
        return fourth.migrate(self.root,fourth.MIGRATE)

    def test_prior(self):
        self.assertEqual(fourth.inspect(self.root)["spent_nano_usd"],111960)
        self.assertEqual(fourth.inspect(self.root)["scope_state"],"closed")

    def test_migration(self):
        self.assertEqual(self.migrate(),dict(schema_version=4,scope_state="fresh",scope_stopped=True,
                    journal_rows=0,post_markers=0,spent_nano_usd=111960,reserved_nano_usd=0,stopped=True))
        self.assertEqual((self.root/fourth.BACKUP).stat().st_mode & 0o777,0o600)
        with self.assertRaises(BudgetDenied): third.inspect(self.root)
        with self.assertRaises(BudgetDenied): first.fresh(self.root)

    def test_denied_confirmation(self):
        with self.assertRaises(BudgetDenied): fourth.migrate(self.root,third.MIGRATE)
        self.assertFalse((self.root/fourth.BACKUP).exists())

    def test_no_repeat(self):
        self.migrate()
        with self.assertRaises(BudgetDenied): self.migrate()

    def test_first_archive_tamper(self):
        self.migrate()
        with closing(sqlite3.connect(self.root/gate.DATABASE)) as db:
            db.execute("UPDATE journal_first SET issues='[]'")
            db.commit()
        with self.assertRaises(BudgetDenied): fourth.inspect(self.root)

    def test_second_archive_tamper(self):
        self.migrate()
        with closing(sqlite3.connect(self.root/gate.DATABASE)) as db:
            db.execute("UPDATE journal_second SET issues='[]'")
            db.commit()
        with self.assertRaises(BudgetDenied): fourth.inspect(self.root)

    def test_backup_tamper(self):
        self.migrate()
        with closing(sqlite3.connect(self.root/fourth.BACKUP)) as db:
            db.execute("UPDATE journal SET accounted_completion=128")
            db.commit()
        with self.assertRaises(BudgetDenied): fourth.inspect(self.root)

    def test_prior_second_anchor_mismatch(self):
        with closing(sqlite3.connect(self.root/gate.DATABASE)) as db:
            db.execute("UPDATE journal SET semantic_ok=1")
            db.commit()
        with self.assertRaises(BudgetDenied): self.migrate()

    def test_old_usage_denied(self):
        payloads=gate._fixture_payloads()
        payloads[0]["data"]["usage"]="0.000034752"
        stamp=first.utc()
        with self.assertRaises(BudgetDenied): fourth.permission(payloads,stamp,stamp,fourth.CONSENT)

    def test_old_phrase_denied(self):
        stamp=first.utc()
        with self.assertRaises(BudgetDenied): fourth.permission(gate._fixture_payloads(),stamp,stamp,third.CONSENT)

    def test_old_permit_denied(self):
        self.migrate()
        with self.assertRaises(BudgetDenied): fourth.FourthLease(self.root,third_permission())

    def test_single_scope(self):
        self.migrate()
        p=permission()
        with fourth.FourthLease(self.root,p) as lease:
            self.assertEqual(lease.status()["historical_spent_nano_usd"],111960)
        with self.assertRaises(BudgetDenied): fourth.FourthLease(self.root,p)

    def test_manual_stop(self):
        self.migrate()
        Budget(self.root/gate.DATABASE).stop()
        with self.assertRaises(BudgetDenied): fourth.FourthLease(self.root,permission())

    def test_prior_generations_blocked(self):
        self.migrate()
        p=permission()
        with fourth.FourthLease(self.root,p) as lease:
            rid,_=durable.accounting.reserve(lease,"interpret",quote=p.quote,input_bound=16000,output_bound=1500)
            lease.mark_attempted(rid)
            c,_=adapted.responses("interpret",'{"content":"{}"}',"observed_shape")
            for identifier in ("gen-fixture-prior","gen-fixture-second","gen-fixture-third"):
                c["id"]=identifier
                with self.assertRaises(BudgetDenied): lease.record_completion(rid,c,semantic_valid=False)
        self.assertEqual(fourth.inspect(self.root)["reserved_nano_usd"],1500000)

    def test_recovery(self):
        self.migrate()
        p=permission()
        with fourth.FourthLease(self.root,p) as lease:
            rid,_=durable.accounting.reserve(lease,"interpret",quote=p.quote,input_bound=16000,output_bound=1500)
            lease.mark_attempted(rid)
            c,g=adapted.responses("interpret",'{"content":"{}"}',"observed_shape")
            lease.record_completion(rid,c,semantic_valid=False)
        result=first._recover(self.root,lookup=lambda _:g,lease_factory=fourth.FourthLease)
        self.assertEqual(result["status"],"settled_stopped")
        self.assertFalse(result["proposal_may_continue"])
        self.assertEqual(fourth.inspect(self.root)["spent_nano_usd"],111960+33792)
        self.assertEqual(fourth.inspect(self.root)["reserved_nano_usd"],0)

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
        class Driver(fourth.FourthDriver):
            def protocol(self,stage,raw,digest):
                c,g=adapted.responses(stage,raw,"observed_shape")
                msg=c["choices"][0]["message"]
                msg["content"]=json.dumps(delegated_flow.fixture_proposal(stage,json.loads(msg["content"]),case))
                self.factory=integration.ScriptedWire(c,g,None)
                self.pause=lambda _:None
                wires.append(self.factory)
                return super().protocol(stage,raw,digest)
        pins=[{"input_sha256":i,"output_sha256":o} for i,o in population.DIGESTS] if match else []
        with patch.object(population.mcp_explorer,"official_commit",return_value=population.COMMIT),patch.object(population,"summarize",return_value=pins):
            r=asyncio.run(first._run(self.root,p,"fixture-not-a-key",args=first.fixed_args(self.root),
                    driver_factory=Driver,lease_factory=fourth.FourthLease,inspect=fourth.inspect,history=fourth.HISTORY,
                    sdk=(session_type,SimpleNamespace,transport,SimpleNamespace,population.SDK)))
        return r,wires,session

    def test_actual_runner_variant_success(self):
        r,wires,session=self.exercise("equivalent")
        self.assertEqual(r["status"],"answered")
        self.assertEqual(r["query_spent_nano_usd"],202752)
        self.assertEqual(r["ledger"]["spent_nano_usd"],314712)
        self.assertEqual(r["post_attempt_markers"],6)
        self.assertEqual(session.call_tool.await_count,5)
        self.assertTrue(all(w.methods==["POST","GET"] for w in wires))
        self.assertEqual(session.call_tool.await_args_list[0].kwargs["arguments"]["params"]["queries"],list(population.OPERATION_TERMS))

    def test_actual_runner_missing_field_stops(self):
        r,wires,session=self.exercise("empty_indicator")
        self.assertEqual(r["reason"],"query_fields_missing")
        self.assertEqual(session.call_tool.await_count,0)
        self.assertEqual(r["ledger"]["reserved_nano_usd"],0)
        self.assertEqual(r["ledger"]["spent_nano_usd"],145752)

    def test_changed_pins(self):
        r,wires,session=self.exercise("equivalent",match=False)
        self.assertEqual(r["status"],"abstain")
        self.assertEqual(r["post_attempt_markers"],0)
        self.assertEqual(session.call_tool.await_count,0)
        self.assertEqual(wires,[])

    def test_declined_no_key_or_network(self):
        self.migrate()
        with patch.object(fourth,"PRIVATE",self.root),patch.object(fourth.sys.stdin,"isatty",return_value=True),patch.object(fourth.sys.stdout,"isatty",return_value=True),patch("builtins.input",return_value="NO"),patch.object(fourth,"read_key") as key,patch.object(first,"metadata") as get:
            with self.assertRaises(BudgetDenied): fourth.execute()
        key.assert_not_called();get.assert_not_called()
        self.assertEqual(fourth.inspect(self.root)["scope_state"],"fresh")

    def test_third_archive_tamper(self):
        self.migrate()
        with closing(sqlite3.connect(self.root/gate.DATABASE)) as db:
            db.execute("UPDATE journal_third SET issues='[]'")
            db.commit()
        with self.assertRaises(BudgetDenied): fourth.inspect(self.root)

    def test_actual_runner_injection_stops(self):
        r,wires,session=self.exercise("inject_operation_queries")
        self.assertEqual(r["reason"],"object_fields")
        self.assertEqual(session.call_tool.await_count,0)

    def test_actual_runner_wrong_date_stops(self):
        r,wires,session=self.exercise("wrong_date")
        self.assertEqual(r["reason"],"delegated_intent_mismatch")
        self.assertEqual(session.call_tool.await_count,0)

    def test_actual_runner_missing_group_stops(self):
        r,wires,session=self.exercise("missing_group")
        self.assertEqual(r["reason"],"group_coverage_missing")
        self.assertEqual(session.call_tool.await_count,3)
