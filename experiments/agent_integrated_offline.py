"""F4.4C.3: combine LLM adapter, accounting and MCP flow as fixtures only.

No credentials, provider connection, official MCP process, or real ledger path.
"""
import argparse
import hashlib
import json

from backend.agent.contracts import ContractError
from backend.agent.llm_adapter import ProposalSession, AdapterError
from backend.security.budget import BudgetDenied
from experiments import agent_flow
from experiments.agent_llm_adapter import ROUTE
from experiments import agent_query_budget as accounting

VERSION="0.1.0"
INPUT_BOUND=8000  # assumed only for fixture, not tokenized real inputs
OUTPUT_BOUND=1500
FAULTS={
    "budget_denied":("abstain","budget_denied"),
    "ambiguous_post":("abstain","ambiguous_post"),
    "delayed_lookup":("abstain","delayed_lookup"),
    "charge_mismatch":("abstain","economic_gate"),
    "overrun":("abstain","economic_gate"),
    "wrong_reported_model":("abstain","reported_identity_mismatch"),
    "unknown_fee_usage":("abstain","economic_gate"),
}
CASES=agent_flow.SCENARIOS+tuple(FAULTS)


class FixtureDriver:
    """Proposal gate: no downstream MCP dispatch until synthetic settlement."""
    def __init__(self,ledger,question,fault=None):
        self.ledger=ledger
        self.question=question
        self.fault=fault
        self.adapter=None
        self.trace=[]
        self.recovery=None

    def __call__(self,ctx,stage,mode,raw):
        if self.adapter is None:
            self.adapter=ProposalSession(ctx,self.question,ROUTE)
        if self.adapter.ctx is not ctx:
            raise AdapterError("foreign_context")
        prepared=self.adapter.prepare(mode)
        digest=hashlib.sha256(prepared.body_json.encode("utf-8")).hexdigest()
        trace={"stage":stage,"mode":mode,"request_sha256":digest,"post_marked":False,"downstream_released":False}
        self.trace.append(trace)
        try:
            rid,maximum=accounting.reserve(self.ledger,stage,input_bound=INPUT_BOUND,output_bound=OUTPUT_BOUND,
                                           request_hash=digest)
            trace["reservation_nano_usd"]=maximum
            self.ledger.mark_attempted(rid)
            trace["post_marked"]=True
        except BudgetDenied:
            self.adapter.close()
            raise AdapterError("budget_denied") from None
        # Faults introduced only at the fourth proposal, except preflight cap.
        fault=self.fault if stage=="groups" else None
        if fault=="ambiguous_post":
            self.ledger.uncertain(rid)
            self.adapter.close()
            trace["status"]="uncertain_stopped"
            raise AdapterError("ambiguous_post")
        cost="0.002000" if fault=="overrun" else "0.000060"
        completion,generation=accounting.fixture(stage,cost=cost)
        completion["choices"]=[{"index":0,"finish_reason":"stop" if mode=="structured" else "tool_calls",
                                "message":json.loads(raw)}]
        if fault=="charge_mismatch":
            generation["data"]["total_cost"]="0.0000600001"
        elif fault=="wrong_reported_model":
            completion["model"]=generation["data"]["model"]="fixture/other"
        elif fault=="unknown_fee_usage":
            generation["data"]["num_media_prompt"]=None
        # Keep charge anchor before semantic validation; no prose journaled.
        try:
            recorded=self.ledger.record_completion(rid,completion,semantic_valid=None)
        except BudgetDenied:
            self.adapter.close()
            raise AdapterError("completion_not_recorded") from None
        semantic_error=None
        try:
            self.adapter.consume(prepared,json.dumps(completion))
        except ContractError as exc:
            semantic_error=exc
        try:
            if recorded["semantic_pending"]:
                self.ledger.record_semantic(rid,semantic_error is None)
        except BudgetDenied:
            self.ledger.uncertain(rid,"invalid_completion")
            self.adapter.close()
            raise AdapterError("semantic_journal_failed") from None
        if fault=="delayed_lookup":
            self.ledger.uncertain(rid,"lookup_unavailable")
            self.recovery=(rid,generation)
            trace["status"]="uncertain_stopped"
            self.adapter.close()
            raise AdapterError("delayed_lookup")
        try:
            outcome=self.ledger.settle(rid,generation)
        except BudgetDenied:
            self.ledger.uncertain(rid,"uncorroborated_charge")
            self.adapter.close()
            raise AdapterError("economic_gate") from None
        trace.update(outcome)
        if not outcome["proposal_may_continue"] or semantic_error is not None:
            self.adapter.close()
            if semantic_error is not None:
                raise semantic_error
            raise AdapterError("economic_gate")
        trace["downstream_released"]=True

    def close(self):
        if self.adapter is not None:
            self.adapter.close()


def run_case(case):
    if case not in CASES:
        raise ValueError("Unknown fixture case")
    base=case if case in agent_flow.SCENARIOS else "success"
    fault=case if case in FAULTS else None
    with accounting.OfflineQueryBudget(cap=1_000_000 if fault=="budget_denied" else accounting.QUERY_CAP) as ledger:
        driver=FixtureDriver(ledger,agent_flow.QUESTION,fault)
        try:
            result=agent_flow.run_case(base,proposal_handler=driver)
        finally:
            driver.close()
            # Stop the one-query temporary ledger on every exit.
            ledger.budget.stop()
        before=ledger.status()
        recovery=None
        if driver.recovery is not None:
            rid,generation=driver.recovery
            recovery=ledger.recover(rid,generation)
        result.update(case=case,accounting_trace=driver.trace,fixture_ledger=ledger.status(),
                      before_recovery=before if recovery else None,recovery=recovery,
                      fixture_adapter_closed=driver.adapter is None or driver.adapter.closed,
                      ledger_used=True,fixture_ledger_used=True,real_ledger_used=False,exact_route_verified=False,maximum_real_cost_verified=False)
        return result


def demo():
    results=[run_case(case) for case in CASES]
    expected=agent_flow.EXPECTED|FAULTS
    matches=sum((r["status"],r["reason"])==expected[r["case"]]
                and r["context_closed"] and r["fixture_mcp_closed"] and r["fixture_adapter_closed"]
                and r["fixture_ledger"]["stopped"] for r in results)
    success=next(r for r in results if r["case"]=="success")
    return {"version":VERSION,"mode":"integrated-offline-fixtures","scenarios":len(results),"matched":matches,
            "answered":sum(r["status"]=="answered" for r in results),
            "clarified":sum(r["status"]=="clarify" for r in results),
            "abstained":sum(r["status"]=="abstain" for r in results),
            "real_llm_calls":0,"real_mcp_calls":0,"network_calls":0,"real_ledger_used":False,
            "all_contexts_closed":all(r["context_closed"] and r["fixture_mcp_closed"] and r["fixture_adapter_closed"] for r in results),
            "all_fixture_ledgers_stopped":all(r["fixture_ledger"]["stopped"] for r in results),
            "live_ready":False,"maximum_real_cost_verified":False,"exact_route_verified":False,
            "success_fixture_ledger":success["fixture_ledger"],
            "economic_faults":[{"case":r["case"],"status":r["status"],"reason":r["reason"],
                                "mcp_fixture_calls":r["mcp_fixture_calls"],
                                "post_markers":r["fixture_ledger"]["post_markers"],
                                "reserved_nano_usd":r["fixture_ledger"]["reserved_nano_usd"],
                                "stopped":r["fixture_ledger"]["stopped"]} for r in results if r["case"] in FAULTS],
            "mismatches":[{"case":r["case"],"status":r["status"],"reason":r["reason"]} for r in results
                          if (r["status"],r["reason"])!=expected[r["case"]]]}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version",action="version",version=VERSION)
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--demo",action="store_true")
    group.add_argument("--case",choices=CASES)
    args=parser.parse_args()
    result=demo() if args.demo else run_case(args.case)
    print(json.dumps(result,indent=2,ensure_ascii=True))
    return 0 if not args.demo or result["matched"]==result["scenarios"] else 1


if __name__=="__main__":
    raise SystemExit(main())
