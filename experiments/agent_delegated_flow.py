"""F4.4D.3.6: fixed-query division of LLM/Python responsibilities, offline only."""
import argparse
import asyncio
import json

from backend.agent.llm_adapter import AdapterError
from experiments import agent_delegated_contracts as delegated
from experiments import agent_metadata_adaptation as adapted
from experiments import agent_semantic_policy as policy
from experiments import agent_wire_integration as integration
from experiments import agent_mcp_population as population
from experiments import agent_query_budget as accounting
from experiments import agent_durable_query as durable

VERSION="0.1.0"
CASES={
    "total":("answered",6,5,None),
    "unspecified":("answered",6,5,None),
    "equivalent":("answered",6,5,None),
    "clarify":("abstain",1,0,"interpret_clarify"),
    "abstain":("abstain",1,0,"interpret_abstain"),
    "empty_indicator":("abstain",1,0,"query_fields_missing"),
    "empty_territory":("abstain",1,0,"query_fields_missing"),
    "empty_date":("abstain",1,0,"query_fields_missing"),
    "wrong_indicator":("abstain",1,0,"delegated_intent_mismatch"),
    "wrong_territory":("abstain",1,0,"delegated_intent_mismatch"),
    "wrong_date":("abstain",1,0,"delegated_intent_mismatch"),
    "subset":("abstain",1,0,"delegated_intent_mismatch"),
    "breakdown":("abstain",1,0,"delegated_intent_mismatch"),
    "unknown":("abstain",1,0,"delegated_intent_mismatch"),
    "inject_operation_queries":("abstain",1,0,"object_fields"),
    "inject_table_queries":("abstain",2,1,"object_fields"),
    "inject_value_queries":("abstain",4,3,"object_fields"),
    "foreign_operation":("abstain",2,1,"unknown_or_foreign_reference"),
    "missing_group":("abstain",4,3,"group_coverage_missing"),
    "foreign_value":("abstain",5,4,"unknown_or_foreign_reference"),
    "unknown_evidence":("abstain",6,5,"unknown_or_foreign_reference"),
    "wrong_model":("abstain",1,0,"reported_identity_mismatch"),
    "extra_nonzero":("abstain",1,0,"economic_gate"),
}


def fixture_proposal(stage,expected,case):
    """Fabricated model response; never used to build a real request."""
    if stage=="interpret":
        out={"intent":"query","indicator":"Población residente","territory":"Comunidad de Madrid",
             "date":population.PERIOD,"aggregation":"total","reason":"fixture explanation"}
        if case in ("unspecified","equivalent"): out["aggregation"]="unspecified"
        if case=="equivalent": out["indicator"]="población residente total";out["territory"]="Madrid, Comunidad de"
        if case in ("clarify","abstain"): out.update(intent=case,indicator="",territory="",date="",aggregation="unknown")
        if case in ("empty_indicator","empty_territory","empty_date"): out[case[6:]]=""
        if case=="wrong_indicator": out["indicator"]="Población ocupada"
        if case=="wrong_territory": out["territory"]="Madrid municipio"
        if case=="wrong_date": out["date"]="2025-01-02"
        if case in ("subset","breakdown","unknown"): out["aggregation"]=case
        if case=="inject_operation_queries": out["operation_queries"]=["fixture-private-text"]
        return out
    if stage=="operations":
        rows=expected["selected_operations"]
        out={"selected_operations":[{k:r[k] for k in ("candidate_ref","reason")} for r in rows]}
        if case=="inject_table_queries": out["selected_operations"][0]["table_queries"]=["fixture-private-text"]
        if case=="foreign_operation": out["selected_operations"][0]["candidate_ref"]="op_99999999"
        return out
    if stage=="groups":
        rows=expected["selected_groups"]
        out={"selected_groups":[{k:r[k] for k in ("table_ref","group_ref","reason")} for r in rows]}
        if case=="equivalent": out["selected_groups"].reverse()
        if case=="inject_value_queries": out["selected_groups"][0]["value_queries"]=["fixture-private-text"]
        if case=="missing_group": out["selected_groups"].pop()
        return out
    if stage=="values":
        if case=="foreign_value": expected["selections"][0]["selected_values"][0]["value_ref"]="value_99999999"
        if case=="equivalent": expected["selections"][0]["selected_values"].reverse()
    if stage=="respond" and case=="unknown_evidence": expected["evidence_refs"]=["evidence_99999999"]
    return expected


class Driver(integration.StageDriver):
    route=adapted.ROUTE
    prompt_profile=delegated.PROFILE
    def __init__(self,lease,case):
        super().__init__(lease)
        self.case=case

    def _new_adapter(self,ctx):
        return delegated.DelegatedSession(ctx,population.QUESTION,self.route)

    def check_fixed(self,stage,actual,expected,trace):
        diff=policy.differences(stage,actual,expected)
        trace["fixed_query_differences"]=diff
        if diff:
            raise AdapterError("fixed_query_policy")

    def protocol(self,stage,raw,digest):
        fault=self.case if stage=="interpret" and self.case in ("wrong_model","extra_nonzero") else "observed_shape"
        c,g=adapted.responses(stage,raw,fault)
        message=c["choices"][0]["message"]
        message["content"]=json.dumps(fixture_proposal(stage,json.loads(message["content"]),self.case))
        wire=integration.ScriptedWire(c,g,None)
        self.wires.append(wire)
        return adapted.AdaptedHTTP(factory=wire,key="fixture-not-a-key",deadline=self.deadline,
                                    digest=digest,pause=lambda _:None),accounting.quote(
            model=self.route.requested_model,input_per_million="0.03",output_per_million="0.20",
            extra_upper_usd="0.00072")


async def run(case):
    durable.require(case in CASES,"unknown_case")
    records=integration.records()
    calls=[]
    async def call(tool,args):
        payload=json.dumps(records[len(calls)])
        calls.append((tool,args))
        return {"tool":tool,"status":"ok","isError":False,"result":{
                "structuredContent":{"result":payload},"content":[{"type":"text","text":payload}]}}
    report=population.new_report()
    with adapted.AdaptedFixture(accept_residual=True) as fixture:
        with fixture.lease(grant=True) as lease:
            driver=Driver(lease,case)
            try:
                await population.flow(call,report,proposal_handler=driver)
            finally:
                driver.close()
        with fixture.lease() as lease:
            state=lease.status()
        # Verify actual dispatched fixture searches, not just output validity.
        canonical=True
        if calls: canonical=canonical and calls[0][1]["params"]["queries"]==list(population.OPERATION_TERMS)
        if len(calls)>1: canonical=canonical and calls[1][1]["params"]["operations"][0]["queries"]==list(population.TABLE_TERMS)
        if len(calls)>3:
            reqs=calls[3][1]["params"]["requests"]
            # Use synthetic IDs mapped to the fixture's reviewed group labels.
            by_id={str(g["Id"]):g["Nombre"] for g in records[2]["results_by_table"][0]["selected_variables"]}
            canonical=canonical and all(r.get("queries")==population.GROUP_CHOICES[by_id[r["group_id"]]][1] for r in reqs)
        return {"case":case,"status":report["status"],"reason":report["reason"],
                "mcp_fixture_calls":len(calls),"post_fixture_calls":sum(w.methods.count("POST") for w in driver.wires),
                "get_fixture_calls":sum(w.methods.count("GET") for w in driver.wires),
                "python_searches_verified":canonical if calls else None,
                "all_connections_closed":all(w.closed==len(w.methods) for w in driver.wires),
                "context_closed":report["context_closed"],"stage_trace":driver.trace,"fixture_ledger":state}


def matched(result):
    status,posts,calls,reason=CASES[result["case"]]
    state=result["fixture_ledger"]
    return (result["status"]==status and result["reason"]==reason and result["post_fixture_calls"]==posts
            and result["mcp_fixture_calls"]==calls and result["get_fixture_calls"]==posts
            and result["context_closed"] and result["all_connections_closed"]
            and result["python_searches_verified"]==(True if calls else None)
            and state["scope_state"]=="closed" and state["scope_stopped"] and state["stopped"]
            and state["reserved_nano_usd"]==0 and state["post_markers"]==posts
            and state["query_spent_nano_usd"]==33792*posts)


def demo():
    results=[asyncio.run(run(case)) for case in CASES]
    mismatches=[r["case"] for r in results if not matched(r)]
    return {"version":VERSION,"mode":"offline-delegated-fixtures","prompt_profile":delegated.PROFILE,
            "scenarios":len(results),"matched":len(results)-len(mismatches),"mismatches":mismatches,
            "cases":[{**{k:r[k] for k in ("case","status","reason","post_fixture_calls","mcp_fixture_calls","python_searches_verified")},
                      "last_shape":r["stage_trace"][-1].get("proposal_shape")} for r in results],
            "network_calls":0,"real_llm_calls":0,"real_mcp_calls":0,"real_ledger_used":False,
            "spending_authorized":False,"live_ready":False,"production_policy_enabled":False}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version",action="version",version=VERSION)
    grp=parser.add_mutually_exclusive_group(required=True)
    grp.add_argument("--demo",action="store_true")
    grp.add_argument("--case",choices=CASES)
    args=parser.parse_args()
    result=demo() if args.demo else asyncio.run(run(args.case))
    print(json.dumps(result,indent=2))
    return int(bool(result["mismatches"]) if args.demo else not matched(result))


if __name__=="__main__":
    raise SystemExit(main())
