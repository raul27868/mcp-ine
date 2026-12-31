"""A.5.6A: frozen candidate wire comparison; no transport or execution path."""
import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path

from backend.agent.llm_adapter import Prepared, parse_completion
from backend.llm.agent_transport import wire_body
from experiments import agent_metadata_adaptation as adapted
from experiments import agent_real_evaluation_plan as plan
from experiments import agent_semantic_candidate_v2 as candidate
from experiments import agent_semantic_runner as original

VERSION = "0.1.0"
SERIES = "semantic_candidate_v2_pilot"
ROOT = Path(__file__).resolve().parents[1]
PACKETS = ROOT / "docs/experiments/F4_4D_4_5A_5_4_SEMANTIC_CANDIDATE_MANIFEST.json"
MANIFEST = ROOT / "docs/experiments/F4_4D_4_5A_5_6A_WIRE_MANIFEST.json"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def build(case):
    """Same wire_body and fields; proof by exact reverse transformation."""
    packet = candidate.candidate_packet(case)
    old_binding, old_raw = original.request(case)
    body = json.loads(old_raw)
    # Wire builder sets max_price itself, so remove only that derived field.
    del body["provider"]["max_price"]
    body.update(deepcopy(packet["content"]))
    raw = wire_body(Prepared(None, "structured", json.dumps(body)), adapted.ROUTE)
    restored = json.loads(raw)
    plan.require(restored["messages"][0]["content"].endswith(candidate.SUFFIX),
                 "candidate_wire_suffix")
    restored["messages"][0]["content"] = restored["messages"][0]["content"][:-len(candidate.SUFFIX)]
    plan.require(restored == json.loads(old_raw)
                 and json.dumps(restored, separators=(",", ":"), ensure_ascii=True,
                                allow_nan=False).encode("ascii") == old_raw
                 and old_binding[1] == packet["baseline_packet_sha256"]
                 and sha(raw) != old_binding[2], "candidate_wire_not_comparable")
    return (case, packet["content_sha256"], sha(raw)), raw


def build_manifest():
    packets = PACKETS.read_bytes()
    plan.require(json.loads(packets) == candidate.manifest(), "candidate_packet_manifest_changed")
    cases = []
    for case in candidate.PILOT:
        binding, raw = build(case)
        old, old_raw = original.request(case)
        cases.append(dict(case=case, baseline_packet_sha256=old[1],
                          baseline_wire_sha256=old[2], baseline_wire_bytes=len(old_raw),
                          candidate_packet_sha256=binding[1], candidate_wire_sha256=binding[2],
                          candidate_wire_bytes=len(raw)))
    return dict(version=VERSION, series=SERIES, prompt_version=candidate.VERSION,
                diagnostic_version=candidate.diag.VERSION, contract_version=plan.VERSION,
                bank_version=plan.bank.VERSION, packet_manifest_sha256=sha(packets),
                cases=cases, equal_except_system_suffix=True, **plan.stopped_fields())


def verify_manifest():
    frozen = MANIFEST.read_bytes()
    manifest = build_manifest()
    plan.require(json.loads(frozen) == manifest, "candidate_wire_manifest_changed")
    return manifest, sha(frozen)


def request(case):
    manifest, _ = verify_manifest()
    binding, raw = build(case)
    matches = [r for r in manifest["cases"] if r["case"] == case]
    plan.require(len(matches) == 1 and (case, matches[0]["candidate_packet_sha256"],
                 matches[0]["candidate_wire_sha256"]) == binding, "candidate_wire_binding")
    return binding, raw


def evaluate(case, received):
    projected, _ = parse_completion(received, stage="interpret", mode="structured", route=adapted.ROUTE)
    message = json.loads(projected)
    plan.require(message["tool_calls"] == [] and type(message["content"]) is str,
                 "structured_channel_required")
    return candidate.review_candidate(case, message["content"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--manifest", action="store_true")
    group.add_argument("--version", action="version", version=VERSION)
    parser.parse_args()
    manifest, _ = verify_manifest()
    print(json.dumps(manifest, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
