import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from backend.security.budget import Budget
from experiments.openrouter_first_call import MODEL, ROUTE, RESERVATION
from experiments.openrouter_first_live import REPORT
from experiments.openrouter_first_reconcile import RECOVERY, reconcile

class RecoverTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.budget = Budget(self.folder / "budget.sqlite")
        self.rid = self.budget.reserve(RESERVATION, authorized=True, provider_remaining=RESERVATION)
        self.budget.stop()
        self.original = {"mode":"real-private-one-shot","status":"uncertain_stopped","http_status":404,
                         "post_attempts":1,"model":MODEL,"requested_route":ROUTE,
                         "reservation_nano_usd":RESERVATION,"reservation_id":self.rid,
                         "generation_id":"gen-fictional-recovery","reported_cost_nano_usd":960}
        self.write_original()
        self.data = {"id":"gen-fictional-recovery","model":MODEL+"-20990101","provider_name":"Darkbloom",
                     "is_byok":False,"total_cost":"0.000000960","tokens_prompt":5,"tokens_completion":1,
                     "native_tokens_prompt":28,"native_tokens_completion":2,"finish_reason":"stop",
                     "native_tokens_reasoning":0}
        self.lookup = Mock(side_effect=lambda _:{"data":self.data})

    def write_original(self):
        p = self.folder / REPORT
        p.write_text(json.dumps(self.original))
        p.chmod(0o600)

    def recover(self):
        return reconcile(self.folder,lookup=self.lookup)

    def test_settle_stays_stopped(self):
        before=(self.folder/REPORT).read_bytes()
        r=self.recover()
        self.assertEqual(r["status"],"settled_stopped")
        self.assertEqual(r["ledger"],{"spent_nano_usd":960,"reserved_nano_usd":0,"stopped":True})
        self.assertEqual(r["post_attempts"],0)
        self.assertIsNone(r["answer_ok"])
        self.assertIn("returned_model_id_differs",r["issues"])
        self.assertEqual((self.folder/REPORT).read_bytes(),before)
        self.assertEqual(json.loads((self.folder/RECOVERY).read_text()),r)
        self.assertEqual((self.folder/RECOVERY).stat().st_mode & 0o777,0o600)
        self.lookup.assert_called_once_with("gen-fictional-recovery")

    def test_second_blocked(self):
        self.recover()
        self.assertEqual(self.recover()["status"],"blocked")
        self.assertEqual(self.lookup.call_count,1)

    def test_mismatch_keeps_reservation(self):
        self.data["total_cost"]="0.000000961"
        self.assertEqual(self.recover()["status"],"blocked")
        self.assertEqual(self.budget.status()["reserved_nano_usd"],RESERVATION)
        self.assertFalse((self.folder/RECOVERY).exists())

    def test_wrong_id_keeps_reservation(self):
        self.data["id"]="gen-other"
        self.assertEqual(self.recover()["status"],"blocked")
        self.assertEqual(self.budget.status()["reserved_nano_usd"],RESERVATION)

    def test_byok_unknown_blocks(self):
        self.data["is_byok"]=None
        self.assertEqual(self.recover()["status"],"blocked")
        self.assertTrue(self.budget.status()["stopped"])

    def test_reservation_id_mismatch(self):
        self.original["reservation_id"]="0"*32
        self.write_original()
        self.assertEqual(self.recover()["status"],"blocked")
        self.lookup.assert_not_called()

    def test_no_original_reported_cost(self):
        self.original["reported_cost_nano_usd"]=None
        self.write_original()
        self.assertEqual(self.recover()["status"],"blocked")
        self.lookup.assert_not_called()

    def test_insecure_original(self):
        (self.folder/REPORT).chmod(0o644)
        self.assertEqual(self.recover()["status"],"blocked")
        self.lookup.assert_not_called()

    def test_no_404(self):
        self.original["http_status"]=500
        self.write_original()
        self.assertEqual(self.recover()["status"],"blocked")
        self.lookup.assert_not_called()

    def test_ledger_not_stopped(self):
        with self.budget.transaction() as db:
            db.execute("UPDATE control SET stopped=0 WHERE id=1")
        self.assertEqual(self.recover()["status"],"blocked")
        self.lookup.assert_not_called()

    def test_generation_failure(self):
        self.lookup.side_effect=TimeoutError()
        self.assertEqual(self.recover()["status"],"blocked")
        self.assertEqual(self.budget.status()["reserved_nano_usd"],RESERVATION)

    def test_existing_recovery_report_blocks(self):
        (self.folder/RECOVERY).write_text("{}")
        self.assertEqual(self.recover()["status"],"blocked")
        self.lookup.assert_not_called()

    def test_real_post_not_called(self):
        key=self.folder/"openrouter.key"
        key.write_text("fictional-key")
        key.chmod(0o600)
        with patch("experiments.openrouter_first_live.LiveProtocol.post_once",side_effect=AssertionError), \
             patch("experiments.openrouter_first_live.LiveProtocol.generation",return_value={"data":self.data}) as get:
            self.assertEqual(reconcile(self.folder)["status"],"settled_stopped")
        get.assert_called_once_with("gen-fictional-recovery")
