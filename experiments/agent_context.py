"""F4.3B offline reference and filter-plan demonstration. All IDs fictitious."""
import argparse
import json
from backend.agent.context import VERSION, QueryContext, ContextError
from experiments.agent_contracts import fixtures, envelope

def submit(ctx, payload, mode="tool"):
    return ctx.accept(ctx.scope(),json.dumps(envelope(ctx.stage,payload,mode)),mode=mode)

def row(parent, trace, ident, label, fk=None):
    raw={"Id":ident,"Nombre":label}
    if fk is not None:
        raw["FK_Variable"]=fk
    return {"parent_ref":parent,"trace_ref":trace,"record":raw}

def to_values(owner="fixture-owner", query="fixture-query"):
    ctx=QueryContext(owner,query)
    submit(ctx,fixtures()["interpret"],"structured")
    ops=ctx.load_operations([row(None,"trace-ops",810001,"Operación ficticia")],complete=True)
    op=ops[0]["ref"]
    submit(ctx,{"selected_operations":[{"candidate_ref":op,"reason":"Operación candidata","table_queries":["Tabla ficticia"]}]})
    tables=ctx.load_tables([row(op,"trace-tables",820001,"Tabla ficticia")],complete=True)
    table=tables[0]["ref"]
    submit(ctx,{"selected_tables":[{"table_ref":table,"reason":"Tabla candidata"}]})
    groups=ctx.load_groups([row(table,"trace-groups",830001,"Grupo mixto ficticio"),
                            row(table,"trace-groups",830002,"Otra dimensión ficticia")],complete=True)
    first,second=[x["ref"] for x in groups]
    submit(ctx,{"selected_groups":[{"table_ref":table,"group_ref":g,"value_queries":[],"reason":"Dimensión"} for g in (first,second)]})
    values=ctx.load_values([row(first,"trace-values-a",840001,"Valor A",850001),
                            row(first,"trace-values-a",840002,"Valor B",850002),
                            row(second,"trace-values-b",840003,"Valor C",850003)],complete=True)
    return ctx,table,first,second,[x["ref"] for x in values]

def value_proposal(table,first,second,values):
    return {"selections":[{"table_ref":table,"selected_values":[
        {"group_ref":first,"value_ref":values[0]},
        {"group_ref":first,"value_ref":values[1]},
        {"group_ref":second,"value_ref":values[2]}],"reason":"Selección ficticia"}]}

def run_demo():
    ctx,table,first,second,values=to_values()
    other,_,_,_,foreign=to_values("other-owner","other-query")
    rejected=[]
    for case, proposal in (
        ("wrong_group",value_proposal(table,first,second,[values[2],values[1],values[2]])),
        ("foreign_value",value_proposal(table,first,second,[foreign[0],values[1],values[2]])),
        ("missing_group",{"selections":[{"table_ref":table,"selected_values":[
            {"group_ref":first,"value_ref":values[0]}],"reason":"Propuesta incompleta"}]})):
        try:
            submit(ctx,proposal)
        except ContextError as exc:
            rejected.append({"case":case,"reason":exc.code})
        else:
            raise RuntimeError("Invalid fixture accepted")
    submit(ctx,value_proposal(table,first,second,values))
    plan=ctx.filter_plan()
    evidence=ctx.load_evidence([{"table_ref":table,"trace_ref":"trace-evidence","label":"Evidencia ficticia"}],validated=True)
    ctx.load_calculations([],validated=True)
    submit(ctx,{"evidence_refs":[evidence[0]["ref"]],"calculation_refs":[],
                "explanation":"Propuesta no renderizada","limitations":[]})
    other.close()
    ctx.close()
    return {"version":VERSION,"mode":"offline-fixtures","network_calls":0,"mcp_calls":0,
            "ledger_used":False,"filter_plan":plan,"rejected":rejected,
            "contexts_closed":True,"response_rendered":False}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version",action="version",version=VERSION)
    parser.add_argument("--demo",action="store_true",required=True)
    parser.parse_args()
    print(json.dumps(run_demo(),indent=2,ensure_ascii=True))
    return 0

if __name__=="__main__":
    raise SystemExit(main())
