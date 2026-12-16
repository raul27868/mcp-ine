"""F4.4D.3.4: six-stage prompt and semantic gate experiments, fixtures only."""
import argparse
import asyncio
import json

from backend.agent.llm_adapter import AdapterError
from backend.agent.semantic_prompts import PROFILE
from experiments import agent_metadata_adaptation as adapted
from experiments import agent_semantic_policy as policy
from experiments import agent_wire_integration as integration
from experiments import agent_mcp_population as population
from experiments import agent_query_budget as accounting
from experiments import agent_durable_query as durable

VERSION="0.1.0"
CASES={
    "exact":("answered",6,5,None),
    "equivalent":("answered",6,5,None),
    "empty_indicator":("abstain",1,0,"query_fields_missing"),
    "empty_territory":("abstain",1,0,"query_fields_missing"),
    "empty_period":("abstain",1,0,"query_fields_missing"),
    "empty_operation_queries":("abstain",1,0,"query_fields_missing"),
    "missing_field":("abstain",1,0,"object_fields"),
    "clarify":("abstain",1,0,"fixed_query_policy"),
    "wrong_territory":("abstain",1,0,"fixed_query_policy"),
    "wrong_period":("abstain",1,0,"fixed_query_policy"),
    "broad_terms":("abstain",1,0,"fixed_query_policy"),
    "unapproved_terms":("abstain",1,0,"fixed_query_policy"),
    "empty_table_queries":("abstain",2,1,"query_fields_missing"),
    "wrong_group_terms":("abstain",4,3,"fixed_query_policy"),
    "foreign_value":("abstain",5,4,"unknown_or_foreign_reference"),
    "untrusted_field":("abstain",1,0,"object_fields"),
    "wrong_model":("abstain",1,0,"reported_identity_mismatch"),
    "extra_nonzero":("abstain",1,0,"economic_gate"),
}


def mutate(stage, proposal, case):
    if case=="equivalent":
        if stage=="interpret":
            proposal["indicator"]=["población residente"]
            proposal["territory"]=["Comunidad de Madrid"]
            proposal["dimensions"]=["Ambos sexos","Todas las edades"]
            proposal["operation_queries"]=["población residente"]
            proposal["reason"]="Una formulación diferente"
        if stage=="operations":
            proposal["selected_operations"][0]["table_queries"]=["población residente"]
        if stage=="groups":
            proposal["selected_groups"].reverse()
            for row in proposal["selected_groups"]:
                row["value_queries"]=row["value_queries"][:1]
        if stage=="values":
            proposal["selections"][0]["selected_values"].reverse()
    elif stage=="interpret":
        if case.startswith("empty_") and case[6:] in ("indicator","territory","period","operation_queries"):
            proposal[case[6:]]=[]
        if case=="missing_field": del proposal["indicator"]
        if case=="clarify":
            proposal["intent"]="clarify"
            proposal["operation_queries"]=[]
        if case=="wrong_territory": proposal["territory"]=["Madrid municipio"]
        if case=="wrong_period": proposal["period"][0]["value"]="2025-01-02"
        if case=="broad_terms": proposal["operation_queries"]=["población"]
        if case=="unapproved_terms": proposal["operation_queries"]=["población residente","fixture-unapproved"]
        if case=="untrusted_field": proposal["fixture-private-marker"]="fixture-secret-marker"
    elif stage=="operations" and case=="empty_table_queries":
        proposal["selected_operations"][0]["table_queries"]=[]
    elif stage=="groups" and case=="wrong_group_terms":
        proposal["selected_groups"][0]["value_queries"]=["otra categoría"]
    elif stage=="values" and case=="foreign_value":
        proposal["selections"][0]["selected_values"][0]["value_ref"]="value_99999999"
    return proposal


class Driver(integration.StageDriver):
    route=adapted.ROUTE
    prompt_profile=PROFILE
    canonical_operation_queries=staticmethod(policy.canonical_operation_queries)

    def __init__(self,lease,case):
        super().__init__(lease)
        self.case=case

    def check_fixed(self,stage,actual,expected,trace):
        diff=policy.differences(stage,actual,expected)
        trace["fixed_query_differences"]=diff
        if diff:
            raise AdapterError("fixed_query_policy")

    def protocol(self,stage,raw,digest):
        fault=self.case if stage=="interpret" and self.case in ("wrong_model","extra_nonzero") else "observed_shape"
        c,g=adapted.responses(stage,raw,fault)
        message=c["choices"][0]["message"]
        message["content"]=json.dumps(mutate(stage,json.loads(message["content"]),self.case))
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
        calls.append(tool)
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
        return {"case":case,"status":report["status"],"reason":report["reason"],
                "mcp_fixture_calls":len(calls),"post_fixture_calls":sum(w.methods.count("POST") for w in driver.wires),
                "get_fixture_calls":sum(w.methods.count("GET") for w in driver.wires),
                "all_connections_closed":all(w.closed==len(w.methods) for w in driver.wires),
                "context_closed":report["context_closed"],"stage_trace":driver.trace,"fixture_ledger":state}


def matched(result):
    status,posts,calls,reason=CASES[result["case"]]
    state=result["fixture_ledger"]
    return (result["status"]==status and result["reason"]==reason and result["post_fixture_calls"]==posts
            and result["mcp_fixture_calls"]==calls and result["get_fixture_calls"]==posts
            and result["context_closed"] and result["all_connections_closed"]
            and state["scope_state"]=="closed" and state["scope_stopped"] and state["stopped"]
            and state["reserved_nano_usd"]==0 and state["post_markers"]==posts
            and state["query_spent_nano_usd"]==33792*posts)


def demo():
    results=[asyncio.run(run(case)) for case in CASES]
    mismatches=[r["case"] for r in results if not matched(r)]
    return {"version":VERSION,"mode":"offline-semantic-fixtures","prompt_profile":PROFILE,
            "scenarios":len(results),"matched":len(results)-len(mismatches),"mismatches":mismatches,
            "cases":[{**{k:r[k] for k in ("case","status","reason","post_fixture_calls","mcp_fixture_calls")},
                      "last_shape":r["stage_trace"][-1].get("proposal_shape"),
                      "fixed_query_differences":r["stage_trace"][-1].get("fixed_query_differences")} for r in results],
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
