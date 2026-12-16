"""D.3.3: second independent, private one-shot scope; no public LIVE."""
import argparse
import asyncio
from contextlib import closing
from dataclasses import dataclass
import fcntl
import json
import os
from pathlib import Path
import sqlite3
import sys
from time import monotonic, sleep
from types import SimpleNamespace
from uuid import uuid4

from backend.config import private_directory, read_key
from backend.llm.agent_transport import verified_connection
from backend.llm.openrouter import ProviderError
from backend.security.budget import Budget, BudgetDenied
from experiments import agent_first_query as first
from experiments import agent_production_gate as gate
from experiments import agent_production_rehearsal as review
from experiments import agent_query_diagnostics as diag
from experiments import agent_durable_query as durable
from experiments import agent_metadata_adaptation as adapted
from experiments import agent_wire_integration as integration

VERSION = "0.1.0"
PRIVATE = gate.PRIVATE
HISTORY = 34752
BACKUP = "budget-f4-4d3-second-backup.sqlite"
ARCHIVE = ("journal", "query_policy", "query_scope")
MIGRATE = "PREPARAR SEGUNDO PERMISO SIN GASTO"
CONSENT = "AUTORIZO SEGUNDA CONSULTA 0.01 USD Y METADATOS NULOS NO VERIFICADOS"
require = gate.require


def _rows(db, table):
    return db.execute(f"SELECT * FROM {table} ORDER BY id").fetchall()


def _v1(db):
    durable._integrity(db)
    require(db.execute("PRAGMA user_version").fetchone()==(1,), "wrong_version")
    require(db.execute("PRAGMA journal_mode").fetchone()==("delete",), "wrong_journal_mode")
    require(_rows(db,"control")==[(1,1)],"global_stop")
    require(db.execute("SELECT name FROM sqlite_master WHERE name NOT LIKE 'sqlite_%' ORDER BY name").fetchall()
            ==[(x,) for x in ("calls","control",*ARCHIVE)],"schema_objects")
    calls=_rows(db,"calls")
    require(len(calls)==2 and sorted((r[2],r[3]) for r in calls)==[(1500000,33792),(10000000,960)],
            "unexpected_history")
    require(db.execute("SELECT state,stopped,route_kind FROM query_scope").fetchall()
            ==[("closed",1,"candidate-labels")],"prior_scope_not_closed")
    require(db.execute("SELECT j.stage,j.state,c.actual FROM journal j JOIN calls c USING(id)").fetchall()
            ==[("interpret","settled_stopped",33792)],"prior_journal")
    return {t:_rows(db,t) for t in ("calls","control",*ARCHIVE)}


def prior(root):
    state,row,_=diag.snapshot(root)
    require(state["spent_nano_usd"]==HISTORY and row["actual"]==33792 and row["reserved"]==1500000,
            "unexpected_prior_cost")
    return state


def _read(path):
    return sqlite3.connect(path.as_uri()+"?mode=ro",uri=True,timeout=2)


def _inspect(root):
    root=private_directory(root)
    p=root/gate.DATABASE
    b=root/BACKUP
    before=review._fingerprint(p)
    review._no_sidecars(p)
    with closing(_read(p)) as db:
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        if db.execute("PRAGMA user_version").fetchone()==(1,):
            return prior(root),None
        require(db.execute("PRAGMA user_version").fetchone()==(2,), "wrong_version")
        durable._integrity(db)
        require(db.execute("PRAGMA journal_mode").fetchone()==("delete",),"wrong_journal_mode")
        require(_rows(db,"control")==[(1,1)],"global_stop")
        expected=sorted(("calls","control",*ARCHIVE,*(t+"_first" for t in ARCHIVE)))
        require(db.execute("SELECT name FROM sqlite_master WHERE name NOT LIKE 'sqlite_%' ORDER BY name").fetchall()
                ==[(x,) for x in expected],"schema_objects")
        backup_before=review._fingerprint(b)
        review._no_sidecars(b)
        with closing(_read(b)) as backup:
            history=_v1(backup)
        require(backup_before==review._fingerprint(b),"backup_changed")
        require(all(_rows(db,t+"_first")==history[t] for t in ARCHIVE),"archive_changed")
        old=db.execute("SELECT * FROM calls WHERE id NOT IN (SELECT id FROM journal) ORDER BY id").fetchall()
        require(old==history["calls"],"history_changed")
        original=root/gate.BACKUP
        review._fingerprint(original)
        review._no_sidecars(original)
        with closing(_read(original)) as legacy:
            require(review._legacy_rows(legacy)==[r for r in old if r[3]==960],"legacy_backup_mismatch")
        scope=db.execute("SELECT nonce,state,stopped,route_kind FROM query_scope WHERE id=1").fetchone()
        require(scope is not None,"scope_missing")
        nonce,state,stopped,kind=scope
        require(type(nonce) is str and len(nonce)==32 and kind=="candidate-labels" and
                state in ("fresh","active","closed") and stopped in (0,1) and
                (state=="active" or stopped==1),"scope_invalid")
        n=db.execute("SELECT COUNT(*) FROM journal").fetchone()[0]
        markers=db.execute("SELECT COUNT(*) FROM journal WHERE attempted IS NOT NULL").fetchone()[0]
        require(n<=6 and (state!="fresh" or n==0) and
                db.execute("SELECT COUNT(*) FROM journal JOIN calls USING(id)").fetchone()==(n,),"journal_invalid")
        spent,reserved=db.execute("SELECT COALESCE(SUM(actual),0),COALESCE(SUM(CASE WHEN actual IS NULL THEN reserved ELSE 0 END),0) FROM calls").fetchone()
        db.rollback()
    durable._check_file(root/gate.LOCK)
    review._no_sidecars(p)
    require(before==review._fingerprint(p),"source_changed")
    return dict(schema_version=2,scope_state=state,scope_stopped=bool(stopped),journal_rows=n,
                post_markers=markers,spent_nano_usd=spent,reserved_nano_usd=reserved,stopped=True),nonce


def inspect(root):
    return _inspect(root)[0]


def migrate(root,confirmation):
    require(confirmation==MIGRATE,"confirmation_missing")
    root=private_directory(root)
    p=root/gate.DATABASE
    b=root/BACKUP
    durable._check_file(root/gate.LOCK)
    fd=os.open(root/gate.LOCK,os.O_RDWR|os.O_NOFOLLOW|os.O_NONBLOCK)
    try:
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        prior(root)
        before=review._fingerprint(p)
        out=os.open(b,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
        os.close(out)
        with closing(_read(p)) as src:
            src.execute("BEGIN")
            rows=_v1(src)
            deadline=monotonic()+10
            def progress(status,remaining,total):
                require(monotonic()<deadline and 0<=total<=review.MAX_LEDGER_BYTES//512,"backup_deadline")
            with closing(sqlite3.connect(b,timeout=2)) as dst:
                src.backup(dst,pages=32,progress=progress,sleep=.05)
            src.rollback()
        with closing(_read(b)) as saved:
            require(_v1(saved)==rows,"backup_mismatch")
        with open(b,"rb") as stream:
            os.fsync(stream.fileno())
        dfd=os.open(root,os.O_RDONLY|os.O_DIRECTORY)
        try:
            os.fsync(dfd)
        finally:
            os.close(dfd)
        require(before==review._fingerprint(p),"source_changed")
        ledger=object.__new__(Budget)
        ledger.path=p
        with ledger.transaction() as db:
            require(_v1(db)==rows,"source_changed")
            schema=db.execute("SELECT sql FROM sqlite_master WHERE name='query_scope'").fetchone()[0]
            for t in ARCHIVE:
                db.execute(f"ALTER TABLE {t} RENAME TO {t}_first")
            durable.accounting.initialize_journal(db)
            db.execute(schema)
            db.execute("INSERT INTO query_scope VALUES (1,?,'fresh',1,NULL,NULL,NULL,'candidate-labels')",(uuid4().hex,))
            db.execute("PRAGMA user_version=2")
            require(_rows(db,"calls")==rows["calls"] and all(_rows(db,t+"_first")==rows[t] for t in ARCHIVE),"archive_mismatch")
            durable._integrity(db)
        return inspect(root)
    finally:
        os.close(fd)


@dataclass(frozen=True)
class SecondPermission(gate.Permission):
    pass

def permission(payloads, observed, started, confirmation):
    require(confirmation==CONSENT,"authorization_missing")
    p=gate._permission(payloads,observed_at=observed,metadata_started_at=started,
                       confirmation=confirmation,expected_confirmation=CONSENT,history=HISTORY)
    return SecondPermission(p.quote,p.expires_at)


class SecondLease(adapted.AdaptedLease):
    schema_version=2
    _paths=staticmethod(gate._ProductionLease._paths)

    def __init__(self,root,permit=None):
        state,nonce=_inspect(root)
        require(state["schema_version"]==2,"migration_required")
        grant=permit is not None
        if grant:
            require(type(permit) is SecondPermission and first.utc()<permit.expires_at and
                    state["scope_state"]=="fresh" and state["spent_nano_usd"]==HISTORY and
                    state["reserved_nano_usd"]==0,"scope_not_fresh")
        else:
            require(state["scope_state"] in ("closed","active"),"no_consumed_scope")
        super().__init__(root,nonce,grant=grant,accept_residual=grant)

    def record_completion(self,rid,completion,**kwargs):
        # A previous generation must never be treated as this scope's result.
        with self.mutex:
            self._owned()
            with self.budget.transaction() as db:
                gen=completion.get("id") if type(completion) is dict else None
                if type(gen) is str:
                    require(not db.execute("SELECT 1 FROM journal_first WHERE gen=?",(gen,)).fetchone(),
                            "historical_generation_replayed")
            return super().record_completion(rid,completion,**kwargs)


class SecondDriver(integration.StageDriver):
    route=adapted.ROUTE
    def __init__(self,lease,permit,key,*,factory=verified_connection,pause=sleep):
        super().__init__(lease)
        require(isinstance(lease,SecondLease) and type(permit) is SecondPermission,"permission_required")
        self.permit,self.key,self.factory,self.pause=permit,key,factory,pause
        self.deadline=min(self.deadline,monotonic()+(permit.expires_at-first.utc()).total_seconds())

    def protocol(self,stage,raw,digest):
        require(first.utc()<self.permit.expires_at,"permission_expired")
        return adapted.AdaptedHTTP(factory=self.factory,key=self.key,deadline=self.deadline,
                                   digest=digest,pause=self.pause),self.permit.quote


def execute():
    root=PRIVATE
    state=inspect(root)
    require(state["schema_version"]==2 and state["scope_state"]=="fresh" and
            state["spent_nano_usd"]==HISTORY and state["reserved_nano_usd"]==0,"scope_not_fresh")
    require(sys.stdin.isatty() and sys.stdout.isatty(),"interactive_terminal_required")
    args=SimpleNamespace(uv=Path("/opt/mcp-ine/bin/uv"),mcp_dir=Path("/opt/mcp-ine/ine-mcp"),
                         results_dir=root/"f4-4d3-second",timeout=15)
    args.results_dir.mkdir(mode=0o700,exist_ok=True)
    private_directory(args.results_dir)
    require(not os.path.lexists(args.results_dir/"f4-4d3-results.json"),"report_exists")
    print("SEGUNDA consulta fija:", first.population.QUESTION)
    print("Máximo local 0,01 USD, reserva 0,0015 por etapa; hasta 6 POST y 5 MCP. No máximo de factura garantizado.")
    print("Comprueba AHORA workspace, saldo >=0,10 USD, clave dedicada <=2 USD sin renovación, sin BYOK,"
          " sin autorrecarga, plugins/presets de pago ni actividad concurrente.")
    print("Aceptas null/ausencias acotadas como advertencias, NO como cero verificado; ruta exacta,"
          " límite preventivo de entrada y tarifas adicionales no garantizados. No repetir POST.")
    observed=first.utc()
    answer=input("Escribe "+CONSENT+": ")
    require(answer==CONSENT and 0<=(first.utc()-observed).total_seconds()<60,"authorization_missing")
    key=read_key(root/"openrouter.key")
    payloads,started=first.metadata(key)
    permit=permission(payloads,observed,started,answer)
    result=asyncio.run(first._run(root,permit,key,args=args,driver_factory=SecondDriver,
                                 lease_factory=SecondLease,inspect=inspect,history=HISTORY))
    result.update(mode="private-integrated-second-query",metadata_residual_accepted=True)
    try:
        result["report_saved"]=str(first._save_report(args.results_dir,result))
    except (OSError,ValueError,TypeError):
        result["report_save_failed"]=True
    return result


def recover():
    return first._recover(PRIVATE,lookup=lambda identifier:first._lookup(read_key(PRIVATE/"openrouter.key"),identifier),
                          lease_factory=SecondLease)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version",action="version",version=VERSION)
    group=parser.add_mutually_exclusive_group(required=True)
    for name in ("inspect","migrate","execute","recover"):
        group.add_argument("--"+name,action="store_true")
    args=parser.parse_args()
    try:
        if args.execute:
            result=execute()
        elif args.recover:
            result=recover()
        else:
            if args.migrate:
                require(sys.stdin.isatty(),"interactive_required")
                print("Conserva el primer diario cerrado y crea el segundo scope detenido. No autoriza gasto.")
                state=migrate(PRIVATE,input("Escribe "+MIGRATE+": "))
            else:
                state=inspect(PRIVATE)
            result=dict(status="migrated_stopped" if args.migrate else "inspected",ledger=state,
                        network_calls=0,spending_authorized=False,live_ready=False)
    except (OSError,ValueError,TypeError,KeyError,sqlite3.Error,BudgetDenied,ProviderError,EOFError,KeyboardInterrupt):
        print(json.dumps(dict(status="blocked_or_interrupted",next="inspect_ledger_do_not_repeat_execute",
                              spending_authorized=False,live_ready=False),indent=2))
        return 1
    print(json.dumps(dict(version=VERSION,**{k:v for k,v in result.items() if k!="version"}),indent=2))
    return int(result["status"] not in ("answered","inspected","migrated_stopped","nothing_pending","settled_stopped"))


if __name__=="__main__":
    raise SystemExit(main())
