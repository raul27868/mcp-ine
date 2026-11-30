"""Vistas locales de respuestas MCP. No mutan registros ni consultan la red."""
import json
from dataclasses import dataclass, field

OPERATIONS = "ine_select_operation"
TABLES = "ine_select_multiple_tables"
GROUPS = "ine_select_multiple_table_groups"
VALUES = "ine_select_multiple_values"
DATA = "ine_select_multiple_table_data"
KNOWN = {OPERATIONS, TABLES, GROUPS, VALUES, DATA}
MISSING = "no informado"


def obj(value):
    return value if isinstance(value, dict) else {}


def items(value):
    return value if isinstance(value, list) else []


def show(value):
    if value is None:
        return MISSING
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)[1:-1]
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


def named(value):
    return obj(value).get("Nombre", value)


def decode(value):
    for _ in range(10):
        if not isinstance(value, str):
            break
        try:
            value = json.loads(value)
        except ValueError:
            break
    return value


def payload_of(result):
    channels = []
    structured = result.get("structuredContent")
    if isinstance(structured, dict):
        channels.append(decode(structured.get("result", structured)))
    for block in items(result.get("content")):
        if obj(block).get("type") == "text":
            channels.append(decode(block.get("text")))
    if not channels:
        raise ValueError("Sin canal JSON interpretable")
    canonical = lambda v: json.dumps(v, sort_keys=True, ensure_ascii=False, allow_nan=False)
    if any(canonical(x) != canonical(channels[0]) for x in channels[1:]):
        raise ValueError("Canales divergentes; no se combinan")
    if not isinstance(channels[0], dict):
        raise ValueError("El contenido no es un objeto JSON")
    return channels[0], len(channels)


def walk(value, path="$"):
    if isinstance(value, dict):
        for key, child in value.items():
            location = path + "." + key
            yield location, key, child
            yield from walk(child, location)
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from walk(child, f"{path}[{index}]")


def counts(value):
    return " | ".join(f"{key}={show(item)}" for key, item in value.items()
                      if key.startswith("total_") or key in ("matches", "truncated"))


def context(value, *keys):
    return " | ".join(f"{k}={show(value.get(k))}" for k in keys)


def entity(value):
    return " | ".join(f"{k}={show(value.get(k))}" for k in ("Id", "Codigo", "Nombre")
                      if k in value) or MISSING


@dataclass
class Summary:
    header: list = field(default_factory=list)
    rows: list = field(default_factory=list)


def summarize(entry):
    tool = entry.get("tool")
    view = Summary([f"Resumen parcial: {show(tool)}",
                    f"Estado MCP: {show(entry.get('status'))} | isError={show(entry.get('isError'))}",
                    f"Duración (s): {show(entry.get('duration_seconds'))}"])
    if entry.get("error"):
        view.header.append("Error de comunicación/ejecución: " + show(entry["error"]))
    result = entry.get("result")
    if not isinstance(result, dict):
        view.header.append("Estado funcional: no evaluable; sin respuesta MCP.")
        return view
    if entry.get("isError") is True or result.get("isError") is True:
        view.header.append("Estado funcional: no evaluable; error MCP.")
        return view
    if tool not in KNOWN:
        view.header.append("Estado funcional: no evaluado; herramienta sin resumen específico. Use last full.")
        return view
    try:
        payload, channels = payload_of(result)
        fields = list(walk(payload))
    except (ValueError, TypeError, RecursionError) as exc:
        view.header.append("Estado funcional: no evaluable. " + str(exc) + ". Use last full.")
        return view
    errors = [(p, v) for p, k, v in fields if k == "error" and v]
    truncated = [(p, v) for p, k, v in fields if k == "truncated" and v is True]
    view.header.append(f"Canales equivalentes: {channels} (contados una sola vez)")
    view.header.append("Estado funcional: error detectado (puede haber resultados parciales)." if errors
                       else "Estado funcional: sin error explícito detectado (no valida el dato).")
    for path, error in errors:
        view.header.append(f"ERROR {path}: {show(error)}")
    for path, key, value in fields:
        if key == "required_step" or (key == "next_step" and errors):
            view.header.append(f"{path}: {show(value)}")
    view.header.append("Truncamiento servidor: detectado" if truncated else
                       "Truncamiento servidor: no detectado (no garantiza exhaustividad)")
    for path, _ in truncated:
        view.header.append("AVISO: " + path + "=true")
    if counts(payload):
        view.header.append(counts(payload))
    if tool == OPERATIONS:
        key = "operations"
        for value in items(payload.get(key)):
            view.rows.append(entity(obj(value)))
        view.header.append(f"Operaciones devueltas: {len(view.rows)}")
    elif tool in (TABLES, GROUPS, VALUES):
        key, nested, ids = {
            TABLES: ("results_by_operation", "tables", ("operation_id",)),
            GROUPS: ("results_by_table", "selected_variables", ("table_id",)),
            VALUES: ("results", "selected_values", ("table_id", "group_id")),
        }[tool]
        for group in items(payload.get(key)):
            group = obj(group)
            label = context(group, *ids)
            values = items(group.get(nested))
            view.header.append(f"{label} | devueltos={len(values)} | {counts(group)}")
            for value in values:
                value = obj(value)
                row = f"{label} | {entity(value)}"
                if tool == VALUES:
                    fk, ident = value.get("FK_Variable"), value.get("Id")
                    row += " | filtro=" + (f"{show(fk)}:{show(ident)}"
                                            if fk is not None and ident is not None else MISSING)
                if tool == TABLES:
                    for k in ("FK_Periodicidad", "FK_Publicacion", "Anyo_Periodo_ini", "Anyo_Periodo_fin", "FechaRef_fin", "Ultima_Modificacion"):
                        if k in value:
                            row += f" | {k}={show(value[k])}"
                view.rows.append(row)
    else:
        key = "results"
        series_total = observations_total = 0
        for table in items(payload.get(key)):
            table = obj(table)
            label = context(table, "table_id")
            series = items(table.get("results"))
            nobs = sum(len(items(obj(s).get("Data"))) for s in series)
            series_total += len(series)
            observations_total += nobs
            view.header.append(f"{label} | series={len(series)} | observaciones temporales={nobs}"
                               f" | total_observations literal={show(table.get('total_observations'))}")
            view.header.append(f"{label} | periodo aplicado={show(table.get('applied_period'))}"
                               f" | fuente={show(table.get('source'))}"
                               f" | filtros={show(table.get('applied_filters'))}")
            for item in series:
                item = obj(item)
                identity = (f"{label} | serie={show(item.get('COD'))} | {show(item.get('Nombre'))}"
                            f" | unidad={show(named(item.get('Unidad')))}"
                            f" | escala={show(item.get('Escala'))}"
                            f" | categorías={show(item.get('MetaData'))}")
                observations = items(item.get("Data"))
                if not observations:
                    view.rows.append(identity + " | sin observaciones devueltas")
                for point in observations:
                    point = obj(point)
                    view.rows.append(identity + " | " + context(point, "Fecha", "Anyo", "Valor")
                                     + " | Periodo=" + show(named(point.get("Periodo")))
                                     + " | TipoDato=" + show(named(point.get("TipoDato"))))
        view.header.append(f"Series devueltas: {series_total} | Observaciones temporales: {observations_total}")
    if not isinstance(payload.get(key), list):
        view.header.append(f"AVISO: estructura {key} ausente o inesperada; revisar last full.")
    return view


class Pager:
    def __init__(self, size=20):
        self.size = size
        self.index = 1
        self.view = None

    @property
    def total(self):
        return max(1, (len(self.view.rows) + self.size - 1) // self.size) if self.view else 1

    def load(self, view):
        self.view = view
        self.index = 1
        return self.render()

    def move(self, number):
        if self.view is None:
            return self.render()
        if not 1 <= number <= self.total:
            raise ValueError(f"Página fuera de rango (1–{self.total}).")
        self.index = number
        return self.render()

    def resize(self, size):
        if not 1 <= size <= 100:
            raise ValueError("Tamaño de página entre 1 y 100.")
        self.size = size
        self.index = 1
        return self.render()

    def render(self):
        if self.view is None:
            return "No hay una vista activa. Ejecute una llamada o last."
        start = (self.index - 1) * self.size
        rows = self.view.rows[start:start + self.size]
        return "\n".join(self.view.header + [f"Página local {self.index}/{self.total} | filas "
                          f"{start + 1 if rows else 0}–{start + len(rows)} de {len(self.view.rows)}"]
                         + rows + ["next / prev / page N / page size N | last full: respuesta íntegra"])


def session_view(record, active):
    initialization = obj(record.get("initialization"))
    return {**{k: record.get(k) for k in ("session_id", "explorer_version", "sdk_version",
                                          "official_commit", "started_at_utc", "closed_at_utc")},
            "serverInfo": initialization.get("serverInfo"),
            "protocolVersion": initialization.get("protocolVersion"),
            "state": "abierta" if active else ("cerrada" if record.get("closed_at_utc") else "no abierta")}
