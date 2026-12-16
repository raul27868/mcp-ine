from datetime import datetime, timezone, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import sqlite3
import unittest

from backend.security.budget import Budget, BudgetDenied
from experiments import agent_production_gate as gate
from experiments import agent_production_rehearsal as review


class ProductionGateTests(unittest.TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        gate._fixture_ledger(self.root)

    def permit(self, payloads=None, **changes):
        now=datetime.now(timezone.utc)
        kwargs=dict(observed_at=now,metadata_started_at=now,confirmation=gate.TRIAL_CONFIRM)
        kwargs.update(changes)
        return gate.permission(payloads if payloads is not None else gate._fixture_payloads(),**kwargs)

    def test_inspection_read_only(self):
        path=self.root/gate.DATABASE
        fingerprint=review._fingerprint(path)
        self.assertEqual(gate.inspect(self.root)["schema_version"],0)
        self.assertEqual(fingerprint,review._fingerprint(path))

    def test_migration_private_backup(self):
        result=gate.migrate(self.root,gate.MIGRATE_CONFIRM)
        self.assertEqual(result["scope_state"],"fresh")
        self.assertTrue(result["stopped"])
        self.assertTrue(result["scope_stopped"])
        with sqlite3.connect(self.root/gate.BACKUP) as backup:
            self.assertEqual(review._legacy_rows(backup)[0][-1],960)
        self.assertEqual((self.root/gate.BACKUP).stat().st_mode & 0o777,0o600)
        self.assertEqual(Budget(self.root/gate.DATABASE).status()["spent_nano_usd"],960)

    def test_no_confirmation(self):
        with self.assertRaises(BudgetDenied):
            gate.migrate(self.root,"")
        self.assertFalse((self.root/gate.BACKUP).exists())

    def test_no_overwrite(self):
        gate.migrate(self.root,gate.MIGRATE_CONFIRM)
        with self.assertRaises(BudgetDenied):
            gate.migrate(self.root,gate.MIGRATE_CONFIRM)

    def test_existing_backup_blocks(self):
        (self.root/gate.BACKUP).touch()
        with self.assertRaises(BudgetDenied):
            gate.migrate(self.root,gate.MIGRATE_CONFIRM)
        self.assertEqual(gate.inspect(self.root)["schema_version"],0)

    def test_wrong_history_blocks(self):
        with Budget(self.root/gate.DATABASE).transaction() as db:
            db.execute("UPDATE calls SET actual=961")
        with self.assertRaises(BudgetDenied):
            gate.migrate(self.root,gate.MIGRATE_CONFIRM)

    def test_permission_requires_specific_consent(self):
        with self.assertRaises(BudgetDenied):
            self.permit(confirmation="CONFIRMO 0.01 USD")

    def test_stale_manual_confirmation(self):
        with self.assertRaises(BudgetDenied):
            self.permit(observed_at=datetime.now(timezone.utc)-timedelta(seconds=61))

    def test_stale_metadata(self):
        with self.assertRaises(BudgetDenied):
            self.permit(metadata_started_at=datetime.now(timezone.utc)-timedelta(seconds=61))

    def test_rate_change_denied(self):
        p=gate._fixture_payloads()
        p[2]["data"]["endpoints"][0]["pricing"]["completion"]="0.000000145"
        with self.assertRaises(BudgetDenied):
            self.permit(p)

    def test_explicit_smaller_prompt_limit_denied(self):
        p=gate._fixture_payloads()
        p[2]["data"]["endpoints"][0]["max_prompt_tokens"]=10000
        with self.assertRaises(BudgetDenied):
            self.permit(p)

    def test_key_usage_change_denied(self):
        p=gate._fixture_payloads()
        p[0]["data"]["usage"]="0.00000097"
        with self.assertRaises(BudgetDenied):
            self.permit(p)

    def test_grant_single_use(self):
        gate.migrate(self.root,gate.MIGRATE_CONFIRM)
        permit=self.permit()
        with gate._ProductionLease(self.root,permit):
            with self.assertRaises(BudgetDenied):
                gate._ProductionLease(self.root,permit)
        with self.assertRaises(BudgetDenied):
            gate._ProductionLease(self.root,permit)
        self.assertEqual(gate.inspect(self.root)["scope_state"],"closed")

    def test_manual_stop_revokes_fresh(self):
        gate.migrate(self.root,gate.MIGRATE_CONFIRM)
        Budget(self.root/gate.DATABASE).stop()
        with self.assertRaises(BudgetDenied):
            gate._ProductionLease(self.root,self.permit())

    def test_demo(self):
        result=gate.demo()
        self.assertEqual(result["matched"],result["scenarios"])
        self.assertEqual(result["real_llm_calls"],0)
        self.assertFalse(result["real_ledger_used"])
