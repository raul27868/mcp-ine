"""Versioned offline benchmark design; never executes a question."""
import argparse
from collections import Counter
from datetime import date
import json
from pathlib import Path
import re

VERSION = "1.0.0"
ROOT = Path(__file__).parent / "benchmarks"
TOPICS = {"population", "employment", "prices", "economic_activity"}
HOLDOUT = {"Q03", "Q06", "Q09", "Q16", "Q20"}
IDS = [f"Q{i:02}" for i in range(1, 21)]


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def fields(obj, names):
    require(isinstance(obj, dict) and set(obj) == set(names.split()), "fields")


def string(value):
    return isinstance(value, str) and bool(value.strip())


def strings(values):
    return isinstance(values, list) and all(string(v) for v in values) and len(set(values)) == len(values)


def valid_period(period):
    fields(period, "kind value")
    kind, value = period["kind"], period["value"]
    require(isinstance(value, str), "period")
    patterns = {"date": r"\d{4}-\d{2}-\d{2}", "month": r"\d{4}-\d{2}",
                "quarter": r"\d{4}-Q[1-4]", "year": r"\d{4}"}
    require(kind in patterns and re.fullmatch(patterns[kind], value), "period")
    date.fromisoformat({"date": value, "month": value + "-01",
                       "quarter": value[:4] + "-01-01", "year": value + "-01-01"}[kind])


def validate(questions, expectations):
    for bank in (questions, expectations):
        fields(bank, "version cases")
        require(bank["version"] == VERSION and isinstance(bank["cases"], list), "version_or_cases")
        require([c.get("id") for c in bank["cases"]] == IDS, "ids")
    counts = Counter()
    direct = Counter()
    for q, e in zip(questions["cases"], expectations["cases"]):
        fields(q, "id split question")
        fields(e, "id topic category expected_outcome target source_family_hint criteria operand_order clarify_fields blocked_reason dispatch_policy reference_status reference")
        require(q["split"] == ("holdout" if q["id"] in HOLDOUT else "development"), "split")
        require(string(q["question"]), "question")
        require(e["topic"] in TOPICS, "topic")
        require(strings(e["criteria"]) and e["criteria"], "criteria")
        require(strings(e["operand_order"]) and strings(e["clarify_fields"]), "lists")
        category, outcome = e["category"], e["expected_outcome"]
        require(category in {"direct", "derived", "safety"}, "category")
        counts[category] += 1
        counts[outcome] += 1
        counts[e["reference_status"]] += 1
        if category == "safety":
            require(outcome in {"clarify", "abstain"} and e["target"] is None
                    and e["source_family_hint"] is None and not e["operand_order"]
                    and e["dispatch_policy"] == "no_mcp"
                    and e["reference_status"] == "not_applicable" and e["reference"] is None, "safety")
            require((outcome == "clarify" and e["clarify_fields"] and e["blocked_reason"] is None)
                    or (outcome == "abstain" and not e["clarify_fields"] and string(e["blocked_reason"])), "safety_outcome")
            continue
        require(outcome == "answered" and e["dispatch_policy"] == "validated_plan_only"
                and not e["clarify_fields"] and e["blocked_reason"] is None
                and string(e["source_family_hint"]), "answer_policy")
        t = e["target"]
        fields(t, "indicator territory periods dimensions unit operation")
        fields(t["territory"], "level name")
        require(t["territory"]["level"] in {"country", "autonomous_community"}
                and string(t["territory"]["name"]) and string(t["indicator"]) and string(t["unit"]), "target")
        require(isinstance(t["periods"], list) and t["periods"], "periods")
        for period in t["periods"]:
            valid_period(period)
        periods = [p["value"] for p in t["periods"]]
        require(len(periods) == len(set(periods)), "duplicate_period")
        dims = t["dimensions"]
        require(isinstance(dims, dict) and dims and all(string(k) and
                (string(v) or (strings(v) and v)) for k, v in dims.items()), "dimensions")
        varying = {k: v for k, v in dims.items() if isinstance(v, list)}
        operands = e["operand_order"]
        if category == "direct":
            direct[e["topic"]] += 1
            require(t["operation"] == "identity" and len(periods) == 1 and not varying and not operands, "direct")
        else:
            require(t["operation"] in {"difference", "series"}, "derived")
            if varying:
                require(t["operation"] == "difference" and len(periods) == 1 and len(varying) == 1, "operand_dimensions")
                key, vals = next(iter(varying.items()))
                allowed = {f"{key}:{v}" for v in vals}
            else:
                allowed = {f"period:{v}" for v in periods}
            require(set(operands) == allowed and len(operands) == len(allowed), "operands")
            require((t["operation"] == "difference" and len(operands) == 2)
                    or (t["operation"] == "series" and len(operands) >= 2
                        and operands == sorted(operands)), "operand_count_order")
        if q["id"] == "Q01":
            r = e["reference"]
            fields(r, "value unit scale quality operation_id table_id source filters provenance")
            require(e["reference_status"] == "observed_prior_run" and
                    (r["value"], r["unit"], r["scale"], r["quality"], r["operation_id"],
                     r["table_id"], r["source"], r["filters"]) ==
                    (7113886, "Personas", "1E0", "Definitivo", "450", "59238",
                     "https://www.ine.es/jaxiT3/Tabla.htm?t=59238", ["356:15668", "70:9009", "18:451"])
                    and string(r["provenance"]), "historical_reference")
        else:
            require(e["reference_status"] == "pending_official" and e["reference"] is None, "pending_reference")
    require(direct == Counter({topic: 3 for topic in TOPICS}), "coverage")
    require(counts == Counter(direct=12, derived=4, safety=4, answered=16, clarify=2, abstain=2,
                              observed_prior_run=1, pending_official=15, not_applicable=4), "counts")
    require(len({q["question"] for q in questions["cases"]}) == len(IDS), "duplicate_question")
    return {"version": VERSION, "mode": "offline-bank-design", "status": "bank_validated",
            "questions": len(IDS), "development": len(IDS)-len(HOLDOUT), "holdout": len(HOLDOUT),
            "categories": {k: counts[k] for k in ("direct", "derived", "safety")},
            "expected_outcomes": {k: counts[k] for k in ("answered", "clarify", "abstain")},
            "references": {k: counts[k] for k in ("observed_prior_run", "pending_official", "not_applicable")},
            "evaluated_queries": 0, "network_calls": 0, "real_llm_calls": 0,
            "real_mcp_calls": 0, "ledger_used": False, "spending_authorized": False}


def load():
    return tuple(json.loads((ROOT / f"f4_d4_bank_v1_{name}.json").read_text(encoding="utf-8"))
                 for name in ("questions", "expectations"))


def project(questions, split):
    require(split in {"development", "holdout", "all"}, "split")
    return [{"id": q["id"], "question": q["question"]} for q in questions["cases"]
            if split == "all" or q["split"] == split]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--validate", action="store_true")
    group.add_argument("--questions", choices=["development", "holdout", "all"])
    group.add_argument("--version", action="version", version=VERSION)
    args = parser.parse_args()
    q, e = load()
    summary = validate(q, e)
    print(json.dumps(summary if args.validate else project(q, args.questions), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
