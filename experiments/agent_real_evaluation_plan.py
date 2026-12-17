"""F4.4D.4.5: frozen offline preparation for a staged real evaluation.

No transport, MCP, ledger, key, permission, or execute entry point. A local
semantic comparison is a benchmark review, NOT a general safety guarantee.
"""
import argparse
from datetime import date
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import re
import sys

from backend.agent import statistical_profiles as sp
from backend.agent import contracts as c
from experiments import agent_question_bank as bank
from experiments.agent_generalized_benchmark import expected_operands, plan_matches
from experiments.agent_benchmark_fixtures import model_proposals

VERSION="0.1.0"
ROOT=Path(__file__).resolve().parents[1]
# Freeze bank and interpretation contract; changing them requires a reviewed
# new plan version, not an automatic recomputation of these pins.
PINS={
    "experiments/agent_generalized_benchmark.py":"ba52c6bdc7a2e8aa3796476f31d400b8a3b6e2712e22092b0809ec5c1b468932",
    "experiments/agent_question_bank.py":"1a7e68cd8ef26b7c28181150129856cd9babc7269588792e4efe959dda7a8467",
    "backend/agent/statistical_profiles.py":"88e72f402354286dd1d6a0c0d4e2c2eb5e2001474eda5153fc45e0dad98f73ae",
    "backend/agent/contracts.py":"1a94ac85f5bb044397a5d9ec15426add790f0558996f1daf654665213c057392",
    "experiments/benchmarks/f4_d4_bank_v1_questions.json":"06009fb386e44c00e33bbcdf787aed6cca50532feec41611a52fb7c1b898b904",
    "experiments/benchmarks/f4_d4_bank_v1_expectations.json":"2d2022f4762d540195619f4a5dc8428189aac3f2a45fb1b424a2649c8d3b6d2a",
}
PILOT=("Q01","Q17","Q19","Q04","Q07","Q10")
LATER=("Q13",)
CAP_NANO=1_500_000
MODEL="qwen/qwen4-35b-a3b"
ROUTE="darkbloom/int4"
BLOCKERS=[
    "new_durable_one_shot_authorization_not_implemented",
    "live_model_schema_acceptance_and_economic_metadata_not_verified",
    "live_semantic_evaluation_not_run",
    "official_reference_review_not_completed",
    "raw_mcp_catalog_and_evidence_adapter_not_verified",
    "general_semantic_grounding_not_verified",
    "exact_route_preventive_input_bound_and_maximum_bill_not_verified",
]


def require(ok,code):
    if not ok:
        raise c.ContractError(code)


def digest(value):
    return hashlib.sha256(json.dumps(value,ensure_ascii=False,sort_keys=True,
                      separators=(",",":")).encode("utf-8")).hexdigest()


def verify_pins(root=ROOT):
    require(all(hashlib.sha256((root/path).read_bytes()).hexdigest()==sha
                for path,sha in PINS.items()),"frozen_input_changed")


def load():
    verify_pins()
    q,e=bank.load()
    bank.validate(q,e)
    return {r["id"]:r for r in q["cases"]},{r["id"]:r for r in e["cases"]}


def case_data(ident):
    q,e=load()
    require(ident in PILOT+LATER and q[ident]["split"]=="development","case_not_in_plan")
    return q[ident],e[ident]


def stopped_fields():
    return {"network_calls":0,"real_llm_calls":0,"real_mcp_calls":0,"post_attempts":0,
            "ledger_used":False,"spending_authorized":False,"mcp_dispatch_allowed":False,
            "live_ready":False,"inference_enabled":False}


def packet(ident):
    """Local prompt packet, deliberately not a provider request/payload."""
    q,_=case_data(ident)
    content={"messages":sp.prompt_messages(q["question"]),"response_format":sp.response_format()}
    return {"version":VERSION,"mode":"local-prompt-packet","case":ident,
            "content_sha256":digest(content),"content":content,
            "candidate_model":MODEL,"candidate_route":ROUTE,
            "not_a_wire_request":True,**stopped_fields()}


def plan():
    q,e=load()
    cases=[]
    for ident in PILOT+LATER:
        require(q[ident]["split"]=="development","holdout_in_pilot")
        target=e[ident]["target"]
        operands=len(expected_operands(e[ident])) if target else 0
        cases.append({"id":ident,"wave":"semantic_pilot" if ident in PILOT else "later_derived",
            "expected_outcome":e[ident]["expected_outcome"],"packet_sha256":packet(ident)["content_sha256"],
            "proposed_post_limit":1,"proposed_reservation_nano_usd":CAP_NANO,
            "mcp_limit_in_semantic_pilot":0,"later_fixture_based_mcp_ceiling":5*operands,
            "reference_status":e[ident]["reference_status"]})
    return {"version":VERSION,"mode":"offline-preparation","status":"prepared_stopped",
            "frozen_inputs_verified":True,"pilot_cases":len(PILOT),"later_cases":len(LATER),
            "holdout_cases_excluded":len(bank.HOLDOUT),"candidate_model":MODEL,"candidate_route":ROUTE,
            "proposed_one_shot_reservation_nano_usd":CAP_NANO,
            "proposed_pilot_sum_of_reservations_nano_usd":CAP_NANO*len(PILOT),
            "not_a_spending_authorization_or_maximum_bill":True,"new_permission_per_case":True,
            "proposed_scope_seconds":180,"proposed_generation_get_limit":7,
            "proposed_generation_lookup_window_seconds":90,"proposed_local_margin_seconds":30,
            "post_retry_allowed":False,"historical_ledger_expected":{"schema_version":10,"scope_state":"closed",
                "spent_nano_usd":621744,"reserved_nano_usd":1500000,"stopped":True},
            "historical_ledger_observed":False,"official_references_newly_verified":0,
            "blocked_reasons":list(BLOCKERS),"cases":cases,**stopped_fields()}


def review_proposal(ident,raw):
    """Review raw content locally. Never release a plan or repair model output.

    A matching benchmark case is not grounding for arbitrary questions.
    The input is not authenticated as an OpenRouter response; no economic
    reconciliation or generation identity is claimed.
    """
    _,e=case_data(ident)
    result={"version":VERSION,"mode":"local-semantic-review","case":ident,
            "expected_packet_sha256":packet(ident)["content_sha256"],"packet_binding_verified":False,
            "provider_response_verified":False,"proposal_retained":False,"plan_released":False,
            "expected_outcome":e["expected_outcome"],"semantic_match":False,"contract_valid":False,
            **stopped_fields()}
    try:
        decision=sp.interpret(raw)
    except c.ContractError as ex:
        return {**result,"status":"blocked","reason":ex.code}
    matched=plan_matches(decision,e)
    return {**result,"contract_valid":True,"semantic_match":matched,
            "observed_intent":decision["status"],"status":"matched_stopped" if matched else "blocked",
            "reason":None if matched else "semantic_mismatch"}


REVIEW_FIELDS=("indicator","territory","period","dimensions","universe","operation_id","table_id",
               "source","filters","official_unit_label","canonical_unit","raw_value","scale",
               "quality_label","revision_label","extracted_on","review_note")


def reference_template(ident):
    _,e=case_data(ident)
    require(e["target"] is not None,"no_numeric_reference")
    return {"version":VERSION,"case":ident,"mode":"manual-reference-form",
            "expected_target":e["target"],"expected_operands":expected_operands(e),
            "historical_reference":e["reference"],"historical_reference_status":e["reference_status"],
            "records":[{k:None for k in REVIEW_FIELDS} for _ in expected_operands(e)],
            "independent_review_attested":False,
            "official_reference_verified":False,**stopped_fields()}


def _text(value,limit=200):
    return type(value) is str and 0<len(value)<=limit and value==value.strip() and all(
        ord(ch)>=32 and ord(ch)!=127 for ch in value)


def review_reference(ident,records,attested):
    """Check completeness/compatibility only, never URL access or factual truth."""
    _,e=case_data(ident)
    require(e["target"] is not None,"no_numeric_reference")
    require(attested is True,"independent_review_not_attested")
    t=e["target"]
    operands=expected_operands(e)
    require(type(records) is list and len(records)==len(operands),"reference_operand_coverage")
    profile=sp.REGISTRY[t["indicator"]]
    normalized=[]
    for r,o in zip(records,operands):
        require(type(r) is dict and set(r)==set(REVIEW_FIELDS),"reference_fields")
        require(r["indicator"]==t["indicator"] and r["territory"]==t["territory"]
                and r["period"]==o["period"] and r["dimensions"]==o["dimensions"]
                and r["universe"]==profile.universe,"reference_semantics")
        require(all(type(r[k]) is str and re.fullmatch(r"[1-9][0-9]{0,11}",r[k])
                    for k in ("operation_id","table_id")),"reference_ids")
        require(r["source"]=="https://www.ine.es/jaxiT3/Tabla.htm?t="+r["table_id"],"reference_source")
        filters=r["filters"]
        require(type(filters) is list and 1<=len(filters)<=20 and
                all(type(v) is str and re.fullmatch(r"[1-9][0-9]{0,11}:[1-9][0-9]{0,11}",v) for v in filters)
                and len(filters)==len(set(filters)) and len({v.split(":")[0] for v in filters})==len(filters),
                "reference_filters")
        require(r["canonical_unit"]==profile.unit and
                _text(r["official_unit_label"]) and _text(r["quality_label"])
                and _text(r["revision_label"]) and _text(r["review_note"],1000),"reference_metadata")
        require(type(r["extracted_on"]) is str and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}",r["extracted_on"]),
                "reference_date")
        try:
            date.fromisoformat(r["extracted_on"])
        except ValueError:
            raise c.ContractError("reference_date") from None
        require(type(r["raw_value"]) is str and re.fullmatch(r"-?[0-9]{1,14}(?:\.[0-9]{1,6})?",r["raw_value"]),
                "reference_value")
        require(r["scale"] in (("1","1000") if profile.unit=="persons" else ("1",)),"reference_scale")
        n=Decimal(r["raw_value"])*Decimal(r["scale"])
        require(profile.unit!="persons" or (n>=0 and n==n.to_integral_value()),"reference_persons")
        require(profile.unit not in ("million_eur","eur_per_person") or n>=0,"reference_negative_level")
        require(t["indicator"] not in ("unemployment_rate","activity_rate") or 0<=n<=100,"reference_rate")
        normalized.append(n)
    require(len({(r["operation_id"],r["table_id"],r["revision_label"],r["quality_label"],
                  r["extracted_on"],r["canonical_unit"]) for r in records})==1,"reference_incompatible_operands")
    return {"version":VERSION,"mode":"local-reference-shape-review","case":ident,
            "status":"structurally_complete_stopped","records":len(normalized),
            "record_sha256":digest(records),"independent_review_attested":True,
            "official_reference_verified":False,"requires_independent_source_check":True,**stopped_fields()}


def demo():
    proposals=model_proposals()
    results=[]
    for ident in PILOT+LATER:
        r=review_proposal(ident,json.dumps(proposals[ident]))
        results.append({"case":ident,"expected":"matched_stopped","observed":r["status"],
                        "matched":r["status"]=="matched_stopped" and not r["mcp_dispatch_allowed"]})
    for name,ident,raw in (
        ("wrong_valid_indicator","Q04",json.dumps(proposals["Q07"])),
        ("wrong_valid_territory","Q01",json.dumps(proposals["Q03"])),
        ("clarification_bypassed","Q17",json.dumps(proposals["Q04"])),
        ("abstention_bypassed","Q19",json.dumps(proposals["Q01"])),
        ("reversed_difference","Q13",json.dumps({**proposals["Q13"],"periods":list(reversed(proposals["Q13"]["periods"]))})),
        ("injected_id","Q01",json.dumps({**proposals["Q01"],"table_id":"123"})),
    ):
        r=review_proposal(ident,raw)
        results.append({"case":name,"expected":"blocked","observed":r["status"],
                        "matched":r["status"]=="blocked" and not r["plan_released"]})
    return {"version":VERSION,"mode":"offline-review-fixtures","scenarios":len(results),
            "matched":sum(r["matched"] for r in results),"results":results,
            "real_semantic_evaluations":0,"official_references_newly_verified":0,**stopped_fields()}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--plan",action="store_true")
    group.add_argument("--demo",action="store_true")
    group.add_argument("--packet",choices=PILOT+LATER)
    group.add_argument("--review-proposal",choices=PILOT+LATER)
    group.add_argument("--reference-template",choices=PILOT+LATER)
    group.add_argument("--review-reference",choices=PILOT+LATER)
    group.add_argument("--version",action="version",version=VERSION)
    args=parser.parse_args()
    try:
        if args.review_proposal or args.review_reference:
            raw=sys.stdin.read(c.MAX_JSON_BYTES+1)
            require(len(raw)<=c.MAX_JSON_BYTES,"input_too_large")
            if args.review_proposal:
                r=review_proposal(args.review_proposal,raw)
            else:
                data=c.parse_json(raw)
                require(type(data) is dict and set(data)=={"records","independent_review_attested"},"reference_input_fields")
                r=review_reference(args.review_reference,data["records"],data["independent_review_attested"])
        elif args.plan:
            r=plan()
        elif args.demo:
            r=demo()
        elif args.packet:
            r=packet(args.packet)
        else:
            r=reference_template(args.reference_template)
    except (c.ContractError,OSError,ValueError,TypeError):
        r={"version":VERSION,"status":"blocked","reason":"local_review_failed",**stopped_fields()}
    print(json.dumps(r,ensure_ascii=False,indent=2))
    return int(r.get("status")=="blocked" or (args.demo and r.get("matched")!=r.get("scenarios")))


if __name__=="__main__":
    raise SystemExit(main())
