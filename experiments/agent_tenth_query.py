"""F4.4D.3.23: tenth private fixed query, bounded delayed GET reconciliation.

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
from experiments import agent_eighth_query as eighth
from experiments import agent_single_inference_budget as single
from experiments import agent_deterministic_flow as deterministic
from experiments import agent_delegated_contracts as delegated_contracts
from backend.agent.llm_adapter import AdapterError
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

from experiments import agent_ninth_query as ninth
from experiments import agent_generation_wait as waiting
from urllib.parse import quote as urlquote

VERSION="0.1.1"
PRIVATE=gate.PRIVATE
HISTORY=593448
HOLD=ninth.HOLD
BACKUP="budget-f4-4d3-tenth-backup.sqlite"
MIGRATE="PREPARAR DECIMO PERMISO SIN GASTO"
CONSENT="AUTORIZO DECIMA CONSULTA 0.0015 USD 180 S Y RIESGO RESIDUAL"
ARCHIVE=ninth.ARCHIVE
SUFFIXES=(*ninth.SUFFIXES,"ninth")
require=gate.require
_read=ninth._read
OBS_TABLE=ninth.OBS_TABLE
OBS_SCHEMA=ninth.OBS_SCHEMA
LOCAL_TABLES=ninth.LOCAL_TABLES
LOCAL_SCHEMAS=ninth.LOCAL_SCHEMAS
NEW_ARCHIVE=(*ARCHIVE,OBS_TABLE,*LOCAL_TABLES)
TRIGGERS=dict(ninth.TRIGGERS)
for table in (t+"_ninth" for t in NEW_ARCHIVE):
    for action in ("UPDATE","DELETE","INSERT"):
        name=table+"_"+action.lower()+"_immutable"
        TRIGGERS[name]=f"CREATE TRIGGER {name} BEFORE {action} ON {table} BEGIN SELECT RAISE(ABORT,'historical archive immutable'); END"


def _rows(db,table):
    if table.startswith(OBS_TABLE):
        return db.execute(f"SELECT * FROM {table} ORDER BY rowid").fetchall()
    if any(table.startswith(t) for t in LOCAL_TABLES):
        return db.execute(f"SELECT * FROM {table} ORDER BY ordinal").fetchall()
    return ninth._rows(db,table)


def tables():
    return sorted((*ninth.tables(ninth.SUFFIXES),*(t+"_ninth" for t in NEW_ARCHIVE)))


def checked_root(root):
    root=private_directory(root)
    require(root==PRIVATE or root.name.startswith("ine-eighth-draft-"),"unexpected_root")
    return root


def _schema(db,version,ts,triggers):
    durable._integrity(db)
    require(db.execute("PRAGMA user_version").fetchone()==(version,) and
            db.execute("PRAGMA journal_mode").fetchone()==("delete",),"wrong_version_or_mode")
    require(_rows(db,"control")==[(1,1)],"global_stop")
    expected=sorted([("table",x) for x in ts]+[("trigger",x) for x in triggers],key=lambda x:x[1])
    require(db.execute("SELECT type,name FROM sqlite_master WHERE name NOT LIKE 'sqlite_%' ORDER BY name").fetchall()==expected,"schema_objects")
    require(dict(db.execute("SELECT name,sql FROM sqlite_master WHERE type='trigger'"))==triggers,"archive_guards_changed")


def _v9(db,root):
    ts=ninth.tables(ninth.SUFFIXES)
    _schema(db,9,ts,ninth.TRIGGERS)
    backup=root/ninth.BACKUP
    fp=review._fingerprint(backup)
    review._no_sidecars(backup)
    with closing(_read(backup)) as saved:
        h=ninth._v8(saved,root)
    require(fp==review._fingerprint(backup),"backup_changed")
    require(all(_rows(db,t+"_"+s)==(h[t] if s=="eighth" else h[t+"_"+s])
                for s in ninth.SUFFIXES for t in ARCHIVE),"earlier_archive_changed")
    require(_rows(db,ninth.OBS_ARCHIVE)==h[OBS_TABLE] and _rows(db,eighth.OBS_ARCHIVE)==h[eighth.OBS_ARCHIVE],"earlier_observation_changed")
    require(db.execute("SELECT * FROM calls WHERE id NOT IN (SELECT id FROM journal) ORDER BY id").fetchall()==h["calls"],"earlier_history_changed")
    require(db.execute("SELECT state,stopped,closed_reason,route_kind FROM query_scope").fetchall()
            ==[("closed",1,"finished","candidate-labels")],"prior_scope_not_closed")
    rows,obs=ninth._validate_observations(db,"closed")
    m,l=ninth._validate_local(db,"closed")
    require(len(rows)==len(obs)==1 and not m and not l and len(_rows(db,"calls"))==21,"prior_journal")
    stage,state,cost,anchor,gen,identity,semantic,prompt,output,_,_=rows[0]
    require(stage=="interpret" and state=="settled_stopped" and cost==29160 and
            anchor is not None and Fraction(anchor)*NANO==cost and identity==semantic==1
            and (prompt,output)==(531,121),"prior_recovered_anchor")
    generation_id(gen)
    issues=json.loads(db.execute("SELECT issues FROM journal").fetchone()[0])
    require(type(issues) is list and all(type(x) is str for x in issues) and
            {"recovery_no_continuation","ledger_already_stopped"}.issubset(issues),"prior_recovery_required")
    require(db.execute("SELECT COUNT(*) FROM journal JOIN calls USING(id) WHERE actual IS NOT NULL AND reserved=? AND attempted IS NOT NULL AND completion_at IS NOT NULL AND settled_at IS NOT NULL",(HOLD,)).fetchone()==(1,),"prior_markers")
    require(not db.execute("SELECT 1 FROM journal WHERE gen IN ("+" UNION ".join("SELECT gen FROM journal_"+s for s in ninth.SUFFIXES)+")").fetchone(),"historical_generation_replayed")
    return {t:_rows(db,t) for t in ts}


def _prior(root):
    state=ninth.inspect(root)
    require(state==dict(schema_version=9,scope_state="closed",scope_stopped=True,journal_rows=1,
                        post_markers=1,spent_nano_usd=HISTORY,reserved_nano_usd=HOLD,
                        historical_hold_nano_usd=HOLD,query_reserved_nano_usd=0,
                        mcp_attempt_markers=0,local_stages_completed=0,stopped=True),"unexpected_prior_state")
    path=root/gate.DATABASE
    before=review._fingerprint(path)
    with closing(_read(path)) as db:
        _v9(db,root)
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
    require(len(rows)<=len(obs)<=min(len(rows)+1,1) and (state!="fresh" or not obs),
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


def _validate_local(db,state):
    for table,sql in LOCAL_SCHEMAS.items():
        require(db.execute("SELECT sql FROM sqlite_master WHERE name=?",(table,)).fetchone()==(sql,),"local_schema_changed")
    m,l=(single.journal_rows(db,t) for t in LOCAL_TABLES)
    require(m==[(i+1,stage) for i,stage in enumerate(deterministic.LOCAL_STAGES[:len(m)])]
            and l==m[:len(l)] and len(l)<=len(m)<=min(len(l)+1,5)
            and (state!="fresh" or not m),"local_sequence_invalid")
    if m:
        rows,obs=_validate_observations(db,state)
        require(len(rows)==len(obs)==1 and rows[0][0]=="interpret" and _confirmed(rows[0])<=HOLD
                and 0<=rows[0][7]<=16000 and 0<=rows[0][8]<=1500,"local_anchor_unverified")
        require(db.execute("SELECT COUNT(*) FROM journal JOIN calls USING(id) WHERE attempted IS NOT NULL AND settled_at IS NOT NULL AND reserved=?",(HOLD,)).fetchone()==(1,),"local_marker_unverified")
        historical=db.execute("SELECT id FROM journal_fourth WHERE stage='groups' AND state='uncertain' AND gen IS NULL").fetchone()
        require(historical is not None and db.execute("SELECT id,reserved FROM calls WHERE actual IS NULL").fetchall()==[(historical[0],HOLD)],"unexpected_pending")
        require(db.execute("SELECT COALESCE(SUM(actual),0) FROM calls").fetchone()==(HISTORY+rows[0][2],),"local_cost_mismatch")
    return m,l


def _inspect(root):
    root=checked_root(root)
    p=root/gate.DATABASE
    before=review._fingerprint(p)
    review._no_sidecars(p)
    with closing(_read(p)) as db:
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        if db.execute("PRAGMA user_version").fetchone()==(9,):
            return _prior(root),None
        require(db.execute("PRAGMA user_version").fetchone()==(10,) and db.execute("PRAGMA journal_mode").fetchone()==("delete",),"wrong_version_or_mode")
        durable._integrity(db)
        require(_rows(db,"control")==[(1,1)],"global_stop")
        expected=sorted([("table",x) for x in tables()]+[("trigger",x) for x in TRIGGERS],key=lambda x:x[1])
        require(db.execute("SELECT type,name FROM sqlite_master WHERE name NOT LIKE 'sqlite_%' ORDER BY name").fetchall()==expected,"schema_objects")
        require(dict(db.execute("SELECT name,sql FROM sqlite_master WHERE type='trigger'"))==TRIGGERS,"archive_guards_changed")
        b=root/BACKUP
        fp=review._fingerprint(b)
        review._no_sidecars(b)
        with closing(_read(b)) as backup:
            h=_v9(backup,root)
        require(fp==review._fingerprint(b),"backup_changed")
        require(all(_rows(db,t+"_ninth")==h[t] for t in NEW_ARCHIVE),"ninth_archive_changed")
        require(all(_rows(db,t)==h[t] for t in ninth.tables(ninth.SUFFIXES)
                    if t not in (*NEW_ARCHIVE,"calls","control")),"earlier_archive_changed")
        require(db.execute("SELECT * FROM calls WHERE id NOT IN (SELECT id FROM journal) ORDER BY id").fetchall()==h["calls"],"history_changed")
        scope=db.execute("SELECT nonce,state,stopped,route_kind FROM query_scope WHERE id=1").fetchone()
        require(scope is not None,"scope_missing")
        nonce,state,stopped,kind=scope
        require(type(nonce) is str and len(nonce)==32 and kind=="candidate-labels" and
                state in ("fresh","active","closed") and stopped in (0,1) and (state=="active" or stopped==1),"scope_invalid")
        n,markers=db.execute("SELECT COUNT(*),COUNT(attempted) FROM journal").fetchone()
        require(n<=1 and (state!="fresh" or n==0) and
                db.execute("SELECT COUNT(*) FROM journal JOIN calls USING(id)").fetchone()==(n,),"journal_invalid")
        require(not db.execute("SELECT 1 FROM journal WHERE gen IN ("+" UNION ".join("SELECT gen FROM journal_"+s for s in SUFFIXES)+")").fetchone(),"historical_generation_replayed")
        spent,reserved=db.execute("SELECT COALESCE(SUM(actual),0),COALESCE(SUM(CASE WHEN actual IS NULL THEN reserved ELSE 0 END),0) FROM calls").fetchone()
        require(reserved>=HOLD,"history_hold_lost")
        _validate_observations(db,state)
        m,l=_validate_local(db,state)
        db.rollback()
    durable._check_file(root/gate.LOCK)
    review._no_sidecars(p)
    require(before==review._fingerprint(p),"source_changed")
    return dict(schema_version=10,scope_state=state,scope_stopped=bool(stopped),journal_rows=n,
                post_markers=markers,spent_nano_usd=spent,reserved_nano_usd=reserved,
                historical_hold_nano_usd=HOLD,query_reserved_nano_usd=reserved-HOLD,
                mcp_attempt_markers=len(m),local_stages_completed=len(l),stopped=True),nonce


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
            rows=_v9(src,root)
            deadline=monotonic()+10
            def progress(status,remaining,total):
                require(monotonic()<deadline and 0<=total<=review.MAX_LEDGER_BYTES//512,"backup_deadline")
            with closing(sqlite3.connect(b,timeout=2)) as dst:
                src.backup(dst,pages=32,progress=progress,sleep=.05)
            src.rollback()
        with closing(_read(b)) as saved:
            require(_v9(saved,root)==rows,"backup_mismatch")
        with open(b,"rb") as stream:
            os.fsync(stream.fileno())
        dfd=os.open(root,os.O_RDONLY|os.O_DIRECTORY)
        try: os.fsync(dfd)
        finally: os.close(dfd)
        require(before==review._fingerprint(p),"source_changed")
        ledger=object.__new__(Budget)
        ledger.path=p
        with ledger.transaction() as db:
            require(_v9(db,root)==rows,"source_changed")
            schema=db.execute("SELECT sql FROM sqlite_master WHERE name='query_scope'").fetchone()[0]
            # Rename with no trigger rewriting side effects; restore exact guards
            # in the same transaction, including all historical tables.
            for name in ninth.TRIGGERS:
                db.execute("DROP TRIGGER "+name)
            for t in NEW_ARCHIVE:
                db.execute(f"ALTER TABLE {t} RENAME TO {t}_ninth")
            durable.accounting.initialize_journal(db)
            db.execute(OBS_SCHEMA)
            for sql in LOCAL_SCHEMAS.values(): db.execute(sql)
            db.execute(schema)
            db.execute("INSERT INTO query_scope VALUES (1,?,'fresh',1,NULL,NULL,NULL,'candidate-labels')",(uuid4().hex,))
            for sql in TRIGGERS.values(): db.execute(sql)
            db.execute("PRAGMA user_version=10")
            require(_rows(db,"calls")==rows["calls"] and
                    all(_rows(db,t+"_ninth")==rows[t] for t in NEW_ARCHIVE),"archive_mismatch")
            require(all(_rows(db,t)==rows[t] for t in rows if t not in (*NEW_ARCHIVE,"calls","control")),"earlier_archive_changed")
            durable._integrity(db)
        return inspect(root)
    finally:
        os.close(fd)


@dataclass(frozen=True)
class TenthPermission:
    observed_at: datetime
    expires_at: datetime
    deadline: float


def permission(observed,started_mono,confirmation):
    require(confirmation==CONSENT and 0<=(first.utc()-observed).total_seconds()<60 and
            0<=monotonic()-started_mono<60,"authorization_missing")
    return TenthPermission(observed,observed+timedelta(seconds=timing.AUTH_SECONDS),started_mono+timing.AUTH_SECONDS)


def time_left(permit):
    return min(permit.deadline-monotonic(),(permit.expires_at-first.utc()).total_seconds())


class TenthAccounting(fifth.FifthAccounting):
    def __init__(self,budget,permit):
        super().__init__(budget,permit)
        self.cap,self.input_cap,self.output_cap=HOLD,16000,1500

    def reserve(self,stage,quote,input_bound,output_bound,request_hash,**kwargs):
        require(stage=="interpret" and (input_bound,output_bound)==(16000,1500)
                and bounds(quote,input_bound,output_bound)[0]==HOLD,"single_inference_policy")
        return super().reserve(stage,quote,input_bound,output_bound,request_hash,**kwargs)


class TenthLease(adapted.AdaptedLease):
    schema_version=10
    scope_seconds=timing.SCOPE_SECONDS
    _paths=staticmethod(gate._ProductionLease._paths)
    def __init__(self,root,permit=None):
        state,nonce=_inspect(root)
        require(state["schema_version"]==10,"migration_required")
        grant=permit is not None
        if grant:
            require(type(permit) is TenthPermission and time_left(permit)>0 and state["scope_state"]=="fresh"
                    and state["spent_nano_usd"]==HISTORY and state["reserved_nano_usd"]==HOLD,"scope_not_fresh")
        else:
            require(state["scope_state"] in ("closed","active"),"no_consumed_scope")
        self.permit,self.stage_deadline,self.stage_quote_at=permit,None,None
        self.stage_ticket=None
        super().__init__(root,nonce,grant=grant,accept_residual=grant)
    def _accounting_engine(self,budget):
        return TenthAccounting(budget,self.permit)
    def observe(self,stage,payloads,stamp,digest):
        with self.mutex:
            self._owned()
            require(self.active and self.stage_ticket is None,"scope_or_ticket")
            with self.budget.transaction() as db:
                require(not self.engine._stopped(db),"scope_stopped")
                rows,obs=_validate_observations(db,"active")
                require(len(rows)==len(obs)==0 and stage=="interpret","stage_sequence")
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
            require(stage=="interpret" and self.stage_ticket==(stage,quote,request_hash)
                    and (input_bound,output_bound)==(16000,1500),"observation_ticket_required")
            self.stage_ticket=None
            return super().reserve(stage,quote,input_bound,output_bound,request_hash,**kwargs)

    def _local_guard(self,db):
        require(self.active and not self.engine._stopped(db),"local_scope_stopped")
        m,l=_validate_local(db,"active")
        rows,obs=_validate_observations(db,"active")
        require(len(rows)==len(obs)==1 and rows[0][0]=="interpret" and _confirmed(rows[0])<=HOLD
                and 0<=rows[0][7]<=16000 and 0<=rows[0][8]<=1500,"local_anchor_unverified")
        require(db.execute("SELECT COUNT(*) FROM journal JOIN calls USING(id) WHERE attempted IS NOT NULL AND settled_at IS NOT NULL AND reserved=?",(HOLD,)).fetchone()==(1,),"local_marker_unverified")
        historical=db.execute("SELECT id FROM journal_fourth WHERE stage='groups' AND state='uncertain' AND gen IS NULL").fetchone()
        require(historical is not None and db.execute("SELECT id,reserved FROM calls WHERE actual IS NULL").fetchall()==[(historical[0],HOLD)],"unexpected_pending")
        require(db.execute("SELECT COALESCE(SUM(actual),0) FROM calls").fetchone()==(HISTORY+rows[0][2],),"local_cost_mismatch")
        return m,l

    def mcp_attempt(self,tool):
        with self.mutex:
            self._owned()
            with self.budget.transaction() as db:
                m,l=self._local_guard(db)
                require(len(m)==len(l)<5 and tool==first.population.REQUIRED[len(m)],"mcp_sequence")
                db.execute("INSERT INTO mcp_journal VALUES (?,?,?)",(len(m)+1,deterministic.LOCAL_STAGES[len(m)],first.utc().isoformat()))

    def local_complete(self,stage):
        with self.mutex:
            self._owned()
            with self.budget.transaction() as db:
                m,l=self._local_guard(db)
                require(len(m)==len(l)+1 and stage==m[-1][1],"local_sequence")
                db.execute("INSERT INTO local_journal VALUES (?,?,?)",(len(l)+1,stage,first.utc().isoformat()))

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


class DeadlineSession(delegated_contracts.DelegatedSession):
    """Use one permit deadline, not the legacy adapter's 90-second timer."""
    def __init__(self,context,question,route,permit):
        require(type(permit) is TenthPermission,"permission_required")
        self.permit=permit
        super().__init__(context,question,route)

    def _time(self):
        if not (0<=self.clock()-self.started<timing.AUTH_SECONDS and time_left(self.permit)>0):
            raise final_response.AdapterError("query_time_limit")


class DeferredHTTP(adapted.AdaptedHTTP):
    """Same POST deadline; separate bounded GET window after durable anchoring."""
    def __init__(self, *, lease, permit, trace, **kwargs):
        super().__init__(**kwargs)
        self.lease,self.permit,self.poll_trace=lease,permit,trace
        self.poll_started=False
        self.get_remaining=None

    def _time_left(self):
        if self.get_remaining is None:
            return super()._time_left()
        left=min(super()._time_left(),self.get_remaining())
        if left<=0:
            raise ProviderError("lookup_window_expired")
        return left

    def generation(self):
        if self.poll_started or not self.attempted:
            raise ProviderError("lookup_already_attempted_or_no_post")
        self.poll_started=True
        identifier=generation_id(self.identifier)
        try:
            with self.lease.mutex:
                self.lease._owned()
                with self.lease.budget.transaction() as db:
                    require(self.lease.active and not self.lease.engine._stopped(db),"scope_stopped")
                    row=db.execute("SELECT gen,state,cost_fraction,semantic_ok FROM journal").fetchall()
                    require(len(row)==1 and row[0][0]==identifier and row[0][1]=="completion_recorded"
                            and row[0][2] is not None and row[0][3] in (0,1),"lookup_anchor_required")
                    scope=db.execute("SELECT expires_at FROM query_scope WHERE id=1 AND state='active' AND stopped=0").fetchone()
                    require(scope is not None,"scope_stopped")
                    expires=datetime.fromisoformat(scope[0])
        except (BudgetDenied,sqlite3.Error,ValueError,TypeError):
            raise ProviderError("lookup_anchor_unverified") from None
        started=monotonic()
        started_wall=first.utc()
        def remaining_scope():
            return min(time_left(self.permit),(expires-first.utc()).total_seconds(),
                       waiting.LOOKUP_WINDOW-(first.utc()-started_wall).total_seconds()+waiting.LOCAL_MARGIN)
        def remaining_get():
            return min(remaining_scope()-waiting.LOCAL_MARGIN,waiting.LOOKUP_WINDOW-(monotonic()-started))
        def exchange(gen,timeout):
            if gen!=identifier or remaining_get()<timeout:
                raise ProviderError("lookup_window_insufficient")
            self.lookups+=1
            dispatch_deadline=self.deadline
            # This deadline is only installed for GET; post_once remains consumed.
            self.deadline=monotonic()+min(timeout,remaining_get())
            self.get_remaining=remaining_get
            try:
                payload=self._exchange("GET","/api/v1/generation?id="+urlquote(gen,safe=""))[1]
                if remaining_get()<=0:
                    raise ProviderError("lookup_window_expired")
                return payload
            finally:
                self.deadline=dispatch_deadline
                self.get_remaining=None
        return waiting.poll(identifier,exchange=exchange,clock=monotonic,
                            remaining_scope=remaining_scope,pause=self.pause,trace=self.poll_trace)


class TenthDriver(fourth.FourthDriver):
    prompt_profile=deterministic.PROFILE

    def _new_adapter(self,ctx):
        return DeadlineSession(ctx,first.population.QUESTION,self.route,self.permit)

    def __init__(self,lease,permit,key,*,factory=verified_connection,pause=sleep):
        integration.StageDriver.__init__(self,lease)
        require(isinstance(lease,TenthLease) and type(permit) is TenthPermission,"permission_required")
        if lease.root==PRIVATE:
            require(factory is verified_connection and key!="fixture-not-a-key","production_transport_required")
        else:
            require(key=="fixture-not-a-key" and type(factory) is integration.ScriptedWire,"fixture_transport_required")
        self.permit,self.key,self.factory,self.pause=permit,key,factory,pause
        self.deadline=monotonic()+time_left(permit)
        self.refresh_trace=[]
    def __call__(self,ctx,stage,mode,raw):
        require(stage=="interpret" and not self.trace,"single_inference_only")
        return super().__call__(ctx,stage,mode,raw)
    def protocol(self,stage,raw,digest):
        require(stage=="interpret" and not self.refresh_trace,"single_inference_only")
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
        poll_trace=[]
        self.trace[-1]["generation_lookup_trace"]=poll_trace
        return DeferredHTTP(lease=self.lease,permit=self.permit,trace=poll_trace,
                            factory=self.factory,key=self.key,deadline=deadline,digest=digest,pause=self.pause),quote


class Handler(deterministic.Handler):
    def __init__(self,driver):
        # Trace attribution only: this is not evidence that a POST reached the
        # provider. Transport and ledger admission are still independently gated.
        production=(driver.lease.root==PRIVATE and driver.factory is verified_connection
                    and driver.key!="fixture-not-a-key")
        super().__init__(driver,interpret_owner="llm_real" if production else "llm_fixture")

    def before_mcp(self,tool):
        try:
            self.driver.lease.mcp_attempt(tool)
        except (BudgetDenied,sqlite3.Error) as exc:
            raise first.population.Stop("mcp_admission_denied") from None

    def __call__(self,ctx,stage,mode,raw):
        super().__call__(ctx,stage,mode,raw)
        if stage!="interpret":
            try:
                self.driver.lease.local_complete(stage)
            except (BudgetDenied,sqlite3.Error):
                raise AdapterError("local_journal_denied") from None


async def run(root,permit,key,*,args,driver_factory=TenthDriver,sdk=None):
    started=monotonic()
    with TenthLease(root,permit) as lease:
        driver=driver_factory(lease,permit,key)
        handler=Handler(driver)
        try:
            report=await first.population.execute(args,sdk=sdk,proposal_handler=handler,query_timeout=time_left(permit))
        finally:
            driver.close()
        counts=lease.status()
    state=inspect(root)
    require(state["scope_state"]=="closed" and state["scope_stopped"] and state["stopped"],"scope_not_closed")
    report.pop("real_llm_calls",None)
    report.update(version=VERSION,mode="private-integrated-tenth-query",stage_trace=driver.trace,
                  local_stage_trace=handler.trace,ledger=state,ledger_used=True,
                  post_attempt_markers=state["post_markers"],maximum_real_cost_verified=False,
                  exact_route_verified=False,live_ready=False,inference_enabled=False,
                  no_further_spending_authorized=True,elapsed_seconds=round(monotonic()-started,3),
                  query_spent_nano_usd=state["spent_nano_usd"]-HISTORY,
                  accounted_prompt_tokens=counts["accounted_prompt_tokens"],
                  accounted_completion_tokens=counts["accounted_completion_tokens"],
                  unverified_usage_calls=counts["unverified_usage_calls"])
    if report["status"]=="answered" and not (
        state["post_markers"]==state["journal_rows"]==counts["settled_calls"]==1
        and state["reserved_nano_usd"]==HOLD and 0<=report["query_spent_nano_usd"]<=HOLD
        and state["mcp_attempt_markers"]==state["local_stages_completed"]==report["mcp_call_attempts"]==5
        and len(driver.trace)==1 and driver.trace[0].get("downstream_released") is True
        and [t["stage"] for t in handler.trace]==list(STAGES)
        and all(t["accepted"] is True for t in handler.trace)
        and report["schema_pins_matched"] and report["context_closed"] and report["session_closed"]
        and time_left(permit)>0):
        report.update(status="abstain",reason="single_final_gate",response=None,evidence=None)
    return finish_result(report,permit)


def finish_result(result,permit):
    """Apply final report projection only after the independent _run gate."""
    if result["status"]=="answered" and time_left(permit)<=0:
        result.update(status="abstain",reason="authorization_expired",response=None,evidence=None)
    result["scope_notes"]=final_response.scope_notes() if result["status"]=="answered" else []
    result["prompt_profile"]=deterministic.PROFILE
    result["final_aggregate_checked"]=False
    result["next_scope_requires_exact_usage"]=True
    return result


def execute():
    root=PRIVATE
    state=inspect(root)
    require(state["schema_version"]==10 and state["scope_state"]=="fresh" and
            state["spent_nano_usd"]==HISTORY and state["reserved_nano_usd"]==HOLD,"scope_not_fresh")
    require(sys.stdin.isatty() and sys.stdout.isatty(),"interactive_terminal_required")
    args=SimpleNamespace(uv=Path("/opt/mcp-ine/bin/uv"),mcp_dir=Path("/opt/mcp-ine/ine-mcp"),
                         results_dir=root/"f4-4d3-tenth",timeout=15)
    args.results_dir.mkdir(mode=0o700,exist_ok=True)
    private_directory(args.results_dir)
    require(not os.path.lexists(args.results_dir/"f4-4d3-results.json"),"report_exists")
    print("DECIMA consulta fija deterministic-fixed-v1:",first.population.QUESTION)
    print("Hasta siete GET de conciliación, ventana de 90 s y margen local de 30 s; solo repetir GET tras 404.")
    print("180 s desde comprobación manual; agregado inicial exacto y una sola inferencia; cinco etapas locales auditadas. Reserva histórica incierta 0,0015 USD.")
    print("Máximo local 0,0015 USD NUEVA consulta; hasta 1 POST y 5 MCP. No máximo de factura garantizado.")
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
        d=TenthDriver(lease,permit,key)
        trace.append(d)
        return d
    result=asyncio.run(run(root,permit,key,args=args,driver_factory=driver))
    result=finish_result(result,permit)
    result.update(mode="private-integrated-tenth-query",metadata_residual_accepted=True,prompt_profile=deterministic.PROFILE,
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
        require(state["schema_version"]==10 and state["scope_state"]=="closed","closed_scope_required")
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
                          lease_factory=TenthLease)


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
                print("Conserva nueve diarios, las observaciones económicas y la reserva incierta; no autoriza gasto.")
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
