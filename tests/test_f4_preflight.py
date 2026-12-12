import unittest
from dataclasses import replace
from datetime import datetime, timezone, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from backend.security.budget import Budget, BudgetDenied, DAILY, TOTAL
from backend.security.pricing import maximum_cost, remaining_credit
from backend.security.preflight import Quote, dry_run

class PreflightTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)/"budget.sqlite"
        self.budget = Budget(self.path)
        self.quote = Quote("mock/model", "0.30", "1.20", "0", "2", "5",
                           datetime.now(timezone.utc), True)

    def dry(self, quote=None, authorized=True):
        return dry_run(self.budget, quote or self.quote, 12000, 1500,
                       authorized=authorized)

    def test_exact_cost(self):
        self.assertEqual(self.dry()["maximum_nano_usd"], 5_400_000)

    def test_rounding(self):
        self.assertEqual(maximum_cost(1, 1, input_per_million="0.0001",
            output_per_million="0", extra_upper_usd="0"), 1)
        self.assertEqual(remaining_credit(key_remaining_usd="0.0000000019",
                         account_remaining_usd="1"), 1)

    def test_extra_charge(self):
        q = replace(self.quote, extra_upper_usd="0.001")
        self.assertEqual(self.dry(q)["maximum_nano_usd"], 6_400_000)

    def test_unknown_charge(self):
        with self.assertRaises(BudgetDenied):
            self.dry(replace(self.quote, extra_upper_usd=None))

    def test_invalid_tariffs(self):
        for v in ("NaN", "Infinity", "-1", 0.1, True, "1e-100000000"):
            with self.subTest(v=v), self.assertRaises(BudgetDenied):
                self.dry(replace(self.quote, input_per_million=v))

    def test_token_bounds(self):
        for i,o in [(16001,1),(1,1501),(0,1),(True,1)]:
            with self.assertRaises(BudgetDenied):
                maximum_cost(i,o,input_per_million="1",
                             output_per_million="1",extra_upper_usd="0")

    def test_missing_balance(self):
        for q in (replace(self.quote, key_remaining_usd=None),
                  replace(self.quote, account_remaining_usd=None)):
            with self.assertRaises(BudgetDenied):
                self.dry(q)

    def test_account_cap(self):
        with self.assertRaises(BudgetDenied):
            self.dry(replace(self.quote, account_remaining_usd="0.001"))

    def test_key_cap(self):
        with self.assertRaises(BudgetDenied):
            self.dry(replace(self.quote, key_remaining_usd="0.001"))

    def test_stale_evidence(self):
        for delta in (-61, 60):
            q = replace(self.quote, observed_at=datetime.now(timezone.utc)+timedelta(seconds=delta))
            with self.assertRaises(BudgetDenied):
                self.dry(q)

    def test_naive_date(self):
        with self.assertRaises(BudgetDenied):
            self.dry(replace(self.quote, observed_at=datetime.now()))

    def test_disabled_provider(self):
        with self.assertRaises(BudgetDenied):
            self.dry(replace(self.quote, enabled=False))

    def test_unauthorized(self):
        with self.assertRaises(BudgetDenied):
            self.dry(authorized=False)

    def test_no_reservation(self):
        before = self.budget.status()
        result = self.dry()
        self.assertTrue(result["simulation"])
        self.assertFalse(result["provider_verified"])
        self.assertFalse(result["reserved"])
        self.assertEqual(self.budget.status(), before)

    def test_pending_blocks_preview(self):
        self.budget.reserve(100, authorized=True, provider_remaining=TOTAL)
        with self.assertRaises(BudgetDenied):
            self.dry()

    def test_stop_persistent(self):
        self.budget.stop()
        another = Budget(self.path)
        self.assertTrue(another.status()["stopped"])
        with self.assertRaises(BudgetDenied):
            another.reserve(100, authorized=True, provider_remaining=TOTAL)
        with self.assertRaises(BudgetDenied):
            self.dry()

    def test_stop_after_reservation(self):
        identifier = self.budget.reserve(100, authorized=True, provider_remaining=TOTAL)
        self.budget.check_dispatch(identifier)
        self.budget.stop()
        with self.assertRaises(BudgetDenied):
            self.budget.check_dispatch(identifier)
        self.budget.reconcile(identifier, 50)
        self.assertTrue(self.budget.status()["stopped"])

    def test_dispatch_unknown(self):
        with self.assertRaises(BudgetDenied):
            self.budget.check_dispatch("unknown")

    def test_daily_preview(self):
        identifier = self.budget.reserve(DAILY, authorized=True, provider_remaining=TOTAL)
        self.budget.reconcile(identifier, DAILY)
        with self.assertRaises(BudgetDenied):
            self.dry()
