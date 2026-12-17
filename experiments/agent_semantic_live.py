"""F4.4D.4.5A.2: private single-case semantic evaluation; no MCP or POST replay."""
import argparse
from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import timedelta
from fractions import Fraction
import fcntl
import json
import os
import sqlite3
import sys
from time import monotonic, sleep
from uuid import uuid4

from backend.config import read_key, private_directory
from backend.llm.agent_transport import verified_connection, wall_deadline, MAX_TIMEOUT
from backend.llm.openrouter import ProviderError, key_summary, get_json
from backend.security.budget import Budget, BudgetDenied
from backend.security.pricing import dollars, NANO
from backend.security.preflight import Quote, bounds
from backend.agent.contracts import ContractError
from experiments import agent_tenth_query as tenth
from experiments import agent_semantic_runner as runner
from experiments import agent_real_evaluation_plan as plan

VERSION = "0.1.0"
PRIVATE = tenth.PRIVATE
HISTORY = 621744
HOLD = tenth.HOLD
BACKUP = "budget-f4-4d45a2-v10-backup.sqlite"
MIGRATE = "PREPARAR EVALUACION SEMANTICA SIN GASTO"
ARCHIVE = tenth.NEW_ARCHIVE
SUFFIXES = (*tenth.SUFFIXES, "tenth")
BINDING = "semantic_case_binding"
BINDING_SCHEMA = "CREATE TABLE semantic_case_binding(case_id TEXT NOT NULL, packet_hash TEXT NOT NULL, wire_hash TEXT NOT NULL)"
TRIGGERS = dict(tenth.TRIGGERS)
for table in (*[t+"_tenth" for t in ARCHIVE], BINDING):
    for action in ("UPDATE", "DELETE", "INSERT"):
        name = table+"_"+action.lower()+"_immutable"
        TRIGGERS[name] = f"CREATE TRIGGER {name} BEFORE {action} ON {table} BEGIN SELECT RAISE(ABORT,'historical archive immutable'); END"

require = tenth.require
_read = tenth._read
review = tenth.review
durable = tenth.durable
gate = tenth.gate
first = tenth.first


def tables():
    return sorted((*tenth.tables(), *(t+"_tenth" for t in ARCHIVE), BINDING))


def _rows(db, table):
    if table == BINDING:
        return db.execute("SELECT * FROM semantic_case_binding").fetchall()
    return tenth._rows(db, table)


def _v10(db, root):
    """Independently verify entire archived v10 before accepting migration."""
    tenth._schema(db, 10, tenth.tables(), tenth.TRIGGERS)
    backup = root/tenth.BACKUP
    fp = review._fingerprint(backup)
    review._no_sidecars(backup)
    with closing(_read(backup)) as saved:
        h = tenth._v9(saved, root)
    require(fp == review._fingerprint(backup), "backup_changed")
    require(all(_rows(db,t+"_ninth")==h[t] for t in ARCHIVE), "ninth_archive_changed")
    require(all(_rows(db,t)==h[t] for t in h if t not in (*ARCHIVE,"calls","control")), "earlier_archive_changed")
    require(db.execute("SELECT * FROM calls WHERE id NOT IN (SELECT id FROM journal) ORDER BY id").fetchall()==h["calls"], "history_changed")
    require(db.execute("SELECT state,stopped,closed_reason,route_kind FROM query_scope").fetchall()
            ==[("closed",1,"finished","candidate-labels")], "tenth_not_closed")
    rows, obs = tenth._validate_observations(db,"closed")
    m,l = tenth._validate_local(db,"closed")
    require(len(rows)==len(obs)==1 and len(m)==len(l)==5 and tenth._confirmed(rows[0])==28296
            and rows[0][7:9]==(531,110), "tenth_success_not_verified")
    require(db.execute("SELECT COALESCE(SUM(actual),0),COALESCE(SUM(CASE WHEN actual IS NULL THEN reserved ELSE 0 END),0) FROM calls").fetchone()
            ==(HISTORY,HOLD), "tenth_totals_changed")
    require(not db.execute("SELECT 1 FROM journal WHERE gen IN ("+" UNION ".join("SELECT gen FROM journal_"+s for s in tenth.SUFFIXES)+")").fetchone(),"historical_generation_replayed")
    return {t:_rows(db,t) for t in tenth.tables()}


@contextmanager
def _lock(root):
    root = tenth.checked_root(root)
    durable._check_file(root/gate.LOCK)
    fd = os.open(root/gate.LOCK,os.O_RDWR|os.O_NOFOLLOW|os.O_NONBLOCK)
    try:
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        yield
    finally:
        os.close(fd)


def _inspect(root, *, _q01_backup=False):
    root = tenth.checked_root(root)
    path = root/("budget-semantic-q01.sqlite" if _q01_backup else gate.DATABASE)
    review._no_sidecars(path)
    fp = review._fingerprint(path)
    with closing(_read(path)) as db:
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        if db.execute("PRAGMA user_version").fetchone()==(10,):
            require(not _q01_backup,"invalid_q01_backup")
            _v10(db,root)
            state = tenth.inspect(root)
            require(fp==review._fingerprint(path),"source_changed")
            return state,None,None
        tenth._schema(db,11,tables(),TRIGGERS)
        backup = root/BACKUP
        before=review._fingerprint(backup)
        review._no_sidecars(backup)
        with closing(_read(backup)) as saved:
            h=_v10(saved,root)
        require(before==review._fingerprint(backup),"backup_changed")
        require(all(_rows(db,t+"_tenth")==h[t] for t in ARCHIVE),"tenth_archive_changed")
        require(all(_rows(db,t)==h[t] for t in h if t not in (*ARCHIVE,"calls","control")),"earlier_archive_changed")
        require(db.execute("SELECT * FROM calls WHERE id NOT IN (SELECT id FROM journal) ORDER BY id").fetchall()==h["calls"],"history_changed")
        require(db.execute("SELECT sql FROM sqlite_master WHERE name=?",(BINDING,)).fetchone()==(BINDING_SCHEMA,),"binding_schema_changed")
        binding=_rows(db,BINDING)
        require(len(binding)==1 and binding[0]==runner.request(binding[0][0])[0],"case_binding_changed")
        nonce,state,stopped,kind=db.execute("SELECT nonce,state,stopped,route_kind FROM query_scope").fetchone()
        require(type(nonce) is str and len(nonce)==32 and kind=="candidate-labels" and state in ("fresh","active","closed")
                and stopped in (0,1) and (state=="active" or stopped==1),"scope_invalid")
        n,markers=db.execute("SELECT COUNT(*),COUNT(attempted) FROM journal").fetchone()
        require(n<=1 and (state!="fresh" or n==0) and db.execute("SELECT COUNT(*) FROM journal JOIN calls USING(id)").fetchone()==(n,), "journal_invalid")
        require(not db.execute("SELECT 1 FROM journal WHERE gen IN ("+" UNION ".join("SELECT gen FROM journal_"+s for s in SUFFIXES)+")").fetchone(),"historical_generation_replayed")
        require(all(not _rows(db,t) for t in tenth.LOCAL_TABLES),"mcp_forbidden")
        obs=_rows(db,tenth.OBS_TABLE)
        require(n<=len(obs)<=1 and (state!="fresh" or not obs),"observation_count")
        if obs:
            stage,observed,expected,lag,effective,digest,stamp=obs[0]
            require((stage,observed,expected,lag,digest)==("interpret",HISTORY,HISTORY,0,binding[0][2])
                    and type(effective) is int and effective>=tenth.deferred.CAP+HOLD
                    and tenth.datetime.fromisoformat(stamp).utcoffset() is not None,"observation_invalid")
            require(not n or db.execute("SELECT stage,request_hash,quote_time FROM journal").fetchall()==[("interpret",digest,stamp)],"observation_journal_mismatch")
        require(db.execute("SELECT COUNT(*) FROM journal JOIN calls USING(id) WHERE reserved=?",(HOLD,)).fetchone()==(n,),"reservation_changed")
        spent,reserved=db.execute("SELECT COALESCE(SUM(actual),0),COALESCE(SUM(CASE WHEN actual IS NULL THEN reserved ELSE 0 END),0) FROM calls").fetchone()
        require(spent>=HISTORY and reserved in (HOLD,2*HOLD),"historical_hold_changed")
        db.rollback()
    durable._check_file(root/gate.LOCK)
    review._no_sidecars(path)
    require(fp==review._fingerprint(path),"source_changed")
    return dict(schema_version=11,case=binding[0][0],packet_sha256=binding[0][1],request_sha256=binding[0][2],
                scope_state=state,scope_stopped=bool(stopped),journal_rows=n,post_markers=markers,
                spent_nano_usd=spent,reserved_nano_usd=reserved,historical_hold_nano_usd=HOLD,
                query_reserved_nano_usd=reserved-HOLD,mcp_attempt_markers=0,stopped=True),nonce,binding[0]


def inspect(root):
    return _inspect(root)[0]


def migrate(root,case,confirmation):
    require(confirmation==MIGRATE+" "+case,"confirmation_missing")
    binding,_=runner.request(case)
    root=tenth.checked_root(root)
    p,b=root/gate.DATABASE,root/BACKUP
    with _lock(root):
        require(inspect(root)["schema_version"]==10,"migration_already_consumed")
        before=review._fingerprint(p)
        out=os.open(b,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
        os.close(out)
        with closing(_read(p)) as src:
            src.execute("BEGIN")
            rows=_v10(src,root)
            deadline=monotonic()+10
            def progress(status,remaining,total):
                require(monotonic()<deadline and 0<=total<=review.MAX_LEDGER_BYTES//512,"backup_deadline")
            with closing(sqlite3.connect(b,timeout=2)) as dst:
                src.backup(dst,pages=32,progress=progress,sleep=.05)
            src.rollback()
        with closing(_read(b)) as saved:
            require(_v10(saved,root)==rows,"backup_mismatch")
        with open(b,"rb") as stream: os.fsync(stream.fileno())
        dfd=os.open(root,os.O_RDONLY|os.O_DIRECTORY)
        try: os.fsync(dfd)
        finally: os.close(dfd)
        require(before==review._fingerprint(p),"source_changed")
        ledger=object.__new__(Budget)
        ledger.path=p
        with ledger.transaction() as db:
            require(_v10(db,root)==rows,"source_changed")
            schema=db.execute("SELECT sql FROM sqlite_master WHERE name='query_scope'").fetchone()[0]
            for name in tenth.TRIGGERS: db.execute("DROP TRIGGER "+name)
            for t in ARCHIVE: db.execute(f"ALTER TABLE {t} RENAME TO {t}_tenth")
            durable.accounting.initialize_journal(db)
            db.execute(tenth.OBS_SCHEMA)
            for sql in tenth.LOCAL_SCHEMAS.values(): db.execute(sql)
            db.execute(schema)
            db.execute("INSERT INTO query_scope VALUES(1,?,'fresh',1,NULL,NULL,NULL,'candidate-labels')",(uuid4().hex,))
            db.execute(BINDING_SCHEMA)
            db.execute("INSERT INTO semantic_case_binding VALUES(?,?,?)",binding)
            for sql in TRIGGERS.values(): db.execute(sql)
            db.execute("PRAGMA user_version=11")
            require(_rows(db,"calls")==rows["calls"] and all(_rows(db,t+"_tenth")==rows[t] for t in ARCHIVE),"archive_mismatch")
            require(all(_rows(db,t)==rows[t] for t in rows if t not in (*ARCHIVE,"calls","control")),"earlier_archive_changed")
            durable._integrity(db)
        return inspect(root)


@dataclass(frozen=True)
class Permission:
    binding: tuple
    observed_at: object
    expires_at: object
    deadline: float


def consent(case):
    return "AUTORIZO EVALUACION "+case+" 0.0015 USD 180 S Y RIESGO RESIDUAL"


def permission(case,observed,mono,answer):
    require(answer==consent(case) and 0<=(first.utc()-observed).total_seconds()<60
            and 0<=monotonic()-mono<60,"authorization_missing")
    return Permission(runner.request(case)[0],observed,observed+timedelta(seconds=180),mono+180)


class Lease(tenth.TenthLease):
    schema_version=11

    def __init__(self,root,permit=None):
        state,nonce,binding=_inspect(root)
        require(state["schema_version"]==11,"migration_required")
        grant=permit is not None
        if grant:
            require(type(permit) is Permission and permit.binding==binding and tenth.time_left(permit)>0
                    and state["scope_state"]=="fresh" and state["spent_nano_usd"]==HISTORY
                    and state["reserved_nano_usd"]==HOLD,"scope_not_fresh_or_case_mismatch")
        else:
            require(state["scope_state"] in ("closed","active"),"no_consumed_scope")
        self.binding=binding
        self.permit,self.stage_deadline,self.stage_quote_at=permit,None,None
        self.stage_ticket=None
        tenth.adapted.AdaptedLease.__init__(self,root,nonce,grant=grant,accept_residual=grant)

    def observe(self,stage,payloads,stamp,digest):
        with self.mutex:
            self._owned()
            require(self.active and self.stage_ticket is None and stage=="interpret" and digest==self.binding[2],"case_or_ticket")
            with self.budget.transaction() as db:
                require(not self.engine._stopped(db) and _rows(db,BINDING)==[self.binding] and not _rows(db,tenth.OBS_TABLE)
                        and not _rows(db,"journal"),"scope_or_observation")
                require(db.execute("SELECT COALESCE(SUM(actual),0) FROM calls").fetchone()==(HISTORY,),"checkpoint_mismatch")
                a=tenth.deferred.assess(payloads,HISTORY,[],HISTORY)
                if not a["accepted"] or not a["aggregate_exact"]:
                    return a,None
                q=Quote(plan.MODEL,"0.03","0.20","0.00072",
                    tenth.deferred.decimal_nano(a["conservative_key_remaining_nano_usd"]),"0.10",stamp,True)
                require(bounds(q,16000,1500)[0]==HOLD,"unexpected_reservation")
                db.execute("INSERT INTO aggregate_observation VALUES(?,?,?,?,?,?,?)",
                    (stage,HISTORY,HISTORY,0,a["conservative_key_remaining_nano_usd"],digest,stamp.isoformat()))
            self.stage_ticket=(stage,q,digest)
            return a,q

    def record_completion(self,rid,completion,**kwargs):
        with self.mutex:
            self._owned()
            gen=completion.get("id") if type(completion) is dict else None
            if type(gen) is str:
                with self.budget.transaction() as db:
                    require(not db.execute(" UNION ALL ".join("SELECT 1 FROM journal_"+s+" WHERE gen=?" for s in SUFFIXES),(gen,)*len(SUFFIXES)).fetchone(),"historical_generation_replayed")
            return super().record_completion(rid,completion,**kwargs)

    def mcp_attempt(self,*args):
        raise BudgetDenied("mcp_forbidden")

    def local_complete(self,*args):
        raise BudgetDenied("mcp_forbidden")


def run(root,permit,key,*,factory=verified_connection,refresh=tenth.refresh,pause=sleep):
    root=tenth.checked_root(root)
    production=root==PRIVATE
    require(type(permit) is Permission,"permission_required")
    require((production and factory is verified_connection and refresh is tenth.refresh and pause is sleep and key!="fixture-not-a-key")
            or (not production and type(factory) is tenth.integration.ScriptedWire and key=="fixture-not-a-key"),"transport_mismatch")
    case,packet_hash,digest=permit.binding
    binding,body=runner.request(case)
    require(binding==permit.binding,"case_binding_changed")
    trace=[]
    result=dict(status="blocked",reason="metadata_denied",semantic_match=False,contract_valid=False)
    assessment=None
    with Lease(root,permit) as lease:
        try:
            payloads,stamp,mono=refresh(key,permit)
            assessment,q=lease.observe("interpret",payloads,stamp,digest)
            left=min(tenth.time_left(permit),60-(monotonic()-mono),60-(first.utc()-stamp).total_seconds())
            require(q is not None and left>=tenth.timing.ADMISSION_SECONDS,"metadata_or_window_denied")
            lease.stage_deadline=monotonic()+left
            lease.stage_quote_at=stamp
            protocol=tenth.DeferredHTTP(lease=lease,permit=permit,trace=trace,factory=factory,key=key,
                        deadline=lease.stage_deadline,digest=digest,pause=pause)
            result=runner._evaluate_once(case,body,digest,lease,protocol,q)
        except (BudgetDenied,ProviderError,OSError,ValueError,TypeError,KeyError,sqlite3.Error):
            result["reason"]="metadata_or_window_denied"
    state=inspect(root)
    require(state["scope_state"]=="closed" and state["scope_stopped"],"scope_not_closed")
    return dict(version=VERSION,mode="private-semantic-evaluation" if production else "offline-production-rehearsal",
                case=case,packet_sha256=packet_hash,request_sha256=digest,**result,
                ledger=state,post_attempt_markers=state["post_markers"],real_mcp_calls=0,
                query_spent_nano_usd=state["spent_nano_usd"]-HISTORY,metadata_assessment=assessment,
                generation_lookup_trace=trace,plan_released=False,proposal_retained=False,
                final_aggregate_matches_confirmed=False,maximum_real_cost_verified=False,exact_route_verified=False,
                no_further_spending_authorized=True,spending_authorized=False,live_ready=False)


def audit(root,lookup):
    root=tenth.checked_root(root)
    with _lock(root):
        state=inspect(root)
        require(state["schema_version"]==11 and state["scope_state"]=="closed","closed_scope_required")
        fp=review._fingerprint(root/gate.DATABASE)
        data=key_summary(lookup())
        require(data["is_management_key"] is False and data["is_provisioning_key"] is False
                and data["limit_reset"] is None and 0<dollars(data["limit_usd"])<=2,"unexpected_key")
        usage=dollars(data["usage_usd"])*NANO
        require(usage.denominator==1,"usage_sub_nano")
        observed=int(usage)
        expected=state["spent_nano_usd"]
        with closing(_read(root/gate.DATABASE)) as db:
            rows=tenth._journal(db)
        exact_costs=all(r[2] is not None and r[3] is not None and Fraction(r[3])*NANO==r[2] for r in rows)
        relation=("pending_or_unverified_cost" if state["query_reserved_nano_usd"] or not exact_costs
                  else "exact_confirmed_total" if observed==expected
                  else "confirmed_prefix_lag" if observed==HISTORY else "unexpected_usage")
        review._no_sidecars(root/gate.DATABASE)
        require(fp==review._fingerprint(root/gate.DATABASE),"ledger_changed")
        return dict(status="audited_stopped",mode="terminal-key-get-only",ledger=state,
                    observed_usage_nano_usd=observed,confirmed_spent_nano_usd=expected,
                    relation=relation,delta_nano_usd=observed-expected,
                    final_aggregate_matches_confirmed=relation=="exact_confirmed_total",
                    historical_hold_released=False,reservation_release_authorized=False,
                    post_attempts=0,spending_authorized=False,live_ready=False,ledger_unchanged=True)


def _audit_key(key):
    with wall_deadline(MAX_TIMEOUT):
        return get_json("key",key,connection_factory=verified_connection)


def execute(case):
    state=inspect(PRIVATE)
    require(state["schema_version"]==11 and state["case"]==case and state["scope_state"]=="fresh","scope_not_fresh_or_case_mismatch")
    require(sys.stdin.isatty() and sys.stdout.isatty(),"interactive_required")
    directory=PRIVATE/"f4-4d45a2"
    directory.mkdir(mode=0o700,exist_ok=True)
    private_directory(directory)
    require(not os.path.lexists(directory/"f4-4d3-results.json"),"report_exists")
    print("EVALUACION SEMANTICA INDIVIDUAL",case,plan.case_data(case)[0]["question"])
    print("1 POST, 0 MCP, reserva local 0,0015 USD; 180 s. No máximo de factura garantizado.")
    print("Comprueba AHORA workspace, saldo >=0,10 USD, clave dedicada <=2 USD sin renovación,"
          " sin BYOK, autorrecarga, prestaciones de pago ni concurrencia. Mantén condiciones durante 180 s.")
    print("Aceptas null/ausencias acotadas NO como cero, reserva histórica incierta 0,0015 USD,"
          " ruta exacta, límite preventivo de entrada y tarifas adicionales no garantizados."
          " Coincidencia de agregado no prueba ausencia de concurrencia. No repetir POST.")
    observed,mono=first.utc(),monotonic()
    p=permission(case,observed,mono,input("Escribe "+consent(case)+": "))
    key=read_key(PRIVATE/"openrouter.key")
    result=run(PRIVATE,p,key)
    try:
        result["final_audit"]=audit(PRIVATE,lambda:_audit_key(key))
        result["final_aggregate_matches_confirmed"]=result["final_audit"]["final_aggregate_matches_confirmed"]
        result["aggregate_verified"]=result["final_aggregate_matches_confirmed"]
    except (OSError,ValueError,TypeError,KeyError,sqlite3.Error,BudgetDenied,ProviderError,ZeroDivisionError):
        result["final_audit_unavailable"]=True
    if result["status"]=="matched_stopped" and not result["final_aggregate_matches_confirmed"]:
        result.update(status="awaiting_audit",reason="aggregate_not_exact")
    try: result["report_saved"]=str(first._save_report(directory,result))
    except (OSError,ValueError,TypeError): result["report_save_failed"]=True
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version",action="version",version=VERSION)
    g=parser.add_mutually_exclusive_group(required=True)
    g.add_argument("--inspect",action="store_true")
    g.add_argument("--migrate",choices=plan.PILOT)
    g.add_argument("--execute",choices=plan.PILOT)
    g.add_argument("--recover",action="store_true")
    g.add_argument("--audit",action="store_true")
    args=parser.parse_args()
    try:
        if args.execute: result=execute(args.execute)
        elif args.recover:
            result=first._recover(PRIVATE,lookup=lambda identifier:first._lookup(read_key(PRIVATE/"openrouter.key"),identifier),lease_factory=Lease)
        elif args.audit: result=audit(PRIVATE,tenth.audit_key)
        else:
            if args.migrate:
                require(sys.stdin.isatty(),"interactive_required")
                print("Conserva diez diarios y la reserva incierta; no autoriza gasto.")
                state=migrate(PRIVATE,args.migrate,input("Escribe "+MIGRATE+" "+args.migrate+": "))
            else: state=inspect(PRIVATE)
            result=dict(status="migrated_stopped" if args.migrate else "inspected",ledger=state,
                        network_calls=0,spending_authorized=False,live_ready=False)
    except (OSError,ValueError,TypeError,KeyError,sqlite3.Error,BudgetDenied,ProviderError,ContractError,EOFError,KeyboardInterrupt,ZeroDivisionError):
        print(json.dumps(dict(status="blocked_or_interrupted",next="inspect_ledger_do_not_repeat_execute",
                              spending_authorized=False,live_ready=False),indent=2))
        return 1
    print(json.dumps(dict(version=VERSION,**{k:v for k,v in result.items() if k!="version"}),indent=2))
    return int(result["status"] not in ("matched_stopped","inspected","migrated_stopped","nothing_pending","settled_stopped","audited_stopped"))


if __name__=="__main__":
    raise SystemExit(main())
