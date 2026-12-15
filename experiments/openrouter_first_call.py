"""F4.2C.2: one-shot protocol and accounting, ONLY offline fixtures.

No real connection factory, credential file or production ledger is wired here.
"""
import argparse
import http.client
import json
import re
import tempfile
from pathlib import Path
from decimal import Decimal
from datetime import datetime, timezone, timedelta
from time import monotonic
from urllib.parse import quote

from backend.llm.openrouter import HOST, ProviderError, _unique_pairs, _reject_constant
from backend.security.budget import Budget, BudgetDenied
from backend.security.pricing import dollars, ceil_fraction, NANO, remaining_credit
from experiments.openrouter_first_probe import MODEL, ROUTE, INPUT_BOUND, OUTPUT_BOUND, inspect

VERSION = "0.1.0"
RESERVATION = 10_000_000  # operational risk envelope; not a verified maximum
MAX_BYTES = 256 * 1024
TIMEOUT = 15
GEN_ID = re.compile(r"gen-[A-Za-z0-9_-]{1,200}")
EXPECTED_PROVIDER = "darkbloom"

# C.1 observed rates, not a quotation. A change requires a new review.
OBSERVED_RATES = {"prompt": "0.000000024", "completion": "0.000000144",
                  "input_cache_read": "0.0000000012", "discount": "0"}

def check_readiness(key_payload, route_payload, *, account_floor, observed_at,
                    workspace_confirmed, residual_risk_accepted, now=None):
    """Pure gate for the provisional envelope. No verified total-cost claim.
    Workspace confirmation = no BYOK, auto-topup, paid defaults or concurrent use.
    A human observation of account credit is not an API balance verification.
    """
    now = now or datetime.now(timezone.utc)
    if (workspace_confirmed is not True or residual_risk_accepted is not True
            or not isinstance(observed_at, datetime) or observed_at.tzinfo is None
            or not 0 <= (now - observed_at).total_seconds() <= 60
            or dollars(account_floor) < dollars("0.10")):
        raise BudgetDenied("Manual evidence missing or stale")
    report = inspect(key_payload, route_payload, now=now)
    # Only the expressly documented absent request/image rates may remain unresolved.
    if not all(v for k, v in report["checks"].items() if k != "request_and_image_rates_explicit_zero"):
        raise BudgetDenied("Readiness changed")
    raw = next(r for r in route_payload["data"]["endpoints"] if r.get("tag") == ROUTE)
    prices = raw["pricing"]
    if set(prices) != set(OBSERVED_RATES) or any(
            dollars(prices[k]) != dollars(v) for k, v in OBSERVED_RATES.items()):
        raise BudgetDenied("Pricing changed or unknown fields appeared")
    if dollars(report["key"]["usage_usd"]) != 0:
        raise BudgetDenied("Dedicated key already used")
    return remaining_credit(key_remaining_usd=report["key"]["limit_remaining_usd"],
                            account_remaining_usd=account_floor)

def request_body():
    return {"model": MODEL, "messages": [{"role": "user", "content": "Responde solo: OK"}],
            "max_tokens": OUTPUT_BOUND, "stream": False, "reasoning": {"enabled": False},
            "provider": {"only": [ROUTE], "order": [ROUTE], "allow_fallbacks": False,
                         "require_parameters": True,
                         "max_price": {"prompt": 0.03, "completion": 0.20,
                                       "request": 0, "image": 0}}}

def generation_id(value):
    if not isinstance(value, str) or not GEN_ID.fullmatch(value):
        raise ProviderError("Invalid generation ID")
    return value

class ProbeHTTPError(ProviderError):
    def __init__(self, status):
        super().__init__("Unexpected HTTP status")
        self.status = status

class ProbeProtocol:
    """HTTP framing with an injected connection factory; C.2 has no live factory."""
    def __init__(self, connection_factory, key):
        if not isinstance(key, str) or not key or len(key) > 4096 or any(not 33 <= ord(c) <= 126 for c in key):
            raise ProviderError("Invalid credential format")
        self.factory = connection_factory
        self.key = key
        self.attempted = False

    def _exchange(self, method, path, body=None):
        headers = {"Authorization": "Bearer " + self.key, "Accept": "application/json",
                   "Accept-Encoding": "identity"}
        if body is not None:
            headers["Content-Type"] = "application/json"
        conn = None
        deadline = monotonic() + TIMEOUT
        try:
            conn = self.factory(HOST, timeout=TIMEOUT)
            conn.request(method, path, body=body, headers=headers)
            with conn.getresponse() as response:
                if response.status != 200:
                    raise ProbeHTTPError(response.status)
                if response.getheader("Content-Encoding", "identity").lower() != "identity":
                    raise ProviderError("Unexpected encoding")
                if response.getheader("Content-Type", "").split(";")[0].strip().lower() != "application/json":
                    raise ProviderError("Unexpected content type")
                data = bytearray()
                while True:
                    if monotonic() > deadline:
                        raise ProviderError("Response timeout")
                    part = response.read1(min(65536, MAX_BYTES + 1 - len(data)))
                    if not part:
                        break
                    data.extend(part)
                    if len(data) > MAX_BYTES:
                        raise ProviderError("Response too large")
                if monotonic() > deadline:
                    raise ProviderError("Response timeout")
            value = json.loads(data, parse_float=Decimal, parse_constant=_reject_constant,
                               object_pairs_hook=_unique_pairs)
            if not isinstance(value, dict):
                raise ProviderError("Invalid response shape")
            return value
        except (OSError, ValueError, http.client.HTTPException, RecursionError):
            raise ProviderError("Protocol failure") from None
        finally:
            if conn is not None:
                conn.close()

    def post_once(self):
        if self.attempted:
            raise ProviderError("POST already attempted")
        self.attempted = True  # never retry, even if connection fails
        body = json.dumps(request_body(), separators=(",", ":"), ensure_ascii=True).encode("ascii")
        return self._exchange("POST", "/api/v1/chat/completions", body)

    def generation(self, identifier):
        return self._exchange("GET", "/api/v1/generation?id=" + quote(generation_id(identifier), safe=""))

def count(value):
    return value if type(value) is int and value >= 0 else None

def matching_provider(value):
    return isinstance(value, str) and value.casefold() == EXPECTED_PROVIDER

def assess(completion, generation):
    """Corroborate charges independently of semantic success; no raw output retained."""
    identifier = generation_id(completion.get("id"))
    usage = completion.get("usage")
    data = generation.get("data")
    if not isinstance(usage, dict) or not isinstance(data, dict) or data.get("id") != identifier:
        raise ProviderError("Uncorroborated generation")
    if data.get("is_byok") is not False:
        raise ProviderError("Billing source uncertain")
    a, b = dollars(usage.get("cost")), dollars(data.get("total_cost"))
    if a != b:
        raise ProviderError("Charge mismatch")
    cost = ceil_fraction(a * NANO)
    issues = []
    if completion.get("model") != MODEL or data.get("model") != MODEL:
        issues.append("model_mismatch")
    if not matching_provider(completion.get("provider")) or not matching_provider(data.get("provider_name")):
        issues.append("provider_mismatch")
    # Generation lookup identifies the provider, not necessarily its exact endpoint variant.
    for field, gen_field, native_field, bound in (
        ("prompt_tokens", "tokens_prompt", "native_tokens_prompt", INPUT_BOUND),
        ("completion_tokens", "tokens_completion", "native_tokens_completion", OUTPUT_BOUND)):
        n, g, native = map(count, (usage.get(field), data.get(gen_field), data.get(native_field)))
        if n is None or g is None or native is None or n != g or max(n or 0, native or 0) > bound:
            issues.append(field + "_unverified_or_excessive")
    # Optional metadata absent is unknown; record that separately, never zero.
    extras = {}
    for field in ("native_tokens_reasoning", "num_search_results", "num_fetches",
                  "num_media_prompt", "num_media_completion", "num_input_audio_prompt"):
        n = count(data.get(field))
        extras[field] = n
        if n is not None and n > 0:
            issues.append("unexpected_" + field)
    choices = completion.get("choices")
    choice = choices[0] if isinstance(choices, list) and len(choices) == 1 and isinstance(choices[0], dict) else {}
    message = choice.get("message")
    answer_ok = (choice.get("finish_reason") == "stop" and isinstance(message, dict)
                 and message.get("role") == "assistant" and isinstance(message.get("content"), str)
                 and message["content"].strip() == "OK" and not message.get("tool_calls"))
    if not answer_ok or completion.get("error"):
        issues.append("unexpected_completion")
    if cost > RESERVATION:
        issues.append("reservation_exceeded")
    return {"generation_id": identifier, "actual_nano_usd": cost,
            "prompt_tokens": count(usage.get("prompt_tokens")),
            "completion_tokens": count(usage.get("completion_tokens")),
            "answer_ok": bool(answer_ok), "additional_usage": extras, "issues": issues,
            "exact_route_verified": False, "byok": False}

def run_protocol(protocol, budget, *, simulated_authorization=False, remaining=None, dispatch_check=None):
    """Exercise the contract; live authorization and fresh metadata gate are C.3."""
    result = {"version": VERSION, "mode": "offline-fixture", "inference_enabled": False,
              "maximum_total_cost_verified": False, "reservation_nano_usd": RESERVATION,
              "post_attempts": 0, "status": "blocked"}
    try:
        # single use across process restarts, including a previous settled attempt.
        identifier = budget.reserve(RESERVATION, authorized=simulated_authorization,
                                    provider_remaining=remaining, single_use=True)
    except BudgetDenied:
        return result | {"ledger": budget.status()}
    try:
        with budget.dispatch_guard(identifier):
            if dispatch_check is not None:
                dispatch_check()
            result["post_attempts"] = 1
            completion = protocol.post_once()
        gen = generation_id(completion.get("id"))
        result["generation_id"] = gen
        metadata = protocol.generation(gen)
        settled = assess(completion, metadata)
        if settled["issues"]:
            budget.stop()  # before releasing the outstanding reservation
        budget.reconcile(identifier, settled["actual_nano_usd"])
        result.update(settled)
        result["status"] = "settled_stopped" if settled["issues"] else "settled"
    except BaseException as exc:
        # A failed/ambiguous POST may have been billed. Keep reservation and stop.
        # A crash also leaves a durable pending reservation even if stop fails.
        budget.stop()
        if not isinstance(exc, Exception):
            raise
        result["status"] = "uncertain_stopped"
    return result | {"ledger": budget.status()}

class FixtureResponse:
    def __init__(self, payload, status=200, headers=None):
        import io
        self.stream = io.BytesIO(payload if isinstance(payload, bytes) else json.dumps(payload).encode())
        self.status = status
        self.headers = headers if headers is not None else {"Content-Type": "application/json"}
    def __enter__(self): return self
    def __exit__(self, *args): self.stream.close()
    def read1(self, size): return self.stream.read(size)
    def getheader(self, name, default=None): return self.headers.get(name, default)

class FixtureConnection:
    """In-memory only; no socket, no TLS, no access to host."""
    def __init__(self, response, log):
        self.response = response
        self.log = log
    def request(self, method, path, body=None, headers=None):
        self.log.append((method, path, body))
    def getresponse(self):
        if isinstance(self.response, Exception):
            raise self.response
        return self.response
    def close(self): pass

def fixtures():
    completion = {"id": "gen-fictional-c2", "model": MODEL, "provider": "Darkbloom",
                  "usage": {"cost": "0.000001", "prompt_tokens": 15, "completion_tokens": 2},
                  "choices": [{"finish_reason": "stop", "message": {"role": "assistant", "content": "OK"}}]}
    generation = {"data": {"id": completion["id"], "model": MODEL, "provider_name": "Darkbloom",
                           "is_byok": False, "total_cost": "0.000001", "tokens_prompt": 15,
                           "tokens_completion": 2, "native_tokens_prompt": 15,
                           "native_tokens_completion": 2, "native_tokens_reasoning": 0,
                           "num_search_results": 0, "num_fetches": 0}}
    return completion, generation

def simulate():
    completion, generation = fixtures()
    responses = iter([FixtureResponse(completion), FixtureResponse(generation)])
    log = []
    protocol = ProbeProtocol(lambda host, timeout: FixtureConnection(next(responses), log), "fictional-key")
    now = datetime.now(timezone.utc)
    key = {"data": {"limit":"2", "limit_remaining":"2", "usage":"0", "limit_reset":None,
                    "expires_at":(now+timedelta(days=1)).isoformat(),
                    "is_management_key":False, "is_provisioning_key":False}}
    routes = {"data": {"id": MODEL, "endpoints": [{"tag": ROUTE,
        "context_length": 32000, "max_completion_tokens": 2048,
        "supported_parameters": ["tools", "structured_outputs", "max_tokens", "reasoning"],
        "pricing": dict(OBSERVED_RATES)}]}}
    def gate():
        return check_readiness(key, routes, account_floor="0.10", observed_at=now,
                               workspace_confirmed=True, residual_risk_accepted=True)
    with tempfile.TemporaryDirectory() as directory:
        budget = Budget(Path(directory) / "fixture.sqlite")
        return run_protocol(protocol, budget, simulated_authorization=True,
                            remaining=gate(), dispatch_check=gate)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version=VERSION)
    parser.add_argument("--simulate", action="store_true", required=True)
    parser.parse_args()
    result = simulate()
    print(json.dumps(result, indent=2))
    return 0 if result["status"] == "settled" else 1

if __name__ == "__main__":
    raise SystemExit(main())
