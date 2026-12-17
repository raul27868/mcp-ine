"""D.4.5A: isolated semantic runner, production-shaped protocol, fixtures only.

No real transport, key reader, MCP dispatch, production migration or permission.
"""
import argparse
from datetime import datetime, timedelta, timezone
import hashlib
import json
import sqlite3
from time import monotonic

from backend.agent.contracts import ContractError
from backend.agent.llm_adapter import Prepared, parse_completion
from backend.llm.agent_transport import wire_body
from backend.llm.openrouter import ProviderError
from backend.security.preflight import bounds
from experiments import agent_real_evaluation_plan as plan
from experiments import agent_metadata_adaptation as adapted
from experiments import agent_durable_query as durable
from experiments import agent_query_budget as accounting
from experiments import agent_wire_integration as integration
from experiments import agent_tenth_query as tenth
from experiments.agent_benchmark_fixtures import model_proposals

VERSION = "0.1.0"
CAP = plan.CAP_NANO
FAULTS = ("semantic_mismatch", "invalid_proposal", "wrong_model", "wrong_provider",
          "wrong_generation_model", "unrelated_tokens", "native_bound_exceeded",
          "charge_mismatch", "extra_nonzero", "post_timeout", "post_redirect",
          "bad_json", "lookup_unavailable", "lookup_error", "delayed_lookup")


def request(case):
    plan.require(case in plan.PILOT, "pilot_only")
    packet = plan.packet(case)
    route = adapted.ROUTE
    plan.require((route.requested_model, route.provider_route) ==
                 (plan.MODEL, plan.ROUTE), "route_changed")
    body = dict(packet["content"], model=route.requested_model, stream=False,
                reasoning={"enabled": False}, max_tokens=1500,
                provider={"only": [route.provider_route], "order": [route.provider_route],
                          "allow_fallbacks": False, "require_parameters": True})
    raw = wire_body(Prepared(None, "structured", json.dumps(body)), route)
    return (case, packet["content_sha256"], hashlib.sha256(raw).hexdigest()), raw


class SemanticAccounting(adapted.AdaptedAccounting):
    def __init__(self, budget):
        super().__init__(budget, accept_residual=True)
        self.cap, self.input_cap, self.output_cap = CAP, 16000, 1500

    def _time_ok(self):
        return 0 <= self.clock()-self.started < 180

    def reserve(self, stage, quote, input_bound, output_bound, request_hash, **kwargs):
        with self.budget.transaction() as db:
            binding = db.execute("SELECT wire_hash FROM semantic_binding").fetchall()
            durable.require(stage == "interpret" and binding == [(request_hash,)]
                            and (input_bound, output_bound) == (16000, 1500)
                            and bounds(quote, input_bound, output_bound)[0] == CAP
                            and db.execute("SELECT COUNT(*) FROM journal").fetchone() == (0,),
                            "semantic_single_post_policy")
        return super().reserve(stage, quote, input_bound, output_bound, request_hash, **kwargs)


class SemanticLease(adapted.AdaptedLease):
    scope_seconds = 180

    def _accounting_engine(self, budget):
        return SemanticAccounting(budget)


class SemanticFixture(durable.Fixture):
    def __init__(self, case):
        self.binding, self.body = request(case)
        super().__init__(route_kind="candidate-labels")
        try:
            with sqlite3.connect(self.root / durable.DB_NAME) as db:
                db.execute("CREATE TABLE semantic_binding(case_id TEXT, packet_hash TEXT, wire_hash TEXT)")
                db.execute("INSERT INTO semantic_binding VALUES(?,?,?)", self.binding)
        except BaseException:
            self.temp.cleanup()
            raise

    def lease(self, *, grant=False):
        return SemanticLease(self.root, self.nonce, grant=grant, accept_residual=True)


def evaluate(case, received):
    projected, _ = parse_completion(received, stage="interpret", mode="structured", route=adapted.ROUTE)
    message = json.loads(projected)
    plan.require(message["tool_calls"] == [] and type(message["content"]) is str,
                 "structured_channel_required")
    return plan.review_proposal(case, message["content"])


def _evaluate_once(case, body, wire_hash, lease, protocol, quote):
    """Core protocol for an already admitted single-case scope.

    The caller must bind and authorize the lease and close it on every exit.
    This increment only constructs those dependencies with fixtures.
    """
    result = dict(status="blocked", reason="not_completed", semantic_match=False,
                  contract_valid=False, settlement=None, issues=[], warnings=[], aggregate_verified=False)
    try:
        durable.require(request(case)[1] == body and hashlib.sha256(body).hexdigest() == wire_hash,
                        "case_wire_binding")
        rid, reserved = accounting.reserve(lease, "interpret", quote=quote,
            input_bound=16000, output_bound=1500, request_hash=wire_hash)
        durable.require(reserved == CAP, "unexpected_reservation")
        received, parsed = lease.dispatch(rid, body, protocol.post_once)
        anchor = lease.record_completion(rid, parsed, semantic_valid=None)
        try:
            review = evaluate(case, received)
            result.update(semantic_match=review["semantic_match"], contract_valid=review["contract_valid"],
                          reason=review["reason"])
        except ContractError as exc:
            result["reason"] = exc.code
        if anchor["semantic_pending"]:
            lease.record_semantic(rid, result["semantic_match"])
        try:
            data = protocol.generation()
        except ProviderError:
            lease.uncertain(rid, "lookup_unavailable")
            result["reason"] = "wire_lookup_failed"
        else:
            outcome = lease.settle(rid, data)
            result.update(settlement=outcome["status"], issues=outcome.get("issues", []),
                          warnings=outcome.get("warnings", []))
            if result["semantic_match"] and outcome["proposal_may_continue"]:
                result.update(status="matched_stopped", reason=None)
            elif result["reason"] is None:
                result["reason"] = "economic_gate"
    except (ProviderError, durable.BudgetDenied, sqlite3.Error):
        result["reason"] = "wire_or_budget_blocked"
    return result


def run(case, fault=None):
    plan.require(fault is None or fault in FAULTS, "unknown_fault")
    proposal = model_proposals()["Q04" if fault == "semantic_mismatch" and case != "Q04"
                                 else "Q01" if fault == "semantic_mismatch" else case]
    message = json.dumps({"role": "assistant", "content": json.dumps(proposal), "tool_calls": []})
    completion, generation = adapted.responses("interpret", message, fault or "observed_shape")
    wire = integration.ScriptedWire(completion, generation, fault)
    trace, pauses = [], []
    with SemanticFixture(case) as fixture:
        ident, packet_hash, wire_hash = fixture.binding
        with fixture.lease(grant=True) as lease:
            now = datetime.now(timezone.utc)
            permit = tenth.TenthPermission(now, now + timedelta(seconds=180), monotonic()+180)
            protocol = tenth.DeferredHTTP(lease=lease, permit=permit, trace=trace, factory=wire,
                key="fixture-not-a-key", deadline=monotonic()+60, digest=wire_hash, pause=pauses.append)
            quote = accounting.quote(model=adapted.ROUTE.requested_model,
                input_per_million="0.03", output_per_million="0.20", extra_upper_usd="0.00072")
            result = _evaluate_once(case, fixture.body, wire_hash, lease, protocol, quote)
        with fixture.lease() as inspection:
            ledger = inspection.status()
        return dict(version=VERSION, mode="offline-semantic-runner", case=ident,
            packet_sha256=packet_hash, request_sha256=wire_hash, request_bytes=len(fixture.body),
            **result, fixture_ledger=ledger, fixture_post_attempts=wire.methods.count("POST"),
            fixture_get_attempts=wire.methods.count("GET"), lookup_trace=trace,
            simulated_waits_s=pauses,
            fixture_connections_closed=wire.closed==len(wire.methods), proposal_retained=False,
            plan_released=False, real_ledger_used=False, real_llm_calls=0, real_mcp_calls=0,
            network_calls=0, spending_authorized=False, live_ready=False,
            exact_route_verified=False, maximum_real_cost_verified=False)


def demo():
    results = [run(case) for case in plan.PILOT]
    failures = [run("Q01", fault) for fault in FAULTS]
    checks = [r["status"]=="matched_stopped" for r in results]
    checks += [r["status"]==("matched_stopped" if f=="delayed_lookup" else "blocked")
               for f,r in zip(FAULTS,failures)]
    all_results = results+failures
    checks = [ok and r["fixture_post_attempts"]==1 and r["fixture_ledger"]["stopped"]
              and r["fixture_ledger"]["scope_state"]=="closed" and not r["plan_released"]
              for ok,r in zip(checks, all_results)]
    return dict(version=VERSION, mode="offline-semantic-runner", scenarios=len(checks),
                matched=sum(checks), pilot=results, faults=dict(zip(FAULTS, failures)),
                real_llm_calls=0, real_mcp_calls=0, network_calls=0, real_ledger_used=False,
                spending_authorized=False, live_ready=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version=VERSION)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--demo", action="store_true")
    group.add_argument("--case", choices=plan.PILOT)
    group.add_argument("--execute", action="store_true")
    args = parser.parse_args()
    if args.execute:
        print(json.dumps({"status":"production_disabled", "spending_authorized":False,
                          "live_ready":False, "network_calls":0, "post_attempts":0}))
        return 1
    result = demo() if args.demo else run(args.case)
    print(json.dumps(result, indent=2))
    return int(result["matched"] != result["scenarios"] if args.demo else result["status"]!="matched_stopped")


if __name__ == "__main__":
    raise SystemExit(main())
