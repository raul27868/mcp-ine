"""Experimental D.3.2 text-only metadata policy; pure, no dispatch.

Nullable fields remain unverified. Only a separate, explicit residual-risk
decision may allow the narrow observed profile to continue.
"""
from fractions import Fraction
from decimal import Decimal
from backend.agent.llm_adapter import _parse
from backend.agent.contracts import ContractError
from backend.security.pricing import dollars

VERSION="0.1.0"
NULLABLE_NONREQUESTED=("num_search_results","num_fetches","num_media_prompt","num_input_audio_prompt",
                       "native_tokens_completion_images")
ZERO_REQUIRED=("native_tokens_reasoning","num_media_completion","native_tokens_cached")
PROMPT_RATE="0.000000024"
OUTPUT_RATE="0.000000144"


def count(value):
    return value if type(value) is int and 0<=value<=10**9 else None


def text_only_wire(body,route):
    """Check exact final request shape, not proof of actual provider behavior."""
    try:
        if type(body) is not bytes: return False
        obj=_parse(body.decode("ascii"))
        if type(obj) is not dict or set(obj)!={"model","provider","stream","reasoning","max_tokens","response_format","messages"}:
            return False
        if obj["model"]!=route.requested_model or obj["stream"] is not False or obj["reasoning"]!={"enabled":False}:
            return False
        if type(obj["max_tokens"]) is not int or obj["max_tokens"]!=1500: return False
        if obj["provider"]!={"only":[route.provider_route],"order":[route.provider_route],"allow_fallbacks":False,
                             "require_parameters":True,"max_price":{"prompt":Decimal("0.03"),"completion":Decimal("0.20")}}:
            return False
        rf=obj["response_format"]
        if type(rf) is not dict or rf.get("type")!="json_schema": return False
        messages=obj["messages"]
        return (type(messages) is list and len(messages)==2 and
                all(type(m) is dict and set(m)=={"role","content"} and m["role"]==role and type(m["content"]) is str
                    for m,role in zip(messages,("system","user"))))
    except (ContractError,ValueError,TypeError,UnicodeError):
        return False


def assess(row,data,cost,*,text_only=False,accept_residual=False):
    """Return max verified-domain counts, blockers and explicit residual warnings.

    Financial corroboration, identity, semantic validation and cumulative caps
    remain separate in the calling ledger. Native tariff equality is required
    for this narrow no-cache, text-only historical profile, not a general rule.
    """
    issues=[]
    warnings=[]
    counts=[]
    natives=[]
    for stem,field,native,bound in (("prompt","tokens_prompt","native_tokens_prompt","input_bound"),
                                    ("completion","tokens_completion","native_tokens_completion","output_bound")):
        reported=count(row["reported_"+stem]); normalized=count(data.get(field)); native_count=count(data.get(native))
        natives.append(native_count)
        if (reported is None or normalized is None or native_count is None
                or reported not in (normalized,native_count) or
                min(reported,normalized,native_count)==0):
            issues.append(stem+"_usage_unverified")
            counts.append(None)
        else:
            n=max(reported,normalized,native_count)
            counts.append(n)
            if n>row[bound]: issues.append(stem+"_bound_exceeded")
    token_cost_exact=(None not in natives and isinstance(cost,Fraction) and
                      natives[0]*dollars(PROMPT_RATE)+natives[1]*dollars(OUTPUT_RATE)==cost)
    if not token_cost_exact: issues.append("native_token_cost_not_explained")
    if data.get("finish_reason")!="stop": issues.append("generation_finish_reason_unverified")
    if text_only is not True: issues.append("text_only_request_unverified")
    for key in ZERO_REQUIRED:
        if count(data.get(key))!=0:
            issues.append("extra_usage_unknown_or_nonzero:"+key)
    # Optional null is not zero. Only the exact historical no-cache, text-only
    # shape with matching native-token charge and explicit opt-in can pass.
    conditional=text_only is True and accept_residual is True and token_cost_exact and not issues
    for key in NULLABLE_NONREQUESTED:
        if count(data.get(key))==0:
            continue
        if key in data and data[key] is None and conditional:
            warnings.append("nullable_nonrequested_unverified:"+key)
        else:
            issues.append("extra_usage_unknown_or_nonzero:"+key)
    cache_write=data.get("native_tokens_cache_write")
    if count(cache_write)!=0:
        if ("native_tokens_cache_write" not in data or cache_write is None) and conditional:
            warnings.append("cache_write_usage_unverified")
        else:
            issues.append("extra_usage_unknown_or_nonzero:native_tokens_cache_write")
    return counts,issues,warnings
