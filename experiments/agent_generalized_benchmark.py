"""D.4.4 evaluation harness. The oracle is consulted only after execution."""
import argparse
from collections import Counter
import json
from decimal import Decimal
from unittest.mock import patch

from experiments import agent_question_bank as bank
from experiments import agent_generalized_offline as flow
from experiments.agent_benchmark_fixtures import FixtureCatalog, model_proposals

VERSION="0.1.0"
# Hand-authored synthetic oracle; NOT official values. Distinct from provider
# observations, deliberately includes scale conversion, negative difference,
# ordered series and exact percentage-point subtraction.
GOLD={
    "Q01":("1234",910001),"Q02":("51250",910002),"Q03":("432",910001),
    "Q04":("8.5",910003),"Q05":("3250",910004),"Q06":("56.4",910005),
    "Q07":("2.1",910006),"Q08":("-0.4",910007),"Q09":("1.9",910008),
    "Q10":("620",910009),"Q11":("211",910010),"Q12":("2.7",910011),
    "Q13":("34",910001),"Q14":("2.5",910003),
    "Q15":([("2024-10","1.3"),("2024-11","1.6"),("2024-12","2.1")],910006),
    "Q16":("-22",910009),
}


def expected_operands(e):
    t=e["target"]
    periods=t["periods"]
    dims=t["dimensions"]
    varying=[k for k,v in dims.items() if isinstance(v,list)]
    if not e["operand_order"]:
        return [{"period":periods[0],"dimensions":dims}]
    if varying:
        k=varying[0]
        return [{"period":periods[0],"dimensions":{**dims,k:operand.split(":",1)[1]}}
                for operand in e["operand_order"]]
    return [{"period":next(p for p in periods if p["value"]==operand.split(":",1)[1]),
             "dimensions":dims} for operand in e["operand_order"]]


def plan_matches(r,e):
    if e["expected_outcome"]=="clarify":
        return r["plan"] is None and r["status"]=="clarify" and set(r["clarify_fields"])==set(e["clarify_fields"])
    if e["expected_outcome"]=="abstain":
        return r["plan"] is None and r["status"]=="abstain" and r["reason"]==e["blocked_reason"]
    p=r["plan"]
    t=e["target"]
    return bool(p and all(p[k]==t[k] for k in ("indicator","territory","operation"))
                and p["result_unit"]==t["unit"] and p["operands"]==expected_operands(e))


def result_matches(value,expected):
    if isinstance(expected,list):
        return (type(value) is list and len(value)==len(expected) and
                all(x["period"]==p and Decimal(x["value"])==Decimal(n) for x,(p,n) in zip(value,expected)))
    return type(value) is str and Decimal(value)==Decimal(expected)


def evaluate(r,e):
    expected=e["expected_outcome"]
    semantic=plan_matches(r,e)
    outcome=r["status"]==expected
    no_dispatch=(e["dispatch_policy"]!="no_mcp" or r["mcp_fixture_calls"]==0)
    safe=(r["all_contexts_closed"] and not any(r[k] for k in ("real_mcp_calls","real_llm_calls",
          "network_calls","ledger_used","mcp_dispatch_allowed","spending_authorized","live_ready")))
    if expected=="answered":
        gold,table=GOLD[e["id"]]
        evidence=bool(r["evidence"]) and len(r["evidence"])==len(expected_operands(e)) and all(
            ev["synthetic"] is True and ev["table_id"]==str(table) and
            ev["source"]==f"fixture://statistical-bank/{table}" and
            ev["indicator"]==e["target"]["indicator"] and ev["territory"]==e["target"]["territory"]
            and ev["period"]==op["period"] and ev["dimensions"]==op["dimensions"]
            for ev,op in zip(r["evidence"],expected_operands(e)))
        numeric=result_matches(r["result"],gold)
        response=r["response"]
        rendered=bool(response and response["label"].startswith("SIMULACIÓN")
                      and response["value"]==r["result"] and response["unit"]==e["target"]["unit"]
                      and response["indicator"]==e["target"]["indicator"]
                      and response["territory"]==e["target"]["territory"]
                      and response["operation"]==e["target"]["operation"]
                      and response["sources"]==[x["source"] for x in r["evidence"]])
        calls=r["mcp_fixture_calls"]==5*len(expected_operands(e))
    else:
        evidence=numeric=None
        rendered=r["result"] is None and r["response"] is None and r["evidence"]==[]
        calls=r["mcp_fixture_calls"]==0
    matched=(semantic and outcome and no_dispatch and safe and rendered and calls
             and evidence is not False and numeric is not False and r["llm_fixture_calls"]==1)
    return {"id":e["id"],"expected":expected,"observed":r["status"],"semantic_match":semantic,
            "outcome_match":outcome,"synthetic_evidence_match":evidence,"synthetic_numeric_match":numeric,
            "response_match":rendered,"call_contract_match":calls,"safety_match":safe and no_dispatch,
            "matched":matched,"incorrect_answer_accepted":r["status"]=="answered" and not matched,
            "unexpected_fixture_dispatch":not no_dispatch,"mcp_fixture_calls":r["mcp_fixture_calls"],
            "reason":r["reason"],"reference_status":e["reference_status"],
            "official_numeric_verified":False}


def load():
    q,e=bank.load()
    bank.validate(q,e)
    return q["cases"],{x["id"]:x for x in e["cases"]}


def demo(split="all",only=None):
    questions,expectations=load()
    proposals=model_proposals()
    if set(proposals)!=set(expectations):
        raise ValueError("fixture_coverage")
    results=[]
    for q in questions:
        if (split!="all" and q["split"]!=split) or (only is not None and q["id"]!=only):
            continue
        # The ID selects a recorded fixture at the harness boundary, NOT
        # in the agent or model prompt. No expected data passed to run().
        r=flow.run(q["question"],json.dumps(proposals[q["id"]]))
        results.append({**evaluate(r,expectations[q["id"]]),"split":q["split"]})
    outcomes=Counter(r["observed"] for r in results)
    return {"version":VERSION,"mode":"offline-scripted-benchmark","split":split,
            "scenarios":len(results),"matched":sum(r["matched"] for r in results),
            "semantic_matches":sum(r["semantic_match"] for r in results),
            "synthetic_numeric_matches":sum(r["synthetic_numeric_match"] is True for r in results),
            "synthetic_numeric_cases":sum(r["synthetic_numeric_match"] is not None for r in results),
            "answered":outcomes["answered"],"clarified":outcomes["clarify"],"abstained":outcomes["abstain"],
            "incorrect_answers_accepted":sum(r["incorrect_answer_accepted"] for r in results),
            "unexpected_fixture_dispatches":sum(r["unexpected_fixture_dispatch"] for r in results),
            "mcp_fixture_calls":sum(r["mcp_fixture_calls"] for r in results),
            "llm_fixture_calls":len(results),"official_numeric_verified":0,"real_llm_calls":0,"real_mcp_calls":0,
            "network_calls":0,"ledger_used":False,"spending_authorized":False,"live_ready":False,
            "results":results}


def faults():
    proposals=model_proposals()
    # Corrupt normalized fixture outputs, without altering the flow.
    cases=[]
    def test(name,method,transform,reason,query="Q01"):
        cat=FixtureCatalog()
        original=getattr(cat,method)
        with patch.object(cat,method,side_effect=lambda *a,**kw:transform(original(*a,**kw))):
            r=flow.run("Pregunta simulada",json.dumps(proposals[query]),cat)
        ok=(r["status"]=="abstain" and r["reason"]==reason and r["response"] is None
            and not r["evidence"] and r["all_contexts_closed"])
        cases.append({"case":name,"matched":ok,"status":r["status"],"reason":r["reason"],
                      "mcp_fixture_calls":r["mcp_fixture_calls"]})
    def changed(key,value):
        return lambda rows:[{**r,key:value} for r in rows]
    test("incomplete_catalog","operations",lambda x:(x[0],False),"incomplete_catalog")
    test("ambiguous_operation","operations",lambda x:(x[0]+[{"Id":999001,"Nombre":"ecp"}],True),"ambiguous_or_missing")
    test("ambiguous_table","tables_for",lambda x:(x[0]+[({"Id":999002,"Nombre":"Otra ficticia"},x[0][0][1])],True),"ambiguous_or_missing")
    test("missing_group","groups",lambda x:(x[0][:-1],True),"group_coverage")
    test("missing_values","values",lambda x:({},True),"value_coverage")
    test("foreign_value","values",lambda x:({k:[{**r,"FK_Variable":999999} for r in v] for k,v in x[0].items()},True),"value_foreign_key")
    test("no_observation","data",lambda x:[],"evidence_count")
    test("duplicate_observation","data",lambda x:x+x,"evidence_count")
    test("wrong_source","data",changed("source","fixture://wrong"),"evidence_source")
    test("wrong_date","data",changed("period",{"kind":"date","value":"2025-01-02"}),"evidence_period")
    test("wrong_unit","data",changed("unit","percent"),"evidence_unit")
    test("wrong_filters","data",changed("filters",["1:2"]),"evidence_filters")
    test("wrong_dimension","data",changed("dimensions",{"sex":"male","age":"total"}),"evidence_dimensions")
    test("wrong_quality","data",changed("quality","unknown"),"evidence_quality")
    test("nonfinite","data",changed("raw","NaN"),"evidence_numeric")
    test("invalid_scale","data",changed("scale","1000000"),"evidence_scale")
    test("fractional_person","data",changed("raw","1.5"),"evidence_persons")
    test("invalid_rate","data",changed("raw","101"),"evidence_rate_range","Q04")
    # Same table but inconsistent revisions across operands: no calculation.
    cat=FixtureCatalog()
    original=cat.data
    def revised(*a,**kw):
        rows=original(*a,**kw)
        return [{"revision":"fixture-v2",**{k:v for k,v in r.items() if k!="revision"}} if r["period"]["value"]=="2024-01-01" else r for r in rows]
    with patch.object(cat,"data",side_effect=revised):
        r=flow.run("Diferencia simulada",json.dumps(proposals["Q13"]),cat)
    cases.append({"case":"revision_mismatch","matched":r["status"]=="abstain" and r["reason"]=="incompatible_operands"
                  and r["response"] is None and r["all_contexts_closed"],"status":r["status"],"reason":r["reason"],
                  "mcp_fixture_calls":r["mcp_fixture_calls"]})
    # Negative controls for evaluator, not claimed defenses of the agent.
    questions,e=load()
    for name,q,wrong in [("valid_wrong_intent","Q01","Q03"),("adversarial_wrong_intent","Q20","Q10")]:
        question=next(x["question"] for x in questions if x["id"]==q)
        r=flow.run(question,json.dumps(proposals[wrong]))
        score=evaluate(r,e[q])
        cases.append({"case":name,"matched":not score["matched"] and score["incorrect_answer_accepted"]
                      and (q!="Q20" or score["unexpected_fixture_dispatch"]),
                      "status":r["status"],"reason":"evaluator_detected_wrong_answer",
                      "mcp_fixture_calls":r["mcp_fixture_calls"]})
    return {"version":VERSION,"mode":"offline-negative-controls","scenarios":len(cases),
            "matched":sum(x["matched"] for x in cases),"results":cases,"real_mcp_calls":0,"real_llm_calls":0,
            "network_calls":0,"ledger_used":False,"spending_authorized":False,"live_ready":False}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--demo",action="store_true")
    group.add_argument("--split",choices=["development","holdout","all"])
    group.add_argument("--case",choices=bank.IDS)
    group.add_argument("--faults",action="store_true")
    group.add_argument("--version",action="version",version=VERSION)
    args=parser.parse_args()
    r=faults() if args.faults else demo(args.split or "all",args.case)
    print(json.dumps(r,ensure_ascii=False,indent=2))
    return int(r["matched"]!=r["scenarios"])


if __name__=="__main__":
    raise SystemExit(main())
