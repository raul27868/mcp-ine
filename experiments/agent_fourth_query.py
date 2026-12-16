"""D.3.7: fourth independent, private one-shot scope; no public LIVE."""
import argparse
import asyncio
from contextlib import closing
from dataclasses import dataclass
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
from backend.llm.agent_transport import verified_connection, generation_id
from backend.security.pricing import NANO
from experiments.agent_delegated_contracts import PROFILE, DelegatedSession
from backend.agent.llm_adapter import AdapterError
from backend.llm.openrouter import ProviderError
from backend.security.budget import Budget, BudgetDenied
from experiments import agent_first_query as first
from experiments import agent_production_gate as gate
from experiments import agent_production_rehearsal as review
from experiments import agent_third_query as third
from experiments import agent_semantic_policy as policy
from experiments import agent_durable_query as durable
from experiments import agent_metadata_adaptation as adapted
from experiments import agent_wire_integration as integration

VERSION = "0.1.0"
PRIVATE = gate.PRIVATE
HISTORY = 111960
BACKUP = "budget-f4-4d3-fourth-backup.sqlite"
ARCHIVE = ("journal", "query_policy", "query_scope")
MIGRATE = "PREPARAR CUARTO PERMISO SIN GASTO"
CONSENT = "AUTORIZO CUARTA CONSULTA 0.01 USD Y METADATOS NULOS NO VERIFICADOS"
require = gate.require


def _rows(db, table):
    return db.execute(f"SELECT * FROM {table} ORDER BY id").fetchall()


def _read(path):
    return sqlite3.connect(path.as_uri()+"?mode=ro",uri=True,timeout=2)


def _older_history(root):
    path=root/third.BACKUP
    before=review._fingerprint(path)
    review._no_sidecars(path)
    with closing(_read(path)) as db:
        history=third._v2(db,root)
    require(before==review._fingerprint(path),"third_backup_changed")
    return history


def _v3(db,root):
    durable._integrity(db)
    require(db.execute("PRAGMA user_version").fetchone()==(3,), "wrong_version")
    require(db.execute("PRAGMA journal_mode").fetchone()==("delete",), "wrong_journal_mode")
    require(_rows(db,"control")==[(1,1)],"global_stop")
    tables=sorted(("calls","control",*ARCHIVE,*(t+"_first" for t in ARCHIVE),*(t+"_second" for t in ARCHIVE)))
    require(db.execute("SELECT type,name FROM sqlite_master WHERE name NOT LIKE 'sqlite_%' ORDER BY name").fetchall()
            ==[("table",x) for x in tables],"schema_objects")
    calls=_rows(db,"calls")
    require(len(calls)==4 and sorted((r[2],r[3]) for r in calls)==
            [(1500000,33216),(1500000,33792),(1500000,43992),(10000000,960)],"unexpected_history")
    require(db.execute("SELECT state,stopped,route_kind FROM query_scope").fetchall()
            ==[("closed",1,"candidate-labels")],"prior_scope_not_closed")
    row=db.execute("""SELECT j.stage,j.state,c.actual,c.reserved,j.gen,j.cost_fraction,j.identity_ok,j.semantic_ok,
                       j.reported_prompt,j.reported_completion,j.accounted_prompt,j.accounted_completion,
                       j.attempted,j.completion_at,j.settled_at,j.issues
                       FROM journal j JOIN calls c USING(id)""").fetchall()
    require(len(row)==1 and len(_rows(db,"journal"))==1,"prior_journal")
    r=row[0]
    require(r[:4]==("interpret","settled_stopped",43992,1500000) and
            r[6:12]==(1,0,819,169,819,176) and all(v is not None for v in r[12:15])
            and Fraction(r[5])*NANO==43992,"prior_anchor_mismatch")
    generation_id(r[4])
    issues=json.loads(r[15])
    require(type(issues) is list and all(type(x) is str for x in issues) and
            [x for x in issues if not x.startswith("warning:")]==["invalid_proposal_or_usage"],"prior_issues")
    history=_older_history(root)
    require(all(_rows(db,t+"_first")==history[t+"_first"] and _rows(db,t+"_second")==history[t]
                for t in ARCHIVE),"earlier_archive_changed")
    require(db.execute("SELECT * FROM calls WHERE id NOT IN (SELECT id FROM journal) ORDER BY id").fetchall()
            ==history["calls"],"earlier_history_changed")
    require(not db.execute("SELECT 1 FROM journal_first WHERE gen=? UNION ALL SELECT 1 FROM journal_second WHERE gen=?",
                           (r[4],r[4])).fetchone(),"replayed_prior_generation")
    return {t:_rows(db,t) for t in tables}


def prior(root):
    state=third.inspect(root)
    require(state==dict(schema_version=3,scope_state="closed",scope_stopped=True,journal_rows=1,
                        post_markers=1,spent_nano_usd=HISTORY,reserved_nano_usd=0,stopped=True),"unexpected_prior_state")
    path=root/gate.DATABASE
    before=review._fingerprint(path)
    with closing(_read(path)) as db:
        _v3(db,root)
    require(before==review._fingerprint(path),"source_changed")
    return state


def _inspect(root):
    root=private_directory(root)
    p=root/gate.DATABASE
    b=root/BACKUP
    before=review._fingerprint(p)
    review._no_sidecars(p)
    with closing(_read(p)) as db:
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        if db.execute("PRAGMA user_version").fetchone()==(3,):
            return prior(root),None
        require(db.execute("PRAGMA user_version").fetchone()==(4,), "wrong_version")
        durable._integrity(db)
        require(db.execute("PRAGMA journal_mode").fetchone()==("delete",),"wrong_journal_mode")
        require(_rows(db,"control")==[(1,1)],"global_stop")
        expected=sorted(("calls","control",*ARCHIVE,*(t+"_first" for t in ARCHIVE),*(t+"_second" for t in ARCHIVE),*(t+"_third" for t in ARCHIVE)))
        require(db.execute("SELECT type,name FROM sqlite_master WHERE name NOT LIKE 'sqlite_%' ORDER BY name").fetchall()
                ==[("table",x) for x in expected],"schema_objects")
        backup_before=review._fingerprint(b)
        review._no_sidecars(b)
        with closing(_read(b)) as backup:
            history=_v3(backup,root)
        require(backup_before==review._fingerprint(b),"backup_changed")
        require(all(_rows(db,t+"_first")==history[t+"_first"] and _rows(db,t+"_second")==history[t+"_second"]
                    and _rows(db,t+"_third")==history[t] for t in ARCHIVE),"archive_changed")
        old=db.execute("SELECT * FROM calls WHERE id NOT IN (SELECT id FROM journal) ORDER BY id").fetchall()
        require(old==history["calls"],"history_changed")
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
        require(not db.execute("""SELECT 1 FROM journal WHERE gen IN
                      (SELECT gen FROM journal_first UNION SELECT gen FROM journal_second UNION SELECT gen FROM journal_third)""").fetchone(),
                "historical_generation_replayed")
        spent,reserved=db.execute("SELECT COALESCE(SUM(actual),0),COALESCE(SUM(CASE WHEN actual IS NULL THEN reserved ELSE 0 END),0) FROM calls").fetchone()
        db.rollback()
    durable._check_file(root/gate.LOCK)
    review._no_sidecars(p)
    require(before==review._fingerprint(p),"source_changed")
    return dict(schema_version=4,scope_state=state,scope_stopped=bool(stopped),journal_rows=n,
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
            rows=_v3(src,root)
            deadline=monotonic()+10
            def progress(status,remaining,total):
                require(monotonic()<deadline and 0<=total<=review.MAX_LEDGER_BYTES//512,"backup_deadline")
            with closing(sqlite3.connect(b,timeout=2)) as dst:
                src.backup(dst,pages=32,progress=progress,sleep=.05)
            src.rollback()
        with closing(_read(b)) as saved:
            require(_v3(saved,root)==rows,"backup_mismatch")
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
            require(_v3(db,root)==rows,"source_changed")
            schema=db.execute("SELECT sql FROM sqlite_master WHERE name='query_scope'").fetchone()[0]
            for t in ARCHIVE:
                db.execute(f"ALTER TABLE {t} RENAME TO {t}_third")
            durable.accounting.initialize_journal(db)
            db.execute(schema)
            db.execute("INSERT INTO query_scope VALUES (1,?,'fresh',1,NULL,NULL,NULL,'candidate-labels')",(uuid4().hex,))
            db.execute("PRAGMA user_version=4")
            require(_rows(db,"calls")==rows["calls"] and all(_rows(db,t+"_third")==rows[t] and _rows(db,t+"_first")==rows[t+"_first"] and _rows(db,t+"_second")==rows[t+"_second"] for t in ARCHIVE),"archive_mismatch")
            durable._integrity(db)
        return inspect(root)
    finally:
        os.close(fd)


@dataclass(frozen=True)
class FourthPermission(gate.Permission):
    pass

def permission(payloads, observed, started, confirmation):
    require(confirmation==CONSENT,"authorization_missing")
    p=gate._permission(payloads,observed_at=observed,metadata_started_at=started,
                       confirmation=confirmation,expected_confirmation=CONSENT,history=HISTORY)
    return FourthPermission(p.quote,p.expires_at)


class FourthLease(adapted.AdaptedLease):
    schema_version=4
    _paths=staticmethod(gate._ProductionLease._paths)

    def __init__(self,root,permit=None):
        state,nonce=_inspect(root)
        require(state["schema_version"]==4,"migration_required")
        grant=permit is not None
        if grant:
            require(type(permit) is FourthPermission and first.utc()<permit.expires_at and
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
                    require(not db.execute("SELECT 1 FROM journal_first WHERE gen=? UNION ALL SELECT 1 FROM journal_second WHERE gen=? UNION ALL SELECT 1 FROM journal_third WHERE gen=?",(gen,gen,gen)).fetchone(),
                            "historical_generation_replayed")
            return super().record_completion(rid,completion,**kwargs)


class FourthDriver(integration.StageDriver):
    route=adapted.ROUTE
    prompt_profile=PROFILE
    def _new_adapter(self,ctx):
        return DelegatedSession(ctx,first.population.QUESTION,self.route)

    def check_fixed(self,stage,actual,expected,trace):
        diff=policy.differences(stage,actual,expected)
        trace["fixed_query_differences"]=diff
        if diff:
            raise AdapterError("fixed_query_policy")

    def __init__(self,lease,permit,key,*,factory=verified_connection,pause=sleep):
        super().__init__(lease)
        require(isinstance(lease,FourthLease) and type(permit) is FourthPermission,"permission_required")
        self.permit,self.key,self.factory,self.pause=permit,key,factory,pause
        self.deadline=min(self.deadline,monotonic()+(permit.expires_at-first.utc()).total_seconds())

    def protocol(self,stage,raw,digest):
        require(first.utc()<self.permit.expires_at,"permission_expired")
        return adapted.AdaptedHTTP(factory=self.factory,key=self.key,deadline=self.deadline,
                                   digest=digest,pause=self.pause),self.permit.quote


def execute():
    root=PRIVATE
    state=inspect(root)
    require(state["schema_version"]==4 and state["scope_state"]=="fresh" and
            state["spent_nano_usd"]==HISTORY and state["reserved_nano_usd"]==0,"scope_not_fresh")
    require(sys.stdin.isatty() and sys.stdout.isatty(),"interactive_terminal_required")
    args=SimpleNamespace(uv=Path("/opt/mcp-ine/bin/uv"),mcp_dir=Path("/opt/mcp-ine/ine-mcp"),
                         results_dir=root/"f4-4d3-fourth",timeout=15)
    args.results_dir.mkdir(mode=0o700,exist_ok=True)
    private_directory(args.results_dir)
    require(not os.path.lexists(args.results_dir/"f4-4d3-results.json"),"report_exists")
    print("CUARTA consulta fija (perfil delegated-v1, búsquedas Python):", first.population.QUESTION)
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
    result=asyncio.run(first._run(root,permit,key,args=args,driver_factory=FourthDriver,
                                 lease_factory=FourthLease,inspect=inspect,history=HISTORY))
    result.update(mode="private-integrated-fourth-query",metadata_residual_accepted=True,prompt_profile=PROFILE)
    try:
        result["report_saved"]=str(first._save_report(args.results_dir,result))
    except (OSError,ValueError,TypeError):
        result["report_save_failed"]=True
    return result


def recover():
    return first._recover(PRIVATE,lookup=lambda identifier:first._lookup(read_key(PRIVATE/"openrouter.key"),identifier),
                          lease_factory=FourthLease)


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
                print("Conserva los tres diarios cerrados y crea el cuarto scope detenido. No autoriza gasto.")
                state=migrate(PRIVATE,input("Escribe "+MIGRATE+": "))
            else:
                state=inspect(PRIVATE)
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
