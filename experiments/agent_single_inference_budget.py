"""F4.4D.3.19: one economic stage and separate local journal, offline only.

Temporary synthetic ledger, no real path, key, permission, migration or network.
The reported v8 amounts are fixture inputs, not an audit of the actual ledger.
"""
import argparse
import asyncio
from datetime import datetime, timezone
from fractions import Fraction
import json
from time import monotonic

from backend.agent.llm_adapter import AdapterError
from backend.security.budget import BudgetDenied
from backend.security.preflight import Quote, bounds
from backend.security.pricing import NANO
from experiments import agent_deferred_economics as economic
from experiments import agent_delegated_flow as delegated
from experiments import agent_deterministic_flow as deterministic
from experiments import agent_durable_query as durable
from experiments import agent_metadata_adaptation as adapted
from experiments import agent_metadata_sync as sync
from experiments import agent_mcp_population as population
from experiments import agent_timing_rehearsal as timing
from experiments import agent_wire_integration as integration

VERSION = "0.1.0"
BASELINE = 564288
HOLD = timing.HOLD
NEW_CAP = HOLD
COST = economic.COST
STAGES = deterministic.LOCAL_STAGES
require = durable.require
# Expected result, paid POST markers, MCP attempt markers, completed local stages.
CASES = {
    "success": ("answered",1,5,5),
    "terminal_lag": ("answered",1,5,5),
    "terminal_foreign": ("answered",1,5,5),
    "wrong_date": ("abstain",1,0,0),
    "wrong_model": ("abstain",1,0,0),
    "extra_nonzero": ("abstain",1,0,0),
    "unexpected_usage": ("abstain",0,0,0),
    "low_credit": ("abstain",0,0,0),
    "changed_pricing": ("abstain",0,0,0),
    "expired_authorization": ("abstain",0,0,0),
    "stale_evidence": ("abstain",0,0,0),
    "late_before_marker": ("abstain",0,0,0),
    "ambiguous_post": ("abstain",1,0,0),
    "lookup_unavailable": ("abstain",1,0,0),
    "charge_mismatch": ("abstain",1,0,0),
    "missing_group_data": ("abstain",1,3,2),
    "wrong_value": ("abstain",1,5,4),
    "expired_after_mcp": ("abstain",1,3,2),
    "expired_before_answer": ("abstain",1,5,5),
    "local_failure": ("abstain",1,3,2),
}
PENDING = {"late_before_marker","ambiguous_post","lookup_unavailable","charge_mismatch"}


class Accounting(timing.Accounting):
    def __init__(self, budget, clock):
        super().__init__(budget, clock)
        self.cap, self.input_cap, self.output_cap = NEW_CAP, 16000, 1500

    def reserve(self,stage,quote,input_bound,output_bound,request_hash,**kwargs):
        require(stage == "interpret" and (input_bound,output_bound)==(16000,1500),
                "single_inference_policy")
        require(bounds(quote,input_bound,output_bound)[0] == NEW_CAP,"unexpected_reservation")
        return super().reserve(stage,quote,input_bound,output_bound,request_hash,**kwargs)


def confirmed(db):
    rows = db.execute("""SELECT j.stage,j.state,c.actual,j.cost_fraction,j.gen,j.identity_ok,j.semantic_ok,
        j.accounted_prompt,j.accounted_completion,j.attempted,j.settled_at,c.reserved
        FROM journal j JOIN calls c USING(id)""").fetchall()
    require(len(rows)==1,"single_anchor_required")
    stage,state,actual,anchor,gen,identity,semantic,prompt,output,attempted,settled,reserved=rows[0]
    require(stage=="interpret" and state=="settled" and type(actual) is int and 0<=actual<=NEW_CAP
            and anchor is not None and Fraction(anchor)*NANO==actual
            and gen and identity==semantic==1 and type(prompt) is int and 0<=prompt<=16000
            and type(output) is int and 0<=output<=1500 and attempted and settled and reserved==NEW_CAP,
            "single_anchor_unverified")
    require(db.execute("SELECT id,reserved FROM calls WHERE actual IS NULL").fetchall()==[(timing.HOLD_ID,HOLD)],
            "unexpected_pending")
    require(db.execute("SELECT COALESCE(SUM(actual),0) FROM calls").fetchone()==(BASELINE+actual,),
            "scope_cost_mismatch")
    require(db.execute("SELECT o.observed,o.request_hash,o.quote_time FROM observation o JOIN journal j ON o.request_hash=j.request_hash AND o.quote_time=j.quote_time").fetchone()
            ==(BASELINE, *db.execute("SELECT request_hash,quote_time FROM journal").fetchone()),"observation_binding")
    return actual


def journal_rows(db,table):
    require(table in ("mcp_journal","local_journal"),"journal_name")
    return db.execute(f"SELECT ordinal,stage FROM {table} ORDER BY ordinal").fetchall()


class Lease(timing.Lease):
    scope_seconds = timing.SCOPE_SECONDS
    def __init__(self,root,nonce,clock,case,*,grant):
        self.ticket = None
        super().__init__(root,nonce,clock,case,grant=grant)

    def _accounting_engine(self,budget):
        return Accounting(budget,self.virtual)

    def observe(self,payloads,digest,started):
        with self.mutex:
            self._owned()
            require(self.active and self.ticket is None,"scope_or_ticket")
            timing.admission(self.virtual.now,0,0,started)
            with self.budget.transaction() as db:
                require(not self.engine._stopped(db),"scope_stopped")
                require(db.execute("SELECT COUNT(*) FROM journal").fetchone()==(0,)
                        and db.execute("SELECT COUNT(*) FROM observation").fetchone()==(0,),
                        "single_observation_only")
                require(db.execute("SELECT COALESCE(SUM(actual),0) FROM calls").fetchone()==(BASELINE,)
                        and db.execute("SELECT id,reserved FROM calls WHERE actual IS NULL").fetchall()==[(timing.HOLD_ID,HOLD)],
                        "baseline_changed")
                assessment=economic.assess(payloads,BASELINE,[],BASELINE)
                require(assessment["accepted"] and assessment["aggregate_exact"],"metadata_denied")
                stamp=datetime.now(timezone.utc)
                quote=Quote(adapted.ROUTE.requested_model,"0.03","0.20","0.00072",
                            economic.decimal_nano(assessment["conservative_key_remaining_nano_usd"]),
                            "0.10",stamp,True)
                require(bounds(quote,16000,1500)[0]==NEW_CAP,"reservation_mismatch")
                db.execute("INSERT INTO observation VALUES (1,?,?,?)",(BASELINE,digest,stamp.isoformat()))
            self.evidence_at=started
            self.ticket=(quote,digest)
            return quote

    def reserve(self,stage,quote,input_bound,output_bound,request_hash,**kwargs):
        with self.mutex:
            self._owned()
            require(stage=="interpret" and self.ticket==(quote,request_hash),"single_observation_ticket_required")
            self.ticket=None
            return super().reserve(stage,quote,input_bound,output_bound,request_hash,**kwargs)

    def _local_guard(self,db):
        require(self.active and not self.engine._stopped(db),"local_scope_stopped")
        confirmed(db)
        require(db.execute("SELECT COUNT(*) FROM observation").fetchone()==(1,),"observation_missing")
        m=journal_rows(db,"mcp_journal")
        l=journal_rows(db,"local_journal")
        require(m==[(i+1,s) for i,s in enumerate(STAGES[:len(m)])]
                and l==m[:len(l)] and len(l)<=len(m)<=min(len(l)+1,5),"local_sequence_invalid")
        return m,l

    def mcp_attempt(self, tool):
        with self.mutex:
            self._owned()
            with self.budget.transaction() as db:
                m,l=self._local_guard(db)
                require(len(m)==len(l)<5 and tool==population.REQUIRED[len(m)],"mcp_sequence")
                db.execute("INSERT INTO mcp_journal VALUES (?,?,?)",(len(m)+1,STAGES[len(m)],durable.accounting.utc()))

    def local_complete(self,stage):
        with self.mutex:
            self._owned()
            with self.budget.transaction() as db:
                m,l=self._local_guard(db)
                require(len(m)==len(l)+1 and stage==m[-1][1],"local_sequence")
                db.execute("INSERT INTO local_journal VALUES (?,?,?)",(len(l)+1,stage,durable.accounting.utc()))

    def snapshot(self):
        state=self.status()
        with self.budget.transaction() as db:
            m,l=journal_rows(db,"mcp_journal"),journal_rows(db,"local_journal")
            held=db.execute("SELECT reserved,actual FROM calls WHERE id=?",(timing.HOLD_ID,)).fetchone()
            rows=db.execute("SELECT stage,state FROM journal").fetchall()
            require(len(rows)<=1 and (not rows or rows[0][0]=="interpret"),"single_journal_invalid")
            require(m==[(i+1,s) for i,s in enumerate(STAGES[:len(m)])] and l==m[:len(l)]
                    and len(l)<=len(m)<=min(len(l)+1,5),"local_sequence_invalid")
            if m:
                confirmed(db)
            state.update(mcp_attempt_markers=len(m), local_stages_completed=len(l),
                         local_stages=[s for _,s in l], historical_hold_nano_usd=HOLD,
                         query_reserved_nano_usd=state["reserved_nano_usd"]-HOLD,
                         legacy_hold_preserved=held==(HOLD,None),
                         initial_observations=db.execute("SELECT COUNT(*) FROM observation").fetchone()[0])
        return state


class Fixture(timing.Fixture):
    def __init__(self,clock,case):
        super().__init__(clock,case)
        with self.ledger.transaction() as db:
            db.execute("UPDATE calls SET actual=? WHERE id=?",(BASELINE,durable.HISTORY_ID))
            db.execute("CREATE TRIGGER single_journal_insert BEFORE INSERT ON journal WHEN NEW.stage!='interpret' OR EXISTS(SELECT 1 FROM journal) BEGIN SELECT RAISE(ABORT,'one inference only'); END")
            db.execute("CREATE TRIGGER single_journal_delete BEFORE DELETE ON journal BEGIN SELECT RAISE(ABORT,'journal immutable'); END")
            db.execute("CREATE TRIGGER single_journal_identity BEFORE UPDATE OF id,stage,request_hash,quote_time ON journal BEGIN SELECT RAISE(ABORT,'journal identity immutable'); END")
            db.execute("CREATE TABLE observation (id INTEGER PRIMARY KEY CHECK(id=1), observed INTEGER NOT NULL, request_hash TEXT NOT NULL, quote_time TEXT NOT NULL)")
            for table in ("mcp_journal","local_journal"):
                db.execute(f"""CREATE TABLE {table} (ordinal INTEGER PRIMARY KEY CHECK(ordinal BETWEEN 1 AND 5),
                    stage TEXT NOT NULL UNIQUE CHECK(stage=CASE ordinal WHEN 1 THEN 'operations' WHEN 2 THEN 'tables'
                    WHEN 3 THEN 'groups' WHEN 4 THEN 'values' WHEN 5 THEN 'respond' END), recorded_at TEXT NOT NULL)""")
            for table in ("observation","mcp_journal","local_journal"):
                for action in ("UPDATE","DELETE"):
                    db.execute(f"CREATE TRIGGER {table}_{action.lower()} BEFORE {action} ON {table} BEGIN SELECT RAISE(ABORT,'journal immutable'); END")
            # The insertion checks are also enforced in Python, including cost,
            # time and observation binding. SQL protects structural invariants.
            ready="(SELECT state FROM query_scope WHERE id=1)='active' AND (SELECT stopped FROM query_scope WHERE id=1)=0 AND EXISTS(SELECT 1 FROM journal WHERE stage='interpret' AND state='settled' AND identity_ok=1 AND semantic_ok=1)"
            db.execute(f"""CREATE TRIGGER mcp_insert_guard BEFORE INSERT ON mcp_journal
                WHEN NOT ({ready} AND NEW.ordinal=(SELECT COUNT(*)+1 FROM mcp_journal)
                    AND (SELECT COUNT(*) FROM mcp_journal)=(SELECT COUNT(*) FROM local_journal))
                BEGIN SELECT RAISE(ABORT,'mcp sequence'); END""")
            db.execute(f"""CREATE TRIGGER local_insert_guard BEFORE INSERT ON local_journal
                WHEN NOT ({ready} AND NEW.ordinal=(SELECT COUNT(*)+1 FROM local_journal)
                    AND EXISTS(SELECT 1 FROM mcp_journal WHERE ordinal=NEW.ordinal AND stage=NEW.stage))
                BEGIN SELECT RAISE(ABORT,'local sequence'); END""")

    def lease(self,*,grant=False):
        return Lease(self.root,self.nonce,self.virtual,self.case,grant=grant)


class Driver(delegated.Driver):
    def __init__(self,lease,case):
        super().__init__(lease,"total")
        self.single_case=case
        self.virtual=lease.virtual
        self.deadline=monotonic()+timing.SCOPE_SECONDS
        self.refreshes=0

    def protocol(self,stage,raw,digest):
        require(stage=="interpret" and self.refreshes==0,"single_inference_only")
        self.refreshes+=1
        case=self.single_case
        started=self.virtual.now
        payloads=sync.fixture_payloads(BASELINE)
        self.virtual.advance(2)
        if case=="expired_authorization": self.virtual.advance(180)
        if case=="stale_evidence": self.virtual.advance(60)
        if case=="unexpected_usage": payloads=sync.fixture_payloads(BASELINE+1)
        if case=="low_credit": payloads[0]["data"]["limit_remaining"]="0.0016"
        if case=="changed_pricing": payloads[2]["data"]["endpoints"][0]["pricing"]["prompt"]="0.01"
        q=self.lease.observe(payloads,digest,started)
        c,g=adapted.responses(stage,raw,case if case in ("wrong_model","extra_nonzero","charge_mismatch") else "observed_shape")
        msg=c["choices"][0]["message"]
        msg["content"]=json.dumps(delegated.fixture_proposal(stage,json.loads(msg["content"]),case))
        fault={"ambiguous_post":"post_timeout","lookup_unavailable":"lookup_unavailable"}.get(case)
        wire=integration.ScriptedWire(c,g,fault)
        self.wires.append(wire)
        return timing.TimedHTTP(factory=wire,key="fixture-not-a-key",deadline=self.deadline,digest=digest,
                                pause=lambda _:None,clock=self.virtual,case=case,stage=stage),q


class Handler(deterministic.Handler):
    def __call__(self,ctx,stage,mode,raw):
        if stage=="groups" and self.driver.single_case=="local_failure":
            raise AdapterError("fixture_local_failure")
        super().__call__(ctx,stage,mode,raw)
        if stage!="interpret":
            try:
                self.driver.lease.local_complete(stage)
            except BudgetDenied as exc:
                raise AdapterError(str(exc)) from None


def terminal_assessment(state,observed):
    """Read-only aggregate classification, never authority to release or retry."""
    expected=state["spent_nano_usd"]
    if state["query_reserved_nano_usd"]:
        relation="pending_or_unverified_cost"
    elif observed==expected:
        relation="exact_confirmed_total"
    elif observed==BASELINE and expected>BASELINE:
        relation="confirmed_prefix_lag"
    else:
        relation="unexpected_usage"
    return dict(relation=relation,observed_nano_usd=observed,expected_nano_usd=expected,
                next_scope_requires_exact_usage=True,spending_authorized=False,reservation_release_authorized=False)


async def run(case):
    require(case in CASES,"unknown_case")
    clock=timing.Clock()
    rows=deterministic.records_for(case)
    calls=[]
    report=population.new_report()
    with Fixture(clock,case) as fixture:
        with fixture.lease(grant=True) as lease:
            driver=Driver(lease,case)
            handler=Handler(driver)
            async def call(tool,args):
                try:
                    lease.mcp_attempt(tool)
                except BudgetDenied as exc:
                    raise population.Stop(str(exc)) from None
                calls.append(tool)
                clock.advance(2)
                if case=="expired_after_mcp" and len(calls)==3: clock.advance(180)
                payload=json.dumps(rows[len(calls)-1])
                return {"tool":tool,"status":"ok","isError":False,"result":{
                    "structuredContent":{"result":payload},"content":[{"type":"text","text":payload}]}}
            try:
                await population.flow(call,report,proposal_handler=handler)
                if case=="expired_before_answer": clock.advance(180)
            finally: driver.close()
        with fixture.lease() as lease:
            state=lease.snapshot()
        retry_denied=durable.denied_grant(fixture)
        if report["status"]=="answered" and not (
            state["post_markers"]==state["settled_calls"]==state["reservations"]==1
            and state["mcp_attempt_markers"]==state["local_stages_completed"]==len(calls)==5
            and state["query_reserved_nano_usd"]==0 and state["query_spent_nano_usd"]<=NEW_CAP
            and state["scope_state"]=="closed" and state["scope_stopped"] and state["stopped"]
            and state["legacy_hold_preserved"] and retry_denied and clock.now<timing.AUTH_SECONDS
            and report["context_closed"] and all(e["accepted"] for e in handler.trace)
        ):
            report.update(status="abstain",reason="single_final_gate",response=None,evidence=None)
        observed=BASELINE if case=="terminal_lag" else state["spent_nano_usd"]+1 if case=="terminal_foreign" else state["spent_nano_usd"]
        return dict(case=case,status=report["status"],reason=report["reason"],
                    fixture_ledger=state,post_fixture_calls=sum(w.methods.count("POST") for w in driver.wires),
                    mcp_fixture_calls=len(calls),metadata_fixture_refreshes=driver.refreshes,
                    local_stages_completed=state["local_stages_completed"],retry_denied=retry_denied,
                    context_closed=report["context_closed"],terminal_aggregate=terminal_assessment(state,observed),
                    synthetic_value=report["evidence"]["value"] if report["status"]=="answered" else None,
                    network_calls=0,real_llm_calls=0,real_mcp_calls=0,real_ledger_used=False,spending_authorized=False,live_ready=False)


def matched(r):
    status,posts,mcp,local=CASES[r["case"]]
    state=r["fixture_ledger"]
    pending=r["case"] in PENDING
    expected_cost=COST if posts and not pending else 0
    return (r["status"]==status and r["post_fixture_calls"]==state["post_markers"]==posts
        and r["mcp_fixture_calls"]==state["mcp_attempt_markers"]==mcp and state["local_stages_completed"]==local
        and state["query_spent_nano_usd"]==expected_cost and state["query_reserved_nano_usd"]==(NEW_CAP if pending else 0)
        and state["scope_state"]=="closed" and state["scope_stopped"] and state["stopped"]
        and r["retry_denied"] and state["legacy_hold_preserved"] and r["context_closed"]
        and (r["synthetic_value"]==1234 if status=="answered" else r["synthetic_value"] is None))


def demo():
    results=[asyncio.run(run(case)) for case in CASES]
    mismatches=[r["case"] for r in results if not matched(r)]
    return dict(version=VERSION,mode="offline-single-inference-budget",scenarios=len(results),
                matched=len(results)-len(mismatches),mismatches=mismatches,
                max_new_reservation_nano_usd=NEW_CAP,historical_hold_nano_usd=HOLD,
                max_post_markers=1,max_local_stages=5,answered=sum(r["status"]=="answered" for r in results),
                abstained=sum(r["status"]=="abstain" for r in results),network_calls=0,real_llm_calls=0,
                real_mcp_calls=0,real_ledger_used=False,spending_authorized=False,live_ready=False)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version",action="version",version=VERSION)
    g=parser.add_mutually_exclusive_group(required=True)
    g.add_argument("--demo",action="store_true")
    g.add_argument("--case",choices=CASES)
    args=parser.parse_args()
    r=demo() if args.demo else asyncio.run(run(args.case))
    print(json.dumps(r,indent=2))
    return int(bool(r["mismatches"]) if args.demo else not matched(r))


if __name__=="__main__":
    raise SystemExit(main())
