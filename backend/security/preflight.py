"""Offline preflight using supplied evidence; no API, key or network access."""
from dataclasses import dataclass
from datetime import datetime, timezone, timedelta
from backend.security.budget import BudgetDenied
from backend.security.pricing import maximum_cost, remaining_credit

MAX_EVIDENCE_AGE = timedelta(seconds=60)

@dataclass(frozen=True)
class Quote:
    model: str
    input_per_million: str
    output_per_million: str
    extra_upper_usd: str
    key_remaining_usd: str
    account_remaining_usd: str
    observed_at: datetime
    enabled: bool = False

def bounds(quote, input_bound, output_bound):
    if not isinstance(quote, Quote) or quote.enabled is not True:
        raise BudgetDenied("Provider not enabled")
    if not isinstance(quote.model, str) or not quote.model.strip() or len(quote.model)>200:
        raise BudgetDenied("Unknown model")
    now = datetime.now(timezone.utc)
    if not isinstance(quote.observed_at, datetime) or quote.observed_at.tzinfo is None or quote.observed_at.utcoffset() is None:
        raise BudgetDenied("Unknown quote age")
    age = now - quote.observed_at
    if age < timedelta(0) or age > MAX_EVIDENCE_AGE:
        raise BudgetDenied("Stale or future evidence")
    maximum = maximum_cost(input_bound, output_bound,
        input_per_million=quote.input_per_million,
        output_per_million=quote.output_per_million,
        extra_upper_usd=quote.extra_upper_usd)
    remaining = remaining_credit(key_remaining_usd=quote.key_remaining_usd,
                                 account_remaining_usd=quote.account_remaining_usd)
    return maximum, remaining

def dry_run(budget, quote, input_bound, output_bound, *, authorized=False):
    maximum, remaining = bounds(quote, input_bound, output_bound)
    result = budget.preview(maximum, authorized=authorized, provider_remaining=remaining)
    return {**result, "model": quote.model, "simulation": True,
            "provider_verified": False, "network_used": False}
