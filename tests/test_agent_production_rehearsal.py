import os
import sqlite3
import tempfile
import threading
import unittest
from contextlib import closing
from datetime import date
from pathlib import Path
from unittest.mock import patch, Mock

from backend.security.budget import Budget, BudgetDenied
from backend.llm.openrouter import ProviderError,get_json
from backend.llm.agent_transport import verified_connection
from experiments import agent_production_rehearsal as d
from experiments import agent_durable_query as durable
from experiments import agent_query_budget as accounting
from experiments import agent_live_readiness as readiness


class SourceTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.path=self.root/"budget.sqlite"
        self.budget=Budget(self.path)
        with self.budget.transaction() as db:
            db.execute("INSERT INTO calls VALUES (?,?,?,?)",("private-history",date.today().isoformat(),10000000,960))
            db.execute("UPDATE control SET stopped=1")

    def test_actual_shape_read_only_copy(self):
        original=self.path.read_bytes()
        report=d.rehearse(self.path,fictional=False)
        self.assertEqual(self.path.read_bytes(),original)
        self.assertEqual(report["matched"],8)
        self.assertTrue(report["production_ledger_read"])
        self.assertFalse(report["production_ledger_migrated"])
        self.assertFalse(report["production_permission_created"])
        self.assertFalse(report["real_ledger_modified"])
        self.assertNotIn("private-history",str(report))
        self.assertEqual(list(self.root.iterdir()),[self.path])

    def test_demo_matches(self):
        with patch("http.client.HTTPSConnection",side_effect=AssertionError("network forbidden")):
            x=d.demo()
        self.assertEqual(x["matched"],8)
        self.assertFalse(x["production_ledger_read"])
        self.assertEqual(x["network_calls"],0)
        self.assertFalse(x["live_ready"])

    def test_pending_source_denied(self):
        with self.budget.transaction() as db:
            db.execute("UPDATE calls SET actual=NULL")
        with self.assertRaises(BudgetDenied): d.rehearse(self.path,fictional=False)

    def test_unstopped_source_denied(self):
        with self.budget.transaction() as db:
            db.execute("UPDATE control SET stopped=0")
        with self.assertRaises(BudgetDenied): d.rehearse(self.path,fictional=False)

    def test_unexpected_amount_denied(self):
        with self.budget.transaction() as db:
            db.execute("UPDATE calls SET actual=961")
        with self.assertRaises(BudgetDenied): d.rehearse(self.path,fictional=False)

    def test_extra_schema_denied(self):
        with self.budget.transaction() as db:
            db.execute("CREATE TABLE unexpected (x INTEGER)")
        with self.assertRaises(BudgetDenied): d.rehearse(self.path,fictional=False)

    def test_nonlegacy_version_denied(self):
        with self.budget.transaction() as db:
            db.execute("PRAGMA user_version=1")
        with self.assertRaises(BudgetDenied): d.rehearse(self.path,fictional=False)

    def test_wal_rejected(self):
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("PRAGMA journal_mode=WAL")
        with self.assertRaises(BudgetDenied): d.rehearse(self.path,fictional=False)

    def test_sidecar_rejected(self):
        (self.root/"budget.sqlite-journal").touch()
        with self.assertRaises(BudgetDenied): d.rehearse(self.path,fictional=False)

    def test_missing_source_never_created(self):
        path=self.root/"absent.sqlite"
        with self.assertRaises(OSError): d.rehearse(path,fictional=False)
        self.assertFalse(path.exists())

    def test_symlink_rejected(self):
        path=self.root/"linked.sqlite"
        path.symlink_to(self.path)
        with self.assertRaises(OSError): d.rehearse(path,fictional=False)

    def test_insecure_permissions_rejected(self):
        self.path.chmod(0o644)
        with self.assertRaises(BudgetDenied): d.rehearse(self.path,fictional=False)

    def test_manual_stop_during_mock_post_serialized(self):
        with durable.Fixture(route_kind="candidate-labels") as f, f.lease(grant=True) as lease:
            other=Budget(lease.budget.path)
            import hashlib
            payload=b"{}"
            rid,_=accounting.reserve(lease,"interpret",quote=accounting.quote(model=durable.CANDIDATE.requested_model),
                                      request_hash=hashlib.sha256(payload).hexdigest())
            started=threading.Event()
            done=threading.Event()
            errors=[]
            def stop():
                started.set()
                try: other.stop()
                except Exception as exc: errors.append(type(exc).__name__)
                finally: done.set()
            def send(body):
                thread.start()
                self.assertTrue(started.wait(1))
                self.assertFalse(done.wait(.05))
                return "mock response"
            thread=threading.Thread(target=stop)
            try:
                self.assertEqual(lease.dispatch(rid,payload,send),"mock response")
            finally:
                thread.join(30)
            self.assertTrue(done.is_set())
            self.assertFalse(errors)
            self.assertEqual(lease.status()["pending_state"],"uncertain")
            with self.assertRaises(BudgetDenied):
                lease.mark_attempted(rid)


class MetadataTests(unittest.TestCase):
    def test_verified_factory_no_socket(self):
        with patch.dict(os.environ,{},clear=True),patch("http.client.HTTPSConnection") as ctor:
            verified_connection("openrouter.ai",timeout=10)
        import ssl
        ctx=ctor.call_args.kwargs["context"]
        self.assertTrue(ctx.check_hostname)
        self.assertEqual(ctx.verify_mode,ssl.CERT_REQUIRED)
        self.assertEqual(ctor.call_args.args,("openrouter.ai",))

    def test_wrong_host_and_timeout_rejected(self):
        with patch("http.client.HTTPSConnection") as conn:
            for host,timeout in (("bad.example",10),("openrouter.ai",16),("openrouter.ai",0)):
                with self.assertRaises(ProviderError): verified_connection(host,timeout=timeout)
            conn.assert_not_called()

    def test_ssl_keylog_rejected(self):
        with patch.dict(os.environ,{"SSLKEYLOGFILE":"ignored"}),patch("http.client.HTTPSConnection") as conn:
            with self.assertRaises(ProviderError): verified_connection("openrouter.ai",timeout=10)
            conn.assert_not_called()

    def test_readonly_factory_cannot_send_post(self):
        with patch("backend.llm.openrouter.http.client.HTTPSConnection") as conn:
            with self.assertRaises(ProviderError): get_json("chat/completions","fixture",connection_factory=verified_connection)
            conn.assert_not_called()

    def test_metadata_get_only(self):
        payloads=readiness.fixtures()
        with patch.object(d,"read_key",return_value="fixture"),patch.object(d,"get_json",side_effect=payloads) as get:
            r=d.metadata()
        self.assertEqual([x.args[0] for x in get.call_args_list],["key","models","endpoints"])
        self.assertTrue(all(x.kwargs["connection_factory"] is verified_connection for x in get.call_args_list))
        self.assertFalse(r["spending_authorized"])
        self.assertFalse(r["production_permission_created"])
        self.assertFalse(r["live_ready"])

    def test_rate_snapshot_exact_and_changed(self):
        payloads=readiness.fixtures()
        row=payloads[2]["data"]["endpoints"][0]
        row["pricing"]=dict(d.OBSERVED_RATES)
        self.assertTrue(d.inspect_metadata(payloads)["d2_checks"]["historical_rate_fields_and_values_match"])
        row["pricing"]["request"]="0"
        self.assertFalse(d.inspect_metadata(payloads)["d2_checks"]["historical_rate_fields_and_values_match"])

    def test_metadata_never_ready_even_known_rates(self):
        payloads=readiness.fixtures()
        payloads[2]["data"]["endpoints"][0]["pricing"]=dict(d.OBSERVED_RATES)
        r=d.inspect_metadata(payloads)
        self.assertTrue(r["manual_workspace_check_required"])
        self.assertTrue(r["residual_risk_acceptance_required"])
        self.assertFalse(r["maximum_real_cost_verified"])
        self.assertFalse(r["live_ready"])
