"""D.3.2: adapted metadata policy on a synthetic, durable fixed-flow trial only."""
import argparse
import asyncio
from dataclasses import replace
import json

from backend.llm.agent_transport import StageHTTP
from backend.llm.metadata_policy import assess,text_only_wire
from experiments import agent_durable_query as durable
from experiments import agent_query_budget as accounting
from experiments import agent_wire_integration as integration
from experiments import agent_mcp_population as population

VERSION="0.1.0"
ROUTE=replace(durable.CANDIDATE,allow_requested_completion_label=True)
CASES=("observed_shape","normalized_completion","without_residual_consent","wrong_model","wrong_provider",
       "wrong_generation_model","unrelated_tokens","native_bound_exceeded","extra_nonzero","extra_absent",
       "cache_nonzero","unexplained_charge","charge_mismatch","invalid_proposal","lookup_unavailable","delayed_lookup")


class AdaptedHTTP(StageHTTP):
    lookup_delays=(2,4,8)  # only 404, still limited by query deadline


class AdaptedAccounting(durable._ScopedAccounting):
    def __init__(self,budget,*,accept_residual):
        super().__init__(budget)
        durable.require(self.route==durable.CANDIDATE,"candidate_required")
        self.route=ROUTE
        self.accept_residual=accept_residual is True
        self.proven_requests=set()

    def _usage_controls(self,row,data,cost):
        return assess(row,data,cost,text_only=row["id"] in self.proven_requests,
                      accept_residual=self.accept_residual)


class AdaptedLease(durable._Lease):
    """Inherits fixture-only paths; no public production factory/CLI."""
    def __init__(self,root,nonce,*,grant,accept_residual):
        self.accept_residual=accept_residual
        super().__init__(root,nonce,grant=grant)

    def _accounting_engine(self,budget):
        return AdaptedAccounting(budget,accept_residual=self.accept_residual)

    def dispatch(self,rid,body,send):
        def checked(raw):
            durable.require(text_only_wire(raw,ROUTE),"text_only_request_unverified")
            self.engine.proven_requests.add(rid)
            return send(raw)
        return super().dispatch(rid,body,checked)


class AdaptedFixture(durable.Fixture):
    def __init__(self,*,accept_residual):
        super().__init__(route_kind="candidate-labels")
        self.accept_residual=accept_residual

    def lease(self,*,grant=False):
        return AdaptedLease(self.root,self.nonce,grant=grant,accept_residual=self.accept_residual)


def responses(stage,raw,case):
    # All responses are fabricated. Counts and cost deliberately reproduce
    # the observed metadata shape, not the lost historic completion.
    c,g=accounting.fixture(stage,cost="0.000033792",route=ROUTE)
    c["model"]=ROUTE.requested_model
    c["usage"].update(prompt_tokens=628,completion_tokens=130,total_tokens=758)
    message=json.loads(raw)
    c["choices"]=[{"index":0,"finish_reason":"stop","message":message}]
    data=g["data"]
    data.update(tokens_prompt=220,native_tokens_prompt=628,tokens_completion=130,native_tokens_completion=130,
                native_tokens_cached=0,native_tokens_completion_images=None,finish_reason="stop",
                num_search_results=None,num_fetches=None,num_media_prompt=None,num_input_audio_prompt=None)
    if case=="normalized_completion": c["usage"].update(prompt_tokens=220,total_tokens=350)
    if case=="wrong_model": c["model"]="fixture/other"
    if case=="wrong_provider": c["provider"]="Other"
    if case=="wrong_generation_model": data["model"]=ROUTE.requested_model
    if case=="unrelated_tokens": c["usage"].update(prompt_tokens=400,total_tokens=530)
    if case=="native_bound_exceeded":
        data["native_tokens_prompt"]=16001
        c["usage"].update(prompt_tokens=220,total_tokens=350)
        c["usage"]["cost"]=data["total_cost"]="0.000402744"
    if case=="extra_nonzero": data["num_search_results"]=1
    if case=="extra_absent": del data["num_search_results"]
    if case=="cache_nonzero": data["native_tokens_cached"]=5
    if case=="unexplained_charge": c["usage"]["cost"]=data["total_cost"]="0.000033793"
    if case=="charge_mismatch": data["total_cost"]="0.000033793"
    if case=="invalid_proposal": message["content"]="{}"
    return c,g


class Driver(integration.StageDriver):
    route=ROUTE
    def __init__(self,lease,case):
        super().__init__(lease)
        self.case=case
        self.pauses=[]

    def protocol(self,stage,raw,digest):
        fault=self.case if stage=="interpret" else "observed_shape"
        c,g=responses(stage,raw,fault)
        wire=integration.ScriptedWire(c,g,fault if fault in ("lookup_unavailable","delayed_lookup") else None)
        self.wires.append(wire)
        protocol=AdaptedHTTP(factory=wire,key="fixture-not-a-key",deadline=self.deadline,
                             digest=digest,pause=self.pauses.append)
        quote=accounting.quote(model=ROUTE.requested_model,input_per_million="0.03",output_per_million="0.20",
                               extra_upper_usd="0.00072")
        return protocol,quote


async def run(case):
    durable.require(case in CASES,"unknown_case")
    records=integration.records()
    calls=[]
    async def call(tool,args):
        payload=json.dumps(records[len(calls)])
        calls.append(tool)
        return {"tool":tool,"status":"ok","isError":False,"result":{
                "structuredContent":{"result":payload},"content":[{"type":"text","text":payload}]}}
    report=population.new_report()
    with AdaptedFixture(accept_residual=case!="without_residual_consent") as fixture:
        with fixture.lease(grant=True) as lease:
            driver=Driver(lease,case)
            try:
                await population.flow(call,report,proposal_handler=driver)
            finally:
                driver.close()
        with fixture.lease() as lease:
            state=lease.status()
            with lease.budget.transaction() as db:
                saved=[json.loads(r[0]) for r in db.execute("SELECT issues FROM journal").fetchall() if r[0] is not None]
        return {"case":case,"status":report["status"],"reason":report["reason"],
                "mcp_fixture_calls":len(calls),"post_fixture_calls":sum(w.methods.count("POST") for w in driver.wires),
                "get_fixture_calls":sum(w.methods.count("GET") for w in driver.wires),
                "lookup_pauses_fixture":driver.pauses,"context_closed":report["context_closed"],
                "all_connections_closed":all(w.closed==len(w.methods) for w in driver.wires),
                "warnings_persisted":sorted({v for row in saved for v in row if v.startswith("warning:")}),
                "first_stage":driver.trace[0],"fixture_ledger":state}


def demo():
    results=[asyncio.run(run(case)) for case in CASES]
    mismatches=[]
    for r in results:
        case=r["case"]; success=case in ("observed_shape","normalized_completion","delayed_lookup")
        ledger=r["fixture_ledger"]
        retained=case in ("charge_mismatch","lookup_unavailable")
        expected_gets=7 if case=="delayed_lookup" else 6 if success else 4 if case=="lookup_unavailable" else 1
        if not (r["status"]==("answered" if success else "abstain") and r["mcp_fixture_calls"]==(5 if success else 0)
                and r["post_fixture_calls"]==(6 if success else 1) and r["get_fixture_calls"]==expected_gets
                and ledger["post_markers"]==r["post_fixture_calls"] and r["context_closed"] and r["all_connections_closed"]
                and ledger["scope_state"]=="closed" and ledger["scope_stopped"] and ledger["stopped"]
                and ledger["reserved_nano_usd"]==(1500000 if retained else 0)
                and (not success or (ledger["accounted_prompt_tokens"]==3768 and ledger["accounted_completion_tokens"]==780
                                      and ledger["query_spent_nano_usd"]==202752 and len(r["warnings_persisted"])==6))):
            mismatches.append(case)
    return {"version":VERSION,"mode":"adapted-offline-fixtures","scenarios":len(results),
            "matched":len(results)-len(mismatches),"mismatches":mismatches,
            "cases":[{k:r[k] for k in ("case","status","reason","post_fixture_calls","mcp_fixture_calls",
                                     "get_fixture_calls","lookup_pauses_fixture","warnings_persisted")} for r in results],
            "success_fixture_ledger":results[0]["fixture_ledger"],"real_llm_calls":0,"real_mcp_calls":0,
            "network_calls":0,"real_ledger_used":False,"real_policy_enabled":False,"spending_authorized":False,
            "maximum_real_cost_verified":False,"exact_route_verified":False,"live_ready":False}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version",action="version",version=VERSION)
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--demo",action="store_true")
    group.add_argument("--case",choices=CASES)
    args=parser.parse_args()
    result=demo() if args.demo else asyncio.run(run(args.case))
    print(json.dumps(result,indent=2))
    return int(bool(result.get("mismatches")))


if __name__=="__main__":
    raise SystemExit(main())
