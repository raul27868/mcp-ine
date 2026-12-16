"""F4.3C: end-to-end OFFLINE fixture harness. No real LLM, MCP or ledger."""
import argparse
from copy import deepcopy
from dataclasses import dataclass
import json
from time import monotonic

from backend.agent.context import QueryContext
from backend.agent.contracts import ContractError
from backend.security.limits import MAX_LLM_CALLS, MAX_MCP_CALLS, MAX_QUERY_SECONDS
from experiments.agent_contracts import envelope
from experiments.agent_context import row
from experiments.response_diagnostics import OPERATIONS, TABLES, GROUPS, VALUES, DATA, diagnose, payload_of

VERSION = "0.1.1"
QUESTION = "Población del Territorio ficticio el 1 de enero de 2025"
PERIOD = "2025-01-01"
REGION = "Territorio ficticio"
SOURCE = "fixture-source-820001"
OP, TABLE, G1, G2 = "810001", "820001", "830001", "830002"
TV = ["850001:840001", "850002:840002", "850003:840003"]
TOOLS = (OPERATIONS, TABLES, GROUPS, VALUES, DATA)
SCENARIOS = ("success", "invented_text", "clarify", "abstain", "bad_tool",
             "unknown_operation", "wrong_group", "missing_group", "partial",
             "blocked", "functional_error", "mcp_error", "timeout",
             "communication_error", "divergent_channels", "unexpected_response",
             "missing_fk", "wrong_period", "wrong_unit", "wrong_source",
             "wrong_filters", "wrong_table", "bad_value", "wrong_territory", "wrong_quality", "wrong_scale", "partial_error", "unknown_evidence",
             "interrupted", "llm_limit", "mcp_limit", "time_limit")
class FlowError(RuntimeError):
    def __init__(self, code):
        super().__init__(code)
        self.code = code

@dataclass(frozen=True)
class Limits:
    llm: int = MAX_LLM_CALLS
    mcp: int = MAX_MCP_CALLS
    seconds: int = MAX_QUERY_SECONDS
    def __post_init__(self):
        if any(type(n) is not int or not 1 <= n <= maximum for n,maximum in
               ((self.llm,MAX_LLM_CALLS),(self.mcp,MAX_MCP_CALLS),(self.seconds,MAX_QUERY_SECONDS))):
            raise FlowError("invalid_limits")

class ScriptedLLM:
    """Produces only fixture proposals; does not know actual MCP IDs."""
    def __init__(self, scenario):
        self.scenario=scenario
    def propose(self, stage, context):
        s=self.scenario
        if stage == "interpret":
            intent=s if s in ("clarify","abstain") else "query"
            proposal={"intent":intent,"indicator":["Población ficticia"],"territory":[REGION],
                      "period":[{"kind":"date","value":PERIOD,"scope":"Población ficticia"}],
                      "dimensions":["Dimensiones ficticias"],"operation_queries":["Población ficticia"] if intent=="query" else [],
                      "reason":"Interpretación ficticia"}
        elif stage == "operations":
            proposal={"selected_operations":[{"candidate_ref":"op_99999999" if s=="unknown_operation" else context[0]["ref"],
                                               "reason":"Candidata","table_queries":["Tabla ficticia"]}]}
        elif stage == "tables":
            proposal={"selected_tables":[{"table_ref":x["ref"],"reason":"Candidata"} for x in context]}
        elif stage == "groups":
            proposal={"selected_groups":[{"table_ref":x["parent_ref"],"group_ref":x["ref"],
                                          "value_queries":[],"reason":"Dimensión"} for x in context]}
        elif stage == "values":
            table, candidates = context
            selected=[{"group_ref":x["parent_ref"],"value_ref":x["ref"]} for x in candidates]
            if s=="wrong_group":
                selected[0]["group_ref"]=selected[-1]["group_ref"]
            if s=="missing_group":
                selected.pop()
            proposal={"selections":[{"table_ref":table,"selected_values":selected,"reason":"Categorías ficticias"}]}
        elif stage == "respond":
            proposal={"evidence_refs":["evidence_99999999" if s=="unknown_evidence" else context[0]["ref"]],
                      "calculation_refs":[],"explanation":"Inventar 999999 personas" if s=="invented_text" else "Texto ficticio",
                      "limitations":[]}
        else:
            raise FlowError("unknown_stage")
        mode="structured" if stage=="interpret" else "tool"
        message=envelope(stage,proposal,mode)
        if s=="bad_tool" and stage=="values":
            message["tool_calls"][0]["function"]["name"]="ine_select_multiple_table_data"
        return mode,json.dumps(message)

class FixtureMCP:
    """Five fixed fake operations; the argument shapes are fixture contracts."""
    def __init__(self, scenario):
        self.scenario=scenario
        self.calls=[]
        self.closed=False

    def close(self):
        self.closed=True

    def call(self, tool, args):
        if self.closed or len(self.calls)>=len(TOOLS) or tool!=TOOLS[len(self.calls)]:
            raise FlowError("fixture_sequence_violation")
        expected={
            OPERATIONS:{"terms":["Población ficticia"]},
            TABLES:{"operations":[{"operation_id":OP,"table_queries":["Tabla ficticia"]}]},
            GROUPS:{"table_ids":[TABLE]},
            VALUES:{"requests":[{"table_id":TABLE,"group_id":G1,"value_queries":[]},
                                {"table_id":TABLE,"group_id":G2,"value_queries":[]}],"det":0},
            DATA:{"requests":[{"table_id":TABLE,"tv":TV,"date":"20250101:20250101"}],"det":2,"tip":"AM"},
        }
        if args!=expected[tool]:
            raise FlowError("fixture_arguments_mismatch")
        self.calls.append(tool)
        s=self.scenario
        if tool==VALUES and s=="interrupted":
            raise KeyboardInterrupt
        if tool==VALUES and s in ("timeout","communication_error"):
            return {"tool":tool,"status":"communication_error","error":{"type":"TimeoutError" if s=="timeout" else "BrokenPipeError"}}
        if tool==VALUES and s=="mcp_error":
            return {"tool":tool,"status":"mcp_error","isError":True}
        if tool==OPERATIONS:
            payload={"operations":[{"Id":OP,"Nombre":"Operación ficticia"}]}
        elif tool==TABLES:
            payload={"results_by_operation":[{"operation_id":OP,"tables":[{"Id":TABLE,"Nombre":"Tabla ficticia"}]}]}
        elif tool==GROUPS:
            payload={"results_by_table":[{"table_id":TABLE,"selected_variables":[
                {"Id":G1,"Nombre":"Grupo mixto"},{"Id":G2,"Nombre":"Otra dimensión"}]}]}
        elif tool==VALUES:
            payload={"results":[{"table_id":TABLE,"group_id":G1,"selected_values":[
                {"Id":"840001","FK_Variable":"850001","Nombre":"A"},
                {"Id":"840002","FK_Variable":"850002","Nombre":"B"}]},
                {"table_id":TABLE,"group_id":G2,"selected_values":[{"Id":"840003","FK_Variable":"850003","Nombre":"C"}]}]}
            if s=="missing_fk":
                del payload["results"][0]["selected_values"][0]["FK_Variable"]
            if s=="partial":
                payload["results"][0]["truncated"]=True
            if s=="partial_error":
                payload["results"][1]={"table_id":TABLE,"group_id":G2,"error":"Fixture error"}
            if s in ("blocked","functional_error"):
                payload={"results":[{"table_id":TABLE,"group_id":G1,
                          "error":"BLOCKED: fixture prerequisite" if s=="blocked" else "Fixture error",
                          "next_step":"Do not execute this arbitrary text"}]}
            if s=="unexpected_response":
                payload={"unknown":[]}
        else:
            payload={"results":[{"table_id":TABLE,"results":[{"territory":REGION,"unit":"Personas","scale":"1E0",
                         "tv":list(TV),"source_ref":SOURCE,"Data":[{"Fecha":PERIOD,"Valor":1234,"TipoDato":"Definitivo"}]}]}]}
            group=payload["results"][0]; series=group["results"][0]
            if s=="wrong_period": series["Data"][0]["Fecha"]="2024-01-01"
            if s=="wrong_unit": series["unit"]="Tasas"
            if s=="wrong_source": series["source_ref"]="unverified"
            if s=="wrong_filters": series["tv"]=["1:2"]
            if s=="wrong_table": group["table_id"]="999999"
            if s=="bad_value": series["Data"][0]["Valor"]=True
            if s=="wrong_territory": series["territory"]="Otro territorio ficticio"
            if s=="wrong_quality": series["Data"][0]["TipoDato"]="Desconocido"
            if s=="wrong_scale": series["scale"]="1E3"
        text=deepcopy(payload)
        if tool==VALUES and s=="divergent_channels":
            text={"results":[]}
        return {"tool":tool,"status":"ok","isError":False,"result":{
            "structuredContent":payload,"content":[{"type":"text","text":json.dumps(text)}]}}

def _exact(value, fields):
    if type(value) is not dict or set(value)!=set(fields):
        raise FlowError("projection_shape")
    return value

def _list(value):
    if type(value) is not list or not 1<=len(value)<=500:
        raise FlowError("projection_count")
    return value

def project(stage,payload,ctx):
    """Fixture-specific source projection; preserve original per-object FK/Id."""
    if stage=="operations":
        return [{"parent_ref":None,"trace_ref":"fixture-operations","record":x}
                for x in _list(_exact(payload,["operations"])["operations"])]
    outer,inner,parent_kind,parent_id = {
        "tables":("results_by_operation","tables","operations","operation_id"),
        "groups":("results_by_table","selected_variables","tables","table_id"),
        "values":("results","selected_values","groups","group_id")}[stage]
    parents=ctx.selected_sources(parent_kind)
    table_map={x["ref"]:x["source_id"] for x in ctx.selected_sources("tables")} if stage=="values" else {}
    lookup={(table_map[x["parent_ref"]],x["source_id"]) if stage=="values" else x["source_id"]:x["ref"] for x in parents}
    rows=[]; seen=set()
    for group in _list(_exact(payload,[outer])[outer]):
        _exact(group,[parent_id,inner]+(["table_id"] if stage=="values" else []))
        key=(group["table_id"],group[parent_id]) if stage=="values" else group[parent_id]
        if (stage=="values" and (type(key[0]) is not str or type(key[1]) is not str)) or (stage!="values" and type(key) is not str):
            raise FlowError("projection_parent")
        if key not in lookup or key in seen:
            raise FlowError("projection_parent")
        seen.add(key)
        for item in _list(group[inner]):
            if len(rows)>=500:
                raise FlowError("projection_count")
            rows.append({"parent_ref":lookup[key],"trace_ref":"fixture-"+stage,"record":item})
    if seen!=set(lookup):
        raise FlowError("projection_coverage")
    return rows

def validate_evidence(payload, plan, interpretation):
    """Strict single synthetic observation contract; not a general INE validator."""
    if interpretation["period"] != [{"kind":"date","value":PERIOD,"scope":"Población ficticia"}] or interpretation["territory"] != [REGION]:
        raise FlowError("fixture_period_or_territory")
    if len(plan["tables"])!=1:
        raise FlowError("fixture_table_count")
    expected=plan["tables"][0]
    groups=_list(_exact(payload,["results"])["results"])
    if len(groups)!=1:
        raise FlowError("evidence_coverage")
    group=_exact(groups[0],["table_id","results"])
    if group["table_id"]!=expected["table_id"]:
        raise FlowError("evidence_table")
    series_list=_list(group["results"])
    if len(series_list)!=1:
        raise FlowError("evidence_coverage")
    series=_exact(series_list[0],["territory","unit","scale","tv","source_ref","Data"])
    if series["territory"]!=REGION: raise FlowError("evidence_territory")
    if series["unit"]!="Personas" or series["scale"]!="1E0": raise FlowError("evidence_unit")
    if series["source_ref"]!=SOURCE: raise FlowError("evidence_source")
    if series["tv"]!=expected["tv"]: raise FlowError("evidence_filters")
    data=_list(series["Data"])
    if len(data)!=1: raise FlowError("evidence_coverage")
    record=_exact(data[0],["Fecha","Valor","TipoDato"])
    if record["Fecha"]!=PERIOD: raise FlowError("evidence_period")
    if type(record["Valor"]) is not int or not 0<=record["Valor"]<=10**12: raise FlowError("evidence_value")
    if record["TipoDato"]!="Definitivo": raise FlowError("evidence_quality")
    return {"table_ref":expected["table_ref"],"table_id":expected["table_id"],"territory":REGION,
            "period":record["Fecha"],"value":record["Valor"],"unit":series["unit"],"scale":series["scale"],
            "quality":record["TipoDato"],"source_ref":SOURCE,"filters":list(series["tv"])}

def run_case(scenario, *, limits=None, clock=monotonic, proposal_handler=None):
    if scenario not in SCENARIOS:
        raise FlowError("unknown_scenario")
    limits=limits or Limits(llm=2 if scenario=="llm_limit" else MAX_LLM_CALLS,
                            mcp=2 if scenario=="mcp_limit" else MAX_MCP_CALLS)
    ctx=QueryContext("fixture-owner","fixture-query")
    llm,mcp=ScriptedLLM(scenario),FixtureMCP(scenario)
    if scenario=="time_limit" and clock is monotonic:
        # Simulated elapsed clock; exercise the same time guard without sleeping.
        ticks=iter((0,limits.seconds))
        clock=lambda: next(ticks,limits.seconds)
    started=clock()
    result={"case":scenario,"status":"abstain","reason":None,"llm_fixture_calls":0,"mcp_fixture_calls":0,
            "trace":[],"response":None,"evidence":None}
    def time_check():
        elapsed=clock()-started
        if elapsed<0 or elapsed>=limits.seconds:
            raise FlowError("time_limit")
    def propose(stage, projected):
        time_check()
        if result["llm_fixture_calls"]>=limits.llm: raise FlowError("llm_limit")
        scope=ctx.scope()
        if scope.stage!=stage: raise FlowError("stage_mismatch")
        result["llm_fixture_calls"]+=1
        mode,raw=llm.propose(stage,deepcopy(projected))
        time_check()
        if proposal_handler is None:
            ctx.accept(scope,raw,mode=mode)
        else:
            proposal_handler(ctx,stage,mode,raw)
            time_check()
        result["trace"].append({"stage":stage,"proposal":"accepted"})
    def get(tool,args,stage):
        time_check()
        if ctx.stage!=stage: raise FlowError("stage_mismatch")
        if result["mcp_fixture_calls"]>=limits.mcp: raise FlowError("mcp_limit")
        result["mcp_fixture_calls"]+=1
        entry=mcp.call(tool,deepcopy(args))
        time_check()
        classification=diagnose(entry)["classification"]
        result["trace"].append({"tool":tool,"classification":classification})
        if classification!="SUCCESS":
            raise FlowError(classification)
        return payload_of(entry["result"])[0]
    try:
        propose("interpret",[])
        if ctx.stage in ("clarify","abstain"):
            result.update(status=ctx.stage,reason="terminal_intent")
            return result
        intent=ctx.accepted_proposal("interpret")
        payload=get(OPERATIONS,{"terms":intent["operation_queries"]},"load_operations")
        op=ctx.load_operations(project("operations",payload,ctx),complete=True)
        propose("operations",op)
        by_ref={x["candidate_ref"]:x for x in ctx.accepted_proposal("operations")["selected_operations"]}
        args={"operations":[{"operation_id":x["source_id"],"table_queries":by_ref[x["ref"]]["table_queries"]}
                            for x in ctx.selected_sources("operations")]}
        payload=get(TABLES,args,"load_tables")
        tables=ctx.load_tables(project("tables",payload,ctx),complete=True)
        propose("tables",tables)
        selected=ctx.selected_sources("tables")
        payload=get(GROUPS,{"table_ids":[x["source_id"] for x in selected]},"load_groups")
        groups=ctx.load_groups(project("groups",payload,ctx),complete=True)
        propose("groups",groups)
        table_ids={x["ref"]:x["source_id"] for x in selected}
        by_ref={x["group_ref"]:x for x in ctx.accepted_proposal("groups")["selected_groups"]}
        args={"requests":[{"table_id":table_ids[x["parent_ref"]],"group_id":x["source_id"],
                          "value_queries":by_ref[x["ref"]]["value_queries"]} for x in ctx.selected_sources("groups")],"det":0}
        payload=get(VALUES,args,"load_values")
        values=ctx.load_values(project("values",payload,ctx),complete=True)
        if len(selected)!=1: raise FlowError("fixture_table_count")
        propose("values",(selected[0]["ref"],values))
        plan=ctx.filter_plan()
        # Explicit fixture period only. No implicit date conversion, real dispatch,
        # nult/date conflict or use of a model-written tv.
        if intent["period"] != [{"kind":"date","value":PERIOD,"scope":"Población ficticia"}] or intent["territory"]!=[REGION]:
            raise FlowError("fixture_period_or_territory")
        compact=PERIOD.replace("-","")
        args={"requests":[{"table_id":x["table_id"],"tv":x["tv"],"date":compact+":"+compact}
                         for x in plan["tables"]],"det":2,"tip":"AM"}
        payload=get(DATA,args,"filter_plan")
        evidence=validate_evidence(payload,plan,intent)
        projected=ctx.load_evidence([{"table_ref":evidence["table_ref"],"trace_ref":"fixture-data","label":"Observación ficticia"}],validated=True)
        ctx.load_calculations([],validated=True)
        propose("respond",projected)
        time_check()
        # Discard ALL model-authored prose; deterministic answer only from evidence.
        result.update(status="answered",reason=None,evidence=evidence,response=
                      f"SIMULACIÓN: {evidence['territory']}, {evidence['period']}: {evidence['value']} {evidence['unit']}. Fuente ficticia: {evidence['source_ref']}.")
    except (ContractError,FlowError) as exc:
        result["reason"]=exc.code
    except KeyboardInterrupt:
        result["reason"]="INTERRUPTED"
    finally:
        ctx.close()
        mcp.close()
        result["context_closed"]=ctx.stage=="closed"
        result["fixture_mcp_closed"]=mcp.closed
        result["network_calls"]=0
        result["real_mcp_calls"]=0
        result["real_llm_calls"]=0
        result["ledger_used"]=False
        result["real_cost_usd"]=None
    return result

EXPECTED={"success":("answered",None), "invented_text":("answered",None),
          "clarify":("clarify","terminal_intent"),"abstain":("abstain","terminal_intent"),
          "bad_tool":("abstain","tool_not_allowed_in_stage"),"unknown_operation":("abstain","unknown_or_foreign_reference"),
          "wrong_group":("abstain","wrong_parent"),"missing_group":("abstain","group_coverage_missing"),
          "partial":("abstain","PARTIAL"),"blocked":("abstain","BLOCKED"),"functional_error":("abstain","FUNCTIONAL_ERROR"),
          "mcp_error":("abstain","MCP_ERROR"),"timeout":("abstain","TIMEOUT"),"communication_error":("abstain","COMMUNICATION_ERROR"),
          "divergent_channels":("abstain","UNEXPECTED_RESPONSE"),"unexpected_response":("abstain","UNEXPECTED_RESPONSE"),
          "missing_fk":("abstain","source_projection_shape"),"wrong_period":("abstain","evidence_period"),
          "wrong_unit":("abstain","evidence_unit"),"wrong_source":("abstain","evidence_source"),
          "wrong_filters":("abstain","evidence_filters"),"wrong_table":("abstain","evidence_table"),"bad_value":("abstain","evidence_value"),
          "wrong_territory":("abstain","evidence_territory"),"wrong_quality":("abstain","evidence_quality"),
          "wrong_scale":("abstain","evidence_unit"),"partial_error":("abstain","PARTIAL"),
          "unknown_evidence":("abstain","unknown_or_foreign_reference"),"interrupted":("abstain","INTERRUPTED"),
          "llm_limit":("abstain","llm_limit"),"mcp_limit":("abstain","mcp_limit"),"time_limit":("abstain","time_limit")}

def run_demo():
    results=[run_case(case) for case in SCENARIOS]
    matches=sum((r["status"],r["reason"])==EXPECTED[r["case"]] and r["context_closed"] and r["fixture_mcp_closed"] for r in results)
    return {"version":VERSION,"mode":"offline-fixture-flow","scenarios":len(results),"matched":matches,
            "network_calls":0,"real_mcp_calls":0,"real_llm_calls":0,"ledger_used":False,"results":results}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version",action="version",version=VERSION)
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--demo",action="store_true")
    group.add_argument("--case",choices=SCENARIOS)
    args=parser.parse_args()
    response=run_demo() if args.demo else run_case(args.case)
    passed=not args.demo or response["matched"]==response["scenarios"]
    if args.demo:
        # Compact console report; --case displays full per-scenario trace.
        results=response.pop("results")
        response["answered"]=sum(r["status"]=="answered" for r in results)
        response["clarified"]=sum(r["status"]=="clarify" for r in results)
        response["abstained"]=sum(r["status"]=="abstain" for r in results)
        response["all_contexts_closed"]=all(r["context_closed"] and r["fixture_mcp_closed"] for r in results)
        response["mismatches"]=[r["case"] for r in results if
            (r["status"],r["reason"])!=EXPECTED[r["case"]] or not r["context_closed"] or not r["fixture_mcp_closed"]]
    print(json.dumps(response,indent=2,ensure_ascii=True))
    return 0 if passed else 1

if __name__=="__main__":
    raise SystemExit(main())
