"""F4.4D.3.12: sixth private one-shot scope, bounded exact metadata sync.

No automatic execution, retry, release of historical hold or public LIVE.
"""
import argparse
import asyncio
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime, timedelta
from fractions import Fraction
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
from backend.llm.agent_transport import verified_connection, generation_id, wall_deadline, MAX_TIMEOUT
from backend.llm.openrouter import get_json, ProviderError
from backend.security.budget import Budget, BudgetDenied, DAILY, TOTAL
from backend.security.pricing import dollars, NANO
from experiments import agent_fourth_query as fourth
from experiments import agent_fifth_query as fifth
from experiments import agent_metadata_sync as sync
from experiments import agent_first_query as first
from experiments import agent_production_gate as gate
from experiments import agent_production_rehearsal as review
from experiments import agent_durable_query as durable
from experiments import agent_metadata_adaptation as adapted
from experiments import agent_wire_integration as integration
from experiments import agent_timing_rehearsal as timing

VERSION="0.1.0"
PRIVATE=gate.PRIVATE
HISTORY=216480
HOLD=1500000
BACKUP="budget-f4-4d3-sixth-backup.sqlite"
MIGRATE="PREPARAR SEXTO PERMISO SIN GASTO"
CONSENT="AUTORIZO SEXTA CONSULTA 0.01 USD 180 S Y SINCRONIZACION ECONOMICA"
ARCHIVE=fourth.ARCHIVE
SUFFIXES=(*fifth.SUFFIXES,"fifth")
require=gate.require
_rows=fourth._rows
_read=fourth._read
# Keep all historical calls immutable, not merely the pending one. Prevent
# generic Budget.reconcile from treating an archived reservation as ordinary.
TRIGGERS={
    "history_calls_update":"""CREATE TRIGGER history_calls_update BEFORE UPDATE ON calls WHEN OLD.id NOT IN (SELECT id FROM journal) BEGIN SELECT RAISE(ABORT,'historical call immutable'); END""",
    "history_calls_delete":"""CREATE TRIGGER history_calls_delete BEFORE DELETE ON calls WHEN OLD.id NOT IN (SELECT id FROM journal) BEGIN SELECT RAISE(ABORT,'historical call immutable'); END"""
}
# Protect copied archives from ordinary UPDATE/DELETE/INSERT.
for suffix in SUFFIXES:
    for t in ARCHIVE:
        table=t+"_"+suffix
        for action in ("UPDATE","DELETE","INSERT"):
            name=table+"_"+action.lower()+"_immutable"
            TRIGGERS[name]=f"CREATE TRIGGER {name} BEFORE {action} ON {table} BEGIN SELECT RAISE(ABORT,'historical archive immutable'); END"


def tables(suffixes):
    return sorted(("calls","control",*ARCHIVE,*(t+"_"+s for s in suffixes for t in ARCHIVE)))


def _v5(db,root):
    durable._integrity(db)
    require(db.execute("PRAGMA user_version").fetchone()==(5,) and
            db.execute("PRAGMA journal_mode").fetchone()==("delete",),"wrong_version_or_mode")
    require(_rows(db,"control")==[(1,1)],"global_stop")
    ts=tables(fifth.SUFFIXES)
    expected=sorted([("table",x) for x in ts]+[("trigger",x) for x in fifth.TRIGGERS],key=lambda x:x[1])
    require(db.execute("SELECT type,name FROM sqlite_master WHERE name NOT LIKE 'sqlite_%' ORDER BY name").fetchall()==expected,"schema_objects")
    require(dict(db.execute("SELECT name,sql FROM sqlite_master WHERE type='trigger'"))==fifth.TRIGGERS,"archive_guards_changed")
    b=root/fifth.BACKUP
    before=review._fingerprint(b)
    review._no_sidecars(b)
    with closing(_read(b)) as backup:
        h=fifth._v4(backup,root)
    require(before==review._fingerprint(b),"backup_changed")
    require(all(_rows(db,t+"_"+s)==(h[t] if s=="fourth" else h[t+"_"+s])
                for s in fifth.SUFFIXES for t in ARCHIVE),"earlier_archive_changed")
    require(db.execute("SELECT * FROM calls WHERE id NOT IN (SELECT id FROM journal) ORDER BY id").fetchall()==h["calls"],"earlier_history_changed")
    require(db.execute("SELECT state,stopped,closed_reason,route_kind FROM query_scope").fetchall()
            ==[("closed",1,"finished","candidate-labels")],"prior_scope_not_closed")
    rows=db.execute("""SELECT j.stage,j.state,c.actual,c.reserved,j.gen,j.cost_fraction,j.identity_ok,j.semantic_ok,
            j.reported_prompt,j.reported_completion,j.accounted_prompt,j.accounted_completion,
            j.attempted,j.completion_at,j.settled_at,j.issues
            FROM journal j JOIN calls c USING(id)""").fetchall()
    require(len(rows)==1 and len(_rows(db,"journal"))==1 and len(_rows(db,"calls"))==9,"prior_journal")
    r=rows[0]
    require(r[:4]==("interpret","settled",28872,HOLD) and r[6:12]==(1,1,531,112,531,112)
            and all(x is not None for x in r[12:15]) and Fraction(r[5])*NANO==28872,"prior_anchor_mismatch")
    generation_id(r[4])
    issues=json.loads(r[15])
    require(type(issues) is list and all(type(x) is str and x.startswith("warning:") for x in issues),"prior_issues")
    require(not db.execute("SELECT 1 FROM journal WHERE gen IN ("+" UNION ".join("SELECT gen FROM journal_"+s for s in fifth.SUFFIXES)+")").fetchone(),"historical_generation_replayed")
    return {t:_rows(db,t) for t in ts}


def _prior(root):
    state=fifth.inspect(root)
    require(state==dict(schema_version=5,scope_state="closed",scope_stopped=True,journal_rows=1,
                        post_markers=1,spent_nano_usd=HISTORY,reserved_nano_usd=HOLD,
                        historical_hold_nano_usd=HOLD,query_reserved_nano_usd=0,stopped=True),"unexpected_prior_state")
    path=root/gate.DATABASE
    before=review._fingerprint(path)
    with closing(_read(path)) as db:
        _v5(db,root)
    require(before==review._fingerprint(path),"source_changed")
    return state


def _inspect(root):
    root=private_directory(root)
    p=root/gate.DATABASE
    before=review._fingerprint(p)
    review._no_sidecars(p)
    with closing(_read(p)) as db:
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        if db.execute("PRAGMA user_version").fetchone()==(5,):
            return _prior(root),None
        require(db.execute("PRAGMA user_version").fetchone()==(6,) and db.execute("PRAGMA journal_mode").fetchone()==("delete",),"wrong_version_or_mode")
        durable._integrity(db)
        require(_rows(db,"control")==[(1,1)],"global_stop")
        expected=sorted([("table",x) for x in tables(SUFFIXES)]+[("trigger",x) for x in TRIGGERS],key=lambda x:x[1])
        require(db.execute("SELECT type,name FROM sqlite_master WHERE name NOT LIKE 'sqlite_%' ORDER BY name").fetchall()==expected,"schema_objects")
        require(dict(db.execute("SELECT name,sql FROM sqlite_master WHERE type='trigger'"))==TRIGGERS,"archive_guards_changed")
        b=root/BACKUP
        fp=review._fingerprint(b)
        review._no_sidecars(b)
        with closing(_read(b)) as backup:
            h=_v5(backup,root)
        require(fp==review._fingerprint(b),"backup_changed")
        require(all(_rows(db,t+"_"+s)==(h[t] if s=="fifth" else h[t+"_"+s])
                    for s in SUFFIXES for t in ARCHIVE),"archive_changed")
        require(db.execute("SELECT * FROM calls WHERE id NOT IN (SELECT id FROM journal) ORDER BY id").fetchall()==h["calls"],"history_changed")
        scope=db.execute("SELECT nonce,state,stopped,route_kind FROM query_scope WHERE id=1").fetchone()
        require(scope is not None,"scope_missing")
        nonce,state,stopped,kind=scope
        require(type(nonce) is str and len(nonce)==32 and kind=="candidate-labels" and
                state in ("fresh","active","closed") and stopped in (0,1) and (state=="active" or stopped==1),"scope_invalid")
        n,markers=db.execute("SELECT COUNT(*),COUNT(attempted) FROM journal").fetchone()
        require(n<=6 and (state!="fresh" or n==0) and
                db.execute("SELECT COUNT(*) FROM journal JOIN calls USING(id)").fetchone()==(n,),"journal_invalid")
        require(not db.execute("SELECT 1 FROM journal WHERE gen IN ("+" UNION ".join("SELECT gen FROM journal_"+s for s in SUFFIXES)+")").fetchone(),"historical_generation_replayed")
        spent,reserved=db.execute("SELECT COALESCE(SUM(actual),0),COALESCE(SUM(CASE WHEN actual IS NULL THEN reserved ELSE 0 END),0) FROM calls").fetchone()
        require(reserved>=HOLD,"history_hold_lost")
        db.rollback()
    durable._check_file(root/gate.LOCK)
    review._no_sidecars(p)
    require(before==review._fingerprint(p),"source_changed")
    return dict(schema_version=6,scope_state=state,scope_stopped=bool(stopped),journal_rows=n,
                post_markers=markers,spent_nano_usd=spent,reserved_nano_usd=reserved,
                historical_hold_nano_usd=HOLD,query_reserved_nano_usd=reserved-HOLD,stopped=True),nonce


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
        _prior(root)
        before=review._fingerprint(p)
        out=os.open(b,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
        os.close(out)
        with closing(_read(p)) as src:
            src.execute("BEGIN")
            rows=_v5(src,root)
            deadline=monotonic()+10
            def progress(status,remaining,total):
                require(monotonic()<deadline and 0<=total<=review.MAX_LEDGER_BYTES//512,"backup_deadline")
            with closing(sqlite3.connect(b,timeout=2)) as dst:
                src.backup(dst,pages=32,progress=progress,sleep=.05)
            src.rollback()
        with closing(_read(b)) as saved:
            require(_v5(saved,root)==rows,"backup_mismatch")
        with open(b,"rb") as stream:
            os.fsync(stream.fileno())
        dfd=os.open(root,os.O_RDONLY|os.O_DIRECTORY)
        try: os.fsync(dfd)
        finally: os.close(dfd)
        require(before==review._fingerprint(p),"source_changed")
        ledger=object.__new__(Budget)
        ledger.path=p
        with ledger.transaction() as db:
            require(_v5(db,root)==rows,"source_changed")
            schema=db.execute("SELECT sql FROM sqlite_master WHERE name='query_scope'").fetchone()[0]
            for name in ("history_calls_update","history_calls_delete"):
                db.execute("DROP TRIGGER "+name)
            for t in ARCHIVE:
                db.execute(f"ALTER TABLE {t} RENAME TO {t}_fifth")
            durable.accounting.initialize_journal(db)
            db.execute(schema)
            db.execute("INSERT INTO query_scope VALUES (1,?,'fresh',1,NULL,NULL,NULL,'candidate-labels')",(uuid4().hex,))
            for name,sql in TRIGGERS.items():
                if name not in fifth.TRIGGERS or name.startswith("history_calls_"):
                    db.execute(sql)
            db.execute("PRAGMA user_version=6")
            require(_rows(db,"calls")==rows["calls"] and all(_rows(db,t+"_"+s)==(rows[t] if s=="fifth" else rows[t+"_"+s])
                for s in SUFFIXES for t in ARCHIVE),"archive_mismatch")
            durable._integrity(db)
        return inspect(root)
    finally:
        os.close(fd)


@dataclass(frozen=True)
class SixthPermission:
    observed_at: datetime
    expires_at: datetime
    deadline: float


def permission(observed,started_mono,confirmation):
    require(confirmation==CONSENT and 0<=(first.utc()-observed).total_seconds()<60 and
            0<=monotonic()-started_mono<60,"authorization_missing")
    return SixthPermission(observed,observed+timedelta(seconds=timing.AUTH_SECONDS),started_mono+timing.AUTH_SECONDS)


def time_left(permit):
    return min(permit.deadline-monotonic(),(permit.expires_at-first.utc()).total_seconds())


class SixthLease(adapted.AdaptedLease):
    schema_version=6
    scope_seconds=timing.SCOPE_SECONDS
    _paths=staticmethod(gate._ProductionLease._paths)
    def __init__(self,root,permit=None):
        state,nonce=_inspect(root)
        require(state["schema_version"]==6,"migration_required")
        grant=permit is not None
        if grant:
            require(type(permit) is SixthPermission and time_left(permit)>0 and state["scope_state"]=="fresh"
                    and state["spent_nano_usd"]==HISTORY and state["reserved_nano_usd"]==HOLD,"scope_not_fresh")
        else:
            require(state["scope_state"] in ("closed","active"),"no_consumed_scope")
        self.permit,self.stage_deadline,self.stage_quote_at=permit,None,None
        super().__init__(root,nonce,grant=grant,accept_residual=grant)
    def _accounting_engine(self,budget):
        return fifth.FifthAccounting(budget,self.permit)
    def checkpoint(self,stage):
        with self.mutex:
            self._owned()
            with self.budget.transaction() as db:
                require(self.active and not self.engine._stopped(db),"scope_stopped")
                rows=db.execute("SELECT j.stage,j.state,c.actual FROM journal j JOIN calls c USING(id) ORDER BY j.created,j.id").fetchall()
                require(len(rows)<len(durable.accounting.STAGES) and stage==durable.accounting.STAGES[len(rows)]
                        and all(r[0]==durable.accounting.STAGES[i] and r[1]=="settled" and type(r[2]) is int and r[2]>=0
                                for i,r in enumerate(rows)),"checkpoint_not_settled")
                expected=HISTORY+sum(r[2] for r in rows)
                require(db.execute("SELECT COALESCE(SUM(actual),0) FROM calls").fetchone()==(expected,),"checkpoint_mismatch")
                return expected,expected-rows[-1][2] if rows else expected
    def dispatch(self,rid,body,send):
        with self.mutex:
            self._owned()
            def check():
                require(self.stage_deadline is not None and self.stage_quote_at is not None and
                        min(time_left(self.permit),self.stage_deadline-monotonic(),
                            60-(first.utc()-self.stage_quote_at).total_seconds()) >=timing.ADMISSION_SECONDS,"insufficient_dispatch_window")
            check()
            def checked(raw):
                check()
                return send(raw)
            return super().dispatch(rid,body,checked)
    def record_completion(self,rid,completion,**kwargs):
        with self.mutex:
            self._owned()
            gen=completion.get("id") if type(completion) is dict else None
            if type(gen) is str:
                with self.budget.transaction() as db:
                    require(not db.execute(" UNION ALL ".join("SELECT 1 FROM journal_"+s+" WHERE gen=?" for s in SUFFIXES),(gen,)*len(SUFFIXES)).fetchone(),"historical_generation_replayed")
            return super().record_completion(rid,completion,**kwargs)


def refresh(key,permit):
    started=first.utc()
    mono=monotonic()
    payloads=[]
    for resource,kwargs in (("key",{}),("models",{}),("endpoints",{"model_id":durable.CANDIDATE.requested_model})):
        left=min(MAX_TIMEOUT,time_left(permit)-timing.ADMISSION_SECONDS,60-(monotonic()-mono)-timing.ADMISSION_SECONDS)
        require(left>0,"insufficient_refresh_window")
        with wall_deadline(left):
            payloads.append(get_json(resource,key,connection_factory=verified_connection,**kwargs))
    return payloads,started,mono


class SixthDriver(fourth.FourthDriver):
    def __init__(self,lease,permit,key,*,factory=verified_connection,pause=sleep):
        integration.StageDriver.__init__(self,lease)
        require(isinstance(lease,SixthLease) and type(permit) is SixthPermission,"permission_required")
        self.permit,self.key,self.factory,self.pause=permit,key,factory,pause
        self.deadline=monotonic()+time_left(permit)
        self.refresh_trace=[]
    def protocol(self,stage,raw,digest):
        trace={"stage":stage,"status":"refresh_started"}
        self.refresh_trace.append(trace)
        try:
            expected,previous=self.lease.checkpoint(stage)
            payloads,started,mono=refresh(self.key,self.permit)
        except (BudgetDenied,ProviderError,OSError,ValueError,TypeError):
            trace["status"]="refresh_failed"
            raise BudgetDenied("refresh_failed") from None
        trace.update(status="metadata_received",metadata_get_count=3,
                     expected_usage_nano_usd=expected,previous_checkpoint_nano_usd=previous)
        exact=[]
        try:
            def key_get(timeout):
                # Same key; no new model/catalog sample, no evidence renewal.
                left=min(timeout,time_left(self.permit)-timing.ADMISSION_SECONDS,
                         60-(first.utc()-started).total_seconds()-timing.ADMISSION_SECONDS)
                require(left>0,"insufficient_refresh_window")
                with wall_deadline(left):
                    return get_json("key",self.key,connection_factory=verified_connection)
            deadline=min(self.permit.deadline,monotonic()+time_left(self.permit),
                         monotonic()+60-(first.utc()-started).total_seconds())
            outcome=sync.synchronize(payloads,expected,previous,evidence_start=mono,
                authorization_deadline=deadline,clock=monotonic,pause=self.pause,key_get=key_get,
                on_exact=exact.append)
            trace["sync"]=outcome
            trace["metadata_get_count"]+=outcome["key_retry_count"]
            trace["status"]=outcome["status"]
            require(outcome["ready"] and len(exact)==1,"metadata_not_synchronized")
            require(self.lease.checkpoint(stage)==(expected,previous),"checkpoint_changed")
            # Full existing gate, using the original timestamp and exact current
            # confirmed total, never an intermediate or observed usage value.
            p=gate._permission(exact[0],observed_at=started,metadata_started_at=started,
                               confirmation=CONSENT,expected_confirmation=CONSENT,history=expected)
            require(dollars(p.quote.key_remaining_usd)*NANO>=durable.accounting.QUERY_CAP+HOLD,"key_headroom")
        except (BudgetDenied,ProviderError,OSError,ValueError,TypeError,KeyError):
            if trace["status"]=="synchronized_exact": trace["status"]="final_metadata_gate_denied"
            raise BudgetDenied("metadata_denied") from None
        left=min(time_left(self.permit),60-(monotonic()-mono),60-(first.utc()-started).total_seconds())
        trace["remaining_at_admission_s"]=round(left,3)
        if left<timing.ADMISSION_SECONDS:
            trace["status"]="insufficient_dispatch_window"
            raise BudgetDenied("insufficient_dispatch_window")
        deadline=monotonic()+left
        self.lease.stage_deadline=deadline
        self.lease.stage_quote_at=started
        trace["status"]="admitted_for_reservation"
        return adapted.AdaptedHTTP(factory=self.factory,key=self.key,deadline=deadline,digest=digest,pause=self.pause),p.quote


def execute():
    root=PRIVATE
    state=inspect(root)
    require(state["schema_version"]==6 and state["scope_state"]=="fresh" and
            state["spent_nano_usd"]==HISTORY and state["reserved_nano_usd"]==HOLD,"scope_not_fresh")
    require(sys.stdin.isatty() and sys.stdout.isatty(),"interactive_terminal_required")
    args=SimpleNamespace(uv=Path("/opt/mcp-ine/bin/uv"),mcp_dir=Path("/opt/mcp-ine/ine-mcp"),
                         results_dir=root/"f4-4d3-sixth",timeout=15)
    args.results_dir.mkdir(mode=0o700,exist_ok=True)
    private_directory(args.results_dir)
    require(not os.path.lexists(args.results_dir/"f4-4d3-results.json"),"report_exists")
    print("SEXTA consulta fija delegated-v1:",first.population.QUESTION)
    print("180 s desde comprobación manual, evidencia renovada por etapa y hasta 3 GET adicionales si consumo atrasado coincide con checkpoint anterior. Reserva histórica incierta 0,0015 USD.")
    print("Máximo local 0,01 USD NUEVA consulta; 0,0015 por etapa; hasta 6 POST y 5 MCP. No máximo de factura garantizado.")
    print("Comprueba AHORA workspace, saldo >=0,10 USD, clave dedicada <=2 USD sin renovación, sin BYOK,"
          " autorrecarga, prestaciones de pago ni concurrencia. Mantén condiciones durante 180 s.")
    print("Aceptas null/ausencias acotadas NO como cero, reserva anterior sin atribución, ruta exacta,"
          " límite preventivo de entrada y tarifas adicionales no garantizados. No repetir POST.")
    observed=first.utc()
    mono=monotonic()
    permit=permission(observed,mono,input("Escribe "+CONSENT+": "))
    key=read_key(root/"openrouter.key")
    trace=[]
    def driver(lease,permit,key):
        d=SixthDriver(lease,permit,key)
        trace.append(d)
        return d
    result=asyncio.run(first._run(root,permit,key,args=args,driver_factory=driver,lease_factory=SixthLease,
                                inspect=inspect,history=HISTORY,historical_reserved=HOLD,query_timeout=time_left(permit)))
    if result["status"]=="answered" and time_left(permit)<=0:
        result.update(status="abstain",reason="authorization_expired",response=None,evidence=None)
    result.update(mode="private-integrated-sixth-query",metadata_residual_accepted=True,prompt_profile=fourth.PROFILE,
                  historical_hold_nano_usd=HOLD,stage_refresh_trace=trace[0].refresh_trace if trace else [])
    try: result["report_saved"]=str(first._save_report(args.results_dir,result))
    except (OSError,ValueError,TypeError): result["report_save_failed"]=True
    return result


def recover():
    return first._recover(PRIVATE,lookup=lambda identifier:first._lookup(read_key(PRIVATE/"openrouter.key"),identifier),
                          lease_factory=SixthLease)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version",action="version",version=VERSION)
    g=parser.add_mutually_exclusive_group(required=True)
    for n in ("inspect","migrate","execute","recover"): g.add_argument("--"+n,action="store_true")
    args=parser.parse_args()
    try:
        if args.execute: result=execute()
        elif args.recover: result=recover()
        else:
            if args.migrate:
                require(sys.stdin.isatty(),"interactive_required")
                print("Conserva cinco diarios y la reserva incierta; no autoriza gasto.")
                state=migrate(PRIVATE,input("Escribe "+MIGRATE+": "))
            else: state=inspect(PRIVATE)
            result=dict(status="migrated_stopped" if args.migrate else "inspected",ledger=state,
                        network_calls=0,spending_authorized=False,live_ready=False)
    except (OSError,ValueError,TypeError,KeyError,sqlite3.Error,BudgetDenied,ProviderError,EOFError,KeyboardInterrupt,ZeroDivisionError):
        print(json.dumps(dict(status="blocked_or_interrupted",next="inspect_ledger_do_not_repeat_execute",
                              spending_authorized=False,live_ready=False),indent=2))
        return 1
    print(json.dumps(dict(version=VERSION,**{k:v for k,v in result.items() if k!="version"}),indent=2))
    return int(result["status"] not in ("answered","inspected","migrated_stopped","nothing_pending","settled_stopped"))


if __name__=="__main__":
    raise SystemExit(main())
