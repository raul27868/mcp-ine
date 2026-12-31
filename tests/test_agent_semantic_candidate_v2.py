"""Offline contract candidate regression and bounded diagnostic tests."""
from contextlib import redirect_stdout, redirect_stderr
from copy import deepcopy
import hashlib
import io
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from backend.agent.contracts import ContractError
from experiments import agent_real_evaluation_plan as baseline
from experiments import agent_semantic_candidate_v2 as candidate
from experiments import agent_semantic_contract_diagnostics as diag
from experiments.agent_benchmark_fixtures import model_proposals
from experiments.agent_semantic_failure_analysis import scenarios, SAFETY_FIELDS


class CandidateTests(unittest.TestCase):
    def setUp(self):
        self.proposals = model_proposals()

    def review(self, case, proposal):
        return candidate.review_candidate(case, json.dumps(proposal, ensure_ascii=False))

    def test_exact_approved_packets(self):
        hashes = {
            "Q01": "11cf4cd255a2853762f965e676179c7847a055234da852fbdf61cb012aa9a45c",
            "Q17": "8d991d192fc5f33f4be80a9dee6ecf44bd200fd3500d2eb31eee19217aceca22",
            "Q19": "de23f7e0b0ee1214c72ea674278d1c9c8bc9387e59f451494355a281d9538a8a",
            "Q04": "dc1902a43a6e73188ed7fc83f4af2f945406825f2e804f8c369b1fc4b675c9d6",
            "Q07": "3fd8d8af2f9172573bb7b69b7c86f1b7830c17939cec6a4e4e704356ec46a1da",
            "Q10": "74840eb45dc0a831b97e3eca6fa91af02a6f90c08c91213529f983f8b84c3cfd"}
        self.assertEqual(len(candidate.SUFFIX.encode()), 938)
        self.assertEqual(hashlib.sha256(candidate.SUFFIX.encode()).hexdigest(),
                         "c6667d727f96deec001171b14c536a7bb0d93f254b5f29461d9e8636fd33d7a9")
        self.assertEqual(candidate.PILOT, tuple(hashes))
        for case, digest in hashes.items():
            with self.subTest(case=case):
                old = baseline.packet(case)
                new = candidate.candidate_packet(case)
                self.assertEqual(new["content_sha256"], digest)
                self.assertEqual(baseline.digest(new["content"]), digest)
                self.assertEqual(new["baseline_packet_sha256"], old["content_sha256"])
                expected = deepcopy(old["content"])
                expected["messages"][0]["content"] += candidate.SUFFIX
                self.assertEqual(new["content"], expected)
                self.assertEqual(set(new["content"]), {"messages", "response_format"})
                self.assertTrue(new["not_a_wire_request"])
                self.assertFalse(any(new[k] for k in baseline.stopped_fields()))

    def test_manifest_and_external_hashes(self):
        result = candidate.manifest()
        self.assertEqual(result["status"], "prepared_stopped")
        self.assertEqual(result["pilot_cases"], 6)
        self.assertEqual([x["case"] for x in result["cases"]], list(candidate.PILOT))
        self.assertEqual(result["source_sha256"], {
            "experiments/agent_semantic_candidate_v2.py":
                hashlib.sha256(Path(candidate.__file__).read_bytes()).hexdigest(),
            "experiments/agent_semantic_contract_diagnostics.py":
                hashlib.sha256(Path(diag.__file__).read_bytes()).hexdigest()})
        self.assertTrue(result["frozen_inputs_verified"])
        self.assertFalse(any(result[k] for k in baseline.stopped_fields()))

    def test_external_manifest_matches_current_candidate(self):
        path = (Path(candidate.__file__).resolve().parents[1] / "docs" / "experiments" /
                "F4_4D_4_5A_5_4_SEMANTIC_CANDIDATE_MANIFEST.json")
        with path.open(encoding="utf-8") as handle:
            frozen = json.load(handle)
        self.assertEqual(candidate.manifest(), frozen)

    def test_nonpilot_rejected_before_baseline_packet(self):
        with patch.object(baseline, "packet") as original:
            for case in ("Q13", "Q99", None, ["Q01"]):
                with self.subTest(case=case):
                    with self.assertRaisesRegex(ContractError, "candidate_case_not_in_pilot"):
                        candidate.candidate_packet(case)
                    with self.assertRaisesRegex(ContractError, "candidate_case_not_in_pilot"):
                        candidate.review_candidate(case, "{}")
            original.assert_not_called()

    def test_changed_suffix_fails_closed(self):
        with patch.object(candidate, "SUFFIX", candidate.SUFFIX + " "):
            with self.assertRaisesRegex(ContractError, "candidate_suffix_changed"):
                candidate.candidate_packet("Q01")

    def test_changed_original_or_candidate_hash_fails_closed(self):
        with patch.dict(candidate.BASELINE_PACKETS, {"Q01": "0"*64}):
            with self.assertRaisesRegex(ContractError, "baseline_packet_changed"):
                candidate.candidate_packet("Q01")
        with patch.dict(candidate.CANDIDATE_PACKETS, {"Q01": "0"*64}):
            with self.assertRaisesRegex(ContractError, "candidate_packet_changed"):
                candidate.candidate_packet("Q01")

    def test_original_review_metadata_not_relabelled_as_verified(self):
        raw = json.dumps(self.proposals["Q04"])
        old = baseline.review_proposal("Q04", raw)
        new = candidate.review_candidate("Q04", raw)
        self.assertEqual(new["baseline_packet_sha256"], old["expected_packet_sha256"])
        self.assertEqual(new["expected_packet_sha256"], candidate.CANDIDATE_PACKETS["Q04"])
        for key in old:
            if key not in ("expected_packet_sha256", "version", "mode"):
                self.assertEqual(new[key], old[key], key)
        self.assertFalse(any(new[k] for k in SAFETY_FIELDS))

    def test_complete_replay(self):
        result = candidate.demo()
        self.assertEqual(result["scenarios"], 21)
        self.assertEqual(result["matched"], 21)
        self.assertEqual(result["verdicts_unchanged"], 21)
        self.assertEqual(result["diagnostics_matched"], 21)
        self.assertEqual(sum(r["contract_valid"] is False for r in result["results"]), 16)
        self.assertEqual(sum(r["reason"] == "semantic_mismatch" for r in result["results"]), 2)
        self.assertEqual(sum(r["semantic_match"] for r in result["results"]), 3)
        self.assertTrue(result["safety_checks_passed"])
        self.assertFalse(result["historical_proposals_reconstructed"])

    def test_terminal_residues_exact(self):
        expected = {"indicator": ["indicator"],
                    "territory_level": ["territory.level"],
                    "territory_name": ["territory.name"],
                    "periods": ["periods"], "dimensions": ["dimensions"],
                    "operation": ["operation"],
                    "multiple": ["indicator", "operation"], "abstain": ["indicator"]}
        for name, case, proposal, reason, _, _ in scenarios():
            if reason == "terminal_query_fields":
                with self.subTest(name=name):
                    detail = self.review(case, proposal)["contract_diagnostic"]
                    self.assertEqual(detail, {"version": "0.1.0", "status": "available",
                        "kind": "terminal_residue", "fields": expected[name.removeprefix("q17_residual_")]})
        all_residual = {**self.proposals["Q04"], "intent": "clarify",
                        "clarify_fields": ["indicator"], "reason": ""}
        detail = self.review("Q17", all_residual)["contract_diagnostic"]
        self.assertEqual(detail["fields"], ["indicator", "territory.level", "territory.name",
                                            "periods", "dimensions", "operation"])

    def test_period_category_and_selected_profile(self):
        for name, case, proposal, reason, _, _ in scenarios():
            if reason == "period_format":
                with self.subTest(name=name):
                    detail = self.review(case, proposal)["contract_diagnostic"]
                    kind = "date" if name.endswith("invalid_date") else "quarter"
                    category = "calendar" if name.endswith(("invalid_year", "invalid_date")) else "syntax"
                    self.assertEqual(detail, {"version": "0.1.0", "status": "available",
                        "kind": "period_format", "path": "periods.value",
                        "period_index": 0, "period_kind": kind, "category": category})

    def test_syntax_and_calendar_for_every_kind(self):
        for case, kind, syntax, calendar in (
            ("Q01", "date", "2001/01/01", "2025-02-31"),
            ("Q07", "month", "202412", "2024-13"),
            ("Q04", "quarter", "2024-Q5", "0000-Q4"),
            ("Q10", "year", "2023Y", "0000"),
        ):
            for category, value in (("syntax", syntax), ("calendar", calendar)):
                with self.subTest(kind=kind, category=category):
                    p = {**self.proposals[case], "periods": [{"kind": kind, "value": value}]}
                    result = self.review(case, p)
                    self.assertEqual(result["reason"], "period_format")
                    self.assertEqual(result["contract_diagnostic"]["category"], category)
                    self.assertEqual(result["contract_diagnostic"]["period_kind"], kind)

    def test_first_failure_and_maximum_index(self):
        base = self.proposals["Q04"]
        for n in (1, 11):
            with self.subTest(n=n):
                periods = [{"kind": "quarter", "value": f"{2000+i}-Q1"} for i in range(n)]
                periods.append({"kind": "quarter", "value": "0000-Q4"})
                if n == 1:
                    periods.append({"kind": "quarter", "value": "2024-T4"})
                result = self.review("Q04", {**base, "periods": periods})
                self.assertEqual(result["reason"], "period_format")
                self.assertEqual(result["contract_diagnostic"]["period_index"], n)
                self.assertEqual(result["contract_diagnostic"]["category"], "calendar")

    def test_other_codes_not_applicable(self):
        for name, case, proposal, reason, _, _ in scenarios():
            if reason not in diag.TARGET_CODES:
                with self.subTest(name=name):
                    self.assertEqual(self.review(case, proposal)["contract_diagnostic"],
                                     diag.not_applicable())

    def test_diagnostic_not_called_for_other_codes(self):
        with patch.object(diag, "diagnose", side_effect=RuntimeError("MUST_NOT_RUN")) as observer:
            for name, case, proposal, reason, _, _ in scenarios():
                if reason not in diag.TARGET_CODES:
                    with self.subTest(name=name):
                        self.assertEqual(self.review(case, proposal)["contract_diagnostic"],
                                         diag.not_applicable())
            observer.assert_not_called()

    def test_baseline_source_and_input_pin_failure(self):
        with patch.object(candidate, "_sha", return_value="0"*64):
            with self.assertRaisesRegex(ContractError, "baseline_plan_changed"):
                candidate.candidate_packet("Q01")
        with patch.object(baseline, "verify_pins", side_effect=ContractError("frozen_input_changed")):
            with self.assertRaisesRegex(ContractError, "frozen_input_changed"):
                candidate.candidate_packet("Q01")

    def test_inconsistent_raw_verdict_pair_unavailable(self):
        invalid = {**self.proposals["Q04"], "periods": [{"kind": "quarter", "value": "2024-T4"}]}
        raw = json.dumps(invalid)
        review = baseline.review_proposal("Q04", raw)
        self.assertEqual(diag.diagnose(json.dumps(self.proposals["Q04"]), review), diag.unavailable())
        self.assertEqual(diag.diagnose(raw, {**review, "reason": "terminal_query_fields"}),
                         diag.unavailable())
        self.assertEqual(diag.diagnose(raw, {**review, "contract_valid": True}), diag.unavailable())
        self.assertEqual(diag.diagnose(raw, {**review, "status": "matched_stopped"}), diag.unavailable())
        self.assertEqual(diag.diagnose("not-json", review), diag.unavailable())

    def test_sanitize_rejects_unbounded_details(self):
        p = {**self.proposals["Q04"], "periods": [{"kind": "quarter", "value": "2024-T4"}]}
        raw = json.dumps(p)
        review = baseline.review_proposal("Q04", raw)
        detail = diag.diagnose(raw, review)
        for change in ({"period_index": 12}, {"period_index": -1}, {"period_index": True},
                       {"period_kind": "CANARY1234"}, {"category": "raw"}, {"extra": "CANARY1234"},
                       {"path": "periods.0.value"}, {"version": "0.2.0"}):
            with self.subTest(change=change):
                self.assertEqual(diag.sanitize({**detail, **change}, review), diag.unavailable())
        p = {**self.proposals["Q17"], "indicator": "unemployment_rate"}
        raw = json.dumps(p)
        review = baseline.review_proposal("Q17", raw)
        detail = diag.diagnose(raw, review)
        for fields in ([], ["indicator", "indicator"], ["operation", "indicator"],
                       ["CANARY1234"], [1], ["indicator"]*7):
            self.assertEqual(diag.sanitize({**detail, "fields": fields}, review), diag.unavailable())

    def test_auxiliary_failure_keeps_rejection_without_leak(self):
        raw = json.dumps({**self.proposals["Q04"], "periods":
                          [{"kind": "quarter", "value": "CANARY1234"}]})
        expected = candidate.review_candidate("Q04", raw)
        for mocking in ({"side_effect": RuntimeError("CANARY1234")},
                        {"return_value": {"version": "0.1.0", "status": "available",
                                         "kind": "period_format", "raw": "CANARY1234"}}):
            out, err = io.StringIO(), io.StringIO()
            with patch.object(diag, "diagnose", **mocking), redirect_stdout(out), redirect_stderr(err):
                actual = candidate.review_candidate("Q04", raw)
            self.assertEqual(actual, {**expected, "contract_diagnostic": diag.unavailable()})
            self.assertNotIn("CANARY1234", json.dumps(actual) + out.getvalue() + err.getvalue())
            self.assertFalse(any(actual[k] for k in SAFETY_FIELDS))

    def test_cli_no_live_entry_point(self):
        out, err = io.StringIO(), io.StringIO()
        with patch("sys.argv", ["candidate", "--execute", "Q01"]), \
                redirect_stdout(out), redirect_stderr(err), \
                patch.object(candidate, "review_candidate") as review:
            with self.assertRaises(SystemExit) as exc:
                candidate.main()
        self.assertEqual(exc.exception.code, 2)
        review.assert_not_called()
        self.assertEqual(out.getvalue(), "")

    def test_cli_no_raw_leak_or_post(self):
        raw = json.dumps({**self.proposals["Q04"], "periods":
                          [{"kind": "quarter", "value": "CANARY1234"}]})
        out, err = io.StringIO(), io.StringIO()
        with patch("sys.argv", ["candidate", "--review-proposal", "Q04"]), \
                patch("sys.stdin", io.StringIO(raw)), redirect_stdout(out), redirect_stderr(err):
            self.assertEqual(candidate.main(), 1)
        result = json.loads(out.getvalue())
        self.assertEqual(result["reason"], "period_format")
        self.assertEqual(result["contract_diagnostic"]["category"], "syntax")
        self.assertNotIn("CANARY1234", out.getvalue() + err.getvalue())
        self.assertFalse(any(result[k] for k in SAFETY_FIELDS))


if __name__ == "__main__":
    unittest.main()
