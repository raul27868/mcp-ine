import asyncio
import sqlite3
import unittest

from backend.security.budget import BudgetDenied, DAILY
from experiments import agent_timing_rehearsal as timing
from experiments import agent_query_budget as accounting
from experiments import agent_metadata_adaptation as adapted


class TimingTests(unittest.TestCase):
    def run_case(self,case):
        return asyncio.run(timing.run(case))

    def test_complete_beyond_old_deadline(self):
        r=self.run_case("complete")
        self.assertEqual(r["status"],"answered")
        self.assertGreater(r["simulated_elapsed_s"],90)
        self.assertLess(r["simulated_elapsed_s"],180)
        self.assertEqual(r["refreshes"],6)
        self.assertEqual(r["post_fixture_calls"],6)
        self.assertEqual(r["mcp_fixture_calls"],5)
        self.assertEqual(r["fixture_ledger"]["reserved_nano_usd"],timing.HOLD)
        self.assertEqual(r["fixture_ledger"]["spent_nano_usd"],timing.HISTORY+6*33792)

    def test_margin_boundary(self):
        self.assertEqual(timing.admission(28,0,0,0)["evidence"],32)
        with self.assertRaises(BudgetDenied): timing.admission(28.001,0,0,0)
        with self.assertRaises(BudgetDenied): timing.admission(149,0,0,145)

    def test_invalid_clock(self):
        for args in [(1,0,0,2),(1,2,0,0),(float("nan"),0,0,0)]:
            with self.assertRaises(BudgetDenied): timing.admission(*args)

    def test_later_refresh_fails_closed(self):
        for name in ("later_usage_change","later_stale_evidence"):
            r=self.run_case(name)
            self.assertEqual(r["status"],"abstain")
            self.assertEqual(r["post_fixture_calls"],3)
            self.assertEqual(r["fixture_ledger"]["post_markers"],3)
            self.assertEqual(r["fixture_ledger"]["reserved_nano_usd"],timing.HOLD)

    def test_late_marker_never_emitted(self):
        r=self.run_case("late_before_marker")
        self.assertEqual(r["post_fixture_calls"],0)
        self.assertEqual(r["fixture_ledger"]["post_markers"],0)
        self.assertEqual(r["fixture_ledger"]["reserved_nano_usd"],2*timing.HOLD)

    def test_uncertain_new_post_preserves_both(self):
        r=self.run_case("ambiguous_post")
        self.assertEqual(r["post_fixture_calls"],1)
        self.assertEqual(r["fixture_ledger"]["reserved_nano_usd"],2*timing.HOLD)
        self.assertTrue(r["legacy_hold_preserved"])

    def test_late_settlement_not_continued(self):
        r=self.run_case("settlement_timeout")
        self.assertEqual(r["status"],"abstain")
        self.assertEqual(r["post_fixture_calls"],1)
        self.assertEqual(r["mcp_fixture_calls"],0)
        self.assertEqual(r["fixture_ledger"]["spent_nano_usd"],timing.HISTORY+33792)
        self.assertEqual(r["fixture_ledger"]["reserved_nano_usd"],timing.HOLD)

    def test_global_daily_hold_deducted(self):
        with timing.Fixture(timing.Clock(),"complete") as f:
            with f.lease(grant=True) as lease:
                with lease.budget.transaction() as db:
                    db.execute("UPDATE calls SET actual=? WHERE id!='fixture-legacy-uncertain'",(DAILY-timing.HOLD,))
                with self.assertRaises(BudgetDenied):
                    accounting.reserve(lease,"interpret",quote=accounting.quote(
                        model=adapted.ROUTE.requested_model))
            self.assertEqual(f.ledger.status()["reserved_nano_usd"],timing.HOLD)

    def test_hold_cannot_be_reconciled_by_generic_ledger(self):
        with timing.Fixture(timing.Clock(),"complete") as f:
            with self.assertRaises(sqlite3.IntegrityError):
                f.ledger.reconcile(timing.HOLD_ID,0)
            self.assertEqual(f.ledger.status()["reserved_nano_usd"],timing.HOLD)

    def test_hold_cannot_be_deleted(self):
        with timing.Fixture(timing.Clock(),"complete") as f:
            with self.assertRaises(sqlite3.IntegrityError):
                with f.ledger.transaction() as db:
                    db.execute("DELETE FROM calls WHERE id=?",(timing.HOLD_ID,))
            self.assertEqual(f.ledger.status()["reserved_nano_usd"],timing.HOLD)

    def test_all_scenarios(self):
        r=timing.demo()
        self.assertEqual(r["matched"],r["scenarios"])
        self.assertEqual(r["network_calls"],0)
        self.assertFalse(r["real_ledger_used"])
