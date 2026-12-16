"""Experimental D.3.4 stage-specific instructions; no data or I/O."""
from backend.agent.contracts import STAGES, ContractError

VERSION = "0.1.0"
PROFILE = "semantic-v1"
RULES = {
    "interpret": (
        "Interpreta la pregunta, todavía no hay candidatas: candidates vacío es normal. "
        "Si intent=query, indicator, territory, period y operation_queries deben ser listas NO vacías. "
        "indicator: magnitud solicitada; territory: territorio exacto, no lo amplíes; period: objetos "
        "{kind,value,scope}, fecha exacta con kind=date y value=AAAA-MM-DD; scope identifica la magnitud a la que aplica. "
        "dimensions: categorías pedidas o totales implícitos inequívocos; para población total sin desglose, todas las edades y ambos sexos. No inventes desgloses. "
        "operation_queries: términos de búsqueda estadística breves y pertinentes, no IDs ni una lista vacía. "
        "Si falta un dato esencial, clarify; si no es abordable, abstain; en ambos operation_queries=[] y reason explica. "
        "Antes de responder verifica los cuatro campos de query y el significado de la fecha."
    ),
    "operations": (
        "Elige solo candidate_ref de candidates de tipo operations. Para cada operación seleccionada, "
        "table_queries debe ser una lista NO vacía de términos pertinentes al indicador y territorio. "
        "No inventes códigos oficiales ni referencias."
    ),
    "tables": (
        "Selecciona table_ref de candidates de tipo tables compatibles con la interpretación, "
        "cubriendo cada operación seleccionada. No uses referencias de otro padre."
    ),
    "groups": (
        "Selecciona cada grupo cargado exactamente una vez con su table_ref y group_ref. "
        "value_queries contiene términos para encontrar las categorías requeridas, o [] si no hace "
        "falta acotar la búsqueda. Conserva todas las dimensiones y la relación padre."
    ),
    "values": (
        "Para cada tabla seleccionada, elige value_ref reales de candidates bajo su group_ref correcto; "
        "cubre todos los grupos requeridos y no inventes filtros ni IDs. No elijas categorías incompatibles."
    ),
    "respond": (
        "Selecciona evidence_refs y calculation_refs existentes; incluye la evidencia de todas las tablas "
        "seleccionadas y de cada cálculo. Nunca ambos vacíos. Declara limitaciones reales, no inventes cifras. "
        "Python renderiza la respuesta, no publiques un resultado supuesto."
    ),
}


def instructions(stage, base):
    if stage not in STAGES:
        raise ContractError("unknown_stage")
    return base + " ETAPA: " + stage + ". " + RULES[stage]
