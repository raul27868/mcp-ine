"""F4.4C.1 provider-shaped fixtures. No transport or real inference."""
import argparse
import json

from backend.agent.context import QueryContext
from backend.agent.contracts import ContractError
from backend.agent.llm_adapter import VERSION, ProposalSession, RouteSpec
from experiments.agent_contracts import envelope, fixtures
from experiments.agent_context import row, value_proposal

ROUTE=RouteSpec("fixture/model","fixture/model-version","fixture/route","Fixture Provider")
QUESTION="Consulta sintética de población de territorio ficticio."


def completion(stage,mode,proposal):
    message=envelope(stage,proposal,mode)
    # Providers may omit tool_calls for structured outputs.
    if mode=="structured":
        message.pop("tool_calls")
    return {"id":"gen-fixture-"+stage+"-"+mode,"model":ROUTE.reported_model,"provider":ROUTE.reported_provider,
            "choices":[{"index":0,"finish_reason":"stop" if mode=="structured" else "tool_calls","message":message}],
            "usage":{"prompt_tokens":500,"completion_tokens":120,"total_tokens":620}}


def run_flow(mode):
    ctx=QueryContext("fixture-owner","fixture-query")
    adapter=ProposalSession(ctx,QUESTION,ROUTE)
    trace=[]
    def propose(payload):
        stage=ctx.stage
        request=adapter.prepare(mode)
        received=adapter.consume(request,json.dumps(completion(stage,mode,payload)))
        trace.append({"stage":stage,"mode":mode,"outcome":"proposal_validated",
                      "mcp_dispatch_allowed":received["mcp_dispatch_allowed"]})
    try:
        propose(fixtures()["interpret"])
        op=ctx.load_operations([row(None,"trace-ops",810001,"Operación ficticia")],complete=True)[0]["ref"]
        propose({"selected_operations":[{"candidate_ref":op,"reason":"Operación candidata","table_queries":["Tabla ficticia"]}]})
        table=ctx.load_tables([row(op,"trace-tables",820001,"Tabla ficticia")],complete=True)[0]["ref"]
        propose({"selected_tables":[{"table_ref":table,"reason":"Tabla candidata"}]})
        groups=ctx.load_groups([row(table,"trace-groups",830001,"Grupo A"),row(table,"trace-groups",830002,"Grupo B")],complete=True)
        a,b=[x["ref"] for x in groups]
        propose({"selected_groups":[{"table_ref":table,"group_ref":g,"value_queries":[],"reason":"Dimensión"} for g in (a,b)]})
        values=ctx.load_values([row(a,"trace-values-a",840001,"Valor A",850001),row(a,"trace-values-a",840002,"Valor B",850002),
                                row(b,"trace-values-b",840003,"Valor C",850003)],complete=True)
        propose(value_proposal(table,a,b,[x["ref"] for x in values]))
        evidence=ctx.load_evidence([{"table_ref":table,"trace_ref":"fixture-data","label":"Evidencia ficticia"}],validated=True)
        ctx.load_calculations([],validated=True)
        propose({"evidence_refs":[evidence[0]["ref"]],"calculation_refs":[],"explanation":"Propuesta ficticia","limitations":[]})
        return trace
    finally:
        adapter.close()


def bad_cases():
    cases=[]
    for case in ("wrong_model","wrong_provider","multiple_choices","truncated","refusal","token_limit","wrong_tool","mixed_channels"):
        ctx=QueryContext("fixture-owner","fixture-reject")
        adapter=ProposalSession(ctx,QUESTION,ROUTE)
        mode="tool" if case in ("wrong_tool","mixed_channels") else "structured"
        prepared=adapter.prepare(mode)
        body=completion("interpret",mode,fixtures()["interpret"])
        choice=body["choices"][0]
        if case=="wrong_model": body["model"]="fixture/other"
        if case=="wrong_provider": body["provider"]="other"
        if case=="multiple_choices": body["choices"].append(choice)
        if case=="truncated": choice["finish_reason"]="length"
        if case=="refusal": choice["message"]["refusal"]="Fixture refusal"
        if case=="token_limit": body["usage"]["completion_tokens"]=2000
        if case=="wrong_tool": choice["message"]["tool_calls"][0]["function"]["name"]="ine_select_operation"
        if case=="mixed_channels": choice["message"]["content"]="{}"
        try:
            adapter.consume(prepared,json.dumps(body))
        except ContractError as exc:
            cases.append({"case":case,"reason":exc.code,"context_closed":ctx.stage=="closed"})
        else:
            raise RuntimeError("Bad fixture accepted")
        finally:
            adapter.close()
    return cases


def run_demo():
    traces=[item for mode in ("structured","tool") for item in run_flow(mode)]
    rejected=bad_cases()
    return {"version":VERSION,"mode":"offline-provider-fixtures","validated_proposals":len(traces),
            "rejected_responses":len(rejected),"real_llm_calls":0,"real_mcp_calls":0,"network_calls":0,
            "ledger_used":False,"exact_route_verified":False,"billing_authorized":False,
            "trace":traces,"rejected":rejected}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version",action="version",version=VERSION)
    parser.add_argument("--demo",action="store_true",required=True)
    parser.parse_args()
    print(json.dumps(run_demo(),indent=2,ensure_ascii=True))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
