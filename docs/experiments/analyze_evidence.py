#!/usr/bin/env python3
"""Análisis offline F3.9.1. Solo lectura; stdlib; no ejecuta peticiones MCP."""

import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import statistics


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False)


def decode(value):
    for _ in range(10):
        if not isinstance(value, str):
            break
        try:
            value = json.loads(value)
        except ValueError:
            break
    return value


def payload_of(result):
    channels = []
    structured = result.get("structuredContent")
    if isinstance(structured, dict) and "result" in structured:
        channels.append(decode(structured["result"]))
    for block in result.get("content", []):
        if block.get("type") == "text":
            channels.append(decode(block["text"]))
    if not channels:
        return None, 0
    if any(canonical(item) != canonical(channels[0]) for item in channels[1:]):
        raise ValueError("Canales de respuesta diferentes; requieren revisión manual.")
    return channels[0], len(channels)


def walk(value, path="$"):
    if isinstance(value, dict):
        for key, item in value.items():
            yield path + "." + key, key, item
            yield from walk(item, path + "." + key)
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from walk(item, f"{path}[{index}]")


def analyze(directory):
    paths = sorted(set(directory.glob("ine-*.json")) | set(directory.glob("session-*.json")))
    if not paths:
        raise ValueError("No hay exportaciones ine-*.json o session-*.json en la carpeta indicada.")
    files, sessions, identities = [], {}, {}
    raw_operations = raw_calls = 0
    for path in paths:
        raw = path.read_bytes()
        data = json.loads(raw)
        sid = data["session_id"]
        operations = data["operations"]
        identity = {key: data.get(key) for key in (
            "explorer_version", "official_commit", "sdk_version", "initialization", "started_at_utc"
        )}
        if sid in identities and identities[sid] != identity:
            raise ValueError(f"Metadatos divergentes para sesión {sid}.")
        identities[sid] = identity
        for index, operation in enumerate(operations, 1):
            key = (sid, index)
            if key in sessions and sessions[key] != operation:
                raise ValueError(f"Exportaciones no son prefijos compatibles: {sid}, operación {index}.")
            sessions[key] = operation
        call_count = sum(op["method"] == "tools/call" for op in operations)
        raw_operations += len(operations)
        raw_calls += call_count
        files.append({
            "name": path.name, "bytes": len(raw), "sha256": digest(raw), "session_id": sid,
            "saved_at_utc": data.get("saved_at_utc"), "operations": len(operations),
            "tool_calls": call_count, "official_commit": data.get("official_commit"),
            "explorer_version": data.get("explorer_version"), "sdk_version": data.get("sdk_version"),
        })
    calls = []
    for (sid, index), op in sessions.items():
        if op["method"] != "tools/call":
            continue
        result = op.get("result") or {}
        payload, channels = payload_of(result)
        fields = list(walk(payload))
        errors = [{"path": p, "value": v} for p, k, v in fields if k == "error" and v]
        truncations = [{"path": p, "value": v} for p, k, v in fields if k == "truncated"]
        call = {
            "session_id": sid, "operation_index": index, "tool": op["tool"],
            "at_utc": op["at_utc"], "arguments": op["arguments"],
            "duration_seconds": op["duration_seconds"], "status": op["status"],
            "isError": op.get("isError"), "result_isError": result.get("isError"),
            "communication_error": op.get("error"), "functional_errors": errors,
            "truncations": truncations, "equivalent_channels": channels,
            "payload_sha256": digest(canonical(payload).encode()),
        }
        if isinstance(payload, dict):
            call["counts"] = [{"path": p, "value": v} for p, k, v in fields
                              if k.startswith("total_") or k == "matches"]
            if op["tool"] == "ine_select_multiple_table_data":
                call["tables"] = []
                for table in payload.get("results", []):
                    series = table.get("results", [])
                    call["tables"].append({
                        "table_id": table.get("table_id"), "source": table.get("source"),
                        "error": table.get("error"), "required_step": table.get("required_step"),
                        "applied_period": table.get("applied_period"),
                        "reported_total_observations": table.get("total_observations"),
                        "series_count": len(series),
                        "temporal_observations": sum(len(s.get("Data", [])) for s in series),
                        "series": [{k: s.get(k) for k in ("COD", "Nombre", "Unidad", "Escala", "MetaData", "Data")}
                                   for s in series],
                    })
            if op["tool"] == "ine_select_multiple_values":
                call["values"] = payload.get("results")
            if op["tool"] == "ine_select_multiple_table_groups":
                call["groups"] = payload.get("results_by_table")
            if op["tool"] == "ine_select_multiple_tables":
                call["catalogs"] = [{k: v for k, v in group.items() if k != "tables"}
                                    | {"returned_tables": len(group.get("tables", []))}
                                    for group in payload.get("results_by_operation", [])]
            if op["tool"] == "ine_select_operation":
                call["catalog"] = {k: v for k, v in payload.items() if k not in ("usage_rules", "operations")}
        calls.append(call)
    calls.sort(key=lambda c: (identities[c["session_id"]]["started_at_utc"], c["operation_index"]))
    by_tool = defaultdict(list)
    for call in calls:
        by_tool[call["tool"]].append(call["duration_seconds"])
    metrics = {tool: {"n": len(times), "sum_seconds": sum(times), "min_seconds": min(times),
                      "median_seconds": statistics.median(times), "max_seconds": max(times)}
               for tool, times in sorted(by_tool.items())}
    return {
        "files": files, "session_metadata": identities,
        "counts": {"files": len(files), "sessions": len(identities),
                   "raw_operations": raw_operations, "unique_operations": len(sessions),
                   "raw_tool_calls": raw_calls, "unique_tool_calls": len(calls),
                   "functional_error_calls": sum(bool(c["functional_errors"]) for c in calls),
                   "mcp_error_calls": sum(c["isError"] is True for c in calls),
                   "communication_error_calls": sum(bool(c["communication_error"]) for c in calls),
                   "truncated_calls": sum(any(t["value"] is True for t in c["truncations"]) for c in calls),
                   "statuses": dict(Counter(c["status"] for c in calls))},
        "metrics_by_tool": metrics, "calls": calls,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="Carpeta local privada de exportaciones")
    args = parser.parse_args()
    print(json.dumps(analyze(args.directory), indent=2, ensure_ascii=False, allow_nan=False))
