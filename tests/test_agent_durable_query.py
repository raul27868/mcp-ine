import sqlite3
import unittest
from datetime import datetime, timezone, timedelta
from unittest.mock import patch

from backend.security.budget import BudgetDenied
from experiments import agent_durable_query as d
from experiments import agent_query_budget as a


class DurableTests(unittest.TestCase):
    def setUp(self):
        self.f = d.Fixture()
        self.addCleanup(self.f.temp.cleanup)

    def test_migration_preserves_history_and_stop(self):
        with self.f.lease() as lease:
            x = lease.status()
            self.assertEqual(x["migration_version"], 1)
            self.assertEqual(x["spent_nano_usd"], 960)
            self.assertEqual(x["scope_state"], "fresh")
            self.assertTrue(x["stopped"])
            self.assertTrue(x["scope_stopped"])
            with lease.budget.transaction() as db:
                rows = db.execute("SELECT * FROM calls").fetchall()
            with self.f.source.transaction() as db:
                self.assertEqual(rows, db.execute("SELECT * FROM calls").fetchall())
                self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0],0)

    def test_migration_transaction_rolls_back(self):
        # The synthetic original is still v0 and stopped. Failure after DDL
        # must leave its schema/history unchanged, even in the migration rehearsal.
        def fail(db):
            db.execute("CREATE TABLE partial_fixture (id INTEGER)")
            raise sqlite3.OperationalError("fixture failure")
        with patch.object(a,"initialize_journal",side_effect=fail):
            with self.assertRaises(sqlite3.OperationalError):
                d._migrate(self.f.source,self.f.nonce)
        with self.f.source.transaction() as db:
            self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0],0)
            self.assertIsNone(db.execute("SELECT name FROM sqlite_master WHERE name='partial_fixture'").fetchone())
        self.assertEqual(self.f.source.status(),{"spent_nano_usd":960,"reserved_nano_usd":0,"stopped":True})

    def test_recovery_cost_mismatch_retains_reservation(self):
        d.child(self.f,"anchored")
        with self.f.lease() as lease:
            with lease.budget.transaction() as db:
                rid=db.execute("SELECT id FROM journal").fetchone()[0]
            _,g=a.fixture("interpret")
            g["data"]["total_cost"]="0.000060001"
            outcome=lease.recover(rid,g)
            self.assertFalse(outcome["proposal_may_continue"])
            self.assertEqual(lease.status()["reserved_nano_usd"],410000)
            self.assertTrue(lease.status()["scope_stopped"])

    def test_second_grant_denied(self):
        with self.f.lease(grant=True) as lease:
            self.assertTrue(lease.status()["stopped"])
            self.assertFalse(lease.status()["scope_stopped"])
        self.assertTrue(d.denied_grant(self.f))

    def test_ungranted_reservation_denied(self):
        with self.f.lease() as lease:
            with self.assertRaises(BudgetDenied):
                a.reserve(lease,"interpret")
            self.assertEqual(lease.status()["reservations"],0)

    def test_same_process_lock(self):
        with self.f.lease(grant=True):
            with self.assertRaisesRegex(BudgetDenied,"lease_busy"):
                self.f.lease(grant=True)

    def test_child_lock(self):
        with self.f.lease(grant=True):
            d.child(self.f,"contend")

    def test_duplicate_marker_stops(self):
        with self.f.lease(grant=True) as lease:
            rid,_ = a.reserve(lease,"interpret")
            lease.mark_attempted(rid)
            with self.assertRaises(BudgetDenied):
                lease.mark_attempted(rid)
            x = lease.status()
            self.assertEqual(x["post_markers"],1)
            self.assertTrue(x["scope_stopped"])
            self.assertEqual(x["pending_state"],"uncertain")

    def test_expired_grant_before_marker(self):
        with self.f.lease(grant=True) as lease:
            rid,_ = a.reserve(lease,"interpret")
            with lease.budget.transaction() as db:
                db.execute("UPDATE fixture_scope SET expires_at=?",((datetime.now(timezone.utc)-timedelta(seconds=1)).isoformat(),))
            with self.assertRaises(BudgetDenied):
                lease.mark_attempted(rid)
            self.assertEqual(lease.status()["post_markers"],0)
            self.assertTrue(lease.status()["scope_stopped"])

    def test_stale_quote_marker(self):
        with self.f.lease(grant=True) as lease:
            rid,_=a.reserve(lease,"interpret")
            with lease.budget.transaction() as db:
                db.execute("UPDATE journal SET quote_time=?",((datetime.now(timezone.utc)-timedelta(minutes=5)).isoformat(),))
            with self.assertRaises(BudgetDenied):
                lease.mark_attempted(rid)
            self.assertEqual(lease.status()["post_markers"],0)

    def test_crash_reserved(self):
        d.child(self.f,"reserved")
        with self.f.lease() as lease:
            x=lease.status()
            self.assertEqual(x["pending_state"],"blocked_before_attempt")
            self.assertEqual(x["reserved_nano_usd"],410000)
            self.assertEqual(x["post_markers"],0)
        self.assertTrue(d.denied_grant(self.f))

    def test_crash_uncommitted_marker(self):
        d.child(self.f,"uncommitted")
        with self.f.lease() as lease:
            self.assertEqual(lease.status()["post_markers"],0)
            self.assertEqual(lease.status()["pending_state"],"blocked_before_attempt")

    def test_crash_attempt_without_anchor(self):
        d.child(self.f,"attempted")
        with self.f.lease() as lease:
            with lease.budget.transaction() as db:
                rid=db.execute("SELECT id FROM journal").fetchone()[0]
            _,g=a.fixture("interpret")
            with self.assertRaisesRegex(BudgetDenied,"no_corroboration_anchor"):
                lease.recover(rid,g)
            self.assertEqual(lease.status()["reserved_nano_usd"],410000)

    def test_crash_anchor_recover_without_resume(self):
        d.child(self.f,"anchored")
        with self.f.lease() as lease:
            with lease.budget.transaction() as db:
                rid=db.execute("SELECT id FROM journal").fetchone()[0]
            _,g=a.fixture("interpret")
            result=lease.recover(rid,g)
            self.assertFalse(result["proposal_may_continue"])
            self.assertEqual(lease.status()["spent_nano_usd"],60960)
            self.assertEqual(lease.status()["reserved_nano_usd"],0)
            with self.assertRaises(BudgetDenied):
                lease.recover(rid,g)
        self.assertTrue(d.denied_grant(self.f))

    def test_crash_after_settlement(self):
        d.child(self.f,"settled")
        with self.f.lease() as lease:
            self.assertEqual(lease.status()["settled_calls"],1)
            self.assertEqual(lease.status()["spent_nano_usd"],60960)
        self.assertTrue(d.denied_grant(self.f))

    def test_reservation_atomic_on_insert_failure(self):
        with self.f.lease(grant=True) as lease:
            with lease.budget.transaction() as db:
                db.execute("CREATE TRIGGER reject_reservation BEFORE INSERT ON journal BEGIN SELECT RAISE(ABORT,'fixture_failure'); END")
            with self.assertRaises(sqlite3.IntegrityError):
                a.reserve(lease,"interpret")
            x=lease.status()
            self.assertEqual(x["reserved_nano_usd"],0)
            self.assertEqual(x["reservations"],0)
            self.assertTrue(x["scope_stopped"])

    def test_settlement_atomic_on_journal_failure(self):
        with self.f.lease(grant=True) as lease:
            rid,_=a.reserve(lease,"interpret")
            lease.mark_attempted(rid)
            c,g=a.fixture("interpret")
            lease.record_completion(rid,c,semantic_valid=True)
            with lease.budget.transaction() as db:
                db.execute("CREATE TRIGGER reject_settlement BEFORE UPDATE ON journal WHEN NEW.settled_at IS NOT NULL BEGIN SELECT RAISE(ABORT,'fixture_failure'); END")
            with self.assertRaises(sqlite3.IntegrityError):
                lease.settle(rid,g)
            x=lease.status()
            self.assertEqual(x["spent_nano_usd"],960)
            self.assertEqual(x["reserved_nano_usd"],410000)
            self.assertEqual(x["pending_state"],"uncertain")
            with lease.budget.transaction() as db:
                db.execute("DROP TRIGGER reject_settlement")
            self.assertFalse(lease.recover(rid,g)["proposal_may_continue"])

    def test_invalid_nonce_rejected(self):
        with self.assertRaisesRegex(BudgetDenied,"not_fixture"):
            d._Lease(self.f.root,"incorrect",grant=True)
        with self.f.lease() as lease:
            self.assertEqual(lease.status()["scope_state"],"fresh")

    def test_symlink_rejected(self):
        path=self.f.root/d.DB_NAME
        path.rename(self.f.root/"renamed.sqlite")
        path.symlink_to(self.f.root/"renamed.sqlite")
        with self.assertRaises(BudgetDenied):
            self.f.lease()

    def test_closed_handle_denied(self):
        lease=self.f.lease(grant=True)
        lease.close()
        with self.assertRaises(BudgetDenied):
            a.reserve(lease,"interpret")

    def test_legacy_stop_required(self):
        with self.f.lease(grant=True) as lease:
            rid,_=a.reserve(lease,"interpret")
            with lease.budget.transaction() as db:
                db.execute("UPDATE control SET stopped=0")
            with self.assertRaises(BudgetDenied):
                lease.mark_attempted(rid)
            self.assertEqual(lease.status()["post_markers"],0)

    def test_demo_matches(self):
        result=d.demo()
        self.assertEqual(result["scenarios"],6)
        self.assertEqual(result["matched"],6)
        self.assertFalse(result["real_ledger_used"])
        self.assertEqual(result["network_calls"],0)
        self.assertFalse(result["spending_authorized"])
