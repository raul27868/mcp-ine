"""F4.2C.3 recovery: only GET generation and settle the stopped one-shot ledger."""
import argparse
import json
import os
import re
import stat

from backend.config import private_directory, read_key
from backend.llm.openrouter import ProviderError, _unique_pairs, _reject_constant
from backend.security.budget import Budget, BudgetDenied, amount
from backend.security.pricing import dollars, ceil_fraction, NANO
from experiments.openrouter_first_call import MODEL, ROUTE, RESERVATION, generation_id, count
from experiments.openrouter_first_live import PRIVATE, REPORT, Journal, LiveProtocol, utcnow

VERSION = "0.1.0"
RECOVERY = "f4-2c3-reconciliation.json"

def read_original(folder):
    fd = os.open(folder / REPORT, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise BudgetDenied("Unsafe original journal")
        raw = stream.read(65537)
    if len(raw) > 65536:
        raise BudgetDenied("Original journal too large")
    result = json.loads(raw, object_pairs_hook=_unique_pairs, parse_constant=_reject_constant)
    if not isinstance(result, dict):
        raise BudgetDenied("Invalid original journal")
    return result

def safe_identifier(value):
    return value if isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9._:/+@~-]{1,256}", value) else None

def assess_recovery(original, payload):
    """Match the original durable rounded cost and independent generation data."""
    data = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(data, dict) or data.get("id") != original["generation_id"]:
        raise ProviderError("Generation mismatch")
    if data.get("is_byok") is not False:
        raise ProviderError("Billing source uncertain")
    actual = ceil_fraction(dollars(data.get("total_cost")) * NANO)
    if actual != original["reported_cost_nano_usd"]:
        raise ProviderError("Charge mismatch at nano-USD precision")
    model = safe_identifier(data.get("model"))
    provider = safe_identifier(data.get("provider_name"))
    token_fields = ("tokens_prompt", "tokens_completion", "native_tokens_prompt",
                    "native_tokens_completion", "native_tokens_reasoning",
                    "native_tokens_cached", "num_search_results", "num_fetches",
                    "num_media_prompt", "num_media_completion", "num_input_audio_prompt")
    issues = ["original_completion_not_retained", "exact_route_not_verified"]
    if model != MODEL:
        issues.append("returned_model_id_differs")
    if not provider or provider.casefold() != "darkbloom":
        issues.append("provider_unverified_or_differs")
    if actual > RESERVATION:
        issues.append("reservation_exceeded")
    return {"actual_nano_usd": actual, "cost_corroborated_to_nano_usd": True,
            "model_reported": model, "provider_reported": provider, "byok": False,
            "exact_route_verified": False, "answer_ok": None,
            "finish_reason": safe_identifier(data.get("finish_reason")),
            "token_metadata": {field: count(data.get(field)) for field in token_fields},
            "issues": issues}

def reconcile(folder, *, lookup=None):
    """No POST, no new reservation, no reset, original journal preserved."""
    result = {"version": VERSION, "mode": "first-call-recovery", "post_attempts": 0,
              "status": "blocked"}
    stage = "original_journal"
    try:
        folder = private_directory(folder)
        journal = Journal(folder)
        journal.path = folder / RECOVERY
        if os.path.lexists(journal.path):
            raise BudgetDenied("Recovery journal already exists")
        original = read_original(folder)
        if (original.get("mode") != "real-private-one-shot" or
                original.get("status") != "uncertain_stopped" or original.get("http_status") != 404
                or type(original.get("post_attempts")) is not int or original["post_attempts"] != 1
                or original.get("model") != MODEL or original.get("requested_route") != ROUTE
                or original.get("reservation_nano_usd") != RESERVATION):
            raise BudgetDenied("Not the supported first-call 404 recovery")
        identifier = original.get("reservation_id")
        if not isinstance(identifier, str) or not re.fullmatch(r"[a-f0-9]{32}", identifier):
            raise BudgetDenied("Invalid reservation ID")
        gen = generation_id(original.get("generation_id"))
        amount(original.get("reported_cost_nano_usd"), allow_zero=True)
        result["generation_id"] = gen
        result["reservation_id"] = identifier
        result["requested_model"] = MODEL
        result["requested_route"] = ROUTE
        result["original_reported_cost_nano_usd"] = original["reported_cost_nano_usd"]
        stage = "ledger"
        if not (folder / "budget.sqlite").is_file():
            raise BudgetDenied("Missing ledger")
        budget = Budget(folder / "budget.sqlite")
        def verify_pending(db):
            if db.execute("SELECT stopped FROM control WHERE id=1").fetchone() != (1,):
                raise BudgetDenied("Ledger not stopped")
            if db.execute("SELECT id, reserved, actual FROM calls").fetchall() != [(identifier, RESERVATION, None)]:
                raise BudgetDenied("Reservation mismatch")
        with budget.transaction() as db:
            verify_pending(db)
        stage = "generation"
        if lookup is None:
            key = read_key(folder / "openrouter.key")
            lookup = LiveProtocol(key).generation
        payload = lookup(gen)
        result.update(assess_recovery(original, payload))
        stage = "reconciliation"
        # Record corroborated evidence first. Exclusive marker prevents repeat;
        # if a crash interrupts commit, inspect both files and ledger manually.
        with budget.transaction() as db:
            verify_pending(db)
            result["status"] = "charge_confirmed_pending_ledger"
            result["checked_at"] = utcnow().isoformat()
            journal.start(result)
            db.execute("UPDATE calls SET actual=? WHERE id=?", (result["actual_nano_usd"], identifier))
        result["ledger"] = budget.status()
        result["status"] = "settled_stopped"
        journal.update(result)
    except Exception as exc:
        result["status"] = "blocked" if stage != "reconciliation" else "inspect_journal_and_ledger"
        result["reason"] = stage
        if isinstance(exc, ProviderError) and type(getattr(exc, "status", None)) is int:
            result["http_status"] = exc.status
    return result

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version=VERSION)
    parser.add_argument("--reconcile", action="store_true", required=True)
    parser.parse_args()
    result = reconcile(PRIVATE)
    print(json.dumps(result, indent=2))
    return 0 if result["status"] == "settled_stopped" else 1

if __name__ == "__main__":
    raise SystemExit(main())
