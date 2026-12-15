import io
import json
import unittest
from datetime import datetime, timezone, timedelta
from unittest.mock import patch
from experiments.openrouter_first_probe import inspect, classify_prices, main, MODEL, ROUTE
from backend.llm.openrouter import ProviderError

NOW = datetime(2026, 12, 15, tzinfo=timezone.utc)

def key():
    return {"data": {"limit":"2","limit_remaining":"2","usage":"0",
                     "limit_reset":None,"expires_at":(NOW+timedelta(days=1)).isoformat(),
                     "is_management_key":False,"is_provisioning_key":False,
                     "label":"fictional-sensitive-label"}}

def route(tag=ROUTE):
    return {"tag":tag, "context_length":32000, "max_completion_tokens":2048,
            "max_prompt_tokens":16000,
            "supported_parameters":["tools","structured_outputs","max_tokens","reasoning"],
            "pricing":{"prompt":"0.000000024","completion":"0.000000144",
                       "request":"0","image":"0","internal_reasoning":None}}

def payload(*routes):
    return {"data":{"id":MODEL,"endpoints":list(routes)}}

class FirstProbeTests(unittest.TestCase):
    def test_baseline_still_blocked(self):
        r = inspect(key(), payload(route()), now=NOW)
        self.assertTrue(all(r["checks"].values()))
        self.assertFalse(r["spending_authorized"])
        self.assertFalse(r["post_implemented"])
        self.assertFalse(r["maximum_total_cost_verified"])
        self.assertFalse(r["account_balance_verified"])
        self.assertEqual(r["proposal"]["token_only_ceiling_nano_usd"],492800)
        self.assertIn("full_cost_bound_not_verified",r["blocked_reasons"])
        self.assertIn("account_balance_not_verified",r["blocked_reasons"])
        self.assertNotIn("fictional-sensitive-label",json.dumps(r))

    def test_rate_states_not_zero(self):
        r = classify_prices({"prompt":"0","request":None,"image":"bad"})
        self.assertEqual(r["prompt"],"known")
        self.assertEqual(r["request"],"null")
        self.assertEqual(r["image"],"invalid")
        self.assertEqual(r["internal_reasoning"],"absent")

    def test_unknown_extras_block(self):
        a = route()
        a["pricing"]["request"] = None
        del a["pricing"]["image"]
        r = inspect(key(),payload(a),now=NOW)
        self.assertFalse(r["checks"]["request_and_image_rates_explicit_zero"])
        self.assertEqual(r["pricing_field_states"]["request"],"null")
        self.assertEqual(r["pricing_field_states"]["image"],"absent")

    def test_price_hike_blocks(self):
        a=route()
        a["pricing"]["prompt"]="0.000000031"
        self.assertFalse(inspect(key(),payload(a),now=NOW)["checks"]["prompt_and_completion_rates_under_caps"])

    def test_prefix_match_ambiguous(self):
        r = inspect(key(),payload(route(),route(ROUTE+"/region")),now=NOW)
        self.assertEqual(r["matching_route_count"],2)
        self.assertFalse(r["checks"]["single_exact_route"])

    def test_case_variant_ambiguous(self):
        r = inspect(key(),payload(route(),route(ROUTE.upper())),now=NOW)
        self.assertFalse(r["checks"]["single_exact_route"])

    def test_absent_route_and_partial(self):
        r=inspect(key(),payload(route("other/fp8"),route("other/fp8")),now=NOW)
        self.assertFalse(r["checks"]["complete_route_catalog"])
        self.assertFalse(r["checks"]["single_exact_route"])

    def test_wrong_model_rejected(self):
        p=payload(route())
        p["data"]["id"]="mock/other"
        with self.assertRaises(ProviderError):
            inspect(key(),p,now=NOW)

    def test_key_flags_and_nonrenewing(self):
        k=key()
        k["data"]["is_management_key"]=True
        del k["data"]["limit_reset"]
        r=inspect(k,payload(route()),now=NOW)
        self.assertFalse(r["checks"]["dedicated_key_flags"])
        self.assertFalse(r["checks"]["nonrenewing_key"])

    def test_key_cap_expiry_and_remaining(self):
        k=key()
        k["data"].update(limit="3",limit_remaining="0.001",expires_at=NOW.isoformat())
        r=inspect(k,payload(route()),now=NOW)
        for check in ("key_limit_within_2_usd","key_remaining_covers_proposed_cap","key_expiry_has_margin"):
            self.assertFalse(r["checks"][check])

    def test_key_remaining_inconsistent(self):
        k=key()
        k["data"]["limit_remaining"]="3"
        self.assertFalse(inspect(k,payload(route()),now=NOW)["checks"]["key_remaining_covers_proposed_cap"])

    def test_unsupported_parameters(self):
        a=route()
        a["supported_parameters"].remove("reasoning")
        self.assertFalse(inspect(key(),payload(a),now=NOW)["checks"]["route_declares_max_tokens_reasoning"])

    @patch("experiments.openrouter_first_probe.get_json")
    @patch("experiments.openrouter_first_probe.read_key",return_value="fake")
    def test_cli_get_only(self,read,get):
        get.side_effect=[key(),payload(route())]
        with patch("sys.argv",["probe"]),patch("sys.stdout",new_callable=io.StringIO) as out:
            self.assertEqual(main(),0)
        self.assertEqual([x.args[0] for x in get.call_args_list],["key","endpoints"])
        self.assertEqual(get.call_args_list[1].kwargs,{"model_id":MODEL})
        result=json.loads(out.getvalue())
        self.assertFalse(result["reservation_created"])
        self.assertFalse(result["inference_enabled"])

    @patch("experiments.openrouter_first_probe.read_key",side_effect=ValueError("secret"))
    def test_sanitized_failure(self,read):
        with patch("sys.argv",["probe"]),patch("sys.stdout",new_callable=io.StringIO) as out:
            self.assertEqual(main(),1)
        self.assertNotIn("secret",out.getvalue())
