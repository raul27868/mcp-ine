"""D.4.5A.4: successive private permissions, one closed and audited case at a time."""
import argparse
from contextlib import closing
from fractions import Fraction
import json
import os
import sqlite3
import sys
from time import monotonic, sleep
from uuid import uuid4

from backend.config import read_key, private_directory
from backend.llm.agent_transport import verified_connection
from backend.llm.openrouter import ProviderError, key_summary
from backend.llm.metadata_policy import NULLABLE_NONREQUESTED
from backend.security.budget import Budget, BudgetDenied
from backend.security.pricing import dollars, NANO
from backend.security.preflight import Quote, bounds
from backend.agent.contracts import ContractError
from experiments import agent_semantic_live as live
from experiments import agent_semantic_runner as runner
from experiments import agent_real_evaluation_plan as plan

VERSION="0.1.0"
PRIVATE=live.PRIVATE
HOLD=live.HOLD
ORDER=plan.PILOT
PREPARE="PREPARAR SIGUIENTE EVALUACION SIN GASTO"
tenth, durable, first, gate, review = live.tenth,live.durable,live.first,live.gate,live.review
require, _read = live.require,live._read
BINDING=live.BINDING
TRANSITION="semantic_transition"
TRANSITION_SCHEMA="CREATE TABLE semantic_transition(previous_case TEXT NOT NULL, observed_nano_usd INTEGER NOT NULL, audited_at TEXT NOT NULL, backup_sha256 TEXT NOT NULL)"
ARCHIVE=(*live.ARCHIVE,BINDING)


def _backup(root,case):
    require(case in ORDER,"unknown_case")
    return root/("budget-semantic-"+case.lower()+".sqlite")


def _archive(case):
    return (*ARCHIVE,TRANSITION) if case!=ORDER[0] else ARCHIVE


def _tables(index):
    return sorted((*live.tables(),TRANSITION,*(t+"_"+c.lower() for c in ORDER[:index] for t in _archive(c))))


def _triggers(index):
    out=dict(live.TRIGGERS)
    for t in (TRANSITION,*(t+"_"+c.lower() for c in ORDER[:index] for t in _archive(c))):
        for action in ("UPDATE","DELETE","INSERT"):
            name=t+"_"+action.lower()+"_immutable"
            out[name]=f"CREATE TRIGGER {name} BEFORE {action} ON {t} BEGIN SELECT RAISE(ABORT,'historical archive immutable'); END"
    return out


def _rows(db,t):
    if t.startswith(BINDING) or t.startswith(TRANSITION):
        return db.execute("SELECT * FROM "+t+" ORDER BY rowid").fetchall()
    return live._rows(db,t)


def _all(db,ts):
    return {t:_rows(db,t) for t in ts}


def _confirmed(db,state,baseline):
    require(state["scope_state"]=="closed" and state["scope_stopped"] and state["journal_rows"]==state["post_markers"]==1
            and state["query_reserved_nano_usd"]==0 and state["reserved_nano_usd"]==HOLD,"prior_scope_not_settled")
    rows=tenth._journal(db)
    require(len(rows)==1 and rows[0][0]=="interpret","prior_journal")
    row=rows[0]
    if row[1]=="settled":
        cost=tenth._confirmed(row)
    else:
        _,settlement,cost,anchor,gen,identity,semantic,prompt,output,_,_=row
        require(state["schema_version"]==12 and state["case"] in ORDER[1:]
                and settlement=="settled_stopped" and identity==1 and semantic==0,
                "unconfirmed_prior_call")
        require(type(cost) is int and cost>=0 and anchor is not None
                and Fraction(anchor)*NANO==cost and gen is not None
                and type(prompt) is int and 0<prompt<=16000
                and type(output) is int and 0<output<=1500,"unconfirmed_prior_call")
        tenth.generation_id(gen)
        raw,=db.execute("SELECT issues FROM journal").fetchone()
        try:
            issues=json.loads(raw)
        except (ValueError,TypeError):
            raise BudgetDenied("unconfirmed_prior_issues") from None
        warnings={"warning:cache_write_usage_unverified",
                  *("warning:nullable_nonrequested_unverified:"+key for key in NULLABLE_NONREQUESTED)}
        require(type(issues) is list and all(type(x) is str for x in issues)
                and issues.count("invalid_proposal_or_usage")==1
                and all(x=="invalid_proposal_or_usage" or x in warnings for x in issues),
                "unconfirmed_prior_issues")
    require(cost<=HOLD and state["spent_nano_usd"]==baseline+cost
            and db.execute("SELECT COUNT(*) FROM journal JOIN calls USING(id) WHERE attempted IS NOT NULL AND completion_at IS NOT NULL AND settled_at IS NOT NULL").fetchone()==(1,),"prior_cost_or_markers")
    return cost


def _inspect(root,*,snapshot=None):
    """Read-only chain verification. Each successive snapshot must preserve the previous rows."""
    root=tenth.checked_root(root)
    path=root/gate.DATABASE if snapshot is None else _backup(root,snapshot)
    review._no_sidecars(path)
    fp=review._fingerprint(path)
    with closing(_read(path)) as db:
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        version=db.execute("PRAGMA user_version").fetchone()[0]
        if version==11:
            require(snapshot in (None,"Q01"),"wrong_snapshot")
            state,nonce,binding=live._inspect(root,_q01_backup=snapshot=="Q01")
            require(state["case"]=="Q01","first_case_required")
            require(_confirmed(db,state,live.HISTORY)==51360 and state["spent_nano_usd"]==673104,"q01_result_changed")
            rows=_all(db,live.tables())
            baseline=live.HISTORY
            index=0
            previous_results=[]
        else:
            require(version==12,"wrong_version")
            binding_rows=_rows(db,BINDING)
            require(len(binding_rows)==1 and binding_rows[0][0] in ORDER[1:],"invalid_case")
            binding=binding_rows[0]
            case=binding[0]
            index=ORDER.index(case)
            require(snapshot in (None,case) and binding==runner.request(case)[0],"case_binding_changed")
            tenth._schema(db,12,_tables(index),_triggers(index))
            for table,sql in ((BINDING,live.BINDING_SCHEMA),(TRANSITION,TRANSITION_SCHEMA)):
                require(db.execute("SELECT sql FROM sqlite_master WHERE name=?",(table,)).fetchone()==(sql,),"binding_schema_changed")
            prev=ORDER[index-1]
            prior_path=_backup(root,prev)
            prior_fp=review._fingerprint(prior_path)
            prior,_,_,prior_rows,prior_baseline,_=_inspect(root,snapshot=prev)
            with closing(_read(prior_path)) as saved:
                _confirmed(saved,prior,prior_baseline)
            require(prior_fp==review._fingerprint(prior_path),"backup_changed")
            baseline=prior["spent_nano_usd"]
            receipt=_rows(db,TRANSITION)
            require(len(receipt)==1 and receipt[0][:2]==(prev,baseline)
                    and receipt[0][3]==prior_fp[-1].hex()
                    and tenth.datetime.fromisoformat(receipt[0][2]).utcoffset() is not None,"transition_receipt_changed")
            previous_results=[dict(item) for item in prior["case_results"]]
            previous_results[-1]["aggregate_audited_for_transition"]=True
            archived=_archive(prev)
            require(all(_rows(db,t+"_"+prev.lower())==prior_rows[t] for t in archived),"previous_archive_changed")
            require(all(_rows(db,t)==prior_rows[t] for t in prior_rows if t not in (*archived,"calls","control")),"earlier_archive_changed")
            require(db.execute("SELECT * FROM calls WHERE id NOT IN (SELECT id FROM journal) ORDER BY id").fetchall()==prior_rows["calls"],"history_changed")
            nonce,scope,stopped,kind=db.execute("SELECT nonce,state,stopped,route_kind FROM query_scope WHERE id=1").fetchone()
            require(type(nonce) is str and len(nonce)==32 and kind=="candidate-labels" and scope in ("fresh","active","closed")
                    and stopped in (0,1) and (scope=="active" or stopped==1),"scope_invalid")
            n,markers=db.execute("SELECT COUNT(*),COUNT(attempted) FROM journal").fetchone()
            require(n<=1 and (scope!="fresh" or n==0) and db.execute("SELECT COUNT(*) FROM journal JOIN calls USING(id)").fetchone()==(n,),"journal_invalid")
            suffixes=(*live.SUFFIXES,*(c.lower() for c in ORDER[:index]))
            require(not db.execute("SELECT 1 FROM journal WHERE gen IN ("+" UNION ".join("SELECT gen FROM journal_"+s for s in suffixes)+")").fetchone(),"historical_generation_replayed")
            require(all(not _rows(db,t) for t in tenth.LOCAL_TABLES),"mcp_forbidden")
            obs=_rows(db,tenth.OBS_TABLE)
            require(n<=len(obs)<=1 and (scope!="fresh" or not obs),"observation_count")
            if obs:
                stage,observed,expected,lag,effective,digest,stamp=obs[0]
                require((stage,observed,expected,lag,digest)==("interpret",baseline,baseline,0,binding[2])
                        and type(effective) is int and effective>=tenth.deferred.CAP+HOLD
                        and tenth.datetime.fromisoformat(stamp).utcoffset() is not None,"observation_invalid")
                require(not n or db.execute("SELECT stage,request_hash,quote_time FROM journal").fetchall()==[("interpret",digest,stamp)],"observation_journal_mismatch")
            require(db.execute("SELECT COUNT(*) FROM journal JOIN calls USING(id) WHERE reserved=?",(HOLD,)).fetchone()==(n,),"reservation_changed")
            spent,reserved=db.execute("SELECT COALESCE(SUM(actual),0),COALESCE(SUM(CASE WHEN actual IS NULL THEN reserved ELSE 0 END),0) FROM calls").fetchone()
            require(spent>=baseline and reserved in (HOLD,2*HOLD),"historical_hold_changed")
            state=dict(schema_version=12,case=case,packet_sha256=binding[1],request_sha256=binding[2],
                       scope_state=scope,scope_stopped=bool(stopped),journal_rows=n,post_markers=markers,
                       spent_nano_usd=spent,reserved_nano_usd=reserved,historical_hold_nano_usd=HOLD,
                       query_reserved_nano_usd=reserved-HOLD,mcp_attempt_markers=0,stopped=True)
            rows=_all(db,_tables(index))
        current=tenth._journal(db)
        case_result=dict(case=binding[0],scope_state=state["scope_state"],
                         settlement=current[0][1] if current else None,
                         journal_semantic_accepted=current[0][6]==1 if current else None,
                         query_spent_nano_usd=state["spent_nano_usd"]-baseline,
                         aggregate_audited_for_transition=False)
        db.rollback()
    durable._check_file(root/gate.LOCK)
    review._no_sidecars(path)
    require(fp==review._fingerprint(path),"source_changed")
    state=dict(state,baseline_nano_usd=baseline,archived_cases=list(ORDER[:index]),
               next_case=ORDER[index+1] if index+1<len(ORDER) else None,
               case_results=previous_results+[case_result])
    return state,nonce,binding,rows,baseline,index


def inspect(root):
    return _inspect(root)[0]


def _audit_locked(root,lookup,state,baseline):
    require(state["scope_state"]=="closed","closed_scope_required")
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
              else "confirmed_prefix_lag" if observed==baseline else "unexpected_usage")
    review._no_sidecars(root/gate.DATABASE)
    require(fp==review._fingerprint(root/gate.DATABASE),"ledger_changed")
    return dict(status="audited_stopped",mode="terminal-key-get-only",ledger=state,
                observed_usage_nano_usd=observed,confirmed_spent_nano_usd=expected,
                relation=relation,delta_nano_usd=observed-expected,
                final_aggregate_matches_confirmed=relation=="exact_confirmed_total",
                historical_hold_released=False,reservation_release_authorized=False,
                post_attempts=0,spending_authorized=False,live_ready=False,ledger_unchanged=True)


def audit(root,lookup):
    with live._lock(root):
        state,_,_,_,baseline,_=_inspect(root)
        return _audit_locked(root,lookup,state,baseline)


def _live_key_lookup():
    return live._audit_key(read_key(PRIVATE/"openrouter.key"))


def prepare(root,case,confirmation,lookup=None):
    require(confirmation==PREPARE+" "+case and case in ORDER[1:],"confirmation_missing")
    binding,_=runner.request(case)
    root=tenth.checked_root(root)
    if root==PRIVATE:
        require(lookup is None,"production_audit_required")
        lookup=_live_key_lookup
    else: require(callable(lookup),"fixture_audit_required")
    p=root/gate.DATABASE
    with live._lock(root):
        state,_,_,rows,baseline,index=_inspect(root)
        require(state["next_case"]==case,"next_case_required")
        with closing(_read(p)) as db:
            _confirmed(db,state,baseline)
        before=review._fingerprint(p)
        receipt=_audit_locked(root,lookup,state,baseline)
        require(receipt["final_aggregate_matches_confirmed"],"prior_aggregate_not_exact")
        stamp=first.utc().isoformat()
        prev=state["case"]
        b=_backup(root,prev)
        fd=os.open(b,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
        os.close(fd)
        with closing(_read(p)) as src:
            src.execute("BEGIN")
            require(_all(src,rows)==rows,"source_changed")
            deadline=monotonic()+10
            def progress(status,remaining,total):
                require(monotonic()<deadline and 0<=total<=review.MAX_LEDGER_BYTES//512,"backup_deadline")
            with closing(sqlite3.connect(b,timeout=2)) as dst:
                src.backup(dst,pages=32,progress=progress,sleep=.05)
            src.rollback()
        prior,_,_,saved_rows,_,_=_inspect(root,snapshot=prev)
        require(prior==state and saved_rows==rows,"backup_mismatch")
        with open(b,"rb") as stream: os.fsync(stream.fileno())
        dfd=os.open(root,os.O_RDONLY|os.O_DIRECTORY)
        try: os.fsync(dfd)
        finally: os.close(dfd)
        digest=review._fingerprint(b)[-1].hex()
        require(before==review._fingerprint(p),"source_changed")
        ledger=object.__new__(Budget); ledger.path=p
        with ledger.transaction() as db:
            require(_all(db,rows)==rows,"source_changed")
            schema=db.execute("SELECT sql FROM sqlite_master WHERE name='query_scope'").fetchone()[0]
            triggers=live.TRIGGERS if index==0 else _triggers(index)
            for name in triggers: db.execute("DROP TRIGGER "+name)
            for t in _archive(prev): db.execute(f"ALTER TABLE {t} RENAME TO {t}_{prev.lower()}")
            durable.accounting.initialize_journal(db)
            db.execute(tenth.OBS_SCHEMA)
            for sql in tenth.LOCAL_SCHEMAS.values(): db.execute(sql)
            db.execute(schema)
            db.execute("INSERT INTO query_scope VALUES(1,?,'fresh',1,NULL,NULL,NULL,'candidate-labels')",(uuid4().hex,))
            db.execute(live.BINDING_SCHEMA)
            db.execute("INSERT INTO semantic_case_binding VALUES(?,?,?)",binding)
            db.execute(TRANSITION_SCHEMA)
            db.execute("INSERT INTO semantic_transition VALUES(?,?,?,?)",(prev,state["spent_nano_usd"],stamp,digest))
            for sql in _triggers(index+1).values(): db.execute(sql)
            db.execute("PRAGMA user_version=12")
            require(_rows(db,"calls")==rows["calls"] and all(_rows(db,t+"_"+prev.lower())==rows[t] for t in _archive(prev)),"archive_mismatch")
            require(all(_rows(db,t)==rows[t] for t in rows if t not in (*_archive(prev),"calls","control")),"earlier_archive_changed")
            durable._integrity(db)
        return inspect(root)


class Lease(live.Lease):
    schema_version=12

    def __init__(self,root,permit=None):
        state,nonce,binding,_,baseline,index=_inspect(root)
        require(state["schema_version"]==12,"migration_required")
        grant=permit is not None
        if grant:
            require(type(permit) is live.Permission and permit.binding==binding and tenth.time_left(permit)>0
                    and state["scope_state"]=="fresh" and state["spent_nano_usd"]==baseline
                    and state["reserved_nano_usd"]==HOLD,"scope_not_fresh_or_case_mismatch")
        else: require(state["scope_state"] in ("closed","active"),"no_consumed_scope")
        self.binding,self.baseline,self.index=binding,baseline,index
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
                require(db.execute("SELECT COALESCE(SUM(actual),0) FROM calls").fetchone()==(self.baseline,),"checkpoint_mismatch")
                a=tenth.deferred.assess(payloads,self.baseline,[],self.baseline)
                if not a["accepted"] or not a["aggregate_exact"]: return a,None
                q=Quote(plan.MODEL,"0.03","0.20","0.00072",
                    tenth.deferred.decimal_nano(a["conservative_key_remaining_nano_usd"]),"0.10",stamp,True)
                require(bounds(q,16000,1500)[0]==HOLD,"unexpected_reservation")
                db.execute("INSERT INTO aggregate_observation VALUES(?,?,?,?,?,?,?)",
                    (stage,self.baseline,self.baseline,0,a["conservative_key_remaining_nano_usd"],digest,stamp.isoformat()))
            self.stage_ticket=(stage,q,digest)
            return a,q

    def record_completion(self,rid,completion,**kwargs):
        with self.mutex:
            self._owned()
            gen=completion.get("id") if type(completion) is dict else None
            if type(gen) is str:
                suffixes=tuple(c.lower() for c in ORDER[:self.index])
                with self.budget.transaction() as db:
                    require(not db.execute(" UNION ALL ".join("SELECT 1 FROM journal_"+s+" WHERE gen=?" for s in suffixes),(gen,)*len(suffixes)).fetchone(),"historical_generation_replayed")
            return super().record_completion(rid,completion,**kwargs)


def run(root,permit,key,*,factory=verified_connection,refresh=tenth.refresh,pause=sleep):
    root=tenth.checked_root(root)
    production=root==PRIVATE
    require(type(permit) is live.Permission,"permission_required")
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
    return dict(version=VERSION,mode="private-semantic-sequence" if production else "offline-sequence-rehearsal",
                case=case,packet_sha256=packet_hash,request_sha256=digest,**result,
                ledger=state,post_attempt_markers=state["post_markers"],real_mcp_calls=0,
                query_spent_nano_usd=state["spent_nano_usd"]-state["baseline_nano_usd"],metadata_assessment=assessment,
                generation_lookup_trace=trace,plan_released=False,proposal_retained=False,
                final_aggregate_matches_confirmed=False,maximum_real_cost_verified=False,exact_route_verified=False,
                no_further_spending_authorized=True,spending_authorized=False,live_ready=False)


def execute(case):
    state=inspect(PRIVATE)
    require(state["schema_version"]==12 and state["case"]==case and state["scope_state"]=="fresh","scope_not_fresh_or_case_mismatch")
    require(sys.stdin.isatty() and sys.stdout.isatty(),"interactive_required")
    directory=PRIVATE/("f4-4d45a4-"+case.lower())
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
    p=live.permission(case,observed,mono,input("Escribe "+live.consent(case)+": "))
    key=read_key(PRIVATE/"openrouter.key")
    result=run(PRIVATE,p,key)
    try:
        result["final_audit"]=audit(PRIVATE,lambda:live._audit_key(key))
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
    g.add_argument("--prepare",choices=ORDER[1:])
    g.add_argument("--execute",choices=ORDER[1:])
    g.add_argument("--recover",action="store_true")
    g.add_argument("--audit",action="store_true")
    args=parser.parse_args()
    def key_lookup(): return live._audit_key(read_key(PRIVATE/"openrouter.key"))
    try:
        if args.execute: result=execute(args.execute)
        elif args.recover:
            result=first._recover(PRIVATE,lookup=lambda identifier:first._lookup(read_key(PRIVATE/"openrouter.key"),identifier),lease_factory=Lease)
        elif args.audit: result=audit(PRIVATE,key_lookup)
        elif args.prepare:
            require(sys.stdin.isatty(),"interactive_required")
            print("Auditoría GET, archivo del caso anterior, nuevo permiso detenido. No autoriza gasto.")
            state=prepare(PRIVATE,args.prepare,input("Escribe "+PREPARE+" "+args.prepare+": "))
            result=dict(status="prepared_stopped",ledger=state,network_calls=1,post_attempts=0,spending_authorized=False,live_ready=False)
        else:
            result=dict(status="inspected",ledger=inspect(PRIVATE),network_calls=0,spending_authorized=False,live_ready=False)
    except (OSError,ValueError,TypeError,KeyError,sqlite3.Error,BudgetDenied,ProviderError,ContractError,EOFError,KeyboardInterrupt,ZeroDivisionError):
        print(json.dumps(dict(status="blocked_or_interrupted",next="inspect_ledger_do_not_repeat_execute",
                              spending_authorized=False,live_ready=False),indent=2))
        return 1
    print(json.dumps(dict(version=VERSION,**{k:v for k,v in result.items() if k!="version"}),indent=2))
    return int(result["status"] not in ("matched_stopped","inspected","prepared_stopped","nothing_pending","settled_stopped","audited_stopped"))


if __name__=="__main__":
    raise SystemExit(main())
