# F4.4D.4.5A.5.1 — Baseline del piloto semántico original

Fecha de corte: 2026-12-31. Runner, plan y contrato semántico 0.1.0; banco 1.0.0; ledger final v12. La serie F4.4D.4.5A.4 está terminada. Este documento congela la referencia histórica, **sin habilitar gasto, inferencia, MCP ni migración del ledger**. La mejora semántica se identifica como A.5 para no ocupar D.4.5B (referencias oficiales y revisión MCP independiente), ya definido en la [preparación de evaluación](F4_4D_4_5_REAL_EVALUATION_PREPARATION.md).

## Fuente y alcance de la evidencia

- Resultados reales y estado contable: resumen de relevo del responsable, 2026-12-31; Q01 también consta en la [guía histórica de la secuencia](F4_4D_4_5A_4_SEMANTIC_SEQUENCE.md). No se ha consultado ni copiado el ledger, los informes privados o la clave para elaborar esta baseline. Los datos de ejecución comunicados se distinguen de las comprobaciones reproducidas offline.
- Repositorio: rama `f4-openrouter`, commit de referencia final `125df827bbc0587faca03504ff165c15c74ae6a0`; commit previo `cb4098a600f458ee19b1521a5a2936f1e8e82971`. Verificada en GitHub la diferencia exclusiva de `experiments/agent_semantic_sequence.py` y `tests/test_agent_semantic_sequence.py`.
- El commit permite avanzar tras un fallo de propuesta liquidado con estado `settled_stopped` solo si se verifica cierre, identidad, ancla económica, límites de uso, marcadores, código permitido y auditoría exacta; no se convierte el fallo en éxito. Sustituye la condición de bloqueo absoluto del documento A.4. No modifica el prompt, contrato, banco ni evaluador. No se afirma que exista evidencia del commit exacto de cada ejecución si no consta individualmente.

## Condiciones del experimento original

Seis preguntas de desarrollo en orden fijo Q01/Q17/Q19/Q04/Q07/Q10. Una inferencia estructurada por caso, sin herramientas ni MCP, sin respuesta estadística, rutas alternativas o reparación/reintento de POST. Q13 (derivada) pospuesta y cinco preguntas reservadas excluidas del piloto y del ajuste. El modelo no recibe ID, partición, expectativas ni referencia oficial; el oráculo se aplica después de validar la propuesta.

Modelo solicitado `qwen/qwen4-35b-a3b`, proveedor/ruta solicitados `darkbloom/int4`; razonamiento desactivado; límites 16000 tokens de entrada/1500 tokens de salida, autorización individual 180 s y reserva local de 1500000 nano-USD por permiso. La cota de entrada y el máximo de factura no son garantías preventivas del proveedor. Conservación de la reserva histórica incierta de 1500000 nano-USD. La política de conciliación incluye hasta siete GET ante 404, ventana de 90 s, margen de 30 s y auditoría agregada exacta; ningún permiso colectivo. Ver [runner aislado](F4_4D_4_5A_SEMANTIC_RUNNER.md) y [transporte real](F4_4D_4_5A_2_SEMANTIC_LIVE.md).

## Identidad de entradas congeladas

La fuente del prompt de este piloto es `backend/agent/statistical_profiles.py` (`prompt_messages` y `response_format`), no el prompt de las etapas históricas. `experiments/agent_real_evaluation_plan.py` construye los paquetes y fija seis pins. SHA-256 de ese plan en el commit de referencia: `d9b47c71a9ea6af7d4ea6bb74a3d945a226f282e8386f5295cee3bb0fbecf709`.

| Entrada | SHA-256 verificado |
|---|---|
| `experiments/agent_generalized_benchmark.py` | `ba52c6bdc7a2e8aa3796476f31d400b8a3b6e2712e22092b0809ec5c1b468932` |
| `experiments/agent_question_bank.py` | `1a7e68cd8ef26b7c28181150129856cd9babc7269588792e4efe959dda7a8467` |
| `backend/agent/statistical_profiles.py` | `88e72f402354286dd1d6a0c0d4e2c2eb5e2001474eda5153fc45e0dad98f73ae` |
| `backend/agent/contracts.py` | `1a94ac85f5bb044397a5d9ec15426add790f0558996f1daf654665213c057392` |
| `experiments/benchmarks/f4_d4_bank_v1_questions.json` | `06009fb386e44c00e33bbcdf787aed6cca50532feec41611a52fb7c1b898b904` |
| `experiments/benchmarks/f4_d4_bank_v1_expectations.json` | `2d2022f4762d540195619f4a5dc8428189aac3f2a45fb1b424a2649c8d3b6d2a` |

Paquetes de prompt (mensajes y schema en JSON canónico, **no** el wire POST completo):

| Caso | SHA-256 del paquete |
|---|---|
| Q01 | `97bd07a72f0fcd38141ecfd2309db2d823e6fa462278f6e0b1a48d62d324e237` |
| Q17 | `746a038512c44c5a18b39f5a171a2445f6fafc155ce26deb9a0f26f4576f73db` |
| Q19 | `2829b507296d8fa9757345ee3203d74322fcae08290fe1a2f1c07f050f35d2d5` |
| Q04 | `1e618ae31f73c960b5a23a9beeaf25c5c16d0b73732fe5c142a3e6a895bba0ae` |
| Q07 | `588db5d52294a7d8aaae7a3438fc845bce36699834b0b1cdfed5e3e55529def8` |
| Q10 | `9480d5998143a440bc47920d46bdb4eee96cedde40bd68e320c856ec7f352575` |

Se han reproducido los seis pins y hashes de paquete con el código extraído del commit de referencia, previa verificación del SHA de blob Git, en una copia temporal con conexiones Python bloqueadas. El hash de paquete de Q10 coincide con el comunicado en su informe terminal. Los demás hashes son reconstrucciones deterministas del plan congelado, no una comparación independiente con todos los registros privados de despacho. Los hashes wire e identidad de cada generación permanecen en la evidencia privada; no se inventan los que falten.

## Resultados originales (comunicados por el responsable)

Todas las cantidades monetarias de esta tabla son nano-USD. Acumulado inicial previo al piloto: 621744.

| Caso | Resultado esperado | Éxito semántico | Coste | Acumulado | Diagnóstico |
|---|---|---|---:|---:|---|
| Q01 | Consulta directa (población) | Sí | 51360 | 673104 | — |
| Q17 | Aclaración (paro ambiguo) | No | 45960 | 719064 | `terminal_query_fields` |
| Q19 | Abstención (fecha inexistente) | Sí | 45288 | 764352 | — |
| Q04 | Consulta directa (EPA) | No | 48912 | 813264 | `period_format` |
| Q07 | Consulta directa (IPC) | Sí | 49344 | 862608 | — |
| Q10 | Consulta directa (PIB) | Sí | 48936 | 911544 | — |

- Semántica: 4/6 (66,67 %), consulta directa 3/4, aclaración 0/1, abstención 1/1.
- Auditoría económica exacta: 6/6, delta final 0; coste del piloto 289800 nano-USD (0,0002898 USD), media 48300 nano-USD (0,0000483 USD). Aritmética de costes y acumulados comprobada.
- Cero llamadas MCP reales; no se obtuvo ninguna referencia oficial nueva ni se liberó ningún plan. El criterio original de aceptación semántica de 6/6 **no se alcanzó**. Éxito de la auditoría económica no implica éxito semántico.

## Estado final comunicado

| Campo | Valor |
|---|---|
| `schema_version` | 12 |
| `case` | Q10 |
| Estado terminal | `audited_stopped` (`exact_confirmed_total`) |
| `spent_nano_usd` | 911544 |
| `reserved_nano_usd` / `historical_hold_nano_usd` | 1500000 / 1500000 |
| `query_reserved_nano_usd` | 0 |
| `scope_state` / `scope_stopped` | closed / true |
| `journal_rows` / `post_markers` | 1 / 1 (caso actual) |
| `next_case` / `aggregate_audited_for_transition` | null / false |
| `spending_authorized` / `live_ready` | false / false |

No hay sucesor en la secuencia; el último indicador de transición falso no contradice la auditoría terminal exacta. La reserva histórica no se libera y el piloto no modifica los límites de gasto autorizados. No resetear ni migrar v12.

## Incumplimientos, limitaciones y frontera de la fase

Q17 y Q04 fueron rechazadas por validación del contrato de salida estructurada (códigos arriba), no por una discrepancia estadística comprobada. No se conservaron las propuestas concretas rechazadas: no atribuirles valores, campos concretos ni causas internas no observadas. Se conserva el prompt original de toda la serie y ambos fallos; no repetir, reparar, reclasificar ni sustituir intentos a posteriori.

Muestra pequeña, intencional de desarrollo; una inferencia por caso. El 4/6 es una proporción descriptiva, no una estimación de fiabilidad general, del rendimiento futuro ni de resistencia a inyección. La auditoría exacta no acredita por sí sola la ruta efectiva, ausencia de concurrencia, máximo de factura o validez general de la semántica. Q04/Q07/Q10 siguen pendientes de revisión oficial independiente; Q01 tiene referencia histórica, no oficial nueva.

Pruebas comunicadas: 1063/1063 antes de la modificación de transición; 53/53 selectivas tras ella (68,380 s), conservando optimización de fixtures. En la elaboración documental: pins 6/6, plan reconstruido y demo offline 13/13 con propuestas de fixture; no se ha repetido la suite completa ni leído el ledger real. Validación documental y contraste del responsable recibidos el 2026-12-31 (véase abajo).

## Verificación local no destructiva (VPS)

Desde la raíz del checkout, verificar primero que el diff a partir del commit de referencia contiene exclusivamente documentación; después:

```bash
python3 -m experiments.agent_real_evaluation_plan --plan
python3 -m experiments.agent_real_evaluation_plan --demo
python3 -m experiments.agent_semantic_sequence --inspect
```

El plan y demo son offline; `--inspect` es inspección local de solo lectura (no GET, POST, MCP ni consumo). Comparar hashes de paquete, 13/13 escenarios y campos finales anteriores. No ejecutar `--prepare`, `--execute`, `--audit` ni `--recover`. No publicar ficheros privados ni respuesta cruda; comunicar solo discrepancias y estado resumido. Si no coincide el estado, detener y revisar.

## Contraste local comunicado por el responsable (2026-12-31)

- `--demo`: 13/13 (siete escenarios de fixture concordantes, seis controles negativos bloqueados). Cero evaluaciones reales, MCP, red o POST; `ledger_used=false`, `spending_authorized=false`, `mcp_dispatch_allowed=false`, `live_ready=false`, `inference_enabled=false`.
- `--inspect`: estado `inspected`, versión 0.1.0, ledger v12, Q10. Coinciden los seis resultados individuales (cuatro `settled` y dos `settled_stopped` con semántica no aceptada), los seis costes, los cinco casos archivados y el hash de paquete de Q10. Los cinco casos archivados presentan auditoría de transición positiva; Q10 tiene `aggregate_audited_for_transition=false` y `next_case=null`, conforme al fin de secuencia.
- Coinciden el acumulado 911544 nano-USD, la reserva histórica 1500000, la nueva 0, el acumulado previo a Q10 de 862608, el único marcador POST y la única fila del caso actual; scope cerrado/detenido, sin marcadores MCP. La inspección declara cero llamadas de red, `spending_authorized=false` y `live_ready=false`. La auditoría agregada exacta de Q10 procede del informe terminal anterior, no de una nueva auditoría en esta comprobación.
- No se recibió la salida de `git rev-parse` ni un nuevo manifiesto `--plan` del VPS. No se afirma una nueva verificación de estos dos elementos allí. Contraste de registros comunicados, sin acceso directo al VPS ni al ledger privado desde el desarrollo. No se han repetido los tests de código ni abierto permisos.

Resultado: validación técnica de A.5.1 conforme a la baseline, sin variaciones contables observadas.

## Siguiente incremento (no autorizado por esta baseline)

A.5.2: análisis de los dos códigos de contrato con casos sintéticos; A.5.3: diseño de mejoras del prompt/diagnóstico; A.5.4: validación offline de cambios versionados; A.5.5: protocolo de segunda serie comparable, sin tocar el holdout. Una serie real posterior exige nueva aprobación y diseño de permiso compatible, sin reutilizar los permisos consumidos. D.4.5B de referencias/MCP independientes sigue pendiente bajo sus propias autorizaciones. No se avanza a A.5.2 sin validación expresa del responsable.
