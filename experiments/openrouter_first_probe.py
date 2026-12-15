"""F4.2C.1: strictly read-only first-call readiness report. No POST or ledger writes."""
import argparse
import json
from datetime import datetime, timezone, timedelta
from pathlib import Path
from backend.config import read_key
from backend.llm.openrouter import get_json, key_summary, monetary, ProviderError
from backend.llm.openrouter_endpoints import endpoint_summary, PRICE_FIELDS, positive_int
from backend.security.budget import BudgetDenied
from backend.security.pricing import dollars, maximum_cost

VERSION = "0.1.0"
DEFAULT_KEY = "/opt/mcp-ine/private/openrouter.key"
MODEL = "qwen/qwen4-35b-a3b"
ROUTE = "darkbloom/int4"
INPUT_BOUND = 16000
OUTPUT_BOUND = 64
# Proposed engineering limits only; not a quote or approved spend.
CAP_USD = "0.01"
INPUT_PER_MILLION = "0.03"
OUTPUT_PER_MILLION = "0.20"

def utcnow():
    return datetime.now(timezone.utc)

def classify_prices(raw):
    raw = raw if isinstance(raw, dict) else {}
    return {f: ("absent" if f not in raw else "null" if raw[f] is None else
                "invalid" if monetary(raw[f]) is None else "known") for f in PRICE_FIELDS}

def future_expiry(summary, now):
    try:
        expiry = datetime.fromisoformat(summary["expires_at"].replace("Z", "+00:00"))
        return expiry.tzinfo is not None and expiry > now + timedelta(seconds=60)
    except (ValueError, TypeError, AttributeError, KeyError):
        return False

def inspect(key_payload, route_payload, *, now=None):
    now = now or utcnow()
    key = key_summary(key_payload)
    data = key_payload["data"]
    report = endpoint_summary(route_payload, MODEL)
    blockers = ["account_balance_not_verified", "byok_and_workspace_policy_not_verified",
                "full_cost_bound_not_verified", "paid_dispatch_not_implemented_or_authorized"]
    checks = {
        "dedicated_key_flags": key["is_management_key"] is False and key["is_provisioning_key"] is False,
        "nonrenewing_key": "limit_reset" in data and data["limit_reset"] is None,
        "key_expiry_has_margin": future_expiry(key, now),
        "key_limit_within_2_usd": False, "key_remaining_covers_proposed_cap": False,
        "complete_route_catalog": not report["partial"],
    }
    try:
        limit = dollars(key["limit_usd"])
        remaining = dollars(key["limit_remaining_usd"])
        checks["key_limit_within_2_usd"] = 0 < limit <= 2
        checks["key_remaining_covers_proposed_cap"] = dollars(CAP_USD) <= remaining <= limit
    except BudgetDenied:
        pass
    endpoints = report["endpoints"]
    # Provider matching can include more-specific descendants of a slug.
    matching = [r for r in endpoints if r["tag"].casefold() == ROUTE.casefold()
                or r["tag"].casefold().startswith(ROUTE.casefold()+"/")]
    route = next((r for r in matching if r["tag"] == ROUTE), None)
    checks["single_exact_route"] = len(matching) == 1 and route is not None
    checks["route_technical_candidate"] = bool(route and route["technical_candidate"])
    checks["route_declares_max_tokens_reasoning"] = bool(route and
        all(p in route["supported_parameters"] for p in ("max_tokens", "reasoning")))
    checks["prompt_and_completion_rates_under_caps"] = False
    checks["request_and_image_rates_explicit_zero"] = False
    raw_prices = {}
    raw_limits = {}
    if route:
        # Exact unique tag already validated by endpoint_summary.
        raw = next(r for r in route_payload["data"]["endpoints"]
                   if isinstance(r, dict) and r.get("tag") == ROUTE)
        raw_prices = raw.get("pricing")
        raw_limits = {"max_prompt_tokens": positive_int(raw.get("max_prompt_tokens")),
                      "context_length": route["context_length"],
                      "max_completion_tokens": route["max_completion_tokens"]}
        prices = route["pricing"]
        try:
            checks["prompt_and_completion_rates_under_caps"] = (
                dollars(prices["prompt"])*1000000 <= dollars(INPUT_PER_MILLION) and
                dollars(prices["completion"])*1000000 <= dollars(OUTPUT_PER_MILLION))
        except BudgetDenied:
            pass
        try:
            checks["request_and_image_rates_explicit_zero"] = (
                dollars(prices["request"]) == 0 and dollars(prices["image"]) == 0)
        except BudgetDenied:
            pass
    blockers.extend(k for k, v in checks.items() if not v)
    # max_price caps these rate dimensions, not necessarily every possible charge.
    # This number is a token-only scenario at the proposed rate caps.
    token_only = maximum_cost(INPUT_BOUND, OUTPUT_BOUND,
        input_per_million=INPUT_PER_MILLION, output_per_million=OUTPUT_PER_MILLION,
        extra_upper_usd="0")
    return {"version": VERSION, "mode": "first-call-readiness-only",
            "checked_at": now.isoformat(), "model": MODEL, "route": ROUTE,
            "checks": checks, "key": key, "route_metadata": route,
            "route_catalog": {k:report[k] for k in ("received", "accepted", "partial")},
            "matching_route_count": len(matching), "route_limits": raw_limits,
            "pricing_field_states": classify_prices(raw_prices),
            "proposal": {"local_cap_usd": CAP_USD, "token_only_ceiling_nano_usd": token_only,
                         "token_ceiling_excludes_other_charges": True,
                         "input_accounting_bound": INPUT_BOUND,
                         "max_output_tokens": OUTPUT_BOUND,
                         "provider": {"only": [ROUTE], "order": [ROUTE],
                                      "allow_fallbacks": False, "require_parameters": True,
                                      "max_price": {"prompt": 0.03, "completion": 0.20,
                                                    "request": 0, "image": 0}},
                         "reasoning": {"enabled": False}, "stream": False,
                         "request_text": "Responde solo: OK"},
            "account_balance_verified": False, "maximum_total_cost_verified": False,
            "blocked_reasons": blockers, "inference_enabled": False,
            "spending_authorized": False, "reservation_created": False,
            "post_implemented": False}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version=VERSION)
    parser.add_argument("--key-file", default=DEFAULT_KEY, type=Path)
    args = parser.parse_args()
    try:
        key = read_key(args.key_file)
        result = inspect(get_json("key", key), get_json("endpoints", key, model_id=MODEL))
    except (OSError, ValueError, ProviderError, BudgetDenied):
        print("ERROR: first-call readiness metadata unavailable; no inference")
        return 1
    print(json.dumps(result, indent=2, ensure_ascii=True))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
