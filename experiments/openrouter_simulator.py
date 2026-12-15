"""F4.2B.2: deterministic, offline simulation. No API key, HTTP, or real ledger."""
import argparse
import json
from dataclasses import replace
from datetime import datetime, timezone, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from backend.security.budget import Budget, BudgetDenied, DAILY, TOTAL, amount
from backend.security.preflight import Quote, bounds
from backend.security.pricing import dollars, ceil_fraction, NANO

VERSION = "0.1.0"
INPUT_BOUND, OUTPUT_BOUND = 12000, 1500
SCENARIOS = (
    "success", "charged-error", "uncharged-error", "timeout",
    "malformed-response", "missing-usage", "invalid-cost", "cost-overrun",
    "token-overrun", "budget-exhausted", "unknown-credit", "unknown-extra",
    "stale-evidence", "stop-before-dispatch", "unauthorized",
)

def fictional_quote():
    return Quote("mock/model", "0.30", "1.20", "0.0002", "2", "5",
                 datetime.now(timezone.utc), True)

class MockTransport:
    """Fixed fixtures exclusively. No configurable transport or network calls."""
    def __init__(self, scenario):
        self.scenario = scenario
        self.calls = 0

    def send(self):
        self.calls += 1
        case = self.scenario
        if case == "timeout":
            raise TimeoutError("Simulated timeout")
        if case == "malformed-response":
            return []
        response = {"status": "success", "text": "Respuesta ficticia del LLM.",
                    "usage": {"prompt_tokens": 8000, "completion_tokens": 500,
                              "cost": "0.0031"}}
        if case == "charged-error":
            response["status"] = "error"
            response.pop("text")
        if case == "uncharged-error":
            response = {"status": "error",
                        "usage": {"prompt_tokens": 0, "completion_tokens": 0, "cost": "0"}}
        if case == "missing-usage":
            del response["usage"]
        if case == "invalid-cost":
            response["usage"]["cost"] = "NaN"
        if case == "cost-overrun":
            response["usage"]["cost"] = "0.006"
        if case == "token-overrun":
            response["usage"]["completion_tokens"] = OUTPUT_BOUND + 1
        return response

def parse_billing(response):
    """Require explicit fictional billing evidence. Missing is never zero."""
    if not isinstance(response, dict) or response.get("status") not in ("success", "error"):
        raise BudgetDenied("Invalid simulated response")
    usage = response.get("usage")
    if not isinstance(usage, dict):
        raise BudgetDenied("Unknown simulated usage")
    i, o = usage.get("prompt_tokens"), usage.get("completion_tokens")
    if any(type(n) is not int or not 0 <= n <= 10**9 for n in (i, o)):
        raise BudgetDenied("Invalid simulated token counts")
    actual = amount(ceil_fraction(dollars(usage.get("cost")) * NANO), allow_zero=True)
    return i, o, actual

def simulate(scenario):
    if scenario not in SCENARIOS:
        raise ValueError("Unknown scenario")
    # No path argument, no real ledger, no secrets. Each case starts independently.
    with TemporaryDirectory(prefix="mcp-ine-f4-sim-") as folder:
        path = Path(folder) / "simulation.sqlite"
        ledger = Budget(path)
        quote = fictional_quote()
        transport = MockTransport(scenario)
        authorized = scenario != "unauthorized"
        if scenario == "budget-exhausted":
            # A pre-existing fictional full-day charge, not a mock transport call.
            seed = ledger.reserve(DAILY, authorized=True, provider_remaining=TOTAL)
            ledger.reconcile(seed, DAILY)
        elif scenario == "unknown-credit":
            quote = replace(quote, account_remaining_usd=None)
        elif scenario == "unknown-extra":
            quote = replace(quote, extra_upper_usd=None)
        elif scenario == "stale-evidence":
            quote = replace(quote, observed_at=quote.observed_at - timedelta(seconds=61))

        result = {"scenario": scenario, "simulation": True, "fictional_prices_and_credit": True,
                  "network_used": False, "inference_enabled": False,
                  "real_ledger_used": False, "spending_authorized": False,
                  "model": quote.model, "input_bound": INPUT_BOUND,
                  "output_bound": OUTPUT_BOUND, "ledger_before": ledger.status(),
                  "maximum_nano_usd": None, "ledger_after_reservation": None,
                  "actual_nano_usd": None, "usage": None,
                  "estimated_token_cost_nano_usd": None, "events": []}
        events = result["events"]
        try:
            maximum, remaining = bounds(quote, INPUT_BOUND, OUTPUT_BOUND)
            result["maximum_nano_usd"] = maximum
            identifier = ledger.reserve(maximum, authorized=authorized,
                                        provider_remaining=remaining)
        except BudgetDenied:
            result["outcome"] = "blocked_before_reservation"
            events.append("preflight_or_reservation_denied")
        else:
            events.append("reserved")
            result["ledger_after_reservation"] = ledger.status()
            if scenario == "stop-before-dispatch":
                ledger.stop()
            try:
                # Evidence is checked again after reservation, before the fake send.
                bounds(quote, INPUT_BOUND, OUTPUT_BOUND)
                ledger.check_dispatch(identifier)
            except BudgetDenied:
                # No send has taken place: known zero, not a guessed charge.
                ledger.reconcile(identifier, 0)
                result["actual_nano_usd"] = 0
                result["outcome"] = "blocked_before_dispatch"
                events.extend(("dispatch_denied", "reconciled_zero_no_send"))
            else:
                events.append("mock_dispatch")
                try:
                    response = transport.send()
                    i, o, actual = parse_billing(response)
                    ledger.reconcile(identifier, actual)
                except (BudgetDenied, TimeoutError):
                    # Unknown charge: retain the outstanding reservation and stop.
                    ledger.stop()
                    result["outcome"] = "uncertain_charge"
                    events.extend(("charge_unverified", "reservation_retained", "stopped"))
                else:
                    result["actual_nano_usd"] = actual
                    result["usage"] = {"prompt_tokens": i, "completion_tokens": o}
                    # Independent token-only arithmetic for comparison; the billed
                    # amount (not the estimate) settles the fictional reservation.
                    result["estimated_token_cost_nano_usd"] = ceil_fraction(
                        (i * dollars(quote.input_per_million)
                         + o * dollars(quote.output_per_million)) * NANO / 1_000_000)
                    events.append("reconciled")
                    if actual > maximum or i > INPUT_BOUND or o > OUTPUT_BOUND:
                        ledger.stop()
                        result["outcome"] = "bound_exceeded"
                        events.append("stopped")
                    elif response["status"] == "error":
                        result["outcome"] = "known_error_reconciled"
                    elif not isinstance(response.get("text"), str) or not response["text"] or len(response["text"]) > 16000:
                        ledger.stop()
                        result["outcome"] = "invalid_content_reconciled"
                        events.append("stopped")
                    else:
                        result["outcome"] = "success"
        result["mock_calls"] = transport.calls
        result["ledger_after"] = ledger.status()
        # Verify persisted state and whether a NEW fictitious reservation would pass;
        # preview only, no automatic retry or second reservation.
        reopened = Budget(path)
        result["persisted_state_matches"] = reopened.status() == result["ledger_after"]
        try:
            m, r = bounds(fictional_quote(), INPUT_BOUND, OUTPUT_BOUND)
            reopened.preview(m, authorized=True, provider_remaining=r)
        except BudgetDenied:
            result["next_valid_preview_allowed"] = False
        else:
            result["next_valid_preview_allowed"] = True
        return result

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version=VERSION)
    parser.add_argument("scenario", choices=("all", *SCENARIOS), nargs="?", default="all")
    args = parser.parse_args()
    cases = SCENARIOS if args.scenario == "all" else (args.scenario,)
    print(json.dumps({"version": VERSION, "mode": "offline simulation",
                      "results": [simulate(case) for case in cases]}, indent=2))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
