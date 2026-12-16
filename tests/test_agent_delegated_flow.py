import asyncio
import json
import unittest

from backend.agent import contracts as c
from backend.agent.context import QueryContext
from backend.agent.llm_adapter import AdapterError, Prepared, build_body
from backend.llm.agent_transport import wire_body
from backend.llm.metadata_policy import text_only_wire
from experiments import agent_delegated_contracts as delegated
from experiments import agent_delegated_flow as app
from experiments import agent_metadata_adaptation as adapted
from experiments import agent_mcp_population as population
from experiments import agent_wire_integration as integration
from experiments import agent_third_query as third


class ContractTests(unittest.TestCase):
    def proposal(self):
        return dict(intent="query",indicator="Población residente",territory="Comunidad de Madrid",
                    date="2025-01-01",aggregation="total",reason="fixture reason")

    def compile(self,p,question=population.QUESTION):
        return delegated.compile_proposal("interpret",p,question,{"stage":"interpret"})

    def test_removed_fields(self):
        self.assertNotIn("operation_queries",delegated.schema("interpret")["properties"])
        self.assertNotIn("dimensions",delegated.schema("interpret")["properties"])
        op=delegated.schema("operations")["properties"]["selected_operations"]["items"]["properties"]
        group=delegated.schema("groups")["properties"]["selected_groups"]["items"]["properties"]
        self.assertNotIn("table_queries",op)
        self.assertNotIn("value_queries",group)

    def test_legacy_schema_unchanged(self):
        self.assertIn("operation_queries",c.schema("interpret")["properties"])
        self.assertIn("dimensions",c.schema("interpret")["properties"])

    def test_remaining_schemas_unchanged(self):
        for stage in ("tables","values","respond"):
            self.assertEqual(delegated.schema(stage),c.schema(stage))

    def test_canonical_compile(self):
        compiled=self.compile(self.proposal())
        self.assertEqual(compiled["operation_queries"],list(population.OPERATION_TERMS))
        self.assertEqual(compiled["dimensions"],["Todas las edades","Total"])
        self.assertEqual(compiled["territory"],[population.TERRITORY])
        c.validate("interpret",json.dumps(compiled))

    def test_unspecified_only_fixed_question(self):
        p=self.proposal();p["aggregation"]="unspecified"
        self.assertEqual(self.compile(p)["dimensions"],["Todas las edades","Total"])
        with self.assertRaisesRegex(AdapterError,"delegated_fixed_scope_required"):
            self.compile(p,"Población de Madrid de más de 65 años?")

    def test_fixed_session_rejects_other_question(self):
        with self.assertRaisesRegex(AdapterError,"delegated_fixed_scope_required"):
            delegated.DelegatedSession(QueryContext("owner","query"),"Otra pregunta",adapted.ROUTE)

    def test_subset_and_breakdown_not_silently_removed(self):
        for agg in ("subset","breakdown","unknown"):
            p=self.proposal();p["aggregation"]=agg
            with self.assertRaisesRegex(AdapterError,"delegated_intent_mismatch") as cm:
                self.compile(p)
            self.assertEqual(cm.exception.fields,["aggregation"])

    def test_invalid_date(self):
        p=self.proposal();p["date"]="2025-02-30"
        with self.assertRaisesRegex(c.ContractError,"period_format"):
            self.compile(p)

    def test_changed_question_fields(self):
        p=self.proposal();p.update(indicator="Paro",territory="Madrid municipio",date="2025-01-02")
        with self.assertRaisesRegex(AdapterError,"delegated_intent_mismatch") as cm:
            self.compile(p)
        self.assertEqual(cm.exception.fields,["indicator","territory","date"])

    def test_terminal_intent_distinguished(self):
        for intent in ("clarify","abstain"):
            p=self.proposal();p.update(intent=intent,date="",indicator="",territory="",aggregation="unknown")
            with self.assertRaisesRegex(AdapterError,"interpret_"+intent): self.compile(p)

    def test_model_search_injection(self):
        p=self.proposal();p["operation_queries"]=["fixture-private-text"]
        with self.assertRaisesRegex(c.ContractError,"object_fields"): self.compile(p)

    def test_diagnostics_no_values(self):
        p=self.proposal();p["indicator"]="fixture-private-text";p["secret-field-name"]="fixture-secret-marker"
        r=delegated.diagnostic("interpret",p)
        self.assertEqual(r["unknown_field_count"],1)
        self.assertEqual(r["aggregation"],"total")
        s=json.dumps(r)
        self.assertNotIn("fixture-",s)
        self.assertNotIn("secret-field-name",s)

    def test_no_diagnostics_for_untrusted_enum(self):
        p=self.proposal();p["aggregation"]="fixture-secret-marker"
        self.assertIsNone(delegated.diagnostic("interpret",p)["aggregation"])

    def test_body_transport_unchanged(self):
        for stage in c.STAGES:
            old=json.loads(build_body(stage,"structured",adapted.ROUTE,population.QUESTION,{"stage":stage}))
            new=delegated.delegated_body(stage,"structured",adapted.ROUTE,population.QUESTION,{"stage":stage})
            b=json.loads(new)
            old["messages"][0]=b["messages"][0]
            old["response_format"]=b["response_format"]
            self.assertEqual(old,b)
            self.assertEqual(b["response_format"]["json_schema"]["schema"],delegated.schema(stage))
            self.assertTrue(text_only_wire(wire_body(Prepared(None,"structured",new),adapted.ROUTE),adapted.ROUTE))

    def test_tool_mode_not_enabled(self):
        with self.assertRaises(AdapterError):
            delegated.delegated_body("interpret","tool",adapted.ROUTE,population.QUESTION,{"stage":"interpret"})

    def test_production_profile_unchanged(self):
        self.assertEqual(third.ThirdDriver.prompt_profile,"semantic-v1")
        self.assertIsNone(integration.StageDriver.prompt_profile)


class FlowTests(unittest.TestCase):
    def test_demo(self):
        r=app.demo()
        self.assertEqual(r["matched"],23)
        self.assertEqual(r["network_calls"],0)
        self.assertFalse(r["production_policy_enabled"])
        self.assertNotIn("fixture-private-text",json.dumps(r))

    def test_full_flow_python_searches(self):
        for case in ("total","unspecified","equivalent"):
            r=asyncio.run(app.run(case))
            self.assertEqual(r["status"],"answered")
            self.assertEqual(r["mcp_fixture_calls"],5)
            self.assertEqual(r["post_fixture_calls"],6)
            self.assertTrue(r["python_searches_verified"])
            self.assertTrue(all(x["downstream_released"] for x in r["stage_trace"]))

    def test_subpopulation_stops_before_mcp(self):
        r=asyncio.run(app.run("subset"))
        self.assertEqual(r["stage_trace"][0]["proposal_shape"]["intent_differences"],["aggregation"])
        self.assertEqual(r["mcp_fixture_calls"],0)
        self.assertEqual(r["fixture_ledger"]["reserved_nano_usd"],0)

    def test_wrong_date_not_corrected(self):
        r=asyncio.run(app.run("wrong_date"))
        self.assertEqual(r["stage_trace"][0]["proposal_shape"]["intent_differences"],["date"])
        self.assertEqual(r["mcp_fixture_calls"],0)

    def test_injected_queries_never_reach_mcp(self):
        for case,expected in (("inject_operation_queries",0),("inject_table_queries",1),("inject_value_queries",3)):
            r=asyncio.run(app.run(case))
            self.assertEqual(r["reason"],"object_fields")
            self.assertEqual(r["mcp_fixture_calls"],expected)
            self.assertFalse(r["stage_trace"][-1]["downstream_released"])

    def test_context_controls_preserved(self):
        for case in ("foreign_operation","missing_group","foreign_value","unknown_evidence"):
            r=asyncio.run(app.run(case))
            self.assertEqual(r["status"],"abstain")
            self.assertTrue(r["context_closed"])
            self.assertTrue(r["fixture_ledger"]["scope_stopped"])

    def test_economic_gate_preserved(self):
        r=asyncio.run(app.run("extra_nonzero"))
        self.assertEqual(r["reason"],"economic_gate")
        self.assertEqual(r["mcp_fixture_calls"],0)
        self.assertTrue(r["fixture_ledger"]["stopped"])
