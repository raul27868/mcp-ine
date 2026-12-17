"""Offline generalized flow with normalized synthetic catalogs and exact decimals.

No bank import, no HTTP, no real MCP or ledger. The caller supplies simulated
model content without the question ID. No live dispatcher exists here.
"""
import json
import re
from decimal import Decimal
from backend.agent import statistical_profiles as sp
from backend.agent.context import QueryContext
from backend.agent.contracts import ContractError
from experiments.agent_benchmark_fixtures import FixtureCatalog

VERSION = "0.1.0"


def require(ok, code):
    if not ok:
        raise ContractError(code)


def accept(ctx, p):
    ctx.accept(ctx.scope(),json.dumps({"role":"assistant","content":json.dumps(p),"tool_calls":[]}),
               mode="structured")


def project(records, stage, parent=None):
    return [{"parent_ref":parent,"trace_ref":"fixture-"+stage,"record":row} for row in records]


def selected(ctx, kind):
    rows=ctx.selected_sources(kind)
    require(len(rows)==1,"selection_count")
    return rows[0]


def validate_evidence(rows, plan, operand, table_id, filters):
    require(type(rows) is list and len(rows)==1,"evidence_count")
    row=rows[0]
    expected={"table_id":table_id,"source":f"fixture://statistical-bank/{table_id}",
              "indicator":plan["indicator"],"family":plan["family"],"universe":plan["universe"],
              "unit":plan["operand_unit"],"territory":plan["territory"],
              "period":operand["period"],"dimensions":operand["dimensions"],
              "quality":"fixture_definitive","synthetic":True}
    require(type(row) is dict and set(row)==set(expected)|{"filters","raw","scale","revision"},"evidence_shape")
    for k,v in expected.items():
        require(row[k]==v and (k!="synthetic" or row[k] is True),"evidence_"+k)
    require(type(row["filters"]) is list and len(row["filters"])==len(filters)
            and all(type(x) is str for x in row["filters"]) and set(row["filters"])==set(filters),
            "evidence_filters")
    require(type(row["revision"]) is str and re.fullmatch(r"fixture-v[1-9][0-9]{0,3}",row["revision"]),
            "evidence_revision")
    require(type(row["raw"]) is str and re.fullmatch(r"-?[0-9]{1,14}(?:\.[0-9]{1,6})?",row["raw"]),
            "evidence_numeric")
    require(row["scale"] in (("1","1000") if plan["operand_unit"]=="persons" else ("1",)),
            "evidence_scale")
    value=Decimal(row["raw"])*Decimal(row["scale"])
    if plan["operand_unit"]=="persons":
        require(value>=0 and value==value.to_integral_value(),"evidence_persons")
    elif plan["operand_unit"] in ("million_eur","eur_per_person"):
        require(value>=0,"evidence_negative_level")
    elif plan["indicator"] in ("unemployment_rate","activity_rate"):
        require(0<=value<=100,"evidence_rate_range")
    return {**row,"normalized_value":format(value,"f")}


def _operand(catalog, plan, operand, trace):
    ctx=QueryContext("offline-owner","synthetic-operand")
    entry={"period":operand["period"],"stages":[],"context_closed":False}
    trace.append(entry)
    try:
        # Legacy context used solely for reference/provenance stages. The
        # exact period remains in the v1 plan, not this placeholder scope.
        accept(ctx,{"intent":"query","indicator":[plan["indicator"]],
            "territory":[plan["territory"]["name"]],
            "period":[{"kind":"unspecified","value":"","scope":"Validated v1 plan"}],
            "dimensions":list(operand["dimensions"]),"operation_queries":plan["operation_search_terms"],
            "reason":"Offline v1 context bridge"})
        records,complete=catalog.operations()
        ctx.load_operations(project(records,"operations"),complete=complete)
        ref=sp.select_reviewed_ref(ctx,scope=ctx.scope(),kind="operations",expected_label=plan["family"])
        accept(ctx,{"selected_operations":[{"candidate_ref":ref,"reason":"Fixture family","table_queries":[plan["indicator"]]}]})
        op=selected(ctx,"operations")
        entry["stages"].append("operations")
        records,complete=catalog.tables_for(op["source_id"])
        refs=ctx.load_tables(project([x[0] for x in records],"tables",op["ref"]),complete=complete)
        review={r["ref"]:v[1] for r,v in zip(refs,records)}
        ref=sp.select_profile_table(ctx,scope=ctx.scope(),plan=plan,reviewed_tables=review,parent_ref=op["ref"])
        accept(ctx,{"selected_tables":[{"table_ref":ref,"reason":"Fixture descriptor"}]})
        table=selected(ctx,"tables")
        entry["stages"].append("tables")
        records,complete=catalog.groups(table["source_id"])
        refs=ctx.load_groups(project(records,"groups",table["ref"]),complete=complete)
        wanted={"territory":plan["territory"]["name"],**operand["dimensions"]}
        require(len(refs)==len(wanted) and {r["label"] for r in refs}==set(wanted),"group_coverage")
        group_refs={k:sp.select_reviewed_ref(ctx,scope=ctx.scope(),kind="groups",expected_label=k,parent_ref=table["ref"])
                    for k in wanted}
        accept(ctx,{"selected_groups":[{"table_ref":table["ref"],"group_ref":r,"value_queries":[wanted[k]],"reason":"Fixture group"}
                                      for k,r in group_refs.items()]})
        entry["stages"].append("groups")
        groups={r["ref"]:r["source_id"] for r in ctx.selected_sources("groups")}
        rows,complete=catalog.values(table["source_id"])
        require(type(rows) is dict and set(rows)==set(groups.values()),"value_coverage")
        projected=[]
        for ref,ident in groups.items():
            require(all(str(v["FK_Variable"])==ident for v in rows[ident]),"value_foreign_key")
            projected.extend(project(rows[ident],"values",ref))
        ctx.load_values(projected,complete=complete)
        chosen=[{"group_ref":ref,"value_ref":sp.select_reviewed_ref(ctx,scope=ctx.scope(),kind="values",
                 expected_label=wanted[k],parent_ref=ref)} for k,ref in group_refs.items()]
        accept(ctx,{"selections":[{"table_ref":table["ref"],"selected_values":chosen,"reason":"Fixture values"}]})
        filters=ctx.filter_plan()["tables"][0]["tv"]
        entry["stages"].append("values")
        rows=catalog.data(table["source_id"],filters,operand["period"])
        ev=validate_evidence(rows,plan,operand,table["source_id"],filters)
        # Evidence registry contains only externally validated local fixture data.
        refs=ctx.load_evidence([{"table_ref":table["ref"],"trace_ref":"fixture-data","label":"Synthetic observation"}],validated=True)
        ctx.load_calculations([],validated=True)
        accept(ctx,{"evidence_refs":[refs[0]["ref"]],"calculation_refs":[],"explanation":"Synthetic evidence","limitations":[]})
        entry["stages"].append("data")
        return ev
    finally:
        ctx.close()
        entry["context_closed"]=True


def calculate(plan, evidence):
    require(len(evidence)==len(plan["operands"]) and bool(evidence),"operand_coverage")
    require(len({(e["table_id"],e["revision"],e["unit"],e["quality"]) for e in evidence})==1,
            "incompatible_operands")
    numbers=[Decimal(e["normalized_value"]) for e in evidence]
    op=plan["operation"]
    if op=="identity":
        return format(numbers[0],"f")
    if op=="difference":
        return format(numbers[0]-numbers[1],"f")
    require(op=="series","unknown_operation")
    return [{"period":e["period"]["value"],"value":format(n,"f")} for e,n in zip(evidence,numbers)]


def run(question, raw_proposal, catalog=None):
    """The question only enters prompt construction; LLM response is a fixture.
    A wrong but valid interpretation can produce a synthetic answer; the
    independent evaluator must catch that. No claim of semantic grounding.
    """
    if catalog is None:
        catalog=FixtureCatalog()
    require(type(catalog) is FixtureCatalog and not catalog.calls,"fixture_catalog_required")
    result={"version":VERSION,"mode":"synthetic-offline","status":"abstain","reason":None,
            "clarify_fields":[],"plan":None,"evidence":[],"result":None,"response":None,
            "trace":[],"llm_fixture_calls":0,"mcp_fixture_calls":0,"real_mcp_calls":0,
            "real_llm_calls":0,"network_calls":0,"ledger_used":False,"mcp_dispatch_allowed":False,
            "spending_authorized":False,"live_ready":False,"synthetic":True}
    try:
        sp.prompt_messages(question)
        result["llm_fixture_calls"]=1
        decision=sp.interpret(raw_proposal)
        result.update(status=decision["status"],reason=decision["reason"],
                      clarify_fields=decision["clarify_fields"],plan=decision["plan"])
        if decision["status"]!="plan_validated":
            return result
        plan=decision["plan"]
        evidence=[_operand(catalog,plan,o,result["trace"]) for o in plan["operands"]]
        value=calculate(plan,evidence)
        result.update(status="answered",evidence=evidence,result=value,
                      response={"label":"SIMULACIÓN — datos ficticios, no oficiales",
                                "indicator":plan["indicator"],"territory":plan["territory"],
                                "operation":plan["operation"],"unit":plan["result_unit"],
                                "value":value,"sources":[e["source"] for e in evidence]})
    except ContractError as e:
        result.update(status="abstain",reason=e.code,evidence=[],result=None,response=None)
    except (KeyError,TypeError,ValueError,AttributeError,IndexError):
        result.update(status="abstain",reason="invalid_fixture_projection",evidence=[],result=None,response=None)
    finally:
        result["mcp_fixture_calls"]=len(catalog.calls)
        result["all_contexts_closed"]=all(x["context_closed"] for x in result["trace"])
    return result
