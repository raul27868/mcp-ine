"""Offline-only provider response fixtures."""
import json
import unittest
from unittest.mock import patch

from backend.agent.context import QueryContext
from backend.agent.contracts import ContractError
from backend.agent import llm_adapter as app
from experiments.agent_contracts import fixtures
from experiments.agent_context import row, submit, to_values, value_proposal
from experiments.agent_llm_adapter import completion, ROUTE, QUESTION, run_demo


class AdapterTests(unittest.TestCase):
    def make(self,context=None,**kwargs):
        return app.ProposalSession(context or QueryContext("owner-private","query-private"),QUESTION,ROUTE,**kwargs)

    def rejected(self,adapter,prepared,body,code):
        if not isinstance(body,str):
            body=json.dumps(body)
        with self.assertRaises(ContractError) as e:
            adapter.consume(prepared,body)
        self.assertEqual(e.exception.code,code)
        self.assertTrue(adapter.closed)
        self.assertEqual(adapter.ctx.stage,"closed")

    def test_request_modes(self):
        for mode in ("structured","tool"):
            a=self.make();p=a.prepare(mode);body=json.loads(p.body_json)
            self.assertEqual(body["model"],ROUTE.requested_model)
            self.assertEqual(body["provider"]["only"],[ROUTE.provider_route])
            self.assertFalse(body["provider"]["allow_fallbacks"])
            self.assertTrue(body["provider"]["require_parameters"])
            self.assertFalse(body["stream"])
            self.assertEqual(body["max_tokens"],1500)
            if mode=="structured":
                self.assertIn("response_format",body);self.assertNotIn("tools",body)
            else:
                self.assertEqual(len(body["tools"]),1);self.assertNotIn("response_format",body)
                self.assertEqual(body["tool_choice"]["function"]["name"],"propose_interpret")
            a.close()

    def test_valid_completion(self):
        for mode in ("structured","tool"):
            a=self.make();p=a.prepare(mode)
            out=a.consume(p,json.dumps(completion("interpret",mode,fixtures()["interpret"])))
            self.assertEqual(a.ctx.stage,"load_operations")
            self.assertFalse(out["mcp_dispatch_allowed"]);self.assertFalse(out["billing_authorized"])
            self.assertFalse(out["exact_route_verified"]);self.assertFalse(out["cost_verified"])
            a.close()

    def test_no_ids_or_scope_in_body(self):
        c=QueryContext("owner-private","query-private");submit(c,fixtures()["interpret"])
        ref=c.load_operations([row(None,"secret-trace",910001,"O1")],complete=True)[0]["ref"]
        a=self.make(c);p=a.prepare("tool")
        for secret in ("owner-private","query-private","secret-trace","910001",c.scope().nonce):
            self.assertNotIn(secret,p.body_json)
        self.assertIn(ref,p.body_json);a.close()

    def test_current_stage_only(self):
        ctx,t,g1,g2,v=to_values()
        a=self.make(ctx);p=a.prepare("structured")
        view=json.loads(json.loads(p.body_json)["messages"][1]["content"])["context"]
        self.assertEqual({x["ref"] for x in view["candidates"]},set(v))
        self.assertEqual({x["kind"] for x in view["candidates"]},{"values"})
        self.assertEqual({x["ref"] for x in view["selected"] if x["kind"]=="groups"},{g1,g2})
        a.close()

    def test_foreign_ref_rejected(self):
        c,t,g1,g2,v=to_values();other,_,_,_,foreign=to_values()
        a=self.make(c);p=a.prepare("tool")
        body=completion("values","tool",value_proposal(t,g1,g2,[foreign[0],v[1],v[2]]))
        self.rejected(a,p,body,"unknown_or_foreign_reference");other.close()

    def test_wrong_parent_rejected(self):
        c,t,g1,g2,v=to_values();a=self.make(c);p=a.prepare("tool")
        body=completion("values","tool",value_proposal(t,g1,g2,[v[2],v[1],v[2]]))
        self.rejected(a,p,body,"wrong_parent")

    def test_duplicate_preparation(self):
        a=self.make();a.prepare("structured")
        with self.assertRaisesRegex(ContractError,"adapter_not_ready"): a.prepare("structured")
        self.assertTrue(a.closed)

    def test_replayed_response(self):
        a=self.make();p=a.prepare("structured")
        body=completion("interpret","structured",fixtures()["interpret"])
        a.consume(p,json.dumps(body))
        self.rejected(a,p,body,"stale_preparation")

    def test_foreign_preparation(self):
        a=self.make();b=self.make();p=a.prepare("structured");b.prepare("structured")
        self.rejected(b,p,completion("interpret","structured",fixtures()["interpret"]),"stale_preparation")
        a.close()

    def test_duplicate_generation_across_stages(self):
        a=self.make();p=a.prepare("structured")
        first=completion("interpret","structured",fixtures()["interpret"])
        a.consume(p,json.dumps(first))
        op=a.ctx.load_operations([row(None,"trace",1,"O")],complete=True)[0]["ref"]
        p=a.prepare("structured")
        second=completion("operations","structured",{"selected_operations":[{"candidate_ref":op,"reason":"O","table_queries":["T"]}]})
        second["id"]=first["id"]
        self.rejected(a,p,second,"duplicate_generation_id")

    def test_scope_revoked(self):
        a=self.make();p=a.prepare("structured");a.ctx.close()
        self.rejected(a,p,completion("interpret","structured",fixtures()["interpret"]),"stage_not_ready")

    def test_byte_limit(self):
        c=QueryContext("owner","query");submit(c,fixtures()["interpret"])
        c.load_operations([row(None,"t",i+1,"x"*500) for i in range(50)],complete=True)
        a=self.make(c)
        with self.assertRaisesRegex(ContractError,"request_byte_limit"):a.prepare("structured")
        self.assertTrue(a.closed)

    def test_call_limit(self):
        a=self.make()
        with patch.object(app,"MAX_LLM_CALLS",0):
            with self.assertRaisesRegex(ContractError,"proposal_call_limit"):a.prepare("tool")
        self.assertTrue(a.closed)

    def test_time_limit(self):
        clock=iter((0,0,90)).__next__;a=self.make(clock=clock);p=a.prepare("structured")
        self.rejected(a,p,completion("interpret","structured",fixtures()["interpret"]),"query_time_limit")

    def test_invalid_question(self):
        for q in ("", "x"*2001, "x\x00y"):
            with self.assertRaisesRegex(ContractError,"invalid_question"):
                app.ProposalSession(QueryContext("owner","query"),q,ROUTE)

    def test_duplicate_response_keys(self):
        a=self.make();p=a.prepare("structured")
        self.rejected(a,p,'{"id":"a","id":"b"}',"duplicate_provider_key")

    def test_too_large_response(self):
        a=self.make();p=a.prepare("structured");self.rejected(a,p,"x"*(app.MAX_RESPONSE_BYTES+1),"provider_response_too_large")

    def test_unknown_channel(self):
        a=self.make();p=a.prepare("structured")
        body=completion("interpret","structured",fixtures()["interpret"])
        body["choices"][0]["message"]["audio"]={}
        self.rejected(a,p,body,"unexpected_message_fields")

    def test_nonempty_reasoning(self):
        a=self.make();p=a.prepare("structured")
        body=completion("interpret","structured",fixtures()["interpret"])
        body["choices"][0]["message"]["reasoning"]="fixture"
        self.rejected(a,p,body,"competing_message_channel")

    def test_decimal_content_aborts(self):
        a=self.make();p=a.prepare("structured")
        body=completion("interpret","structured",fixtures()["interpret"])
        body["choices"][0]["message"]["content"]=1.5
        self.rejected(a,p,body,"invalid_provider_message")

    def test_missing_usage(self):
        a=self.make();p=a.prepare("structured")
        body=completion("interpret","structured",fixtures()["interpret"]);del body["usage"]
        self.rejected(a,p,body,"missing_usage")

    def test_demo(self):
        d=run_demo();self.assertEqual(d["validated_proposals"],12)
        self.assertEqual(d["rejected_responses"],8)
        self.assertTrue(all(x["context_closed"] for x in d["rejected"]))
        self.assertFalse(d["billing_authorized"])
        self.assertEqual(d["network_calls"],0)
