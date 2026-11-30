"""Métricas locales y recuperación manual de llamadas de una sesión."""
from collections import Counter, defaultdict
import json
import math
import statistics

if __package__:
    from . import response_diagnostics as diag
else:
    import response_diagnostics as diag


def calls(record):
    return [entry for entry in record.get("operations", []) if entry.get("method") == "tools/call"]


def latency(entries):
    durations = [e.get("duration_seconds") for e in entries]
    times = [v for v in durations if type(v) in (float, int) and math.isfinite(v) and v >= 0]
    return {"measured": len(times), "sum_seconds": sum(times),
            "mean_seconds": statistics.mean(times) if times else None,
            "median_seconds": statistics.median(times) if times else None,
            "min_seconds": min(times) if times else None,
            "max_seconds": max(times) if times else None}


def stats(record):
    operations = record.get("operations", [])
    entries = calls(record)
    auxiliary = [e for e in operations if e.get("method") != "tools/call"]
    results = [diag.diagnose(e) for e in entries]
    by_tool = defaultdict(list)
    for entry, result in zip(entries, results):
        by_tool[entry.get("tool") or "no informado"].append((entry, result))
    return {"session_id": record.get("session_id"), "operations": len(operations),
            "tool_calls": len(entries),
            "statistical_calls": sum(e.get("tool") in diag.KNOWN for e in entries),
            "auxiliary_operations": len(auxiliary),
            "auxiliary_by_method": dict(Counter(e.get("method", "no informado") for e in auxiliary)),
            "classes": dict(Counter(d["classification"] for d in results)),
            "calls_with_functional_errors": sum(bool(d["errors"]) for d in results),
            "calls_with_blocked": sum(any(e["kind"] == "BLOCKED" for e in d["errors"]) for d in results),
            "truncated_calls": sum(bool(d["truncations"]) for d in results),
            "divergent_channels": sum(d["divergent_channels"] for d in results),
            "series_returned": sum(d["series"] for d in results),
            "observations_returned": sum(d["observations"] for d in results),
            "response_bytes": sum(d["response_bytes"] or 0 for d in results),
            "normalized_payload_bytes": sum(d["normalized_payload_bytes"] or 0 for d in results),
            "responses_measured": sum(d["response_bytes"] is not None for d in results),
            "payloads_measured": sum(d["normalized_payload_bytes"] is not None for d in results),
            "call_latency": latency(entries), "auxiliary_latency": latency(auxiliary),
            "by_tool": {name: {"calls": len(group),
                               "classes": dict(Counter(d["classification"] for _, d in group)),
                               "response_bytes": sum(d["response_bytes"] or 0 for _, d in group),
                               "latency": latency([e for e, _ in group])}
                        for name, group in sorted(by_tool.items())},
            "note": "SUCCESS significa sin error explícito y estructura reconocida, no exactitud. "
                    "Bytes JSON canónico UTF-8, no tráfico de red ni memoria. "
                    "Series y observaciones acumuladas por llamada, no únicas entre llamadas."}


def replay_list(record):
    return [{"number": i, "tool": e.get("tool"), "at_utc": e.get("at_utc"),
             "classification": diag.diagnose(e)["classification"]}
            for i, e in enumerate(calls(record), 1)]


def replay_preview(record, number):
    entries = calls(record)
    if not 1 <= number <= len(entries):
        raise ValueError("Número de llamada fuera de rango; consulte replay list.")
    entry = entries[number - 1]
    return {"number": number, "source_session": record.get("session_id"),
            "tool": entry.get("tool"), "arguments": entry.get("arguments"),
            "diagnostic": diag.diagnose(entry)}


def replay_command(record, number):
    preview = replay_preview(record, number)
    envelope = preview["arguments"]
    name = preview["tool"]
    if name not in diag.KNOWN or not isinstance(envelope, dict) or envelope.get("name") != name:
        raise ValueError("Solo se recuperan llamadas reconocidas del INE.")
    if preview["diagnostic"]["classification"] in (
            "TIMEOUT", "COMMUNICATION_ERROR", "INTERRUPTED", "MCP_ERROR", "UNEXPECTED_RESPONSE"):
        raise ValueError("Resultado incierto o error MCP; no se ofrece comando de repetición.")
    arguments = envelope.get("arguments")
    if not isinstance(arguments, dict):
        raise ValueError("Argumentos no válidos.")
    # ASCII evita caracteres de control o formato invisibles en la línea copiable.
    command = "call " + name + " " + json.dumps(arguments, ensure_ascii=True, allow_nan=False)
    if len(command) > 16384:
        raise ValueError("Comando demasiado largo para el editor.")
    return command
