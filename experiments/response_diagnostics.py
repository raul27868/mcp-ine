"""Diagnóstico derivado, sin modificar evidencia ni invocar herramientas."""
import json

OPERATIONS = "ine_select_operation"
TABLES = "ine_select_multiple_tables"
GROUPS = "ine_select_multiple_table_groups"
VALUES = "ine_select_multiple_values"
DATA = "ine_select_multiple_table_data"
KNOWN = {OPERATIONS, TABLES, GROUPS, VALUES, DATA}
SHAPES = {TABLES: ("results_by_operation", "tables"),
          GROUPS: ("results_by_table", "selected_variables"),
          VALUES: ("results", "selected_values"), DATA: ("results", "results")}


def obj(value):
    return value if isinstance(value, dict) else {}


def items(value):
    return value if isinstance(value, list) else []


def decode(value):
    for _ in range(10):
        if not isinstance(value, str):
            break
        try:
            value = json.loads(value)
        except ValueError:
            break
    return value


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False)


def payload_of(result):
    channels = []
    structured = result.get("structuredContent")
    if isinstance(structured, dict):
        channels.append(decode(structured.get("result", structured)))
    for block in items(result.get("content")):
        if obj(block).get("type") == "text":
            channels.append(decode(block.get("text")))
    if not channels:
        raise ValueError("Sin canal JSON interpretable")
    normalized = [canonical(x) for x in channels]
    if any(x != normalized[0] for x in normalized[1:]):
        raise ValueError("Canales divergentes; no se combinan")
    if not isinstance(channels[0], dict):
        raise ValueError("El contenido no es un objeto JSON")
    return channels[0], len(channels)


def walk(value, path="$"):
    if isinstance(value, dict):
        yield path, value
        for key, child in value.items():
            yield from walk(child, path + "." + key)
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from walk(child, f"{path}[{index}]")


def context(node):
    return {k: node[k] for k in ("operation_id", "table_id", "group_id") if k in node}


def coverage(node, path):
    lists = ("operations", "tables", "selected_variables", "selected_values", "results")
    returned = next((len(node[k]) for k in lists if isinstance(node.get(k), list)), None)
    return {"path": path, **context(node), "returned": returned,
            "reported_counts": {k: v for k, v in node.items()
                                if k.startswith("total_") or k == "matches"}}


def valid_shape(tool, payload):
    if tool == OPERATIONS:
        return isinstance(payload.get("operations"), list) and all(
            isinstance(x, dict) for x in payload["operations"])
    outer, inner = SHAPES[tool]
    if not isinstance(payload.get(outer), list):
        return False
    for group in payload[outer]:
        if not isinstance(group, dict):
            return False
        if group.get("error") and inner not in group:
            continue
        if not isinstance(group.get(inner), list) or not all(isinstance(x, dict) for x in group[inner]):
            return False
        if tool == DATA:
            for series in group[inner]:
                # Metadata-only responses may omit Data. Present counts as returned, not coverage.
                if "Data" in series and (not isinstance(series["Data"], list)
                                         or not all(isinstance(x, dict) for x in series["Data"])):
                    return False
    return True


def diagnose(entry):
    """Una clase exclusiva y señales independientes, no una certificación estadística."""
    result = entry.get("result")
    error = obj(entry.get("error"))
    status = entry.get("status")
    tool = entry.get("tool")
    d = {"classification": "UNEXPECTED_RESPONSE", "reason": None,
         "mcp_status": status, "isError": entry.get("isError"), "errors": [],
         "truncations": [], "equivalent_channels": None, "divergent_channels": False,
         "series": 0, "observations": 0, "response_bytes": None,
         "normalized_payload_bytes": None}
    if result is not None:
        try:
            d["response_bytes"] = len(canonical(result).encode("utf-8"))
        except (ValueError, TypeError, UnicodeError, RecursionError):
            pass
    if status == "interrupted" or error.get("type") == "CancelledError":
        d["classification"] = "INTERRUPTED"
        return d
    if status == "communication_error" or error:
        d["classification"] = "TIMEOUT" if error.get("type") == "TimeoutError" else "COMMUNICATION_ERROR"
        return d
    if status == "mcp_error" or entry.get("isError") is True or obj(result).get("isError") is True:
        d["classification"] = "MCP_ERROR"
        return d
    if status != "ok" or not isinstance(result, dict) or tool not in KNOWN:
        d["reason"] = "Estado, herramienta o envoltura no reconocidos."
        return d
    try:
        payload, channels = payload_of(result)
        d["equivalent_channels"] = channels
        d["normalized_payload_bytes"] = len(canonical(payload).encode("utf-8"))
        for path, node in walk(payload):
            if node.get("error"):
                message = node["error"]
                blocked = isinstance(message, str) and message.lstrip().upper().startswith("BLOCKED")
                d["errors"].append({"path": path + ".error", **context(node),
                                    "kind": "BLOCKED" if blocked else "FUNCTIONAL_ERROR",
                                    "message": message, "required_step": node.get("required_step"),
                                    "next_step": node.get("next_step")})
            if node.get("truncated") is True:
                d["truncations"].append(coverage(node, path + ".truncated"))
        if tool == DATA:
            for group in items(payload.get("results")):
                if obj(group).get("error"):
                    continue
                series = items(obj(group).get("results"))
                d["series"] += len(series)
                d["observations"] += sum(len(items(obj(s).get("Data"))) for s in series)
        if tool == OPERATIONS:
            usable = bool(items(payload.get("operations"))) and not payload.get("error")
        else:
            outer, inner = SHAPES[tool]
            usable = any(not obj(g).get("error") and bool(items(obj(g).get(inner)))
                         for g in items(payload.get(outer))) and not payload.get("error")
        if d["errors"]:
            d["classification"] = ("PARTIAL" if usable else
                                   "BLOCKED" if all(e["kind"] == "BLOCKED" for e in d["errors"])
                                   else "FUNCTIONAL_ERROR")
        elif not valid_shape(tool, payload):
            d["reason"] = "Estructura esperada ausente o inválida."
        elif d["truncations"]:
            d["classification"] = "PARTIAL"
        else:
            d["classification"] = "SUCCESS"
    except (ValueError, TypeError, UnicodeError, RecursionError) as exc:
        d["classification"] = "UNEXPECTED_RESPONSE"
        d["reason"] = str(exc)
        d["divergent_channels"] = str(exc).startswith("Canales divergentes")
    return d
