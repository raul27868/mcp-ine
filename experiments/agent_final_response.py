"""F4.4D.3.15: versioned final response contract, offline fixtures only.

LLM confirms references or requests abstention; Python owns statistical
facts and scope text. No production permission, key, network or real ledger.
"""
import argparse
import asyncio
import json

from backend.agent import contracts as c
from backend.agent.llm_adapter import AdapterError, MAX_REQUEST_BYTES
from backend.agent.semantic_diagnostics import _state
from experiments import agent_delegated_contracts as delegated
from experiments import agent_deferred_economics as economic
from experiments import agent_timing_rehearsal as timing
from experiments import agent_wire_integration as integration
from experiments import agent_mcp_population as population

VERSION="0.1.0"
PROFILE="delegated-final-v2"
DECISIONS=("confirm","abstain")
SCOPE_NOTES={
    "single_date":"Dato referido únicamente al 1 de enero de 2025.",
    "single_territory":"Ámbito territorial: Comunidad de Madrid.",
    "total_only":"Total de personas, sin desglose por sexo ni edad.",
}
REVIEW="requires_review"
CODES=(*SCOPE_NOTES,REVIEW)
FINAL_RULE=(
    "Etapa respond: confirma solo la selección de referencias que corresponden "
    "a la pregunta; no ves ni verificas el valor numérico. Python ha validado "
    "el dato estadístico y genera toda la respuesta y sus notas de alcance. "
    "Devuelve decision=confirm si las referencias son pertinentes y suficientes: "
    "incluye exactamente la referencia de evidencia disponible y ningún cálculo. "
    "En limitations puedes incluir single_date, single_territory, total_only "
    "como recordatorios de alcance (son opcionales y no bloquean la respuesta). "
    "Si hay una duda material, evidencia insuficiente, contradicción o cualquier "
    "limitación no cubierta por esos códigos, elige decision=abstain y "
    "limitations=[requires_review]. No confirmes una evidencia dudosa. "
    "No incluyas explicaciones libres, cifras, enlaces, IDs oficiales ni otras propiedades."
)


def schema(stage):
    if stage!="respond":
        return delegated.schema(stage)
    return c.obj(decision=c.string(12,enum=list(DECISIONS)),
                 evidence_refs=c.array(c.ref("evidence"),20),
                 calculation_refs=c.array(c.ref("calc"),20),
                 limitations=c.array(c.string(24,enum=list(CODES)),len(CODES)))


def body(stage,mode,route,question,view):
    raw=delegated.delegated_body(stage,mode,route,question,view)
    if stage!="respond":
        return raw  # byte-for-byte unchanged through the first five stages
    request=json.loads(raw)
    request["messages"][0]["content"]=delegated.SYSTEM+" "+FINAL_RULE
    request["response_format"]={"type":"json_schema","json_schema":{
        "name":"delegated_final_v2_respond","strict":True,"schema":schema(stage)}}
    result=delegated.encode(request)
    if len(result.encode("utf-8"))>MAX_REQUEST_BYTES:
        raise AdapterError("request_byte_limit")
    return result


def diagnostic(obj):
    if type(obj) is not dict:
        return {"shape_status":"not_object"}
    fields=schema("respond")["properties"]
    codes=obj.get("limitations")
    return dict(shape_status="object",field_states={k:_state(obj,k,v) for k,v in fields.items()},
                unknown_field_count=len(set(obj)-set(fields)),
                decision=obj.get("decision") if type(obj.get("decision")) is str and obj["decision"] in DECISIONS else None,
                known_limitation_codes=[code for code in CODES if type(codes) is list and code in codes],
                unknown_limitation_count=sum(type(x) is not str or x not in CODES for x in codes)
                    if type(codes) is list else None)


def compile_final(proposal,question,view):
    """Compile to the legacy local context format, never a free-text answer.

    Known scope codes are not material objections. A review code, explicit
    abstention, malformed proposal or incorrect reference still vetoes release.
    The fixed Python scope notes are rendered independently of model choices.
    """
    if question!=population.QUESTION or view.get("stage")!="respond":
        raise AdapterError("delegated_fixed_scope_required")
    c._check(proposal,schema("respond"))
    if proposal["decision"]=="abstain" or REVIEW in proposal["limitations"]:
        raise AdapterError("final_review_required")
    candidates=view.get("candidates")
    if type(candidates) is not list:
        raise AdapterError("final_context_invalid")
    # Require the unique trusted evidence reference and no calculations,
    # even before the existing context verifies parent and membership.
    if (len(candidates)!=1 or type(candidates[0]) is not dict
            or candidates[0].get("kind")!="evidence" or type(candidates[0].get("ref")) is not str):
        raise AdapterError("final_context_invalid")
    if proposal["evidence_refs"]!=[candidates[0]["ref"]] or proposal["calculation_refs"]!=[]:
        raise AdapterError("final_reference_mismatch")
    # The canonical internal form is not the LLM text; the previous fixed
    # comparison remains in force on all fields of that canonical object.
    return {"evidence_refs":proposal["evidence_refs"][:],"calculation_refs":[],
            "explanation":"Referencias confirmadas; alcance determinado por Python","limitations":[]}


class FinalSession(delegated.DelegatedSession):
    """Isolated v2 final-stage schema; earlier contracts are unchanged."""
    def __init__(self,context,question,route,**kwargs):
        super().__init__(context,question,route,**kwargs)
        self.prompt_profile=PROFILE

    def _body(self,stage,mode,view):
        return body(stage,mode,self.route,self.question,view)

    def _accept_projected(self,prepared,projected):
        if prepared.scope.stage!="respond":
            return super()._accept_projected(prepared,projected)
        message=c.parse_json(projected)
        if (type(message) is not dict or set(message)!={"role","content","tool_calls"}
                or message["role"]!="assistant" or message["tool_calls"]!=[] or type(message["content"]) is not str):
            self.last_shape={"shape_status":"channel_unavailable"}
            raise AdapterError("ambiguous_channel")
        try:
            proposal=c.parse_json(message["content"])
        except c.ContractError:
            self.last_shape={"shape_status":"invalid_json"}
            raise
        self.last_shape=diagnostic(proposal)
        compiled=compile_final(proposal,self.question,self.ctx.proposal_view())
        return self.ctx.accept(prepared.scope,delegated.encode({"role":"assistant",
            "content":delegated.encode(compiled),"tool_calls":[]}),mode="structured")


def scope_notes():
    """All notes are fixed, verifiable properties of this reviewed question."""
    return list(SCOPE_NOTES.values())


class Driver(economic.Driver):
    prompt_profile=PROFILE
    def __init__(self,lease,case):
        super().__init__(lease,"persistent_lag")
        self.final_case=case

    def _new_adapter(self,ctx):
        return FinalSession(ctx,population.QUESTION,self.route)

    def protocol(self,stage,raw,digest):
        protocol,quote=super().protocol(stage,raw,digest)
        if stage!="respond":
            return protocol,quote
        wire=self.wires[-1]
        msg=wire.completion["choices"][0]["message"]
        legacy=json.loads(msg["content"])
        proposal={"decision":"confirm","evidence_refs":legacy["evidence_refs"],
                  "calculation_refs":[],"limitations":[]}
        case=self.final_case
        if case=="scope_note": proposal["limitations"]=["single_date"]
        if case=="all_scope_notes": proposal["limitations"]=list(SCOPE_NOTES)
        if case=="reordered_notes": proposal["limitations"]=list(reversed(SCOPE_NOTES))
        if case=="abstain": proposal.update(decision="abstain",evidence_refs=[],limitations=[REVIEW])
        if case=="abstain_empty": proposal.update(decision="abstain",evidence_refs=[])
        if case=="review_with_confirm": proposal["limitations"]=[REVIEW]
        if case=="review_with_scope": proposal["limitations"]=["single_date",REVIEW]
        if case=="unknown_limit": proposal["limitations"]=["fixture untrusted claim"]
        if case=="duplicate_limit": proposal["limitations"]=["single_date","single_date"]
        if case=="null_limit": proposal["limitations"]=None
        if case=="missing_decision": del proposal["decision"]
        if case=="invalid_decision": proposal["decision"]="maybe"
        if case=="wrong_ref": proposal["evidence_refs"]=["evidence_99999999"]
        if case=="missing_ref": proposal["evidence_refs"]=[]
        if case=="duplicate_ref": proposal["evidence_refs"]*=2
        if case=="extra_calc": proposal["calculation_refs"]=["calc_99999999"]
        if case=="extra_text": proposal["explanation"]="fixture untrusted explanation"
        if case=="extra_value": proposal["value"]="9999"
        if case=="legacy": proposal=legacy
        if case=="charge_mismatch": wire.generation["data"]["total_cost"]="0.000033793"
        if case=="ambiguous_post": wire.fault="post_timeout"
        if case=="wrong_model": wire.completion["model"]="fixture/other"
        msg["content"]=json.dumps(proposal)
        if case=="bad_json": msg["content"]="{"
        return protocol,quote


# status, reason, POST count, MCP count, number of pending new reservations
CASES={
    "empty_notes":("answered",None,6,5,0),
    "different_value":("answered",None,6,5,0),
    "scope_note":("answered",None,6,5,0),
    "all_scope_notes":("answered",None,6,5,0),
    "reordered_notes":("answered",None,6,5,0),
    "abstain":("abstain","final_review_required",6,5,0),
    "abstain_empty":("abstain","final_review_required",6,5,0),
    "review_with_confirm":("abstain","final_review_required",6,5,0),
    "review_with_scope":("abstain","final_review_required",6,5,0),
    "unknown_limit":("abstain","enum_value",6,5,0),
    "duplicate_limit":("abstain","duplicate_item",6,5,0),
    "null_limit":("abstain","array_required",6,5,0),
    "missing_decision":("abstain","object_fields",6,5,0),
    "invalid_decision":("abstain","enum_value",6,5,0),
    "wrong_ref":("abstain","final_reference_mismatch",6,5,0),
    "missing_ref":("abstain","final_reference_mismatch",6,5,0),
    "duplicate_ref":("abstain","duplicate_item",6,5,0),
    "extra_calc":("abstain","final_reference_mismatch",6,5,0),
    "extra_text":("abstain","object_fields",6,5,0),
    "extra_value":("abstain","object_fields",6,5,0),
    "legacy":("abstain","object_fields",6,5,0),
    "bad_json":("abstain","invalid_json",6,5,0),
    "charge_mismatch":("abstain","economic_gate",6,5,1),
    "ambiguous_post":("abstain","wire_post_failed",6,5,1),
    "wrong_model":("abstain","reported_identity_mismatch",6,5,0),
    "bad_statistical_data":("abstain","wrong_quality",5,5,0),
    "bad_period":("abstain","wrong_period",5,5,0),
    "bad_source":("abstain","wrong_source",5,5,0),
}


async def run(case):
    economic.require(case in CASES,"unknown_case")
    clock=timing.Clock()
    records=integration.records()
    if case=="bad_statistical_data":
        records[-1]["results"][0]["results"][0]["Data"][0]["TipoDato"]["Nombre"]="Provisional"
    if case=="different_value":
        records[-1]["results"][0]["results"][0]["Data"][0]["Valor"]=9876
    if case=="bad_period":
        records[-1]["results"][0]["applied_period"]="date=20250102:20250102"
    if case=="bad_source":
        records[-1]["results"][0]["source"]["table"]["url"]="https://example.invalid/"
    expected_value=9876 if case=="different_value" else 1234
    calls=[]
    async def call(tool,args):
        clock.advance(2)
        payload=json.dumps(records[len(calls)])
        calls.append(tool)
        return {"tool":tool,"status":"ok","isError":False,"result":{
                "structuredContent":{"result":payload},"content":[{"type":"text","text":payload}]}}
    report=population.new_report()
    # Existing D.3.13 economics, same per-stage refresh, persistent lag.
    with economic.Fixture(clock,"persistent_lag") as fixture:
        with fixture.lease(grant=True) as lease:
            driver=Driver(lease,case)
            try:
                await population.flow(call,report,proposal_handler=driver)
            finally:
                driver.close()
        with fixture.lease() as lease:
            state=lease.status()
            with lease.budget.transaction() as db:
                held=db.execute("SELECT reserved,actual FROM calls WHERE id=?",(timing.HOLD_ID,)).fetchone()
        success=report["status"]=="answered"
        # This is a fixture report, never a real statistic. No model text is
        # published. The future real integration can attach these same notes
        # only to an answered, economically settled population report.
        return dict(case=case,status=report["status"],reason=report["reason"],
                    fixture_value=report["evidence"]["value"] if success else None,
                    fixture_rendered_from_python=success and report["response"]==(
                        f"Comunidad de Madrid, {population.PERIOD}: {expected_value} personas. "
                        f"Fuente: {report['evidence']['source']}."
                    ),scope_notes=scope_notes() if success else [],
                    response_suppressed=report["response"] is None and report["evidence"] is None,
                    mcp_fixture_calls=len(calls),post_fixture_calls=sum(w.methods.count("POST") for w in driver.wires),
                    context_closed=report["context_closed"],
                    all_connections_closed=all(w.closed==len(w.methods) for w in driver.wires),
                    fixture_ledger=state,legacy_hold_preserved=held==(economic.HOLD,None),
                    stage_trace=driver.trace)


def matched(r):
    status,reason,posts,mcp,pending=CASES[r["case"]]
    state=r["fixture_ledger"]
    success=status=="answered"
    return ((r["status"],r["reason"],r["post_fixture_calls"],r["mcp_fixture_calls"])==(status,reason,posts,mcp)
            and r["context_closed"] and r["all_connections_closed"] and r["legacy_hold_preserved"]
            and state["stopped"] and state["scope_stopped"] and state["post_markers"]==posts
            and state["reserved_nano_usd"]==economic.HOLD+pending*1500000
            and state["spent_nano_usd"]==economic.BASELINE+(posts-pending)*economic.COST
            and r["response_suppressed"] is not success
            and r["fixture_rendered_from_python"] is success
            and r["scope_notes"]==(scope_notes() if success else [])
            and r["fixture_value"]==((9876 if r["case"]=="different_value" else 1234) if success else None)
            and r["stage_trace"][-1]["downstream_released"] is (success or posts==5))


def demo():
    results=[asyncio.run(run(case)) for case in CASES]
    mismatches=[r["case"] for r in results if not matched(r)]
    return dict(version=VERSION,mode="offline-final-response-fixtures",prompt_profile=PROFILE,
                scenarios=len(results),matched=len(results)-len(mismatches),mismatches=mismatches,
                synthetic_statistics=True,network_calls=0,real_llm_calls=0,real_mcp_calls=0,
                real_ledger_used=False,spending_authorized=False,live_ready=False,
                cases=[{**{k:r[k] for k in ("case","status","reason","fixture_value","scope_notes",
                         "post_fixture_calls","mcp_fixture_calls","response_suppressed")},
                         "final_shape":r["stage_trace"][-1].get("proposal_shape")} for r in results])


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--version",action="version",version=VERSION)
    p.add_argument("--demo",action="store_true",required=True)
    p.parse_args()
    r=demo()
    print(json.dumps(r,indent=2,ensure_ascii=False))
    raise SystemExit(bool(r["mismatches"]))
