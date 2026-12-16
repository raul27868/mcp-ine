"""D.2B: migration and production-shaped one-query gate.

CLI can inspect/migrate the stopped ledger, or run offline fixtures. No live
inference CLI in this module. D.3 supplies fresh evidence and explicit owner
authorization via agent_first_query.
"""
import argparse
import asyncio
from contextlib import closing
from datetime import datetime, timezone, timedelta
from dataclasses import dataclass
import fcntl
import json
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from time import monotonic, sleep
from uuid import uuid4

from backend.config import private_directory
from backend.security.budget import Budget, BudgetDenied
from backend.security.preflight import Quote, bounds
from backend.security.pricing import dollars, NANO
from backend.llm.agent_transport import StageHTTP, verified_connection
from experiments import agent_durable_query as durable
from experiments import agent_production_rehearsal as review
from experiments import agent_wire_integration as integration
from experiments import agent_mcp_population as population
from experiments import agent_live_readiness as readiness

VERSION="0.1.1"
PRIVATE=review.PRIVATE
DATABASE="budget.sqlite"
BACKUP="budget-f4-4d2-backup.sqlite"
LOCK="f4-4d-query.lock"
MIGRATE_CONFIRM="MIGRAR SIN GASTO"
TRIAL_CONFIRM="AUTORIZO UNA CONSULTA 0.01 USD Y RIESGO RESIDUAL"
require=durable.require


def _inspect(root):
    root=private_directory(root)
    path=root/DATABASE
    before=review._fingerprint(path)
    review._no_sidecars(path)
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro",uri=True,timeout=2)) as db:
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        version=db.execute("PRAGMA user_version").fetchone()[0]
        if version==0:
            rows=review._legacy_rows(db)
            result={"schema_version":0,"scope_state":None,"scope_stopped":True,"journal_rows":0,"post_markers":0}
            nonce=None
        else:
            require(version==1,"unsupported_version")
            durable._integrity(db)
            require(db.execute("PRAGMA journal_mode").fetchone()==("delete",),"unsafe_journal_mode")
            require(db.execute("SELECT * FROM control").fetchall()==[(1,1)],"legacy_stop_required")
            require(db.execute("SELECT type,name FROM sqlite_master WHERE name NOT LIKE 'sqlite_%' ORDER BY name").fetchall()
                    ==[("table",x) for x in ("calls","control","journal","query_policy","query_scope")],"schema_objects")
            scope=db.execute("SELECT nonce,state,stopped,route_kind FROM query_scope WHERE id=1").fetchone()
            require(scope is not None and scope[3]=="candidate-labels","wrong_scope")
            nonce,state,stopped,_=scope
            require(type(nonce) is str and len(nonce)==32 and state in ("fresh","active","closed")
                    and stopped in (0,1) and (state=="active" or stopped==1),"invalid_scope")
            rows=db.execute("SELECT * FROM calls WHERE id NOT IN (SELECT id FROM journal)").fetchall()
            review._fingerprint(root/BACKUP)
            review._no_sidecars(root/BACKUP)
            durable._check_file(root/LOCK)
            with closing(sqlite3.connect((root/BACKUP).as_uri()+"?mode=ro",uri=True,timeout=2)) as backup:
                require(review._legacy_rows(backup)==rows,"historical_backup_mismatch")
            n=db.execute("SELECT COUNT(*) FROM journal").fetchone()[0]
            require(state!="fresh" or n==0,"fresh_scope_not_empty")
            markers=db.execute("SELECT COUNT(*) FROM journal WHERE attempted IS NOT NULL").fetchone()[0]
            result={"schema_version":1,"scope_state":state,"scope_stopped":bool(stopped),"journal_rows":n,"post_markers":markers}
        spent,reserved=db.execute("SELECT COALESCE(SUM(actual),0),COALESCE(SUM(CASE WHEN actual IS NULL THEN reserved ELSE 0 END),0) FROM calls").fetchone()
        db.rollback()
    review._no_sidecars(path)
    require(before==review._fingerprint(path),"source_changed")
    result.update(spent_nano_usd=spent,reserved_nano_usd=reserved,stopped=True)
    return result,nonce


def inspect(root):
    return _inspect(root)[0]


def migrate(root,confirmation):
    require(confirmation==MIGRATE_CONFIRM,"migration_not_confirmed")
    root=private_directory(root)
    require(inspect(root)["schema_version"]==0,"already_migrated")
    path=root/DATABASE
    require(not os.path.lexists(root/BACKUP),"backup_already_exists")
    fd=os.open(root/LOCK,os.O_CREAT|os.O_EXCL|os.O_RDWR|os.O_NOFOLLOW,0o600)
    try:
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        before,rows=review._backup(path,root/BACKUP)
        with open(root/BACKUP,"rb") as f:
            os.fsync(f.fileno())
        dfd=os.open(root,os.O_RDONLY|os.O_DIRECTORY)
        try:
            os.fsync(dfd)
        finally:
            os.close(dfd)
        require(review._fingerprint(path)==before,"source_changed")
        # No constructor that could create a missing source or reset control.
        ledger=object.__new__(Budget)
        ledger.path=path
        def validate(db):
            require(review._legacy_rows(db)==rows,"source_changed")
        durable._migrate(ledger,uuid4().hex,"candidate-labels",history_id=rows[0][0],validate_source=validate)
        result=inspect(root)
        require(result=={"schema_version":1,"scope_state":"fresh","scope_stopped":True,
                         "journal_rows":0,"post_markers":0,"spent_nano_usd":960,"reserved_nano_usd":0,"stopped":True},"migration_check")
        return result
    finally:
        os.close(fd)


@dataclass(frozen=True)
class Permission:
    quote: Quote
    expires_at: datetime


def permission(payloads,*,observed_at,metadata_started_at,confirmation):
    return _permission(payloads,observed_at=observed_at,metadata_started_at=metadata_started_at,
                       confirmation=confirmation,expected_confirmation=TRIAL_CONFIRM,history=960)

def _permission(payloads,*,observed_at,metadata_started_at,confirmation,expected_confirmation,history):
    """Pure gate. Both timestamps and manual checks must be genuine in D.3."""
    require(confirmation==expected_confirmation,"authorization_missing")
    now=datetime.now(timezone.utc)
    for stamp in (observed_at,metadata_started_at):
        require(isinstance(stamp,datetime) and stamp.tzinfo is not None and
                0<=(now-stamp).total_seconds()<60,"stale_evidence")
    report=review.inspect_metadata(payloads)
    checks=dict(report["checks"])
    if history!=960:
        checks["key_usage_matches_historical_ledger_to_nano"]=dollars(report["key"]["usage_usd"])*NANO==history
    allowed={"route_prompt_limit_explicit_sufficient","all_listed_extra_rates_explicit_zero"}
    require(all(v is True or (k in allowed and v is False) for k,v in checks.items()),"metadata_checks")
    require(all(v is True for v in report["d2_checks"].values()),"candidate_changed")
    route=next(row for row in payloads[2]["data"]["endpoints"] if isinstance(row,dict) and row.get("tag")==durable.CANDIDATE.provider_route)
    raw_limit=route.get("max_prompt_tokens")
    require(raw_limit is None or (type(raw_limit) is int and raw_limit>=16000),"explicit_prompt_limit_too_small_or_invalid")
    require(report["catalog_parameter_declarations"]["response_format"] is True,"response_format_missing")
    # Local operational allowance, NOT a proven maximum for additional charges.
    stamp=min(observed_at,metadata_started_at)
    quote=Quote(durable.CANDIDATE.requested_model,"0.03","0.20","0.00072",
                report["key"]["limit_remaining_usd"],"0.10",stamp,True)
    require(bounds(quote,16000,1500)[0]==1500000,"unexpected_reservation")
    return Permission(quote,stamp+timedelta(seconds=60))


class _ProductionLease(durable._Lease):
    @staticmethod
    def _paths(root):
        root=private_directory(root)
        return root,root/DATABASE,root/LOCK

    def __init__(self,root,permit):
        state,nonce=_inspect(root)
        require(type(permit) is Permission and datetime.now(timezone.utc)<permit.expires_at,"permission_required")
        require(state["schema_version"]==1 and state["scope_state"]=="fresh"
                and state["spent_nano_usd"]==960 and state["reserved_nano_usd"]==0,"scope_not_fresh")
        bounds(permit.quote,16000,1500)
        super().__init__(root,nonce,grant=True)


class ProductionDriver(integration.StageDriver):
    """Same stage gate as D.1. Fixed TLS factory by default, fake only in demo."""
    def __init__(self,lease,permit,key,*,factory=verified_connection,pause=sleep):
        super().__init__(lease)
        require(type(permit) is Permission and isinstance(lease,_ProductionLease),"permission_required")
        self.permit,self.key,self.factory,self.pause=permit,key,factory,pause
        self.deadline=min(self.deadline,monotonic()+(permit.expires_at-datetime.now(timezone.utc)).total_seconds())

    def protocol(self,stage,raw,digest):
        require(datetime.now(timezone.utc)<self.permit.expires_at,"permission_expired")
        return StageHTTP(factory=self.factory,key=self.key,deadline=self.deadline,digest=digest,pause=self.pause),self.permit.quote


# D.3 binds fresh authenticated metadata to the same key and explicit owner
# consent in the separate agent_first_query module. This module remains
# migration/inspection/offline only.


def _fixture_payloads():
    payloads=readiness.fixtures()
    row=payloads[2]["data"]["endpoints"][0]
    row["pricing"]=dict(review.OBSERVED_RATES)
    row.pop("max_prompt_tokens")
    return payloads


def _fixture_ledger(root):
    ledger=Budget(root/DATABASE)
    with ledger.transaction() as db:
        db.execute("INSERT INTO calls VALUES (?,?,?,?)",("fixture-history","2026-12-15",10_000_000,960))
        db.execute("UPDATE control SET stopped=1")


async def _demo_flow(root,permit,fault):
    records=integration.records()
    calls=[]
    async def call(tool,args):
        payload=json.dumps(records[len(calls)])
        calls.append(tool)
        return {"tool":tool,"status":"ok","isError":False,"result":{
                "structuredContent":{"result":payload},"content":[{"type":"text","text":payload}]}}
    report=population.new_report()
    wires=[]
    with _ProductionLease(root,permit) as lease:
        class ScriptedDriver(ProductionDriver):
            def protocol(self,stage,raw,digest):
                c,g=durable.accounting.fixture(stage,route=durable.CANDIDATE)
                c["choices"]=[{"index":0,"finish_reason":"stop","message":json.loads(raw)}]
                wire=integration.ScriptedWire(c,g,fault if stage=="groups" else None)
                wires.append(wire)
                self.factory=wire
                return super().protocol(stage,raw,digest)
        driver=ScriptedDriver(lease,permit,"fixture-not-a-key",pause=lambda _:None)
        try:
            await population.flow(call,report,proposal_handler=driver)
        finally:
            driver.close()
    state=inspect(root)
    return {"status":report["status"],"mcp_fixture_calls":len(calls),
            "post_fixture_calls":sum(w.methods.count("POST") for w in wires),
            "get_fixture_calls":sum(w.methods.count("GET") for w in wires),
            "all_connections_closed":all(w.closed==len(w.methods) for w in wires),
            "context_closed":report["context_closed"],"ledger":state}


def demo():
    cases={}
    for fault in ("success","post_timeout","lookup_unavailable"):
        with TemporaryDirectory(prefix="ine-production-gate-") as directory:
            root=Path(directory)
            _fixture_ledger(root)
            migrated=migrate(root,MIGRATE_CONFIRM)
            stamp=datetime.now(timezone.utc)
            permit=permission(_fixture_payloads(),observed_at=stamp,metadata_started_at=stamp,confirmation=TRIAL_CONFIRM)
            result=asyncio.run(_demo_flow(root,permit,fault))
            try:
                _ProductionLease(root,permit).close()
                denied=False
            except BudgetDenied:
                denied=True
            result.update(migrated=migrated,second_grant_denied=denied)
            cases[fault]=result
    checks={k:(r["status"]==("answered" if k=="success" else "abstain") and
               r["post_fixture_calls"]==(6 if k=="success" else 4) and
               r["mcp_fixture_calls"]==(5 if k=="success" else 3) and r["context_closed"]
               and r["all_connections_closed"] and r["second_grant_denied"]
               and r["ledger"]["scope_state"]=="closed" and r["ledger"]["stopped"]
               and r["ledger"]["reserved_nano_usd"]==(0 if k=="success" else 1500000)
               and r["ledger"]["spent_nano_usd"]==(360960 if k=="success" else 180960))
            for k,r in cases.items()}
    return {"version":VERSION,"mode":"offline-production-gate","checks":checks,"cases":cases,
            "matched":sum(checks.values()),"scenarios":len(checks),"real_llm_calls":0,"real_mcp_calls":0,
            "network_calls":0,"real_ledger_used":False,"spending_authorized":False,"live_ready":False,
            "maximum_real_cost_verified":False,"exact_route_verified":False}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version",action="version",version=VERSION)
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--demo",action="store_true")
    group.add_argument("--inspect",action="store_true")
    group.add_argument("--migrate",action="store_true")
    args=parser.parse_args()
    try:
        if args.demo:
            result=demo()
        else:
            if args.migrate:
                require(os.isatty(0),"interactive_confirmation_required")
                print("Migración aditiva del ledger real con copia privada; no permite gastar. Confirma sin procesos concurrentes.")
                state=migrate(PRIVATE,input("Escribe MIGRAR SIN GASTO: "))
            else:
                state=inspect(PRIVATE)
            result={"version":VERSION,"mode":"migration" if args.migrate else "read-only",
                    "status":"migrated_stopped" if args.migrate else "inspected","ledger":state,
                    "real_llm_calls":0,"real_mcp_calls":0,"network_calls":0,"spending_authorized":False,"live_ready":False}
    except (OSError,ValueError,TypeError,KeyError,sqlite3.Error,BudgetDenied,EOFError):
        print(json.dumps({"status":"blocked","spending_authorized":False,"live_ready":False,
                          "reason":"gate_check_failed_do_not_retry_migration"},indent=2))
        return 1
    print(json.dumps(result,indent=2))
    return int(args.demo and result["matched"]!=result["scenarios"])


if __name__=="__main__":
    raise SystemExit(main())
