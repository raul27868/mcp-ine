"""Exact conservative arithmetic for explicitly bounded provider charges."""
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from backend.security.budget import BudgetDenied, amount
from backend.security.limits import MAX_INPUT_TOKENS, MAX_OUTPUT_TOKENS

NANO = 1_000_000_000

def dollars(value):
    # JSON parsers should preserve monetary decimals as strings/Decimal.
    if not isinstance(value, (str, Decimal, int)) or isinstance(value, bool):
        raise BudgetDenied("Unknown or invalid monetary amount")
    try:
        if len(str(value)) > 80:
            raise ValueError()
        d = Decimal(value)
        if not d.is_finite() or d < 0 or d > 1_000_000 or abs(d.as_tuple().exponent) > 30:
            raise ValueError()
        return Fraction(d)
    except (InvalidOperation, ValueError, OverflowError):
        raise BudgetDenied("Unknown or invalid monetary amount") from None

def token_count(value, maximum):
    if type(value) is not int or not 1 <= value <= maximum:
        raise BudgetDenied("Unknown or excessive token bound")
    return value

def ceil_fraction(x):
    return -(-x.numerator // x.denominator)

def maximum_cost(input_bound, output_bound, *, input_per_million=None,
                 output_per_million=None, extra_upper_usd=None):
    """Bounds include ALL prompt/output/reasoning tokens and all other fees.
    Unknown extra fees must be None, not zero. No tariff discovery here.
    """
    i = token_count(input_bound, MAX_INPUT_TOKENS)
    o = token_count(output_bound, MAX_OUTPUT_TOKENS)
    total = ((i*dollars(input_per_million) + o*dollars(output_per_million))
             / 1_000_000 + dollars(extra_upper_usd))
    # Reserve at least one nano-USD, even for an explicitly free request.
    return amount(max(1, ceil_fraction(total*NANO)))

def remaining_credit(*, key_remaining_usd=None, account_remaining_usd=None):
    """Both independently established bounds are mandatory; round down."""
    available = min(dollars(key_remaining_usd), dollars(account_remaining_usd))*NANO
    return amount(available.numerator // available.denominator, allow_zero=True)
