"""F4.4D.3.8: read-only timing and economic diagnosis; no migration or POST."""
import argparse
from contextlib import closing
from datetime import datetime
import json
from pathlib import Path
import sqlite3

from backend.config import read_key
from backend.llm.agent_transport import MAX_TIMEOUT, verified_connection, wall_deadline
from backend.llm.openrouter import get_json, key_summary, ProviderError
from backend.security.budget import BudgetDenied
from backend.security.limits import MAX_QUERY_SECONDS
from backend.security.preflight import MAX_EVIDENCE_AGE
from backend.security.pricing import dollars, NANO
from experiments import agent_fourth_query as fourth
from experiments import agent_production_gate as gate
from experiments import agent_production_rehearsal as review

VERSION="0.1.0"
PRIVATE=gate.PRIVATE
require=gate.require
STAGES=("interpret","operations","tables","groups","values","respond")
FRESHNESS=MAX_EVIDENCE_AGE.total_seconds()


def stamp(value):
    if value is None:
        return None
    t=datetime.fromisoformat(value)
    require(t.tzinfo is not None,"naive_timestamp")
    return t


def seconds(a,b):
    if a is None or b is None:
        return None
    return round((b-a).total_seconds(),6)


def timeline(rows,scope):
    grant=stamp(scope["granted_at"])
    expires=stamp(scope["expires_at"])
    require(grant is not None and expires is not None,"scope_timestamps_missing")
    previous=grant
    result=[]
    for i,r in enumerate(rows):
        require(r["stage"]==STAGES[i],"unexpected_stage_order")
        created,quote,attempt,completion,settled=(stamp(r[k]) for k in
            ("created","quote_time","attempted","completion_at","settled_at"))
        require(created is not None and quote is not None,"missing_timestamps")
        elapsed=seconds(quote,attempt)
        remaining=None if elapsed is None else round(FRESHNESS-elapsed,6)
        result.append(dict(stage=r["stage"],state=r["state"],quote_age_at_marker_s=elapsed,
            maximum_metadata_window_left_at_marker_s=remaining,
            scope_window_left_at_marker_s=seconds(attempt,expires),
            elapsed_since_grant_at_marker_s=seconds(grant,attempt),
            previous_settlement_to_reservation_s=seconds(previous,created),
            marker_to_completion_s=seconds(attempt,completion),
            completion_to_settlement_s=seconds(completion,settled),
            marker_recorded=attempt is not None,generation_anchored=r["gen"] is not None,
            cost_anchored=r["cost_fraction"] is not None,
            actual_nano_usd=r["actual"],reservation_nano_usd=r["reserved"],
            semantic_accepted=r["semantic_ok"]==1,
            marker_without_anchor=r["state"]=="uncertain" and attempt is not None and r["gen"] is None))
        previous=settled
    return result


def compare_usage(payload,spent,reserved):
    key=key_summary(payload)
    require(key["is_management_key"] is False and key["is_provisioning_key"] is False
            and key["limit_reset"] is None and key["usage_usd"] is not None,"key_not_comparable")
    n=dollars(key["usage_usd"])*NANO
    require(n.denominator==1,"usage_sub_nano")
    n=int(n)
    delta=n-spent
    relation=("matches_settled_only" if delta==0 else "below_settled" if delta<0 else
              "positive_within_reservation" if delta<=reserved else "above_reserved")
    return dict(key_usage_nano_usd=n,delta_vs_settled_nano_usd=delta,relation=relation,
                aggregate_only=True,proves_pending_charge=False,proves_no_pending_charge=False,
                settlement_authorized=False)


def diagnose(root,lookup=None):
    root=Path(root)
    path=root/gate.DATABASE
    before=review._fingerprint(path)
    state=fourth.inspect(root)
    require(state["schema_version"]==4 and state["scope_state"]=="closed" and state["scope_stopped"]
            and state["stopped"] and 1<=state["journal_rows"]<=6,"not_closed_fourth_scope")
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro",uri=True,timeout=2)) as db:
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        db.row_factory=sqlite3.Row
        rows=[dict(r) for r in db.execute("""SELECT j.stage,j.state,j.created,j.quote_time,j.attempted,
            j.completion_at,j.settled_at,j.gen,j.cost_fraction,j.semantic_ok,c.actual,c.reserved
            FROM journal j JOIN calls c USING(id) ORDER BY j.created,j.id""")]
        scope=dict(db.execute("SELECT granted_at,expires_at,closed_reason FROM query_scope WHERE id=1").fetchone())
        db.rollback()
    require(len(rows)==state["journal_rows"] and sum(r["actual"] or 0 for r in rows)==
            state["spent_nano_usd"]-fourth.HISTORY and sum(r["reserved"] for r in rows if r["actual"] is None)==
            state["reserved_nano_usd"],"journal_totals_mismatch")
    pending=[r for r in rows if r["actual"] is None]
    require(len(pending)<=1,"multiple_pending")
    recoverable=bool(pending and pending[0]["state"]=="uncertain" and
                     all(pending[0][k] is not None for k in ("gen","cost_fraction","attempted")))
    result=dict(version=VERSION,status="diagnostic_ready",mode="key-get-only" if lookup else "local-read-only",
                ledger=state,closed_reason=scope["closed_reason"],timeline=timeline(rows,scope),
                timing_limits=dict(evidence_and_permission_s=FRESHNESS,scope_s=MAX_QUERY_SECONDS,
                    http_per_exchange_s=MAX_TIMEOUT,manual_consent_may_shorten_metadata_window=True,
                    actual_transport_error_recoverable=False),
                reconciliation=dict(pending=bool(pending),recoverable_anchor=recoverable,
                    automatic_recovery_possible=recoverable,aggregate_usage=None,
                    reservation_release_authorized=False),
                post_attempts=0,real_llm_calls=0,real_mcp_calls=0,network_calls=0 if lookup is None else 1,
                spending_authorized=False,live_ready=False)
    if lookup:
        result["reconciliation"]["aggregate_usage"]=compare_usage(lookup(),state["spent_nano_usd"],state["reserved_nano_usd"])
    review._no_sidecars(path)
    require(before==review._fingerprint(path),"ledger_changed")
    result["ledger_unchanged"]=True
    return result


def key_metadata():
    with wall_deadline(MAX_TIMEOUT):
        return get_json("key",read_key(PRIVATE/"openrouter.key"),connection_factory=verified_connection)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version",action="version",version=VERSION)
    g=parser.add_mutually_exclusive_group(required=True)
    g.add_argument("--inspect",action="store_true")
    g.add_argument("--metadata",action="store_true")
    a=parser.parse_args()
    try:
        result=diagnose(PRIVATE,key_metadata if a.metadata else None)
    except (OSError,ValueError,TypeError,KeyError,sqlite3.Error,BudgetDenied,ProviderError):
        print(json.dumps(dict(status="blocked_or_unavailable",spending_authorized=False,live_ready=False)))
        return 1
    print(json.dumps(result,indent=2))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
