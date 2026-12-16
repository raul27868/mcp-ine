"""Allowlisted shape-only diagnostics for validated projected messages.

Never retain values, unknown field names, references, prompt text or raw output.
No validation outcome is changed by a diagnostic.
"""
from backend.agent.contracts import ContractError, parse_json, schema, TOOL_NAMES

VERSION = "0.1.0"
QUERY_FIELDS = ("indicator", "territory", "period", "operation_queries")


def _state(obj, key, spec):
    if key not in obj:
        return "missing"
    value = obj[key]
    if value is None:
        return "null"
    t = {"array":list, "object":dict, "string":str}[spec["type"]]
    if type(value) is not t:
        return "wrong_type"
    return "nonempty" if value else "empty"


def shape(stage, projected, mode):
    spec = schema(stage)
    try:
        msg = parse_json(projected)
        if type(msg) is not dict or set(msg)!={"role","content","tool_calls"} or msg["role"]!="assistant":
            return {"shape_status":"message_unavailable"}
        if mode=="structured" and msg["tool_calls"]==[] and type(msg["content"]) is str:
            raw=msg["content"]
        elif mode=="tool" and msg["content"] in (None,"") and type(msg["tool_calls"]) is list and len(msg["tool_calls"])==1:
            call=msg["tool_calls"][0]
            fn=call.get("function") if type(call) is dict else None
            if type(fn) is not dict or fn.get("name")!=TOOL_NAMES[stage] or type(fn.get("arguments")) is not str:
                return {"shape_status":"channel_unavailable"}
            raw=fn["arguments"]
        else:
            return {"shape_status":"channel_unavailable"}
        obj=parse_json(raw)
    except ContractError:
        return {"shape_status":"invalid_json"}
    if type(obj) is not dict:
        return {"shape_status":"not_object"}
    fields=spec["properties"]
    states={key:_state(obj,key,sub) for key,sub in fields.items()}
    result={"shape_status":"object","field_states":states,
            "unknown_field_count":len(set(obj)-set(fields))}
    if stage=="interpret":
        intent=obj.get("intent")
        result["intent"]=intent if type(intent) is str and intent in ("query","clarify","abstain") else None
        result["query_fields_missing"]=[k for k in QUERY_FIELDS if states[k]!="nonempty"] if intent=="query" else []
    if stage=="operations" and type(obj.get("selected_operations")) is list:
        rows=obj["selected_operations"]
        if len(rows)<=10:
            result["table_queries_missing_count"]=sum(type(row) is not dict or
                type(row.get("table_queries")) is not list or not row["table_queries"] for row in rows)
    return result
