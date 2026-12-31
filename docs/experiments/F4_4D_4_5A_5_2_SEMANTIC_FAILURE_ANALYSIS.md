# F4.4D.4.5A.5.2 — Análisis de los fallos del contrato semántico

Fecha: 2026-12-31. Autorizado por el responsable. Referencia: [baseline A.5.1](F4_4D_4_5A_5_1_SEMANTIC_PILOT_BASELINE.md), commit `4653030dee77fd1150de09febda2edaa16e0b571`. Contrato, plan y runner 0.1.0; banco 1.0.0. Análisis y reproducciones sintéticas **sin modificar el prompt, esquema, validadores, oráculo, runner, ledger ni permisos**. No se conservan las propuestas reales rechazadas; los ejemplos son contrafactuales, no reconstrucciones.

## Localización del fallo

Ruta efectiva del piloto: `experiments/agent_semantic_runner.py` → `experiments/agent_real_evaluation_plan.py:review_proposal` → `backend/agent/statistical_profiles.py:interpret` (el contrato de las etapas históricas no es el usado aquí).

1. `parse_json` y `_check` comprueban sintaxis, claves, tipos, enumeraciones, longitudes y unicidad según statistical_intent_v1. El schema enviado al proveedor no expresa todas las invariantes condicionales.
2. `interpret` aplica restricciones cruzadas y del perfil. `ContractError` produce código fijo y `contract_valid=false`; no se compara con el oráculo ni se libera plan.
3. Solo si supera el contrato, `plan_matches` compara con expectativas. Una propuesta válida pero no concordante devuelve `semantic_mismatch` y `contract_valid=true`.
4. El runner conserva código, aceptación y metadatos de conciliación; no persiste propuesta cruda (`proposal_retained=false`). La aceptación semántica y la liquidación económica son controles separados. No modificar la condición de transición económica de v12.

## Q17 — terminal_query_fields

Pregunta: «¿Cuál es el paro en Madrid?». Se esperan aclaraciones de magnitud (tasa EPA, recuento EPA o paro registrado), territorio (comunidad o municipio) y periodo. No hay un plan ni una cifra.

Contrato: si `intent` es `clarify` o `abstain`, el JSON debe incluir todas sus claves, pero los seis valores de consulta (contando por separado las dos claves de territorio) han de quedar vacíos. La aclaración correcta del oráculo se expresa así:

```json
{"intent":"clarify","indicator":"","territory":{"level":"","name":""},
 "periods":[],"dimensions":[],"operation":"",
 "clarify_fields":["indicator","territory","period"],"reason":""}
```

La función `_terminal` comprueba primero las seis condiciones de vaciado; después exige `clarify_fields` no vacío y `reason=""` en aclaración, o `reason` no vacío y `clarify_fields=[]` en abstención. El oráculo exige el conjunto exacto de tres campos; su orden no importa.

- **Deducible:** la propuesta real llegó a la rama terminal, superó el schema y tenía al menos un campo de consulta no vacío. No sabemos si era `clarify` o `abstain`, qué campo ni qué valor. Tampoco sabemos si cumplía las condiciones posteriores.
- **Hipótesis de diseño:** el prompt ya pide vaciar los campos terminales, pero no muestra el objeto de territorio con ambas cadenas vacías ni distingue explícitamente cadenas, listas y objetos con claves obligatorias. Completar parcialmente la consulta mientras se pide aclaración puede pasar el schema, pero no el contrato. No es una causa demostrada del fallo observado.
- **Contraste:** omitir una clave obligatoria da `object_fields`, y una aclaración contractualmente correcta pero incompleta para Q17 da `semantic_mismatch`, no el código original.

## Q04 — period_format

Pregunta: «¿Cuál fue la tasa de paro de España en el cuarto trimestre de 2024 según la EPA?». Perfil esperado `unemployment_rate`, ámbito nacional, operación identity, sex/age total, porcentaje; periodo canónico `{"kind":"quarter","value":"2024-Q4"}`. No es una cifra oficial verificada.

`period_check` exige forma ASCII completa y fecha de calendario representable por Python. Formas canónicas, seguidas de la validación del calendario:

| kind | Representación | Ejemplo genérico |
|---|---|---|
| date | AAAA-MM-DD | 2023-08-15 |
| month | AAAA-MM | 2023-08 |
| quarter | AAAA-Q[1–4] | 2023-Q2 |
| year | AAAA | 2023 |

- **Deducible:** la propuesta real pasó el esquema y los controles anteriores de consulta, perfil elegido, territorio y operación. Se alcanzó `period_check` para un periodo cuyo tipo coincidía con el perfil **elegido**, pero su valor incumplió la expresión regular o el calendario. No conocemos el indicador elegido, el tipo exacto ni el valor rechazado; las dimensiones y restricciones posteriores todavía no se comprobaron. No puede concluirse que el modelo respondió «2024-T4» ni siquiera que el perfil seleccionado fuera EPA.
- **Hipótesis de diseño:** el inventario del prompt describe `quarter` pero no fija el patrón `AAAA-Qn` ni los demás patrones. El schema de `value` solo define cadena de longitud 1–10. La expresión regular reside en Python; representaciones no canónicas pueden satisfacer el schema. No implica que el proveedor fallara su propio schema ni que la fecha solicitada fuese ambigua.
- **Contraste:** tipo incompatible con el perfil produce `period_kind`. Un trimestre incorrecto pero escrito correctamente puede superar el contrato y fallar el oráculo con `semantic_mismatch`.

## Reproducciones controladas

Nuevo experimento aislado: `experiments/agent_semantic_failure_analysis.py` (0.1.0). Cada caso parte de propuestas sintéticas independientes ya disponibles en el banco; modifica únicamente los campos indicados. Se prueba el schema y la ruta real de revisión local para diferenciar rechazo de contrato de discordancia semántica. Q01 solo se utiliza como ejemplo de tipo temporal alternativo; no se usan preguntas reservadas.

| Control sintético | Número | Schema válido | Contrato válido | Resultado esperado |
|---|---:|---|---|---|
| Q17: una de seis posiciones residuales, varias o terminal abstain | 8 | Sí | No | `terminal_query_fields` |
| Q17: clave obligatoria omitida | 1 | No | No | `object_fields` |
| Q17: aclaración incompleta | 1 | Sí | Sí | `semantic_mismatch` |
| Q04: 2024-T4, 2024Q4, Q4-2024, 2024-Q5, 0000-Q4 | 5 | Sí | No | `period_format` |
| Q04: otro perfil con fecha imposible | 1 | Sí | No | `period_format` |
| Q04: frecuencia incompatible | 1 | Sí | No | `period_kind` |
| Q04: trimestre bien formado pero incorrecto | 1 | Sí | Sí | `semantic_mismatch` |
| Q17, Q04 y Q19 correctas | 3 | Sí | Sí | `matched_stopped` |

Resultados locales contra fuentes del commit `125df82` (sin cambios funcionales hasta `4653030`): **21/21** escenarios, comprobaciones de seguridad 21/21, con conexiones Python bloqueadas; pins 6/6; demo de plan 13/13 y perfiles 22/22. CLI verificada con 21/21. Los 16 rechazos de contrato y 2 discrepancias semánticas se conservan como rechazos; 3 propuestas correctas quedan detenidas. Cero inferencias, red, MCP, POST, ledger o gasto; ningún resultado real nuevo. No se ejecutó suite completa: no hay cambios de producción. Contraste VPS comunicado el 2026-12-31, conforme: los 21 escenarios coinciden individualmente, incluidos los códigos y los resultados de schema, contrato y comparación semántica. Los 16 rechazos de contrato, 2 discordancias y 3 concordantes mantienen su resultado; seguridad 21/21. Cero red, LLM, MCP, POST, uso de ledger o permisos; `historical_proposals_reconstructed=false`, `spending_authorized=false`, `mcp_dispatch_allowed=false`, `live_ready=false`, `inference_enabled=false`. No se recibió un nuevo `git rev-parse` del checkout temporal; se documenta la salida aportada por el responsable, no una inspección independiente del VPS. No se repitió la suite completa ni se inspeccionó el ledger real.

Reproducción desde un checkout de revisión:

```bash
python3 -m experiments.agent_semantic_failure_analysis --demo
```

Esperado: `scenarios=21`, `matched=21`, `safety_checks_passed=true`, `historical_proposals_reconstructed=false`; todos los indicadores de red, inferencia, MCP, permisos y uso del ledger en cero/falso. Si difiere, detener y revisar; no ejecutar comandos de preparación, auditoría remota o ejecución real.

## Conclusiones para A.5.3 (solo requisitos, no implementación)

- Explicitar las formas canónicas de periodos para todos los perfiles, no solo el trimestre de Q04. Explicitar valores vacíos por tipo y las dos claves del territorio terminal para cualquier aclaración/abstención. Ejemplos genéricos, sin incluir banco ni expectativas en prompt.
- Mejorar el diagnóstico con identificadores de regla y ubicación **acotados y permitidos**, sin almacenar propuestas crudas ni valores no confiables. Distinguir posiciones residuales terminales y clase sintáctica/calendario del fallo temporal, sin alterar los códigos originales que intervienen en el registro y las transiciones.
- Mantener la validación determinista sin relajaciones, reparación automática o reintentos; preservar comparación con el oráculo, seguridad y contabilidad. Una propuesta válida no equivale a una intención correcta.
- La baseline original, preguntas reservadas y ledger v12 quedan intactos; el éxito de las fixtures no predice la mejora real del LLM. A.5.3 y cualquier versión nueva requieren revisión expresa.
