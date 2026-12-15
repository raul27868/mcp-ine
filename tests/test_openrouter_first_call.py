import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from backend.security.budget import Budget, BudgetDenied
from backend.llm.openrouter import ProviderError
from experiments.openrouter_first_call import (
    ProbeProtocol, FixtureConnection, FixtureResponse, fixtures, run_protocol,
    request_body, simulate, RESERVATION, MAX_BYTES, MODEL, ROUTE,
)

class FirstCallTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "fixture.sqlite"
        self.budget = Budget(self.path)
        self.c, self.g = fixtures()
        self.log = []

    def protocol(self, *answers):
        responses = iter(answers or (FixtureResponse(self.c), FixtureResponse(self.g)))
        def factory(host, timeout):
            self.assertEqual(host, "openrouter.ai")
            self.assertEqual(timeout, 15)
            return FixtureConnection(next(responses), self.log)
        return ProbeProtocol(factory, "fictional-key")

    def run_case(self, protocol=None, **kw):
        return run_protocol(protocol or self.protocol(), self.budget,
                            **({"simulated_authorization": True, "remaining": 100_000_000} | kw))

    def uncertain(self, result):
        self.assertEqual(result["status"], "uncertain_stopped")
        self.assertEqual(result["ledger"], {"spent_nano_usd": 0,
            "reserved_nano_usd": RESERVATION, "stopped": True})
        self.assertLessEqual(len([x for x in self.log if x[0] == "POST"]), 1)

    def test_success_and_exact_body(self):
        r = self.run_case()
        self.assertEqual(r["status"], "settled")
        self.assertEqual(r["actual_nano_usd"], 1000)
        self.assertEqual(r["ledger"]["reserved_nano_usd"], 0)
        self.assertFalse(r["inference_enabled"])
        self.assertFalse(r["exact_route_verified"])
        self.assertEqual([x[:2] for x in self.log], [
            ("POST", "/api/v1/chat/completions"), ("GET", "/api/v1/generation?id=gen-fictional-c2")])
        body = json.loads(self.log[0][2])
        self.assertEqual(body, request_body())
        self.assertEqual(body["model"], MODEL)
        self.assertEqual(body["provider"]["only"], [ROUTE])
        self.assertFalse(body["provider"]["allow_fallbacks"])
        self.assertEqual(body["max_tokens"], 64)
        self.assertFalse(body["reasoning"]["enabled"])
        self.assertEqual(set(body), {"model", "messages", "max_tokens", "stream", "reasoning", "provider"})

    def test_no_authorization(self):
        r = self.run_case(simulated_authorization=False)
        self.assertEqual(r["status"], "blocked")
        self.assertEqual(self.log, [])

    def test_insufficient_credit(self):
        self.assertEqual(self.run_case(remaining=RESERVATION-1)["status"], "blocked")
        self.assertEqual(self.log, [])

    def test_stopped(self):
        self.budget.stop()
        self.assertEqual(self.run_case()["status"], "blocked")
        self.assertEqual(self.log, [])

    def test_single_use_persisted_after_success(self):
        self.run_case()
        self.budget = Budget(self.path)
        self.assertEqual(self.run_case()["status"], "blocked")
        self.assertEqual(len(self.log), 2)

    def test_pending_blocks_after_restart(self):
        self.budget.reserve(RESERVATION, authorized=True, provider_remaining=RESERVATION)
        self.budget = Budget(self.path)
        self.assertEqual(self.run_case()["status"], "blocked")
        self.assertEqual(self.log, [])

    def test_guard_rechecks_stop(self):
        identifier = self.budget.reserve(RESERVATION, authorized=True, provider_remaining=RESERVATION)
        self.budget.stop()
        with self.assertRaises(BudgetDenied):
            with self.budget.dispatch_guard(identifier):
                self.fail("dispatched after stop")

    def test_guard_requires_pending(self):
        with self.assertRaises(BudgetDenied):
            with self.budget.dispatch_guard("nonexistent"):
                self.fail("dispatched without reservation")

    def test_stop_serialized_with_dispatch(self):
        import threading
        identifier = self.budget.reserve(RESERVATION, authorized=True, provider_remaining=RESERVATION)
        started, finished = threading.Event(), threading.Event()
        def stop():
            started.set()
            self.budget.stop()
            finished.set()
        with self.budget.dispatch_guard(identifier):
            thread = threading.Thread(target=stop)
            thread.start()
            self.assertTrue(started.wait(1))
            self.assertFalse(finished.wait(0.05))
        thread.join(2)
        self.assertTrue(finished.is_set())
        self.assertTrue(self.budget.status()["stopped"])

    def test_reservation_precedes_dispatch(self):
        def check():
            self.assertEqual(self.log, [])
            # separate read connection sees durable reservation despite guard lock
            import sqlite3
            with sqlite3.connect(self.path) as db:
                self.assertEqual(db.execute("SELECT reserved, actual FROM calls").fetchone(), (RESERVATION, None))
        self.assertEqual(self.run_case(dispatch_check=check)["status"], "settled")

    def test_final_gate_fails_closed(self):
        def fail(): raise BudgetDenied("stale evidence")
        self.uncertain(self.run_case(dispatch_check=fail))
        self.assertEqual(self.log, [])

    def test_no_retry_after_transport_failure(self):
        p = self.protocol(TimeoutError("secret"))
        self.uncertain(self.run_case(p))
        with self.assertRaises(ProviderError):
            p.post_once()
        self.assertEqual(len(self.log), 1)

    def test_http_redirect_not_followed(self):
        self.uncertain(self.run_case(self.protocol(FixtureResponse({}, status=302))))
        self.assertEqual(len(self.log), 1)

    def test_generation_unavailable(self):
        self.uncertain(self.run_case(self.protocol(FixtureResponse(self.c), FixtureResponse({}, status=404))))
        self.assertEqual(len(self.log), 2)

    def test_invalid_json_and_duplicate(self):
        self.uncertain(self.run_case(self.protocol(FixtureResponse(b'{"id":"a","id":"b"}'))))

    def test_nonfinite_json(self):
        self.uncertain(self.run_case(self.protocol(FixtureResponse(b'{"x": NaN}'))))

    def test_oversized(self):
        self.uncertain(self.run_case(self.protocol(FixtureResponse(b"x"*(MAX_BYTES+1)))))

    def test_content_encoding(self):
        self.uncertain(self.run_case(self.protocol(FixtureResponse({}, headers={"Content-Type":"application/json","Content-Encoding":"gzip"}))))

    def test_invalid_id(self):
        self.c["id"] = "gen-abc&other=1"
        self.uncertain(self.run_case())
        self.assertEqual(len(self.log), 1)

    def test_generation_id_mismatch(self):
        self.g["data"]["id"] = "gen-other"
        self.uncertain(self.run_case())

    def test_missing_cost_not_free(self):
        del self.c["usage"]["cost"]
        self.uncertain(self.run_case())

    def test_cost_mismatch(self):
        self.g["data"]["total_cost"] = "0.000002"
        self.uncertain(self.run_case())

    def test_byok_unknown(self):
        del self.g["data"]["is_byok"]
        self.uncertain(self.run_case())

    def test_byok_true(self):
        self.g["data"]["is_byok"] = True
        self.uncertain(self.run_case())

    def test_explicit_free(self):
        self.c["usage"]["cost"] = self.g["data"]["total_cost"] = "0"
        self.assertEqual(self.run_case()["actual_nano_usd"], 0)

    def test_round_up_subnano(self):
        self.c["usage"]["cost"] = self.g["data"]["total_cost"] = "0.0000000001"
        self.assertEqual(self.run_case()["actual_nano_usd"], 1)

    def test_overrun_reconciled_stopped(self):
        self.c["usage"]["cost"] = self.g["data"]["total_cost"] = "0.02"
        r = self.run_case()
        self.assertEqual(r["status"], "settled_stopped")
        self.assertEqual(r["ledger"]["spent_nano_usd"], 20_000_000)
        self.assertTrue(r["ledger"]["stopped"])

    def test_native_token_excess_stops(self):
        self.g["data"]["native_tokens_completion"] = 65
        r = self.run_case()
        self.assertEqual(r["status"], "settled_stopped")
        self.assertEqual(r["ledger"]["spent_nano_usd"], 1000)

    def test_unexpected_identity_accounts_and_stops(self):
        self.g["data"]["provider_name"] = "Other"
        self.assertEqual(self.run_case()["status"], "settled_stopped")

    def test_content_not_exposed(self):
        self.c["choices"][0]["message"]["content"] = "fictional-sensitive-text"
        r = self.run_case()
        self.assertEqual(r["status"], "settled_stopped")
        self.assertNotIn("fictional-sensitive-text", json.dumps(r))

    def test_additional_usage_nonzero_stops(self):
        self.g["data"]["num_search_results"] = 1
        self.assertEqual(self.run_case()["status"], "settled_stopped")

    def test_simulation_no_connections(self):
        with patch("socket.create_connection", side_effect=AssertionError("network")), \
             patch("http.client.HTTPSConnection", side_effect=AssertionError("network")):
            r = simulate()
        self.assertEqual(r["status"], "settled")
        self.assertFalse(r["maximum_total_cost_verified"])
        self.assertIsNone(r["additional_usage"]["num_media_prompt"])

class ReadinessGateTests(unittest.TestCase):
    def setUp(self):
        from datetime import datetime, timezone, timedelta
        from experiments.openrouter_first_call import OBSERVED_RATES
        self.now = datetime.now(timezone.utc)
        self.key = {"data": {"limit":"2","limit_remaining":"2","usage":"0",
                    "limit_reset":None,"expires_at":(self.now+timedelta(days=1)).isoformat(),
                    "is_management_key":False,"is_provisioning_key":False}}
        self.routes = {"data":{"id":MODEL,"endpoints":[{"tag":ROUTE,"context_length":32000,
            "max_completion_tokens":2048,"supported_parameters":["tools","structured_outputs","max_tokens","reasoning"],
            "pricing":dict(OBSERVED_RATES)}]}}
        self.args = {"account_floor":"0.10","observed_at":self.now, "now":self.now,
                     "workspace_confirmed":True,"residual_risk_accepted":True}

    def check(self, **kw):
        from experiments.openrouter_first_call import check_readiness
        return check_readiness(self.key, self.routes, **(self.args | kw))

    def test_baseline(self):
        self.assertEqual(self.check(),100_000_000)

    def test_stale_manual_observation(self):
        from datetime import timedelta
        with self.assertRaises(BudgetDenied):
            self.check(observed_at=self.now-timedelta(seconds=61))

    def test_future_manual_observation(self):
        from datetime import timedelta
        with self.assertRaises(BudgetDenied):
            self.check(observed_at=self.now+timedelta(seconds=1))

    def test_insufficient_credit_floor(self):
        with self.assertRaises(BudgetDenied):
            self.check(account_floor="0.09")

    def test_workspace_unconfirmed(self):
        with self.assertRaises(BudgetDenied):
            self.check(workspace_confirmed=False)

    def test_risk_unaccepted(self):
        with self.assertRaises(BudgetDenied):
            self.check(residual_risk_accepted=False)

    def test_price_changed_even_if_lower(self):
        self.routes["data"]["endpoints"][0]["pricing"]["prompt"]="0.000000023"
        with self.assertRaises(BudgetDenied):
            self.check()

    def test_unknown_new_price(self):
        self.routes["data"]["endpoints"][0]["pricing"]["unknown_fee"]="1"
        with self.assertRaises(BudgetDenied):
            self.check()

    def test_previously_used_key(self):
        self.key["data"]["usage"]="0.01"
        with self.assertRaises(BudgetDenied):
            self.check()

    def test_ambiguous_route(self):
        import copy
        row=copy.deepcopy(self.routes["data"]["endpoints"][0])
        row["tag"]=ROUTE+"/region"
        self.routes["data"]["endpoints"].append(row)
        with self.assertRaises(BudgetDenied):
            self.check()
