"""F4.4D.3.13: offline economic policy for delayed aggregate key usage.

Only a temporary fixture ledger and scripted transport; no production grant,
key, metadata GET, migration, or modification of an existing ledger.
"""
import argparse
import asyncio
from datetime import datetime, timezone
from fractions import Fraction
import json

from backend.agent.contracts import STAGES
from backend.security.budget import BudgetDenied
from backend.security.preflight import Quote, bounds
from backend.security.pricing import dollars, NANO
from experiments import agent_metadata_sync as sync
from experiments import agent_timing_rehearsal as timing
from experiments import agent_durable_query as durable
from experiments import agent_wire_integration as integration
from experiments import agent_delegated_flow as delegated
from experiments import agent_metadata_adaptation as adapted
from experiments import agent_mcp_population as population

VERSION = "0.1.0"
BASELINE = 241608
HOLD = timing.HOLD
CAP = durable.accounting.QUERY_CAP
COST = 33792
require = durable.require


def decimal_nano(n):
    return f"{n // NANO}.{n % NANO:09d}"


def checkpoints(baseline, confirmed_costs):
    require(type(baseline) is int and baseline >= 0, "invalid_baseline")
    require(type(confirmed_costs) in (tuple, list) and len(confirmed_costs) <= len(STAGES),
            "invalid_confirmed_costs")
    points = [baseline]
    for cost in confirmed_costs:
        require(type(cost) is int and cost >= 0, "invalid_confirmed_cost")
        points.append(points[-1] + cost)
    require(points[-1] - baseline <= CAP, "confirmed_cost_cap_exceeded")
    return points


def assess(payloads, baseline, confirmed_costs, previous_observed):
    """Pure assessment. Caller must derive costs from independently settled journal.

    Exact match at scope start; afterwards only non-regressing cumulative
    prefixes of *this scope's* corroborated costs. No arbitrary tolerance.
    """
    points = checkpoints(baseline, confirmed_costs)
    expected = points[-1]
    require(type(previous_observed) is int and previous_observed in points,
            "invalid_previous_observation")
    require(len(confirmed_costs) < len(STAGES), "all_stages_already_settled")
    original = sync.assess(payloads, expected, points[-2] if len(points)>1 else baseline)
    observed = original["observed_usage_nano_usd"]
    failed = [k for k in original["failed_checks"] if k != sync.USAGE_CHECK]
    lag = None
    effective = None
    if observed not in points:
        failed.append("usage_not_confirmed_prefix")
    elif observed < previous_observed:
        failed.append("usage_regressed")
    else:
        lag = expected - observed
        try:
            # Floor credit before subtracting known lag. Existing accounting
            # subtracts the historical hold separately and keeps its credit floor.
            raw = dollars(payloads[0]["data"]["limit_remaining"]) * NANO
            effective = raw.numerator // raw.denominator - lag
            if effective < CAP + HOLD:
                failed.append("credit_after_lag_and_hold")
        except (BudgetDenied, KeyError, TypeError, IndexError):
            failed.append("invalid_credit")
    return dict(status="denied" if failed else "exact" if lag == 0 else "confirmed_lag",
                baseline_nano_usd=baseline, expected_nano_usd=expected,
                observed_nano_usd=observed, previous_observed_nano_usd=previous_observed,
                unreflected_confirmed_cost_nano_usd=lag,
                conservative_key_remaining_nano_usd=effective,
                failed_checks=sorted(set(failed)), residual_checks=original.get("residual_checks",[]),
                aggregate_exact=not failed and lag==0,
                accepted=not failed, spending_authorized=False)


class Lease(timing.Lease):
    def observe(self, stage, payloads):
        """Persist only accepted observations, bound to actual settled fixture rows."""
        with self.mutex:
            self._owned()
            require(self.active, "scope_not_active")
            with self.budget.transaction() as db:
                require(not self.engine._stopped(db), "scope_stopped")
                rows = db.execute("""SELECT j.stage,j.state,c.actual,j.cost_fraction,j.gen,
                    j.identity_ok,j.semantic_ok,j.accounted_prompt,j.accounted_completion
                    FROM journal j JOIN calls c USING(id) ORDER BY j.rowid""").fetchall()
                require(len(rows) < len(STAGES) and stage==STAGES[len(rows)],
                        "stage_or_call_limit")
                costs=[]
                for i,(name,state,cost,anchor,gen,identity,semantic,prompt,output) in enumerate(rows):
                    require(name==STAGES[i] and state=="settled" and type(cost) is int
                            and anchor is not None and Fraction(anchor)*NANO==cost
                            and gen is not None and identity==semantic==1
                            and prompt is not None and output is not None,
                            "unconfirmed_prior_call")
                    costs.append(cost)
                require(db.execute("SELECT id,reserved FROM calls WHERE actual IS NULL").fetchall()
                        ==[(timing.HOLD_ID,HOLD)], "unexpected_pending")
                require(db.execute("SELECT COALESCE(SUM(actual),0) FROM calls WHERE id NOT IN (SELECT id FROM journal)").fetchone()
                        ==(BASELINE,), "baseline_changed")
                prior=db.execute("SELECT stage,observed FROM aggregate_observation ORDER BY rowid").fetchall()
                require([p[0] for p in prior]==list(STAGES[:len(rows)]), "observation_sequence")
                previous=prior[-1][1] if prior else BASELINE
                assessment=assess(payloads,BASELINE,costs,previous)
                if assessment["accepted"]:
                    db.execute("INSERT INTO aggregate_observation VALUES (?,?,?,?)",
                               (stage,assessment["observed_nano_usd"],assessment["expected_nano_usd"],
                                assessment["unreflected_confirmed_cost_nano_usd"]))
                return assessment


class Fixture(timing.Fixture):
    def __init__(self,clock,case):
        super().__init__(clock,case)
        with self.ledger.transaction() as db:
            db.execute("UPDATE calls SET actual=? WHERE id=?",(BASELINE,durable.HISTORY_ID))
            db.execute("""CREATE TABLE aggregate_observation(stage TEXT PRIMARY KEY,
                observed INTEGER NOT NULL, expected INTEGER NOT NULL, lag INTEGER NOT NULL)""")

    def lease(self,*,grant=False):
        return Lease(self.root,self.nonce,self.virtual,self.case,grant=grant)


class Driver(timing.Driver):
    def protocol(self,stage,raw,digest):
        i=len(self.refresh_trace)
        case=self.timing_case
        started=self.virtual.now
        spent=self.lease.status()["spent_nano_usd"]
        observed=spent
        if case in ("persistent_lag","charge_mismatch_after_lag","ambiguous_post_after_lag",
                    "low_net_credit","changed_pricing","stale_evidence","expired_scope"):
            observed=BASELINE
        if case=="partial_progress":
            observed=BASELINE+COST*max(0,i-2)
        if case=="regression" and i==2:
            observed=BASELINE
        if case=="unknown_prefix" and i==2:
            observed=BASELINE+1
        if case=="unexpected_higher" and i==1:
            observed=spent+1
        if case=="stale_initial":
            observed=216480
        p=sync.fixture_payloads(observed)
        if case=="low_net_credit" and i==1:
            p[0]["data"]["limit_remaining"]=decimal_nano(CAP+HOLD+COST-1)
        if case=="changed_pricing" and i==1:
            p[2]["data"]["endpoints"][0]["pricing"]["prompt"]="0.01"
        if case=="admin_key" and i==1:
            p[0]["data"]["is_management_key"]=True
        if case=="subnano" and i==1:
            p[0]["data"]["usage"]="0.0002416081"
        self.virtual.advance(2)
        if case=="stale_evidence" and i==1:
            self.virtual.advance(27)
        if case=="expired_scope" and i==1:
            self.virtual.advance(180)
        trace=dict(stage=stage)
        self.refresh_trace.append(trace)
        trace["remaining_s"]=timing.admission(self.virtual.now,0,0,started)
        a=self.lease.observe(stage,p)
        trace["assessment"]=a
        require(a["accepted"],"deferred_metadata_denied")
        self.lease.evidence_at=started
        # A synthetic Quote only. No production Permission or real transport.
        quote=Quote(durable.CANDIDATE.requested_model,"0.03","0.20","0.00072",
                    decimal_nano(a["conservative_key_remaining_nano_usd"]),
                    "0.10",datetime.now(timezone.utc),True)
        require(bounds(quote,16000,1500)[0]==1500000,"unexpected_reservation")
        c,g=adapted.responses(stage,raw,
                    "charge_mismatch" if case=="charge_mismatch_after_lag" and i==1 else "observed_shape")
        msg=c["choices"][0]["message"]
        msg["content"]=json.dumps(delegated.fixture_proposal(stage,json.loads(msg["content"]),"total"))
        wire=integration.ScriptedWire(c,g,"post_timeout" if case=="ambiguous_post_after_lag" and i==1 else None)
        self.wires.append(wire)
        return timing.TimedHTTP(factory=wire,key="fixture-not-a-key",deadline=self.deadline,
                        digest=digest,pause=lambda _:None,clock=self.virtual,case=case,stage=stage),quote


CASES = {
    "exact": ("answered",6,5),
    "persistent_lag": ("answered",6,5),
    "partial_progress": ("answered",6,5),
    "regression": ("abstain",2,2),
    "unknown_prefix": ("abstain",2,2),
    "unexpected_higher": ("abstain",1,1),
    "stale_initial": ("abstain",0,0),
    "low_net_credit": ("abstain",1,1),
    "changed_pricing": ("abstain",1,1),
    "admin_key": ("abstain",1,1),
    "subnano": ("abstain",1,1),
    "stale_evidence": ("abstain",1,1),
    "expired_scope": ("abstain",1,1),
    "charge_mismatch_after_lag": ("abstain",2,1),
    "ambiguous_post_after_lag": ("abstain",2,1),
}


async def run(case):
    require(case in CASES,"unknown_case")
    clock=timing.Clock()
    records=integration.records()
    calls=[]
    async def call(tool,args):
        clock.advance(2)
        payload=json.dumps(records[len(calls)])
        calls.append(tool)
        return {"tool":tool,"status":"ok","isError":False,"result":{
                "structuredContent":{"result":payload},"content":[{"type":"text","text":payload}]}}
    report=population.new_report()
    with Fixture(clock,case) as fixture:
        with fixture.lease(grant=True) as lease:
            driver=Driver(lease,case)
            try:
                await population.flow(call,report,proposal_handler=driver)
            finally:
                driver.close()
        with fixture.lease() as lease:
            ledger=lease.status()
            with lease.budget.transaction() as db:
                held=db.execute("SELECT reserved,actual FROM calls WHERE id=?",(timing.HOLD_ID,)).fetchone()
                observations=db.execute("SELECT observed FROM aggregate_observation ORDER BY rowid").fetchall()
        last=observations[-1][0] if observations else None
        return dict(case=case,status=report["status"],reason=report["reason"],
                    simulated_elapsed_s=round(clock.now,3),refresh_trace=driver.refresh_trace,
                    mcp_fixture_calls=len(calls),post_fixture_calls=sum(w.methods.count("POST") for w in driver.wires),
                    context_closed=report["context_closed"],fixture_ledger=ledger,
                    legacy_hold_preserved=held==(HOLD,None),last_accepted_pre_stage_usage_nano_usd=last,
                    final_aggregate_checked=False, next_scope_requires_exact_usage=True,
                    final_confirmed_cost_minus_last_observation_nano_usd=(
                        ledger["spent_nano_usd"]-last if last is not None else None))


def matched(r):
    expected=CASES[r["case"]]
    pending=r["case"] in ("charge_mismatch_after_lag","ambiguous_post_after_lag")
    ledger=r["fixture_ledger"]
    return ((r["status"],r["post_fixture_calls"],r["mcp_fixture_calls"])==expected
            and ledger["post_markers"]==expected[1] and ledger["stopped"] and ledger["scope_stopped"]
            and ledger["reserved_nano_usd"]==HOLD+(1500000 if pending else 0)
            and r["legacy_hold_preserved"] and r["context_closed"]
            and ledger["spent_nano_usd"]==BASELINE+COST*(expected[1]-int(pending)))


def demo():
    results=[asyncio.run(run(c)) for c in CASES]
    mismatches=[r["case"] for r in results if not matched(r)]
    return dict(version=VERSION,mode="offline-deferred-aggregate-fixtures",scenarios=len(results),
                matched=len(results)-len(mismatches),mismatches=mismatches,
                real_llm_calls=0,real_mcp_calls=0,network_calls=0,real_ledger_used=False,
                spending_authorized=False,live_ready=False,maximum_real_cost_verified=False,
                exact_route_verified=False,cases=results)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--version",action="version",version=VERSION)
    p.add_argument("--demo",action="store_true",required=True)
    p.parse_args()
    r=demo()
    print(json.dumps(r,indent=2))
    raise SystemExit(bool(r["mismatches"]))
