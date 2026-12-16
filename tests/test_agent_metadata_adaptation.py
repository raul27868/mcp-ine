from fractions import Fraction
import asyncio
import json
import unittest

from backend.agent.llm_adapter import Prepared, build_body
from backend.llm.agent_transport import wire_body,StageHTTP
from backend.llm.metadata_policy import assess,text_only_wire
from backend.security.pricing import dollars
from experiments import agent_metadata_adaptation as app
from experiments import agent_durable_query as durable


class PolicyTests(unittest.TestCase):
    def setUp(self):
        self.row={"reported_prompt":628,"reported_completion":130,"input_bound":16000,"output_bound":1500}
        self.data={"tokens_prompt":220,"native_tokens_prompt":628,"tokens_completion":130,"native_tokens_completion":130,
                   "native_tokens_cached":0,"native_tokens_reasoning":0,"num_media_completion":0,"finish_reason":"stop",
                   "num_search_results":None,"num_fetches":None,"num_media_prompt":None,"num_input_audio_prompt":None,
                   "native_tokens_completion_images":None}
        self.cost=dollars("0.000033792")

    def assess(self,**kwargs):
        options={"text_only":True,"accept_residual":True}
        options.update(kwargs)
        return assess(self.row,self.data,self.cost,**options)

    def test_native_match(self):
        counts,issues,warnings=self.assess()
        self.assertEqual(counts,[628,130])
        self.assertEqual(issues,[])
        self.assertEqual(len(warnings),6)

    def test_normalized_match_uses_max(self):
        self.row["reported_prompt"]=220
        self.assertEqual(self.assess()[0],[628,130])
        self.assertEqual(self.assess()[1],[])

    def test_normalized_larger_uses_max(self):
        self.data["tokens_prompt"]=700
        self.row["reported_prompt"]=700
        self.assertEqual(self.assess()[0],[700,130])
        self.assertEqual(self.assess()[1],[])

    def test_third_token_count_denied(self):
        self.row["reported_prompt"]=300
        self.assertIn("prompt_usage_unverified",self.assess()[1])

    def test_missing_native_denied(self):
        self.data.pop("native_tokens_prompt")
        self.assertIn("prompt_usage_unverified",self.assess()[1])

    def test_bool_token_denied(self):
        self.data["tokens_prompt"]=True
        self.assertIn("prompt_usage_unverified",self.assess()[1])

    def test_zero_output_denied(self):
        self.data["native_tokens_completion"]=0
        self.assertIn("completion_usage_unverified",self.assess()[1])

    def test_oversize_native_count_denied(self):
        self.row["input_bound"]=500
        self.assertIn("prompt_bound_exceeded",self.assess()[1])

    def test_null_not_zero_without_explicit_consent(self):
        counts,issues,warnings=self.assess(accept_residual=False)
        self.assertIn("extra_usage_unknown_or_nonzero:num_fetches",issues)
        self.assertEqual(warnings,[])
        self.assertIsNone(self.data["num_fetches"])

    def test_null_not_zero_without_request_proof(self):
        self.assertIn("text_only_request_unverified",self.assess(text_only=False)[1])

    def test_absence_not_null(self):
        del self.data["num_media_prompt"]
        self.assertIn("extra_usage_unknown_or_nonzero:num_media_prompt",self.assess()[1])

    def test_known_zero_fields_no_residual_needed(self):
        for key in list(self.data):
            if self.data[key] is None: self.data[key]=0
        self.data["native_tokens_cache_write"]=0
        self.assertEqual(self.assess(accept_residual=False),([628,130],[],[]))

    def test_cached_tokens_blocked(self):
        self.data["native_tokens_cached"]=1
        self.assertIn("extra_usage_unknown_or_nonzero:native_tokens_cached",self.assess()[1])

    def test_cache_write_nonzero_blocked(self):
        self.data["native_tokens_cache_write"]=1
        self.assertIn("extra_usage_unknown_or_nonzero:native_tokens_cache_write",self.assess()[1])

    def test_reasoning_null_blocked(self):
        self.data["native_tokens_reasoning"]=None
        self.assertIn("extra_usage_unknown_or_nonzero:native_tokens_reasoning",self.assess()[1])

    def test_cost_not_explained(self):
        self.cost=Fraction(1,100000)
        self.assertIn("native_token_cost_not_explained",self.assess()[1])

    def test_finish_unverified(self):
        self.data["finish_reason"]="length"
        self.assertIn("generation_finish_reason_unverified",self.assess()[1])

    def test_original_policy_stays_strict(self):
        self.assertFalse(durable.CANDIDATE.completion_identity_matches(app.ROUTE.requested_model,"Darkbloom"))
        self.assertTrue(app.ROUTE.completion_identity_matches(app.ROUTE.requested_model,"Darkbloom"))
        self.assertTrue(app.ROUTE.completion_identity_matches(app.ROUTE.reported_model,"Darkbloom"))
        self.assertFalse(app.ROUTE.completion_identity_matches(app.ROUTE.requested_model,"Other"))
        self.assertFalse(app.ROUTE.completion_identity_matches(app.ROUTE.requested_model+"-other","Darkbloom"))
        self.assertEqual(StageHTTP.lookup_delays,(2,2))
        self.assertEqual(app.AdaptedHTTP.lookup_delays,(2,4,8))

    def test_text_only_wire_gate(self):
        raw=wire_body(Prepared(None,"structured",build_body("interpret","structured",app.ROUTE,"fixture",{})),app.ROUTE)
        self.assertTrue(text_only_wire(raw,app.ROUTE))
        body=json.loads(raw)
        body["plugins"]=[{"id":"web"}]
        self.assertFalse(text_only_wire(json.dumps(body).encode(),app.ROUTE))
        del body["plugins"]
        body["messages"][1]["content"]=[{"type":"image_url"}]
        self.assertFalse(text_only_wire(json.dumps(body).encode(),app.ROUTE))

    def test_integrated_demo(self):
        result=app.demo()
        self.assertEqual(result["matched"],result["scenarios"])
        self.assertFalse(result["real_policy_enabled"])
        self.assertFalse(result["real_ledger_used"])
        self.assertEqual(result["success_fixture_ledger"]["accounted_prompt_tokens"],3768)

    def test_late_lookup_retains_reservation(self):
        result=asyncio.run(app.run("lookup_unavailable"))
        self.assertEqual(result["post_fixture_calls"],1)
        self.assertEqual(result["get_fixture_calls"],4)
        self.assertEqual(result["lookup_pauses_fixture"],[2,4,8])
        self.assertEqual(result["fixture_ledger"]["reserved_nano_usd"],1500000)

    def test_no_consent_no_mcp(self):
        result=asyncio.run(app.run("without_residual_consent"))
        self.assertEqual(result["mcp_fixture_calls"],0)
        self.assertEqual(result["status"],"abstain")
