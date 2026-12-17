"""F4.4D.3.9: offline rehearsal of refreshed evidence, deadlines and legacy hold.

No real paths, credentials, production permission, migration or network.
Virtual seconds model latency; real SQLite journal and scripted wire remain.
"""
import argparse
import asyncio
from datetime import datetime, timezone
import json
from time import monotonic

from backend.security.budget import DAILY, TOTAL, BudgetDenied
from backend.security.pricing import dollars, NANO
from experiments import agent_durable_query as durable
from experiments import agent_metadata_adaptation as adapted
from experiments import agent_delegated_flow as delegated
from experiments import agent_mcp_population as population
from experiments import agent_production_gate as gate
from experiments import agent_wire_integration as integration

VERSION="0.1.0"
AUTH_SECONDS=180
SCOPE_SECONDS=180
EVIDENCE_SECONDS=60
# One full POST + one full GET at 15 s each, plus 2 s local margin.
# GET retry is only possible if time remains, never a repeated POST.
ADMISSION_SECONDS=32
HOLD=1500000
HISTORY=187608
HOLD_ID="fixture-legacy-uncertain"
require=gate.require
CASES=("complete","expired_authorization","stale_evidence","insufficient_margin",
       "changed_pricing","unexpected_usage","low_credit","manual_stop",
       "late_before_marker","ambiguous_post","settlement_timeout","wrong_model","later_usage_change","later_stale_evidence")


class Clock:
    def __init__(self):
        self.now=0
    def advance(self,n):
        require(type(n) in (int,float) and n>=0,"clock_invalid")
        self.now+=n


def admission(now,authorized_at,scope_at,evidence_at):
    require(all(type(x) in (int,float) for x in (now,authorized_at,scope_at,evidence_at))
            and 0<=authorized_at<=scope_at<=now and scope_at<=evidence_at<=now,"clock_invalid")
    remaining=dict(authorization=AUTH_SECONDS-(now-authorized_at),
                   scope=SCOPE_SECONDS-(now-scope_at),
                   evidence=EVIDENCE_SECONDS-(now-evidence_at))
    require(min(remaining.values())>=ADMISSION_SECONDS,"insufficient_dispatch_window")
    return remaining


class Accounting(adapted.AdaptedAccounting):
    def __init__(self,budget,clock):
        super().__init__(budget,accept_residual=True)
        self.virtual=clock
    def _time_ok(self):
        return 0<=self.virtual.now<min(AUTH_SECONDS,SCOPE_SECONDS)
    def _stopped(self,db):
        return not self._time_ok() or super()._stopped(db)
    def _admit(self,db,maximum,remaining,day):
        require(not self._stopped(db),"scope_stopped")
        # Only the single named, immutable synthetic historic hold is exempted
        # from the ordinary no-pending-call gate. It is still charged to capacity.
        require(db.execute("SELECT id,reserved FROM calls WHERE actual IS NULL").fetchall()==[(HOLD_ID,HOLD)],
                "unexpected_pending")
        require(db.execute("SELECT reserved,actual FROM calls WHERE id=?",(HOLD_ID,)).fetchone()==(HOLD,None),
                "legacy_hold_changed")
        total,daily=db.execute("""SELECT COALESCE(SUM(actual),0),
              COALESCE(SUM(CASE WHEN day=? THEN actual ELSE 0 END),0) FROM calls""",(day,)).fetchone()
        require(maximum<=max(0,min(TOTAL-total-HOLD,DAILY-daily-HOLD,remaining-HOLD)),
                "budget_exhausted_with_legacy_hold")


class Lease(adapted.AdaptedLease):
    def __init__(self,root,nonce,clock,case,*,grant):
        self.virtual,self.case=clock,case
        self.evidence_at=None
        super().__init__(root,nonce,grant=grant,accept_residual=True)
    def _accounting_engine(self,budget):
        return Accounting(budget,self.virtual)
    def dispatch(self,rid,body,send):
        if self.case=="late_before_marker":
            self.virtual.advance(29)
        # Recheck the virtual admission margin BEFORE persisting a marker.
        # The underlying durable lease also rechecks actual wall-clock freshness.
        admission(self.virtual.now,0,0,self.evidence_at)
        def checked(raw):
            admission(self.virtual.now,0,0,self.evidence_at)
            return send(raw)
        return super().dispatch(rid,body,checked)


class Fixture(adapted.AdaptedFixture):
    def __init__(self,clock,case):
        super().__init__(accept_residual=True)
        self.virtual,self.case=clock,case
        # This is generated history, never copied from the VPS.
        from backend.security.budget import Budget
        self.ledger=Budget(self.root/durable.DB_NAME)
        with self.ledger.transaction() as db:
            day=datetime.now(timezone.utc).date().isoformat()
            db.execute("UPDATE calls SET actual=?,day=? WHERE id=?",(HISTORY,day,durable.HISTORY_ID))
            db.execute("INSERT INTO calls VALUES (?,?,?,NULL)",(HOLD_ID,day,HOLD))
            db.execute("""CREATE TRIGGER fixture_hold_update BEFORE UPDATE ON calls
                WHEN OLD.id='fixture-legacy-uncertain' BEGIN SELECT RAISE(ABORT,'legacy hold immutable'); END""")
            db.execute("""CREATE TRIGGER fixture_hold_delete BEFORE DELETE ON calls
                WHEN OLD.id='fixture-legacy-uncertain' BEGIN SELECT RAISE(ABORT,'legacy hold immutable'); END""")
    def lease(self,*,grant=False):
        return Lease(self.root,self.nonce,self.virtual,self.case,grant=grant)


class TimedHTTP(adapted.AdaptedHTTP):
    def __init__(self,*args,clock,case,stage,**kwargs):
        super().__init__(*args,**kwargs)
        self.virtual,self.case,self.stage=clock,case,stage
    def post_once(self,body):
        self.virtual.advance(1.2)
        return super().post_once(body)
    def generation(self):
        self.virtual.advance(14.7)
        # Simulate the GET response arriving after expiry, not a new POST.
        if self.case=="settlement_timeout" and self.stage=="interpret":
            self.virtual.advance(180)
        return super().generation()


class Driver(delegated.Driver):
    def __init__(self,lease,case):
        super().__init__(lease,"total")
        self.timing_case=case
        self.virtual=lease.virtual
        self.refresh_trace=[]
        self.deadline=monotonic()+SCOPE_SECONDS
    def protocol(self,stage,raw,digest):
        case=self.timing_case
        index=len(self.refresh_trace)
        started=self.virtual.now
        payloads=gate._fixture_payloads()
        spent=self.lease.status()["spent_nano_usd"]
        # Exact key usage matches confirmed historical + current settled cost.
        # Unknown hold is not a fabricated charge.
        usage=f"{spent//NANO}.{spent%NANO:09d}"
        left=2*NANO-spent
        payloads[0]["data"].update(usage=usage,limit_remaining=f"{left//NANO}.{left%NANO:09d}")
        self.virtual.advance(2)
        fault=case if index==0 else "complete"
        if index==3 and case=="later_usage_change": fault="unexpected_usage"
        if index==3 and case=="later_stale_evidence": fault="stale_evidence"
        if fault=="expired_authorization": self.virtual.advance(180)
        if fault=="stale_evidence": self.virtual.advance(60)
        if fault=="insufficient_margin": self.virtual.advance(27)
        if fault=="changed_pricing": payloads[2]["data"]["endpoints"][0]["pricing"]["prompt"]="0.01"
        if fault=="unexpected_usage": payloads[0]["data"]["usage"]="0.01"
        if fault=="low_credit": payloads[0]["data"]["limit_remaining"]="0.0016"
        # Reuse the production metadata validation on fabricated payloads only.
        # Its 60 s permission is a fixture quote, not the longer authorization.
        now=datetime.now(timezone.utc)
        self.refresh_trace.append({"stage":stage,"virtual_started_s":round(started,3)})
        permit=gate._permission(payloads,observed_at=now,metadata_started_at=now,
                confirmation="fixture",expected_confirmation="fixture",history=spent)
        margin=admission(self.virtual.now,0,0,started)
        self.refresh_trace[-1]["remaining_s"]={k:round(v,3) for k,v in margin.items()}
        self.lease.evidence_at=started
        if fault=="manual_stop":
            self.lease.budget.stop()
        c,g=adapted.responses(stage,raw,"wrong_model" if fault=="wrong_model" else "observed_shape")
        msg=c["choices"][0]["message"]
        msg["content"]=json.dumps(delegated.fixture_proposal(stage,json.loads(msg["content"]),"total"))
        wire=integration.ScriptedWire(c,g,"post_timeout" if fault=="ambiguous_post" else None)
        self.wires.append(wire)
        return TimedHTTP(factory=wire,key="fixture-not-a-key",deadline=self.deadline,
                         digest=digest,pause=lambda _:None,clock=self.virtual,case=case,stage=stage),permit.quote


async def run(case):
    require(case in CASES,"unknown_case")
    clock=Clock()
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
                held=db.execute("SELECT reserved,actual FROM calls WHERE id=?",(HOLD_ID,)).fetchone()
        return dict(case=case,status=report["status"],reason=report["reason"],
                    simulated_elapsed_s=round(clock.now,3),refreshes=len(driver.refresh_trace),
                    refresh_trace=driver.refresh_trace,mcp_fixture_calls=len(calls),
                    post_fixture_calls=sum(w.methods.count("POST") for w in driver.wires),
                    context_closed=report["context_closed"],fixture_ledger=ledger,
                    legacy_hold_preserved=held==(HOLD,None),legacy_hold_nano_usd=HOLD)


def demo():
    results=[asyncio.run(run(c)) for c in CASES]
    mismatches=[]
    for r in results:
        ok=(r["legacy_hold_preserved"] and r["fixture_ledger"]["stopped"] and
            r["fixture_ledger"]["scope_stopped"] and r["context_closed"])
        if r["case"]=="complete":
            ok &= (r["status"]=="answered" and r["post_fixture_calls"]==6 and r["mcp_fixture_calls"]==5
                   and r["refreshes"]==6 and r["fixture_ledger"]["reserved_nano_usd"]==HOLD)
        else:
            ok &= r["status"]=="abstain"
            if r["case"] in ("expired_authorization","stale_evidence","insufficient_margin","changed_pricing",
                             "unexpected_usage","low_credit","manual_stop","late_before_marker"):
                ok &= r["post_fixture_calls"]==0 and r["fixture_ledger"]["post_markers"]==0
            if r["case"] in ("later_usage_change","later_stale_evidence"):
                ok &= r["post_fixture_calls"]==3 and r["fixture_ledger"]["post_markers"]==3
        if not ok: mismatches.append(r["case"])
    return dict(version=VERSION,mode="offline-virtual-timing",scenarios=len(results),
                matched=len(results)-len(mismatches),mismatches=mismatches,
                authorization_s=AUTH_SECONDS,scope_s=SCOPE_SECONDS,evidence_s=EVIDENCE_SECONDS,
                minimum_dispatch_margin_s=ADMISSION_SECONDS,real_llm_calls=0,real_mcp_calls=0,
                network_calls=0,real_ledger_used=False,spending_authorized=False,live_ready=False,cases=results)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--version",action="version",version=VERSION)
    p.add_argument("--demo",action="store_true",required=True)
    p.parse_args()
    r=demo()
    print(json.dumps(r,indent=2))
    raise SystemExit(bool(r["mismatches"]))
