"""F4.4D.3.16: eighth private fixed query, final contract and unified deadline.

No public server, arbitrary query/model/path, POST retry or reset.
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
from experiments import agent_seventh_query as seventh
from experiments import agent_final_response as final_response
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

VERSION="0.2.0"
PRIVATE=gate.PRIVATE
HISTORY=454536
HOLD=1500000
BACKUP="budget-f4-4d3-eighth-backup.sqlite"
MIGRATE="PREPARAR OCTAVO PERMISO SIN GASTO"
CONSENT="AUTORIZO OCTAVA CONSULTA 0.01 USD 180 S Y CONTRATO FINAL"
ARCHIVE=fourth.ARCHIVE
SUFFIXES=(*seventh.SUFFIXES,"seventh")
require=gate.require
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


OBS_ARCHIVE=OBS_TABLE+"_seventh"
for action in ("UPDATE","DELETE","INSERT"):
    name=OBS_ARCHIVE+"_"+action.lower()+"_immutable"
    TRIGGERS[name]=f"CREATE TRIGGER {name} BEFORE {action} ON {OBS_ARCHIVE} BEGIN SELECT RAISE(ABORT,'historical observation immutable'); END"


def _rows(db,table):
    # Observations are keyed by stage, not id. Preserve their chronological
    # insertion order, including in the immutable seventh-scope archive.
    if table==OBS_TABLE:
        return db.execute("SELECT * FROM aggregate_observation ORDER BY rowid").fetchall()
    if table==OBS_ARCHIVE:
        return db.execute("SELECT * FROM aggregate_observation_seventh ORDER BY rowid").fetchall()
    return fourth._rows(db,table)


def tables(suffixes):
    return sorted(("calls","control",OBS_TABLE,OBS_ARCHIVE,*ARCHIVE,*(t+"_"+s for s in suffixes for t in ARCHIVE)))


def checked_root(root):
    root=private_directory(root)
    require(root==PRIVATE or root.name.startswith("ine-eighth-draft-"),"unexpected_root")
    return root


def _v7(db,root):
    durable._integrity(db)
    require(db.execute("PRAGMA user_version").fetchone()==(7,) and
            db.execute("PRAGMA journal_mode").fetchone()==("delete",),"wrong_version_or_mode")
    require(_rows(db,"control")==[(1,1)],"global_stop")
    ts=seventh.tables(seventh.SUFFIXES)
    expected=sorted([("table",x) for x in ts]+[("trigger",x) for x in seventh.TRIGGERS],key=lambda x:x[1])
    require(db.execute("SELECT type,name FROM sqlite_master WHERE name NOT LIKE 'sqlite_%' ORDER BY name").fetchall()==expected,"schema_objects")
    require(dict(db.execute("SELECT name,sql FROM sqlite_master WHERE type='trigger'"))==seventh.TRIGGERS,"archive_guards_changed")
    b=root/seventh.BACKUP
    before=review._fingerprint(b)
    review._no_sidecars(b)
    with closing(_read(b)) as backup:
        h=seventh._v6(backup,root)
    require(before==review._fingerprint(b),"backup_changed")
    require(all(_rows(db,t+"_"+s)==(h[t] if s=="sixth" else h[t+"_"+s])
                for s in seventh.SUFFIXES for t in ARCHIVE),"earlier_archive_changed")
    require(db.execute("SELECT * FROM calls WHERE id NOT IN (SELECT id FROM journal) ORDER BY id").fetchall()==h["calls"],"earlier_history_changed")
    require(db.execute("SELECT state,stopped,closed_reason,route_kind FROM query_scope").fetchall()
            ==[("closed",1,"finished","candidate-labels")],"prior_scope_not_closed")
    rows,obs=seventh._validate_observations(db,"closed")
    require(len(rows)==len(obs)==6 and len(_rows(db,"journal"))==6 and len(_rows(db,"calls"))==16,"prior_journal")
    require(tuple(r[2] for r in rows)==(28872,22032,23448,44472,51048,43056),"prior_costs")
    require(tuple(o[1] for o in obs)==(241608,241608,241608,292512,292512,360432),"prior_observations")
    for row in rows[:-1]:
        seventh._confirmed(row)
    stage,state,cost,anchor,gen,identity,semantic,prompt,output,_,_=rows[-1]
    require(stage=="respond" and state=="settled_stopped" and Fraction(anchor)*NANO==cost
            and identity==1 and semantic==0 and prompt is not None and output is not None,"prior_final_anchor")
    generation_id(gen)
    issues=json.loads(db.execute("SELECT issues FROM journal WHERE stage='respond'").fetchone()[0])
    require(type(issues) is list and all(type(x) is str for x in issues) and
            [x for x in issues if not x.startswith("warning:")]==["invalid_proposal_or_usage"],"prior_final_issues")
    require(db.execute("SELECT COUNT(*) FROM journal JOIN calls USING(id) WHERE actual IS NOT NULL AND reserved=? AND attempted IS NOT NULL AND completion_at IS NOT NULL AND settled_at IS NOT NULL",(HOLD,)).fetchone()==(6,),"prior_markers")
    require(not db.execute("SELECT 1 FROM journal WHERE gen IN ("+" UNION ".join("SELECT gen FROM journal_"+s for s in seventh.SUFFIXES)+")").fetchone(),"historical_generation_replayed")
    return {t:_rows(db,t) for t in ts}


def _prior(root):
    state=seventh.inspect(root)
    require(state==dict(schema_version=7,scope_state="closed",scope_stopped=True,journal_rows=6,
                        post_markers=6,spent_nano_usd=HISTORY,reserved_nano_usd=HOLD,
                        historical_hold_nano_usd=HOLD,query_reserved_nano_usd=0,stopped=True),"unexpected_prior_state")
    path=root/gate.DATABASE
    before=review._fingerprint(path)
    with closing(_read(path)) as db:
        _v7(db,root)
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
    root=checked_root(root)
    p=root/gate.DATABASE
    before=review._fingerprint(p)
    review._no_sidecars(p)
    with closing(_read(p)) as db:
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        if db.execute("PRAGMA user_version").fetchone()==(7,):
            return _prior(root),None
        require(db.execute("PRAGMA user_version").fetchone()==(8,) and db.execute("PRAGMA journal_mode").fetchone()==("delete",),"wrong_version_or_mode")
        durable._integrity(db)
        require(_rows(db,"control")==[(1,1)],"global_stop")
        expected=sorted([("table",x) for x in tables(SUFFIXES)]+[("trigger",x) for x in TRIGGERS],key=lambda x:x[1])
        require(db.execute("SELECT type,name FROM sqlite_master WHERE name NOT LIKE 'sqlite_%' ORDER BY name").fetchall()==expected,"schema_objects")
        require(dict(db.execute("SELECT name,sql FROM sqlite_master WHERE type='trigger'"))==TRIGGERS,"archive_guards_changed")
        b=root/BACKUP
        fp=review._fingerprint(b)
        review._no_sidecars(b)
        with closing(_read(b)) as backup:
            h=_v7(backup,root)
        require(fp==review._fingerprint(b),"backup_changed")
        require(all(_rows(db,t+"_"+s)==(h[t] if s=="seventh" else h[t+"_"+s])
                    for s in SUFFIXES for t in ARCHIVE),"archive_changed")
        require(_rows(db,OBS_ARCHIVE)==h[OBS_TABLE],"archived_observation_changed")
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
    return dict(schema_version=8,scope_state=state,scope_stopped=bool(stopped),journal_rows=n,
                post_markers=markers,spent_nano_usd=spent,reserved_nano_usd=reserved,
                historical_hold_nano_usd=HOLD,query_reserved_nano_usd=reserved-HOLD,stopped=True),nonce


def inspect(root):
    return _inspect(root)[0]


def migrate(root,confirmation):
    require(confirmation==MIGRATE,"confirmation_missing")
    root=checked_root(root)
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
            rows=_v7(src,root)
            deadline=monotonic()+10
            def progress(status,remaining,total):
                require(monotonic()<deadline and 0<=total<=review.MAX_LEDGER_BYTES//512,"backup_deadline")
            with closing(sqlite3.connect(b,timeout=2)) as dst:
                src.backup(dst,pages=32,progress=progress,sleep=.05)
            src.rollback()
        with closing(_read(b)) as saved:
            require(_v7(saved,root)==rows,"backup_mismatch")
        with open(b,"rb") as stream:
            os.fsync(stream.fileno())
        dfd=os.open(root,os.O_RDONLY|os.O_DIRECTORY)
        try: os.fsync(dfd)
        finally: os.close(dfd)
        require(before==review._fingerprint(p),"source_changed")
        ledger=object.__new__(Budget)
        ledger.path=p
        with ledger.transaction() as db:
            require(_v7(db,root)==rows,"source_changed")
            schema=db.execute("SELECT sql FROM sqlite_master WHERE name='query_scope'").fetchone()[0]
            for name in ("history_calls_update","history_calls_delete",OBS_TABLE+"_update_immutable",OBS_TABLE+"_delete_immutable"):
                db.execute("DROP TRIGGER "+name)
            for t in ARCHIVE:
                db.execute(f"ALTER TABLE {t} RENAME TO {t}_seventh")
            db.execute(f"ALTER TABLE {OBS_TABLE} RENAME TO {OBS_ARCHIVE}")
            durable.accounting.initialize_journal(db)
            db.execute(OBS_SCHEMA)
            db.execute(schema)
            db.execute("INSERT INTO query_scope VALUES (1,?,'fresh',1,NULL,NULL,NULL,'candidate-labels')",(uuid4().hex,))
            for name,sql in TRIGGERS.items():
                if name not in seventh.TRIGGERS or name.startswith("history_calls_") or name.startswith(OBS_TABLE+"_"):
                    db.execute(sql)
            db.execute("PRAGMA user_version=8")
            require(_rows(db,"calls")==rows["calls"] and all(_rows(db,t+"_"+s)==(rows[t] if s=="seventh" else rows[t+"_"+s])
                for s in SUFFIXES for t in ARCHIVE),"archive_mismatch")
            require(_rows(db,OBS_ARCHIVE)==rows[OBS_TABLE],"archived_observation_changed")
            durable._integrity(db)
        return inspect(root)
    finally:
        os.close(fd)


@dataclass(frozen=True)
class EighthPermission:
    observed_at: datetime
    expires_at: datetime
    deadline: float


def permission(observed,started_mono,confirmation):
    require(confirmation==CONSENT and 0<=(first.utc()-observed).total_seconds()<60 and
            0<=monotonic()-started_mono<60,"authorization_missing")
    return EighthPermission(observed,observed+timedelta(seconds=timing.AUTH_SECONDS),started_mono+timing.AUTH_SECONDS)


def time_left(permit):
    return min(permit.deadline-monotonic(),(permit.expires_at-first.utc()).total_seconds())


class EighthLease(adapted.AdaptedLease):
    schema_version=8
    scope_seconds=timing.SCOPE_SECONDS
    _paths=staticmethod(gate._ProductionLease._paths)
    def __init__(self,root,permit=None):
        state,nonce=_inspect(root)
        require(state["schema_version"]==8,"migration_required")
        grant=permit is not None
        if grant:
            require(type(permit) is EighthPermission and time_left(permit)>0 and state["scope_state"]=="fresh"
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
    require(key!="fixture-not-a-key","fixture_metadata_required")
    return seventh.refresh(key,permit)


class DeadlineSession(final_response.FinalSession):
    """Use one permit deadline, not the legacy adapter's 90-second timer."""
    def __init__(self,context,question,route,permit):
        require(type(permit) is EighthPermission,"permission_required")
        self.permit=permit
        super().__init__(context,question,route)

    def _time(self):
        if not (0<=self.clock()-self.started<timing.AUTH_SECONDS and time_left(self.permit)>0):
            raise final_response.AdapterError("query_time_limit")


class EighthDriver(fourth.FourthDriver):
    prompt_profile=final_response.PROFILE

    def _new_adapter(self,ctx):
        return DeadlineSession(ctx,first.population.QUESTION,self.route,self.permit)

    def __init__(self,lease,permit,key,*,factory=verified_connection,pause=sleep):
        integration.StageDriver.__init__(self,lease)
        require(isinstance(lease,EighthLease) and type(permit) is EighthPermission,"permission_required")
        if lease.root==PRIVATE:
            require(factory is verified_connection and key!="fixture-not-a-key","production_transport_required")
        else:
            require(key=="fixture-not-a-key" and type(factory) is integration.ScriptedWire,"fixture_transport_required")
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


def finish_result(result,permit):
    """Apply final report projection only after the independent _run gate."""
    if result["status"]=="answered" and time_left(permit)<=0:
        result.update(status="abstain",reason="authorization_expired",response=None,evidence=None)
    result["scope_notes"]=final_response.scope_notes() if result["status"]=="answered" else []
    result["prompt_profile"]=final_response.PROFILE
    result["final_aggregate_checked"]=False
    result["next_scope_requires_exact_usage"]=True
    return result


def execute():
    root=PRIVATE
    state=inspect(root)
    require(state["schema_version"]==8 and state["scope_state"]=="fresh" and
            state["spent_nano_usd"]==HISTORY and state["reserved_nano_usd"]==HOLD,"scope_not_fresh")
    require(sys.stdin.isatty() and sys.stdout.isatty(),"interactive_terminal_required")
    args=SimpleNamespace(uv=Path("/opt/mcp-ine/bin/uv"),mcp_dir=Path("/opt/mcp-ine/ine-mcp"),
                         results_dir=root/"f4-4d3-eighth",timeout=15)
    args.results_dir.mkdir(mode=0o700,exist_ok=True)
    private_directory(args.results_dir)
    require(not os.path.lexists(args.results_dir/"f4-4d3-results.json"),"report_exists")
    print("OCTAVA consulta fija delegated-final-v2:",first.population.QUESTION)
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
        d=EighthDriver(lease,permit,key)
        trace.append(d)
        return d
    result=asyncio.run(first._run(root,permit,key,args=args,driver_factory=driver,lease_factory=EighthLease,
                                inspect=inspect,history=HISTORY,historical_reserved=HOLD,query_timeout=time_left(permit)))
    result=finish_result(result,permit)
    result.update(mode="private-integrated-eighth-query",metadata_residual_accepted=True,prompt_profile=final_response.PROFILE,
                  historical_hold_nano_usd=HOLD,final_aggregate_checked=False,next_scope_requires_exact_usage=True,stage_refresh_trace=trace[0].refresh_trace if trace else [])
    try: result["report_saved"]=str(first._save_report(args.results_dir,result))
    except (OSError,ValueError,TypeError): result["report_save_failed"]=True
    return result


def audit(root,lookup):
    """Terminal GET-only comparison; cannot settle/release or grant a scope."""
    root=checked_root(root)
    path=root/gate.DATABASE
    durable._check_file(root/gate.LOCK)
    fd=os.open(root/gate.LOCK,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    try:
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        state=inspect(root)
        require(state["schema_version"]==8 and state["scope_state"]=="closed","closed_scope_required")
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
                          lease_factory=EighthLease)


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
                print("Conserva siete diarios, las observaciones económicas y la reserva incierta; no autoriza gasto.")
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
