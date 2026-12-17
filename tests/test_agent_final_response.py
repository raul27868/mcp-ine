"""F4.4D.3.15 tests. No credentials, real data or network."""
import asyncio
import json
import unittest

from backend.agent import contracts as c
from backend.agent.llm_adapter import AdapterError
from experiments import agent_final_response as final
from experiments import agent_delegated_contracts as delegated
from experiments import agent_metadata_adaptation as adapted
from experiments import agent_mcp_population as population
from experiments import agent_semantic_policy as legacy


def valid():
    return dict(decision="confirm",evidence_refs=["evidence_123"],
                calculation_refs=[],limitations=["single_date"])


def view():
    return {"stage":"respond","candidates":[{"kind":"evidence","ref":"evidence_123"}]}


class ContractTests(unittest.TestCase):
    def test_earlier_request_bytes_unchanged(self):
        for stage in c.STAGES[:-1]:
            v={"stage":stage,"candidates":[]}
            args=(stage,"structured",adapted.ROUTE,population.QUESTION,v)
            self.assertEqual(final.body(*args),delegated.delegated_body(*args))
            self.assertEqual(final.schema(stage),delegated.schema(stage))

    def test_final_schema_is_closed_and_has_no_free_text(self):
        b=json.loads(final.body("respond","structured",adapted.ROUTE,population.QUESTION,view()))
        spec=b["response_format"]["json_schema"]
        self.assertTrue(spec["strict"])
        self.assertEqual(spec["name"],"delegated_final_v2_respond")
        self.assertFalse(spec["schema"]["additionalProperties"])
        self.assertEqual(set(spec["schema"]["properties"]),{"decision","evidence_refs","calculation_refs","limitations"})
        self.assertEqual(spec["schema"]["properties"]["limitations"]["items"]["enum"],list(final.CODES))

    def test_same_transport_controls(self):
        args=("respond","structured",adapted.ROUTE,population.QUESTION,view())
        new=json.loads(final.body(*args))
        old=json.loads(delegated.delegated_body(*args))
        for key in ("model","provider","stream","reasoning","max_tokens"):
            self.assertEqual(new[key],old[key])
        self.assertEqual(new["messages"][1],old["messages"][1])

    def test_legacy_rejects_nonempty_limitation(self):
        a={"evidence_refs":["evidence_123"],"calculation_refs":[],"explanation":"fixture","limitations":["fixture"]}
        expected={**a,"limitations":[]}
        self.assertEqual(legacy.differences("respond",a,expected),["limitations"])

    def test_compile_scope_note(self):
        p=valid()
        compiled=final.compile_final(p,population.QUESTION,view())
        self.assertEqual(compiled["evidence_refs"],p["evidence_refs"])
        self.assertEqual(compiled["limitations"],[])
        self.assertEqual(p["limitations"],["single_date"])
        self.assertEqual(len(final.scope_notes()),3)

    def test_not_general_query_contract(self):
        with self.assertRaises(AdapterError):
            final.compile_final(valid(),"Otra pregunta",view())

    def test_wrong_context_stage(self):
        with self.assertRaises(AdapterError):
            final.compile_final(valid(),population.QUESTION,{"stage":"groups","candidates":[]})

    def test_missing_trusted_evidence(self):
        with self.assertRaises(AdapterError):
            final.compile_final(valid(),population.QUESTION,{"stage":"respond","candidates":[]})

    def test_multiple_candidates_denied(self):
        v=view()
        v["candidates"].append({"kind":"evidence","ref":"evidence_456"})
        with self.assertRaises(AdapterError):
            final.compile_final(valid(),population.QUESTION,v)

    def test_diagnostics_do_not_echo_arbitrary_text_or_refs(self):
        p=valid()
        p["limitations"]+=["private diagnostic text",{"bad":"secret"}]
        p["explanation"]="another secret"
        d=final.diagnostic(p)
        self.assertEqual(d["known_limitation_codes"],["single_date"])
        self.assertEqual(d["unknown_limitation_count"],2)
        self.assertEqual(d["unknown_field_count"],1)
        raw=json.dumps(d)
        for text in ("private diagnostic text","secret","evidence_123","another secret"):
            self.assertNotIn(text,raw)


def scenario(case):
    def test(self):
        r=asyncio.run(final.run(case))
        self.assertTrue(final.matched(r),r)
        if r["status"]=="answered":
            self.assertEqual(r["scope_notes"],final.scope_notes())
            self.assertTrue(r["fixture_rendered_from_python"])
        else:
            self.assertTrue(r["response_suppressed"])
    return test


class IntegratedFinalTests(unittest.TestCase):
    pass


for case in final.CASES:
    setattr(IntegratedFinalTests,"test_"+case,scenario(case))
