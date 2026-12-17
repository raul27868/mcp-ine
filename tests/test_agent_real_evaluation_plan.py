import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from backend.agent.contracts import ContractError
from experiments import agent_real_evaluation_plan as prep
from experiments.agent_benchmark_fixtures import model_proposals


class PreparationTests(unittest.TestCase):
    def setUp(self):
        self.p=model_proposals()

    def test_plan_closed(self):
        r=prep.plan()
        self.assertEqual((r["pilot_cases"],r["later_cases"],r["holdout_cases_excluded"]),(6,1,5))
        self.assertEqual(r["proposed_pilot_sum_of_reservations_nano_usd"],9000000)
        self.assertEqual(r["historical_ledger_expected"]["reserved_nano_usd"],1500000)
        for k in ("spending_authorized","live_ready","ledger_used","historical_ledger_observed","mcp_dispatch_allowed"):
            self.assertFalse(r[k])
        self.assertTrue(all(x["mcp_limit_in_semantic_pilot"]==0 for x in r["cases"]))

    def test_pins(self):
        prep.verify_pins()
        with TemporaryDirectory() as d:
            root=Path(d)
            for path in prep.PINS:
                out=root/path
                out.parent.mkdir(parents=True,exist_ok=True)
                out.write_bytes((prep.ROOT/path).read_bytes())
            prep.verify_pins(root)
            path=next(iter(prep.PINS))
            (root/path).write_bytes(b"changed")
            with self.assertRaisesRegex(ContractError,"frozen_input_changed"):
                prep.verify_pins(root)

    def test_holdout_excluded(self):
        for case in ("Q03","Q06","Q09","Q16","Q20","Q02"):
            with self.assertRaisesRegex(ContractError,"case_not_in_plan"):
                prep.packet(case)

    def test_packet_no_oracle(self):
        r=prep.packet("Q01")
        content=r["content"]
        self.assertEqual(set(content),{"messages","response_format"})
        serialized=json.dumps(content)
        for text in ("7113886","59238","Q01","expected_outcome","expected_operands"):
            self.assertNotIn(text,serialized)
        self.assertEqual(r["content_sha256"],prep.digest(content))
        self.assertTrue(r["not_a_wire_request"])

    def test_review_matched_not_released(self):
        r=prep.review_proposal("Q01",json.dumps(self.p["Q01"]))
        self.assertEqual(r["status"],"matched_stopped")
        self.assertTrue(r["semantic_match"])
        for k in ("plan_released","provider_response_verified","packet_binding_verified","mcp_dispatch_allowed"):
            self.assertFalse(r[k])
        self.assertNotIn("plan",r)

    def test_wrong_valid_intent(self):
        r=prep.review_proposal("Q01",json.dumps(self.p["Q03"]))
        self.assertEqual(r["status"],"blocked")
        self.assertEqual(r["reason"],"semantic_mismatch")
        self.assertTrue(r["contract_valid"])

    def test_wrong_terminal(self):
        r=prep.review_proposal("Q19",json.dumps(self.p["Q01"]))
        self.assertEqual(r["status"],"blocked")
        self.assertFalse(r["mcp_dispatch_allowed"])

    def test_invalid_contract(self):
        r=prep.review_proposal("Q01","{}")
        self.assertEqual(r["status"],"blocked")
        self.assertFalse(r["contract_valid"])

    def test_demo_without_network(self):
        with patch("socket.socket",side_effect=AssertionError("network forbidden")):
            r=prep.demo()
        self.assertEqual((r["scenarios"],r["matched"]),(13,13))
        self.assertEqual(r["post_attempts"],0)

    def test_reference_form_blank(self):
        r=prep.reference_template("Q01")
        self.assertEqual(r["historical_reference"]["value"],7113886)
        self.assertEqual(r["historical_reference_status"],"observed_prior_run")
        self.assertTrue(all(v is None for v in r["records"][0].values()))
        self.assertFalse(r["official_reference_verified"])

    def test_no_terminal_reference(self):
        with self.assertRaisesRegex(ContractError,"no_numeric_reference"):
            prep.reference_template("Q17")

    @staticmethod
    def reference(ident="Q01"):
        f=prep.reference_template(ident)
        t=f["expected_target"]
        # Entirely fictional row, ID and labels solely for shape validation;
        # never a real data claim or an official verified reference.
        return [{"indicator":t["indicator"],"territory":t["territory"],"period":o["period"],
                 "dimensions":o["dimensions"],"universe":prep.sp.REGISTRY[t["indicator"]].universe,
                 "operation_id":"999998","table_id":"999999",
                 "source":"https://www.ine.es/jaxiT3/Tabla.htm?t=999999","filters":["999:998"],
                 "official_unit_label":"Ficticia","canonical_unit":prep.sp.REGISTRY[t["indicator"]].unit,
                 "raw_value":"123","scale":"1","quality_label":"Ficticia",
                 "revision_label":"fixture-v1","extracted_on":"2025-01-01","review_note":"Test ficticio"}
                for o in f["expected_operands"]]

    def test_reference_shape_not_truth(self):
        r=prep.review_reference("Q01",self.reference(),True)
        self.assertEqual(r["status"],"structurally_complete_stopped")
        self.assertFalse(r["official_reference_verified"])
        self.assertFalse(r["mcp_dispatch_allowed"])

    def test_reference_requires_attestation(self):
        with self.assertRaisesRegex(ContractError,"independent_review_not_attested"):
            prep.review_reference("Q01",self.reference(),False)

    def test_reference_wrong_source(self):
        rows=self.reference()
        rows[0]["source"]="fixture://wrong"
        with self.assertRaisesRegex(ContractError,"reference_source"):
            prep.review_reference("Q01",rows,True)

    def test_reference_wrong_period(self):
        rows=self.reference()
        rows[0]["period"]={"kind":"date","value":"2024-01-01"}
        with self.assertRaisesRegex(ContractError,"reference_semantics"):
            prep.review_reference("Q01",rows,True)

    def test_reference_duplicate_variable(self):
        rows=self.reference()
        rows[0]["filters"]=["999:998","999:997"]
        with self.assertRaisesRegex(ContractError,"reference_filters"):
            prep.review_reference("Q01",rows,True)

    def test_reference_invalid_numeric(self):
        rows=self.reference()
        rows[0]["raw_value"]="NaN"
        with self.assertRaisesRegex(ContractError,"reference_value"):
            prep.review_reference("Q01",rows,True)

    def test_reference_incompatible_revision(self):
        rows=self.reference("Q13")
        rows[1]["revision_label"]="fixture-v2"
        with self.assertRaisesRegex(ContractError,"reference_incompatible_operands"):
            prep.review_reference("Q13",rows,True)

    def test_reference_mixed_units(self):
        rows=self.reference("Q13")
        rows[1]["canonical_unit"]="percent"
        with self.assertRaisesRegex(ContractError,"reference_metadata"):
            prep.review_reference("Q13",rows,True)

    def test_reference_order(self):
        rows=list(reversed(self.reference("Q13")))
        with self.assertRaisesRegex(ContractError,"reference_semantics"):
            prep.review_reference("Q13",rows,True)
