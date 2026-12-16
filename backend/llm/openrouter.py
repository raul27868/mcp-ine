"""Read-only, bounded HTTPS transport. Never forwards API keys on redirects."""
import http.client
import json
import re
import ssl
from decimal import Decimal
from time import monotonic
from urllib.parse import quote
from backend.security.pricing import dollars
from backend.security.budget import BudgetDenied

HOST = "openrouter.ai"
PATHS = {"key": "/api/v1/key", "models": "/api/v1/models"}
MAX_BYTES = 8 * 1024 * 1024
TIMEOUT = 15
MODEL_ID = re.compile(r"[A-Za-z0-9._:/+@~-]{1,512}")

class ProviderError(RuntimeError):
    pass

def _reject_constant(_):
    raise ValueError("Nonfinite JSON")

def _unique_pairs(pairs):
    result = {}
    for k, v in pairs:
        if k in result:
            raise ValueError("Duplicate JSON key")
        result[k] = v
    return result

# Two bounded path segments only; no URLs, query strings, dot segments or aliases.
ENDPOINT_MODEL_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}/[A-Za-z0-9][A-Za-z0-9._:+@-]{0,255}")

def get_json(resource, key, *, model_id=None, connection_factory=None):
    if resource == "endpoints":
        if not isinstance(model_id, str) or not ENDPOINT_MODEL_ID.fullmatch(model_id):
            raise ProviderError("Invalid endpoint model ID")
        path = "/api/v1/models/" + quote(model_id, safe="/:") + "/endpoints"
    elif resource in PATHS and model_id is None:
        path = PATHS[resource]
    else:
        raise ProviderError("Resource not permitted")
    if not isinstance(key, str) or not key or len(key)>4096 or any(not 33<=ord(c)<=126 for c in key):
        raise ProviderError("Invalid credential format")
    conn = (http.client.HTTPSConnection(HOST, timeout=TIMEOUT, context=ssl.create_default_context())
            if connection_factory is None else connection_factory(HOST,timeout=TIMEOUT))
    deadline = monotonic()+TIMEOUT
    try:
        conn.request("GET", path, headers={"Authorization": "Bearer "+key,
                     "Accept":"application/json","Accept-Encoding":"identity"})
        with conn.getresponse() as response:
            if response.status != 200:
                # Do not expose response bodies, redirect URLs or headers.
                raise ProviderError("HTTP "+str(response.status))
            if response.getheader("Content-Encoding","identity").lower() != "identity":
                raise ProviderError("Unexpected content encoding")
            content_type = response.getheader("Content-Type","").split(";")[0].strip().lower()
            if content_type != "application/json":
                raise ProviderError("Unexpected content type")
            chunks = bytearray()
            while True:
                if monotonic()>deadline:
                    raise ProviderError("Metadata timeout")
                chunk = response.read1(min(65536, MAX_BYTES+1-len(chunks)))
                if not chunk:
                    break
                chunks.extend(chunk)
                if len(chunks)>MAX_BYTES:
                    raise ProviderError("Metadata too large")
            if monotonic()>deadline:
                raise ProviderError("Metadata timeout")
        return json.loads(chunks, parse_float=Decimal, parse_constant=_reject_constant,
                          object_pairs_hook=_unique_pairs)
    except ProviderError:
        raise
    except (OSError, ValueError, http.client.HTTPException, RecursionError):
        raise ProviderError("Metadata request failed") from None
    finally:
        conn.close()

def monetary(value):
    try:
        dollars(value)
        return str(value)
    except BudgetDenied:
        return None

def key_summary(payload):
    data = payload.get("data") if isinstance(payload,dict) else None
    if not isinstance(data,dict):
        raise ProviderError("Invalid key response")
    limit = monetary(data.get("limit"))
    remaining = monetary(data.get("limit_remaining"))
    usage = monetary(data.get("usage"))
    reset = data.get("limit_reset")
    expires = data.get("expires_at")
    # Only known fixed metadata; no label, creator ID or raw provider response.
    if reset not in (None,"daily","weekly","monthly"):
        reset = "unknown"
    if not isinstance(expires,str) or not re.fullmatch(r"[0-9T:Z.+-]{1,40}",expires):
        expires = None
    management = data.get("is_management_key")
    provisioning = data.get("is_provisioning_key")
    return {"authenticated":True, "limit_usd":limit, "limit_remaining_usd":remaining,
            "usage_usd":usage, "usage_daily_usd":monetary(data.get("usage_daily")),
            "limit_reset":reset, "expires_at":expires,
            "is_management_key":management if type(management) is bool else None,
            "is_provisioning_key":provisioning if type(provisioning) is bool else None,
            "account_remaining_usd":None,
            "inference_enabled":False}

def models_summary(payload, *, diagnostics=None):
    rows = payload.get("data") if isinstance(payload,dict) else None
    if not isinstance(rows,list) or len(rows)>20000:
        raise ProviderError("Invalid model catalog")
    result = []
    report = {"received": len(rows), "invalid_entries": 0, "invalid_ids": 0,
              "duplicate_entries": 0, "accepted": 0, "invalid_id_examples": []}
    counts = {}
    for row in rows:
        identifier = row.get("id") if isinstance(row, dict) else None
        if isinstance(identifier, str) and MODEL_ID.fullmatch(identifier):
            counts[identifier] = counts.get(identifier, 0) + 1
    for row in rows:
        if not isinstance(row,dict):
            report["invalid_entries"] += 1
            continue
        identifier = row.get("id")
        if not isinstance(identifier,str) or not MODEL_ID.fullmatch(identifier):
            report["invalid_ids"] += 1
            if len(report["invalid_id_examples"]) < 5:
                # Report only shape, never raw untrusted strings.
                report["invalid_id_examples"].append({
                    "type": type(identifier).__name__,
                    "length": len(identifier) if isinstance(identifier,str) else None,
                    "first_codepoint": "U+%04X" % ord(identifier[0]) if isinstance(identifier,str) and identifier else None,
                    "unexpected_codepoints": sorted(set(
                        "U+%04X" % ord(c) for c in identifier[:512]
                        if not re.fullmatch(r"[A-Za-z0-9._:/+@~-]",c)
                    ))[:16] if isinstance(identifier,str) else []})
            continue
        if counts[identifier] > 1:
            report["duplicate_entries"] += 1
            continue
        params = row.get("supported_parameters")
        if not isinstance(params,list):
            params = []
        context = row.get("context_length")
        if type(context) is not int or context<=0:
            context = None
        pricing = row.get("pricing")
        if not isinstance(pricing,dict):
            pricing = {}
        # Values are USD per token (prompt/completion), not per million.
        prices = {field:monetary(pricing.get(field)) for field in
                  ("prompt","completion","request","internal_reasoning","web_search","image")}
        arch = row.get("architecture")
        text_model = isinstance(arch,dict) and isinstance(arch.get("input_modalities"),list) and isinstance(arch.get("output_modalities"),list) and "text" in arch["input_modalities"] and "text" in arch["output_modalities"]
        result.append({"id":identifier,"context_length":context,
                       "text":text_model,"tools":"tools" in params,
                       "structured_outputs":"structured_outputs" in params,
                       "response_format":"response_format" in params,
                       "pricing":prices,
                       "catalog_candidate":bool(text_model and "tools" in params and
                            "structured_outputs" in params and context is not None and
                            context>=17500 and prices["prompt"] is not None and prices["completion"] is not None)})
    report["accepted"] = len(result)
    report["partial"] = len(result) != len(rows)
    if diagnostics is not None:
        diagnostics.update(report)
    if rows and not result:
        raise ProviderError("No usable catalog entries")
    return result

