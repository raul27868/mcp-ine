import json
import unittest
from unittest.mock import patch
from backend.llm.openrouter import get_json, ProviderError
from backend.llm.openrouter_endpoints import endpoint_summary
from experiments.openrouter_explorer import Explorer, complete

MODEL = "mock/model:free"

def route(tag="mock/provider"):
    return {"tag":tag, "context_length":32000, "max_completion_tokens":2048,
            "supported_parameters":["tools","structured_outputs","max_tokens"],
            "pricing":{"prompt":"0.0000003","completion":"0.0000012",
                       "request":"0","internal_reasoning":"0"},
            "provider_name":"not projected"}

def payload(*rows):
    return {"data":{"id":MODEL,"endpoints":list(rows)}}

class EndpointsTests(unittest.TestCase):
    @patch("backend.llm.openrouter.http.client.HTTPSConnection")
    def test_fixed_get(self, conn):
        c=conn.return_value
        response=c.getresponse.return_value.__enter__.return_value
        response.status=200
        response.getheader.side_effect=lambda name, default="": "application/json" if name=="Content-Type" else default
        response.read1.side_effect=[b'{"data":{}}',b""]
        get_json("endpoints","fake",model_id=MODEL)
        self.assertEqual(c.request.call_args.args,("GET","/api/v1/models/mock/model:free/endpoints"))
        c.close.assert_called_once()

    @patch("backend.llm.openrouter.http.client.HTTPSConnection")
    def test_bad_path_never_connects(self, conn):
        for identifier in ("https://evil.test/a","mock/../key","mock/..","../model",
                           "mock/model?x=1","mock/model%2fother","mock/model#x",
                           "mock/model\\x","~mock/model",None,"mock/model\n"):
            with self.subTest(identifier=identifier), self.assertRaises(ProviderError):
                get_json("endpoints","fake",model_id=identifier)
        conn.assert_not_called()

    @patch("backend.llm.openrouter.http.client.HTTPSConnection")
    def test_credits_and_post_not_allowed(self, conn):
        for resource in ("credits","chat/completions","/api/v1/endpoints"):
            with self.assertRaises(ProviderError):
                get_json(resource,"fake")
        with self.assertRaises(ProviderError):
            get_json("key","fake",model_id=MODEL)
        conn.assert_not_called()

    def test_exact_identity(self):
        for bad in ({"data":{"id":"mock/model","endpoints":[]}},
                    {"data":{"endpoints":[]}}, {"data":[]}, payload()):
            if bad == payload():
                self.assertEqual(endpoint_summary(bad,MODEL)["accepted"],0)
            else:
                with self.assertRaises(ProviderError):
                    endpoint_summary(bad,MODEL)

    def test_projection(self):
        result=endpoint_summary(payload(route()),MODEL)
        self.assertEqual(result["accepted"],1)
        self.assertFalse(result["partial"])
        r=result["endpoints"][0]
        self.assertTrue(r["technical_candidate"])
        self.assertIsNone(r["pricing"]["web_search"])
        self.assertNotIn("provider_name",r)
        self.assertFalse(result["spending_authorized"])

    def test_malformed_and_duplicate_tags(self):
        result=endpoint_summary(payload(route(),route(),route("bad\x1b"),None,route("good")),MODEL)
        self.assertEqual(result["received"],5)
        self.assertEqual(result["accepted"],1)
        self.assertTrue(result["partial"])
        self.assertEqual(result["endpoints"][0]["tag"],"good")

    def test_unknown_prices_and_parameters(self):
        r=route()
        r["pricing"]={"prompt":"-1","unknown":"0"}
        r["supported_parameters"]=["tools"]
        result=endpoint_summary(payload(r),MODEL)["endpoints"][0]
        self.assertIsNone(result["pricing"]["prompt"])
        self.assertIsNone(result["pricing"]["completion"])
        self.assertEqual(result["unrecognized_pricing_fields"],1)
        self.assertFalse(result["technical_candidate"])

    def test_missing_limits(self):
        r=route()
        r["max_completion_tokens"]=True
        self.assertFalse(endpoint_summary(payload(r),MODEL)["endpoints"][0]["technical_candidate"])

    @patch("experiments.openrouter_explorer.get_json")
    @patch("experiments.openrouter_explorer.emit")
    def test_cli_fresh_routes_and_credit(self, emit, get):
        e=Explorer("fake")
        e.catalog=[{"id":MODEL}]
        e.selection=MODEL
        get.side_effect=lambda resource,key,**kwargs: (
            payload(route()) if resource=="endpoints" else {"data":{"limit_remaining":"2"}})
        e.command("providers")
        e.command("provider mock/provider")
        e.command("pricing")
        e.command("credit")
        e.command("dry-run")
        self.assertEqual([c.args[0] for c in get.call_args_list],
                         ["endpoints","endpoints","endpoints","key","endpoints","key"])
        result=emit.call_args.args[0]
        self.assertFalse(result["spending_authorized"])
        self.assertFalse(result["reservation_created"])
        self.assertIsNone(result["credit"]["account_remaining_usd"])
        self.assertEqual(result["routes"]["endpoints"][0]["estimate"]["token_cost_usd"],"0.0054")

    @patch("experiments.openrouter_explorer.get_json")
    @patch("builtins.print")
    def test_no_model_or_ask_no_network(self, printer, get):
        e=Explorer("fake")
        for cmd in ("providers","pricing","dry-run"):
            with self.assertRaises(ValueError):
                e.command(cmd)
        e.command("ask test")
        get.assert_not_called()

    def test_completion(self):
        self.assertIn("providers "+MODEL,complete("providers mock",14,[MODEL]))
