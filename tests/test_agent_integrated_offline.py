"""F4.4C.3 combined fixtures, no real network/ledger."""
import json
import unittest

from backend.security.budget import BudgetDenied
from experiments import agent_integrated_offline as app
from experiments import agent_query_budget as accounting
from experiments import agent_mcp_population as population
from test_agent_mcp_population import records


class IntegratedTests(unittest.TestCase):
    def test_all_cases(self):
        d=app.demo()
        self.assertEqual((d["scenarios"],d["matched"]),(39,39))
        self.assertEqual((d["answered"],d["clarified"],d["abstained"]),(2,1,36))
        self.assertTrue(d["all_contexts_closed"])
        self.assertTrue(d["all_fixture_ledgers_stopped"])
        self.assertFalse(d["live_ready"])
        self.assertFalse(d["real_ledger_used"])

    def test_success(self):
        result=app.run_case("success")
        self.assertEqual(result["evidence"]["value"],1234)
        self.assertEqual(result["mcp_fixture_calls"],5)
        self.assertEqual(result["fixture_ledger"]["spent_nano_usd"],360000)
        self.assertEqual(result["fixture_ledger"]["post_markers"],6)
        self.assertTrue(all(x["downstream_released"] for x in result["accounting_trace"]))
        self.assertEqual(len({x["request_sha256"] for x in result["accounting_trace"]}),6)
        self.assertTrue(result["fixture_ledger"]["stopped"])

    def test_semantic_failure_still_charged(self):
        r=app.run_case("bad_tool")
        self.assertEqual(r["reason"],"tool_not_allowed_in_stage")
        self.assertEqual(r["mcp_fixture_calls"],4)
        self.assertEqual(r["fixture_ledger"]["spent_nano_usd"],300000)
        self.assertFalse(r["accounting_trace"][-1]["downstream_released"])

    def test_no_dispatch_on_budget_denial(self):
        r=app.run_case("budget_denied")
        self.assertEqual(r["fixture_ledger"]["post_markers"],0)
        self.assertEqual(r["mcp_fixture_calls"],0)
        self.assertIsNone(r["response"])

    def test_faults_stop_downstream(self):
        for case in ("ambiguous_post","charge_mismatch","overrun","wrong_reported_model","unknown_fee_usage"):
            with self.subTest(case=case):
                r=app.run_case(case)
                self.assertEqual(r["mcp_fixture_calls"],3)
                self.assertEqual(r["fixture_ledger"]["post_markers"],4)
                self.assertFalse(r["accounting_trace"][-1]["downstream_released"])
                self.assertIsNone(r["response"])
                self.assertTrue(r["fixture_ledger"]["stopped"])

    def test_late_recovery_no_resume(self):
        r=app.run_case("delayed_lookup")
        self.assertEqual(r["before_recovery"]["reserved_nano_usd"],1410000)
        self.assertEqual(r["fixture_ledger"]["reserved_nano_usd"],0)
        self.assertEqual(r["fixture_ledger"]["spent_nano_usd"],240000)
        self.assertEqual(r["mcp_fixture_calls"],3)
        self.assertFalse(r["recovery"]["proposal_may_continue"])

    def test_pending_semantics_not_released(self):
        with accounting.OfflineQueryBudget() as ledger:
            rid,_=accounting.reserve(ledger,"interpret")
            ledger.mark_attempted(rid);c,g=accounting.fixture("interpret")
            self.assertTrue(ledger.record_completion(rid,c,semantic_valid=None)["semantic_pending"])
            result=ledger.settle(rid,g)
            self.assertEqual(result["status"],"settled_stopped")
            self.assertFalse(result["proposal_may_continue"])
            self.assertEqual(ledger.status()["spent_nano_usd"],60000)

    def test_semantics_recorded_once(self):
        with accounting.OfflineQueryBudget() as ledger:
            rid,_=accounting.reserve(ledger,"interpret")
            ledger.mark_attempted(rid);c,g=accounting.fixture("interpret")
            ledger.record_completion(rid,c,semantic_valid=None)
            ledger.record_semantic(rid,True)
            with self.assertRaises(BudgetDenied):ledger.record_semantic(rid,False)
            self.assertTrue(ledger.settle(rid,g)["proposal_may_continue"])


class OfficialShapeTests(unittest.IsolatedAsyncioTestCase):
    async def exercise(self, fault=None):
        data=records()
        calls=[]
        async def call(tool,args):
            payload=data[len(calls)]
            calls.append((tool,args))
            return {"tool":tool,"status":"ok","isError":False,"result":{
                "structuredContent":{"result":json.dumps(payload)},
                "content":[{"type":"text","text":json.dumps(payload)}]}}
        report=population.new_report()
        with accounting.OfflineQueryBudget() as ledger:
            driver=app.FixtureDriver(ledger,population.QUESTION,fault)
            try:
                await population.flow(call,report,proposal_handler=driver)
            finally:
                driver.close()
                ledger.budget.stop()
            self.assertTrue(driver.adapter.closed)
            return report,calls,ledger.status()

    async def test_real_argument_shapes_offline(self):
        r,calls,ledger=await self.exercise()
        self.assertEqual(r["status"],"answered")
        self.assertEqual(r["evidence"]["value"],1234)
        self.assertEqual(len(calls),5)
        self.assertEqual(ledger["settled_calls"],6)
        self.assertEqual(calls[-1][1]["params"]["requests"][0]["tv"],["85001:84001","85002:84002","85003:84003"])

    async def test_b_shape_economic_gate(self):
        r,calls,ledger=await self.exercise("overrun")
        self.assertEqual(r["status"],"abstain")
        self.assertEqual(len(calls),3)
        self.assertIsNone(r["response"])
        self.assertEqual(ledger["post_markers"],4)
