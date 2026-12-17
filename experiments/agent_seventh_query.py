"""F4.4D.3.14: seventh private one-shot scope, deferred aggregate usage.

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
from backend.llm.openrouter import get_json, key_summary, ProviderError
from backend.security.budget import Budget, BudgetDenied, DAILY, TOTAL
from backend.security.pricing import dollars, NANO
from experiments import agent_fourth_query as fourth
from experiments import agent_fifth_query as fifth
from experiments import agent_sixth_query as sixth
from experiments import agent_deferred_economics as deferred
from backend.security.preflight import Quote, bounds
from backend.agent.contracts import STAGES
import re
from experiments import agent_first_query as first
from experiments import agent_production_gate as gate
from experiments import agent_production_rehearsal as review
from experiments import agent_durable_query as durable
from experiments import agent_metadata_adaptation as adapted
from experiments import agent_wire_integration as integration
from experiments import agent_timing_rehearsal as timing

VERSION="0.1.0"
PRIVATE=gate.PRIVATE
HISTORY=241608
HOLD=1500000
BACKUP="budget-f4-4d3-seventh-backup.sqlite"
MIGRATE="PREPARAR SEPTIMO PERMISO SIN GASTO"
CONSENT="AUTORIZO SEPTIMA CONSULTA 0.01 USD 180 S Y CONTADOR DIFERIDO"
ARCHIVE=fourth.ARCHIVE
SUFFIXES=(*sixth.SUFFIXES,"sixth")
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


OBS_TABLE="aggregate_observation"
OBS_SCHEMA="""CREATE TABLE aggregate_observation (
    stage TEXT PRIMARY KEY, observed INTEGER NOT NULL, expected INTEGER NOT NULL,
    lag INTEGER NOT NULL, effective_remaining INTEGER NOT NULL,
    request_hash TEXT NOT NULL, quote_time TEXT NOT NULL)"""
for action in ("UPDATE","DELETE"):
    name=OBS_TABLE+"_"+action.lower()+"_immutable"
    TRIGGERS[name]=f"CREATE TRIGGER {name} BEFORE {action} ON {OBS_TABLE} BEGIN SELECT RAISE(ABORT,'observation immutable'); END"


def tables(suffixes):
    return sorted(("calls","control",OBS_TABLE,*ARCHIVE,*(t+"_"+s for s in suffixes for t in ARCHIVE)))


def _v6(db,root):
    durable._integrity(db)
    require(db.execute("PRAGMA user_version").fetchone()==(6,) and
            db.execute("PRAGMA journal_mode").fetchone()==("delete",),"wrong_version_or_mode")
    require(_rows(db,"control")==[(1,1)],"global_stop")
    ts=sixth.tables(sixth.SUFFIXES)
    expected=sorted([("table",x) for x in ts]+[("trigger",x) for x in sixth.TRIGGERS],key=lambda x:x[1])
    require(db.execute("SELECT type,name FROM sqlite_master WHERE name NOT LIKE 'sqlite_%' ORDER BY name").fetchall()==expected,"schema_objects")
    require(dict(db.execute("SELECT name,sql FROM sqlite_master WHERE type='trigger'"))==sixth.TRIGGERS,"archive_guards_changed")
    b=root/sixth.BACKUP
    before=review._fingerprint(b)
    review._no_sidecars(b)
    with closing(_read(b)) as backup:
        h=sixth._v5(backup,root)
    require(before==review._fingerprint(b),"backup_changed")
    require(all(_rows(db,t+"_"+s)==(h[t] if s=="fifth" else h[t+"_"+s])
                for s in sixth.SUFFIXES for t in ARCHIVE),"earlier_archive_changed")
    require(db.execute("SELECT * FROM calls WHERE id NOT IN (SELECT id FROM journal) ORDER BY id").fetchall()==h["calls"],"earlier_history_changed")
    require(db.execute("SELECT state,stopped,closed_reason,route_kind FROM query_scope").fetchall()
            ==[("closed",1,"finished","candidate-labels")],"prior_scope_not_closed")
    rows=db.execute("""SELECT j.stage,j.state,c.actual,c.reserved,j.gen,j.cost_fraction,j.identity_ok,j.semantic_ok,
            j.reported_prompt,j.reported_completion,j.accounted_prompt,j.accounted_completion,
            j.attempted,j.completion_at,j.settled_at,j.issues
            FROM journal j JOIN calls c USING(id)""").fetchall()
    require(len(rows)==1 and len(_rows(db,"journal"))==1 and len(_rows(db,"calls"))==10,"prior_journal")
    r=rows[0]
    require(r[:4]==("interpret","settled",25128,HOLD) and r[6:12]==(1,1,531,86,531,86)
            and all(x is not None for x in r[12:15]) and Fraction(r[5])*NANO==25128,"prior_anchor_mismatch")
    generation_id(r[4])
    issues=json.loads(r[15])
    require(type(issues) is list and all(type(x) is str and x.startswith("warning:") for x in issues),"prior_issues")
    require(not db.execute("SELECT 1 FROM journal WHERE gen IN ("+" UNION ".join("SELECT gen FROM journal_"+s for s in sixth.SUFFIXES)+")").fetchone(),"historical_generation_replayed")
    return {t:_rows(db,t) for t in ts}


def _prior(root):
    state=sixth.inspect(root)
    require(state==dict(schema_version=6,scope_state="closed",scope_stopped=True,journal_rows=1,
                        post_markers=1,spent_nano_usd=HISTORY,reserved_nano_usd=HOLD,
                        historical_hold_nano_usd=HOLD,query_reserved_nano_usd=0,stopped=True),"unexpected_prior_state")
    path=root/gate.DATABASE
    before=review._fingerprint(path)
    with closing(_read(path)) as db:
        _v6(db,root)
    require(before==review._fingerprint(path),"source_changed")
    return state


def _journal(db):
    return db.execute("""SELECT j.stage,j.state,c.actual,j.cost_fraction,j.gen,j.identity_ok,
        j.semantic_ok,j.accounted_prompt,j.accounted_completion,j.request_hash,j.quote_time
        FROM journal j JOIN calls c USING(id) ORDER BY j.rowid""").fetchall()


def _confirmed(row):
    stage,state,cost,anchor,gen,identity,semantic,prompt,output,_,_=row
    require(state=="settled" and type(cost) is int and cost>=0 and anchor is not None
            and Fraction(anchor)*NANO==cost and gen is not None and identity==semantic==1
            and prompt is not None and output is not None,"unconfirmed_prior_call")
    generation_id(gen)
    return cost


def _validate_observations(db,state):
    require(db.execute("SELECT sql FROM sqlite_master WHERE name=?",(OBS_TABLE,)).fetchone()==(OBS_SCHEMA,),
            "observation_schema_changed")
    rows=_journal(db)
    obs=db.execute("SELECT * FROM aggregate_observation ORDER BY rowid").fetchall()
    require(len(rows)<=len(obs)<=min(len(rows)+1,len(STAGES)) and (state!="fresh" or not obs),
            "observation_count")
    previous=HISTORY
    costs=[]
    for i,(stage,observed,expected,lag,effective,digest,stamp) in enumerate(obs):
        if i:
            costs.append(_confirmed(rows[i-1]))
        points=deferred.checkpoints(HISTORY,costs)
        require(stage==STAGES[i] and all(type(x) is int for x in (observed,expected,lag,effective))
                and observed in points and observed>=previous and expected==points[-1]
                and lag==expected-observed and effective>=deferred.CAP+HOLD
                and type(digest) is str and re.fullmatch(r"[a-f0-9]{64}",digest)
                and datetime.fromisoformat(stamp).utcoffset() is not None,"invalid_observation")
        if i<len(rows):
            require(rows[i][0]==stage and rows[i][9:]==(digest,stamp),"observation_journal_mismatch")
        previous=observed
    return rows,obs


def _inspect(root):
    root=private_directory(root)
    p=root/gate.DATABASE
    before=review._fingerprint(p)
    review._no_sidecars(p)
    with closing(_read(p)) as db:
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        if db.execute("PRAGMA user_version").fetchone()==(6,):
            return _prior(root),None
        require(db.execute("PRAGMA user_version").fetchone()==(7,) and db.execute("PRAGMA journal_mode").fetchone()==("delete",),"wrong_version_or_mode")
        durable._integrity(db)
        require(_rows(db,"control")==[(1,1)],"global_stop")
        expected=sorted([("table",x) for x in tables(SUFFIXES)]+[("trigger",x) for x in TRIGGERS],key=lambda x:x[1])
        require(db.execute("SELECT type,name FROM sqlite_master WHERE name NOT LIKE 'sqlite_%' ORDER BY name").fetchall()==expected,"schema_objects")
        require(dict(db.execute("SELECT name,sql FROM sqlite_master WHERE type='trigger'"))==TRIGGERS,"archive_guards_changed")
        b=root/BACKUP
        fp=review._fingerprint(b)
        review._no_sidecars(b)
        with closing(_read(b)) as backup:
            h=_v6(backup,root)
        require(fp==review._fingerprint(b),"backup_changed")
        require(all(_rows(db,t+"_"+s)==(h[t] if s=="sixth" else h[t+"_"+s])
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
        _validate_observations(db,state)
        db.rollback()
    durable._check_file(root/gate.LOCK)
    review._no_sidecars(p)
    require(before==review._fingerprint(p),"source_changed")
    return dict(schema_version=7,scope_state=state,scope_stopped=bool(stopped),journal_rows=n,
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
            rows=_v6(src,root)
            deadline=monotonic()+10
            def progress(status,remaining,total):
                require(monotonic()<deadline and 0<=total<=review.MAX_LEDGER_BYTES//512,"backup_deadline")
            with closing(sqlite3.connect(b,timeout=2)) as dst:
                src.backup(dst,pages=32,progress=progress,sleep=.05)
            src.rollback()
        with closing(_read(b)) as saved:
            require(_v6(saved,root)==rows,"backup_mismatch")
        with open(b,"rb") as stream:
            os.fsync(stream.fileno())
        dfd=os.open(root,os.O_RDONLY|os.O_DIRECTORY)
        try: os.fsync(dfd)
        finally: os.close(dfd)
        require(before==review._fingerprint(p),"source_changed")
        ledger=object.__new__(Budget)
        ledger.path=p
        with ledger.transaction() as db:
            require(_v6(db,root)==rows,"source_changed")
            schema=db.execute("SELECT sql FROM sqlite_master WHERE name='query_scope'").fetchone()[0]
            for name in ("history_calls_update","history_calls_delete"):
                db.execute("DROP TRIGGER "+name)
            for t in ARCHIVE:
                db.execute(f"ALTER TABLE {t} RENAME TO {t}_sixth")
            durable.accounting.initialize_journal(db)
            db.execute(OBS_SCHEMA)
            db.execute(schema)
            db.execute("INSERT INTO query_scope VALUES (1,?,'fresh',1,NULL,NULL,NULL,'candidate-labels')",(uuid4().hex,))
            for name,sql in TRIGGERS.items():
                if name not in sixth.TRIGGERS or name.startswith("history_calls_"):
                    db.execute(sql)
            db.execute("PRAGMA user_version=7")
            require(_rows(db,"calls")==rows["calls"] and all(_rows(db,t+"_"+s)==(rows[t] if s=="sixth" else rows[t+"_"+s])
                for s in SUFFIXES for t in ARCHIVE),"archive_mismatch")
            durable._integrity(db)
        return inspect(root)
    finally:
        os.close(fd)


@dataclass(frozen=True)
class SeventhPermission:
    observed_at: datetime
    expires_at: datetime
    deadline: float


def permission(observed,started_mono,confirmation):
    require(confirmation==CONSENT and 0<=(first.utc()-observed).total_seconds()<60 and
            0<=monotonic()-started_mono<60,"authorization_missing")
    return SeventhPermission(observed,observed+timedelta(seconds=timing.AUTH_SECONDS),started_mono+timing.AUTH_SECONDS)


def time_left(permit):
    return min(permit.deadline-monotonic(),(permit.expires_at-first.utc()).total_seconds())


class SeventhLease(adapted.AdaptedLease):
    schema_version=7
    scope_seconds=timing.SCOPE_SECONDS
    _paths=staticmethod(gate._ProductionLease._paths)
    def __init__(self,root,permit=None):
        state,nonce=_inspect(root)
        require(state["schema_version"]==7,"migration_required")
        grant=permit is not None
        if grant:
            require(type(permit) is SeventhPermission and time_left(permit)>0 and state["scope_state"]=="fresh"
                    and state["spent_nano_usd"]==HISTORY and state["reserved_nano_usd"]==HOLD,"scope_not_fresh")
        else:
            require(state["scope_state"] in ("closed","active"),"no_consumed_scope")
        self.permit,self.stage_deadline,self.stage_quote_at=permit,None,None
        self.stage_ticket=None
        super().__init__(root,nonce,grant=grant,accept_residual=grant)
    def _accounting_engine(self,budget):
        return fifth.FifthAccounting(budget,self.permit)
    def observe(self,stage,payloads,stamp,digest):
        with self.mutex:
            self._owned()
            require(self.active and self.stage_ticket is None,"scope_or_ticket")
            with self.budget.transaction() as db:
                require(not self.engine._stopped(db),"scope_stopped")
                rows,obs=_validate_observations(db,"active")
                require(len(rows)==len(obs)<len(STAGES) and stage==STAGES[len(rows)],"stage_sequence")
                costs=[_confirmed(row) for row in rows]
                require(db.execute("SELECT COALESCE(SUM(actual),0) FROM calls").fetchone()
                        ==(HISTORY+sum(costs),),"checkpoint_mismatch")
                histor=db.execute("SELECT id FROM journal_fourth WHERE stage='groups' AND state='uncertain' AND gen IS NULL").fetchone()
                require(histor is not None and db.execute("SELECT id,reserved FROM calls WHERE actual IS NULL").fetchall()
                        ==[(histor[0],HOLD)],"unexpected_pending")
                require(type(digest) is str and re.fullmatch(r"[a-f0-9]{64}",digest),"request_hash")
                previous=obs[-1][1] if obs else HISTORY
                assessment=deferred.assess(payloads,HISTORY,costs,previous)
                if not assessment["accepted"]:
                    return assessment,None
                quote=Quote(durable.CANDIDATE.requested_model,"0.03","0.20","0.00072",
                    deferred.decimal_nano(assessment["conservative_key_remaining_nano_usd"]),
                    "0.10",stamp,True)
                require(bounds(quote,16000,1500)[0]==HOLD,"unexpected_reservation")
                db.execute("INSERT INTO aggregate_observation VALUES (?,?,?,?,?,?,?)",
                    (stage,assessment["observed_nano_usd"],assessment["expected_nano_usd"],
                     assessment["unreflected_confirmed_cost_nano_usd"],assessment["conservative_key_remaining_nano_usd"],
                     digest,stamp.isoformat()))
            self.stage_ticket=(stage,quote,digest)
            return assessment,quote

    def reserve(self,stage,quote,input_bound,output_bound,request_hash,**kwargs):
        with self.mutex:
            self._owned()
            require(self.stage_ticket==(stage,quote,request_hash)
                    and (input_bound,output_bound)==(16000,1500),"observation_ticket_required")
            self.stage_ticket=None
            return super().reserve(stage,quote,input_bound,output_bound,request_hash,**kwargs)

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


class SeventhDriver(fourth.FourthDriver):
    def __init__(self,lease,permit,key,*,factory=verified_connection,pause=sleep):
        integration.StageDriver.__init__(self,lease)
        require(isinstance(lease,SeventhLease) and type(permit) is SeventhPermission,"permission_required")
        self.permit,self.key,self.factory,self.pause=permit,key,factory,pause
        self.deadline=monotonic()+time_left(permit)
        self.refresh_trace=[]
    def protocol(self,stage,raw,digest):
        trace={"stage":stage,"status":"refresh_started"}
        self.refresh_trace.append(trace)
        try:
            payloads,started,mono=refresh(self.key,self.permit)
            trace.update(status="metadata_received",metadata_get_count=3)
            def remaining():
                return min(time_left(self.permit),60-(monotonic()-mono),
                           60-(first.utc()-started).total_seconds())
            require(remaining()>=timing.ADMISSION_SECONDS,"insufficient_dispatch_window")
            assessment,quote=self.lease.observe(stage,payloads,started,digest)
            trace["assessment"]=assessment
            require(assessment["accepted"] and quote is not None,"deferred_metadata_denied")
            left=remaining()
            trace["remaining_at_admission_s"]=round(left,3)
            require(left>=timing.ADMISSION_SECONDS,"insufficient_dispatch_window")
        except (BudgetDenied,ProviderError,OSError,ValueError,TypeError,KeyError):
            trace["status"]="metadata_or_window_denied"
            raise BudgetDenied("metadata_or_window_denied") from None
        deadline=monotonic()+left
        self.lease.stage_deadline=deadline
        self.lease.stage_quote_at=started
        trace["status"]="admitted_for_reservation"
        return adapted.AdaptedHTTP(factory=self.factory,key=self.key,deadline=deadline,digest=digest,pause=self.pause),quote


def execute():
    root=PRIVATE
    state=inspect(root)
    require(state["schema_version"]==7 and state["scope_state"]=="fresh" and
            state["spent_nano_usd"]==HISTORY and state["reserved_nano_usd"]==HOLD,"scope_not_fresh")
    require(sys.stdin.isatty() and sys.stdout.isatty(),"interactive_terminal_required")
    args=SimpleNamespace(uv=Path("/opt/mcp-ine/bin/uv"),mcp_dir=Path("/opt/mcp-ine/ine-mcp"),
                         results_dir=root/"f4-4d3-seventh",timeout=15)
    args.results_dir.mkdir(mode=0o700,exist_ok=True)
    private_directory(args.results_dir)
    require(not os.path.lexists(args.results_dir/"f4-4d3-results.json"),"report_exists")
    print("SEPTIMA consulta fija delegated-v1:",first.population.QUESTION)
    print("180 s desde comprobación manual, evidencia renovada por etapa; agregado inicial exacto, luego prefijos conciliados no regresivos; descuento del desfase del crédito. Reserva histórica incierta 0,0015 USD.")
    print("Máximo local 0,01 USD NUEVA consulta; 0,0015 por etapa; hasta 6 POST y 5 MCP. No máximo de factura garantizado.")
    print("Comprueba AHORA workspace, saldo >=0,10 USD, clave dedicada <=2 USD sin renovación, sin BYOK,"
          " autorrecarga, prestaciones de pago ni concurrencia. Mantén condiciones durante 180 s.")
    print("Aceptas null/ausencias acotadas NO como cero, reserva anterior sin atribución, ruta exacta,"
          " límite preventivo de entrada y tarifas adicionales no garantizados; coincidencia de agregado no prueba ausencia de uso concurrente. No repetir POST.")
    observed=first.utc()
    mono=monotonic()
    permit=permission(observed,mono,input("Escribe "+CONSENT+": "))
    key=read_key(root/"openrouter.key")
    trace=[]
    def driver(lease,permit,key):
        d=SeventhDriver(lease,permit,key)
        trace.append(d)
        return d
    result=asyncio.run(first._run(root,permit,key,args=args,driver_factory=driver,lease_factory=SeventhLease,
                                inspect=inspect,history=HISTORY,historical_reserved=HOLD,query_timeout=time_left(permit)))
    if result["status"]=="answered" and time_left(permit)<=0:
        result.update(status="abstain",reason="authorization_expired",response=None,evidence=None)
    result.update(mode="private-integrated-seventh-query",metadata_residual_accepted=True,prompt_profile=fourth.PROFILE,
                  historical_hold_nano_usd=HOLD,final_aggregate_checked=False,next_scope_requires_exact_usage=True,stage_refresh_trace=trace[0].refresh_trace if trace else [])
    try: result["report_saved"]=str(first._save_report(args.results_dir,result))
    except (OSError,ValueError,TypeError): result["report_save_failed"]=True
    return result


def audit(root,lookup):
    """Terminal GET-only comparison; cannot settle/release or grant a scope."""
    root=private_directory(root)
    path=root/gate.DATABASE
    durable._check_file(root/gate.LOCK)
    fd=os.open(root/gate.LOCK,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    try:
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        state=inspect(root)
        require(state["schema_version"]==7 and state["scope_state"]=="closed","closed_scope_required")
        before=review._fingerprint(path)
        with closing(_read(path)) as db:
            rows,obs=_validate_observations(db,"closed")
        costs=[]
        exact_costs=True
        for row in rows:
            if row[2] is not None:
                if row[3] is None or Fraction(row[3])*NANO!=row[2]:
                    exact_costs=False
                costs.append(row[2])
        previous=obs[-1][1] if obs else HISTORY
        data=key_summary(lookup())
        require(data["is_management_key"] is False and data["is_provisioning_key"] is False
                and data["limit_reset"] is None and 0<dollars(data["limit_usd"])<=2,"unexpected_key")
        usage=dollars(data["usage_usd"])*NANO
        require(usage.denominator==1,"usage_sub_nano")
        observed=int(usage)
        expected=state["spent_nano_usd"]
        if state["query_reserved_nano_usd"] or not exact_costs:
            relation="pending_or_unverified_cost"
        elif observed<previous:
            relation="regression"
        elif observed==expected:
            relation="exact_confirmed_total"
        elif observed in deferred.checkpoints(HISTORY,costs):
            relation="confirmed_prefix_lag"
        else:
            relation="unexpected_usage"
        review._no_sidecars(path)
        require(before==review._fingerprint(path),"ledger_changed")
        return dict(status="audited_stopped",mode="terminal-key-get-only",ledger=state,
                    observed_usage_nano_usd=observed,confirmed_spent_nano_usd=expected,
                    delta_nano_usd=observed-expected,relation=relation,
                    final_aggregate_matches_confirmed=relation=="exact_confirmed_total",
                    historical_hold_released=False,reservation_release_authorized=False,
                    next_scope_requires_exact_usage=True,network_calls=1,post_attempts=0,
                    spending_authorized=False,live_ready=False,ledger_unchanged=True)
    finally:
        os.close(fd)


def audit_key():
    with wall_deadline(MAX_TIMEOUT):
        return get_json("key",read_key(PRIVATE/"openrouter.key"),connection_factory=verified_connection)


def recover():
    return first._recover(PRIVATE,lookup=lambda identifier:first._lookup(read_key(PRIVATE/"openrouter.key"),identifier),
                          lease_factory=SeventhLease)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version",action="version",version=VERSION)
    g=parser.add_mutually_exclusive_group(required=True)
    for n in ("inspect","migrate","execute","recover","audit"): g.add_argument("--"+n,action="store_true")
    args=parser.parse_args()
    try:
        if args.execute: result=execute()
        elif args.recover: result=recover()
        elif args.audit: result=audit(PRIVATE,audit_key)
        else:
            if args.migrate:
                require(sys.stdin.isatty(),"interactive_required")
                print("Conserva seis diarios y la reserva incierta; no autoriza gasto.")
                state=migrate(PRIVATE,input("Escribe "+MIGRATE+": "))
            else: state=inspect(PRIVATE)
            result=dict(status="migrated_stopped" if args.migrate else "inspected",ledger=state,
                        network_calls=0,spending_authorized=False,live_ready=False)
    except (OSError,ValueError,TypeError,KeyError,sqlite3.Error,BudgetDenied,ProviderError,EOFError,KeyboardInterrupt,ZeroDivisionError):
        print(json.dumps(dict(status="blocked_or_interrupted",next="inspect_ledger_do_not_repeat_execute",
                              spending_authorized=False,live_ready=False),indent=2))
        return 1
    print(json.dumps(dict(version=VERSION,**{k:v for k,v in result.items() if k!="version"}),indent=2))
    return int(result["status"] not in ("answered","inspected","migrated_stopped","nothing_pending","settled_stopped","audited_stopped"))


if __name__=="__main__":
    raise SystemExit(main())
