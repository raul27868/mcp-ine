"""Atomic local reservations, in integer nano-USD. No provider calls."""
import sqlite3
import os
import stat
import json
from datetime import datetime, timezone
from uuid import uuid4
from contextlib import contextmanager
from pathlib import Path
from backend.config import private_directory

DAILY = 250_000_000
TOTAL = 2_000_000_000

class BudgetDenied(RuntimeError):
    pass

def amount(value, allow_zero=False):
    if type(value) is not int or value < (0 if allow_zero else 1) or value > 10**15:
        raise BudgetDenied("Unknown or invalid cost")
    return value

class Budget:
    def __init__(self, path):
        self.path = Path(path)
        private_directory(self.path.parent)
        fd = os.open(self.path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
        try:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
                raise BudgetDenied("Unsafe ledger")
        finally:
            os.close(fd)
        with self.transaction() as db:
            db.execute("CREATE TABLE IF NOT EXISTS calls (id TEXT PRIMARY KEY, day TEXT NOT NULL, reserved INTEGER NOT NULL, actual INTEGER)")
            db.execute("CREATE TABLE IF NOT EXISTS control (id INTEGER PRIMARY KEY CHECK(id=1), stopped INTEGER NOT NULL)")
            db.execute("INSERT OR IGNORE INTO control VALUES (1,0)")

    @contextmanager
    def transaction(self, *, timeout=5):
        db = sqlite3.connect(self.path, timeout=timeout)
        try:
            db.execute("BEGIN IMMEDIATE")
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()

    def _check(self, db, maximum, remaining, day):
        if db.execute("SELECT stopped FROM control WHERE id=1").fetchone()[0]:
            raise BudgetDenied("Ledger stopped")
        if db.execute("SELECT 1 FROM calls WHERE actual IS NULL LIMIT 1").fetchone():
            raise BudgetDenied("Outstanding reservation")
        total, daily = db.execute(
            "SELECT COALESCE(SUM(actual),0), COALESCE(SUM(CASE WHEN day=? THEN actual ELSE 0 END),0) FROM calls",
            (day,)).fetchone()
        available = max(0, min(TOTAL-total, DAILY-daily, remaining))
        if maximum > available:
            raise BudgetDenied("Budget exhausted")
        return available

    def _authorize(self, maximum, authorized, provider_remaining):
        maximum = amount(maximum)
        if authorized is not True:
            raise BudgetDenied("Not authorized")
        return maximum, amount(provider_remaining, allow_zero=True)

    def preview(self, maximum, *, authorized=False, provider_remaining=None, single_use=False):
        maximum, remaining = self._authorize(maximum, authorized, provider_remaining)
        with self.transaction() as db:
            day = datetime.now(timezone.utc).date().isoformat()
            available = self._check(db, maximum, remaining, day)
            if single_use and db.execute("SELECT 1 FROM calls LIMIT 1").fetchone():
                raise BudgetDenied("Single-use ledger already used")
            return {"maximum_nano_usd": maximum, "available_nano_usd": available,
                    "would_allow": True, "reserved": False}

    def reserve(self, maximum, *, authorized=False, provider_remaining=None, single_use=False):
        maximum, remaining = self._authorize(maximum, authorized, provider_remaining)
        with self.transaction() as db:
            day = datetime.now(timezone.utc).date().isoformat()
            self._check(db, maximum, remaining, day)
            if single_use and db.execute("SELECT 1 FROM calls LIMIT 1").fetchone():
                raise BudgetDenied("Single-use ledger already used")
            identifier = uuid4().hex
            db.execute("INSERT INTO calls VALUES (?,?,?,NULL)", (identifier, day, maximum))
            return identifier

    @staticmethod
    def _has_query_scope(db):
        return db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='query_scope'").fetchone() is not None

    def stop(self):
        """Persistent manual stop. Does not cancel or discard outstanding calls."""
        # A first-call POST holds the dispatch lock for at most its intended 15 s deadline.
        with self.transaction(timeout=25) as db:
            db.execute("UPDATE control SET stopped=1 WHERE id=1")
            # D.2: an explicitly scoped query must be revocable even when
            # the legacy global stop was already set. All updates are atomic.
            if self._has_query_scope(db):
                db.execute("""UPDATE query_scope SET state='closed',stopped=1,closed_reason='manual_stop'
                              WHERE state IN ('fresh','active')""")
                db.execute("""UPDATE journal SET state='uncertain',issues=?
                              WHERE state IN ('attempted','completion_recorded')""", (json.dumps(["manual_stop"]),))
                db.execute("""UPDATE journal SET state='blocked_before_attempt',issues=?
                              WHERE state='reserved'""", (json.dumps(["manual_stop"]),))

    def check_dispatch(self, identifier):
        """Recheck immediately before a future transport sends a reserved request."""
        with self.transaction() as db:
            if db.execute("SELECT stopped FROM control WHERE id=1").fetchone()[0]:
                raise BudgetDenied("Ledger stopped")
            row = db.execute("SELECT actual FROM calls WHERE id=?", (identifier,)).fetchone()
            if row is None or row[0] is not None:
                raise BudgetDenied("No pending reservation")

    @contextmanager
    def dispatch_guard(self, identifier):
        """Serialize dispatch with stop; reservation must already be durable.
        Stop cannot cancel an in-flight call and waits for this transaction.
        """
        with self.transaction() as db:
            if db.execute("SELECT stopped FROM control WHERE id=1").fetchone()[0]:
                raise BudgetDenied("Ledger stopped")
            row = db.execute("SELECT actual FROM calls WHERE id=?", (identifier,)).fetchone()
            if row is None or row[0] is not None:
                raise BudgetDenied("No pending reservation")
            yield

    def reconcile(self, identifier, actual):
        actual = amount(actual, allow_zero=True)
        with self.transaction() as db:
            if self._has_query_scope(db) and db.execute("SELECT 1 FROM journal WHERE id=?", (identifier,)).fetchone():
                raise BudgetDenied("Scoped reservation requires scoped reconciliation")
            row = db.execute("SELECT reserved, actual FROM calls WHERE id=?", (identifier,)).fetchone()
            if row is None or row[1] is not None:
                raise BudgetDenied("Unknown or settled reservation")
            db.execute("UPDATE calls SET actual=? WHERE id=?", (actual, identifier))
            if actual > row[0]:
                db.execute("UPDATE control SET stopped=1 WHERE id=1")

    def status(self):
        with self.transaction() as db:
            spent, pending = db.execute("SELECT COALESCE(SUM(actual),0), COALESCE(SUM(CASE WHEN actual IS NULL THEN reserved ELSE 0 END),0) FROM calls").fetchone()
            stopped = bool(db.execute("SELECT stopped FROM control WHERE id=1").fetchone()[0])
            return {"spent_nano_usd":spent,"reserved_nano_usd":pending,"stopped":stopped}

