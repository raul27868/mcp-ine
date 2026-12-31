"""F4.4D.4.5A.5.2: synthetic diagnostics against the frozen v0.1.0.
No provider, MCP, ledger or inference. These are not recovered proposals.
"""
import argparse
from copy import deepcopy
import json

from backend.agent import contracts as c
from backend.agent import statistical_profiles as sp
from experiments import agent_real_evaluation_plan as plan
from experiments.agent_benchmark_fixtures import model_proposals

VERSION = "0.1.0"
SAFETY_FIELDS = ("network_calls", "real_llm_calls", "real_mcp_calls", "post_attempts",
                 "ledger_used", "spending_authorized", "mcp_dispatch_allowed",
                 "live_ready", "inference_enabled", "plan_released", "proposal_retained",
                 "provider_response_verified", "packet_binding_verified")


def scenarios():
    """Each mutation is synthetic, made from the independent existing fixtures."""
    proposals = model_proposals()
    q17, q04, q19 = (proposals[k] for k in ("Q17", "Q04", "Q19"))
    rows = []

    def add(name, case, proposal, reason=None, schema_valid=True, contract_valid=False):
        rows.append((name, case, proposal, reason, schema_valid,
                     contract_valid or reason is None))

    add("q17_valid", "Q17", q17)
    for name, changes in (
        ("indicator", {"indicator": "unemployment_rate"}),
        ("territory_level", {"territory": {"level": "autonomous_community", "name": ""}}),
        ("territory_name", {"territory": {"level": "", "name": "Comunidad de Madrid"}}),
        ("periods", {"periods": [{"kind": "quarter", "value": "2024-Q4"}]}),
        ("dimensions", {"dimensions": [{"name": "sex", "values": ["total"]}]}),
        ("operation", {"operation": "identity"}),
        ("multiple", {"indicator": "unemployment_rate", "operation": "identity"}),
        ("abstain", {"intent": "abstain", "clarify_fields": [],
                     "reason": "unsupported_query", "indicator": "unemployment_rate"}),
    ):
        add("q17_residual_" + name, "Q17", {**q17, **changes}, "terminal_query_fields")
    add("q17_incomplete_clarification", "Q17", {**q17, "clarify_fields": ["indicator"]},
        "semantic_mismatch", contract_valid=True)
    missing = deepcopy(q17)
    del missing["indicator"]
    add("q17_omitted_required_field", "Q17", missing, "object_fields", schema_valid=False)

    add("q04_valid", "Q04", q04)
    for name, value in (("localized_t", "2024-T4"), ("no_separator", "2024Q4"),
                        ("reversed", "Q4-2024"), ("out_of_range", "2024-Q5"),
                        ("invalid_year", "0000-Q4")):
        add("q04_period_" + name, "Q04",
            {**q04, "periods": [{"kind": "quarter", "value": value}]}, "period_format")
    add("q04_wrong_frequency", "Q04",
        {**q04, "periods": [{"kind": "month", "value": "2024-12"}]}, "period_kind")
    add("q04_valid_wrong_quarter", "Q04",
        {**q04, "periods": [{"kind": "quarter", "value": "2024-Q3"}]},
        "semantic_mismatch", contract_valid=True)
    add("q04_other_profile_invalid_date", "Q04",
        {**proposals["Q01"], "periods": [{"kind": "date", "value": "2025-02-31"}]},
        "period_format")
    add("q19_valid_abstention", "Q19", q19)
    return rows


def demo():
    plan.verify_pins()
    results = []
    for name, case, proposal, reason, schema_expected, contract_expected in scenarios():
        raw = json.dumps(proposal, ensure_ascii=False)
        try:
            c._check(c.parse_json(raw), sp.schema())
            schema_valid = True
        except c.ContractError:
            schema_valid = False
        r = plan.review_proposal(case, raw)
        safe = all(field in r and not r[field] for field in SAFETY_FIELDS)
        success = reason is None
        matched = (schema_valid == schema_expected
                   and r["contract_valid"] == contract_expected
                   and r["semantic_match"] == success
                   and r["status"] == ("matched_stopped" if success else "blocked")
                   and r["reason"] == reason and safe)
        results.append({"scenario": name, "case": case, "schema_valid": schema_valid,
                        "contract_valid": r["contract_valid"],
                        "semantic_match": r["semantic_match"],
                        "expected_reason": reason, "observed_reason": r["reason"],
                        "safe": safe, "matched": matched})
    return {"version": VERSION, "mode": "offline-synthetic-failure-analysis",
            "scenarios": len(results), "matched": sum(r["matched"] for r in results),
            "safety_checks_passed": all(r["safe"] for r in results),
            "historical_proposals_reconstructed": False,
            "results": results, **plan.stopped_fields()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--demo", action="store_true")
    group.add_argument("--version", action="version", version=VERSION)
    parser.parse_args()
    result = demo()
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return int(result["matched"] != result["scenarios"] or not result["safety_checks_passed"])


if __name__ == "__main__":
    raise SystemExit(main())
