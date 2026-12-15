"""F4.3B: query-local references, provenance and deterministic filter plans.

Only trusted Python adapters may register projections from retrieved results.
This module is offline: no tool dispatcher, response renderer, or ledger.
"""
from copy import deepcopy
from dataclasses import dataclass
from itertools import count
from threading import Lock
from uuid import uuid4
import re
import unicodedata

from backend.agent.contracts import ContractError, receive

VERSION = "0.1.1"
MAX_CANDIDATES = 500
_PREFIX = {"operations":"op", "tables":"table", "groups":"group", "values":"value",
           "evidence":"evidence", "calculations":"calc"}
_PARENT = {"operations":None, "tables":"operations", "groups":"tables", "values":"groups"}
_counter = count(1)
_counter_lock = Lock()

class ContextError(ContractError):
    pass

def _new_ref(kind):
    # Unique across active contexts and discarded projections in this process.
    with _counter_lock:
        n = next(_counter)
    if n > 99_999_999:
        raise ContextError("reference_capacity")
    return f"{_PREFIX[kind]}_{n:08d}"

def _token(value):
    if type(value) is not str or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,128}", value):
        raise ContextError("invalid_context_token")
    return value

def _label(value):
    if (type(value) is not str or not 1 <= len(value) <= 500 or value != value.strip()
            or any(unicodedata.category(c) in ("Cc","Cf","Cs") for c in value)):
        raise ContextError("invalid_candidate_label")
    return value

def _id(value):
    if type(value) is int and 0 < value <= 999_999_999_999:
        return str(value)
    if type(value) is str and re.fullmatch(r"[1-9][0-9]{0,11}", value):
        return value
    raise ContextError("invalid_source_id")

@dataclass(frozen=True)
class Scope:
    owner: str
    query: str
    nonce: str
    revision: int
    stage: str

@dataclass(frozen=True)
class Candidate:
    ref: str
    kind: str
    parent_ref: str | None
    trace_ref: str
    label: str
    source_id: str | None = None
    fk_variable: str | None = None
    operands: tuple = ()

class QueryContext:
    """One serial Python-owned context. No persistence or cross-worker reuse."""
    def __init__(self, owner, query):
        self._owner = _token(owner)
        self._query = _token(query)
        self._nonce = uuid4().hex
        self._revision = 0
        self._stage = "interpret"
        self._records = {}
        self._selected = {}
        self._proposals = {}
        self._plan = None

    @property
    def stage(self):
        return self._stage

    def _advance(self, stage):
        self._revision += 1
        self._stage = stage

    def scope(self):
        if self._stage not in ("interpret","operations","tables","groups","values","respond"):
            raise ContextError("stage_not_ready")
        return Scope(self._owner, self._query, self._nonce, self._revision, self._stage)

    def _resolve(self, ref, kind, parent=None, *, selected=False):
        if type(ref) is not str:
            raise ContextError("unknown_or_foreign_reference")
        item = self._records.get(ref)
        if item is None or item.kind != kind:
            raise ContextError("unknown_or_foreign_reference")
        if parent is not None and item.parent_ref != parent:
            raise ContextError("wrong_parent")
        if selected and ref not in self._selected.get(kind, ()):
            raise ContextError("reference_not_selected")
        return item

    def _require_stage(self, stage):
        if self._stage != stage:
            raise ContextError("stage_not_ready")

    def _load(self, kind, rows, *, complete):
        self._require_stage("load_" + kind)
        if complete is not True:
            raise ContextError("incomplete_catalog")
        if type(rows) is not list or not 1 <= len(rows) <= MAX_CANDIDATES:
            raise ContextError("candidate_count")
        parent_kind = _PARENT[kind]
        candidates, seen, covered = [], set(), set()
        for row in rows:
            if type(row) is not dict or set(row) != {"parent_ref","trace_ref","record"}:
                raise ContextError("candidate_shape")
            parent = row["parent_ref"]
            if parent_kind:
                self._resolve(parent,parent_kind,selected=True)
                covered.add(parent)
            elif parent is not None:
                raise ContextError("wrong_parent")
            trace = _token(row["trace_ref"])
            record = row["record"]
            # Exact normalized projection. FK and Id must be from this same record.
            fields = {"Id","Nombre","FK_Variable"} if kind == "values" else {"Id","Nombre"}
            if type(record) is not dict or set(record) != fields:
                raise ContextError("source_projection_shape")
            ident = _id(record["Id"])
            fk = _id(record["FK_Variable"]) if kind == "values" else None
            label = _label(record["Nombre"])
            # Operation and table IDs unique in this projection; group IDs only
            # within table, and value key includes variable even in mixed groups.
            key = (parent if kind in ("groups","values") else None, fk, ident)
            if key in seen:
                raise ContextError("duplicate_source")
            seen.add(key)
            candidates.append(Candidate(_new_ref(kind),kind,parent,trace,label,ident,fk))
        if parent_kind and covered != set(self._selected[parent_kind]):
            raise ContextError("parent_coverage_missing")
        self._records.update({item.ref:item for item in candidates})
        self._advance(kind)
        return [{"ref":x.ref,"parent_ref":x.parent_ref,"label":x.label} for x in candidates]

    def load_operations(self, rows, *, complete):
        return self._load("operations",rows,complete=complete)

    def load_tables(self, rows, *, complete):
        return self._load("tables",rows,complete=complete)

    def load_groups(self, rows, *, complete):
        return self._load("groups",rows,complete=complete)

    def load_values(self, rows, *, complete):
        return self._load("values",rows,complete=complete)

    def _refs(self, proposal, kind):
        if kind == "operations":
            refs = [row["candidate_ref"] for row in proposal["selected_operations"]]
        elif kind == "tables":
            refs = [row["table_ref"] for row in proposal["selected_tables"]]
        else:
            raise ContextError("stage_not_ready")
        for ref in refs:
            item = self._resolve(ref,kind)
            if kind == "tables":
                self._resolve(item.parent_ref,"operations",selected=True)
        if kind == "tables" and {self._records[r].parent_ref for r in refs} != set(self._selected["operations"]):
            raise ContextError("operation_coverage_missing")
        return refs

    def _group_refs(self, proposal):
        refs=[]
        for row in proposal["selected_groups"]:
            table = self._resolve(row["table_ref"],"tables",selected=True)
            group = self._resolve(row["group_ref"],"groups",table.ref)
            refs.append(group.ref)
        # This conservative offline policy requires explicit selection of
        # every loaded group; semantic decisions on optional dimensions later.
        if set(refs) != {x.ref for x in self._records.values() if x.kind == "groups"}:
            raise ContextError("group_coverage_missing")
        return refs

    def _filter_plan(self, proposal):
        if {row["table_ref"] for row in proposal["selections"]} != set(self._selected["tables"]):
            raise ContextError("table_coverage_missing")
        plan=[]
        for row in proposal["selections"]:
            table = self._resolve(row["table_ref"],"tables",selected=True)
            required={g for g in self._selected["groups"] if self._records[g].parent_ref == table.ref}
            covered, pairs, details = set(),set(),[]
            for choice in row["selected_values"]:
                group = self._resolve(choice["group_ref"],"groups",table.ref,selected=True)
                value = self._resolve(choice["value_ref"],"values",group.ref)
                pair = f"{value.fk_variable}:{value.source_id}"
                if pair in pairs:
                    raise ContextError("duplicate_filter")
                pairs.add(pair)
                covered.add(group.ref)
                details.append({"group_ref":group.ref,"value_ref":value.ref,"trace_ref":value.trace_ref,
                                "FK_Variable":value.fk_variable,"Id":value.source_id,"tv":pair})
            if required != covered:
                raise ContextError("group_coverage_missing")
            plan.append({"table_ref":table.ref,"table_id":table.source_id,
                         "operation_ref":table.parent_ref,"tv":[x["tv"] for x in details],
                         "filters":details})
        return plan

    def accept(self, scope, raw_message, *, mode):
        """Validate both grammar and current Python-issued scope; no dispatch."""
        if type(scope) is not Scope or scope != self.scope():
            raise ContextError("stale_or_foreign_scope")
        stage = self._stage
        proposal = receive(stage,raw_message,mode=mode)
        refs = None
        plan = None
        if stage == "interpret":
            next_stage = "load_operations" if proposal["intent"] == "query" else proposal["intent"]
        elif stage == "operations":
            refs = self._refs(proposal,stage)
            next_stage = "load_tables"
        elif stage == "tables":
            refs = self._refs(proposal,stage)
            next_stage = "load_groups"
        elif stage == "groups":
            refs = self._group_refs(proposal)
            next_stage = "load_values"
        elif stage == "values":
            plan = self._filter_plan(proposal)
            next_stage = "filter_plan"
        elif stage == "respond":
            evidence = set(proposal["evidence_refs"])
            for ref in evidence:
                self._resolve(ref,"evidence")
            for ref in proposal["calculation_refs"]:
                calc = self._resolve(ref,"calculations")
                if not set(calc.operands) <= evidence:
                    raise ContextError("calculation_evidence_missing")
            if {self._records[r].parent_ref for r in evidence} != set(self._selected["tables"]):
                raise ContextError("evidence_coverage_missing")
            next_stage = "response_proposal"
        else:
            raise ContextError("stage_not_ready")
        # No partial mutation on rejected proposal.
        self._proposals[stage] = deepcopy(proposal)
        if refs is not None:
            self._selected[stage] = tuple(refs)
        if plan is not None:
            self._plan = plan
        self._advance(next_stage)
        return {"stage":stage,"next_stage":next_stage,"proposal_validated":True,
                "references_checked":stage != "interpret","mcp_dispatch_allowed":False}

    def accepted_proposal(self, stage):
        """Python-only copy of an already accepted proposal."""
        if type(stage) is not str or stage not in self._proposals:
            raise ContextError("proposal_unavailable")
        return deepcopy(self._proposals[stage])

    def proposal_view(self):
        """Bounded-by-caller, data-only view for this scope; never raw IDs or traces."""
        stage = self.scope().stage
        kinds = ("evidence", "calculations") if stage == "respond" else (stage,)
        def view(item):
            value = {"ref": item.ref, "kind": item.kind, "parent_ref": item.parent_ref,
                     "label": item.label}
            if item.kind == "calculations":
                value["evidence_refs"] = list(item.operands)
            return value
        selected = [view(self._records[ref]) for refs in self._selected.values() for ref in refs]
        candidates = [view(x) for x in self._records.values() if x.kind in kinds]
        intent = self._proposals.get("interpret")
        interpretation = None if intent is None else {k: deepcopy(intent[k]) for k in
            ("indicator", "territory", "period", "dimensions")}
        return {"stage": stage, "selected": selected, "candidates": candidates,
                "interpretation": interpretation}

    def selected_sources(self, kind):
        """Python-only projection of selected IDs from the local registry."""
        if type(kind) is not str or kind not in self._selected:
            raise ContextError("selection_unavailable")
        return [{"ref":x.ref,"parent_ref":x.parent_ref,"source_id":x.source_id,
                 "trace_ref":x.trace_ref} for x in
                (self._records[r] for r in self._selected[kind])]

    def filter_plan(self):
        if self._stage not in ("filter_plan","load_calculations","respond","response_proposal") or self._plan is None:
            raise ContextError("filter_plan_unavailable")
        return {"tables":deepcopy(self._plan),"mcp_dispatch_allowed":False,
                "period_and_statistical_validation_pending":True}

    def load_evidence(self, rows, *, validated):
        """Fixture-only trusted admission after an externally validated data step.

        Does not itself validate statistical evidence, values, units or sources.
        """
        self._require_stage("filter_plan")
        if validated is not True or type(rows) is not list or not 1 <= len(rows) <= MAX_CANDIDATES:
            raise ContextError("evidence_not_validated")
        candidates=[]
        seen=set()
        for row in rows:
            if type(row) is not dict or set(row) != {"table_ref","trace_ref","label"}:
                raise ContextError("evidence_shape")
            table = self._resolve(row["table_ref"],"tables",selected=True)
            trace, label = _token(row["trace_ref"]), _label(row["label"])
            if (table.ref,trace) in seen:
                raise ContextError("duplicate_source")
            seen.add((table.ref,trace))
            candidates.append(Candidate(_new_ref("evidence"),"evidence",table.ref,trace,label))
        if {x.parent_ref for x in candidates} != set(self._selected["tables"]):
            raise ContextError("evidence_coverage_missing")
        self._records.update({x.ref:x for x in candidates})
        self._advance("load_calculations")
        return [{"ref":x.ref,"parent_ref":x.parent_ref,"label":x.label} for x in candidates]

    def load_calculations(self, rows, *, validated):
        self._require_stage("load_calculations")
        if validated is not True or type(rows) is not list or len(rows) > 20:
            raise ContextError("calculation_not_validated")
        candidates=[]
        seen=set()
        for row in rows:
            if type(row) is not dict or set(row) != {"evidence_refs","trace_ref","label"}:
                raise ContextError("calculation_shape")
            refs = row["evidence_refs"]
            if type(refs) is not list or not 1 <= len(refs) <= 20:
                raise ContextError("calculation_shape")
            for ref in refs:
                self._resolve(ref,"evidence")
            if len(set(refs)) != len(refs):
                raise ContextError("duplicate_reference")
            trace,label = _token(row["trace_ref"]),_label(row["label"])
            if trace in seen:
                raise ContextError("duplicate_source")
            seen.add(trace)
            candidates.append(Candidate(_new_ref("calculations"),"calculations",None,trace,label,
                                        operands=tuple(refs)))
        self._records.update({x.ref:x for x in candidates})
        self._advance("respond")
        return [{"ref":x.ref,"label":x.label} for x in candidates]

    def close(self):
        self._records.clear()
        self._selected.clear()
        self._proposals.clear()
        self._plan = None
        self._advance("closed")
