"""F4.4C.2 tests use only internally-created temporary SQLite."""
from datetime import datetime, timezone, timedelta
import unittest

from backend.security.budget import BudgetDenied
from experiments import agent_query_budget as app


class QueryBudgetTests(unittest.TestCase):
    def begin(self,ledger,stage="interpret",**changes):
        rid,maximum=app.reserve(ledger,stage,**changes)
        ledger.mark_attempted(rid)
        return rid,maximum

    def complete(self,ledger,stage="interpret",**changes):
        rid,maximum=self.begin(ledger,stage,**changes)
        c,g=app.fixture(stage)
        ledger.record_completion(rid,c,semantic_valid=True)
        return rid,ledger.settle(rid,g)

    def test_complete_query(self):
        result=app.demo()
        c=result["cases"]["complete_query"]["ledger"]
        self.assertEqual((c["spent_nano_usd"],c["reserved_nano_usd"],c["settled_calls"],c["post_markers"]),(360000,0,6,6))
        self.assertFalse(result["real_ledger_used"])
        self.assertFalse(result["maximum_real_cost_verified"])

    def test_private_temp_path_removed(self):
        with app.OfflineQueryBudget() as ledger:
            path=ledger.budget.path
            self.assertEqual(path.stat().st_mode & 0o777,0o600)
            self.assertEqual(path.parent.stat().st_mode & 0o777,0o700)
        self.assertFalse(path.exists())

    def test_reservation_and_journal_atomic(self):
        with app.OfflineQueryBudget() as ledger:
            rid,maximum=app.reserve(ledger,"interpret")
            with ledger.budget.transaction() as db:
                self.assertEqual(db.execute("SELECT reserved,actual FROM calls WHERE id=?",(rid,)).fetchone(),(maximum,None))
                self.assertEqual(db.execute("SELECT state FROM journal WHERE id=?",(rid,)).fetchone(),("reserved",))
            self.assertEqual(ledger.status()["post_markers"],0)

    def test_no_authorization(self):
        with app.OfflineQueryBudget() as ledger:
            with self.assertRaisesRegex(BudgetDenied,"simulation_not_authorized"):
                app.reserve(ledger,"interpret",simulated_authorization=False)
            self.assertEqual(ledger.status()["reservations"],0)

    def test_unknown_extra_fee(self):
        with app.OfflineQueryBudget() as ledger:
            with self.assertRaises(BudgetDenied): app.reserve(ledger,"interpret",quote=app.quote(extra_upper_usd=None))
            self.assertEqual(ledger.status()["reservations"],0)

    def test_stale_quote(self):
        with app.OfflineQueryBudget() as ledger:
            with self.assertRaises(BudgetDenied): app.reserve(ledger,"interpret",quote=app.quote(
                observed_at=datetime.now(timezone.utc)-timedelta(seconds=61)))

    def test_stale_before_marker(self):
        with app.OfflineQueryBudget() as ledger:
            rid,_=app.reserve(ledger,"interpret")
            with ledger.budget.transaction() as db:
                db.execute("UPDATE journal SET quote_time=?",((datetime.now(timezone.utc)-timedelta(seconds=61)).isoformat(),))
            with self.assertRaisesRegex(BudgetDenied,"stale_quote_before_marker"): ledger.mark_attempted(rid)
            self.assertEqual(ledger.status()["post_markers"],0)
            self.assertTrue(ledger.status()["stopped"])

    def test_quote_wrong_model(self):
        with app.OfflineQueryBudget() as ledger:
            with self.assertRaisesRegex(BudgetDenied,"fixture_model_mismatch"):
                app.reserve(ledger,"interpret",quote=app.quote(model="other/model"))

    def test_query_cost_cap(self):
        with app.OfflineQueryBudget(cap=450000) as ledger:
            self.complete(ledger)
            with self.assertRaisesRegex(BudgetDenied,"query_cost_limit"): app.reserve(ledger,"operations")
            self.assertEqual(ledger.status()["reservations"],1)

    def test_cumulative_token_cap(self):
        with app.OfflineQueryBudget(input_cap=2400) as ledger:
            self.complete(ledger)
            with self.assertRaisesRegex(BudgetDenied,"query_token_limit"): app.reserve(ledger,"operations")

    def test_initial_credit_floor(self):
        with app.OfflineQueryBudget() as ledger:
            self.complete(ledger,quote=app.quote(key_remaining_usd="0.00045",account_remaining_usd="0.00045"))
            with self.assertRaises(BudgetDenied): app.reserve(ledger,"operations",quote=app.quote())

    def test_wrong_order(self):
        with app.OfflineQueryBudget() as ledger:
            with self.assertRaisesRegex(BudgetDenied,"stage_or_call_limit"): app.reserve(ledger,"tables")

    def test_no_second_attempt(self):
        with app.OfflineQueryBudget() as ledger:
            rid,_=self.begin(ledger)
            with self.assertRaisesRegex(BudgetDenied,"attempt_already_started"): ledger.mark_attempted(rid)
            with self.assertRaises(BudgetDenied): app.reserve(ledger,"operations")
            self.assertEqual(ledger.status()["post_markers"],1)

    def test_stop_before_attempt(self):
        with app.OfflineQueryBudget() as ledger:
            rid,_=app.reserve(ledger,"interpret");ledger.budget.stop()
            with self.assertRaisesRegex(BudgetDenied,"ledger_stopped"): ledger.mark_attempted(rid)
            self.assertEqual(ledger.status()["post_markers"],0)

    def test_uncertain_without_id(self):
        with app.OfflineQueryBudget() as ledger:
            rid,maximum=self.begin(ledger);ledger.uncertain(rid)
            with self.assertRaisesRegex(BudgetDenied,"no_corroboration_anchor"): ledger.recover(rid,app.fixture("interpret")[1])
            self.assertEqual(ledger.status()["reserved_nano_usd"],maximum)
            self.assertTrue(ledger.status()["stopped"])

    def test_delayed_recovery_not_restart(self):
        with app.OfflineQueryBudget() as ledger:
            rid,_=self.begin(ledger);c,g=app.fixture("interpret")
            ledger.record_completion(rid,c,semantic_valid=True);ledger.uncertain(rid,"lookup_unavailable")
            # New SQLite connection reads durable evidence, not the completion object.
            del c
            result=ledger.recover(rid,g)
            self.assertEqual(result["status"],"settled_stopped")
            self.assertEqual(ledger.status()["reserved_nano_usd"],0)
            self.assertTrue(ledger.status()["stopped"])
            with self.assertRaises(BudgetDenied): app.reserve(ledger,"operations")
            with self.assertRaises(BudgetDenied): ledger.recover(rid,g)

    def test_exact_cost_mismatch_same_rounded_nano(self):
        with app.OfflineQueryBudget() as ledger:
            rid,maximum=self.begin(ledger);c,g=app.fixture("interpret",cost="0.0000000001")
            g["data"]["total_cost"]="0.0000000002"
            ledger.record_completion(rid,c,semantic_valid=True)
            self.assertEqual(ledger.settle(rid,g)["status"],"uncertain_stopped")
            self.assertEqual(ledger.status()["reserved_nano_usd"],maximum)

    def test_byok_and_wrong_id_uncertain(self):
        for key,value in (("id","gen-other"),("is_byok",True)):
            with app.OfflineQueryBudget() as ledger:
                rid,_=self.begin(ledger);c,g=app.fixture("interpret");g["data"][key]=value
                ledger.record_completion(rid,c,semantic_valid=True)
                self.assertEqual(ledger.settle(rid,g)["status"],"uncertain_stopped")

    def test_overrun_debited(self):
        with app.OfflineQueryBudget() as ledger:
            rid,_=self.begin(ledger);c,g=app.fixture("interpret",cost="0.0005")
            ledger.record_completion(rid,c,semantic_valid=True)
            result=ledger.settle(rid,g)
            self.assertEqual(result["status"],"settled_stopped")
            self.assertEqual(ledger.status()["spent_nano_usd"],500000)

    def test_bad_semantic_charged_not_released(self):
        with app.OfflineQueryBudget() as ledger:
            rid,_=self.begin(ledger);c,g=app.fixture("interpret")
            ledger.record_completion(rid,c,semantic_valid=False)
            result=ledger.settle(rid,g)
            self.assertEqual(result["actual_nano_usd"],60000)
            self.assertFalse(result["proposal_may_continue"])

    def test_identity_conflict_charged(self):
        with app.OfflineQueryBudget() as ledger:
            rid,_=self.begin(ledger);c,g=app.fixture("interpret");g["data"]["model"]="fixture/other"
            ledger.record_completion(rid,c,semantic_valid=True)
            self.assertIn("identity_mismatch",ledger.settle(rid,g)["issues"])
            self.assertTrue(ledger.status()["stopped"])

    def test_extra_unknown_or_nonzero(self):
        for n in (None,1):
            with app.OfflineQueryBudget() as ledger:
                rid,_=self.begin(ledger);c,g=app.fixture("interpret");g["data"]["num_media_prompt"]=n
                ledger.record_completion(rid,c,semantic_valid=True)
                self.assertEqual(ledger.settle(rid,g)["status"],"settled_stopped")

    def test_missing_native_tokens_not_as_zero(self):
        with app.OfflineQueryBudget() as ledger:
            rid,_=self.begin(ledger);c,g=app.fixture("interpret");del g["data"]["native_tokens_prompt"]
            ledger.record_completion(rid,c,semantic_valid=True)
            self.assertEqual(ledger.settle(rid,g)["status"],"settled_stopped")
            self.assertEqual(ledger.status()["unverified_usage_calls"],1)

    def test_native_bound_exceeded(self):
        with app.OfflineQueryBudget() as ledger:
            rid,_=self.begin(ledger);c,g=app.fixture("interpret");g["data"]["native_tokens_prompt"]=2001
            ledger.record_completion(rid,c,semantic_valid=True)
            self.assertIn("prompt_bound_exceeded",ledger.settle(rid,g)["issues"])
            self.assertEqual(ledger.status()["accounted_prompt_tokens"],2001)

    def test_duplicate_generation(self):
        with app.OfflineQueryBudget() as ledger:
            self.complete(ledger)
            rid,_=self.begin(ledger,"operations");c,_=app.fixture("operations");c["id"]="gen-fixture-interpret"
            with self.assertRaisesRegex(BudgetDenied,"completion_not_recorded"): ledger.record_completion(rid,c,semantic_valid=True)
            self.assertTrue(ledger.status()["stopped"])
            self.assertGreater(ledger.status()["reserved_nano_usd"],0)

    def test_invalid_completion_stops(self):
        with app.OfflineQueryBudget() as ledger:
            rid,_=self.begin(ledger)
            with self.assertRaises(BudgetDenied): ledger.record_completion(rid,{},semantic_valid=True)
            self.assertTrue(ledger.status()["stopped"])

    def test_timeout_charges_but_stops(self):
        ticks=iter([0,0,0,91])
        with app.OfflineQueryBudget(clock=ticks.__next__) as ledger:
            rid,_=self.begin(ledger);c,g=app.fixture("interpret")
            ledger.record_completion(rid,c,semantic_valid=True)
            result=ledger.settle(rid,g)
            self.assertIn("query_timeout",result["issues"])
            self.assertEqual(ledger.status()["spent_nano_usd"],60000)
