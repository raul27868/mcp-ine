"""F4.2C.3: one private, explicitly authorized first inference. Not a public LIVE service."""
import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import http.client
import json
import os
from pathlib import Path
import signal
import ssl
import sys
import tempfile
from time import monotonic, sleep

from backend.config import read_key, private_directory
from backend.llm.openrouter import HOST, get_json, ProviderError
from backend.security.budget import Budget, BudgetDenied
from backend.security.pricing import dollars, ceil_fraction, NANO
from experiments.openrouter_first_call import (
    MODEL, ROUTE, RESERVATION, TIMEOUT, ProbeProtocol, ProbeHTTPError,
    check_readiness, generation_id, assess,
)

VERSION = "0.1.0"
PRIVATE = Path("/opt/mcp-ine/private")
CONFIRMATION = "CONFIRMO 0.01 USD"
REPORT = "f4-2c3-results.json"

def utcnow():
    return datetime.now(timezone.utc)

@contextmanager
def wall_deadline(seconds=TIMEOUT):
    """Linux main-thread elapsed-time guard, in addition to socket timeouts."""
    if signal.getitimer(signal.ITIMER_REAL) != (0.0, 0.0):
        raise ProviderError("Existing process timer")
    previous = signal.getsignal(signal.SIGALRM)
    def expired(signum, frame):
        raise TimeoutError("Request deadline")
    signal.signal(signal.SIGALRM, expired)
    try:
        signal.setitimer(signal.ITIMER_REAL, seconds)
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)

def verified_connection(host, *, timeout):
    if host != HOST or os.environ.get("SSLKEYLOGFILE"):
        raise ProviderError("Unsafe TLS configuration")
    context = ssl.create_default_context()
    return http.client.HTTPSConnection(HOST, timeout=timeout, context=context)

def fresh_metadata(key):
    if os.environ.get("SSLKEYLOGFILE"):
        raise ProviderError("Unsafe TLS configuration")
    with wall_deadline():
        key_payload = get_json("key", key)
    with wall_deadline():
        route_payload = get_json("endpoints", key, model_id=MODEL)
    return key_payload, route_payload

class LiveProtocol(ProbeProtocol):
    def __init__(self, key):
        super().__init__(verified_connection, key)
    def post_once(self):
        with wall_deadline():
            return super().post_once()
    def generation(self, identifier):
        # Only read-only lookup can repeat; allow delayed indexing on HTTP 404.
        for n in range(3):
            try:
                with wall_deadline():
                    return super().generation(identifier)
            except ProbeHTTPError as exc:
                if exc.status != 404 or n == 2:
                    raise
                sleep(2)

class Journal:
    """Private exclusive marker and atomically replaced, sanitized progress."""
    def __init__(self, folder):
        self.folder = private_directory(folder)
        self.path = self.folder / REPORT
    def _sync_folder(self):
        fd = os.open(self.folder, os.O_DIRECTORY | os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    def start(self, result):
        fd = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "w") as stream:
            json.dump(result, stream, indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        self._sync_folder()
    def update(self, result):
        fd, name = tempfile.mkstemp(prefix=".first-call-", dir=self.folder)
        try:
            with os.fdopen(fd, "w") as stream:
                json.dump(result, stream, indent=2)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(name, self.path)
            self._sync_folder()
        finally:
            if os.path.exists(name):
                os.unlink(name)

def attempt(folder, *, observed_at, confirmed, protocol_factory=LiveProtocol,
            metadata=fresh_metadata, now=utcnow):
    """Call only from an explicitly confirmed private CLI. Dependencies injectable for tests."""
    result = {"version": VERSION, "mode": "real-private-one-shot",
              "model": MODEL, "requested_route": ROUTE,
              "maximum_total_cost_verified": False, "account_balance_api_verified": False,
              "reservation_nano_usd": RESERVATION, "post_attempts": 0,
              "status": "preflight_blocked"}
    if confirmed is not True:
        return result | {"reason": "confirmation_missing"}
    stage = "private_ledger"
    try:
        folder = private_directory(folder)
        journal = Journal(folder)
        if os.path.lexists(journal.path) or not (folder / "budget.sqlite").is_file():
            raise BudgetDenied("Prior attempt marker or missing ledger")
        budget = Budget(folder / "budget.sqlite")
        if budget.status() != {"spent_nano_usd": 0, "reserved_nano_usd": 0, "stopped": False}:
            raise BudgetDenied("Ledger not initially clean")
        stage = "credential"
        key = read_key(folder / "openrouter.key")
        stage = "fresh_metadata"
        started_metadata = now()
        inputs = metadata(key)
        def gate():
            return check_readiness(*inputs, account_floor="0.10", observed_at=observed_at,
                                   workspace_confirmed=confirmed, residual_risk_accepted=confirmed, now=now())
        def current_gate():
            if not 0 <= (now() - started_metadata).total_seconds() <= 60:
                raise BudgetDenied("Stale provider metadata")
            return gate()
        stage = "readiness"
        remaining = current_gate()
        budget.preview(RESERVATION, authorized=True, provider_remaining=remaining, single_use=True)
        stage = "journal"
        protocol = protocol_factory(key)
        result["status"] = "prepared_no_post"
        result["prepared_at"] = now().isoformat()
        journal.start(result)
    except (Exception, KeyboardInterrupt) as exc:
        known = {"Manual evidence missing or stale", "Readiness changed",
                 "Pricing changed or unknown fields appeared", "Dedicated key already used",
                 "Stale provider metadata"}
        reason = str(exc) if isinstance(exc, BudgetDenied) and str(exc) in known else stage
        return result | {"status": "preflight_blocked", "reason": reason}
    identifier = None
    try:
        identifier = budget.reserve(RESERVATION, authorized=True, provider_remaining=remaining, single_use=True)
        result["reservation_id"] = identifier
        with budget.dispatch_guard(identifier):
            current_gate()
            result["status"] = "dispatch_intent"
            result["post_attempts"] = 1
            result["post_started_at"] = now().isoformat()
            journal.update(result)
            current_gate()
            started = monotonic()
            completion = protocol.post_once()
            result["post_elapsed_ms"] = round((monotonic() - started)*1000)
        gen = generation_id(completion.get("id"))
        result["generation_id"] = gen
        result["status"] = "awaiting_reconciliation"
        try:
            result["reported_cost_nano_usd"] = ceil_fraction(dollars(completion["usage"]["cost"])*NANO)
        except (TypeError, KeyError, BudgetDenied):
            result["reported_cost_nano_usd"] = None
        journal.update(result)
        started = monotonic()
        generation = protocol.generation(gen)
        result["lookup_elapsed_ms"] = round((monotonic() - started)*1000)
        settled = assess(completion, generation)
        # Keep charge evidence before touching the accounting row.
        result.update(settled)
        result["status"] = "charge_confirmed_pending_ledger"
        journal.update(result)
        if settled["issues"]:
            budget.stop()
        budget.reconcile(identifier, settled["actual_nano_usd"])
        result["status"] = "settled_stopped" if settled["issues"] else "settled"
    except BaseException as exc:
        # Never release the reservation if charge is uncertain. A stop failure
        # still leaves the durable reservation and exclusive journal marker.
        result["status"] = "uncertain_stopped" if identifier else "reservation_blocked"
        try:
            budget.stop()
        except Exception:
            result["status"] = "uncertain_stop_failed"
        if isinstance(exc, ProbeHTTPError):
            result["http_status"] = exc.status
        if not isinstance(exc, (Exception, KeyboardInterrupt)):
            raise
    try:
        result["ledger"] = budget.status()
        result["finished_at"] = now().isoformat()
        journal.update(result)
    except Exception:
        result["status"] = "journal_or_ledger_error_do_not_repeat"
        try:
            budget.stop()
        except Exception:
            pass
    return result

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version=VERSION)
    parser.add_argument("--execute", action="store_true", required=True)
    parser.parse_args()
    if not sys.stdin.isatty():
        print("BLOCKED: interactive terminal required")
        return 2
    print("C.3: UNA petición real; reserva local de 0.01 USD, no máximo de factura garantizado.")
    print("Comprueba AHORA en el workspace correcto: saldo >= 0.10 USD, clave dedicada")
    print("sin uso y sin renovación (limite <= 2 USD), sin BYOK en toda la lista,")
    print("sin autorrecarga, plugins/presets de pago ni uso concurrente.")
    print("Solo confirma si lo has observado en los últimos 60 segundos y aceptas el riesgo.")
    try:
        confirmed = input("Escribe " + CONFIRMATION + " : ").strip() == CONFIRMATION
    except (EOFError, KeyboardInterrupt):
        return 2
    if not confirmed:
        print("BLOCKED: no authorization; no network")
        return 2
    result = attempt(PRIVATE, observed_at=utcnow(), confirmed=True)
    print(json.dumps(result, indent=2))
    return 0 if result["status"] == "settled" else 1

if __name__ == "__main__":
    raise SystemExit(main())
