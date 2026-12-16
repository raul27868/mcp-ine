"""F4.4C.2: accounting state machine ONLY for a temporary synthetic ledger.

No caller-supplied path, credentials, network or real dispatch. SQLite journal and
Budget's calls/control rows share one transaction in this experimental ledger.
"""
import argparse
from datetime import datetime, timezone
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import re
import sqlite3
from tempfile import TemporaryDirectory
from time import monotonic
from uuid import uuid4

from backend.agent.contracts import STAGES
from backend.security.budget import Budget, BudgetDenied, amount
from backend.security.limits import MAX_INPUT_TOKENS, MAX_OUTPUT_TOKENS, MAX_LLM_CALLS, MAX_QUERY_SECONDS
from backend.security.preflight import Quote, bounds, MAX_EVIDENCE_AGE
from backend.security.pricing import dollars, ceil_fraction, NANO
from experiments.agent_llm_adapter import ROUTE

VERSION = "0.1.4"
QUERY_CAP = 10_000_000  # 0.01 USD, fixture only, NOT approval of real spend
QUERY_INPUT_CAP = 60_000
QUERY_OUTPUT_CAP = 9_000
EXTRAS = ("native_tokens_reasoning","num_search_results","num_fetches","num_media_prompt",
          "num_media_completion","num_input_audio_prompt")


def require(ok, code):
    if not ok:
        raise BudgetDenied(code)


def utc():
    return datetime.now(timezone.utc).isoformat()


def count(value):
    return value if type(value) is int and 0 <= value <= 10**9 else None


def initialize_journal(db):
    db.execute("CREATE TABLE query_policy (id INTEGER PRIMARY KEY, credit_floor INTEGER)")
    db.execute("INSERT INTO query_policy VALUES (1,NULL)")
    db.execute("""CREATE TABLE journal (
        id TEXT PRIMARY KEY, stage TEXT NOT NULL UNIQUE, request_hash TEXT NOT NULL,
        state TEXT NOT NULL, input_bound INTEGER NOT NULL, output_bound INTEGER NOT NULL,
        created TEXT NOT NULL, quote_time TEXT NOT NULL, attempted TEXT, completion_at TEXT,
        gen TEXT UNIQUE, cost_fraction TEXT, reported_prompt INTEGER, reported_completion INTEGER,
        identity_ok INTEGER, semantic_ok INTEGER,
        accounted_prompt INTEGER, accounted_completion INTEGER,
        issues TEXT, settled_at TEXT)""")


class OfflineQueryBudget:
    """Owns its temporary directory. No API accepts a real ledger path."""
    route = ROUTE
    def __init__(self, *, cap=QUERY_CAP, input_cap=QUERY_INPUT_CAP, output_cap=QUERY_OUTPUT_CAP, clock=monotonic):
        require(type(cap) is int and 0 < cap <= QUERY_CAP,"invalid_query_cap")
        require(type(input_cap) is int and 0 < input_cap <= QUERY_INPUT_CAP,"invalid_input_cap")
        require(type(output_cap) is int and 0 < output_cap <= QUERY_OUTPUT_CAP,"invalid_output_cap")
        self.temp=TemporaryDirectory(prefix="ine-fixture-budget-")
        self.budget=Budget(Path(self.temp.name).resolve()/"fixture.sqlite")
        self.cap,self.input_cap,self.output_cap=cap,input_cap,output_cap
        self.clock=clock
        self.started=clock()
        with self.budget.transaction() as db:
            initialize_journal(db)

    def __enter__(self):
        return self

    def __exit__(self,*args):
        self.temp.cleanup()

    def _time_ok(self):
        return 0 <= self.clock()-self.started < MAX_QUERY_SECONDS

    @staticmethod
    def _stop(db):
        db.execute("UPDATE control SET stopped=1 WHERE id=1")

    def _stopped(self, db):
        return bool(db.execute("SELECT stopped FROM control WHERE id=1").fetchone()[0])

    def _admit(self, db, maximum, remaining, day):
        self.budget._check(db, maximum, remaining, day)

    @staticmethod
    def _row(db,rid):
        db.row_factory=sqlite3.Row
        row=db.execute("SELECT j.*,c.actual,c.reserved FROM journal j JOIN calls c ON c.id=j.id WHERE j.id=?",(rid,)).fetchone()
        require(row is not None,"unknown_reservation")
        return row

    def reserve(self,stage,quote,input_bound,output_bound,request_hash,*,simulated_authorization=False):
        require(simulated_authorization is True,"simulation_not_authorized")
        require(isinstance(quote,Quote) and quote.model==self.route.requested_model,"fixture_model_mismatch")
        require(type(request_hash) is str and re.fullmatch(r"[a-f0-9]{64}",request_hash),"invalid_request_hash")
        require(self._time_ok(),"query_timeout")
        maximum,remaining=bounds(quote,input_bound,output_bound)
        with self.budget.transaction() as db:
            n,spent,prompt,completion=db.execute("""SELECT COUNT(*),COALESCE(SUM(c.actual),0),
                COALESCE(SUM(j.accounted_prompt),0),COALESCE(SUM(j.accounted_completion),0)
                FROM journal j JOIN calls c ON c.id=j.id""").fetchone()
            require(n < min(len(STAGES),MAX_LLM_CALLS) and stage==STAGES[n],"stage_or_call_limit")
            require(spent+maximum<=self.cap,"query_cost_limit")
            require(prompt+input_bound<=self.input_cap and completion+output_bound<=self.output_cap,"query_token_limit")
            floor=db.execute("SELECT credit_floor FROM query_policy WHERE id=1").fetchone()[0]
            if floor is None:
                floor=remaining
                db.execute("UPDATE query_policy SET credit_floor=? WHERE id=1",(floor,))
            # Do not refresh away prior spend with a repeated quote.
            available=max(0,min(remaining,floor-spent))
            day=datetime.now(timezone.utc).date().isoformat()
            self._admit(db,maximum,available,day)
            rid=uuid4().hex
            db.execute("INSERT INTO calls VALUES (?,?,?,NULL)",(rid,day,maximum))
            db.execute("""INSERT INTO journal(id,stage,request_hash,state,input_bound,output_bound,created,quote_time)
                       VALUES (?,?,?,'reserved',?,?,?,?)""",(rid,stage,request_hash,input_bound,output_bound,utc(),quote.observed_at.isoformat()))
        return rid,maximum

    def mark_attempted(self,rid):
        """Persist a synthetic POST marker before a simulated attempt. Never sends anything."""
        with self.budget.transaction() as db:
            row=self._row(db,rid)
            require(row["state"]=="reserved" and row["actual"] is None,"attempt_already_started")
            age=datetime.now(timezone.utc)-datetime.fromisoformat(row["quote_time"])
            reason=None
            if self._stopped(db):
                reason="ledger_stopped"
            elif not self._time_ok():
                reason="query_timeout"
            elif not 0<=age.total_seconds()<=MAX_EVIDENCE_AGE.total_seconds():
                reason="stale_quote_before_marker"
            if reason:
                self._stop(db)
                db.execute("UPDATE journal SET state='blocked_before_attempt',issues=? WHERE id=?",(json.dumps([reason]),rid))
            else:
                db.execute("UPDATE journal SET state='attempted',attempted=? WHERE id=?",(utc(),rid))
        if reason:
            raise BudgetDenied(reason)

    def uncertain(self,rid,reason="ambiguous_attempt"):
        require(reason in ("ambiguous_attempt","lookup_unavailable","invalid_completion","uncorroborated_charge"),"invalid_reason")
        with self.budget.transaction() as db:
            row=self._row(db,rid)
            require(row["state"] in ("attempted","completion_recorded","uncertain") and row["actual"] is None,"not_pending_attempt")
            self._stop(db)
            db.execute("UPDATE journal SET state='uncertain',issues=? WHERE id=?",(json.dumps([reason]),rid))

    def record_completion(self,rid,completion,*,semantic_valid):
        """Corroboration material only. No raw text; no proposal released here."""
        try:
            require(type(completion) is dict,"invalid_completion")
            gen=completion.get("id")
            require(type(gen) is str and re.fullmatch(r"gen-[A-Za-z0-9_-]{1,200}",gen),"invalid_completion")
            usage=completion.get("usage")
            require(type(usage) is dict,"invalid_completion")
            cost=dollars(usage.get("cost"))
            # Fraction text retains exact cost, not a pre-rounded approximation.
            p,c,t=(count(usage.get(k)) for k in ("prompt_tokens","completion_tokens","total_tokens"))
            identity=self.route.completion_identity_matches(completion.get("model"),completion.get("provider"))
            usage_ok=("error" not in completion and p is not None and c is not None and t==p+c)
            sem=None if semantic_valid is None and usage_ok else int(semantic_valid is True and usage_ok)
            with self.budget.transaction() as db:
                row=self._row(db,rid)
                require(row["state"]=="attempted" and row["actual"] is None,"not_awaiting_completion")
                require(not db.execute("SELECT 1 FROM journal WHERE gen=?",(gen,)).fetchone(),"duplicate_generation")
                db.execute("""UPDATE journal SET state='completion_recorded',gen=?,cost_fraction=?,
                    reported_prompt=?,reported_completion=?,identity_ok=?,semantic_ok=?,completion_at=? WHERE id=?""",
                    (gen,str(cost),p,c,int(identity),sem,utc(),rid))
            return {"semantic_pending":sem is None}
        except (BudgetDenied,ValueError,TypeError):
            # Invalid completion for an attempted request leaves reservation and stop.
            # Do not alter another or already settled call.
            try:
                self.uncertain(rid,"invalid_completion")
            except BudgetDenied:
                pass
            raise BudgetDenied("completion_not_recorded") from None

    def record_semantic(self,rid,valid):
        """One-time result of local proposal validation, after completion anchor."""
        require(type(valid) is bool,"invalid_semantic_flag")
        with self.budget.transaction() as db:
            row=self._row(db,rid)
            require(row["state"]=="completion_recorded" and row["actual"] is None
                    and row["semantic_ok"] is None,"semantic_not_pending")
            db.execute("UPDATE journal SET semantic_ok=? WHERE id=?",(int(valid),rid))

    def _usage_controls(self,row,data,cost):
        issues=[]
        counts=[]
        for name,field,native,bound in (("prompt","tokens_prompt","native_tokens_prompt","input_bound"),
                                         ("completion","tokens_completion","native_tokens_completion","output_bound")):
            reported=row["reported_"+name]; remote=count(data.get(field)); native_count=count(data.get(native))
            if reported is None or remote is None or native_count is None or reported!=remote:
                issues.append(name+"_usage_unverified")
                counts.append(None)
            else:
                n=max(reported,native_count)
                counts.append(n)
                if n>row[bound]: issues.append(name+"_bound_exceeded")
        for key in EXTRAS:
            if count(data.get(key))!=0:
                issues.append("extra_usage_unknown_or_nonzero:"+key)
        return counts,issues,[]

    def _settle(self,rid,payload,*,recovery):
        with self.budget.transaction() as db:
            row=self._row(db,rid)
            require(row["actual"] is None and row["gen"] is not None and row["cost_fraction"] is not None,"no_corroboration_anchor")
            stopped=self._stopped(db)
            require((recovery and stopped and row["state"]=="uncertain") or
                    (not recovery and row["state"]=="completion_recorded"),"invalid_settlement_state")
            data=payload.get("data") if type(payload) is dict else None
            try:
                require(type(data) is dict and "error" not in payload and "error" not in data and data.get("id")==row["gen"] and data.get("is_byok") is False,"billing_source_uncertain")
                cost=dollars(data.get("total_cost"))
                require(cost==Fraction(row["cost_fraction"]),"charge_mismatch")
                actual=amount(ceil_fraction(cost*NANO),allow_zero=True)
            except (BudgetDenied,ValueError,TypeError):
                self._stop(db)
                db.execute("UPDATE journal SET state='uncertain',issues=? WHERE id=?",(json.dumps(["uncorroborated_charge"]),rid))
                return {"status":"uncertain_stopped","proposal_may_continue":False,"issues":["uncorroborated_charge"]}
            issues=[]
            if recovery: issues.append("recovery_no_continuation")
            if stopped: issues.append("ledger_already_stopped")
            if not row["identity_ok"] or data.get("model")!=self.route.reported_model or data.get("provider_name")!=self.route.reported_provider:
                issues.append("identity_mismatch")
            if not row["semantic_ok"]: issues.append("invalid_proposal_or_usage")
            counts,usage_issues,warnings=self._usage_controls(row,data,cost)
            issues.extend(usage_issues)
            total,used_i,used_o=db.execute("""SELECT COALESCE(SUM(c.actual),0),
                COALESCE(SUM(j.accounted_prompt),0),COALESCE(SUM(j.accounted_completion),0)
                FROM journal j JOIN calls c ON c.id=j.id""").fetchone()
            if actual>row["reserved"] or actual+total>self.cap: issues.append("cost_bound_exceeded")
            if counts[0] is not None and used_i+counts[0]>self.input_cap: issues.append("cumulative_prompt_limit")
            if counts[1] is not None and used_o+counts[1]>self.output_cap: issues.append("cumulative_completion_limit")
            if not self._time_ok(): issues.append("query_timeout")
            if issues: self._stop(db)
            # Charge + corroboration journal committed atomically, even for an invalid proposal.
            db.execute("UPDATE calls SET actual=? WHERE id=?",(actual,rid))
            state="settled_stopped" if issues else "settled"
            db.execute("""UPDATE journal SET state=?,accounted_prompt=?,accounted_completion=?,issues=?,settled_at=?
                WHERE id=?""",(state,*counts,json.dumps(issues+["warning:"+w for w in warnings]),utc(),rid))
            result={"status":state,"actual_nano_usd":actual,"proposal_may_continue":not issues,"issues":issues}
            if warnings: result["warnings"]=warnings
            return result

    def settle(self,rid,payload):
        return self._settle(rid,payload,recovery=False)

    def recover(self,rid,payload):
        """Simulated late GET response only; no POST/reserve/reset; stop remains."""
        return self._settle(rid,payload,recovery=True)

    def status(self):
        result=self.budget.status()
        with self.budget.transaction() as db:
            count_rows,attempts,settled,used_i,used_o,unknown=db.execute("""SELECT COUNT(*),COUNT(attempted),
                COUNT(settled_at),COALESCE(SUM(accounted_prompt),0),COALESCE(SUM(accounted_completion),0),
                COUNT(CASE WHEN settled_at IS NOT NULL AND (accounted_prompt IS NULL OR accounted_completion IS NULL) THEN 1 END)
                FROM journal""").fetchone()
            result.update(reservations=count_rows,post_markers=attempts,settled_calls=settled,
                          accounted_prompt_tokens=used_i,accounted_completion_tokens=used_o,unverified_usage_calls=unknown)
        return result


def quote(**changes):
    values=dict(model=ROUTE.requested_model,input_per_million="0.10",output_per_million="0.40",
                extra_upper_usd="0.00001",key_remaining_usd="0.10",account_remaining_usd="0.10",
                observed_at=datetime.now(timezone.utc),enabled=True)
    values.update(changes)
    return Quote(**values)


def fixture(stage,*,cost="0.000060",route=ROUTE):
    gen="gen-fixture-"+stage
    completion={"id":gen,"model":route.reported_model,"provider":route.reported_provider,
                "usage":{"cost":cost,"prompt_tokens":500,"completion_tokens":120,"total_tokens":620}}
    metadata={"data":{"id":gen,"model":route.reported_model,"provider_name":route.reported_provider,
                      "is_byok":False,"total_cost":cost,"tokens_prompt":500,"tokens_completion":120,
                      "native_tokens_prompt":520,"native_tokens_completion":125,**{x:0 for x in EXTRAS}}}
    return completion,metadata


def reserve(ledger,stage,**changes):
    args=dict(quote=quote(),input_bound=2000,output_bound=500,
              request_hash=hashlib.sha256(("fixture-"+stage).encode()).hexdigest(),simulated_authorization=True)
    args.update(changes)
    return ledger.reserve(stage,**args)


def demo():
    cases={}
    with OfflineQueryBudget() as ledger:
        trace=[]
        for stage in STAGES:
            rid,maximum=reserve(ledger,stage)
            ledger.mark_attempted(rid)
            c,g=fixture(stage)
            ledger.record_completion(rid,c,semantic_valid=True)
            trace.append({"stage":stage,"reservation_nano_usd":maximum,**ledger.settle(rid,g)})
        cases["complete_query"]={"trace":trace,"ledger":ledger.status()}
    with OfflineQueryBudget() as ledger:
        rid,_=reserve(ledger,"interpret");ledger.mark_attempted(rid);c,g=fixture("interpret")
        ledger.record_completion(rid,c,semantic_valid=True);ledger.uncertain(rid,"lookup_unavailable")
        before=ledger.status()
        recovered=ledger.recover(rid,g)
        cases["delayed_lookup"]={"before":before,"recovery":recovered,"after":ledger.status()}
    with OfflineQueryBudget() as ledger:
        rid,_=reserve(ledger,"interpret");ledger.mark_attempted(rid);ledger.uncertain(rid)
        cases["ambiguous_post"]={"ledger":ledger.status(),"automatic_recovery_available":False}
    with OfflineQueryBudget() as ledger:
        rid,_=reserve(ledger,"interpret");ledger.mark_attempted(rid);c,g=fixture("interpret",cost="0.000500")
        ledger.record_completion(rid,c,semantic_valid=True)
        cases["overrun"]={"settlement":ledger.settle(rid,g),"ledger":ledger.status()}
    return {"version":VERSION,"mode":"offline-temporary-ledger","real_llm_calls":0,"real_mcp_calls":0,
            "network_calls":0,"real_ledger_used":False,"maximum_real_cost_verified":False,"exact_route_verified":False,
            "query_cap_nano_usd":QUERY_CAP,"cases":cases}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version",action="version",version=VERSION)
    parser.add_argument("--demo",action="store_true",required=True)
    args=parser.parse_args()
    print(json.dumps(demo(),indent=2))
    return 0


if __name__=="__main__":
    raise SystemExit(main())

