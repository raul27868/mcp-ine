import json
import os
import tempfile
import unittest
from datetime import datetime, timezone, timedelta
from pathlib import Path
from unittest.mock import patch, Mock

from backend.security.budget import Budget
from backend.llm.openrouter import ProviderError
from experiments.openrouter_first_call import (
    MODEL, ROUTE, OBSERVED_RATES, RESERVATION, fixtures, FixtureResponse,
    FixtureConnection, ProbeProtocol,
)
from experiments.openrouter_first_live import (
    attempt, REPORT, LiveProtocol, verified_connection, main,
)

class FirstLiveTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)
        self.path = self.folder / "budget.sqlite"
        self.budget = Budget(self.path)
        self.key = self.folder / "openrouter.key"
        self.key.write_text("fictional-key")
        self.key.chmod(0o600)
        self.now = datetime.now(timezone.utc)
        self.key_payload = {"data": {"limit":"2","limit_remaining":"2","usage":"0",
                    "limit_reset":None,"expires_at":(self.now+timedelta(days=1)).isoformat(),
                    "is_management_key":False,"is_provisioning_key":False}}
        self.routes = {"data":{"id":MODEL,"endpoints":[{"tag":ROUTE,"context_length":32000,
            "max_completion_tokens":2048,"supported_parameters":["tools","structured_outputs","max_tokens","reasoning"],
            "pricing":dict(OBSERVED_RATES)}]}}
        self.c, self.g = fixtures()
        self.log = []
        self.meta = Mock(side_effect=lambda key: (self.key_payload,self.routes))
        self.proto = Mock(side_effect=self.make_protocol)

    def make_protocol(self, key):
        responses = iter([FixtureResponse(self.c), FixtureResponse(self.g)])
        return ProbeProtocol(lambda host,timeout: FixtureConnection(next(responses),self.log),key)

    def run_case(self, **kw):
        return attempt(self.folder, **({"observed_at":self.now,"confirmed":True,
            "metadata":self.meta,"protocol_factory":self.proto,"now":lambda:self.now}|kw))

    def test_journal_and_real_ledger(self):
        r=self.run_case()
        self.assertEqual(r["status"],"settled")
        self.assertEqual(r["post_attempts"],1)
        self.assertEqual(r["actual_nano_usd"],1000)
        self.assertEqual(r["ledger"],self.budget.status())
        self.assertEqual(r["ledger"]["reserved_nano_usd"],0)
        self.assertFalse(r["account_balance_api_verified"])
        self.assertFalse(r["maximum_total_cost_verified"])
        self.assertEqual(json.loads((self.folder/REPORT).read_text()),r)
        self.assertEqual((self.folder/REPORT).stat().st_mode & 0o777,0o600)
        self.assertNotIn("fictional-key",(self.folder/REPORT).read_text())
        self.assertEqual([x[0] for x in self.log],["POST","GET"])

    def test_unconfirmed_no_io(self):
        self.assertEqual(self.run_case(confirmed=False)["status"],"preflight_blocked")
        self.meta.assert_not_called()
        self.proto.assert_not_called()

    def test_stale_evidence_no_post(self):
        self.assertEqual(self.run_case(observed_at=self.now-timedelta(seconds=61))["status"],"preflight_blocked")
        self.proto.assert_not_called()
        self.assertFalse((self.folder/REPORT).exists())
        self.assertEqual(self.budget.status()["reserved_nano_usd"],0)

    def test_price_change_no_post(self):
        self.routes["data"]["endpoints"][0]["pricing"]["prompt"]="0.000000023"
        r=self.run_case()
        self.assertEqual(r["status"],"preflight_blocked")
        self.assertEqual(r["reason"],"Pricing changed or unknown fields appeared")
        self.proto.assert_not_called()

    def test_missing_ledger_does_not_create(self):
        self.path.unlink()
        self.assertEqual(self.run_case()["status"],"preflight_blocked")
        self.assertFalse(self.path.exists())
        self.meta.assert_not_called()

    def test_unsafe_key_no_metadata(self):
        self.key.chmod(0o644)
        self.assertEqual(self.run_case()["status"],"preflight_blocked")
        self.meta.assert_not_called()

    def test_stopped_ledger_no_metadata(self):
        self.budget.stop()
        self.assertEqual(self.run_case()["status"],"preflight_blocked")
        self.meta.assert_not_called()

    def test_pending_ledger_no_metadata(self):
        self.budget.reserve(RESERVATION,authorized=True,provider_remaining=RESERVATION)
        self.assertEqual(self.run_case()["status"],"preflight_blocked")
        self.meta.assert_not_called()

    def test_existing_marker_no_metadata(self):
        (self.folder/REPORT).write_text("{}")
        self.assertEqual(self.run_case()["status"],"preflight_blocked")
        self.meta.assert_not_called()

    def test_second_run_blocked_even_if_marker_removed(self):
        self.assertEqual(self.run_case()["status"],"settled")
        (self.folder/REPORT).unlink()
        self.assertEqual(self.run_case()["status"],"preflight_blocked")
        self.assertEqual(len(self.log),2)

    def test_zero_cost_second_attempt_blocked_by_ledger(self):
        self.c["usage"]["cost"]=self.g["data"]["total_cost"]="0"
        self.assertEqual(self.run_case()["status"],"settled")
        (self.folder/REPORT).unlink()
        self.assertEqual(self.run_case()["status"],"preflight_blocked")
        self.assertEqual(len(self.log),2)

    def test_uncertain_keeps_reservation(self):
        self.g["data"]["total_cost"]="0.000002"
        r=self.run_case()
        self.assertEqual(r["status"],"uncertain_stopped")
        self.assertEqual(r["ledger"]["reserved_nano_usd"],RESERVATION)
        self.assertTrue(r["ledger"]["stopped"])
        self.assertEqual(r["reported_cost_nano_usd"],1000)
        self.assertEqual(r["generation_id"],self.c["id"])

    def test_overrun_counted(self):
        self.c["usage"]["cost"]=self.g["data"]["total_cost"]="0.02"
        r=self.run_case()
        self.assertEqual(r["status"],"settled_stopped")
        self.assertEqual(r["ledger"]["spent_nano_usd"],20_000_000)

    def test_post_intent_durable_before_send(self):
        def factory(key):
            protocol=self.make_protocol(key)
            original=protocol.post_once
            def wrapped():
                import sqlite3
                report=json.loads((self.folder/REPORT).read_text())
                self.assertEqual(report["status"],"dispatch_intent")
                with sqlite3.connect(self.path) as db:
                    self.assertEqual(db.execute("SELECT reserved, actual FROM calls").fetchone(),(RESERVATION,None))
                return original()
            protocol.post_once=wrapped
            return protocol
        self.assertEqual(self.run_case(protocol_factory=factory)["status"],"settled")

    def test_post_failure_never_retried(self):
        def factory(key):
            return ProbeProtocol(lambda host,timeout:FixtureConnection(TimeoutError(),self.log),key)
        r=self.run_case(protocol_factory=factory)
        self.assertEqual(r["status"],"uncertain_stopped")
        self.assertEqual(r["ledger"]["reserved_nano_usd"],RESERVATION)
        self.assertEqual(len(self.log),1)

    def test_readonly_404_polling(self):
        responses=iter([FixtureResponse({},404),FixtureResponse({},404),FixtureResponse(self.g)])
        with patch("experiments.openrouter_first_live.verified_connection",
                   side_effect=lambda host,timeout:FixtureConnection(next(responses),self.log)), \
             patch("experiments.openrouter_first_live.sleep"):
            p=LiveProtocol("fictional-key")
            self.assertEqual(p.generation(self.c["id"]),self.g)
        self.assertEqual([x[0] for x in self.log],["GET"]*3)

    def test_no_retry_non_404(self):
        with patch("experiments.openrouter_first_live.verified_connection",
                   side_effect=lambda host,timeout:FixtureConnection(FixtureResponse({},500),self.log)):
            p=LiveProtocol("fictional-key")
            with self.assertRaises(ProviderError): p.generation(self.c["id"])
        self.assertEqual(len(self.log),1)

    def test_tls_verified_fixed_host(self):
        import ssl
        with patch.dict(os.environ,{},clear=True), \
             patch("experiments.openrouter_first_live.http.client.HTTPSConnection") as conn:
            verified_connection("openrouter.ai",timeout=15)
            ctx=conn.call_args.kwargs["context"]
            self.assertTrue(ctx.check_hostname)
            self.assertEqual(ctx.verify_mode,ssl.CERT_REQUIRED)
            with self.assertRaises(ProviderError): verified_connection("other.example",timeout=15)
        self.assertEqual(conn.call_count,1)

    def test_keylog_env_disallowed(self):
        with patch.dict(os.environ,{"SSLKEYLOGFILE":"/tmp/fictional"}):
            with self.assertRaises(ProviderError): verified_connection("openrouter.ai",timeout=15)

    def test_noninteractive_blocked(self):
        with patch("sys.argv",["probe","--execute"]),patch("sys.stdin.isatty",return_value=False), \
             patch("experiments.openrouter_first_live.attempt") as f, patch("builtins.print"):
            self.assertEqual(main(),2)
        f.assert_not_called()

    def test_incorrect_confirmation_no_attempt(self):
        with patch("sys.argv",["probe","--execute"]),patch("sys.stdin.isatty",return_value=True), \
             patch("builtins.input",return_value="SI"),patch("builtins.print"), \
             patch("experiments.openrouter_first_live.attempt") as f:
            self.assertEqual(main(),2)
        f.assert_not_called()

    def test_exact_confirmation(self):
        with patch("sys.argv",["probe","--execute"]),patch("sys.stdin.isatty",return_value=True), \
             patch("builtins.input",return_value="CONFIRMO 0.01 USD"),patch("builtins.print"), \
             patch("experiments.openrouter_first_live.attempt",return_value={"status":"settled"}) as f:
            self.assertEqual(main(),0)
        self.assertIs(f.call_args.kwargs["confirmed"],True)

    def test_deadline_restores_timer(self):
        import signal
        from experiments.openrouter_first_live import wall_deadline
        previous=signal.getsignal(signal.SIGALRM)
        with wall_deadline():
            self.assertGreater(signal.getitimer(signal.ITIMER_REAL)[0],0)
        self.assertEqual(signal.getitimer(signal.ITIMER_REAL),(0.0,0.0))
        self.assertEqual(signal.getsignal(signal.SIGALRM),previous)

    def test_evidence_becomes_stale_before_dispatch(self):
        # The confirmation is fresh at preparation, then stale under dispatch lock.
        calls=iter([self.now,self.now,self.now,self.now,self.now+timedelta(seconds=61),
                    self.now+timedelta(seconds=61)])
        r=self.run_case(now=lambda:next(calls,self.now+timedelta(seconds=61)))
        self.assertEqual(r["status"],"uncertain_stopped")
        self.assertEqual(r["ledger"]["reserved_nano_usd"],RESERVATION)
        self.assertEqual(self.log,[])
