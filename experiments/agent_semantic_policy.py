"""Fixed Madrid query comparison, experimental and offline only.

Reference matching is exact. Only enumerated linguistic equivalents, ordering
of independent selections and approved search-term subsets are considered.
The ordinary real driver keeps its original exact comparison.
"""
import unicodedata
from backend.agent.contracts import schema, ContractError

VERSION="0.1.1"
PRECISE=("Estadística Continua de Población","ECP","población residente")


def norm(value):
    # No Unicode compatibility folding or fuzzy matching. Only case, accents,
    # whitespace, after the strict schema/context validators have accepted.
    return " ".join("".join(c for c in unicodedata.normalize("NFD",value.casefold())
                            if unicodedata.category(c)!="Mn").split())


def _exact_list(actual, expected):
    return sorted(actual)==sorted(expected)


def _terms(actual, expected, *, precise=()):
    a=[norm(t) for t in actual]
    e={norm(t) for t in expected}
    return (len(a)==len(set(a)) and set(a)<=e and bool(a)==bool(e) and
            (not precise or bool(set(a)&{norm(t) for t in precise})))


def canonical_operation_queries(actual, expected):
    """Only Python-owned reviewed terms leave the process, never model text."""
    if not _terms(actual,expected,precise=PRECISE):
        raise ContractError("fixed_query_policy")
    selected={norm(term) for term in actual}
    return [term for term in expected if norm(term) in selected]


def _alias_single(actual, accepted):
    return len(actual)==1 and norm(actual[0]) in {norm(v) for v in accepted}


def _row_map(rows, keys):
    return {tuple(row[k] for k in keys):row for row in rows}


def differences(stage, actual, expected):
    """Both proposals already schema-valid; returns static field names only."""
    schema(stage)
    failures=[]
    if stage=="interpret":
        if actual["intent"]!=expected["intent"]: failures.append("intent")
        if not _alias_single(actual["indicator"],("Población residente",)): failures.append("indicator")
        if not _alias_single(actual["territory"],("Madrid, Comunidad de","Comunidad de Madrid")): failures.append("territory")
        periods=actual["period"]; target=expected["period"]
        if not (len(periods)==len(target)==1 and periods[0]["kind"]==target[0]["kind"]
                and periods[0]["value"]==target[0]["value"] and norm(periods[0]["scope"])==norm(target[0]["scope"])):
            failures.append("period")
        dims=[norm(v) for v in actual["dimensions"]]
        dims=["total" if v in ("ambos sexos","total ambos sexos","total de sexos") else v for v in dims]
        if sorted(dims)!=sorted(map(norm,expected["dimensions"])): failures.append("dimensions")
        if not _terms(actual["operation_queries"],expected["operation_queries"],
                      precise=PRECISE):
            failures.append("operation_queries")
    elif stage in ("operations","groups"):
        name,keys,terms=("selected_operations",("candidate_ref",),"table_queries") if stage=="operations" else (
                        "selected_groups",("table_ref","group_ref"),"value_queries")
        a,e=_row_map(actual[name],keys),_row_map(expected[name],keys)
        if a.keys()!=e.keys() or len(a)!=len(actual[name]):
            failures.append(name)
        elif any(not _terms(a[k][terms],e[k][terms]) for k in e):
            failures.append(terms)
    elif stage=="tables":
        if not _exact_list([r["table_ref"] for r in actual["selected_tables"]],
                           [r["table_ref"] for r in expected["selected_tables"]]):
            failures.append("selected_tables")
    elif stage=="values":
        def flatten(proposal):
            return sorted((r["table_ref"],sorted((v["group_ref"],v["value_ref"]) for v in r["selected_values"]))
                          for r in proposal["selections"])
        if flatten(actual)!=flatten(expected): failures.append("selections")
    elif stage=="respond":
        for key in ("evidence_refs","calculation_refs","limitations"):
            if not _exact_list(actual[key],expected[key]): failures.append(key)
    return failures
