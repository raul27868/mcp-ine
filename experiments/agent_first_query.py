"""F4.4D.3: one private, fixed real query with explicit local consent.

No public LIVE server, arbitrary query/model/path, POST retry or reset.
"""
import argparse
import asyncio
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sqlite3
import sys
from time import monotonic, sleep
from types import SimpleNamespace
from tempfile import TemporaryDirectory

from backend.config import private_directory, read_key
from backend.llm.agent_transport import StageHTTP, verified_connection, wall_deadline, generation_id
from backend.llm.openrouter import get_json, ProviderError
from backend.security.budget import BudgetDenied
from experiments import agent_production_gate as gate
from experiments import agent_durable_query as durable
from experiments import agent_mcp_population as population
from experiments import agent_wire_integration as integration

VERSION="0.1.0"
PRIVATE=gate.PRIVATE
require=gate.require


def utc():
    return datetime.now(timezone.utc)


def fresh(root):
    status=gate.inspect(root)
    require(status=={"schema_version":1,"scope_state":"fresh","scope_stopped":True,
                     "journal_rows":0,"post_markers":0,"spent_nano_usd":960,
                     "reserved_nano_usd":0,"stopped":True},"scope_not_fresh")
    return status


def metadata(key):
    """Same in-memory key used here and in the subsequent POST driver."""
    payloads=[]
    started=utc()
    for resource,kwargs in (("key",{}),("models",{}),
                            ("endpoints",{"model_id":durable.CANDIDATE.requested_model})):
        with wall_deadline(15):
            payloads.append(get_json(resource,key,connection_factory=verified_connection,**kwargs))
    require((utc()-started).total_seconds()<60,"stale_metadata")
    return payloads,started


def fixed_args(root):
    results=root/"f4-4d3"
    results.mkdir(mode=0o700,exist_ok=True)
    private_directory(results)
    return SimpleNamespace(uv=Path("/opt/mcp-ine/bin/uv"),mcp_dir=Path("/opt/mcp-ine/ine-mcp"),
                           results_dir=results,timeout=15)


def _consent():
    require(sys.stdin.isatty() and sys.stdout.isatty(),"interactive_terminal_required")
    print("UNA consulta privada y fija. Hasta 6 POST y 5 tools/call; máximo local 0,01 USD,"
          " reserva de 0,0015 USD por etapa, NO máximo de factura garantizado.")
    print("Pregunta:",population.QUESTION)
    print("Comprueba AHORA: workspace correcto; saldo >=0,10 USD; clave dedicada <=2 USD"
          " sin renovación, sin otra actividad; ninguna clave BYOK, sin autorrecarga,"
          " sin plugins/presets de pago ni uso concurrente.")
    print("La ruta exacta, el límite preventivo de entrada, tarifas adicionales y el esquema"
          " real no están verificados. Puede cobrarse aunque la consulta se aborte.")
    print("Solo confirma si has revisado esas condiciones desde este aviso y aceptas el riesgo.")
    observed=utc()
    answer=input("Escribe "+gate.TRIAL_CONFIRM+": ")
    require(answer==gate.TRIAL_CONFIRM,"authorization_missing")
    require(0<=(utc()-observed).total_seconds()<60,"manual_evidence_expired")
    return observed,answer


async def _run(root,permit,key,*,args,driver_factory=gate.ProductionDriver,sdk=None,
               lease_factory=gate._ProductionLease,inspect=gate.inspect,history=durable.HISTORICAL,
               historical_reserved=0,query_timeout=None):
    """Private runner; caller must authenticate fresh metadata and new consent."""
    started=monotonic()
    report=population.new_report()
    stages=[]
    lease=lease_factory(root,permit)
    with lease:
        driver=driver_factory(lease,permit,key)
        try:
            report=await population.execute(args,sdk=sdk,proposal_handler=driver,
                    **({} if query_timeout is None else {"query_timeout":query_timeout}))
        finally:
            driver.close()
            stages=driver.trace
        counts=lease.status()
    status=inspect(root)
    # A committed marker is not proof that HTTP reached the provider.
    report.pop("real_llm_calls",None)
    report.update(version=VERSION,mode="private-integrated-one-query",
                  stage_trace=stages,ledger=status,ledger_used=True,
                  post_attempt_markers=status["post_markers"],maximum_real_cost_verified=False,
                  exact_route_verified=False,live_ready=False,inference_enabled=False,
                  no_further_spending_authorized=True,elapsed_seconds=round(monotonic()-started,3),
                  query_spent_nano_usd=status["spent_nano_usd"]-history,
                  accounted_prompt_tokens=counts["accounted_prompt_tokens"],
                  accounted_completion_tokens=counts["accounted_completion_tokens"],
                  unverified_usage_calls=counts["unverified_usage_calls"])
    require(status["scope_state"]=="closed" and status["scope_stopped"] and status["stopped"],"scope_not_closed")
    # Independent end-to-end gate before claiming an answer.
    if report["status"]=="answered" and not (
        status["post_markers"]==6 and status["journal_rows"]==6 and status["reserved_nano_usd"]==historical_reserved
        and len(stages)==6 and all(t.get("downstream_released") is True for t in stages)
        and report["mcp_call_attempts"]==5 and report["schema_pins_matched"]
        and report["context_closed"] and report["session_closed"]):
        report.update(status="abstain",reason="final_gate",response=None,evidence=None)
    return report


def _save_report(directory,report):
    private_directory(directory)
    path=directory/"f4-4d3-results.json"
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,"w",encoding="utf-8") as stream:
        json.dump(report,stream,indent=2,ensure_ascii=True,allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    return path


def execute():
    root=PRIVATE
    fresh(root)
    args=fixed_args(root)
    require(not os.path.lexists(args.results_dir/"f4-4d3-results.json"),"report_exists")
    # No key or external calls until the operator explicitly confirms.
    observed,answer=_consent()
    key=read_key(root/"openrouter.key")
    payloads,started=metadata(key)
    permit=gate.permission(payloads,observed_at=observed,metadata_started_at=started,confirmation=answer)
    fresh(root)
    report=asyncio.run(_run(root,permit,key,args=args))
    try:
        report["report_saved"]=str(_save_report(args.results_dir,report))
    except (OSError,ValueError,TypeError):
        report["report_save_failed"]=True
    return report


class _RecoveryLease(durable._Lease):
    _paths=staticmethod(gate._ProductionLease._paths)
    def __init__(self,root):
        state,nonce=gate._inspect(root)
        require(state["schema_version"]==1 and state["scope_state"] in ("closed","active"),
                "no_consumed_scope")
        # Acquires the same exclusive lock, closes an interrupted scope;
        # grant=False can never reactivate it.
        super().__init__(root,nonce,grant=False)


def _lookup(key,identifier):
    # Only GET using the ID from the durable completion anchor.
    protocol=StageHTTP(factory=verified_connection,key=key,deadline=monotonic()+35,
                       digest=None,pause=sleep)
    protocol.identifier=generation_id(identifier)
    protocol.attempted=True  # even accidental post_once would reject
    return protocol.generation()


def _recover(root,*,lookup,lease_factory=_RecoveryLease):
    result={"version":VERSION,"mode":"terminal-recovery","post_attempts":0,
            "spending_authorized":False,"proposal_may_continue":False,"live_ready":False}
    with lease_factory(root) as lease:
        with lease.budget.transaction() as db:
            rows=db.execute("""SELECT j.id,j.gen,j.state,j.cost_fraction,j.attempted
                       FROM journal j JOIN calls c ON j.id=c.id WHERE c.actual IS NULL""").fetchall()
        require(len(rows)<=1,"multiple_pending_reservations")
        if not rows:
            result["status"]="nothing_pending"
        elif rows[0][2]!="uncertain" or not all(rows[0][i] is not None for i in (1,3,4)):
            result["status"]="ambiguous_without_recoverable_anchor"
        else:
            rid,gen,*_=rows[0]
            try:
                payload=lookup(generation_id(gen))
            except ProviderError:
                result["status"]="lookup_unavailable_stopped"
            else:
                result.update(lease.recover(rid,payload))
        result["ledger"]=lease.status()
    return result


def recover():
    # Key is read only if a recoverable anchored reservation exists.
    return _recover(PRIVATE,lookup=lambda identifier:_lookup(read_key(PRIVATE/"openrouter.key"),identifier))


def demo():
    # Offline D.2B driver + real-shaped recovery on a temporary database.
    result=gate.demo()
    with TemporaryDirectory(prefix="ine-d3-demo-") as directory:
        root=Path(directory)
        gate._fixture_ledger(root)
        gate.migrate(root,gate.MIGRATE_CONFIRM)
        stamp=utc()
        permit=gate.permission(gate._fixture_payloads(),observed_at=stamp,metadata_started_at=stamp,
                               confirmation=gate.TRIAL_CONFIRM)
        with gate._ProductionLease(root,permit) as lease:
            rid,_=durable.accounting.reserve(lease,"interpret",quote=permit.quote,input_bound=16000,output_bound=1500)
            lease.mark_attempted(rid)
            completion,generation=durable.accounting.fixture("interpret",route=durable.CANDIDATE)
            lease.record_completion(rid,completion,semantic_valid=True)
        recovered=_recover(root,lookup=lambda _:generation)
        good=(recovered["status"]=="settled_stopped" and recovered["ledger"]["spent_nano_usd"]==60960
              and recovered["ledger"]["reserved_nano_usd"]==0 and not recovered["proposal_may_continue"])
    return {"version":VERSION,"mode":"offline-fixtures","matched":result["matched"]+int(good),
            "scenarios":result["scenarios"]+1,"recovery":recovered,"network_calls":0,
            "real_llm_calls":0,"real_mcp_calls":0,"real_ledger_used":False,"spending_authorized":False,
            "live_ready":False}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version",action="version",version=VERSION)
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--demo",action="store_true")
    group.add_argument("--inspect",action="store_true")
    group.add_argument("--execute",action="store_true")
    group.add_argument("--recover",action="store_true")
    args=parser.parse_args()
    try:
        if args.demo:
            result=demo()
        elif args.inspect:
            result={"version":VERSION,"mode":"read-only","status":"inspected","ledger":gate.inspect(PRIVATE),
                    "network_calls":0,"spending_authorized":False,"live_ready":False}
        elif args.recover:
            result=recover()
        else:
            result=execute()
    except (OSError,ValueError,TypeError,KeyError,sqlite3.Error,BudgetDenied,ProviderError,EOFError,KeyboardInterrupt):
        # A committed marker may exist even if no result could be printed.
        print(json.dumps({"version":VERSION,"status":"blocked_or_interrupted","live_ready":False,
                          "spending_authorized":False,"next":"inspect_ledger_do_not_repeat_execute"},indent=2))
        return 1
    print(json.dumps(result,indent=2,ensure_ascii=True))
    if args.demo:
        return int(result["matched"]!=result["scenarios"])
    return int(result["status"] not in ("answered","inspected","nothing_pending","settled_stopped"))


if __name__=="__main__":
    raise SystemExit(main())
