"""F4.4D.4.5A.5.4: local semantic candidate 0.2.0.

Uses the frozen 0.1.0 validator, oracle and bank; changes only the system
prompt in candidate packets. No wire request, transport, ledger or live entry.
"""
import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys

from backend.agent import contracts as c
from backend.agent import statistical_profiles as sp
from experiments import agent_real_evaluation_plan as baseline
from experiments import agent_semantic_contract_diagnostics as diag

VERSION = "0.2.0"
PROMPT_REVISION = "statistical_intent_prompt_v2"
CONTRACT_VERSION = "0.1.0"
PILOT = ("Q01", "Q17", "Q19", "Q04", "Q07", "Q10")
BASELINE_PLAN_SHA256 = "d9b47c71a9ea6af7d4ea6bb74a3d945a226f282e8386f5295cee3bb0fbecf709"
SUFFIX = "\n\n" + """Codificación obligatoria:
- Las ocho claves siguen presentes. En clarify o abstain: indicator="", territory={"level":"","name":""}, periods=[], dimensions=[], operation="". No conserves datos parciales. En clarify: clarify_fields contiene todos y solo los campos esenciales no resueltos, del enum y sin duplicados; reason="". En abstain: clarify_fields=[]; reason es un valor no vacío del enum. En query: clarify_fields=[]; reason="".
- Usa el kind del perfil y dígitos ASCII. Formatos exactos de value: date AAAA-MM-DD (2001-02-03), month AAAA-MM (2001-02), quarter AAAA-Qn (2001-Q2, Q mayúscula y n de 1 a 4), year AAAA (2001). No emitas los marcadores literales, T, espacios ni formatos alternativos. Año 0001–9999 y calendario válido. Si el periodo es inequívoco, conviértelo a formato canónico; no inventes datos.
- Antes de emitir el JSON comprueba la rama, los vacíos por tipo y los periodos. No añadas explicación."""
SUFFIX_SHA256 = "c6667d727f96deec001171b14c536a7bb0d93f254b5f29461d9e8636fd33d7a9"
SUFFIX_BYTES = 938
BASELINE_PACKETS = {
    "Q01": "97bd07a72f0fcd38141ecfd2309db2d823e6fa462278f6e0b1a48d62d324e237",
    "Q17": "746a038512c44c5a18b39f5a171a2445f6fafc155ce26deb9a0f26f4576f73db",
    "Q19": "2829b507296d8fa9757345ee3203d74322fcae08290fe1a2f1c07f050f35d2d5",
    "Q04": "1e618ae31f73c960b5a23a9beeaf25c5c16d0b73732fe5c142a3e6a895bba0ae",
    "Q07": "588db5d52294a7d8aaae7a3438fc845bce36699834b0b1cdfed5e3e55529def8",
    "Q10": "9480d5998143a440bc47920d46bdb4eee96cedde40bd68e320c856ec7f352575",
}
CANDIDATE_PACKETS = {
    "Q01": "11cf4cd255a2853762f965e676179c7847a055234da852fbdf61cb012aa9a45c",
    "Q17": "8d991d192fc5f33f4be80a9dee6ecf44bd200fd3500d2eb31eee19217aceca22",
    "Q19": "de23f7e0b0ee1214c72ea674278d1c9c8bc9387e59f451494355a281d9538a8a",
    "Q04": "dc1902a43a6e73188ed7fc83f4af2f945406825f2e804f8c369b1fc4b675c9d6",
    "Q07": "3fd8d8af2f9172573bb7b69b7c86f1b7830c17939cec6a4e4e704356ec46a1da",
    "Q10": "74840eb45dc0a831b97e3eca6fa91af02a6f90c08c91213529f983f8b84c3cfd",
}


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def verify_design():
    """Frozen baseline and approved design; do not silently repin."""
    baseline.require(baseline.VERSION == CONTRACT_VERSION == c.VERSION == sp.VERSION
                     and baseline.bank.VERSION == "1.0.0" and baseline.PILOT == PILOT
                     and diag.VERSION == "0.1.0",
                     "candidate_baseline_version_changed")
    baseline.require(_sha(baseline.__file__) == BASELINE_PLAN_SHA256, "baseline_plan_changed")
    baseline.verify_pins()
    raw = SUFFIX.encode("utf-8")
    baseline.require(len(raw) == SUFFIX_BYTES
                     and hashlib.sha256(raw).hexdigest() == SUFFIX_SHA256,
                     "candidate_suffix_changed")


def _version_fields():
    return {"version": VERSION, "prompt_revision": PROMPT_REVISION,
            "contract_version": CONTRACT_VERSION, "baseline_plan_version": baseline.VERSION,
            "diagnostic_version": diag.VERSION}


def candidate_packet(ident):
    baseline.require(type(ident) is str and ident in PILOT, "candidate_case_not_in_pilot")
    verify_design()
    old = baseline.packet(ident)
    baseline.require(old["content_sha256"] == BASELINE_PACKETS[ident], "baseline_packet_changed")
    content = deepcopy(old["content"])
    baseline.require(set(content) == {"messages", "response_format"}
                     and [m["role"] for m in content["messages"]] == ["system", "user"],
                     "candidate_packet_shape")
    content["messages"][0]["content"] += SUFFIX
    digest = baseline.digest(content)
    baseline.require(digest == CANDIDATE_PACKETS[ident] and digest != old["content_sha256"],
                     "candidate_packet_changed")
    return {**_version_fields(), "mode": "local-candidate-packet", "case": ident,
            "baseline_packet_sha256": old["content_sha256"], "content_sha256": digest,
            "content": content, "candidate_model": old["candidate_model"],
            "candidate_route": old["candidate_route"], "not_a_wire_request": True,
            **baseline.stopped_fields()}


def manifest():
    packets = [candidate_packet(ident) for ident in PILOT]
    return {**_version_fields(), "mode": "offline-candidate-manifest",
            "status": "prepared_stopped", "frozen_inputs_verified": True,
            "pilot_cases": len(PILOT), "suffix_utf8_bytes": SUFFIX_BYTES,
            "suffix_sha256": SUFFIX_SHA256,
            "candidate_model": baseline.MODEL, "candidate_route": baseline.ROUTE,
            "source_sha256": {
                "experiments/agent_semantic_candidate_v2.py": _sha(__file__),
                "experiments/agent_semantic_contract_diagnostics.py": _sha(diag.__file__)},
            "cases": [{"case": p["case"], "baseline_packet_sha256": p["baseline_packet_sha256"],
                       "candidate_packet_sha256": p["content_sha256"]} for p in packets],
            "not_a_wire_request": True, **baseline.stopped_fields()}


def review_candidate(ident, raw):
    packet = candidate_packet(ident)
    result = baseline.review_proposal(ident, raw)
    baseline.require(result["expected_packet_sha256"] == packet["baseline_packet_sha256"],
                     "baseline_review_packet_changed")
    if result["reason"] not in diag.TARGET_CODES:
        diagnostic = diag.not_applicable()
    elif (result["status"] != "blocked" or result["contract_valid"] is not False
          or result["semantic_match"] is not False):
        diagnostic = diag.unavailable()
    else:
        try:
            diagnostic = diag.sanitize(diag.diagnose(raw, result), result)
        except Exception:  # auxiliary failure must never override the original verdict
            diagnostic = diag.unavailable()
    return {**result, **_version_fields(), "mode": "local-candidate-review",
            "baseline_packet_sha256": result["expected_packet_sha256"],
            "expected_packet_sha256": packet["content_sha256"],
            "contract_diagnostic": diagnostic}


def demo():
    from experiments.agent_semantic_failure_analysis import scenarios, SAFETY_FIELDS

    results = []
    for name, case, proposal, reason, schema_expected, contract_expected in scenarios():
        raw = json.dumps(proposal, ensure_ascii=False)
        try:
            c._check(c.parse_json(raw), sp.schema())
            schema_valid = True
        except c.ContractError:
            schema_valid = False
        old = baseline.review_proposal(case, raw)
        new = review_candidate(case, raw)
        unchanged = all(new[k] == v for k, v in old.items()
                        if k not in ("version", "mode", "expected_packet_sha256"))
        expected = "available" if reason in diag.TARGET_CODES else "not_applicable"
        detail = new["contract_diagnostic"]
        diagnosed = detail["status"] == expected and diag.sanitize(detail, new) == detail
        safe = all(field in new and not new[field] for field in SAFETY_FIELDS)
        success = reason is None
        matched = (unchanged and diagnosed and safe and schema_valid == schema_expected
                   and new["contract_valid"] == contract_expected
                   and new["semantic_match"] == success and new["reason"] == reason
                   and new["status"] == ("matched_stopped" if success else "blocked")
                   and new["baseline_packet_sha256"] == BASELINE_PACKETS[case]
                   and new["expected_packet_sha256"] == CANDIDATE_PACKETS[case])
        results.append({"scenario": name, "case": case, "reason": new["reason"],
                        "contract_valid": new["contract_valid"], "semantic_match": new["semantic_match"],
                        "contract_diagnostic": detail, "verdict_unchanged": unchanged,
                        "diagnostic_matched": diagnosed, "safe": safe, "matched": matched})
    return {**_version_fields(), "mode": "offline-candidate-review-fixtures",
            "scenarios": len(results), "matched": sum(r["matched"] for r in results),
            "verdicts_unchanged": sum(r["verdict_unchanged"] for r in results),
            "diagnostics_matched": sum(r["diagnostic_matched"] for r in results),
            "safety_checks_passed": all(r["safe"] for r in results),
            "historical_proposals_reconstructed": False, "results": results,
            **baseline.stopped_fields()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--plan", action="store_true")
    group.add_argument("--packet", choices=PILOT)
    group.add_argument("--review-proposal", choices=PILOT)
    group.add_argument("--demo", action="store_true")
    group.add_argument("--version", action="version", version=VERSION)
    args = parser.parse_args()
    try:
        if args.plan:
            result = manifest()
        elif args.packet:
            result = candidate_packet(args.packet)
        elif args.review_proposal:
            result = review_candidate(args.review_proposal, sys.stdin.read(c.MAX_JSON_BYTES + 1))
        else:
            result = demo()
    except (c.ContractError, OSError, ValueError, TypeError):
        result = {**_version_fields(), "status": "blocked", "reason": "candidate_local_failure",
                  **baseline.stopped_fields()}
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return int(result.get("status") == "blocked" or
               (args.demo and result.get("matched") != result.get("scenarios")))


if __name__ == "__main__":
    raise SystemExit(main())
