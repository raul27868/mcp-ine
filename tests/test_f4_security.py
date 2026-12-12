import os
import tempfile
import unittest
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from backend.config import read_key
from backend.security.budget import Budget, BudgetDenied, DAILY

class SecurityTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.ledger = Budget(self.root / "budget.sqlite")

    def reserve(self, amount=100):
        return self.ledger.reserve(amount, authorized=True, provider_remaining=2_000_000_000)

    def test_key_private(self):
        p = self.root / "key"
        p.write_text("test-only-fake")
        p.chmod(0o600)
        self.assertEqual(read_key(p), "test-only-fake")
        p.chmod(0o644)
        with self.assertRaises(ValueError):
            read_key(p)

    def test_symlink(self):
        p = self.root / "key"
        p.symlink_to("/dev/null")
        with self.assertRaises(OSError):
            read_key(p)

    def test_disabled(self):
        with self.assertRaises(BudgetDenied):
            self.ledger.reserve(100, provider_remaining=100)

    def test_unknown_remaining(self):
        with self.assertRaises(BudgetDenied):
            self.ledger.reserve(100, authorized=True)

    def test_invalid_cost(self):
        for bad in (None, float("nan"), -1, 0, True):
            with self.assertRaises(BudgetDenied):
                self.reserve(bad)

    def test_daily_cap(self):
        i = self.reserve(DAILY)
        self.ledger.reconcile(i, DAILY)
        with self.assertRaises(BudgetDenied):
            self.reserve(1)

    def test_provider_cap(self):
        with self.assertRaises(BudgetDenied):
            self.ledger.reserve(100, authorized=True, provider_remaining=99)

    def test_pending_persists(self):
        i = self.reserve()
        other = Budget(self.root / "budget.sqlite")
        with self.assertRaises(BudgetDenied):
            other.reserve(1, authorized=True, provider_remaining=100)
        other.reconcile(i, 50)
        self.assertEqual(self.ledger.status()["spent_nano_usd"], 50)

    def test_overrun_stops(self):
        i = self.reserve()
        self.ledger.reconcile(i, 101)
        self.assertTrue(self.ledger.status()["stopped"])
        with self.assertRaises(BudgetDenied):
            self.reserve()

    def test_double_reconcile(self):
        i = self.reserve()
        self.ledger.reconcile(i, 0)
        with self.assertRaises(BudgetDenied):
            self.ledger.reconcile(i, 0)

    def test_concurrent(self):
        def attempt(_):
            try:
                self.reserve()
                return True
            except BudgetDenied:
                return False
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sum(pool.map(attempt, range(2))), 1)

    def test_ledger_permissions(self):
        self.assertEqual((self.root / "budget.sqlite").stat().st_mode & 0o777, 0o600)
