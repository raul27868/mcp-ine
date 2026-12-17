"""F4.4C.3C: durable single-query rehearsal on an internally generated fixture.

Linux process lock + SQLite. No real path CLI, secret, transport or real ledger.
"""
import argparse
from contextlib import closing
from datetime import datetime, timezone, timedelta
import fcntl
import hashlib
import json
import multiprocessing as mp
import os
from pathlib import Path
import sqlite3
import stat
from tempfile import TemporaryDirectory
import threading
from time import monotonic
from uuid import uuid4

from backend.config import private_directory
from backend.security.budget import Budget, BudgetDenied, DAILY, TOTAL
from backend.security.limits import MAX_QUERY_SECONDS
from backend.agent.contracts import STAGES
from backend.agent.llm_adapter import RouteSpec
from experiments.agent_llm_adapter import ROUTE
from experiments import agent_query_budget as accounting
from experiments.agent_integrated_offline import FixtureDriver
from experiments import agent_flow

VERSION = "0.1.4"
CANDIDATE = RouteSpec("qwen/qwen4-35b-a3b","qwen/qwen4-35b-a3b-20261203","darkbloom/int4","Darkbloom")
ROUTES = {"fictional": ROUTE, "candidate-labels": CANDIDATE}
HISTORICAL = 960
DB_NAME = "synthetic-durable.sqlite"
HISTORY_ID = "fictional-historical-call"
require = accounting.require


def _check_file(path):
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid()
            and not info.st_mode & 0o077 and info.st_nlink == 1, "unsafe_fixture_file")


def _integrity(db):
    require(db.execute("PRAGMA integrity_check").fetchall() == [("ok",)], "integrity_failed")


def _migrate(budget, nonce, route_kind="fictional", *, history_id=HISTORY_ID, validate_source=None):
    """Atomic additive migration, with optional strict source validation."""
    require(route_kind in ROUTES, "unknown_fixture_route")
    with budget.transaction() as db:
        _integrity(db)
        require(db.execute("PRAGMA user_version").fetchone()[0] == 0, "unexpected_version")
        require(db.execute("SELECT * FROM control").fetchall() == [(1, 1)], "historical_stop_required")
        rows = db.execute("SELECT id,day,reserved,actual FROM calls").fetchall()
        require(len(rows) == 1 and rows[0][0] == history_id and rows[0][2] == 10_000_000 and rows[0][3] == HISTORICAL,
                "unexpected_fixture_history")
        if validate_source is not None:
            validate_source(db)
        accounting.initialize_journal(db)
        db.execute("""CREATE TABLE query_scope (
            id INTEGER PRIMARY KEY CHECK(id=1), nonce TEXT NOT NULL, state TEXT NOT NULL
            CHECK(state IN ('fresh','active','closed')), stopped INTEGER NOT NULL CHECK(stopped IN (0,1)),
            granted_at TEXT, expires_at TEXT, closed_reason TEXT, route_kind TEXT NOT NULL)""")
        db.execute("INSERT INTO query_scope VALUES (1,?,'fresh',1,NULL,NULL,NULL,?)", (nonce,route_kind))
        db.execute("PRAGMA user_version=1")
        require(db.execute("SELECT id,day,reserved,actual FROM calls").fetchall() == rows,
                "history_changed")
        _integrity(db)


class Fixture:
    """Only public factory. Source and migrated copy are created in a private temp dir."""
    def __init__(self, *, route_kind="fictional"):
        self.temp = TemporaryDirectory(prefix="ine-durable-fixture-")
        self.root = Path(self.temp.name).resolve()
        self.nonce = uuid4().hex
        try:
            self.source = Budget(self.root / "synthetic-source.sqlite")
            with self.source.transaction() as db:
                db.execute("INSERT INTO calls VALUES (?,?,?,?)", (HISTORY_ID,
                    datetime.now(timezone.utc).date().isoformat(), 10_000_000, HISTORICAL))
                db.execute("UPDATE control SET stopped=1 WHERE id=1")
            target = Budget(self.root / DB_NAME)
            # SQLite backup from a synthetic source, never the production DB.
            with closing(sqlite3.connect(self.source.path)) as src, closing(sqlite3.connect(target.path)) as dst:
                src.backup(dst)
            _migrate(target, self.nonce,route_kind)
            fd = os.open(self.root / "lease.lock", os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            os.close(fd)
        except BaseException:
            self.temp.cleanup()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.temp.cleanup()

    def lease(self, *, grant=False):
        return _Lease(self.root, self.nonce, grant=grant)


class _ScopedAccounting(accounting.OfflineQueryBudget):
    """Reuse C.2 economics, but admit only the synthetic one-shot scope.

    Legacy global stop remains 1 even while the fixture scope is active.
    """
    def __init__(self, budget):
        self.budget = budget
        with budget.transaction() as db:
            kind = db.execute("SELECT route_kind FROM query_scope").fetchone()[0]
        require(kind in ROUTES, "unknown_fixture_route")
        self.route = ROUTES[kind]
        self.cap = accounting.QUERY_CAP
        self.input_cap = accounting.QUERY_INPUT_CAP
        self.output_cap = accounting.QUERY_OUTPUT_CAP
        self.started = monotonic()
        self.clock = monotonic

    def _stopped(self, db):
        state, stopped, expiry = db.execute(
            "SELECT state,stopped,expires_at FROM query_scope WHERE id=1").fetchone()
        return (db.execute("SELECT stopped FROM control WHERE id=1").fetchone()[0] != 1
                or state != "active" or stopped != 0 or expiry is None
                or datetime.now(timezone.utc) >= datetime.fromisoformat(expiry))

    @staticmethod
    def _stop(db):
        db.execute("UPDATE query_scope SET stopped=1 WHERE id=1")

    def _admit(self, db, maximum, remaining, day):
        require(not self._stopped(db), "scope_stopped")
        # No global reset; no other reservations, same conservative global ceilings.
        require(db.execute("SELECT stopped FROM control WHERE id=1").fetchone() == (1,),
                "legacy_stop_changed")
        require(not db.execute("SELECT 1 FROM calls WHERE actual IS NULL").fetchone(),
                "outstanding_reservation")
        total, daily = db.execute("""SELECT COALESCE(SUM(actual),0),
            COALESCE(SUM(CASE WHEN day=? THEN actual ELSE 0 END),0) FROM calls""", (day,)).fetchone()
        require(maximum <= max(0, min(TOTAL-total, DAILY-daily, remaining)), "budget_exhausted")


class _Lease:
    """Private fixture-only handle; exclusive OS lock survives SQLite transactions.

    No process may reopen an interrupted query to dispatch. Recovery is terminal.
    """
    @staticmethod
    def _paths(root):
        root = private_directory(root)
        require(root.name.startswith("ine-durable-fixture-"), "not_fixture")
        return root, root / DB_NAME, root / "lease.lock"

    schema_version = 1
    scope_seconds = MAX_QUERY_SECONDS

    def _accounting_engine(self,budget):
        return _ScopedAccounting(budget)

    def __init__(self, root, nonce, *, grant):
        self.pid = os.getpid()
        self.mutex = threading.RLock()
        self.fd = None
        self.active = False
        self.root, path, lock = self._paths(root)
        _check_file(path)
        # Lock pre-existing inode; no create/truncate; reject symlink.
        fd = os.open(lock, os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK)
        try:
            info = os.fstat(fd)
            require(stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid()
                    and not info.st_mode & 0o077 and info.st_nlink == 1, "unsafe_lock")
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise BudgetDenied("lease_busy") from None
            self.fd = fd
            # Verify marker without Budget constructor making or modifying schema.
            with closing(sqlite3.connect(path)) as check:
                require(check.execute("PRAGMA user_version").fetchone()[0] == self.schema_version, "unexpected_version")
                require(check.execute("SELECT nonce FROM query_scope").fetchall() == [(nonce,)], "not_fixture")
                _integrity(check)
            self.budget = Budget(path)
            self.engine = self._accounting_engine(self.budget)
            with self.budget.transaction() as db:
                state, stopped = db.execute("SELECT state,stopped FROM query_scope WHERE id=1").fetchone()
                require(db.execute("SELECT stopped FROM control WHERE id=1").fetchone() == (1,), "legacy_stop_changed")
                if state == "active":
                    self._close_in(db, "interrupted")
                elif state == "fresh" and grant is True and stopped == 1:
                    now = datetime.now(timezone.utc)
                    db.execute("""UPDATE query_scope SET state='active', stopped=0,
                        granted_at=?, expires_at=? WHERE id=1""", (now.isoformat(),
                        (now + timedelta(seconds=self.scope_seconds)).isoformat()))
                    self.active = True
                elif state == "fresh" and grant is not True:
                    # Inspection alone does not consume an unused permit.
                    pass
            if grant is True and not self.active:
                raise BudgetDenied("grant_already_consumed")
        except BaseException:
            self.fd = None
            os.close(fd)
            raise

    @staticmethod
    def _close_in(db, reason):
        db.execute("""UPDATE query_scope SET state='closed',stopped=1,closed_reason=?
            WHERE id=1 AND state='active'""", (reason,))
        # No marker = conservatively retain reservation; marker without anchor
        # = ambiguous; anchor allows only terminal recovery.
        db.execute("""UPDATE journal SET state='uncertain',issues=?
            WHERE state IN ('attempted','completion_recorded')""", (json.dumps([reason]),))
        db.execute("""UPDATE journal SET state='blocked_before_attempt',issues=?
            WHERE state='reserved'""", (json.dumps([reason]),))

    def _owned(self):
        require(self.fd is not None and os.getpid() == self.pid, "lease_not_owned")

    def __enter__(self):
        return self

    def __exit__(self, typ, value, tb):
        self.close("exception" if typ else "finished")

    def close(self, reason="finished"):
        with self.mutex:
            if self.fd is None:
                return
            self._owned()
            try:
                if self.active:
                    with self.budget.transaction() as db:
                        self._close_in(db, reason)
            finally:
                self.active = False
                fd, self.fd = self.fd, None
                os.close(fd)

    def _invoke(self, method, *args, **kwargs):
        with self.mutex:
            self._owned()
            require(self.active, "dispatch_not_granted")
            try:
                result = getattr(self.engine, method)(*args, **kwargs)
                # Retain exact settlements even if conditions fail.
                return result
            except BaseException:
                with self.budget.transaction() as db:
                    self._close_in(db, "operation_failed")
                self.active = False
                raise

    def reserve(self, *args, **kwargs):
        return self._invoke("reserve", *args, **kwargs)

    def mark_attempted(self, rid):
        return self._invoke("mark_attempted", rid)

    def dispatch(self, rid, body, send):
        """Fixture-only transport gate. Marker commits before any callback.
        The lock and the DB write transaction serialize the final recheck/send.
        """
        with self.mutex:
            self._owned()
            require(self.active, "dispatch_not_granted")
            try:
                require(type(body) is bytes, "invalid_body")
                with self.budget.transaction() as db:
                    row = self.engine._row(db,rid)
                    require(row["state"] == "reserved" and
                            hashlib.sha256(body).hexdigest() == row["request_hash"], "body_or_state_mismatch")
                self.engine.mark_attempted(rid)
                with self.budget.transaction(timeout=25) as db:
                    row = self.engine._row(db,rid)
                    age = datetime.now(timezone.utc)-datetime.fromisoformat(row["quote_time"])
                    require(row["state"] == "attempted" and row["actual"] is None
                            and not self.engine._stopped(db) and self.engine._time_ok()
                            and 0 <= age.total_seconds() <= accounting.MAX_EVIDENCE_AGE.total_seconds(),
                            "dispatch_recheck_failed")
                    return send(body)
            except BaseException:
                # The durable marker (if committed) survives and forbids replay.
                with self.budget.transaction() as db:
                    self._close_in(db, "dispatch_failed")
                self.active = False
                raise

    def record_completion(self, *args, **kwargs):
        return self._invoke("record_completion", *args, **kwargs)

    def record_semantic(self, *args, **kwargs):
        return self._invoke("record_semantic", *args, **kwargs)

    def uncertain(self, *args, **kwargs):
        return self._invoke("uncertain", *args, **kwargs)

    def settle(self, *args, **kwargs):
        return self._invoke("settle", *args, **kwargs)

    def recover(self, rid, payload):
        with self.mutex:
            self._owned()
            require(not self.active, "recovery_only_after_close")
            with self.budget.transaction() as db:
                require(db.execute("SELECT state FROM query_scope").fetchone() == ("closed",), "not_closed")
            return self.engine.recover(rid, payload)

    def status(self):
        with self.mutex:
            self._owned()
            result = self.engine.status()
            with self.budget.transaction() as db:
                state, stopped, reason = db.execute("SELECT state,stopped,closed_reason FROM query_scope").fetchone()
                history = db.execute("SELECT COALESCE(SUM(actual),0) FROM calls WHERE id NOT IN (SELECT id FROM journal)").fetchone()[0]
                pending = db.execute("SELECT state FROM journal JOIN calls USING(id) WHERE actual IS NULL").fetchone()
                result.update(scope_state=state, scope_stopped=bool(stopped), closed_reason=reason,
                    historical_spent_nano_usd=history, query_spent_nano_usd=result["spent_nano_usd"]-history,
                    pending_state=pending[0] if pending else None,
                    migration_version=db.execute("PRAGMA user_version").fetchone()[0])
            return result


def _worker(root, nonce, phase):
    """Child exits abruptly with no finally: tests real process-lock release."""
    if phase == "contend":
        try:
            with _Lease(root, nonce, grant=True):
                os._exit(41)
        except BudgetDenied as exc:
            os._exit(0 if str(exc) == "lease_busy" else 42)
    with _Lease(root, nonce, grant=True) as lease:
        rid, _ = accounting.reserve(lease, "interpret")
        if phase == "uncommitted":
            with lease.budget.transaction() as db:
                db.execute("UPDATE journal SET state='attempted',attempted=? WHERE id=?", (accounting.utc(),rid))
                os._exit(0)  # SQLite rolls back the incomplete marker transaction.
        if phase != "reserved":
            lease.mark_attempted(rid)
        if phase in ("anchored", "settled"):
            c, g = accounting.fixture("interpret")
            lease.record_completion(rid, c, semantic_valid=True)
            if phase == "settled":
                lease.settle(rid, g)
        os._exit(0)


def child(fixture, phase):
    p = mp.get_context("spawn").Process(target=_worker, args=(fixture.root, fixture.nonce, phase))
    p.start()
    p.join(15)
    if p.is_alive():
        p.kill()
        p.join()
        raise RuntimeError("fixture child timed out")
    require(p.exitcode == 0, "fixture_child_failed")


def denied_grant(fixture):
    try:
        with fixture.lease(grant=True):
            return False
    except BudgetDenied as exc:
        return str(exc) == "grant_already_consumed"


def demo():
    cases = {}
    with Fixture() as f:
        with f.lease(grant=True) as lease:
            child(f, "contend")
            driver = FixtureDriver(lease, agent_flow.QUESTION)
            try:
                result = agent_flow.run_case("success", proposal_handler=driver)
            finally:
                driver.close()
        with f.lease() as lease:
            cases["complete_query"] = {"status": result["status"], "ledger": lease.status(),
                "concurrent_process_denied": True, "context_closed": result["context_closed"]}
        cases["complete_query"]["second_grant_denied"] = denied_grant(f)
        cases["complete_query"]["source_unchanged"] = f.source.status() == {
            "spent_nano_usd": HISTORICAL, "reserved_nano_usd": 0, "stopped": True}
    for phase in ("reserved", "uncommitted", "attempted", "anchored", "settled"):
        with Fixture() as f:
            child(f, phase)
            with f.lease() as lease:
                before = lease.status()
                case = {"after_restart": before}
                if phase == "anchored":
                    with lease.budget.transaction() as db:
                        rid = db.execute("SELECT id FROM journal").fetchone()[0]
                    _, g = accounting.fixture("interpret")
                    case["recovery"] = lease.recover(rid, g)
                    case["after_recovery"] = lease.status()
            case["second_grant_denied"] = denied_grant(f)
            cases["crash_"+phase] = case
    expected = {"reserved": (0, 410000, 0, "blocked_before_attempt"),
                "uncommitted": (0, 410000, 0, "blocked_before_attempt"),
                "attempted": (1, 410000, 0, "uncertain"),
                "anchored": (1, 410000, 0, "uncertain"),
                "settled": (1, 0, 60000, None)}
    complete = cases["complete_query"]
    ledger = complete["ledger"]
    mismatches = []
    if not (complete["status"] == "answered" and complete["context_closed"]
            and complete["source_unchanged"] and complete["second_grant_denied"]
            and ledger["post_markers"] == ledger["settled_calls"] == 6
            and ledger["query_spent_nano_usd"] == 360000 and ledger["reserved_nano_usd"] == 0
            and ledger["stopped"] and ledger["scope_stopped"]):
        mismatches.append("complete_query")
    for phase, expectation in expected.items():
        case = cases["crash_"+phase]
        status = case["after_restart"]
        if not (case["second_grant_denied"] and status["scope_state"] == "closed"
                and status["stopped"] and status["scope_stopped"]
                and status["historical_spent_nano_usd"] == HISTORICAL
                and (status["post_markers"],status["reserved_nano_usd"],
                     status["query_spent_nano_usd"],status["pending_state"]) == expectation):
            mismatches.append("crash_"+phase)
    recovered = cases["crash_anchored"]["after_recovery"]
    if recovered["reserved_nano_usd"] != 0 or recovered["query_spent_nano_usd"] != 60000 or not recovered["scope_stopped"] or cases["crash_anchored"]["recovery"]["proposal_may_continue"]:
        if "crash_anchored" not in mismatches:
            mismatches.append("crash_anchored")
    return {"version": VERSION, "mode":"offline-durable-fixtures", "cases":cases,
            "scenarios":len(cases),"matched":len(cases)-len(mismatches),"mismatches":mismatches,
            "real_ledger_used":False,"network_calls":0,"real_llm_calls":0,"real_mcp_calls":0,
            "spending_authorized":False,"live_ready":False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version=VERSION)
    parser.add_argument("--demo", action="store_true", required=True)
    parser.parse_args()
    result = demo()
    print(json.dumps(result, indent=2))
    return int(bool(result["mismatches"]))


if __name__ == "__main__":
    raise SystemExit(main())

