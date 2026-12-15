import io
import json
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from experiments.openrouter_session import (
    SimulationConsole, SimulationHistory, SESSION_SCENARIOS, complete,
)
from experiments.openrouter_explorer import main, Explorer

class SessionTests(unittest.TestCase):
    def setUp(self):
        self.export = TemporaryDirectory()
        self.addCleanup(self.export.cleanup)
        self.s = SimulationConsole(self.export.name, "test")
        self.addCleanup(self.s.close)

    def test_preview_no_reservation(self):
        before = self.s.info()["ledger"]
        r = self.s.preview()
        self.assertTrue(r["would_allow"])
        self.assertEqual(r["maximum_nano_usd"], 5_600_000)
        self.assertFalse(r["reserved"])
        self.assertEqual(self.s.info()["ledger"], before)
        self.assertEqual(self.s.stats()["attempts"], 0)

    def test_success_and_cumulative_budget(self):
        a = self.s.ask("first")
        b = self.s.ask("second")
        self.assertEqual(a["outcome"], "success")
        self.assertEqual(b["ledger_before"]["spent_nano_usd"], 3_100_000)
        self.assertEqual(b["ledger_after"]["spent_nano_usd"], 6_200_000)
        self.assertEqual(b["response"], "Respuesta ficticia del LLM.")
        self.assertEqual(self.s.stats()["mock_calls"], 2)
        self.assertEqual(self.s.stats()["known_prompt_tokens"], 16_000)

    def test_stop_persists_after_scenario_change(self):
        self.s.ask("test")
        self.s.scenario = "timeout"
        r = self.s.ask("test")
        self.assertEqual(r["ledger_after"]["reserved_nano_usd"], 5_600_000)
        self.s.scenario = "success"
        self.assertFalse(self.s.preview()["would_allow"])
        r = self.s.ask("test")
        self.assertEqual(r["mock_calls"], 0)
        self.assertEqual(r["outcome"], "blocked_before_reservation")
        self.assertEqual(r["ledger_after"]["spent_nano_usd"], 3_100_000)
        self.assertTrue(r["ledger_after"]["stopped"])

    def test_charged_error_and_known_zero(self):
        self.s.scenario = "charged-error"
        self.s.ask("test")
        self.s.scenario = "uncharged-error"
        self.s.ask("test")
        r = self.s.stats()
        self.assertEqual(r["ledger"]["spent_nano_usd"], 3_100_000)
        self.assertEqual(r["calls_with_known_usage"], 2)
        self.assertEqual(r["calls_with_unknown_cost"], 0)
        self.assertEqual(r["outcomes"]["known_error_reconciled"], 2)

    def test_unknown_usage_not_counted_as_known(self):
        self.s.scenario = "missing-usage"
        self.s.ask("test")
        r = self.s.stats()
        self.assertEqual(r["calls_with_unknown_usage"], 1)
        self.assertEqual(r["calls_with_unknown_cost"], 1)
        self.assertEqual(r["calls_with_known_usage"], 0)
        self.assertEqual(r["ledger"]["reserved_nano_usd"], 5_600_000)

    def test_actual_cost_overrun_stops(self):
        self.s.scenario = "cost-overrun"
        r = self.s.ask("test")
        self.assertEqual(r["ledger_after"]["spent_nano_usd"], 6_000_000)
        self.assertTrue(r["ledger_after"]["stopped"])

    def test_preflight_scenarios_no_calls(self):
        for case in ("unknown-credit", "unknown-extra", "stale-evidence", "unauthorized"):
            self.s.scenario = case
            self.assertFalse(self.s.preview()["would_allow"])
            self.assertEqual(self.s.ask("test")["mock_calls"], 0)
        self.assertEqual(self.s.stats()["ledger"]["spent_nano_usd"], 0)

    def test_daily_budget_accumulates_and_denies(self):
        for _ in range(80):
            self.s.ask("test")
        r = self.s.stats()
        self.assertEqual(r["mock_calls"], 79)
        self.assertEqual(r["ledger"]["spent_nano_usd"], 244_900_000)
        self.assertFalse(self.s.preview()["would_allow"])

    @patch("experiments.openrouter_session.MAX_ATTEMPTS", 2)
    def test_attempt_cap(self):
        self.s.ask("test")
        self.s.ask("test")
        self.assertEqual(self.s.preview()["blocked_reason"], "session_attempt_limit")
        with self.assertRaises(ValueError):
            self.s.ask("third")
        self.assertEqual(self.s.stats()["attempts"], 2)

    def test_question_bounds(self):
        for text in ("", "  ", "x" * 2001):
            with self.assertRaises(ValueError):
                self.s.ask(text)
        self.assertEqual(self.s.stats()["attempts"], 0)
        self.s.ask("x" * 2000)
        self.assertEqual(self.s.stats()["attempts"], 1)

    def test_private_export_no_prompt_and_unique(self):
        secret = "fictional-sensitive-question-123"
        self.s.ask(secret)
        p, q = self.s.save(), self.s.save()
        self.assertNotEqual(p, q)
        self.assertEqual(p.stat().st_mode & 0o777, 0o600)
        content = p.read_text()
        self.assertNotIn(secret, content)
        r = json.loads(content)
        self.assertTrue(r["simulation"])
        self.assertFalse(r["spending_authorized"])
        self.assertEqual(r["stats"]["attempts"], 1)
        self.assertEqual(r["records"][0]["question_characters"], len(secret))
        self.assertIsNone(r["records"][0]["provider_latency_us"])

    def test_export_rejects_nonprivate_directory(self):
        os.chmod(self.export.name, 0o755)
        with self.assertRaises(ValueError):
            self.s.save()

    def test_export_rejects_symlink_directory(self):
        with TemporaryDirectory() as d:
            link = Path(d) / "link"
            link.symlink_to(self.export.name, target_is_directory=True)
            self.s.export_dir = link
            with self.assertRaises(ValueError):
                self.s.save()

    def test_closed_and_isolated(self):
        self.s.scenario = "timeout"
        self.s.ask("test")
        path = self.s._path
        self.s.close()
        self.assertFalse(path.exists())
        with self.assertRaises(ValueError):
            self.s.ask("test")
        another = SimulationConsole(self.export.name, "test")
        self.addCleanup(another.close)
        self.assertTrue(another.preview()["would_allow"])

    def test_latency_local_only(self):
        self.assertIsNone(self.s.stats()["local_elapsed_us_mean"])
        self.s.ask("test")
        r = self.s.stats()
        self.assertGreaterEqual(r["local_elapsed_us_total"], 0)
        self.assertIsNone(r["provider_latency_us"])

    def test_history_does_not_store_questions(self):
        h = SimulationHistory()
        for line in ("ask fictional secret", "select example", "scenario timeout", "stats"):
            h.add(line)
        self.assertEqual(h.entries, ["scenario timeout", "stats"])

    def test_completion_and_scenario_allowlist(self):
        self.assertEqual(complete("scenario time", 13, []), ["scenario timeout"])
        self.assertNotIn("budget-exhausted", SESSION_SCENARIOS)
        with self.assertRaises(ValueError):
            self.s.command("scenario invalid")
        self.assertEqual(self.s.scenario, "success")

    @patch("experiments.openrouter_explorer.get_json", side_effect=AssertionError("network"))
    @patch("experiments.openrouter_explorer.read_key", side_effect=AssertionError("key"))
    @patch("socket.socket", side_effect=AssertionError("network"))
    def test_cli_no_key_or_network(self, socket, key, get):
        inputs = ["models", "credit", "select real/model", "ask fictional-sensitive",
                  "dry-run", "stats", "save", "exit"]
        with patch("sys.argv", ["explorer", "--simulate", "--basic-input",
                               "--key-file", "/nonexistent", "--export-dir", self.export.name]), \
             patch("builtins.input", side_effect=inputs), patch("sys.stdout", new_callable=io.StringIO) as out:
            self.assertEqual(main(), 0)
        self.assertIn("OFFLINE SIMULATION", out.getvalue())
        self.assertNotIn("fictional-sensitive", out.getvalue())
        self.assertEqual(len(list(Path(self.export.name).glob("*.json"))), 1)
        socket.assert_not_called()
        get.assert_not_called()
        key.assert_not_called()

    @patch("experiments.openrouter_explorer.get_json")
    @patch("builtins.print")
    def test_metadata_mode_ask_still_disabled(self, printer, get):
        e = Explorer("fake")
        e.command("ask test")
        e.command("save")
        get.assert_not_called()
        self.assertIn("Unknown", printer.call_args.args[0])

    def test_all_session_scenarios(self):
        for case in SESSION_SCENARIOS:
            with self.subTest(case=case):
                s = SimulationConsole(self.export.name, "test")
                try:
                    s.scenario = case
                    r = s.ask("test")
                    self.assertTrue(r["simulation"])
                    self.assertFalse(r["network_used"])
                    self.assertTrue(r["persisted_state_matches"])
                finally:
                    s.close()
