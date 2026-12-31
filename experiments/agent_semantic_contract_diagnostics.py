"""A.5.4 auxiliary, bounded diagnostics for rejected semantic proposals.

Only classifies already-observed v0.1.0 error codes. No repair, plan,
transport, logging, persistence or permissions; never echoes proposal values.
"""
import re

from backend.agent import contracts as c
from backend.agent import statistical_profiles as sp

VERSION = "0.1.0"
TARGET_CODES = ("terminal_query_fields", "period_format")
TERMINAL_FIELDS = ("indicator", "territory.level", "territory.name",
                   "periods", "dimensions", "operation")
# Classification only: sp.period_check remains the validity authority.
_PATTERNS = {"date": r"[0-9]{4}-[0-9]{2}-[0-9]{2}",
             "month": r"[0-9]{4}-[0-9]{2}",
             "quarter": r"[0-9]{4}-Q[1-4]", "year": r"[0-9]{4}"}


def unavailable():
    return {"version": VERSION, "status": "unavailable"}


def not_applicable():
    return {"version": VERSION, "status": "not_applicable"}


def _target(review):
    return (type(review) is dict and type(review.get("reason")) is str
            and review["reason"] in TARGET_CODES)


def _rejected(review):
    return (review.get("status") == "blocked" and review.get("contract_valid") is False
            and review.get("semantic_match") is False)


def sanitize(detail, review):
    """Emit only closed, bounded shapes, mapped to the original verdict."""
    if type(review) is not dict:
        return unavailable()
    if not _target(review):
        return not_applicable()
    if not _rejected(review) or type(detail) is not dict:
        return unavailable()
    if (type(detail.get("version")) is not str or detail["version"] != VERSION
            or type(detail.get("status")) is not str or detail["status"] != "available"):
        return unavailable()
    reason = review["reason"]
    common = {"version": VERSION, "status": "available"}
    if reason == "terminal_query_fields":
        if set(detail) != {"version", "status", "kind", "fields"}:
            return unavailable()
        fields = detail["fields"]
        if (type(detail["kind"]) is not str or detail["kind"] != "terminal_residue"
                or type(fields) is not list
                or not 1 <= len(fields) <= len(TERMINAL_FIELDS)
                or any(type(x) is not str or x not in TERMINAL_FIELDS for x in fields)
                or fields != [x for x in TERMINAL_FIELDS if x in fields]):
            return unavailable()
        return {**common, "kind": "terminal_residue", "fields": list(fields)}
    if set(detail) != {"version", "status", "kind", "path", "period_index",
                      "period_kind", "category"}:
        return unavailable()
    index, kind, category = (detail["period_index"], detail["period_kind"], detail["category"])
    if (type(detail["kind"]) is not str or detail["kind"] != "period_format"
            or type(detail["path"]) is not str or detail["path"] != "periods.value"
            or type(index) is not int or not 0 <= index < 12
            or type(kind) is not str or kind not in _PATTERNS
            or type(category) is not str or category not in ("syntax", "calendar")):
        return unavailable()
    return {**common, "kind": "period_format", "path": "periods.value",
            "period_index": index, "period_kind": kind, "category": category}


def _terminal(p):
    if p["intent"] not in ("clarify", "abstain"):
        return unavailable()
    values = (p["indicator"], p["territory"]["level"], p["territory"]["name"],
              p["periods"], p["dimensions"], p["operation"])
    return {"version": VERSION, "status": "available", "kind": "terminal_residue",
            "fields": [field for field, value in zip(TERMINAL_FIELDS, values) if value]}


def _period(p):
    if p["intent"] != "query" or p["indicator"] not in sp.REGISTRY:
        return unavailable()
    expected = sp.REGISTRY[p["indicator"]].period
    for index, period in enumerate(p["periods"]):
        kind, value = period["kind"], period["value"]
        if kind != expected:
            return unavailable()
        try:
            sp.period_check(kind, value)
        except c.ContractError as exc:
            if exc.code != "period_format":
                return unavailable()
            category = "calendar" if re.fullmatch(_PATTERNS[kind], value) else "syntax"
            return {"version": VERSION, "status": "available", "kind": "period_format",
                    "path": "periods.value", "period_index": index, "period_kind": kind,
                    "category": category}
    return unavailable()


def diagnose(raw, review):
    """Observe the original rejection; never log/return raw or exception details."""
    if type(review) is not dict:
        return unavailable()
    if not _target(review):
        return not_applicable()
    if not _rejected(review):
        return unavailable()
    try:
        p = c.parse_json(raw)
        c._check(p, sp.schema())
        # Reuse the authority to confirm a consistent raw/verdict pair.
        try:
            sp.interpret(raw)
        except c.ContractError as exc:
            if exc.code != review["reason"]:
                return unavailable()
        else:
            return unavailable()
        detail = _terminal(p) if review["reason"] == "terminal_query_fields" else _period(p)
        return sanitize(detail, review)
    except Exception:  # auxiliary only; original verdict is not caught or altered
        return unavailable()
