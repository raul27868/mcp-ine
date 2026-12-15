"""Read-only projection of provider routes; never a dispatch quote."""
from datetime import datetime, timezone
import re
from collections import Counter
from backend.llm.openrouter import ProviderError, ENDPOINT_MODEL_ID, monetary

TAG = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/+-]{0,127}")
PRICE_FIELDS = ("prompt", "completion", "request", "internal_reasoning",
                "web_search", "image", "input_cache_read", "input_cache_write",
                "audio", "video", "discount")
PARAMETERS = ("tools", "structured_outputs", "response_format", "max_tokens",
              "max_completion_tokens", "reasoning", "include_reasoning")

def positive_int(value):
    return value if type(value) is int and value > 0 else None

def endpoint_summary(payload, model_id):
    if not isinstance(model_id, str) or not ENDPOINT_MODEL_ID.fullmatch(model_id):
        raise ProviderError("Invalid endpoint model ID")
    data = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(data, dict) or data.get("id") != model_id:
        raise ProviderError("Endpoint model identity mismatch")
    rows = data.get("endpoints")
    if not isinstance(rows, list) or len(rows) > 1000:
        raise ProviderError("Invalid provider endpoints")
    tags = [r.get("tag") if isinstance(r, dict) else None for r in rows]
    counts = Counter(t for t in tags if isinstance(t, str) and TAG.fullmatch(t))
    result = []
    for row, tag in zip(rows, tags):
        if not isinstance(tag, str) or not TAG.fullmatch(tag) or counts[tag] != 1:
            continue
        prices = row.get("pricing")
        prices = prices if isinstance(prices, dict) else {}
        params = row.get("supported_parameters")
        params = params if isinstance(params, list) else []
        context = positive_int(row.get("context_length"))
        output = positive_int(row.get("max_completion_tokens"))
        price = {k: monetary(prices.get(k)) for k in PRICE_FIELDS}
        # Unknown pricing metadata is not interpreted as zero.
        unknown = sum(k not in PRICE_FIELDS for k in prices)
        result.append({"tag": tag, "context_length": context,
                       "max_completion_tokens": output,
                       "supported_parameters": [p for p in PARAMETERS if p in params],
                       "pricing": price, "unrecognized_pricing_fields": unknown,
                       "technical_candidate": bool(context is not None and context >= 17500
                           and output is not None and output >= 1500
                           and "tools" in params and "structured_outputs" in params
                           and price["prompt"] is not None and price["completion"] is not None)})
    return {"model_id": model_id, "fetched_at": datetime.now(timezone.utc).isoformat(),
            "received": len(rows), "accepted": len(result),
            "partial": len(rows) != len(result), "endpoints": result,
            "pricing_unit": "USD per token for prompt/completion; other fields as advertised",
            "availability_guaranteed": False, "spending_authorized": False}
