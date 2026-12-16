"""F4.4D.3.1: forensic read-only inspection of the single settled trial.

No POST, no activation, no journal mutation, no arbitrary generation ID.
"""
import argparse
from contextlib import closing
from datetime import datetime, timezone
from fractions import Fraction
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory

from backend.config import read_key
from backend.llm.agent_transport import generation_id
from backend.llm.diagnostic_metadata import counter, label
from backend.llm.openrouter import ProviderError
from backend.security.budget import BudgetDenied
from backend.security.pricing import dollars,NANO,ceil_fraction
from experiments import agent_durable_query as durable
from experiments import agent_first_query as first
from experiments import agent_production_gate as gate
from experiments import agent_production_rehearsal as review
from experiments import agent_query_budget as accounting

VERSION="0.1.0"
PRIVATE=gate.PRIVATE
require=gate.require
TOKEN_FIELDS=("tokens_prompt","tokens_completion","native_tokens_prompt","native_tokens_completion",
              "native_tokens_cached","native_tokens_cache_write","native_tokens_completion_images")
EXTRA_FIELDS=accounting.EXTRAS
KNOWN_ISSUES={"recovery_no_continuation","ledger_already_stopped","identity_mismatch","invalid_proposal_or_usage",
             "prompt_usage_unverified","completion_usage_unverified","prompt_bound_exceeded","completion_bound_exceeded",
             "cost_bound_exceeded","cumulative_prompt_limit","cumulative_completion_limit","query_timeout",
             *("extra_usage_unknown_or_nonzero:"+k for k in EXTRA_FIELDS)}


def snapshot(root):
    root=Path(root)
    path=root/gate.DATABASE
    before=review._fingerprint(path)
    state=gate.inspect(root)
    require(state["schema_version"]==1 and state["scope_state"]=="closed" and
            state["scope_stopped"] and state["stopped"] and state["reserved_nano_usd"]==0 and
            state["journal_rows"]==state["post_markers"]==1,"not_single_settled_trial")
    review._no_sidecars(path)
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro",uri=True,timeout=2)) as db:
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        db.row_factory=sqlite3.Row
        rows=db.execute("""SELECT j.stage,j.state,j.gen,j.cost_fraction,j.reported_prompt,j.reported_completion,
             j.identity_ok,j.semantic_ok,j.accounted_prompt,j.accounted_completion,j.issues,
             j.attempted,j.completion_at,j.settled_at,c.actual,c.reserved
             FROM journal j JOIN calls c ON j.id=c.id""").fetchall()
        require(len(rows)==1,"journal_count")
        row=dict(rows[0])
        db.rollback()
    require(row["stage"]=="interpret" and row["state"]=="settled_stopped" and
            all(row[k] is not None for k in ("attempted","completion_at","settled_at","gen","cost_fraction","actual")),
            "not_settled_interpret")
    generation_id(row["gen"])
    require(type(row["actual"]) is int and row["actual"]>=0 and
            state["spent_nano_usd"]==durable.HISTORICAL+row["actual"] and
            ceil_fraction(Fraction(row["cost_fraction"])*NANO)==row["actual"],"ledger_mismatch")
    review._no_sidecars(path)
    require(before==review._fingerprint(path),"ledger_changed")
    return state,row,before


def flag(value):
    return bool(value) if type(value) is int and value in (0,1) else None


def local_report(row):
    issues=json.loads(row["issues"])
    require(type(issues) is list and all(type(i) is str and i in KNOWN_ISSUES for i in issues),"unexpected_issue_codes")
    return {"stage":row["stage"],"status":row["state"],"completion_identity_matched":flag(row["identity_ok"]),
            "completion_proposal_and_usage_accepted":flag(row["semantic_ok"]),
            "completion_reported_prompt":accounting.count(row["reported_prompt"]),
            "completion_reported_output":accounting.count(row["reported_completion"]),
            "accounted_prompt":accounting.count(row["accounted_prompt"]),
            "accounted_output":accounting.count(row["accounted_completion"]),
            "actual_nano_usd":row["actual"],"original_reservation_nano_usd":row["reserved"],
            "issues":issues,"raw_completion_retained":False,
            "exact_completion_identity_and_proposal_error_recoverable":False}


def price_scenario(prompt,output,cost):
    if prompt is None or output is None:
        return None
    rates=review.OBSERVED_RATES
    amount=prompt*dollars(rates["prompt"])+output*dollars(rates["completion"])
    return {"token_only_nano_usd":ceil_fraction(amount*NANO),"matches_reported_cost_exactly":amount==cost}


def generation_report(row,payload):
    data=payload.get("data") if type(payload) is dict else None
    require(type(data) is dict and "error" not in payload and "error" not in data and
            data.get("id")==row["gen"],"generation_mismatch")
    cost=dollars(data.get("total_cost"))
    fields={key:counter(data,key) for key in TOKEN_FIELDS+EXTRA_FIELDS}
    route=durable.CANDIDATE
    model=label(data.get("model"),model=True)
    provider=label(data.get("provider_name"))
    finish=data.get("finish_reason")
    return {"model":model,"provider":provider,
            "model_matches_requested_slug":model==route.requested_model,
            "model_matches_expected_reported_slug":model==route.reported_model,
            "provider_matches_expected_name":provider==route.reported_provider,
            "byok":data.get("is_byok") if type(data.get("is_byok")) is bool else None,
            "finish_reason":finish if type(finish) is str and finish in ("stop","length","tool_calls","content_filter","error","cancelled") else None,
            "cost_nano_usd":ceil_fraction(cost*NANO),"cost_matches_completion_exactly":cost==Fraction(row["cost_fraction"]),
            "token_fields":{k:fields[k] for k in TOKEN_FIELDS},
            "extra_fields":{k:fields[k] for k in EXTRA_FIELDS},
            "prompt_completion_vs_generation_equal":row["reported_prompt"] is not None and row["reported_prompt"]==fields["tokens_prompt"]["value"],
            "output_completion_vs_generation_equal":row["reported_completion"] is not None and row["reported_completion"]==fields["tokens_completion"]["value"],
            "token_cost_scenarios_at_historical_rates":{
                "completion_reported":price_scenario(accounting.count(row["reported_prompt"]),accounting.count(row["reported_completion"]),cost),
                "generation_reported":price_scenario(fields["tokens_prompt"]["value"],fields["tokens_completion"]["value"],cost),
                "generation_native":price_scenario(fields["native_tokens_prompt"]["value"],fields["native_tokens_completion"]["value"],cost)},
            "token_cost_match_proves_no_extra_charges":False}


def diagnose(root,*,lookup=None,fictional=False):
    state,row,before=snapshot(root)
    result={"version":VERSION,"mode":"offline-fixture" if fictional else "generation-get-only" if lookup else "local-read-only",
            "status":"diagnostic_ready","ledger":state,"local":local_report(row),
            "expected":{"requested_model":durable.CANDIDATE.requested_model,
                        "reported_model":durable.CANDIDATE.reported_model,
                        "provider":durable.CANDIDATE.reported_provider,"route":durable.CANDIDATE.provider_route},
            "generation":None,"post_attempts":0,"real_llm_calls":0,"real_mcp_calls":0,
            "spending_authorized":False,"live_ready":False,"exact_route_verified":False,
            "maximum_real_cost_verified":False,"policy_relaxed":False}
    if lookup is not None:
        result["generation"]=generation_report(row,lookup(row["gen"]))
    review._no_sidecars(Path(root)/gate.DATABASE)
    require(before==review._fingerprint(Path(root)/gate.DATABASE),"ledger_changed")
    result["ledger_unchanged"]=True
    result["network_calls"]=0 if fictional or lookup is None else None
    return result


def demo():
    # Deliberately fabricated mismatch; NOT the historic API response.
    with TemporaryDirectory(prefix="ine-d31-demo-") as directory:
        root=Path(directory)
        gate._fixture_ledger(root)
        gate.migrate(root,gate.MIGRATE_CONFIRM)
        stamp=datetime.now(timezone.utc)
        permit=gate.permission(gate._fixture_payloads(),observed_at=stamp,metadata_started_at=stamp,confirmation=gate.TRIAL_CONFIRM)
        with gate._ProductionLease(root,permit) as lease:
            rid,_=accounting.reserve(lease,"interpret",quote=permit.quote,input_bound=16000,output_bound=1500)
            lease.mark_attempted(rid)
            c,g=accounting.fixture("interpret",cost="0.000033792",route=durable.CANDIDATE)
            c["model"]=durable.CANDIDATE.requested_model
            c["usage"].update(prompt_tokens=500,completion_tokens=130,total_tokens=630)
            g["data"].update(tokens_prompt=628,native_tokens_prompt=628,tokens_completion=130,native_tokens_completion=130,
                             num_search_results=None,num_fetches=None)
            lease.record_completion(rid,c,semantic_valid=False)
        first._recover(root,lookup=lambda _:g)
        return diagnose(root,lookup=lambda _:g,fictional=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version",action="version",version=VERSION)
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--demo",action="store_true")
    group.add_argument("--inspect",action="store_true")
    group.add_argument("--metadata",action="store_true")
    args=parser.parse_args()
    try:
        if args.demo:
            result=demo()
        elif args.metadata:
            # From the existing settled journal only. No raw generation ID output.
            result=diagnose(PRIVATE,lookup=lambda identifier:first._lookup(read_key(PRIVATE/"openrouter.key"),identifier))
        else:
            result=diagnose(PRIVATE)
    except (OSError,ValueError,TypeError,KeyError,ZeroDivisionError,sqlite3.Error,BudgetDenied,ProviderError):
        print(json.dumps({"version":VERSION,"status":"diagnostic_blocked","post_attempts":0,"spending_authorized":False,
                          "live_ready":False,"reason":"read_only_check_or_lookup_failed"},indent=2))
        return 1
    print(json.dumps(result,indent=2))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
