# F4.3A — Esquemas y recepción de propuestas (0.1.0, offline)

El responsable autoriza F4.3 offline al aceptar el cierre F4.2. Se propone dividir: A esquemas estrictos y recepción segura; B resolución de referencias de contexto por consulta, tabla y grupo, construcción determinista de filtros; C ensayo offline de secuencia y tool calling con herramientas ficticias, errores y abstención. No se adelanta F4.4 ni se prueba proveedor real.

## Contratos A
Implementa seis contratos del diseño F3.9.3 en backend/agent/contracts.py. Cada etapa se elige desde Python, nunca por la propuesta. Exporta JSON Schema (subset implementado localmente, sin afirmar compatibilidad con proveedores) y definición de una función de propuesta por etapa. Validación local indispensable incluso cuando se solicite salida estricta al futuro proveedor.

| Etapa | Propuesta |
|---|---|
| interpret | intención query/clarify/abstain; indicadores, territorios, periodos con alcance, dimensiones, términos y motivo |
| operations | referencias op_* con justificación y términos de tabla |
| tables | referencias table_* y justificación |
| groups | tabla, referencia group_* y términos de valores con motivo |
| values | tabla y pares group_ref/value_ref con motivo |
| respond | referencias evidence_* y calc_*, explicación y limitaciones |

Decisiones de diseño: listas de indicadores/territorios/periodos para permitir propuestas mixtas; periodo marcado date/date_range/quarter/year/latest/unspecified, fecha calendario y rango ordenado, trimestre YYYY-Qn, latest/unspecified sin valor. No se infiere que un trimestre sea una fecha ni se resuelve periodo efectivo. Aclaración/abstención no pueden incluir búsquedas. El contrato de respuesta requiere referencias, pero no valida evidencias ni renderiza texto. Las cifras no pueden llegar a una respuesta verificable hasta que Python las inserte desde evidencia; esta guarda sustantiva queda pendiente. Sintaxis de referencias provisional con prefijo y 3–8 dígitos; su forma no demuestra pertenencia.

Se rechaza JSON ambiguo, claves duplicadas, constantes no finitas, números (todos los campos de los contratos A son texto, listas u objetos), profundidad excesiva, texto de control/formato/surrogates, espacios extremos, campos extra, tipos incorrectos, límites y duplicidades. Límite 32 KiB UTF-8 por documento; no equivale a tokens. Límites provisionales de listas: hasta 15 términos, 10 operaciones, 20 tablas/grupos/valores por tabla y referencias de evidencia/cálculo por lista. Los límites de lotes MCP efectivos se comprobarán en B/C; no equivalen a estos límites de propuesta.

Recepción de mensaje **proyectado** (no respuesta HTTP del proveedor): solo rol assistant, content y tool_calls. Modalidad structured: content JSON y lista de herramientas vacía; modalidad tool: content nulo/vacío y exactamente una llamada a función propose_<stage> con argumentos JSON. Rechaza función desconocida, etapa equivocada, múltiples llamadas, ambos canales, URL u otros campos. Estas funciones representan propuestas, no herramientas MCP ejecutables. Texto de instrucciones malicioso que cumple tipo/longitud se conserva únicamente como dato no confiable; no se ejecuta. No hay acceso a secretos, shell, red, base de presupuesto ni MCP en esta entrega.

## Pruebas y uso
```bash
python3 -m unittest discover -s tests -q
python3 -m experiments.agent_contracts --version
python3 -m experiments.agent_contracts --demo
python3 -m experiments.agent_contracts --schema interpret
python3 -m backend.security.cli status
```
314/314 pruebas offline ejecutadas (272 anteriores + 42 nuevas). Demo: 12 propuestas ficticias aceptadas sintácticamente (6 etapas x 2 canales), 6 rechazadas, references_authorized=false, network_calls=0, mcp_calls=0, ledger_used=false. Datos ficticios, no resultados del INE. Ledger real debe seguir con 960 nano-USD gastados, 0 reservado y stopped=true; el último comando solo consulta SQLite existente.

## Pendiente
Validar entrega en VPS y aceptación A. En B comprobar pertenencia contextual real y construir filtros del mismo objeto recuperado (no group_id ni ID inventado); en C ensayar secuencia y errores. La validación A sola no garantiza exactitud semántica, consulta válida, referencias, seguridad de una futura integración ni calidad de modelo. Sin llamadas de pago ni reales MCP en A.
