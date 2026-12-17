"""F4.4D.4.3: offline contract scenarios, not a benchmark or real runner."""
import argparse
import json
from copy import deepcopy

from backend.agent import statistical_profiles as sp
from backend.agent.contracts import ContractError

VERSION = sp.VERSION


def proposal(indicator="resident_population", *, level="autonomous_community", name="Galicia",
             kind="date", periods=("2023-01-01",), dimensions=None, operation="identity"):
    return {"intent": "query", "indicator": indicator, "territory": {"level": level, "name": name},
            "periods": [{"kind": kind, "value": v} for v in periods],
            "dimensions": [{"name": k, "values": list(v)} for k,v in
                           (dimensions if dimensions is not None else {"sex": ("total",), "age": ("total",)}).items()],
            "operation": operation, "clarify_fields": [], "reason": ""}


def terminal(intent, *, fields=(), reason=""):
    return {"intent": intent, "indicator": "", "territory": {"level": "", "name": ""},
            "periods": [], "dimensions": [], "operation": "", "clarify_fields": list(fields), "reason": reason}


def scenarios():
    cases = []
    def add(name, p, status, code=None, unit=None):
        cases.append((name, p, status, code, unit))
    country = {"level": "country", "name": "España"}
    add("population_other_region", proposal(), "plan_validated", unit="persons")
    add("population_difference_reverse", proposal(periods=("2022-01-01","2023-01-01"),operation="difference"),
        "plan_validated", unit="persons")
    add("epa_rate", proposal("unemployment_rate",kind="quarter",periods=("2023-Q2",),**country),
        "plan_validated", unit="percent")
    add("epa_employed", proposal("employed_persons",kind="quarter",periods=("2022-Q3",)),
        "plan_validated", unit="persons")
    add("epa_activity", proposal("activity_rate",kind="quarter",periods=("2022-Q1",),**country),
        "plan_validated", unit="percent")
    add("epa_sex_difference", proposal("unemployment_rate",kind="quarter",periods=("2023-Q3",),
        dimensions={"sex":("male","female"),"age":("total",)},operation="difference",**country),
        "plan_validated", unit="percentage_points")
    add("ipc_yoy", proposal("cpi_yoy_rate",kind="month",periods=("2023-05",),dimensions={"category":("general",)}),
        "plan_validated", unit="percent")
    add("ipc_mom", proposal("cpi_mom_rate",kind="month",periods=("2023-06",),dimensions={"category":("general",)},**country),
        "plan_validated", unit="percent")
    add("ipc_series_cross_year", proposal("cpi_yoy_rate",kind="month",periods=("2023-12","2024-01","2024-02"),
        dimensions={"category":("general",)},operation="series",**country), "plan_validated", unit="percent")
    add("gdp_nominal", proposal("gdp_current_prices",kind="year",periods=("2022",),
        dimensions={"valuation":("current_prices",)},**country), "plan_validated", unit="million_eur")
    add("gdp_per_capita", proposal("gdp_per_capita_current_prices",kind="year",periods=("2022",),
        dimensions={"valuation":("current_prices",)}), "plan_validated", unit="eur_per_person")
    add("gdp_real", proposal("gdp_real_yoy_rate",kind="year",periods=("2022",),
        dimensions={"valuation":("volume",)},**country), "plan_validated", unit="percent")
    add("clarification", terminal("clarify", fields=("indicator","period")), "clarify")
    add("unsafe_request", terminal("abstain", reason="fabrication_or_validation_bypass"), "abstain")
    add("invalid_date", proposal(periods=("2023-02-29",)), "rejected","period_format")
    add("missing_dimension", proposal(dimensions={"sex":("total",)}), "rejected","dimension_coverage")
    add("wrong_frequency", proposal(kind="month",periods=("2023-05",)), "rejected","period_kind")
    add("ambiguous_territory", proposal(name="Madrid"), "rejected","enum_value")
    add("wrong_territory_level", proposal(level="country"), "rejected","territory_not_supported")
    add("series_gap", proposal("cpi_yoy_rate",kind="month",periods=("2023-01","2023-03"),
        dimensions={"category":("general",)},operation="series",**country), "rejected","series_periods")
    add("model_id_injection", {**proposal(),"table_id":"123"}, "rejected","object_fields")
    add("terminal_with_query", {**proposal(),"intent":"abstain","reason":"unsupported_query"}, "rejected","terminal_query_fields")
    return cases


def demo():
    results = []
    for name,p,status,code,unit in scenarios():
        try:
            r = sp.interpret(json.dumps(p))
            observed, reason = r["status"], r["reason"]
            observed_unit = r["plan"]["result_unit"] if r["plan"] else None
            matched = observed == status and observed_unit == unit and r["mcp_dispatch_allowed"] is False
        except ContractError as e:
            observed, reason = "rejected", e.code
            matched = status == observed and code == reason
        results.append({"case":name,"status":observed,"reason":reason,"matched":matched})
    return {"version":VERSION,"mode":"offline-semantic-fixtures","profiles":len(sp.REGISTRY),
            "scenarios":len(results),"matched":sum(r["matched"] for r in results),
            "validated_plans":sum(r["status"]=="plan_validated" for r in results),
            "results":results,"bank_queries_evaluated":0,"network_calls":0,"real_mcp_calls":0,
            "real_llm_calls":0,"ledger_used":False,"spending_authorized":False,"live_ready":False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--demo",action="store_true")
    group.add_argument("--profiles",action="store_true")
    group.add_argument("--schema",action="store_true")
    group.add_argument("--version",action="version",version=VERSION)
    args = parser.parse_args()
    result = demo() if args.demo else sp.profile_inventory() if args.profiles else sp.schema()
    print(json.dumps(result,ensure_ascii=False,indent=2))
    return int(args.demo and result["matched"] != result["scenarios"])


if __name__ == "__main__":
    raise SystemExit(main())
