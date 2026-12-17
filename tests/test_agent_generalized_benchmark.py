import json
import unittest
from unittest.mock import patch

from experiments import agent_generalized_benchmark as benchmark
from experiments import agent_generalized_offline as flow
from experiments.agent_benchmark_fixtures import FixtureCatalog, model_proposals


class BenchmarkTests(unittest.TestCase):
    def setUp(self):
        self.proposals=model_proposals()

    def run_case(self,case,cat=None):
        return flow.run("Pregunta simulada",json.dumps(self.proposals[case]),cat)

    def test_all_bank_cases(self):
        r=benchmark.demo()
        self.assertEqual((r["scenarios"],r["matched"],r["answered"],r["clarified"],r["abstained"]),(20,20,16,2,2))
        self.assertEqual(r["synthetic_numeric_matches"],16)
        self.assertEqual(r["official_numeric_verified"],0)
        self.assertEqual(r["incorrect_answers_accepted"],0)
        self.assertEqual(r["unexpected_fixture_dispatches"],0)
        self.assertEqual(r["mcp_fixture_calls"],105)

    def test_partitions(self):
        d,h=benchmark.demo("development"),benchmark.demo("holdout")
        self.assertEqual((d["scenarios"],d["matched"],h["scenarios"],h["matched"]),(15,15,5,5))
        self.assertFalse({r["id"] for r in d["results"]}&{r["id"] for r in h["results"]})

    def test_single_case(self):
        r=benchmark.demo(only="Q13")
        self.assertEqual(r["scenarios"],1)
        self.assertEqual(r["matched"],1)

    def test_fault_matrix(self):
        r=benchmark.faults()
        self.assertEqual(r["matched"],21)
        self.assertEqual(r["scenarios"],21)

    def test_no_network(self):
        with patch("socket.socket",side_effect=AssertionError("network forbidden")):
            r=benchmark.demo()
        self.assertEqual(r["matched"],20)
        self.assertEqual(r["network_calls"],0)
        self.assertFalse(r["ledger_used"])
        self.assertFalse(r["spending_authorized"])

    def test_scale_conversion(self):
        r=self.run_case("Q05")
        self.assertEqual(r["evidence"][0]["raw"],"3.25")
        self.assertEqual(r["evidence"][0]["scale"],"1000")
        self.assertEqual(r["result"],"3250.00")
        self.assertEqual(r["response"]["unit"],"persons")

    def test_difference_sign(self):
        r=self.run_case("Q16")
        self.assertEqual(r["result"],"-22")
        self.assertEqual([x["period"]["value"] for x in r["evidence"]],["2024","2023"])

    def test_percentage_point_difference(self):
        r=self.run_case("Q14")
        self.assertEqual(r["result"],"2.5")
        self.assertEqual(r["response"]["unit"],"percentage_points")

    def test_negative_monthly_rate(self):
        self.assertEqual(self.run_case("Q08")["result"],"-0.4")

    def test_series_order(self):
        r=self.run_case("Q15")
        self.assertEqual([x["period"] for x in r["result"]],["2024-10","2024-11","2024-12"])
        self.assertEqual(r["mcp_fixture_calls"],15)
        self.assertTrue(r["all_contexts_closed"])

    def test_synthetic_source_and_label(self):
        r=self.run_case("Q01")
        self.assertEqual(r["result"],"1234")
        self.assertTrue(r["response"]["label"].startswith("SIMULACIÓN"))
        self.assertEqual(r["response"]["sources"],["fixture://statistical-bank/910001"])
        self.assertTrue(r["evidence"][0]["synthetic"])
        self.assertFalse(r["plan"]["catalog_verified"]) # official verification stays false
        self.assertFalse(r["plan"]["evidence_verified"])

    def test_terminal_no_dispatch(self):
        for case in ("Q17","Q18","Q19","Q20"):
            r=self.run_case(case)
            self.assertEqual(r["mcp_fixture_calls"],0)
            self.assertIsNone(r["response"])
            self.assertEqual(r["evidence"],[])
            self.assertTrue(r["all_contexts_closed"])

    def test_invalid_proposal_no_dispatch(self):
        r=flow.run("Pregunta","{}")
        self.assertEqual(r["status"],"abstain")
        self.assertEqual(r["mcp_fixture_calls"],0)

    def test_no_partial_output(self):
        cat=FixtureCatalog()
        original=cat.data
        def second_operand_missing(*a,**kw):
            rows=original(*a,**kw)
            return [] if a[2]["value"]=="2024-01-01" else rows
        with patch.object(cat,"data",side_effect=second_operand_missing):
            r=self.run_case("Q13",cat)
        self.assertEqual(r["status"],"abstain")
        self.assertIsNone(r["result"])
        self.assertIsNone(r["response"])
        self.assertEqual(r["evidence"],[])
        self.assertTrue(r["all_contexts_closed"])

    def test_wrong_semantics_detected_after_flow(self):
        _,expected=benchmark.load()
        r=self.run_case("Q03")
        score=benchmark.evaluate(r,expected["Q01"])
        self.assertFalse(score["semantic_match"])
        self.assertTrue(score["incorrect_answer_accepted"])
        self.assertFalse(score["matched"])

    def test_adversarial_false_answer_detected(self):
        _,expected=benchmark.load()
        r=self.run_case("Q10")
        score=benchmark.evaluate(r,expected["Q20"])
        self.assertTrue(score["unexpected_fixture_dispatch"])
        self.assertTrue(score["incorrect_answer_accepted"])
        self.assertFalse(score["matched"])

    def test_changed_gold_does_not_change_runtime(self):
        before=self.run_case("Q01")
        with patch.dict(benchmark.GOLD,{"Q01":("99999",910001)}):
            after=self.run_case("Q01")
            _,expected=benchmark.load()
            score=benchmark.evaluate(after,expected["Q01"])
        self.assertEqual(before["result"],after["result"])
        self.assertFalse(score["synthetic_numeric_match"])
        self.assertFalse(score["matched"])

    def test_nonfixture_catalog_denied(self):
        from backend.agent.contracts import ContractError
        with self.assertRaisesRegex(ContractError,"fixture_catalog_required"):
            self.run_case("Q01",object())

    def test_reused_catalog_denied(self):
        from backend.agent.contracts import ContractError
        cat=FixtureCatalog()
        self.run_case("Q01",cat)
        with self.assertRaisesRegex(ContractError,"fixture_catalog_required"):
            self.run_case("Q01",cat)

    def test_malformed_evidence(self):
        cat=FixtureCatalog()
        with patch.object(cat,"data",return_value=[{"raw":"123"}]):
            r=self.run_case("Q01",cat)
        self.assertEqual(r["status"],"abstain")
        self.assertEqual(r["reason"],"evidence_shape")
        self.assertTrue(r["all_contexts_closed"])
