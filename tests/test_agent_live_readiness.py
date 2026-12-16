import contextlib
import io
import json
import unittest
from unittest.mock import patch

from experiments import agent_live_readiness as r


class ReadinessTests(unittest.TestCase):
    def setUp(self):
        self.key, self.catalog, self.endpoint = r.fixtures()
        self.row = self.endpoint["data"]["endpoints"][0]

    def report(self):
        return r.inspect(self.key, self.catalog, self.endpoint, fictional=True)

    def test_demo_never_ready(self):
        x = self.report()
        for k in ("live_ready", "inference_enabled", "spending_authorized",
                  "maximum_real_cost_verified", "exact_route_verified", "real_ledger_used"):
            self.assertFalse(x[k])
        self.assertEqual(x["metadata_get_count"], 0)
        self.assertEqual(x["post_attempts"], 0)
        self.assertEqual(x["key_usage_nano_usd"], 960)
        self.assertNotIn("fictional-private-label", json.dumps(x))

    def test_token_bounds(self):
        x = self.report()["proposal"]["token_only_scenario"]
        self.assertEqual(x["per_call_nano_usd"], 600000)
        self.assertEqual(x["six_calls_with_cumulative_token_cap_nano_usd"], 2736005)

    def test_absence_is_not_zero(self):
        x = self.report()
        self.assertIn("web_search", x["extra_fields_unknown"])
        self.assertIn("input_cache_read", x["extra_fields_nonzero"])
        self.assertFalse(x["checks"]["all_listed_extra_rates_explicit_zero"])

    def test_unknown_price_field(self):
        self.row["pricing"]["future_fee"] = "0"
        self.assertEqual(self.report()["unrecognized_pricing_field_count"], 1)

    def test_expensive(self):
        self.row["pricing"]["prompt"] = "0.001"
        self.assertFalse(self.report()["checks"]["token_only_scenario_within_proposed_cap"])

    def test_invalid_rate(self):
        self.row["pricing"]["completion"] = "-1"
        self.assertIsNone(self.report()["proposal"]["token_only_scenario"])

    def test_model_missing(self):
        self.catalog["data"] = []
        self.assertFalse(self.report()["checks"]["model_unique_in_catalog"])

    def test_model_duplicate(self):
        self.catalog["data"] *= 2
        self.assertFalse(self.report()["checks"]["model_unique_in_catalog"])

    def test_route_missing(self):
        self.endpoint["data"]["endpoints"] = []
        self.assertFalse(self.report()["checks"]["single_exact_route"])

    def test_route_ambiguous(self):
        self.endpoint["data"]["endpoints"].append(dict(self.row, tag=r.ROUTE+"/v2"))
        self.assertFalse(self.report()["checks"]["single_exact_route"])

    def test_prompt_limit_unknown(self):
        del self.row["max_prompt_tokens"]
        self.assertFalse(self.report()["checks"]["route_prompt_limit_explicit_sufficient"])

    def test_missing_proposal_modes(self):
        self.row["supported_parameters"] = []
        self.assertFalse(self.report()["checks"]["at_least_one_declared_proposal_mode"])

    def test_usage_mismatch(self):
        self.key["data"]["usage"] = "0.000001"
        self.assertFalse(self.report()["checks"]["key_usage_matches_historical_ledger_to_nano"])

    def test_key_renewal(self):
        self.key["data"]["limit_reset"] = "daily"
        self.assertFalse(self.report()["checks"]["key_nonrenewing"])

    def test_readonly_only_three_gets(self):
        with patch("sys.argv", ["readiness", "--read-only"]), patch.object(r, "read_key", return_value="secret"), patch.object(r, "get_json", side_effect=[self.key,self.catalog,self.endpoint]) as get, contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(r.main(), 0)
        self.assertEqual([x.args[0] for x in get.call_args_list], ["key","models","endpoints"])
        self.assertEqual(get.call_args_list[-1].kwargs, {"model_id":r.MODEL})
        self.assertEqual(json.loads(out.getvalue())["metadata_get_count"], 3)
        self.assertNotIn("secret", out.getvalue())

    def test_demo_no_secret_or_get(self):
        with patch("sys.argv", ["readiness","--demo"]), patch.object(r,"read_key") as key, patch.object(r,"get_json") as get, contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(r.main(),0)
        key.assert_not_called()
        get.assert_not_called()

    def test_error_sanitized(self):
        with patch("sys.argv", ["readiness","--read-only"]), patch.object(r,"read_key",side_effect=ValueError("secret")), contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(r.main(),1)
        self.assertNotIn("secret",out.getvalue())
