"""F4.3A offline contract explorer; no credentials, sockets, ledger or MCP."""
import argparse
from copy import deepcopy
import json

from backend.agent.contracts import VERSION, STAGES, ContractError, receive, schema, tool_definition

def fixtures():
    return {
        "interpret": {"intent":"query","indicator":["Población residente"],"territory":["Madrid"],
                      "period":[{"kind":"date","value":"2025-01-01","scope":"Población"}],
                      "dimensions":["Todas las edades","Total de sexos"],
                      "operation_queries":["Estadística Continua de Población"],"reason":"Búsqueda de población"},
        "operations": {"selected_operations":[{"candidate_ref":"op_001","reason":"Indicador pertinente",
                                               "table_queries":["Población por territorio"]}]},
        "tables": {"selected_tables":[{"table_ref":"table_001","reason":"Periodos pertinentes"}]},
        "groups": {"selected_groups":[{"table_ref":"table_001","group_ref":"group_001",
                                      "value_queries":["Madrid"],"reason":"Territorio"}]},
        "values": {"selections":[{"table_ref":"table_001","selected_values":[
            {"group_ref":"group_001","value_ref":"value_001"}],"reason":"Categoría propuesta"}]},
        "respond": {"evidence_refs":["evidence_001"],"calculation_refs":[],
                    "explanation":"Consultar el dato referenciado.","limitations":[]},
    }

def envelope(stage, payload, mode):
    if mode == "structured":
        return {"role":"assistant","content":json.dumps(payload),"tool_calls":[]}
    return {"role":"assistant","content":None,"tool_calls":[{"id":"call_fixture","type":"function",
        "function":{"name":tool_definition(stage)["function"]["name"],"arguments":json.dumps(payload)}}]}

def run_demo():
    result=[]
    for stage, payload in fixtures().items():
        for mode in ("structured","tool"):
            receive(stage,json.dumps(envelope(stage,payload,mode)),mode=mode)
            result.append({"stage":stage,"mode":mode,"outcome":"proposal_validated",
                           "references_authorized":False})
        malicious=deepcopy(payload)
        malicious["shell"]="fictional forbidden field"
        try:
            receive(stage,json.dumps(envelope(stage,malicious,"tool")),mode="tool")
        except ContractError as exc:
            result.append({"stage":stage,"mode":"tool","outcome":"rejected","reason":exc.code})
        else:
            raise RuntimeError("Invalid fixture accepted")
    return {"version":VERSION,"mode":"offline-fixtures","network_calls":0,"mcp_calls":0,
            "ledger_used":False,"validated_proposals":sum(x["outcome"]=="proposal_validated" for x in result),
            "rejected_proposals":sum(x["outcome"]=="rejected" for x in result),"results":result}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version",action="version",version=VERSION)
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--demo",action="store_true")
    group.add_argument("--schema",choices=STAGES)
    args=parser.parse_args()
    print(json.dumps(run_demo() if args.demo else schema(args.schema),indent=2,ensure_ascii=True))
    return 0

if __name__=="__main__":
    raise SystemExit(main())
