import asyncio
import json
import unittest

from backend.agent.contracts import STAGES, ContractError, schema
from backend.agent.llm_adapter import build_body, SYSTEM, ProposalSession, AdapterError
from backend.agent.semantic_prompts import PROFILE, RULES
from backend.agent.semantic_diagnostics import shape
from backend.agent.context import QueryContext
from experiments import agent_semantic_refinement as app
from experiments import agent_metadata_adaptation as adapted
from experiments import agent_wire_integration as integration
from experiments import agent_production_gate as gate
from experiments import agent_second_query as second
from experiments.agent_contracts import envelope


class PromptTests(unittest.TestCase):
    def test_six_stage_specific_prompts_and_schema_unchanged(self):
        for stage in STAGES:
            for mode in ("structured","tool"):
                old=json.loads(build_body(stage,mode,adapted.ROUTE,"fixture",{}))
                new=json.loads(build_body(stage,mode,adapted.ROUTE,"fixture",{},prompt_profile=PROFILE))
                self.assertEqual(old["messages"][0]["content"],SYSTEM)
                self.assertIn(RULES[stage],new["messages"][0]["content"])
                self.assertIn("ETAPA: "+stage,new["messages"][0]["content"])
                old["messages"][0]=new["messages"][0]
                self.assertEqual(old,new)

    def test_interpret_explicit_nonempty(self):
        for field in ("indicator","territory","period","operation_queries"):
            self.assertIn(field,RULES["interpret"])
        self.assertIn("NO vacías",RULES["interpret"])
        self.assertIn("candidates vacío es normal",RULES["interpret"])

    def test_unknown_profile(self):
        with self.assertRaises(AdapterError):
            build_body("interpret","structured",adapted.ROUTE,"fixture",{},prompt_profile="other")

    def test_historical_drivers_unchanged(self):
        for driver in (integration.StageDriver,gate.ProductionDriver,second.SecondDriver):
            self.assertIsNone(driver.prompt_profile)
        self.assertEqual(app.Driver.prompt_profile,PROFILE)

    def test_new_prompt_stays_text_only(self):
        from backend.llm.agent_transport import wire_body
        from backend.llm.metadata_policy import text_only_wire
        from backend.agent.llm_adapter import Prepared
        for stage in STAGES:
            body=build_body(stage,"structured",adapted.ROUTE,"fixture",{},prompt_profile=PROFILE)
            wire=wire_body(Prepared(None,"structured",body),adapted.ROUTE)
            self.assertTrue(text_only_wire(wire,adapted.ROUTE))


class DiagnosticsTests(unittest.TestCase):
    def payload(self):
        return {"intent":"query","indicator":["fixture-value"],"territory":[],
                "period":[],"operation_queries":["fixture-search"],"dimensions":[],"reason":"fixture-secret-marker"}

    def test_missing_empty_distinct(self):
        p=self.payload()
        del p["indicator"]
        r=shape("interpret",json.dumps(envelope("interpret",p,"structured")),"structured")
        self.assertEqual(r["field_states"]["indicator"],"missing")
        self.assertEqual(r["field_states"]["territory"],"empty")
        self.assertEqual(r["query_fields_missing"],["indicator","territory","period"])

    def test_null_wrong_type_and_unknown_not_echoed(self):
        p=self.payload()
        p["indicator"]=None
        p["territory"]="fixture-secret-marker"
        p["secret-field-name"]="fixture-secret-marker"
        r=shape("interpret",json.dumps(envelope("interpret",p,"structured")),"structured")
        self.assertEqual(r["field_states"]["indicator"],"null")
        self.assertEqual(r["field_states"]["territory"],"wrong_type")
        self.assertEqual(r["unknown_field_count"],1)
        self.assertNotIn("fixture-",json.dumps(r))
        self.assertNotIn("secret-field-name",json.dumps(r))

    def test_tool_diagnostics(self):
        r=shape("interpret",json.dumps(envelope("interpret",self.payload(),"tool")),"tool")
        self.assertEqual(r["query_fields_missing"],["territory","period"])

    def test_ambiguous_channel(self):
        msg=envelope("interpret",self.payload(),"structured")
        msg["tool_calls"]=[{}]
        self.assertEqual(shape("interpret",json.dumps(msg),"structured"),{"shape_status":"channel_unavailable"})

    def test_invalid_json(self):
        self.assertEqual(shape("interpret","{","structured"),{"shape_status":"invalid_json"})

    def test_duplicate_key(self):
        self.assertEqual(shape("interpret",'{"role":"assistant","role":"assistant"}',"structured"),{"shape_status":"invalid_json"})

    def test_no_fake_missing_on_clarify(self):
        p=self.payload();p["intent"]="clarify";p["operation_queries"]=[]
        r=shape("interpret",json.dumps(envelope("interpret",p,"structured")),"structured")
        self.assertEqual(r["query_fields_missing"],[])

    def test_unknown_intent_not_echoed(self):
        p=self.payload();p["intent"]="fixture-secret-marker"
        r=shape("interpret",json.dumps(envelope("interpret",p,"structured")),"structured")
        self.assertIsNone(r["intent"])
        self.assertNotIn("fixture-secret-marker",json.dumps(r))

    def test_real_contract_still_rejects_empty(self):
        from backend.agent.contracts import validate
        with self.assertRaisesRegex(ContractError,"query_fields_missing"):
            validate("interpret",json.dumps(self.payload()))

    def test_invalid_identity_does_not_project(self):
        r=asyncio.run(app.run("wrong_model"))
        self.assertEqual(r["stage_trace"][0]["proposal_shape"],{"shape_status":"not_projected"})

    def test_each_empty_field_identified(self):
        for key in ("indicator","territory","period","operation_queries"):
            r=asyncio.run(app.run("empty_"+key))
            self.assertEqual(r["stage_trace"][0]["proposal_shape"]["query_fields_missing"],[key])
            self.assertEqual(r["mcp_fixture_calls"],0)
            self.assertTrue(r["fixture_ledger"]["stopped"])

    def test_table_queries_diagnostic(self):
        r=asyncio.run(app.run("empty_table_queries"))
        self.assertEqual(r["stage_trace"][-1]["proposal_shape"]["table_queries_missing_count"],1)


class FlowTests(unittest.TestCase):
    def test_demo(self):
        r=app.demo()
        self.assertEqual(r["matched"],18)
        self.assertFalse(r["production_policy_enabled"])
        self.assertEqual(r["network_calls"],0)
        self.assertNotIn("fixture-secret-marker",json.dumps(r))
        self.assertNotIn("fixture-private-marker",json.dumps(r))

    def test_equivalent_success_not_exact(self):
        r=asyncio.run(app.run("equivalent"))
        self.assertEqual(r["status"],"answered")
        self.assertEqual(r["mcp_fixture_calls"],5)
        self.assertEqual(r["post_fixture_calls"],6)
        self.assertTrue(all(t["downstream_released"] for t in r["stage_trace"]))

    def test_wrong_territory_explicit(self):
        r=asyncio.run(app.run("wrong_territory"))
        self.assertEqual(r["stage_trace"][0]["fixed_query_differences"],["territory"])

    def test_unapproved_terms_explicit(self):
        r=asyncio.run(app.run("unapproved_terms"))
        self.assertEqual(r["stage_trace"][0]["fixed_query_differences"],["operation_queries"])

    def test_cost_gate_still_blocks(self):
        r=asyncio.run(app.run("extra_nonzero"))
        self.assertEqual(r["mcp_fixture_calls"],0)
        self.assertEqual(r["reason"],"economic_gate")
        self.assertEqual(r["fixture_ledger"]["reserved_nano_usd"],0)
