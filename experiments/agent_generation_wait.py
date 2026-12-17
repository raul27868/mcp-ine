"""D.3.22: bounded generation polling rehearsal. No live CLI or network factory."""
import argparse
import json
from math import isfinite

from backend.llm.agent_transport import HTTPStatus, MAX_TIMEOUT, generation_id
from backend.llm.openrouter import ProviderError

VERSION = "0.1.0"
DELAYS = (2, 4, 8, 12, 16, 20)
LOOKUP_WINDOW = 90
LOCAL_MARGIN = 30


def poll(identifier, *, exchange, clock, remaining_scope, pause, trace):
    """Only GET for the exact anchored ID; exchange must enforce supplied timeout.

    This is policy only. The caller must persist the completion and semantic
    verdict before polling, validate cost/identity/usage after polling, and
    enforce the original permit on all downstream activity. No renewal of
    price evidence, permission or scope. Trace contains no ID or payload.
    """
    identifier = generation_id(identifier)
    started = clock()
    if not isfinite(started) or trace:
        raise ProviderError("lookup_already_attempted_or_clock_invalid")
    previous = started
    def remaining():
        nonlocal previous
        now, scope = clock(), remaining_scope()
        if not isfinite(now) or not isfinite(scope) or now < previous:
            raise ProviderError("lookup_clock_invalid")
        previous = now
        return min(LOOKUP_WINDOW - (now - started), scope - LOCAL_MARGIN)
    for i in range(len(DELAYS) + 1):
        if remaining() < MAX_TIMEOUT:
            raise ProviderError("lookup_window_insufficient")
        entry = {"attempt": i+1, "elapsed_s": round(clock()-started, 3), "http_status": None}
        trace.append(entry)
        try:
            result = exchange(identifier, MAX_TIMEOUT)
        except HTTPStatus as exc:
            entry["http_status"] = exc.status
            if exc.status != 404 or i == len(DELAYS):
                raise
            delay = DELAYS[i]
            if remaining() < delay + MAX_TIMEOUT:
                raise ProviderError("lookup_window_insufficient") from None
            entry["wait_s"] = delay
            pause(delay)
        else:
            entry["http_status"] = 200
            if remaining() <= 0:
                raise ProviderError("lookup_window_expired")
            if type(result) is not dict:
                raise ProviderError("lookup_shape")
            return result
    raise ProviderError("lookup_unavailable")


class Clock:
    def __init__(self):
        self.now = 0

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += seconds


# ready time, scope left, terminal HTTP status, per GET duration, expected
CASES = {
    "immediate": (0, 170, 404, 1, True),
    "short_delay": (6, 170, 404, 1, True),
    "beyond_old_retries": (25, 170, 404, 1, True),
    "beyond_quote_window": (61, 170, 404, 1, True),
    "never_available": (1000, 170, 404, 1, False),
    "short_scope": (25, 46, 404, 1, False),
    "http_401": (1000, 170, 401, 1, False),
    "http_429": (1000, 170, 429, 1, False),
    "http_500": (1000, 170, 500, 1, False),
    "slow_gets": (85, 170, 404, 14, False),
}


def scenario(name):
    ready, scope, status, duration, expected = CASES[name]
    clock, trace = Clock(), []
    def exchange(identifier, timeout):
        assert identifier == "gen-fixture-generation" and timeout == MAX_TIMEOUT
        clock.advance(duration)
        if clock() < ready:
            raise HTTPStatus(status)
        return {"data": {"id": identifier}}
    available = False
    try:
        poll("gen-fixture-generation", exchange=exchange, clock=clock,
             remaining_scope=lambda: scope-clock(), pause=clock.advance, trace=trace)
        available = True
    except ProviderError:
        pass
    return {"case": name, "metadata_received": available, "matched": available == expected,
            "elapsed_s": clock(), "fixture_gets": len(trace), "trace": trace,
            "metadata_receipt_authorizes_mcp": False}


def demo():
    results = [scenario(name) for name in CASES]
    return {"version": VERSION, "mode": "offline-virtual-clock", "scenarios": len(results),
            "matched": sum(r["matched"] for r in results), "max_gets": len(DELAYS)+1,
            "lookup_window_s": LOOKUP_WINDOW, "local_margin_s": LOCAL_MARGIN,
            "max_exchange_s": MAX_TIMEOUT, "results": results, "network_calls": 0,
            "post_attempts": 0, "real_mcp_calls": 0, "real_ledger_used": False,
            "spending_authorized": False, "live_ready": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version=VERSION)
    parser.add_argument("--demo", action="store_true", required=True)
    parser.parse_args()
    result=demo()
    print(json.dumps(result, indent=2))
    return int(result["matched"] != result["scenarios"])


if __name__ == "__main__":
    raise SystemExit(main())
