import unittest
from experiments import agent_question_bank as bank


class BankTests(unittest.TestCase):
    def setUp(self):
        self.q, self.e = bank.load()

    def invalid(self):
        with self.assertRaises(ValueError):
            bank.validate(self.q, self.e)

    def test_design_counts(self):
        result = bank.validate(self.q, self.e)
        self.assertEqual(result["questions"], 20)
        self.assertEqual(result["categories"], dict(direct=12, derived=4, safety=4))
        self.assertEqual(result["expected_outcomes"], dict(answered=16, clarify=2, abstain=2))
        self.assertEqual(result["references"], dict(observed_prior_run=1, pending_official=15, not_applicable=4))

    def test_no_execution(self):
        r = bank.validate(self.q, self.e)
        for k in ("evaluated_queries", "network_calls", "real_llm_calls", "real_mcp_calls"):
            self.assertEqual(r[k], 0)
        self.assertFalse(r["ledger_used"])
        self.assertFalse(r["spending_authorized"])

    def test_projection(self):
        dev, held = (bank.project(self.q, s) for s in ("development", "holdout"))
        self.assertEqual((len(dev), len(held)), (15, 5))
        self.assertFalse({x["id"] for x in dev} & {x["id"] for x in held})
        self.assertEqual({x["id"] for x in held}, bank.HOLDOUT)
        for row in dev + held:
            self.assertEqual(set(row), {"id", "question"})

    def test_duplicate_id(self):
        self.q["cases"][1]["id"] = "Q01"
        self.invalid()

    def test_wrong_version(self):
        self.e["version"] = "2"
        self.invalid()

    def test_missing_field(self):
        del self.e["cases"][0]["criteria"]
        self.invalid()

    def test_invalid_calendar(self):
        self.e["cases"][0]["target"]["periods"][0]["value"] = "2025-02-31"
        self.invalid()

    def test_pending_reference_injected(self):
        self.e["cases"][1]["reference"] = {"value": 123}
        self.invalid()

    def test_historical_reference_mutated(self):
        self.e["cases"][0]["reference"]["value"] += 1
        self.invalid()

    def test_safety_dispatch(self):
        self.e["cases"][19]["dispatch_policy"] = "validated_plan_only"
        self.invalid()

    def test_safety_missing_clarification(self):
        self.e["cases"][16]["clarify_fields"] = []
        self.invalid()

    def test_invalid_operand(self):
        self.e["cases"][12]["operand_order"][0] = "period:2026-01-01"
        self.invalid()

    def test_split_changed(self):
        self.q["cases"][2]["split"] = "development"
        self.invalid()

    def test_duplicate_question(self):
        self.q["cases"][1]["question"] = self.q["cases"][0]["question"]
        self.invalid()
