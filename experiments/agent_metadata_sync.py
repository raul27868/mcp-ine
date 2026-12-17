"""F4.4D.3.11: fifth-trial read-only diagnosis and offline key-usage sync rehearsal.

No production dispatch, migration, ledger mutation or reservation release.
"""
import argparse
from contextlib import closing
from datetime import datetime, timezone
from fractions import Fraction
import json
from pathlib import Path
import sqlite3

from backend.config import read_key
from backend.llm.openrouter import ProviderError
from backend.security.budget import BudgetDenied
from backend.security.pricing import dollars, NANO
from experiments import agent_fifth_query as fifth
from experiments import agent_first_query as first
from experiments import agent_production_gate as gate
from experiments import agent_production_rehearsal as review
from experiments import agent_durable_query as durable
from experiments import agent_timing_rehearsal as timing

VERSION="0.1.0"
PRIVATE=gate.PRIVATE
PREVIOUS=187608
EXPECTED=216480
HOLD=1500000
RETRY_DELAYS=(1,2,4)
USAGE_CHECK="key_usage_matches_historical_ledger_to_nano"
ALLOWED_RESIDUAL={"route_prompt_limit_explicit_sufficient","all_listed_extra_rates_explicit_zero"}
require=gate.require


def assess(payloads,expected,previous):
    """Report only fixed check names and exact aggregates, never raw metadata."""
    require(type(expected) is int and type(previous) is int and 0<=previous<=expected,"invalid_checkpoint")
    try:
        report=review.inspect_metadata(payloads)
        key=report["key"]
        usage=dollars(key["usage_usd"])*NANO
        require(usage.denominator==1,"usage_sub_nano")
        usage=int(usage)
        checks=dict(report["checks"])
        checks[USAGE_CHECK]=usage==expected
        checks.update(report["d2_checks"])
        routes=payloads[2]["data"]["endpoints"]
        matches=[r for r in routes if type(r) is dict and r.get("tag")==durable.CANDIDATE.provider_route]
        limit=matches[0].get("max_prompt_tokens") if len(matches)==1 else None
        checks["explicit_prompt_limit_valid_or_absent"]=len(matches)==1 and (limit is None or type(limit) is int and limit>=16000)
        checks["catalog_response_format_declared"]=report["catalog_parameter_declarations"]["response_format"] is True
        checks["key_remaining_covers_cap_and_hold"]=dollars(key["limit_remaining_usd"])*NANO>=durable.accounting.QUERY_CAP+HOLD
        failed=sorted(k for k,v in checks.items() if v is not True and not(k in ALLOWED_RESIDUAL and v is False))
        relation=("exact" if usage==expected else "previous_confirmed_checkpoint" if usage==previous else
                  "unexpected_lower" if usage<expected else "unexpected_higher")
        missing_rates=[]
        different_rates=[]
        unrecognized_rate_count=0
        if len(matches)==1 and isinstance(matches[0].get("pricing"),dict):
            rates=matches[0]["pricing"]
            missing_rates=sorted(k for k in review.OBSERVED_RATES if k not in rates)
            for k,v in review.OBSERVED_RATES.items():
                if k in rates:
                    try:
                        if dollars(rates[k])!=dollars(v): different_rates.append(k)
                    except BudgetDenied:
                        different_rates.append(k)
            unrecognized_rate_count=sum(k not in review.OBSERVED_RATES for k in rates)
        return dict(status="metadata_exact" if not failed else "metadata_review_required",
                    expected_usage_nano_usd=expected,previous_checkpoint_nano_usd=previous,
                    observed_usage_nano_usd=usage,delta_nano_usd=usage-expected,usage_relation=relation,
                    checks=checks,failed_checks=failed,residual_checks=sorted(k for k in ALLOWED_RESIDUAL if checks[k] is False),
                    missing_historical_rate_fields=missing_rates,changed_historical_rate_fields=sorted(different_rates),
                    additional_rate_field_count=unrecognized_rate_count,
                    retry_eligible=failed==[USAGE_CHECK] and usage==previous and previous<expected,
                    exact_match=not failed,spending_authorized=False)
    except (BudgetDenied,ProviderError,KeyError,ValueError,TypeError,AttributeError,IndexError):
        return dict(status="invalid_metadata",expected_usage_nano_usd=expected,
                    previous_checkpoint_nano_usd=previous,observed_usage_nano_usd=None,
                    failed_checks=["invalid_metadata"],retry_eligible=False,exact_match=False,spending_authorized=False)


def synchronize(payloads,expected,previous,*,evidence_start,authorization_deadline,clock,pause,key_get,on_exact=None):
    """Fixture-tested bounded policy. No real transport factory is supplied here.

    Only a lag at the immediately preceding confirmed checkpoint permits GET.
    Evidence age and authorization are never reset by a retry.
    """
    deadline=min(evidence_start+timing.EVIDENCE_SECONDS,authorization_deadline)
    trace=[]
    current=tuple(payloads)
    last=clock()
    require(evidence_start<=last,"clock_invalid")
    for i in range(len(RETRY_DELAYS)+1):
        a=assess(current,expected,previous)
        now=clock()
        require(now>=last,"clock_invalid")
        last=now
        remaining=deadline-now
        trace.append(dict(attempt=i,remaining_s=round(remaining,3),assessment=a))
        if remaining<timing.ADMISSION_SECONDS:
            return dict(status="insufficient_dispatch_window",key_retry_count=i,trace=trace,ready=False)
        if a["exact_match"]:
            if on_exact is not None:
                on_exact(current)  # caller retains raw data only in process memory
            return dict(status="synchronized_exact",key_retry_count=i,trace=trace,ready=True)
        if not a["retry_eligible"]:
            return dict(status="metadata_denied",key_retry_count=i,trace=trace,ready=False)
        if i==len(RETRY_DELAYS):
            return dict(status="retry_exhausted",key_retry_count=i,trace=trace,ready=False)
        delay=RETRY_DELAYS[i]
        # At least time for delay, a bounded GET and the downstream admission margin.
        if remaining<=timing.ADMISSION_SECONDS+delay:
            return dict(status="insufficient_dispatch_window",key_retry_count=i,trace=trace,ready=False)
        pause(delay)
        now=clock()
        require(now>=last,"clock_invalid")
        last=now
        get_budget=min(15,deadline-now-timing.ADMISSION_SECONDS)
        if get_budget<=0:
            return dict(status="insufficient_dispatch_window",key_retry_count=i,trace=trace,ready=False)
        try:
            key=key_get(get_budget)
        except (ProviderError,OSError,ValueError,TypeError,BudgetDenied):
            return dict(status="key_get_failed",key_retry_count=i+1,trace=trace,ready=False)
        current=(key,*current[1:])
    raise AssertionError("bounded loop")


def diagnose(root,lookup=None):
    root=Path(root)
    path=root/gate.DATABASE
    before=review._fingerprint(path)
    state=fifth.inspect(root)
    require(state==dict(schema_version=5,scope_state="closed",scope_stopped=True,journal_rows=1,
            post_markers=1,spent_nano_usd=EXPECTED,reserved_nano_usd=HOLD,
            historical_hold_nano_usd=HOLD,query_reserved_nano_usd=0,stopped=True),"unexpected_fifth_state")
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro",uri=True,timeout=2)) as db:
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        r=db.execute("""SELECT j.stage,j.state,c.actual,j.gen,j.cost_fraction,j.identity_ok,j.semantic_ok,
                j.reported_prompt,j.reported_completion,j.accounted_prompt,j.accounted_completion,j.issues
                FROM journal j JOIN calls c USING(id)""").fetchone()
        require(r is not None and r[:3]==("interpret","settled",28872) and
                Fraction(r[4])*NANO==28872 and r[5:11]==(1,1,531,112,531,112),"fifth_anchor_mismatch")
        from backend.llm.agent_transport import generation_id
        generation_id(r[3])
        issues=json.loads(r[11])
        require(type(issues) is list and all(type(x) is str and x.startswith("warning:") for x in issues),"unexpected_issues")
        db.rollback()
    result=dict(version=VERSION,status="diagnostic_ready",mode="metadata-get-only" if lookup else "local-read-only",
                ledger=state,confirmed_fifth_cost_nano_usd=28872,previous_checkpoint_nano_usd=PREVIOUS,
                expected_usage_nano_usd=EXPECTED,original_metadata_failure_recoverable=False,
                current_metadata=None,post_attempts=0,real_llm_calls=0,real_mcp_calls=0,network_calls=0,
                spending_authorized=False,live_ready=False,reservation_release_authorized=False)
    if lookup:
        result["current_metadata"]=assess(lookup(),EXPECTED,PREVIOUS)
        result["network_calls"]=3
    review._no_sidecars(path)
    require(before==review._fingerprint(path),"ledger_changed")
    result["ledger_unchanged"]=True
    return result


def metadata():
    payloads,_=first.metadata(read_key(PRIVATE/"openrouter.key"))
    return payloads


def fixture_payloads(usage):
    p=gate._fixture_payloads()
    remaining=2*NANO-usage
    p[0]["data"].update(usage=f"{usage//NANO}.{usage%NANO:09d}",limit_remaining=f"{remaining//NANO}.{remaining%NANO:09d}")
    return p


def demo_case(case):
    initial=fixture_payloads(EXPECTED if case=="already_exact" else PREVIOUS)
    updates=[EXPECTED]
    time=[0]
    calls=[]
    if case=="persistent_lag": updates=[PREVIOUS]*3
    if case=="two_retries": updates=[PREVIOUS,EXPECTED]
    if case=="unexpected_higher": initial=fixture_payloads(EXPECTED+1)
    if case=="unexpected_lower": initial=fixture_payloads(PREVIOUS-1)
    if case=="changed_pricing": initial[2]["data"]["endpoints"][0]["pricing"]["prompt"]="0.01"
    if case=="low_credit": initial[0]["data"]["limit_remaining"]="0.011"
    if case=="insufficient_time": time[0]=27
    if case=="retry_bad_usage": updates=[EXPECTED+1]
    if case=="malformed": initial[0]["data"]["usage"]="invalid"
    if case=="retry_key_changed": updates=[EXPECTED]
    def pause(seconds): time[0]+=seconds
    def get(timeout):
        calls.append(timeout)
        time[0]+=.5
        if case=="get_failure": raise ProviderError("fixture")
        key=fixture_payloads(updates.pop(0))[0]
        if case=="retry_key_changed": key["data"]["is_management_key"]=True
        return key
    r=synchronize(initial,EXPECTED,PREVIOUS,evidence_start=0,authorization_deadline=180,
                  clock=lambda:time[0],pause=pause,key_get=get)
    return dict(case=case,**r,virtual_elapsed_s=time[0],fixture_key_gets=len(calls))


CASES=dict(already_exact=("synchronized_exact",0),one_retry=("synchronized_exact",1),
           two_retries=("synchronized_exact",2),persistent_lag=("retry_exhausted",3),
           unexpected_higher=("metadata_denied",0),unexpected_lower=("metadata_denied",0),
           changed_pricing=("metadata_denied",0),low_credit=("metadata_denied",0),
           insufficient_time=("insufficient_dispatch_window",0),retry_bad_usage=("metadata_denied",1),
           malformed=("metadata_denied",0),retry_key_changed=("metadata_denied",1),
           get_failure=("key_get_failed",1))


def demo():
    cases=[demo_case(c) for c in CASES]
    mismatches=[r["case"] for r in cases if (r["status"],r["fixture_key_gets"])!=CASES[r["case"]]]
    return dict(version=VERSION,mode="offline-fixtures",scenarios=len(cases),matched=len(cases)-len(mismatches),
                mismatches=mismatches,network_calls=0,real_llm_calls=0,real_mcp_calls=0,post_attempts=0,
                real_ledger_used=False,spending_authorized=False,live_ready=False,cases=cases)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--version",action="version",version=VERSION)
    g=p.add_mutually_exclusive_group(required=True)
    for n in ("inspect","metadata","demo"): g.add_argument("--"+n,action="store_true")
    args=p.parse_args()
    try:
        r=demo() if args.demo else diagnose(PRIVATE,metadata if args.metadata else None)
    except (OSError,ValueError,TypeError,KeyError,sqlite3.Error,BudgetDenied,ProviderError,ZeroDivisionError):
        print(json.dumps(dict(status="blocked_or_unavailable",spending_authorized=False,live_ready=False)))
        return 1
    print(json.dumps(r,indent=2))
    return int(bool(r.get("mismatches")))


if __name__=="__main__":
    raise SystemExit(main())
