from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch
from contextlib import closing
import sqlite3

from backend.security.budget import BudgetDenied
from experiments import agent_fourth_diagnostics as diag
from experiments import agent_fourth_query as fourth
from experiments import agent_durable_query as durable
from experiments import agent_production_gate as gate
from experiments import agent_first_query as first
from test_agent_fourth_query import fixture, permission


class FourthDiagnosticsTests(unittest.TestCase):
    def setUp(self):
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        fixture(self.root)
        fourth.migrate(self.root,fourth.MIGRATE)

    def ambiguous(self):
        p=permission()
        with fourth.FourthLease(self.root,p) as lease:
            rid,_=durable.accounting.reserve(lease,"interpret",quote=p.quote,input_bound=16000,output_bound=1500)
            lease.mark_attempted(rid)

    def payload(self,usage):
        p=gate._fixture_payloads()[0]
        p["data"]["usage"]=usage
        return p

    def test_fresh_denied_before_lookup(self):
        get=Mock()
        with self.assertRaises(BudgetDenied): diag.diagnose(self.root,get)
        get.assert_not_called()

    def test_ambiguous_snapshot_read_only(self):
        self.ambiguous()
        r=diag.diagnose(self.root)
        self.assertEqual(r["ledger"]["reserved_nano_usd"],1500000)
        self.assertEqual(r["ledger"]["spent_nano_usd"],111960)
        self.assertTrue(r["timeline"][0]["marker_without_anchor"])
        self.assertFalse(r["reconciliation"]["recoverable_anchor"])
        self.assertEqual(r["network_calls"],0)
        self.assertTrue(r["ledger_unchanged"])

    def test_equal_aggregate_not_release(self):
        self.ambiguous()
        get=Mock(return_value=self.payload("0.000111960"))
        r=diag.diagnose(self.root,get)
        get.assert_called_once_with()
        a=r["reconciliation"]["aggregate_usage"]
        self.assertEqual(a["relation"],"matches_settled_only")
        self.assertFalse(a["proves_no_pending_charge"])
        self.assertFalse(a["settlement_authorized"])
        self.assertEqual(fourth.inspect(self.root)["reserved_nano_usd"],1500000)

    def test_positive_delta_not_attribution(self):
        a=diag.compare_usage(self.payload("0.000141960"),111960,1500000)
        self.assertEqual(a["delta_vs_settled_nano_usd"],30000)
        self.assertEqual(a["relation"],"positive_within_reservation")
        self.assertFalse(a["proves_pending_charge"])

    def test_negative_and_large_delta(self):
        for usage,relation in [("0.0001","below_settled"),("0.002","above_reserved")]:
            self.assertEqual(diag.compare_usage(self.payload(usage),111960,1500000)["relation"],relation)

    def test_renewing_key_rejected(self):
        p=self.payload("0.000111960")
        p["data"]["limit_reset"]="daily"
        with self.assertRaises(BudgetDenied): diag.compare_usage(p,111960,1500000)

    def test_timing_at_marker(self):
        self.ambiguous()
        with closing(sqlite3.connect(self.root/gate.DATABASE)) as db:
            db.execute("UPDATE query_scope SET granted_at='2026-01-01T00:00:10+00:00', expires_at='2026-01-01T00:01:40+00:00'")
            db.execute("UPDATE journal SET quote_time='2026-01-01T00:00:00+00:00', created='2026-01-01T00:00:55+00:00', attempted='2026-01-01T00:00:56+00:00'")
            db.commit()
        t=diag.diagnose(self.root)["timeline"][0]
        self.assertEqual(t["maximum_metadata_window_left_at_marker_s"],4)
        self.assertEqual(t["scope_window_left_at_marker_s"],44)
        self.assertIsNone(t["marker_to_completion_s"])

    def test_recover_no_anchor_no_get(self):
        self.ambiguous()
        get=Mock()
        r=first._recover(self.root,lookup=get,lease_factory=fourth.FourthLease)
        self.assertEqual(r["status"],"ambiguous_without_recoverable_anchor")
        get.assert_not_called()
        self.assertEqual(r["ledger"]["reserved_nano_usd"],1500000)

    def test_ledger_modified_during_get_denied(self):
        self.ambiguous()
        def get():
            with closing(sqlite3.connect(self.root/gate.DATABASE)) as db:
                db.execute("UPDATE journal SET issues='[]'")
                db.commit()
            return self.payload("0.000111960")
        with self.assertRaises(BudgetDenied): diag.diagnose(self.root,get)
