"""F4.4D.3.18: one semantic LLM stage, five deterministic local stages.

Reviewed fixed Madrid query only. Offline fixtures; no real runner, key,
network, permission, migration or public API. The existing six-stage real
ledger/runner is NOT compatible with this new dispatch schedule.
"""
import argparse
import asyncio
import json

from backend.agent import contracts as c
from backend.agent.llm_adapter import AdapterError
from experiments import agent_delegated_flow as delegated
from experiments import agent_final_response as final_response
from experiments import agent_mcp_population as population
from experiments import agent_metadata_adaptation as adapted
from experiments import agent_wire_integration as integration

VERSION = "0.1.0"
PROFILE = "deterministic-fixed-v1"
LOCAL_STAGES = c.STAGES[1:]
CASES = {
    # All model decisions are confined to interpret.
    **{k: (v[0], v[2], v[3]) for k, v in delegated.CASES.items() if v[1] == 1},
    "total": ("answered", 5, None),
    "unspecified": ("answered", 5, None),
    "equivalent": ("answered", 5, None),
    # These are data faults, not fabricated model proposals.
    "ambiguous_operation": ("abstain", 1, "ambiguous_or_missing"),
    "ambiguous_table": ("abstain", 2, "ambiguous_or_missing"),
    "missing_group_data": ("abstain", 3, "unexpected_groups"),
    "changed_group_label": ("abstain", 3, "unexpected_groups"),
    "ambiguous_value": ("abstain", 4, "ambiguous_or_missing"),
    "missing_value_group": ("abstain", 4, "value_coverage"),
    "wrong_source": ("abstain", 5, "wrong_source"),
    "wrong_period": ("abstain", 5, "wrong_period"),
    "wrong_unit": ("abstain", 5, "wrong_unit_or_scale"),
    "wrong_quality": ("abstain", 5, "wrong_quality"),
    "wrong_categories": ("abstain", 5, "wrong_categories"),
    "wrong_value": ("abstain", 5, "wrong_value"),
}


def local_proposal(stage, view):
    """Derive the only admissible local proposal from reviewed registry labels.

    Population.flow has already verified the MCP response shape and loaded
    candidates into the current context. Never manufacture IDs or fill missing
    dimensions; uncertainty or ambiguity must stop the query.
    """
    if stage not in LOCAL_STAGES or view["stage"] != stage:
        raise AdapterError("local_stage_mismatch")
    candidates = view["candidates"]
    selected = view["selected"]
    def require(ok):
        if not ok:
            raise AdapterError("local_selection_unverified")
    def unique(kind, rows):
        matches = [r for r in rows if r["kind"] == kind]
        require(len(matches) == 1)
        return matches[0]
    def groups(rows, table):
        gs = [r for r in rows if r["kind"] == "groups"]
        require(len(gs) == 3 and {g["label"] for g in gs} == set(population.GROUP_CHOICES)
                and all(g["parent_ref"] == table["ref"] for g in gs))
        return gs
    reason = "Selección local verificada"
    if stage == "operations":
        op = unique("operations", candidates)
        require(len(candidates) == 1 and op["label"] == population.OP_NAME)
        return {"selected_operations": [{"candidate_ref": op["ref"], "reason": reason,
                                         "table_queries": list(population.TABLE_TERMS)}]}
    if stage == "tables":
        op = unique("operations", selected)
        tab = unique("tables", candidates)
        require(len(candidates) == 1 and tab["label"] == population.TABLE_NAME and tab["parent_ref"] == op["ref"])
        return {"selected_tables": [{"table_ref": tab["ref"], "reason": reason}]}
    tab = unique("tables", selected)
    if stage == "groups":
        gs = groups(candidates, tab)
        require(len(candidates) == len(gs))
        return {"selected_groups": [{"table_ref": tab["ref"], "group_ref": g["ref"],
                                      "value_queries": list(population.GROUP_CHOICES[g["label"]][1] or []),
                                      "reason": reason} for g in gs]}
    if stage == "values":
        gs = {g["ref"]:g for g in groups(selected, tab)}
        require(len(candidates) == len(gs) and {v["parent_ref"] for v in candidates} == set(gs)
                and all(v["kind"] == "values" and v["label"] == population.GROUP_CHOICES[gs[v["parent_ref"]]["label"]][0]
                        for v in candidates))
        return {"selections": [{"table_ref": tab["ref"], "reason": reason,
                                 "selected_values": [{"group_ref": v["parent_ref"], "value_ref": v["ref"]}
                                                     for v in candidates]}]}
    ev = unique("evidence", candidates)
    require(len(candidates) == 1 and ev["parent_ref"] == tab["ref"])
    return {"evidence_refs": [ev["ref"]], "calculation_refs": [],
            "explanation": "Dato validado por Python", "limitations": []}


class Handler:
    """Only interpret can invoke the supplied driver; ownership is diagnostic."""
    def __init__(self, driver, *, interpret_owner="llm_fixture"):
        if interpret_owner not in ("llm_fixture", "llm_real"):
            raise AdapterError("invalid_diagnostic_owner")
        self.interpret_owner = interpret_owner
        self.driver = driver
        self.trace = []

    def __call__(self, ctx, stage, mode, raw):
        if (len(self.trace) >= len(c.STAGES) or stage != c.STAGES[len(self.trace)]
                or ctx.stage != stage or mode != "structured"):
            raise AdapterError("local_stage_mismatch")
        owner = self.interpret_owner if stage == "interpret" else "python"
        entry = {"stage": stage, "owner": owner, "accepted": False}
        self.trace.append(entry)
        if stage == "interpret":
            self.driver(ctx, stage, mode, raw)
            if len(self.driver.trace) != 1 or self.driver.trace[0].get("downstream_released") is not True:
                raise AdapterError("economic_gate")
        else:
            # Both proposals are local: the flow's trusted construction and
            # this independent projection. No model content is accepted here.
            expected = c.receive(stage, raw, mode=mode)
            proposal = local_proposal(stage, ctx.proposal_view())
            if integration.comparable(proposal) != integration.comparable(expected):
                raise AdapterError("local_projection_mismatch")
            population.accept(ctx, stage, proposal)
        entry["accepted"] = True


def records_for(case):
    rows = integration.records()
    if case == "ambiguous_operation":
        rows[0]["operations"].append({**rows[0]["operations"][0], "Id": 99991})
        rows[0]["matches"] = 2
    if case == "ambiguous_table":
        group = rows[1]["results_by_operation"][0]
        group["tables"].append({**group["tables"][0], "Id": 99992})
        group["matches"] = 2
    g = rows[2]["results_by_table"][0]
    if case == "missing_group_data":
        g["selected_variables"].pop()
        g["total_variables"] = 2
    if case == "changed_group_label":
        g["selected_variables"][0]["Nombre"] = "Dimensión desconocida"
    if case == "ambiguous_value":
        vals = rows[3]["results"][0]["selected_values"]
        vals.append({**vals[0], "Id": 99993})
    if case == "missing_value_group":
        rows[3]["results"].pop()
    data = rows[4]["results"][0]
    series = data["results"][0]
    if case == "wrong_source": data["source"]["table"]["url"] = "https://example.invalid"
    if case == "wrong_period": data["applied_period"] = "date=20250102:20250102"
    if case == "wrong_unit": series["Unidad"]["Nombre"] = "Miles"
    if case == "wrong_quality": series["Data"][0]["TipoDato"]["Codigo"] = "P"
    if case == "wrong_categories": series["MetaData"][0]["Nombre"] = "Otra categoría"
    if case == "wrong_value": series["Data"][0]["Valor"] = -1
    return rows


async def run(case):
    if case not in CASES:
        raise ValueError("unknown_case")
    records, calls = records_for(case), []
    async def call(tool, args):
        # No real MCP client, even when fixtures fail.
        payload = json.dumps(records[len(calls)])
        calls.append((tool, args))
        return {"tool": tool, "status": "ok", "isError": False, "result": {
            "structuredContent": {"result": payload}, "content": [{"type": "text", "text": payload}]}}
    report = population.new_report()
    with adapted.AdaptedFixture(accept_residual=True) as fixture:
        with fixture.lease(grant=True) as lease:
            driver = delegated.Driver(lease, case)
            handler = Handler(driver)
            try:
                await population.flow(call, report, proposal_handler=handler)
            finally:
                driver.close()
        with fixture.lease() as lease:
            state = lease.status()
    entries = handler.trace
    if report["status"] == "answered" and not (
        [e["stage"] for e in entries] == list(c.STAGES) and all(e["accepted"] for e in entries)
        and len(driver.trace) == 1 and driver.trace[0]["downstream_released"] is True
        and len(calls) == 5 and state["post_markers"] == 1 and state["reserved_nano_usd"] == 0
        and state["scope_state"] == "closed" and state["scope_stopped"] and report["context_closed"]
    ):
        report.update(status="abstain", reason="local_final_gate", evidence=None, response=None)
    return {
        "case": case, "status": report["status"], "reason": report["reason"],
        "stage_trace": entries, "llm_fixture_calls": sum(w.methods.count("POST") for w in driver.wires),
        "get_fixture_calls": sum(w.methods.count("GET") for w in driver.wires),
        "mcp_fixture_calls": len(calls), "python_stages_accepted": sum(e["owner"] == "python" and e["accepted"] for e in entries),
        "context_closed": report["context_closed"], "all_connections_closed": all(w.closed == len(w.methods) for w in driver.wires),
        "synthetic_value": report["evidence"]["value"] if report["status"] == "answered" else None,
        "scope_notes": final_response.scope_notes() if report["status"] == "answered" else [],
        "fixture_ledger": state, "network_calls": 0, "real_llm_calls": 0, "real_mcp_calls": 0,
        "real_ledger_used": False, "spending_authorized": False, "live_ready": False,
    }


def matched(r):
    status, calls, reason = CASES[r["case"]]
    state = r["fixture_ledger"]
    return (r["status"] == status and r["reason"] == reason and r["llm_fixture_calls"] == r["get_fixture_calls"] == 1
            and r["mcp_fixture_calls"] == calls and r["context_closed"] and r["all_connections_closed"]
            and state["post_markers"] == 1 and state["query_spent_nano_usd"] == 33792
            and state["reserved_nano_usd"] == 0 and state["scope_state"] == "closed" and state["scope_stopped"] and state["stopped"]
            and (r["python_stages_accepted"] == 5 and r["synthetic_value"] == 1234 and len(r["scope_notes"]) == 3
                 if status == "answered" else r["synthetic_value"] is None and r["scope_notes"] == []))


def demo():
    results = [asyncio.run(run(case)) for case in CASES]
    mismatches = [r["case"] for r in results if not matched(r)]
    return {"version": VERSION, "mode": "offline-fixed-query", "profile": PROFILE,
            "scenarios": len(results), "matched": len(results)-len(mismatches), "mismatches": mismatches,
            "answered": sum(r["status"] == "answered" for r in results), "abstained": sum(r["status"] == "abstain" for r in results),
            "llm_calls_per_success": 1, "previous_llm_calls_per_success": 6, "mcp_calls_per_success": 5,
            "network_calls": 0, "real_llm_calls": 0, "real_mcp_calls": 0, "real_ledger_used": False,
            "spending_authorized": False, "live_ready": False, "production_policy_enabled": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version=VERSION)
    g = parser.add_mutually_exclusive_group(required=True)
    g.add_argument("--demo", action="store_true")
    g.add_argument("--case", choices=CASES)
    args = parser.parse_args()
    result = demo() if args.demo else asyncio.run(run(args.case))
    print(json.dumps(result, indent=2))
    return int(bool(result["mismatches"]) if args.demo else not matched(result))


if __name__ == "__main__":
    raise SystemExit(main())
