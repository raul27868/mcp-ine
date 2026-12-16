"""D.2A: read-only historical ledger snapshot and production-shaped rehearsal.

No production migration, activation, credentials, POST or external connection.
"""
import argparse
import asyncio
from contextlib import closing
from datetime import date
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic
from uuid import uuid4

from backend.config import private_directory, read_key
from backend.security.budget import Budget, BudgetDenied
from backend.security.pricing import dollars
from backend.llm.openrouter import get_json, ProviderError
from backend.llm.agent_transport import verified_connection, wall_deadline
from experiments import agent_live_readiness as readiness
from experiments import agent_durable_query as durable
from experiments import agent_query_budget as accounting
from experiments import agent_wire_integration as integration

VERSION="0.1.0"
PRIVATE=Path("/opt/mcp-ine/private")
MAX_LEDGER_BYTES=8*1024*1024
require=accounting.require


def _fingerprint(path):
    private_directory(path.parent)
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as stream:
        info=os.fstat(stream.fileno())
        require(stat.S_ISREG(info.st_mode) and info.st_uid==os.getuid() and
                not info.st_mode&0o077 and info.st_nlink==1 and
                0<info.st_size<=MAX_LEDGER_BYTES,"unsafe_source")
        raw=stream.read(MAX_LEDGER_BYTES+1)
        require(len(raw)<=MAX_LEDGER_BYTES,"source_too_large")
        return (info.st_dev,info.st_ino,info.st_size,info.st_mtime_ns,hashlib.sha256(raw).digest())


def _no_sidecars(path):
    require(not any(os.path.lexists(str(path)+suffix) for suffix in ("-wal","-shm","-journal")),
            "source_sidecar_or_concurrent_writer")


def _legacy_rows(db):
    durable._integrity(db)
    require(db.execute("PRAGMA user_version").fetchone()==(0,), "source_schema_version")
    require(db.execute("PRAGMA journal_mode").fetchone()==("delete",),"source_not_delete_journal")
    objects=db.execute("SELECT type,name FROM sqlite_master WHERE name NOT LIKE 'sqlite_%' ORDER BY name").fetchall()
    require(objects==[("table","calls"),("table","control")],"source_schema_objects")
    calls=db.execute("PRAGMA table_info(calls)").fetchall()
    control=db.execute("PRAGMA table_info(control)").fetchall()
    require(calls==[(0,"id","TEXT",0,None,1),(1,"day","TEXT",1,None,0),
                     (2,"reserved","INTEGER",1,None,0),(3,"actual","INTEGER",0,None,0)]
            and control==[(0,"id","INTEGER",0,None,1),(1,"stopped","INTEGER",1,None,0)],"source_schema_columns")
    require(db.execute("SELECT * FROM control").fetchall()==[(1,1)],"source_not_stopped")
    rows=db.execute("SELECT id,day,reserved,actual FROM calls").fetchall()
    require(len(rows)==1 and type(rows[0][0]) is str and 0<len(rows[0][0])<=128 and
            type(rows[0][2]) is int and rows[0][2]==10_000_000 and
            type(rows[0][3]) is int and rows[0][3]==durable.HISTORICAL,"unexpected_history")
    try:
        require(date.fromisoformat(rows[0][1]).isoformat()==rows[0][1],"invalid_history_date")
    except (TypeError,ValueError):
        raise BudgetDenied("invalid_history_date") from None
    return rows


def _backup(source,target):
    # Both absolute paths; target must not exist. Source never opened by Budget.
    before=_fingerprint(source)
    _no_sidecars(source)
    fd=os.open(target,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
    os.close(fd)
    deadline=monotonic()+10
    def progress(status,remaining,total):
        require(monotonic()<deadline and 0<=total<=MAX_LEDGER_BYTES//512,"backup_deadline_or_size")
    with closing(sqlite3.connect(source.as_uri()+"?mode=ro",uri=True,timeout=2)) as src:
        src.execute("PRAGMA query_only=ON")
        src.execute("BEGIN")
        rows=_legacy_rows(src)
        with closing(sqlite3.connect(target,timeout=2)) as dst:
            src.backup(dst,pages=32,progress=progress,sleep=.05)
        src.rollback()
    _no_sidecars(source)
    require(_fingerprint(source)==before,"source_changed")
    with closing(sqlite3.connect(target.as_uri()+"?mode=ro",uri=True,timeout=2)) as check:
        require(_legacy_rows(check)==rows,"backup_mismatch")
    return before,rows


class CopyFixture(durable.Fixture):
    """Reuse the D.1 gate only in a freshly generated private clone."""
    def __init__(self,snapshot):
        self.temp=TemporaryDirectory(prefix="ine-durable-fixture-",dir=snapshot.parent)
        self.root=Path(self.temp.name).resolve()
        self.nonce=uuid4().hex
        try:
            path=self.root/durable.DB_NAME
            _,rows=_backup(snapshot,path)
            target=Budget(path)  # safe: only the copy
            durable._migrate(target,self.nonce,"candidate-labels",history_id=rows[0][0])
            fd=os.open(self.root/"lease.lock",os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
            os.close(fd)
        except BaseException:
            self.temp.cleanup()
            raise


def _deny(callback):
    try:
        callback()
    except BudgetDenied:
        return True
    return False


def _stop_scenario(snapshot,phase):
    with CopyFixture(snapshot) as fixture:
        with fixture.lease(grant=True) as lease:
            rid,_=accounting.reserve(lease,"interpret",quote=accounting.quote(model=durable.CANDIDATE.requested_model))
            if phase=="anchored":
                lease.mark_attempted(rid)
                completion,generation=accounting.fixture("interpret",route=durable.CANDIDATE)
                lease.record_completion(rid,completion,semantic_valid=True)
            # Invoke the actual admin CLI in a different process, against the clone.
            legacy=Budget(lease.budget.path)
            legacy_dispatch_denied=_deny(lambda:legacy.check_dispatch(rid))
            legacy_reserve_denied=_deny(lambda:legacy.reserve(1,authorized=True,provider_remaining=100))
            legacy_reconcile_denied=_deny(lambda:legacy.reconcile(rid,0))
            stopped=subprocess.run([sys.executable,"-m","backend.security.cli","stop","--ledger",str(lease.budget.path)],
                 capture_output=True,text=True,timeout=30,check=True)
            cli=json.loads(stopped.stdout)
            after=lease.status()
            blocked=_deny(lambda:lease.mark_attempted(rid))
        with fixture.lease() as lease:
            recovery=None
            if phase=="anchored":
                recovery=lease.recover(rid,generation)
            terminal=lease.status()
        return {"legacy_dispatch_denied":legacy_dispatch_denied,"legacy_reserve_denied":legacy_reserve_denied,
                "legacy_reconcile_denied":legacy_reconcile_denied,"admin_stop":cli,
                "after_stop":after,"next_marker_denied":blocked,
                "after_recovery":terminal,"recovery":recovery,"second_grant_denied":durable.denied_grant(fixture)}


def rehearse(source,*,fictional):
    """No mutation of source. Tests run on two-level private temporary copies."""
    source=Path(source)
    private_directory(source.parent)
    with TemporaryDirectory(prefix="ine-ledger-review-",dir=source.parent) as temp:
        snapshot=Path(temp)/"legacy-snapshot.sqlite"
        fingerprint,rows=_backup(source,snapshot)
        success=asyncio.run(integration._run("success",fixture_factory=lambda:CopyFixture(snapshot)))
        unattempted=_stop_scenario(snapshot,"reserved")
        anchored=_stop_scenario(snapshot,"anchored")
        # A manual stop must also revoke an unused permit.
        with CopyFixture(snapshot) as fixture:
            with fixture.lease() as lease:
                lease.budget.stop()
                fresh=lease.status()
            fresh_denied=durable.denied_grant(fixture)
        with closing(sqlite3.connect(snapshot.as_uri()+"?mode=ro",uri=True,timeout=2)) as check:
            snapshot_unchanged=_legacy_rows(check)==rows
        _no_sidecars(source)
        unchanged=_fingerprint(source)==fingerprint
        passed={
            "source_unchanged":unchanged,"snapshot_unchanged":snapshot_unchanged,
            "integrated_clone":success["status"]=="answered" and success["post_fixture_calls"]==6
              and success["get_fixture_calls"]==6 and success["mcp_fixture_calls"]==5
              and success["fixture_ledger"]["spent_nano_usd"]==360960
              and success["fixture_ledger"]["reserved_nano_usd"]==0 and success["fixture_ledger"]["scope_stopped"]
              and success["context_closed"] and success["wire_hashes_match"] and success["all_connections_closed"],
            "manual_stop_before_marker":unattempted["after_stop"]["pending_state"]=="blocked_before_attempt"
              and unattempted["after_stop"]["post_markers"]==0 and unattempted["after_stop"]["reserved_nano_usd"]==410000
              and unattempted["after_stop"]["closed_reason"]=="manual_stop",
            "manual_stop_with_anchor":anchored["after_stop"]["pending_state"]=="uncertain"
              and anchored["after_stop"]["reserved_nano_usd"]==410000 and anchored["after_stop"]["closed_reason"]=="manual_stop"
              and anchored["after_recovery"]["spent_nano_usd"]==60960 and anchored["after_recovery"]["reserved_nano_usd"]==0
              and anchored["recovery"]["proposal_may_continue"] is False,
            "legacy_paths_blocked":all(x[k] for x in (unattempted,anchored)
                                        for k in ("legacy_dispatch_denied","legacy_reserve_denied","legacy_reconcile_denied")),
            "no_second_grant":all(x["second_grant_denied"] and x["next_marker_denied"] and x["admin_stop"]["stopped"]
                                   for x in (unattempted,anchored)),
            "unused_permit_revoked":fresh_denied and fresh["scope_state"]=="closed" and fresh["scope_stopped"],
        }
        result={"version":VERSION,"mode":"synthetic-legacy-rehearsal" if fictional else "real-ledger-read-only-copy",
                "status":"rehearsal_passed" if all(passed.values()) else "rehearsal_failed",
                "checks":passed,"matched":sum(passed.values()),"scenarios":len(passed),
                "historical_ledger":{"spent_nano_usd":durable.HISTORICAL,"reserved_nano_usd":0,"stopped":True},
                "clone_success":success,"clone_stop_before_marker":unattempted,"clone_stop_with_anchor":anchored,
                "source_read_only":True,"production_ledger_read":not fictional,"production_ledger_migrated":False,
                "real_ledger_modified":False,"production_permission_created":False,"network_calls":0,"real_llm_calls":0,
                "real_mcp_calls":0,"spending_authorized":False,"live_ready":False,
                "maximum_real_cost_verified":False,"exact_route_verified":False}
    return result


OBSERVED_RATES={"prompt":"0.000000024","completion":"0.000000144",
                "input_cache_read":"0.0000000012","discount":"0"}

def inspect_metadata(payloads):
    report=readiness.inspect(*payloads)
    candidate=durable.CANDIDATE
    rows=payloads[2]["data"]["endpoints"]
    matches=[row for row in rows if isinstance(row,dict) and row.get("tag")==candidate.provider_route]
    rates=matches[0].get("pricing") if len(matches)==1 else None
    rates_match=False
    try:
        rates_match=type(rates) is dict and set(rates)==set(OBSERVED_RATES) and all(
            dollars(rates[k])==dollars(v) for k,v in OBSERVED_RATES.items())
    except BudgetDenied:
        pass
    report["d2_checks"]={
        "catalog_slug_matches_historical":report["canonical_slug_advertised"]==candidate.reported_model,
        "single_exact_route":report["checks"]["single_exact_route"],
        "structured_mode_declared":report["proposal_modes_declared"]["structured"],
        "route_declares_response_format":report["route_parameter_declarations"]["response_format"],
        "historical_rate_fields_and_values_match":rates_match,
        "no_additional_billing_authorization":True}
    report["d2_status"]="review_required"
    report["production_permission_created"]=False
    report["production_ledger_migrated"]=False
    report["manual_workspace_check_required"]=True
    report["residual_risk_acceptance_required"]=True
    report["tls_factory"]="verified-hostname-and-certificate"
    return report


def metadata():
    """Three GET only, using the future TLS connection factory."""
    key=read_key(PRIVATE/"openrouter.key")
    started=monotonic()
    payloads=[]
    for resource,kwargs in (("key",{}),("models",{}),("endpoints",{"model_id":durable.CANDIDATE.requested_model})):
        with wall_deadline(15):
            payloads.append(get_json(resource,key,connection_factory=verified_connection,**kwargs))
    require(0<=monotonic()-started<=60,"metadata_stale")
    return inspect_metadata(payloads)


def demo():
    with TemporaryDirectory(prefix="ine-d2-demo-") as directory:
        path=Path(directory)/"budget.sqlite"
        ledger=Budget(path)
        with ledger.transaction() as db:
            db.execute("INSERT INTO calls VALUES (?,?,?,?)",("fixture-historical",date.today().isoformat(),10_000_000,960))
            db.execute("UPDATE control SET stopped=1")
        return rehearse(path,fictional=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version",action="version",version=VERSION)
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--demo",action="store_true")
    group.add_argument("--rehearse",action="store_true")
    group.add_argument("--metadata",action="store_true")
    args=parser.parse_args()
    try:
        result=demo() if args.demo else metadata() if args.metadata else rehearse(PRIVATE/"budget.sqlite",fictional=False)
    except (OSError,ValueError,TypeError,sqlite3.Error,BudgetDenied,ProviderError,KeyError,subprocess.SubprocessError):
        print(json.dumps({"version":VERSION,"status":"blocked","spending_authorized":False,"live_ready":False,
                          "reason":"source_or_rehearsal_check_failed"},indent=2))
        return 1
    print(json.dumps(result,indent=2))
    return int(result["status"] not in ("rehearsal_passed","review_required"))


if __name__=="__main__":
    raise SystemExit(main())
