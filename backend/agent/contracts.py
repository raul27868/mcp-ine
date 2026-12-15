"""F4.3A: strict proposal schemas and local validation. No tool execution.

The stage is supplied by Python; proposals are untrusted data.
Schemas are a supported subset of JSON Schema, not a generic schema engine.
"""
from copy import deepcopy
from datetime import date
import json
import re
import unicodedata

VERSION = "0.1.0"
MAX_JSON_BYTES = 32768
MAX_QUERY_TERMS = 15
STAGES = ("interpret", "operations", "tables", "groups", "values", "respond")
TOOL_NAMES = {stage: "propose_" + stage for stage in STAGES}

class ContractError(ValueError):
    """Fixed diagnostic codes only; never echoes untrusted values."""
    def __init__(self, code):
        super().__init__(code)
        self.code = code

def string(maximum, minimum=1, **extra):
    return {"type": "string", "minLength": minimum, "maxLength": maximum, **extra}

def array(items, maximum, minimum=0, unique=True):
    return {"type": "array", "items": items, "minItems": minimum, "maxItems": maximum,
            "uniqueItems": unique}

def obj(**fields):
    return {"type": "object", "properties": fields, "required": list(fields),
            "additionalProperties": False}

def ref(prefix):
    return string(24, pattern=r"^" + prefix + r"_[0-9]{3,8}$")

TERMS = array(string(160), MAX_QUERY_TERMS)
REASON = string(500)
PERIOD = obj(kind=string(16, enum=["date", "date_range", "quarter", "year", "latest", "unspecified"]),
             value=string(32, 0), scope=string(160))
_SCHEMAS = {
    "interpret": obj(intent=string(12, enum=["query", "clarify", "abstain"]),
                     indicator=array(string(160), 10),
                     territory=array(string(160), 10),
                     period=array(PERIOD, 10),
                     dimensions=array(string(160), 20),
                     operation_queries=TERMS, reason=REASON),
    "operations": obj(selected_operations=array(
        obj(candidate_ref=ref("op"), reason=REASON, table_queries=TERMS), 10, 1)),
    "tables": obj(selected_tables=array(obj(table_ref=ref("table"), reason=REASON), 20, 1)),
    "groups": obj(selected_groups=array(
        obj(table_ref=ref("table"), group_ref=ref("group"), value_queries=TERMS,
            reason=REASON), 20, 1)),
    "values": obj(selections=array(obj(table_ref=ref("table"),
        selected_values=array(obj(group_ref=ref("group"), value_ref=ref("value")), 20, 1),
        reason=REASON), 20, 1)),
    "respond": obj(evidence_refs=array(ref("evidence"), 20),
                   calculation_refs=array(ref("calc"), 20), explanation=string(2000),
                   limitations=array(string(500), 10)),
}

def schema(stage):
    if not isinstance(stage, str) or stage not in _SCHEMAS:
        raise ContractError("unknown_stage")
    return deepcopy(_SCHEMAS[stage])

def tool_definition(stage):
    spec = schema(stage)
    return {"type": "function", "function": {"name": TOOL_NAMES[stage],
        "description": "Submit a proposal for Python validation; never executes a tool.",
        "strict": True, "parameters": spec}}

def response_format(stage):
    spec = schema(stage)
    return {"type": "json_schema", "json_schema": {"name": "proposal_" + stage,
            "strict": True, "schema": spec}}

def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ContractError("duplicate_json_key")
        result[key] = value
    return result

def _reject_constant(_):
    raise ContractError("nonfinite_json")

def _reject_number(_):
    raise ContractError("number_not_allowed")

def parse_json(raw):
    if not isinstance(raw, str):
        raise ContractError("json_text_required")
    try:
        # First reject by character count; UTF-8 bytes may be larger.
        if len(raw) > MAX_JSON_BYTES or len(raw.encode("utf-8")) > MAX_JSON_BYTES:
            raise ContractError("json_too_large")
        return json.loads(raw, object_pairs_hook=_unique_pairs, parse_constant=_reject_constant,
                          parse_int=_reject_number, parse_float=_reject_number)
    except ContractError:
        raise
    except (ValueError, UnicodeError, RecursionError, OverflowError):
        raise ContractError("invalid_json") from None

def _check(node, spec):
    kind = spec["type"]
    if kind == "object":
        if type(node) is not dict:
            raise ContractError("object_required")
        fields = spec["properties"]
        if set(node) != set(fields):
            raise ContractError("object_fields")
        for key, subspec in fields.items():
            _check(node[key], subspec)
    elif kind == "array":
        if type(node) is not list:
            raise ContractError("array_required")
        if not spec["minItems"] <= len(node) <= spec["maxItems"]:
            raise ContractError("array_length")
        for item in node:
            _check(item, spec["items"])
        if spec.get("uniqueItems") and any(node[i] == node[j] for i in range(len(node)) for j in range(i)):
            raise ContractError("duplicate_item")
    elif kind == "string":
        if type(node) is not str:
            raise ContractError("string_required")
        if not spec["minLength"] <= len(node) <= spec["maxLength"]:
            raise ContractError("string_length")
        if node and (node != node.strip() or any(unicodedata.category(c) in ("Cc", "Cf", "Cs") for c in node)):
            raise ContractError("unsafe_text_shape")
        if "enum" in spec and node not in spec["enum"]:
            raise ContractError("enum_value")
        if "pattern" in spec and not re.fullmatch(spec["pattern"], node):
            raise ContractError("reference_shape")
    else:
        raise RuntimeError("Unsupported internal schema")

def _date(value):
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise ContractError("period_format")
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise ContractError("period_format") from None

def _period(period):
    kind, value = period["kind"], period["value"]
    if kind in ("latest", "unspecified"):
        if value:
            raise ContractError("period_format")
    elif kind == "date":
        _date(value)
    elif kind == "date_range":
        pieces = value.split("/")
        if len(pieces) != 2 or _date(pieces[0]) > _date(pieces[1]):
            raise ContractError("period_format")
    elif kind == "quarter":
        if not re.fullmatch(r"[0-9]{4}-Q[1-4]", value) or value[:4] == "0000":
            raise ContractError("period_format")
    elif kind == "year":
        if not re.fullmatch(r"[0-9]{4}", value) or value == "0000":
            raise ContractError("period_format")

def _unique(values):
    if len(set(values)) != len(values):
        raise ContractError("duplicate_reference")

def _semantic(stage, proposal):
    if stage == "interpret":
        for period in proposal["period"]:
            _period(period)
        if proposal["intent"] == "query":
            if not all(proposal[key] for key in ("indicator", "territory", "period", "operation_queries")):
                raise ContractError("query_fields_missing")
        elif proposal["operation_queries"]:
            raise ContractError("terminal_intent_has_queries")
    elif stage == "operations":
        _unique([x["candidate_ref"] for x in proposal["selected_operations"]])
        if any(not x["table_queries"] for x in proposal["selected_operations"]):
            raise ContractError("query_fields_missing")
    elif stage == "tables":
        _unique([x["table_ref"] for x in proposal["selected_tables"]])
    elif stage == "groups":
        _unique([(x["table_ref"], x["group_ref"]) for x in proposal["selected_groups"]])
    elif stage == "values":
        _unique([x["table_ref"] for x in proposal["selections"]])
        for x in proposal["selections"]:
            _unique([(v["group_ref"], v["value_ref"]) for v in x["selected_values"]])
    elif stage == "respond":
        if not proposal["evidence_refs"] and not proposal["calculation_refs"]:
            raise ContractError("response_without_references")

def validate(stage, raw):
    """Parse bounded JSON and return validated proposal only, not authorized actions."""
    spec = schema(stage)
    proposal = parse_json(raw)
    _check(proposal, spec)
    _semantic(stage, proposal)
    return proposal

def receive(stage, raw_message, *, mode):
    """Receive a bounded projected assistant message, not a whole provider response.

    Accept exactly one channel, content or one proposal function. No tool runner.
    """
    schema(stage)
    message = parse_json(raw_message)
    if type(message) is not dict or set(message) != {"role", "content", "tool_calls"} or message["role"] != "assistant":
        raise ContractError("message_shape")
    if mode == "structured":
        if message["tool_calls"] != [] or type(message["content"]) is not str:
            raise ContractError("ambiguous_channel")
        return validate(stage, message["content"])
    if mode != "tool":
        raise ContractError("unknown_mode")
    calls = message["tool_calls"]
    if message["content"] not in (None, "") or type(calls) is not list or len(calls) != 1:
        raise ContractError("ambiguous_channel")
    call = calls[0]
    if type(call) is not dict or set(call) != {"id", "type", "function"} or call["type"] != "function":
        raise ContractError("tool_shape")
    if type(call["id"]) is not str or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", call["id"]):
        raise ContractError("tool_shape")
    function = call["function"]
    if type(function) is not dict or set(function) != {"name", "arguments"}:
        raise ContractError("tool_shape")
    if function["name"] != TOOL_NAMES[stage]:
        raise ContractError("tool_not_allowed_in_stage")
    return validate(stage, function["arguments"])
