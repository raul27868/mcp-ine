"""F4.4D.1: fixed population flow, durable journal, and HTTP framing OFFLINE.

Every response, accounting quote and credential is fictional. No live factory.
"""
import argparse
import asyncio
import hashlib
import io
import json
import sqlite3
from time import monotonic

from backend.agent.llm_adapter import ProposalSession, AdapterError
from backend.agent.contracts import ContractError
from backend.llm.agent_transport import HTTPStatus, StageHTTP, wire_body
from backend.llm.diagnostic_metadata import completion_summary
from backend.llm.openrouter import HOST, ProviderError
from backend.security.budget import BudgetDenied
from backend.security.limits import MAX_QUERY_SECONDS
from experiments import agent_query_budget as accounting
from experiments import agent_mcp_population as population
from experiments.agent_durable_query import Fixture, CANDIDATE

VERSION="0.1.3"
FAULTS=("success","delayed_lookup","post_timeout","post_redirect","post_rate_limit","bad_json",
        "lookup_unavailable","lookup_error","charge_mismatch","wrong_model","wrong_provider",
        "schema_rejection","extra_unknown","overrun","byok","foreign_selection","different_query","preflight_denied")


def records():
    """Official-shaped synthetic data; do NOT present as actual Madrid statistics."""
    op, tab = "81001","82001"
    tv = ["85001:84001","85002:84002","85003:84003"]
    source = {"operation":{"id":op,"name":population.OP_NAME},
              "table":{"id":tab,"name":population.TABLE_NAME,"url":"https://www.ine.es/jaxiT3/Tabla.htm?t="+tab},
              "applied_filters":tv,"period":"date="+population.DATE}
    gs = [{"Id":83001+i,"Nombre":name} for i,name in enumerate(population.GROUP_CHOICES)]
    labels = [x[0] for x in population.GROUP_CHOICES.values()]
    return [
        {"operations":[{"Id":int(op),"Nombre":population.OP_NAME,"Codigo":"ECP"}],"truncated":False,"matches":1},
        {"results_by_operation":[{"operation_id":op,"tables":[{"Id":int(tab),"Nombre":population.TABLE_NAME,"Codigo":"CCAA_SDET"}],"truncated":False,"matches":1}]},
        {"results_by_table":[{"table_id":tab,"selected_variables":gs,"truncated":False,"total_variables":3}]},
        {"results":[{"table_id":tab,"group_id":str(g["Id"]),"selected_values":[{"Id":84001+i,"FK_Variable":85001+i,"Nombre":labels[i]}],"truncated":False} for i,g in enumerate(gs)]},
        {"results":[{"table_id":tab,"source":source,"applied_filters":tv,"applied_period":"date="+population.DATE,
                     "results":[{"Unidad":{"Nombre":"Personas"},"Escala":{"Factor":"1E0"},
                         "MetaData":[{"Id":84001+i,"Variable":{"Id":85001+i,"Nombre":"Dimensión sintética"},"Nombre":name} for i,name in enumerate(labels)]
                         +[{"Id":84004,"Variable":{"Id":85004,"Nombre":"Conceptos demógraficos"},"Nombre":"Población"},
                           {"Id":84005,"Variable":{"Id":85005,"Nombre":"Tipo de dato"},"Nombre":"Número"}],
                         "Data":[{"Fecha":"2025-01-01T00:00:00.000+01:00","Anyo":2025,
                                  "Periodo":{"Codigo":"I","Nombre":"1 de enero de"},
                                  "TipoDato":{"Codigo":"D","Nombre":"Definitivo"},"Valor":1234.0}]}]}]}
    ]


class Response:
    def __init__(self,status,body,headers=None):
        self.status=status
        self.stream=io.BytesIO(body)
        self.headers=headers or {"Content-Type":"application/json"}
    def __enter__(self): return self
    def __exit__(self,*args): self.stream.close()
    def getheader(self,k,default=None): return self.headers.get(k,default)
    def read1(self,n): return self.stream.read(n)


class ScriptedWire:
    """Fake HTTPSConnection factory; never opens sockets; records no body or key."""
    def __init__(self,completion,generation,fault):
        self.completion=completion
        self.generation=generation
        self.fault=fault
        self.methods=[]
        self.hashes=[]
        self.closed=0
        self.gets=0

    def __call__(self,host,*,timeout):
        if host!=HOST or not 0<timeout<=15:
            raise AssertionError("unexpected wire host/deadline")
        owner=self
        class Connection:
            def request(self,method,path,body=None,headers=None):
                owner.methods.append(method)
                if headers.get("Authorization")!="Bearer fixture-not-a-key":
                    raise AssertionError("fixture credential only")
                if method=="POST":
                    if path!="/api/v1/chat/completions" or type(body) is not bytes:
                        raise AssertionError("unexpected wire POST")
                    owner.hashes.append(hashlib.sha256(body).hexdigest())
                    if owner.fault=="post_timeout":
                        raise TimeoutError("fixture timeout")
                    status={"post_redirect":302,"post_rate_limit":429}.get(owner.fault,200)
                    raw=b"not json" if owner.fault=="bad_json" else json.dumps(owner.completion).encode()
                else:
                    if path!="/api/v1/generation?id="+owner.completion["id"] or body is not None:
                        raise AssertionError("unexpected wire GET")
                    owner.gets+=1
                    status=404 if owner.fault=="lookup_unavailable" or (owner.fault=="delayed_lookup" and owner.gets==1) else 500 if owner.fault=="lookup_error" else 200
                    raw=json.dumps(owner.generation).encode()
                self.response=Response(status,raw)
            def getresponse(self): return self.response
            def close(self): owner.closed+=1
        return Connection()


def comparable(value):
    """Strict fixed-query selection policy; only explanatory reason/prose ignored."""
    if type(value) is dict:
        return {k:comparable(v) for k,v in value.items() if k not in ("reason","explanation")}
    if type(value) is list:
        return [comparable(v) for v in value]
    return value


class StageDriver:
    route=CANDIDATE
    prompt_profile=None
    def __init__(self,lease):
        self.lease=lease
        self.adapter=None
        self.trace=[]
        self.wires=[]
        self.deadline=monotonic()+MAX_QUERY_SECONDS
        self.recovery=None

    def _new_adapter(self,ctx):
        return ProposalSession(ctx,population.QUESTION,self.route,prompt_profile=self.prompt_profile)

    def __call__(self,ctx,stage,mode,raw):
        if self.adapter is None:
            self.adapter=self._new_adapter(ctx)
        if self.adapter.ctx is not ctx or mode!="structured":
            raise AdapterError("scope_or_mode")
        prepared=self.adapter.prepare(mode)
        try:
            body=wire_body(prepared,self.route)
        except ProviderError:
            self.adapter.close()
            raise AdapterError("wire_policy") from None
        digest=hashlib.sha256(body).hexdigest()
        trace={"stage":stage,"request_sha256":digest,"downstream_released":False}
        self.trace.append(trace)
        try:
            protocol,quote=self.protocol(stage,raw,digest)
            rid,maximum=accounting.reserve(self.lease,stage,quote=quote,input_bound=16000,
                                          output_bound=1500,request_hash=digest)
            trace["reservation_nano_usd"]=maximum
        except (BudgetDenied,sqlite3.Error,ProviderError):
            self.adapter.close()
            raise AdapterError("budget_denied") from None
        try:
            received,completion=self.lease.dispatch(rid,body,protocol.post_once)
        except (ProviderError,BudgetDenied,sqlite3.Error):
            self.adapter.close()
            raise AdapterError("wire_post_failed") from None
        try:
            anchor=self.lease.record_completion(rid,completion,semantic_valid=None)
        except (BudgetDenied,sqlite3.Error):
            self.adapter.close()
            raise AdapterError("completion_not_recorded") from None
        trace["completion_metadata"]=completion_summary(completion)
        trace["completion_usage_shape_accepted"]=anchor["semantic_pending"]
        semantic_error=None
        try:
            self.adapter.consume(prepared,received)
            expected=json.loads(json.loads(raw)["content"])
            self.check_fixed(stage,ctx.accepted_proposal(stage),expected,trace)
        except ContractError as exc:
            semantic_error=exc
        if self.prompt_profile is not None:
            trace["proposal_shape"]=self.adapter.last_shape or {"shape_status":"not_projected"}
        trace["proposal_validation_code"]=semantic_error.code if semantic_error is not None else "accepted"
        try:
            if anchor["semantic_pending"]:
                self.lease.record_semantic(rid,semantic_error is None)
        except (BudgetDenied,sqlite3.Error):
            self.adapter.close()
            raise AdapterError("semantic_journal_failed") from None
        try:
            generation=protocol.generation()
        except ProviderError as exc:
            trace["lookup_attempts"]=protocol.lookups
            trace["lookup_http_status"]=exc.status if isinstance(exc,HTTPStatus) else None
            self.lease.uncertain(rid,"lookup_unavailable")
            self.lookup_failed(rid)
            self.adapter.close()
            raise AdapterError("wire_lookup_failed") from None
        try:
            outcome=self.lease.settle(rid,generation)
        except (BudgetDenied,sqlite3.Error):
            self.adapter.close()
            raise AdapterError("economic_gate") from None
        trace.update(outcome)
        if semantic_error is not None or not outcome["proposal_may_continue"]:
            self.adapter.close()
            if semantic_error is not None: raise semantic_error
            raise AdapterError("economic_gate")
        trace["downstream_released"]=True

    def check_fixed(self,stage,actual,expected,trace):
        if comparable(actual)!=comparable(expected):
            raise AdapterError("fixed_query_policy")

    def lookup_failed(self,rid):
        pass

    def close(self):
        if self.adapter is not None: self.adapter.close()


class Driver(StageDriver):
    def __init__(self,lease,fault):
        super().__init__(lease)
        self.fault=fault

    def lookup_failed(self,rid):
        if self.fixture_generation is not None:
            self.recovery=(rid,self.fixture_generation)

    def protocol(self,stage,raw,digest):
        fault=self.fault if stage=="groups" else self.fault if self.fault=="preflight_denied" and stage=="interpret" else None
        c,g=accounting.fixture(stage,cost="0.002000" if fault=="overrun" else "0.000060",route=CANDIDATE)
        message=json.loads(raw)
        c["choices"]=[{"index":0,"finish_reason":"stop","message":message}]
        if fault=="wrong_model": c["model"]=g["data"]["model"]="fixture/other"
        if fault=="wrong_provider": c["provider"]=g["data"]["provider_name"]="Other"
        if fault=="charge_mismatch": g["data"]["total_cost"]="0.000060001"
        if fault=="extra_unknown": g["data"]["num_media_prompt"]=None
        if fault=="byok": g["data"]["is_byok"]=True
        if fault=="schema_rejection": message["content"]="{}"
        if fault=="foreign_selection":
            changed=json.loads(message["content"])
            changed["selected_groups"][0]["group_ref"]="group_99999999"
            message["content"]=json.dumps(changed)
        if fault=="different_query":
            changed=json.loads(message["content"])
            changed["selected_groups"][0]["value_queries"]=["otra categoría"]
            message["content"]=json.dumps(changed)
        wire=ScriptedWire(c,g,fault)
        self.wires.append(wire)
        protocol=StageHTTP(factory=wire,key="fixture-not-a-key",deadline=self.deadline,digest=digest,pause=lambda _:None)
        quote=accounting.quote(model=CANDIDATE.requested_model,input_per_million="0.03",
                 output_per_million="0.20",enabled=fault!="preflight_denied")
        self.fixture_generation=g if fault=="lookup_unavailable" else None
        return protocol,quote


async def _run(case, *, fixture_factory=None):
    data=records()
    calls=[]
    async def call(tool,args):
        payload=data[len(calls)]
        calls.append(tool)
        return {"tool":tool,"status":"ok","isError":False,"result":{
            "structuredContent":{"result":json.dumps(payload)},"content":[{"type":"text","text":json.dumps(payload)}]}}
    report=population.new_report()
    with (fixture_factory() if fixture_factory is not None else Fixture(route_kind="candidate-labels")) as f:
        with f.lease(grant=True) as lease:
            driver=Driver(lease,case)
            try:
                await population.flow(call,report,proposal_handler=driver)
            finally:
                driver.close()
        with f.lease() as lease:
            before=lease.status()
            recovery=None
            if driver.recovery is not None:
                recovery=lease.recover(*driver.recovery)
            final=lease.status()
        # Never output simulated Madrid values as factual data or publish fake source.
        result={"case":case,"status":report["status"],"reason":report["reason"],
                "mcp_fixture_calls":len(calls),"post_fixture_calls":sum(w.methods.count("POST") for w in driver.wires),
                "get_fixture_calls":sum(w.methods.count("GET") for w in driver.wires),
                "all_connections_closed":all(w.closed==len(w.methods) for w in driver.wires),
                "wire_hashes_match":all(not w.hashes or w.hashes==[t["request_sha256"]] for w,t in zip(driver.wires,driver.trace)),
                "context_closed":report["context_closed"],"downstream_releases":sum(t["downstream_released"] for t in driver.trace),
                "fixture_ledger":final,"before_recovery":before if recovery else None,"recovery":recovery}
        return result


def run_case(case):
    if case not in FAULTS: raise ValueError("unknown fixture case")
    return asyncio.run(_run(case))


def demo():
    cases=[run_case(case) for case in FAULTS]
    mismatches=[]
    for r in cases:
        case=r["case"]; ledger=r["fixture_ledger"]
        success=case in ("success","delayed_lookup")
        posts=6 if success else 0 if case=="preflight_denied" else 4
        mcp=5 if success else 0 if case=="preflight_denied" else 3
        expected_gets=6 if case=="success" else 7 if case=="delayed_lookup" else 0 if case=="preflight_denied" else 3 if case in ("post_timeout","post_redirect","post_rate_limit","bad_json") else 6 if case=="lookup_unavailable" else 4
        retained=case in ("post_timeout","post_redirect","post_rate_limit","bad_json","lookup_error","charge_mismatch","byok")
        expected_reserved=790000 if retained else 0
        expected_spent=360000 if success else 0 if case=="preflight_denied" else 180000 if retained else 2180000 if case=="overrun" else 240000
        expected_settled=6 if success else 0 if case=="preflight_denied" else 3 if retained else 4
        if not (ledger["reserved_nano_usd"]==expected_reserved and ledger["query_spent_nano_usd"]==expected_spent
                and ledger["settled_calls"]==expected_settled and r["downstream_releases"]==(6 if success else mcp)
                and (case!="lookup_unavailable" or (r["before_recovery"]["reserved_nano_usd"]==790000
                     and r["recovery"]["proposal_may_continue"] is False))
                and r["status"]==("answered" if success else "abstain") and r["post_fixture_calls"]==posts
                and r["mcp_fixture_calls"]==mcp and r["get_fixture_calls"]==expected_gets
                and ledger["post_markers"]==posts and r["wire_hashes_match"] and r["all_connections_closed"]
                and r["context_closed"] and ledger["stopped"] and ledger["scope_stopped"]
                and ledger["historical_spent_nano_usd"]==960):
            mismatches.append(case)
    return {"version":VERSION,"mode":"offline-http-framing-fixtures","scenarios":len(cases),"matched":len(cases)-len(mismatches),
            "mismatches":mismatches,"cases":cases,"network_calls":0,"real_llm_calls":0,"real_mcp_calls":0,
            "real_ledger_used":False,"spending_authorized":False,"live_ready":False,
            "maximum_real_cost_verified":False,"exact_route_verified":False}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version",action="version",version=VERSION)
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--demo",action="store_true")
    group.add_argument("--case",choices=FAULTS)
    args=parser.parse_args()
    result=demo() if args.demo else run_case(args.case)
    print(json.dumps(result,indent=2))
    return int(bool(result.get("mismatches")))


if __name__=="__main__":
    raise SystemExit(main())
