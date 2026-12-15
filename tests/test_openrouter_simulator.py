import io
import json
import unittest
from pathlib import Path
from unittest.mock import patch
from backend.security.budget import Budget, BudgetDenied, DAILY
from experiments.openrouter_simulator import simulate, parse_billing, SCENARIOS, main

class SimulatorTests(unittest.TestCase):
    def test_success_reserve_and_reconcile(self):
        r = simulate("success")
        self.assertEqual(r["maximum_nano_usd"], 5_600_000)
        self.assertEqual(r["ledger_after_reservation"]["reserved_nano_usd"], 5_600_000)
        self.assertEqual(r["ledger_after_reservation"]["spent_nano_usd"], 0)
        self.assertEqual(r["estimated_token_cost_nano_usd"], 3_000_000)
        self.assertEqual(r["actual_nano_usd"], 3_100_000)
        self.assertEqual(r["ledger_after"], {"spent_nano_usd": 3_100_000,
                                           "reserved_nano_usd": 0, "stopped": False})
        self.assertEqual(r["events"], ["reserved", "mock_dispatch", "reconciled"])
        self.assertEqual(r["outcome"], "success")
        self.assertTrue(r["next_valid_preview_allowed"])

    def test_charged_error(self):
        r = simulate("charged-error")
        self.assertEqual(r["outcome"], "known_error_reconciled")
        self.assertEqual(r["ledger_after"]["spent_nano_usd"], 3_100_000)
        self.assertEqual(r["ledger_after"]["reserved_nano_usd"], 0)
        self.assertTrue(r["next_valid_preview_allowed"])

    def test_uncharged_error(self):
        r = simulate("uncharged-error")
        self.assertEqual(r["outcome"], "known_error_reconciled")
        self.assertEqual(r["actual_nano_usd"], 0)
        self.assertEqual(r["ledger_after"]["reserved_nano_usd"], 0)

    def test_uncertain_charge(self):
        for case in ("timeout", "malformed-response", "missing-usage", "invalid-cost"):
            with self.subTest(case=case):
                r = simulate(case)
                self.assertEqual(r["outcome"], "uncertain_charge")
                self.assertIsNone(r["actual_nano_usd"])
                self.assertEqual(r["mock_calls"], 1)
                self.assertEqual(r["ledger_after"]["reserved_nano_usd"], 5_600_000)
                self.assertTrue(r["ledger_after"]["stopped"])
                self.assertFalse(r["next_valid_preview_allowed"])

    def test_cost_overrun(self):
        r = simulate("cost-overrun")
        self.assertEqual(r["outcome"], "bound_exceeded")
        self.assertEqual(r["ledger_after"]["spent_nano_usd"], 6_000_000)
        self.assertEqual(r["ledger_after"]["reserved_nano_usd"], 0)
        self.assertTrue(r["ledger_after"]["stopped"])
        self.assertFalse(r["next_valid_preview_allowed"])

    def test_token_overrun_even_if_cost_is_under_bound(self):
        r = simulate("token-overrun")
        self.assertEqual(r["outcome"], "bound_exceeded")
        self.assertEqual(r["ledger_after"]["spent_nano_usd"], 3_100_000)
        self.assertTrue(r["ledger_after"]["stopped"])
        self.assertFalse(r["next_valid_preview_allowed"])

    def test_daily_budget_exhausted(self):
        r = simulate("budget-exhausted")
        self.assertEqual(r["outcome"], "blocked_before_reservation")
        self.assertEqual(r["ledger_after"]["spent_nano_usd"], DAILY)
        self.assertEqual(r["mock_calls"], 0)
        self.assertIsNone(r["ledger_after_reservation"])
        self.assertFalse(r["next_valid_preview_allowed"])

    def test_preflight_denials_no_reservation(self):
        for case in ("unknown-credit", "unknown-extra", "stale-evidence", "unauthorized"):
            with self.subTest(case=case):
                r = simulate(case)
                self.assertEqual(r["outcome"], "blocked_before_reservation")
                self.assertEqual(r["mock_calls"], 0)
                self.assertEqual(r["ledger_before"], r["ledger_after"])
                self.assertIsNone(r["ledger_after_reservation"])

    def test_stop_before_dispatch(self):
        r = simulate("stop-before-dispatch")
        self.assertEqual(r["outcome"], "blocked_before_dispatch")
        self.assertEqual(r["mock_calls"], 0)
        self.assertEqual(r["ledger_after_reservation"]["reserved_nano_usd"], 5_600_000)
        self.assertEqual(r["ledger_after"]["reserved_nano_usd"], 0)
        self.assertEqual(r["actual_nano_usd"], 0)
        self.assertTrue(r["ledger_after"]["stopped"])
        self.assertFalse(r["next_valid_preview_allowed"])

    def test_invalid_billing_never_guesses_zero(self):
        for bad in (None, {}, {"prompt_tokens": True, "completion_tokens": 1, "cost": "0"},
                    {"prompt_tokens": -1, "completion_tokens": 1, "cost": "0"},
                    {"prompt_tokens": 1, "completion_tokens": 1},
                    {"prompt_tokens": 1, "completion_tokens": 1, "cost": -1},
                    {"prompt_tokens": 1, "completion_tokens": 1, "cost": 0.1}):
            with self.subTest(bad=bad), self.assertRaises(BudgetDenied):
                parse_billing({"status": "success", "usage": bad})

    def test_rounding_conservative(self):
        result = parse_billing({"status": "success", "usage": {
            "prompt_tokens": 1, "completion_tokens": 1, "cost": "0.0000000001"}})
        self.assertEqual(result, (1, 1, 1))

    def test_each_simulation_is_independent_and_persistent(self):
        simulate("timeout")
        for case in SCENARIOS:
            r = simulate(case)
            self.assertTrue(r["persisted_state_matches"])
            self.assertTrue(r["simulation"])
            self.assertFalse(r["network_used"])
            self.assertFalse(r["real_ledger_used"])
            self.assertFalse(r["spending_authorized"])
        self.assertEqual(simulate("success")["ledger_before"]["spent_nano_usd"], 0)

    @patch("socket.socket", side_effect=AssertionError("network forbidden"))
    @patch("backend.config.read_key", side_effect=AssertionError("key forbidden"))
    def test_all_no_network_or_credentials(self, key, socket):
        for case in SCENARIOS:
            simulate(case)
        key.assert_not_called()
        socket.assert_not_called()

    def test_ledger_paths_temporary_and_cleaned(self):
        paths = []
        def record(path):
            paths.append(Path(path))
            return Budget(path)
        with patch("experiments.openrouter_simulator.Budget", side_effect=record):
            for case in ("success", "timeout"):
                simulate(case)
        self.assertEqual(len(set(paths)), 2)
        for path in paths:
            self.assertEqual(path.name, "simulation.sqlite")
            self.assertTrue(path.parent.name.startswith("mcp-ine-f4-sim-"))
            self.assertFalse(path.exists())

    def test_unknown_scenario(self):
        with self.assertRaises(ValueError):
            simulate("real")

    def test_cli_all(self):
        with patch("sys.argv", ["simulator", "all"]), patch("sys.stdout", new_callable=io.StringIO) as out:
            self.assertEqual(main(), 0)
            report = json.loads(out.getvalue())
        self.assertEqual(len(report["results"]), len(SCENARIOS))
        self.assertEqual(report["mode"], "offline simulation")
