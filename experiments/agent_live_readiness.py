"""F4.4C.3B: metadata-only review for one prospective integrated query.

Only the existing allowlisted GET client is used; no POST, ledger or authorization.
"""
import argparse
from datetime import datetime, timezone, timedelta
import json

from backend.config import read_key
from backend.llm.openrouter import get_json, key_summary, monetary, ProviderError, ENDPOINT_MODEL_ID
from backend.llm.openrouter_endpoints import endpoint_summary, PRICE_FIELDS, positive_int
from backend.security.budget import BudgetDenied
from backend.security.limits import MAX_INPUT_TOKENS, MAX_OUTPUT_TOKENS
from backend.security.pricing import dollars, ceil_fraction, NANO
from experiments.openrouter_first_probe import MODEL, ROUTE, DEFAULT_KEY, classify_prices, future_expiry

VERSION="0.1.0"
HISTORICAL_RETURNED_MODEL="qwen/qwen4-35b-a3b-20261203"
HISTORICAL_LEDGER_SPENT=960
PROPOSED_INPUT_TOTAL=60_000
PROPOSED_OUTPUT_TOTAL=9_000
PROPOSED_CALLS=6
PROPOSED_QUERY_CAP=10_000_000  # not spending authorization or guaranteed bill cap
PARAMS=("max_tokens","reasoning","response_format","structured_outputs","tools","tool_choice","parallel_tool_calls")
EXTRA_FIELDS=tuple(x for x in PRICE_FIELDS if x not in ("prompt","completion","discount"))


def declared(row):
    params=row.get("supported_parameters")
    if type(params) is not list:
        params=[]
    return {p:p in params for p in PARAMS}


def inspect(key_payload,catalog_payload,endpoint_payload,*,now=None,fictional=False):
    now=now or datetime.now(timezone.utc)
    key=key_summary(key_payload)
    raw_key=key_payload["data"]
    rows=catalog_payload.get("data") if isinstance(catalog_payload,dict) else None
    if type(rows) is not list or len(rows)>20_000:
        raise ProviderError("Invalid catalog")
    matches=[r for r in rows if isinstance(r,dict) and r.get("id")==MODEL]
    model=matches[0] if len(matches)==1 else {}
    canon=model.get("canonical_slug")
    canon=canon if type(canon) is str and ENDPOINT_MODEL_ID.fullmatch(canon) else None
    arch=model.get("architecture")
    text=bool(isinstance(arch,dict) and type(arch.get("input_modalities")) is list
              and type(arch.get("output_modalities")) is list
              and "text" in arch["input_modalities"] and "text" in arch["output_modalities"])
    catalog_context=positive_int(model.get("context_length"))

    endpoints=endpoint_summary(endpoint_payload,MODEL)
    matching=[r for r in endpoints["endpoints"] if r["tag"].casefold()==ROUTE.casefold()
              or r["tag"].casefold().startswith(ROUTE.casefold()+"/")]
    exact=[r for r in matching if r["tag"]==ROUTE]
    selected=exact[0] if len(exact)==1 else None
    raw=next((r for r in endpoint_payload["data"]["endpoints"]
              if isinstance(r,dict) and r.get("tag")==ROUTE),{}) if selected else {}
    prices=raw.get("pricing") if isinstance(raw.get("pricing"),dict) else {}
    states=classify_prices(prices)
    unknown_extra=[f for f in EXTRA_FIELDS if states[f]!="known"]
    nonzero_extra=[f for f in EXTRA_FIELDS if states[f]=="known" and dollars(prices[f])!=0]
    unknown_price_fields=sum(k not in PRICE_FIELDS for k in prices)
    catalog_flags=declared(model)
    route_flags=declared(raw)
    route_context=selected["context_length"] if selected else None
    route_output=selected["max_completion_tokens"] if selected else None
    route_prompt=positive_int(raw.get("max_prompt_tokens"))
    context_needed=MAX_INPUT_TOKENS+MAX_OUTPUT_TOKENS
    modes={
        "structured":catalog_flags["structured_outputs"] and route_flags["structured_outputs"],
        "tool":catalog_flags["tools"] and route_flags["tools"],
    }
    # Declarations are evidence, not proof of actual request-format compatibility.
    checks={
        "model_unique_in_catalog":len(matches)==1,
        "catalog_text_in_out":text,
        "catalog_context_sufficient":catalog_context is not None and catalog_context>=context_needed,
        "complete_route_catalog":not endpoints["partial"],
        "single_exact_route":len(matching)==1 and selected is not None,
        "route_context_sufficient":route_context is not None and route_context>=context_needed,
        "route_output_limit_sufficient":route_output is not None and route_output>=MAX_OUTPUT_TOKENS,
        "route_prompt_limit_explicit_sufficient":route_prompt is not None and route_prompt>=MAX_INPUT_TOKENS,
        "route_declares_max_tokens_reasoning":route_flags["max_tokens"] and route_flags["reasoning"],
        "at_least_one_declared_proposal_mode":any(modes.values()),
        "key_non_admin_flags":key["is_management_key"] is False and key["is_provisioning_key"] is False,
        "key_nonrenewing":"limit_reset" in raw_key and raw_key["limit_reset"] is None,
        "key_expiry_margin":future_expiry(key,now),
        "key_limit_within_2_usd":False,
        "key_remaining_covers_proposed_cap":False,
        "key_usage_matches_historical_ledger_to_nano":False,
        "token_only_scenario_within_proposed_cap":False,
        "all_listed_extra_rates_explicit_zero":not unknown_extra and not nonzero_extra and unknown_price_fields==0,
    }
    try:
        cap=dollars(key["limit_usd"]); remaining=dollars(key["limit_remaining_usd"])
        checks["key_limit_within_2_usd"]=0<cap<=2
        checks["key_remaining_covers_proposed_cap"]=dollars("0.01")<=remaining<=cap
    except BudgetDenied:
        pass
    try:
        usage_nano=ceil_fraction(dollars(key["usage_usd"])*NANO)
        checks["key_usage_matches_historical_ledger_to_nano"]=usage_nano==HISTORICAL_LEDGER_SPENT
    except BudgetDenied:
        usage_nano=None
    scenario=None
    try:
        p,c=dollars(prices.get("prompt")),dollars(prices.get("completion"))
        per_call=ceil_fraction((MAX_INPUT_TOKENS*p+MAX_OUTPUT_TOKENS*c)*NANO)
        # Sum of per-call rounded charges <= rounded aggregate + calls - 1.
        total=ceil_fraction((PROPOSED_INPUT_TOTAL*p+PROPOSED_OUTPUT_TOTAL*c)*NANO)+PROPOSED_CALLS-1
        scenario={"per_call_nano_usd":per_call,"six_calls_without_cumulative_token_cap_nano_usd":per_call*PROPOSED_CALLS,
                  "six_calls_with_cumulative_token_cap_nano_usd":total}
        checks["token_only_scenario_within_proposed_cap"]=total<=PROPOSED_QUERY_CAP
    except BudgetDenied:
        pass
    blockers=[k for k,v in checks.items() if not v]
    blockers.extend(("account_credit_not_verified","workspace_byok_and_paid_features_not_verified",
                     "provider_generation_identity_and_exact_route_not_verified",
                     "real_preventive_token_bound_not_verified","schema_acceptance_not_verified",
                     "maximum_total_cost_not_verified","durable_multicall_dispatch_not_implemented",
                     "ledger_state_and_new_authorization_not_verified"))
    return {"version":VERSION,"mode":"offline-fixture" if fictional else "real-metadata-read-only",
            "checked_at":now.isoformat(),"status":"review_required","live_ready":False,
            "model_requested":MODEL,"route_requested":ROUTE,
            "historical_returned_model":HISTORICAL_RETURNED_MODEL,"canonical_slug_advertised":canon,
            "catalog_match_count":len(matches),"catalog_context_length":catalog_context,
            "route_catalog":{"received":endpoints["received"],"accepted":endpoints["accepted"],"partial":endpoints["partial"]},
            "matching_route_count":len(matching),"route_context_length":route_context,
            "route_max_prompt_tokens":route_prompt,"route_max_completion_tokens":route_output,
            "catalog_parameter_declarations":catalog_flags,"route_parameter_declarations":route_flags,
            "proposal_modes_declared":modes,"pricing_per_token_or_as_advertised":{f:monetary(prices.get(f)) for f in PRICE_FIELDS},
            "pricing_field_states":states,"extra_fields_unknown":unknown_extra,
            "extra_fields_nonzero":nonzero_extra,"unrecognized_pricing_field_count":unknown_price_fields,
            "key":key,"key_usage_nano_usd":usage_nano,"historical_ledger_spent_nano_usd":HISTORICAL_LEDGER_SPENT,
            "proposal":{"calls":PROPOSED_CALLS,"input_per_call_bound":MAX_INPUT_TOKENS,"output_per_call_bound":MAX_OUTPUT_TOKENS,
                        "input_total_bound":PROPOSED_INPUT_TOTAL,"output_total_bound":PROPOSED_OUTPUT_TOTAL,
                        "local_query_cap_nano_usd":PROPOSED_QUERY_CAP,"token_only_scenario":scenario,
                        "excludes_additional_charges":True,"not_a_quote_or_authorization":True},
            "checks":checks,"blocked_reasons":blockers,"metadata_get_count":0 if fictional else 3,
            "account_balance_verified":False,"maximum_real_cost_verified":False,"exact_route_verified":False,
            "inference_enabled":False,"spending_authorized":False,"post_attempts":0,
            "real_llm_calls":0,"real_mcp_calls":0,"real_ledger_used":False,"reservation_created":False}


def fixtures(now=None):
    now=now or datetime.now(timezone.utc)
    supported=list(PARAMS)
    key={"data":{"limit":"2","limit_remaining":"1.99999904","usage":"0.00000096",
                 "limit_reset":None,"expires_at":(now+timedelta(days=1)).isoformat(),
                 "is_management_key":False,"is_provisioning_key":False,"label":"fictional-private-label"}}
    catalog={"data":[{"id":MODEL,"canonical_slug":HISTORICAL_RETURNED_MODEL,
                      "architecture":{"input_modalities":["text"],"output_modalities":["text"]},
                      "context_length":32000,"supported_parameters":supported}]}
    endpoint={"data":{"id":MODEL,"endpoints":[{"tag":ROUTE,"context_length":32000,
               "max_prompt_tokens":16000,"max_completion_tokens":2048,"supported_parameters":supported,
               "pricing":{"prompt":"0.000000024","completion":"0.000000144",
                          "request":"0","image":"0","input_cache_read":"0.0000000012","discount":"0"}}]}}
    return key,catalog,endpoint


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version",action="version",version=VERSION)
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--demo",action="store_true")
    group.add_argument("--read-only",action="store_true")
    args=parser.parse_args()
    try:
        if args.demo:
            result=inspect(*fixtures(),fictional=True)
        else:
            key=read_key(DEFAULT_KEY)
            # No other resource or HTTP method is available through this CLI.
            result=inspect(get_json("key",key),get_json("models",key),get_json("endpoints",key,model_id=MODEL))
    except (OSError,ValueError,TypeError,KeyError,ProviderError,BudgetDenied):
        print("ERROR: metadata unavailable or invalid; no inference authorized")
        return 1
    print(json.dumps(result,indent=2,ensure_ascii=True))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
