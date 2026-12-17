"""F4.4B: one fixed INE population query, Python proposals, no LLM or ledger."""
import argparse
import asyncio
from datetime import datetime, timedelta
import json
from pathlib import Path
import math
import sys

from backend.agent.context import QueryContext
from backend.agent.contracts import ContractError
from backend.security.limits import MAX_QUERY_SECONDS
from experiments import mcp_explorer
from experiments.agent_contracts import envelope
from experiments.agent_mcp_inventory import REQUIRED, summarize
from experiments.response_diagnostics import OPERATIONS, TABLES, GROUPS, VALUES, DATA, diagnose, payload_of

VERSION = "0.1.2"
COMMIT = "36cba9cd601a14de1853b8f3fa6a58d87f646609"
SDK = "2.3.0"
OP_NAME = "Estadística Continua de Población"
TABLE_NAME = "Población residente por fecha, sexo y edad"
TERRITORY = "Madrid, Comunidad de"
PERIOD = "2025-01-01"
DATE = "20250101:20250101"
OPERATION_TERMS = (OP_NAME,"ECP","población residente","población","residentes","demografía","cifras de población")
TABLE_TERMS = ("población residente","comunidades autónomas","población por comunidad autónoma")
QUESTION = "¿Cuál era la población residente en la Comunidad de Madrid el 1 de enero de 2025?"
GROUP_CHOICES = {
    "Edad simple": ("Todas las edades", ["total", "todas las edades"]),
    "Comunidades y ciudades autónomas": (TERRITORY, ["Madrid"]),
    "Sexo": ("Total", None),
}
# Reviewed on VPS inventory F4.4A. Pin both schemas; no raw export in Git.
DIGESTS = (
    ("be8bd6757c73dcbf2af81685349854655e78ba59f8bf4a20f2e8da8be9caf420", "6c22a8bf35e1bea8f0c3e770a96f6c5027ed259f64a90c5872b26166802ddcb0"),
    ("4269de854c620464ac5c9d2a7ef42934416370b868be8b3ec072dd803ee636d5", "68739325f8f251f505c24533a969474280532c6a84b9e5098c02a2226c906380"),
    ("d441a75bf6a58d898daa060697d2501c9ef79d4f948ae9d48dca8048c49a951e", "ac1997cd710f4adf8734503ca6f6eba98686815084666c96d1342967e01e878b"),
    ("9701a603435a16b0efa340068f944e345c0e46e2be507f6e0147ce9aa1d7b624", "94254b27dfa9d142299fcb9e1cf29ff455d632f67b81fce1b640423283a1e390"),
    ("5817d03bb7e1bdfe87a1d8b74b6499ba1a1007f48e011c61b323076ab981b905", "b52653701c4e1526d716a4f254317cbea4ff3f024a17c54253821f662149bbf4"),
)


class Stop(ValueError):
    pass


def require(condition, reason):
    if not condition:
        raise Stop(reason)


def one(items):
    require(type(items) is list and len(items) == 1, "ambiguous_or_missing")
    return items[0]


def verify_inventory(record, tools):
    require(record["official_commit"] == COMMIT and record["sdk_version"] == SDK, "version_changed")
    entries = summarize(tools)
    require(len(tools) == len(REQUIRED) and [(x["input_sha256"], x["output_sha256"]) for x in entries] == list(DIGESTS),
            "schema_changed")


def project(records, stage, parent=None):
    require(type(records) is list and 1 <= len(records) <= 500, "projection_count")
    fields = ("Id", "Nombre", "FK_Variable") if stage == "values" else ("Id", "Nombre")
    return [{"parent_ref": parent, "trace_ref": "mcp-" + stage,
             "record": {k: item[k] for k in fields}} for item in records]


def select(records, name, **criteria):
    return one([x for x in records if x.get("Nombre") == name and all(x.get(k) == v for k, v in criteria.items())])


def accept(ctx, stage, proposal):
    require(ctx.stage == stage, "stage_mismatch")
    ctx.accept(ctx.scope(), json.dumps(envelope(stage, proposal, "structured")), mode="structured")


def validate_data(payload, operation, table, filters, selected):
    group = one(payload["results"])
    require(group["table_id"] == table["source_id"], "wrong_table")
    expected = set(filters)
    def matching_filters(value):
        return type(value) is list and len(value) == len(expected) and set(value) == expected
    source = group["source"]
    url = "https://www.ine.es/jaxiT3/Tabla.htm?t=" + table["source_id"]
    require(source["operation"] == {"id": operation["source_id"], "name": OP_NAME}
            and source["table"] == {"id": table["source_id"], "name": TABLE_NAME, "url": url}, "wrong_source")
    require(matching_filters(group["applied_filters"]) and matching_filters(source["applied_filters"]), "wrong_filters")
    require(group["applied_period"] == source["period"] == "date=" + DATE, "wrong_period")
    series = one(group["results"])
    require(series["Unidad"]["Nombre"] == "Personas" and series["Escala"]["Factor"] == "1E0", "wrong_unit_or_scale")
    metadata = series["MetaData"]
    require(type(metadata) is list and len(metadata) == 5, "unexpected_metadata")
    pairs = {}
    extras = []
    for item in metadata:
        pair = str(item["Variable"]["Id"]) + ":" + str(item["Id"])
        require(pair not in pairs, "duplicate_metadata")
        pairs[pair] = item["Nombre"]
        if pair not in expected:
            extras.append((item["Variable"]["Nombre"], item["Nombre"]))
    require(all(pairs.get(pair) == name for pair, name in selected.items())
            and set(extras) == {("Conceptos demógraficos", "Población"), ("Tipo de dato", "Número")}, "wrong_categories")
    obs = one(series["Data"])
    date = datetime.fromisoformat(obs["Fecha"])
    require(date.date().isoformat() == PERIOD and date.hour == date.minute == date.second == date.microsecond == 0
            and date.utcoffset() == timedelta(hours=1) and obs["Anyo"] == 2025
            and obs["Periodo"] == {"Codigo": "I", "Nombre": "1 de enero de"}, "wrong_date")
    require(obs["TipoDato"] == {"Nombre": "Definitivo", "Codigo": "D"}, "wrong_quality")
    value = obs["Valor"]
    require(type(value) in (int, float) and math.isfinite(value) and 0 <= value <= 10**12 and int(value) == value, "wrong_value")
    return {"territory": TERRITORY, "period": PERIOD, "value": int(value), "unit": "Personas",
            "scale": "1E0", "quality": "Definitivo", "operation_id": operation["source_id"],
            "table_id": table["source_id"], "source": url, "filters": filters}


async def flow(call, report, *, proposal_handler=None):
    """Call only via a trusted dispatcher. Fixed question; no LLM-generated text."""
    ctx = QueryContext("python-owner", "population-madrid")
    async def get(tool, params):
        require(tool == REQUIRED[len(report["trace"])], "unexpected_sequence")
        before_mcp = getattr(proposal_handler, "before_mcp", None)
        if before_mcp is not None:
            before_mcp(tool)
        entry = await call(tool, {"params": params})
        classification = diagnose(entry)["classification"]
        report["trace"].append({"tool": tool, "classification": classification})
        require(classification == "SUCCESS", classification)
        return payload_of(entry["result"])[0]
    def propose(stage, proposal):
        if proposal_handler is None:
            accept(ctx,stage,proposal)
        else:
            require(ctx.stage==stage,"stage_mismatch")
            proposal_handler(ctx,stage,"structured",json.dumps(envelope(stage,proposal,"structured")))
    try:
        operation_terms=list(OPERATION_TERMS)
        propose("interpret", {"intent":"query", "indicator":["Población residente"], "territory":[TERRITORY],
               "period":[{"kind":"date", "value":PERIOD, "scope":"Población residente"}],
               "dimensions":["Todas las edades","Total"], "operation_queries":operation_terms,
               "reason":"Consulta fija"})
        queries=ctx.accepted_proposal("interpret")["operation_queries"]
        canonical=getattr(proposal_handler,"canonical_operation_queries",None)
        if canonical is not None:
            queries=canonical(queries,operation_terms)
            require(type(queries) is list and bool(queries) and all(type(q) is str and q in operation_terms for q in queries)
                    and len(queries)==len(set(queries)),"noncanonical_operation_queries")
        payload = await get(OPERATIONS, {"queries":queries})
        require(payload["truncated"] is False and payload["matches"] == len(payload["operations"]), "incomplete_operations")
        candidate = select(payload["operations"], OP_NAME, Codigo="ECP")
        op = one(ctx.load_operations(project([candidate],"operations"),complete=True))
        terms = list(TABLE_TERMS)
        propose("operations",{"selected_operations":[{"candidate_ref":op["ref"],"reason":"Nombre y código exactos","table_queries":terms}]})
        operation = one(ctx.selected_sources("operations"))
        payload = await get(TABLES, {"operations":[{"operation_id":operation["source_id"],"queries":terms}],"top_n":100,"det":0})
        group = one(payload["results_by_operation"])
        require(group["operation_id"] == operation["source_id"], "wrong_operation")
        require(group["truncated"] is False and group["matches"] == len(group["tables"]), "incomplete_tables")
        candidate = select(group["tables"], TABLE_NAME, Codigo="CCAA_SDET")
        tab = one(ctx.load_tables(project([candidate],"tables",op["ref"]),complete=True))
        propose("tables",{"selected_tables":[{"table_ref":tab["ref"],"reason":"Código territorial exacto"}]})
        table = one(ctx.selected_sources("tables"))
        payload = await get(GROUPS, {"requests":[{"table_id":table["source_id"]}]})
        group = one(payload["results_by_table"])
        require(group["table_id"] == table["source_id"], "wrong_table")
        require(group["truncated"] is False and group["total_variables"] == len(group["selected_variables"]), "incomplete_groups")
        groups = ctx.load_groups(project(group["selected_variables"],"groups",tab["ref"]),complete=True)
        require(len(groups) == 3 and {x["label"] for x in groups} == set(GROUP_CHOICES), "unexpected_groups")
        by_ref = {x["ref"]: x["label"] for x in groups}
        propose("groups",{"selected_groups":[{"table_ref":tab["ref"],"group_ref":x["ref"],
                "value_queries":GROUP_CHOICES[x["label"]][1] or [],"reason":"Dimensión requerida"} for x in groups]})
        selected_groups = ctx.selected_sources("groups")
        requests = []
        for g in selected_groups:
            req = {"table_id":table["source_id"],"group_id":g["source_id"]}
            queries = GROUP_CHOICES[by_ref[g["ref"]]][1]
            if queries is not None:
                req["queries"] = queries
            requests.append(req)
        payload = await get(VALUES, {"requests":requests,"det":0})
        require(type(payload["results"]) is list and len(payload["results"]) == len(groups), "value_coverage")
        rows, choices, expected_labels = [], [], {}
        for g in selected_groups:
            result = one([x for x in payload["results"] if x.get("table_id") == table["source_id"] and x.get("group_id") == g["source_id"]])
            require(result["truncated"] is False, "incomplete_values")
            choice = select(result["selected_values"], GROUP_CHOICES[by_ref[g["ref"]]][0])
            rows.extend(project([choice],"values",g["ref"]))
            expected_labels[str(choice["FK_Variable"])+":"+str(choice["Id"])] = choice["Nombre"]
        for item in ctx.load_values(rows,complete=True):
            choices.append({"group_ref":item["parent_ref"],"value_ref":item["ref"]})
        propose("values",{"selections":[{"table_ref":tab["ref"],"selected_values":choices,"reason":"Una categoría por dimensión"}]})
        plan = one(ctx.filter_plan()["tables"])
        filters = plan["tv"]
        require(len(filters) == 3 and set(filters) == set(expected_labels), "filter_plan")
        payload = await get(DATA, {"requests":[{"table_id":table["source_id"],"tv":filters,"date":DATE}],"det":2,"tip":"AM"})
        evidence = validate_data(payload, operation, table, filters, expected_labels)
        refs = ctx.load_evidence([{"table_ref":tab["ref"],"trace_ref":"mcp-data","label":"Población residente validada"}],validated=True)
        ctx.load_calculations([],validated=True)
        propose("respond",{"evidence_refs":[one(refs)["ref"]],"calculation_refs":[],"explanation":"Dato validado","limitations":[]})
        report.update(status="answered",reason=None,evidence=evidence,response=f"Comunidad de Madrid, {PERIOD}: {evidence['value']} personas. Fuente: {evidence['source']}.")
    except (Stop, ContractError, KeyError, TypeError, ValueError, IndexError, OverflowError) as exc:
        report["reason"] = exc.code if isinstance(exc, ContractError) else str(exc) if isinstance(exc, Stop) else "invalid_response"
    finally:
        ctx.close()
        report["context_closed"] = True


class PopulationExplorer(mcp_explorer.Explorer):
    async def console(self, reader=None):
        try:
            verify_inventory(self.record, await self.list_all("tools"))
        except (Stop, ValueError, TypeError, KeyError) as exc:
            self.report["reason"] = str(exc) if isinstance(exc, Stop) else "invalid_inventory"
            return
        self.report["schema_pins_matched"] = True
        async def call(tool, arguments):
            self.report["mcp_call_attempts"] += 1
            try:
                await self.operation("tools/call", {"name":tool,"arguments":arguments},
                                     lambda: self.session.call_tool(tool, arguments=arguments))
            except Exception:
                pass  # operation recorded status; the flow fails closed based on it
            return self.record["operations"][-1]
        await flow(call, self.report, proposal_handler=getattr(self,"proposal_handler",None))


def new_report():
    return {"version":VERSION,"mode":"real-mcp-python-only","question":QUESTION,"status":"abstain","reason":None,
            "trace":[],"response":None,"evidence":None,"mcp_call_attempts":0,"real_llm_calls":0,"ledger_used":False,
            "schema_pins_matched":False,"context_closed":False,"session_closed":False}


async def execute(args, sdk=None, *, proposal_handler=None, query_timeout=MAX_QUERY_SECONDS):
    explorer = PopulationExplorer(args.timeout,args.results_dir,output=lambda _:None)
    explorer.proposal_handler = proposal_handler
    report = explorer.report = new_report()
    try:
        async with asyncio.timeout(query_timeout):
            await mcp_explorer.run(args, explorer=explorer, sdk=sdk, reader=False)
    except Exception as exc:
        report.update(status="abstain",response=None,evidence=None,reason=str(exc) if isinstance(exc,Stop) else type(exc).__name__)
        # Do not claim a clean close if transport/context exit raised.
        return report
    report["session_closed"] = True
    try:
        report["snapshot"] = str(explorer.save())
    except (OSError, ValueError):
        report.update(status="abstain",response=None,evidence=None,reason="snapshot_failed")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version",action="version",version=VERSION)
    parser.add_argument("--execute",action="store_true",required=True)
    parser.set_defaults(uv=Path("/opt/mcp-ine/bin/uv"),mcp_dir=Path("/opt/mcp-ine/ine-mcp"),
                        results_dir=Path("/opt/mcp-ine/private/f4-4b"),timeout=30)
    args = parser.parse_args()
    result = asyncio.run(execute(args))
    print(json.dumps(result,indent=2,ensure_ascii=True))
    return 0 if result["status"]=="answered" else 1


if __name__ == "__main__":
    sys.exit(main())
