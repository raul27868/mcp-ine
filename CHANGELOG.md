# Historial

## F4.4D.4.5A.5.6B.1 — Diseño operativo y readiness

Propuesta de autoridad única con aislamiento de la misma credencial, cierre de entrypoints legacy, mismo inode de lock y copia v13 separada detenida, registro durable y recuperación hacia delante; v12 intacto. Gates B.2 offline, B.3 inspección local/GET-only separados, B.4 intervención/selección autorizadas separadamente, C permisos individuales. Solo diseño documental, sin acceso VPS ni red operativa; pendiente aprobación. [Diseño](docs/experiments/F4_4D_4_5A_5_6B_OPERATIONAL_DESIGN.md).

## F4.4D.4.5A.5.6A — Runner candidato y sucesor contable offline

Protocolo A.5.5 aprobado e integrado. Builder wire candidato 0.1.0, seis pares de hashes y equivalencia byte a byte salvo sufijo system; sucesor SQLite v13 0.1.0 solo fixture sobre copia verificada de v12 sintético, bloqueo compartido, historial y hold preservados, permisos sintéticos individuales, recibos exactos y bloqueo de replay/incertidumbre. Sin red operativa, MCP, claves, ledger real o gasto. 1113/1113 regresión local previa al último refuerzo aislado y 28/28 selectivas finales con bloqueo de red Python; manifiesto idéntico. Validación VPS comunicada conforme: 28/28 (48,914 s) y MANIFEST OK, 2026-12-31. A.5.6A cerrada; ningún readiness ni activación real autorizados. [Guía](docs/experiments/F4_4D_4_5A_5_6A_CANDIDATE_SUCCESSOR_OFFLINE.md).

## F4.4D.4.5A.5.5 — Diseño de segunda serie comparable

Protocolo pareado con las seis preguntas originales, candidato 0.2.0 y evaluación idéntica; objetivo 6/6, dos mejoras y cero regresiones, 6/6 auditorías, sin extrapolar fiabilidad. Propuesta de sucesor contable de autoridad única sobre copia privada íntegra de v12, no operativo; autorización individual por caso, mismos controles, ningún permiso colectivo ni modificación de ledger. Gates separados A.5.6A–D para implementación offline, readiness, evaluación individual y cierre. Pendiente aprobación del protocolo, sin nuevas inferencias, gasto, red operativa o MCP. [Protocolo](docs/experiments/F4_4D_4_5A_5_5_COMPARABLE_PILOT_PROTOCOL.md).

## F4.4D.4.5A.5.4 — Candidato y diagnóstico offline

Implementados candidato 0.2.0 y diagnóstico 0.1.0 aislados, sufijo aprobado 938 bytes UTF-8, manifiesto externo, 6/6 hashes de paquete históricos/candidatos y schema/preguntas intactos. Demos 13/13, 22/22, 21/21 (referencia) y 21/21 (candidato, mismos dictámenes y detalle previsto). 70/70 tests selectivos locales (20 nuevos), conexiones Python bloqueadas; no filtración, fail-closed y ningún cambio en prompt/contrato/banco/oráculo/runner original. Sin red operativa, LLM, MCP, POST, ledger o gasto. El responsable confirma conformidad VPS y avance el 2026-12-31, sin salida detallada ni SHA adjuntos. [Guía](docs/experiments/F4_4D_4_5A_5_4_SEMANTIC_CANDIDATE_OFFLINE.md).

## F4.4D.4.5A.5.3 — Diseño de mejoras del prompt y diagnóstico

Candidato offline propuesto 0.2.0: sufijo explícito de vacíos terminales y formatos temporales, 938 bytes UTF-8; previsualización local 6/6 hashes distintos con preguntas/schema intactos y pins originales 6/6. Diagnóstico auxiliar 0.1.0 de posiciones residuales o tipo de fallo temporal, sin texto ni valores crudos, y decisión/códigos originales invariantes. Diseño y gate A.5.4 documentados y aprobados por el responsable el 2026-12-31, aún no implementados; cero inferencia, red operativa, MCP, acceso al ledger o gasto. [Diseño](docs/experiments/F4_4D_4_5A_5_3_SEMANTIC_IMPROVEMENT_DESIGN.md).

## F4.4D.4.5A.5.2 — Análisis de los incumplimientos del contrato

Q17 `terminal_query_fields` (rama terminal con campos residuales) y Q04 `period_format` (forma/calendario de un periodo); los códigos no identifican las propuestas históricas no conservadas. Nueva reproducción aislada con fixtures: 21/21 y seguridad 21/21; plan 13/13, perfiles 22/22, pins 6/6, sin red, MCP, inferencia, ledger ni permiso. Sin cambio de prompt, schema, validadores, oráculo o runner. Contraste VPS comunicado: 21/21 escenarios, coincidencia individual de códigos y seguridad 21/21; sin red, LLM, MCP, POST, ledger ni permisos. [Análisis](docs/experiments/F4_4D_4_5A_5_2_SEMANTIC_FAILURE_ANALYSIS.md).

## F4.4D.4.5A.5.1 — Baseline del piloto semántico original

Cierre comunicado A.4: 4/6 éxitos semánticos, 6/6 auditorías económicas exactas, Q17 (`terminal_query_fields`) y Q04 (`period_format`) rechazadas; costes del piloto 289800 nano-USD, media 48300, 0 MCP. Ledger v12 Q10 cerrado/detenido, acumulado 911544, reserva histórica 1500000, reserva nueva 0. Commit de transición `125df82`; 1063/1063 pruebas previas y 53/53 selectivas posteriores comunicadas. Pins 6/6 y demo 13/13 reproducidos offline; resultados de ejecución no reconsultados. Solo documentación, sin alterar código, prompt ni ledger. Contraste VPS comunicado: demo 13/13, cinco casos archivados y Q10, seis costes y estado final coincidentes, cero red y sin gasto autorizado; no se adjuntó nuevo rev-parse ni manifiesto. [Baseline](docs/experiments/F4_4D_4_5A_5_1_SEMANTIC_PILOT_BASELINE.md).

## Optimización de pruebas T2 — cierre

T2.3: el responsable comunica 1063/1063 pruebas superadas en VPS (244,326 s), sin salida de rev-parse adjunta; autoriza integración y cierre T2. Referencias de suite completa: original 427,156 s, T2.2 343,071 s, T2.3 244,326 s (reducción observada 42,8%; entorno variable). Suite rápida T2.3 interrumpida, sin duración final; incluida en la suite completa aprobada. Integración fast-forward de la rama de trabajo, sin eliminar pruebas ni modificar producción, contrato, runner, ledger o permisos. Pendientes T3–T6 y resultado de Q17; ninguna inferencia ni operación real autorizada por este cierre.

## Optimización de pruebas T2.3 — checkpoints compartidos por clase

T2.2 validada en VPS por el responsable: 34/34 en 78,290 s, 1063/1063 en 343,071 s. T2.3: extraído SyntheticCheckpointMixin para SequenceTests, LiveSemanticTests, TenthTests y NinthTests; una reconstrucción independiente por clase, copias privadas por prueba, hashes/permisos/enlaces/sidecars y plantilla final verificados. Funciones fixture y aserciones originales intactas; sin caché entre clases o sesiones. 37/37 antes (22,209 s) y después (7,742 s), 1063/1063 después (39,901 s) en entorno local de desarrollo con conexiones de red bloqueadas en Python; pendiente VPS. Sin cambios de runner 0.1.0, ledger v12, código de producción, claves ni inferencias reales.

## Optimización de pruebas T2.2 — piloto fixture semántica

Solo pruebas: SequenceTests reconstruye una vez el checkpoint sintético Q01 v11 por clase; copia privada independiente por caso, sin sidecars/enlaces, permisos y hashes verificados, plantilla comprobada al cierre. 10/10 antes (12,055 s) y después (4,995 s) en entorno local de desarrollo; 1063/1063 después (57,053 s), con conexiones de red bloqueadas en Python. Pendiente VPS. Runner 0.1.0, ledger v12 y aserciones sin cambios; sin uso de ledger real, clave, MCP ni inferencias.

## F4.4D.4.5A.3 y A.4 — Q01 real y permisos sucesivos

Q01 real validada en VPS: 1053 pruebas, v11, contrato válido y coincidencia semántica, 1 POST/0 MCP, coste 51360 nano-USD, total 673104, reserva histórica 1500000 conservada. Generación GET 404/404/200; agregado inicialmente desfasado, auditoría GET posterior exacta (delta 0). Responsable acepta cierre A.3. A.4 v0.1.0: ledger v12 con permisos sucesivos en orden congelado Q17/Q19/Q04/Q07/Q10; una transición a la vez, GET de auditoría exacta previa, copia verificada y archivo inmutable del caso anterior, recibo de transición ligado a hash, comparación con cadena de copias, bloqueo de repetición/saltos/identidad previa y discrepancia semántica o económica. Un POST por caso bajo nueva autorización, 0 MCP, recuperación terminal y auditoría final, sin liberación del plan. 1063/1063 pruebas locales (10 nuevas, incluyendo secuencia completa sintética); pendiente VPS. No se ha ejecutado inferencia, migración ni auditoría real durante el desarrollo. Se mantienen los riesgos residuales y la reserva incierta; no se autoriza gasto colectivo. [Guía](docs/experiments/F4_4D_4_5A_4_SEMANTIC_SEQUENCE.md).

## F4.4D.4.5A.2 — Transporte real y autorización individual

Runner privado v0.1.0 con transporte TLS real tras consentimiento individual, reutilización del núcleo semántico y espera de generación del décimo intento. Migración explícita v10→v11 de un caso piloto (Q01 recomendado): copia verificada, diez diarios y observaciones conservados, caso y hashes protegidos, histórico 621744 y reserva incierta 1500000 nano-USD conservados. Una reserva nueva 1500000 nano-USD, un POST no repetible, 0 MCP, metadatos iniciales exactos, conciliación por ID, cierre obligatorio, recuperación terminal y auditoría agregada final; sin liberar propuesta ni plan. 1053/1053 pruebas locales (10 nuevas con cadena histórica sintética), pendiente VPS. Sin ejecución real, clave, gasto, migración real ni acceso VPS durante desarrollo. Responsable autorizó avanzar desde A sin resultado VPS comunicado. Un único caso por migración; tras cierre se revisará antes de diseñar otro permiso. No autoriza gasto colectivo ni verifica aceptación real del esquema, ruta exacta, cargos adicionales o máximo de factura. [Guía](docs/experiments/F4_4D_4_5A_2_SEMANTIC_LIVE.md).

## F4.4D.4.5A — Runner semántico aislado, primer incremento

Preparación v0.1.0 del núcleo reutilizable de ejecución semántica con protocolo de producción y transporte exclusivamente simulado. Seis casos piloto congelados, una reserva de 1500000 nano-USD por caso en diario temporal ligado a caso y hashes, marca previa al POST, contrato y oracle posterior sin reparación, conciliación de generación con espera acotada del décimo intento, cierre y ausencia de MCP. 21/21 escenarios offline (seis piloto, catorce bloqueados y una conciliación diferida exitosa), 14 pruebas nuevas, 1043 pruebas locales; pendiente VPS. No se toca el ledger real v10 (621744 nano-USD y reserva histórica 1500000 esperados), ni se usa clave ni red. --execute está bloqueado. Falta D.4.5A.2: nuevo permiso/migración durable, transporte real, metadatos frescos y auditoría agregada inicial/final; autorización separada por caso antes de inferencia real. El éxito simulado no prueba aceptación real del esquema ni máximo de factura. Responsable autorizó avanzar desde D.4.5 sin resultado VPS comunicado. [Guía](docs/experiments/F4_4D_4_5A_SEMANTIC_RUNNER.md).

## F4.4D.4.5 — Preparación de la evaluación real del agente generalizado

Preparación offline v0.1.0: piloto semántico congelado de seis preguntas de desarrollo (Q01/Q17/Q19/Q04/Q07/Q10), Q13 derivada pospuesta, cinco reservadas excluidas. Hashes de banco, contrato, perfiles, validador/evaluador y paquetes de prompt; revisión local posterior de propuesta sin liberar plan; ficha independiente y validación estructural de referencias, no verificación oficial. 13/13 escenarios (7 concordantes y 6 bloqueados), 1029/1029 pruebas locales (20 nuevas), pendiente VPS; responsable autorizó avanzar desde D.4.4 sin resultado VPS comunicado. Propuesta de 1 POST y reserva 1500000 nano-USD por permiso semántico, 0 MCP, suma piloto 9000000 nano-USD no autorizada ni máximo real de factura. Sin llamadas reales, gasto, migración, clave ni ledger; v10 cerrado esperado 621744 nano-USD y reserva histórica 1500000. D.4.5A preparación de runner semántico aislado, D.4.5B referencia y MCP independiente, D.4.5C integración privada solo tras aprobaciones. No se ha implementado nuevo permiso ni autorizado ejecución. [Guía](docs/experiments/F4_4D_4_5_REAL_EVALUATION_PREPARATION.md).

## F4.4D.4.4 — Evaluación offline del agente generalizado

Evaluación v0.1.0 con propuestas LLM escritas a mano, catálogo y observaciones sintéticas independientes, flujo de referencias/contexto por operando, comprobación de evidencia y cálculo decimal, oracle separado del runtime. 20/20 casos concordantes (15/15 desarrollo, 5/5 reservadas), 16 respuestas numéricas sintéticas correctas, 2 aclaraciones y 2 abstenciones; 105 llamadas de proyección ficticias, ninguna real. 21/21 controles negativos: 19 abstenciones ante fallos y 2 errores semánticos detectados por el evaluador tras responder en simulación. No se demuestra seguridad semántica real ni exactitud oficial; 0 referencias oficiales nuevas. 1009/1009 pruebas locales (20 nuevas), pendiente VPS; responsable autorizó avanzar desde D.4.3 sin resultado VPS comunicado. Sin gasto/red estadística, migración ni modificación de ledger v10 cerrado (621744 nano-USD, reserva histórica 1500000). D.4.5 solo preparación tras aceptación: adaptador real, vinculación semántica, evidencia oficial independiente y control económico antes de autorizar gasto. [Guía](docs/experiments/F4_4D_4_4_GENERALIZED_BENCHMARK.md).

## F4.4D.4.3 — Generalización del contrato de intención y perfiles estadísticos

Contrato semántico v0.1.0 separado de los runners históricos: nueve perfiles estadísticos, periodos fecha/trimestre/mes/año, dimensiones explícitas, identidad/diferencia/serie, aclaración y abstención, unidades/operandos derivados por Python. Selección offline de referencias en contexto y tabla por metadatos previamente revisados, sin generar IDs ni autorizar MCP; adaptación del catálogo crudo y verificación de evidencia pendientes. Plantilla de prompt no conectada al LLM. 22/22 escenarios offline, 12 planes validados; 989/989 pruebas locales (30 nuevas), pendiente VPS. Responsable autorizó avanzar desde D.4.2 (sin resultado VPS comunicado). Sin evaluar banco, sin red estadística, consumo, migración ni modificación de ledger. V10 cerrado: 621744 nano-USD, reserva histórica 1500000. D.4.4 solo tras aceptación. [Guía](docs/experiments/F4_4D_4_3_STATISTICAL_PROFILES.md).

## F4.4D.4.2 — Diseño del banco de preguntas estadísticas

Banco v1.0.0 de 20 preguntas: 12 directas, 4 derivadas y 4 casos de seguridad; 15 desarrollo y 5 reservadas (no secretas). Expectativas independientes de preguntas, 1 referencia histórica observada, 15 pendientes de corroboración oficial y 4 no aplicables. 959/959 pruebas locales (14 nuevas); pendiente validación VPS y revisión humana. Sin ejecución estadística, GET/POST/MCP, migración, gasto ni modificación de ledger. El alcance real sigue cerrado; 621744 nano-USD contabilizados y 1500000 de reserva histórica. Próxima fase D.4.3 solo tras aceptación. [Guía](docs/experiments/F4_4D_4_2_QUESTION_BANK.md).

## F4.4D.4.1 — Consolidación y plan de generalización
- D.3.24 completada y auditada: 7113886 personas, 1 POST, 5 MCP, 5 etapas Python, 20,373 s, coste 28296 nano-USD, total exacto 621744, hold histórico 1500000, v10 cerrado y detenido.
- Runner décimo 0.1.1: etiqueta interpret real/fixture corregida para trazas futuras, sin modificar evidencia anterior, contrato, transporte ni permiso.
- Inventario de reutilización y plan D.4.2–D.4.5. 945/945 pruebas locales (2 nuevas), pendiente VPS. Sin migración, gasto ni LIVE.

## F4.4D.3.23 — Décimo runner privado 0.1.0
- D.3.22 validada en VPS; v9 conciliada, total 593448 nano-USD, reserva histórica 1500000, nueva cero.
- Migración v9→v10 sin gasto; nueve diarios, observaciones y etapas locales históricas protegidos. Espera GET acotada tras ancla, sin repetir POST ni relajar liquidación.
- 943/943 pruebas locales (15 nuevas); pendiente validación VPS y permiso independiente. Sin LIVE ni inferencia por el asistente.

## F4.4D.3.22 — Disponibilidad diferida de generación 0.1.0
- Noveno intento: propuesta interpret aceptada, 404 en cuatro GET, cero MCP, reserva nueva pendiente de 1500000 nano-USD.
- Polling offline: hasta siete GET, ventana 90 s y margen local 30 s. Sin POST retry, sin reanudar scope y sin tocar runner real. 928/928 pruebas locales (14 nuevas), 10/10 escenarios; VPS y conciliación real pendientes.

## Agent ninth query 0.1.0 — F4.4D.3.20 — 2026-12-17
- D.3.20: runner privado octavo→noveno 0.1.0, ledger v9 con archivo íntegro de ocho diarios y observaciones v7/v8, baseline 564288, hold 1500000 inalterado. Una única inferencia interpret, cap local nuevo 1500000 nano-USD, cinco marcadores de intento MCP y cinco etapas Python en diarios separados, solo tras liquidación aceptada, nueva compuerta de respuesta y plazo de autorización 180 s. 914/914 pruebas locales (10 nuevas, incluyendo réplica sintética v8, migración, sesión MCP simulada, preflight, recuperación y cierre). No se ha ejecutado inferencia, migración real ni auditoría real; antes de preparar en VPS obtener auditoría exacta del octavo (564288), validar suite y después migrar sin gasto. Ejecución requiere autorización específica posterior; no garantía de factura máxima ni ruta efectiva.

## Agent single inference budget 0.1.0 — F4.4D.3.19 — 2026-12-17
- D.3.19: control económico offline de una sola inferencia interpret, con reserva nueva y cap local de 1500000 nano-USD, límite 16000/1500 tokens y retención histórica 1500000 intacta. Diario de un único POST con marcador duradero, observación inicial exacta ligada a hash y plazo, dos diarios locales inmutables separados (hasta cinco intentos MCP y cinco etapas completadas). Sin POST ficticios para Python, no repetir tras fallo, recuperación terminal sin continuación y comprobación agregada terminal simulada. 20/20 escenarios (3 respuestas sintéticas/17 abstenciones), 904/904 pruebas locales (12 nuevas, incluida interrupción de proceso), sin inferencias, migración real o gasto. Baseline 564288 tomado del reporte v8; auditoría real terminal aún pendiente de recibir. Pendiente integración y validación de nuevo runner real v9; no reutilizar la compuerta de seis POST.

## Agent deterministic flow 0.1.0 — F4.4D.3.18 — 2026-12-17
- D.3.17: octavo intento real cerrado y detenido por group_coverage_missing (4 POST conciliados, 3 MCP correctos, 58,325 s, 109752 nano-USD, gasto acumulado 564288, reserva histórica 1500000 intacta, reserva nueva cero). Auditoría agregada terminal pendiente de recibir. D.3.18: deterministic-fixed-v1 offline para la consulta fija revisada: interpretar con LLM (una única llamada), operaciones/tablas/grupos/valores/respuesta por Python con comprobación independiente de propuestas locales, contexto, datos y gate económico. 29/29 escenarios, 3 respuestas sintéticas y 26 abstenciones, 892/892 pruebas locales. No se toca el runner real, ni se migra el ledger, ni se autoriza gasto. La política económica/secuencia de seis POST requiere rediseño explícito antes de integrar la de un POST; el perfil no generaliza a consultas arbitrarias.

## Agent eighth query 0.2.0 — F4.4D.3.16 — 2026-12-17
- F4.4D.3.16: runner privado octavo 0.2.0 con delegated-final-v2, plazo común de 180 s, migración v7→v8 conservadora (siete diarios, observaciones v7, gasto 454536 y retención 1500000 nano-USD). El borrador pasó 876 pruebas en VPS; la integración posterior pasó 880/880 pruebas locales (10 del octavo runner). No se ha migrado ni ejecutado en el VPS; sigue pendiente validación allí y permiso específico. Sin garantía de factura máxima, ruta exacta ni ausencia de cargos adicionales.

## F4.4D.3.16 — borrador offline 0.1.1 — 2026-12-17
- Primera ejecución VPS: 2 pruebas correctas, 4 errores con la misma causa (tabla de observaciones sin columna id). Lectura específica por rowid en tabla activa y archivo; comprobación de orden cronológico en prueba de migración. Pendiente de nueva ejecución offline. Sin cambios productivos.

## F4.4D.3.16 — borrador offline 0.1.0 — 2026-12-17
- Prototipo aislado del octavo runner con delegated-final-v2, archivo v7 y plazo común de 180 s. Pruebas escritas pero no ejecutadas por entorno no disponible. Sin migración real, sin autorización de gasto, CLI productivo deshabilitado. Pendiente de revisión y validación offline.

## Agent final response 0.1.0 — F4.4D.3.15 — 2026-12-17
- Séptimo intento real validado: 832 pruebas VPS, seis POST conciliados y cinco MCP correctos, 88,362 s, 212.928 nano-USD, cinco propuestas aceptadas y respond rechazado únicamente por limitations no vacía frente a lista vacía. Texto concreto no retenido; no respuesta publicada. Auditoría exacta a 454.536; v7 cerrado/detenido, hold histórico 1.500.000 intacto, reserva nueva cero. D.3.15 ensaya offline el nuevo perfil delegado-final-v2 (delegated-final-v2): primeras cinco peticiones idénticas, contrato final sin texto libre, decisión confirm/abstain, referencias exactas y códigos de alcance single_date/single_territory/total_only opcionales. requires_review o abstain bloquean; código desconocido, mal esquema, referencia indebida, dato inválido o fallo económico también. Python compila representación interna canónica y genera dato y notas de alcance verificadas, no texto del LLM. 870/870 pruebas locales (38 nuevas), 28/28 escenarios (cinco respuestas y 23 abstenciones), con agregado persistentemente atrasado y datos sintéticos. Sin VPS, red real, migración, cambio del runner real ni permiso. Pendiente validación VPS e integración D.3.16, incluyendo revisión del límite interno del adaptador de 90 s frente a autorización 180 s. No hay garantía de factura máxima, ruta efectiva ni ausencia de cargos inciertos. [Guía](docs/experiments/F4_4D_3_15_FINAL_RESPONSE.md).

## Agent seventh query 0.1.0 — F4.4D.3.14 — 2026-12-17
- D.3.13 autorizada para avanzar. Runner séptimo privado delegated-v1 con migración v6→v7: respaldo v6, seis diarios archivados, historial y hold de 1.500.000 nano-USD preservados, base conciliada de 241.608. Observación agregada duradera por etapa y ticket ligado a hash/quote antes de reserva; primera lectura exacta, posteriores prefijos corroborados no regresivos de la consulta actual, descuento del desfase del crédito, sin reintentos para forzar convergencia. Se conservan conciliación individual exacta, control semántico, tarifas, cap local 0,01 USD, reserva 0,0015 por etapa, 180 s autorización/scope, 60 s evidencia, margen 32 s, 15 s exchange, seis POST/cinco MCP como máximo. Rechazo de replay histórico; auditoría terminal GET-only explícita y recuperación terminal por ancla, sin autorizar gasto ni liberar hold. 832/832 pruebas locales (26 nuevas), tres flujos completos simulados y controles negativos. Sin acceso VPS, migración real, inferencias ni permiso de gasto. Pendiente validación VPS/migración detenida y posterior confirmación TTY del responsable. Coincidencia de agregado no demuestra exclusividad; coste máximo real, ruta efectiva y límite preventivo de entrada no garantizados. [Guía](docs/experiments/F4_4D_3_14_SEVENTH_QUERY.md).

## Agent deferred economics 0.1.0 — F4.4D.3.13 — 2026-12-17
- Sexto intento: 774 pruebas VPS validadas; interpretación aceptada y coste individual conciliado de 25.128 nano-USD, un MCP correcto. Operations denegada antes de reservar: 4 lecturas de clave mostraron 216.480 frente a 241.608; único check no residual fallido: uso agregado. Ledger v6 cerrado/detenido, gasto 241.608 y hold histórico 1.500.000 intacto, reserva nueva cero. D.3.13 ensaya exclusivamente offline una separación de conciliación individual exacta y contador agregado eventualmente actualizado: inicio exacto, luego prefijos no regresivos de costes corroborados de la misma consulta, sin tolerancia ni desfase histórico. Descontar desfase del crédito restante conservando suelo de crédito, cap, hold, límites temporales y demás controles. No afirmar convergencia final sin nueva lectura; coincidencia exacta requerida antes de otro scope. 806/806 pruebas offline (32 nuevas), 15/15 escenarios (3 flujos completos y 12 rechazos). Sin nuevos POST/MCP reales, migración, cambio del runner real, VPS ni autorización de gasto; LIVE bloqueado. Persistencia real y auditoría terminal pendientes de D.3.14. Riesgo residual de coincidencia casual del agregado, ruta efectiva y máximo real de factura no verificados. [Guía](docs/experiments/F4_4D_3_13_DEFERRED_ECONOMICS.md).

## Agent sixth query 0.1.0 — F4.4D.3.12 — 2026-12-17
- D.3.11 autorizada para avanzar por el responsable; diagnóstico real de metadatos aún pendiente de confirmar antes de migrar o ejecutar. D.3.12 prepara v5→v6 con backup v5 y cinco diarios archivados, historial y triggers preservados, 216.480 nano-USD confirmados y 1.500.000 de reserva incierta histórica intacta. Sexto runner privado delegated-v1: 180 s autorización/scope, 60 s evidencia por etapa, 32 s de margen antes de marcar y enviar, 15 s por exchange. Integra hasta tres GET adicionales key, esperas 1/2/4 s, únicamente si el único fallo es consumo idéntico al checkpoint durable inmediatamente anterior de la consulta actual; primera etapa exige exactitud sin retry histórico. No reinicia plazos; revalida gate completo con uso exacto y timestamp original antes de reservar. Preserva cap 0,01 USD y reserva 0,0015 por etapa (hold anterior descontado en disponibilidad global/diaria/crédito); máximo seis POST/ cinco MCP. 774/774 pruebas offline (20 nuevas), runner simulado completo con retraso y convergencia, fallos persistentes, discrepancias adicionales y no repetición. No se ha accedido al VPS, migrado la base real, emitido nuevas inferencias ni autorizado gasto. Pendiente lectura real, migración manual, inspección y autorización TTY posterior. No hay garantía de coste máximo de factura, ruta exacta o límite preventivo de entrada.

## Agent metadata sync 0.1.0 — F4.4D.3.11 — 2026-12-17
- D.3.10 validada en VPS y ejecutada por responsable: v5, interpret aceptado y conciliado 28.872 nano-USD, un MCP correcto; operations bloqueada antes de reserva por metadata_denied tras tres GET. Duración 16,153 s; total confirmado 216.480, reserva histórica 1.500.000, nueva reserva cero, scope cerrado/detenido. Hipótesis de retraso del uso agregado de clave, no demostrada: no se retuvo comprobación concreta ni metadata original. D.3.11 añade diagnóstico read-only con checks nombrados, comparación exacta contra 216.480 (no 960), detalles acotados de tarifas y 3 GET opcionales; no recupera causa pasada. Ensayo de sincronización offline: hasta tres GET adicionales de clave con esperas 1/2/4 s, solamente si la única discrepancia es uso igual al checkpoint confirmado inmediatamente previo y todos los demás checks pasan; coincidencia exacta y margen de 32 s obligatorios, sin renovar frescura de 60 s ni autorización de 180 s. 754/754 pruebas offline (13 nuevas), 13/13 escenarios. Sin migración, cambios al runner real, nuevo permiso, POST/MCP reales ni LIVE. Pendiente diagnóstico VPS antes de decidir integración.

## Agent fifth query 0.1.0 — F4.4D.3.10 — 2026-12-17
- D.3.9 validada por el responsable. D.3.10 prepara migración v4→v5 sin gasto y runner privado delegated-v1 de quinto intento: backup v4, cuatro diarios archivados, triggers contra modificación/borrado de histórico (incluida conciliación genérica), verificación del histórico y reserva incierta de 1.500.000 nano-USD, gasto histórico 187.608, scope nuevo detenido. Reserva histórica cuenta contra presupuesto global, diario y crédito; no se declara cargo ni se libera. Nuevo permiso TTY específico, autorización 180 s medida desde observación manual, scope máximo 180 s, 60 s frescura por etapa mediante hasta 3 GET (key/model/endpoint), margen mínimo 32 s antes de marcar y reenviar al transporte, 15 s máximo por exchange. Sin cambio de cap local 0,01 USD y reserva 0,0015 por etapa; hasta 6 POST/5 MCP. 741/741 pruebas offline (18 nuevas), runner de seis etapas con mocks, bloqueo por tarifa/consumo/margen, no repetición y recuperación terminal verificados. No se ha accedido al VPS, ejecutado migración real, autorizado gasto ni habilitado LIVE. Pendiente inspección VPS y nueva autorización. Las condiciones del workspace deben mantenerse durante todo el permiso; no se garantiza máximo de factura, ruta exacta o límite preventivo de entrada.

## Agent timing rehearsal 0.1.0 — F4.4D.3.9 — 2026-12-17
- D.3.8 validada y cerrada por responsable como diagnóstico: coste real acumulado 187.608 nano-USD, uso agregado de clave igual (delta 0), Activity tres nuevos registros, reserva incierta de 1.500.000 sin ancla ni recuperación automática, scope v4 cerrado/detenido. Marcador groups a edad de evidencia 59,526066 s, margen máximo 0,473934 s; no se recuperó la excepción exacta. La conciliación de tres llamadas consumió 35,834 s frente a 3,358 s de marca a completion. D.3.9 offline: autorización y scope virtuales de 180 s, evidencia 60 s por etapa, admisión mínima de 32 s (dos exchanges de 15 s + margen 2 s), comprobación antes de marcar y antes de enviar en fixture; revisión realista de metadatos sintéticos mediante gate existente y consumo agregado exacto. Reserva histórica sintética inmutable computada contra límites global, diario y crédito; no se liquida. 723/723 pruebas offline (11 nuevas), 14/14 escenarios, éxito simulado 117,4 s virtuales con seis POST y cinco MCP ficticios. El perfil delegated-v1 permanece. No hay migración v5, cambios al runner real, nuevo permiso, POST/MCP reales ni LIVE. Pendiente VPS y diseño/verificación específica de migración, reloj durable y revalidación real antes de cualquier nuevo intento.

## Agent fourth diagnostics 0.1.0 — F4.4D.3.8 — 2026-12-17
- D.3.7 ejecutada: interpret, operations, tables aceptadas y conciliadas, tres MCP correctos (operación 450, tabla 59238); groups termina wire_post_failed sin completion registrada. 48,817 s desde inicio runner; cuatro marcadores no prueban cuatro POST recibidos. Coste confirmado 75.648 nano-USD, total histórico 187.608, reserva pendiente 1.500.000, scope v4 cerrado/detenido. D.3.8 añade diagnóstico read-only con tiempos durables, margen superior de frescura por marcador y comparación GET de uso agregado de clave, sin atribuir ni liquidar un cargo ambiguo. Permanece bloqueo: no migración, permiso nuevo, cambio de límites, POST, MCP ni LIVE. 712/712 pruebas offline (9 nuevas). Pendiente evidencia VPS/Activity y decisión posterior sobre separar vigencia de consentimiento, frescura tarifaria y tiempo total.

## Agent fourth query 0.1.0 — F4.4D.3.7 — 2026-12-17
- D.3.6 validada por el responsable. D.3.7 prepara un cuarto scope privado e independiente, perfil delegated-v1, con migración v3→v4 sin gasto (histórico 111.960 nano-USD, tres diarios archivados, reserva cero y bloqueo global intacto). 703/703 pruebas offline (23 nuevas); 23/23 escenarios delegated-v1. Runner integrado probado con transporte simulado, sin POST ni MCP reales. Requiere inspección VPS de scope fresh/stopped y autorización interactiva específica para una única consulta; máximo local 0,01 USD, reserva 0,0015 por etapa, hasta seis POST y cinco MCP, no máximo de factura garantizado. No repetir POST; recovery GET terminal si procede. Caducidad de autorización de 60 s puede interrumpir una consulta completa. Ruta exacta, metadatos residuales, tarifas adicionales y límite preventivo de entrada no garantizados.

## Agent delegated flow 0.1.0 — F4.4D.3.6 — 2026-12-17
- D.3.5 ejecutada por responsable: interpret completo, rechazo fixed_query_policy en dimensions y operation_queries, cero MCP, coste 43.992 nano-USD, conciliación automática, total 111.960, reserva cero y scope v3 cerrado/detenido. D.3.6 autorizada offline: perfil delegated-v1 separa intención/agregación y referencias LLM de búsquedas/dimensiones canónicas Python; mantiene validadores de contexto, semántica y economía y diagnóstico sin texto bruto. 680/680 offline (23 nuevas) y 23/23 escenarios. Pendiente VPS; sin permiso nuevo, migración, gasto ni LIVE.
- LLM Adapter 0.1.3: puntos de extensión; comportamiento legado intacto. Los tres esquemas de propuesta acotados solo en fixture, compilación validada al contrato anterior, no texto de búsqueda originado en modelo.

## Agent third query 0.1.0 — F4.4D.3.5 — 2026-12-17
- D.3.4 aceptada por el responsable (637 pruebas y 18 escenarios VPS, ledger detenido 67968/0 según confirmación). D.3.5: tercer scope privado preparado con migración v3/backup exclusivo y archivo del segundo diario, conservación y comprobación de los dos históricos, perfil semantic-v1, canonicalización Python de términos aprobados, consentimiento fresco independiente. 657/657 pruebas offline (20 nuevas) y 18/18 escenarios semánticos. Pendiente VPS y autorización terminal; sin migración real por el asistente, gasto ni LIVE.
- Comparador fijo 0.1.1 devuelve solo términos canónicos del conjunto Python hacia MCP; nueva inspección de los dos diarios archivados, veto de generaciones anteriores, recuperación exclusivamente terminal. Métodos anteriores siguen rechazando versión posterior.

## Agent semantic refinement 0.1.0 — F4.4D.3.4 — 2026-12-17
- D.3.3 ejecutada por el responsable: un POST interpret, abstención query_fields_missing antes de MCP, conciliación automática 33.216 nano-USD, acumulado 67.968, reserva 0, scope v2 closed/stopped. D.3.4 autorizada offline, perfil semantic-v1, diagnóstico de forma sin contenido bruto y equivalencias acotadas de la consulta fija; 637/637 pruebas (22 nuevas) y 18/18 escenarios ficticios. Pendiente VPS. No se habilita el perfil real, no se migra ni se crea otro permiso.
- LLM Adapter 0.1.2: perfil opcional, prompt por etapa, diagnóstico proyectado; política histórica de comparación y transporte económico intacta. Sin cambios de scope, schema o reglas de autorización.

## Agent second query 0.1.0 — F4.4D.3.3 — 2026-12-17
- D.3.2 aceptada por el responsable el 2026-12-17 (599/599 VPS, 16/16 escenarios, ledger 34752/0/detenido). D.3.3 — segundo scope privado preparado, 615/615 pruebas offline (16 nuevas); migración v2 con archivo íntegro del primer scope y backup exclusivo, consentimiento independiente y específico de metadatos residuales. Pendiente validación VPS y nueva autorización en terminal. Sin gasto por el asistente ni LIVE.
- Gate v2: comparación exacta de gasto acumulado de clave; perfil adaptado y retry GET acotado, nuevo informe privado, recuperación terminal, sin repetición POST. La política histórica permanece estricta.

## Agent metadata adaptation 0.1.0 — F4.4D.3.2 — 2026-12-17
- D.3.1 aceptada, diagnóstico real 628/130 nativos vs 220/130 normalizados, ledger 34752/0/detenido.
- Perfil fixture durable con alias completion exacto, max de dominios concordantes, política text-only de coste nativo y avisos por null sujetos a consentimiento ficticio; retry GET 404 acotado 2/4/8 s. Defaults reales intactos.
- 599/599 offline (22 nuevas), 16/16 escenarios. VPS pendiente; ningún nuevo scope productivo, pago o LIVE.

## Agent query diagnostics 0.1.0 — F4.4D.3.1
- D.3 abstención y conciliación terminal según responsable; total 34.752 nano-USD, reserva cero y stop.
- Diagnóstico de ledger cerrado solo lectura, GET de generación anclada, comparación de identidad/tokens/coste y estados desconocidos; traza acotada y preservación de código semántico previo al lookup.
- 577/577 offline (12 nuevas); evidencia VPS pendiente. Sin gasto, nueva autorización, cambio de política ni LIVE.

## Agent first query 0.1.0 — F4.4D.3 — 2026-12-16
- D.2B aceptada: 547/547 VPS y migración detenida confirmada por responsable.
- Runner privado fijo, consentimiento TTY, metadata y POST con misma clave en memoria, MCP pinneado, cierre irreversible y recuperación terminal GET. Resumen privado exclusivo.
- 565/565 offline (18 nuevas), 4/4 casos. Validación y autorización de ejecución VPS pendientes; sin consumo real por el asistente ni LIVE.

## Agent production gate 0.1.0 — F4.4D.2B — 2026-12-16
- D.2A aceptada por el responsable (532/532 VPS, 8/8 controles).
- Migración aditiva detenida con backup exclusivo y confirmación local, inspección de solo lectura, gate temporal y driver común D.1 con inyección MCP B; sin runner de pago.
- 547/547 offline (15 nuevas), 3/3 escenarios; VPS pendiente. Sin gasto, sin migración real por el asistente, sin LIVE ni merge a main.

## Agent Production Rehearsal 0.1.0 — F4.4D.2A
- D.1 aceptada 512/512 VPS, 18/18 escenarios.
- Copia privada de ledger legado mode=ro, ensayo de migración, revocación por stop administrativo y protección de reservas de ámbito frente a conciliación legada. Durable Query 0.1.2 y Agent Transport 0.1.1; TLS para GET de metadatos, sin POST real. 532/532 pruebas offline (20 nuevas), 8/8 comprobaciones. Pendiente VPS; no se migra ni autoriza ledger productivo.

## Agent Wire Integration 0.1.0 — F4.4D.1
- C.3C aceptada, 490/490 VPS y seis escenarios según responsable.
- Framing HTTP inyectado, gate durable de bytes exactos y POST único, GET acotado y flujo B structured con fixtures. C.2 0.1.3 y C.3C 0.1.1 amplían identidad y gate solo sintéticos. 512/512 pruebas offline (22 nuevas); 18/18 escenarios, VPS pendiente. Sin fábrica real, acceso a clave, migración ni gasto.

## Agent Durable Query 0.1.0 — F4.4C.3C
- C.3B aceptada tras 468/468 VPS y revisión de tres GET sin gasto; limitaciones documentadas.
- Migración y diario de consulta en copia sintética, ámbito de autorización único, exclusión y recuperación terminal. C.2 0.1.2 extrae inicialización y hooks de admisión/parada para reutilización offline. 490/490 pruebas (22 nuevas), 6/6 escenarios, pendiente VPS. Sin migración, ledger ni transporte real.

## Agent Live Readiness 0.1.0 — F4.4C.3B
- C.3A validada 451/451 VPS, 39/39 casos, ledger real bloqueado.
- Preflight de metadatos GET, demo offline, revisión de tarifas y límites; nunca autoriza inferencia. Diseño durable pendiente. 468/468 pruebas offline (17 nuevas); pendiente informe VPS.

## Agent Integrated Offline 0.1.0 — F4.4C.3A
- C.2 validada 441/441 VPS, cuatro casos y ledger intacto. Integración offline de propuesta, contabilidad y MCP ficticio; ancla de completion antes de semántica (Query Budget 0.1.1), puntos de inyección Python (Flow y MCP Population 0.1.1), sin liberar propuesta antes de conciliación. CLI anteriores mantienen comportamiento.
- 10 nuevas pruebas, 451/451 offline y 39/39 escenarios; sin red ni ledger real, C.3B y D pendientes. [Guía](docs/experiments/F4_4C_3_INTEGRATED_OFFLINE.md).

## Agent Query Budget 0.1.0 — F4.4C.2
- C.1 validada 414/414 VPS, demo y ledger intacto. Control multicall simulado en SQLite temporal, reserva/diario atómicos, tope acumulado, marcador único, coste corroborado exacto, stop y recuperación sin reanudación.
- 27 nuevas pruebas, 441/441 offline; cuatro casos (consulta completa, retraso, POST ambiguo, exceso). Pendiente VPS. No red ni ledger real, no prueba de coste máximo de factura. [Guía](docs/experiments/F4_4C_2_QUERY_BUDGET.md).

## Agent LLM Adapter 0.1.0 — F4.4C.1
- B cerrada: 392/392 VPS, cinco SUCCESS, población Madrid y cierre, ledger 960/0/detenido. Adaptador de propuestas offline, vistas de contexto 0.1.1, cuerpo JSON sin transporte, salida estructurada o función de propuesta única, pertenencia, identidad declarada, consumo único, límites.
- 22 nuevas pruebas, 414/414 offline; demo 12 válidas/8 rechazadas. Pendiente VPS. Sin LLM real ni MCP ni ledger; no verifica factura ni ruta exacta. [Guía](docs/experiments/F4_4C_1_LLM_ADAPTER.md).

## Agent MCP Population 0.1.0 — F4.4B
- A validada: 378/378 VPS, inventario y hashes de cinco herramientas revisados. Consulta fija de población Comunidad de Madrid 2025-01-01, esquema pin, propuestas Python, IDs descubiertos, filtros trazables y evidencia específica; máximo cinco herramientas, sin LLM ni ledger.
- 14 nuevas pruebas, 392/392 offline; reproducción exacta histórica sin red. Sin LIVE, pendiente prueba VPS y aceptación B. [Guía](docs/experiments/F4_4B_MCP_POPULATION.md).

## Agent MCP Inventory 0.1.0 — F4.4A
- F4.3 cerrada: 370/370 VPS, 32/32 escenarios, ledger 960/0/detenido. Inventario MCP fijo initialize/tools/list, snapshot privado después del cierre y hashes de esquemas, sin tools/call ni LLM ni ledger.
- 8 pruebas nuevas, 378/378 offline. Pendiente VPS y revisión de esquemas; no afirma compatibilidad funcional ni habilita LIVE. [Plan](docs/experiments/F4_4_IMPLEMENTATION_PLAN.md).

## Agent Offline Flow 0.1.0 — F4.3C
- B validada: 347/347 VPS, demo y ledger intacto. Flujo serial con LLM/MCP ficticios, contratos y contexto, diagnóstico, validación estricta de observación sintética y respuesta desde evidencia, abstenciones y guardas de límites/cierre.
- 23 pruebas nuevas: 370/370 offline y 32/32 escenarios esperados. Sin llamadas reales ni ledger; pendiente validación VPS y cierre F4.3. [Guía](docs/experiments/F4_3C_OFFLINE_FLOW.md).

## Agent Context 0.1.0 — F4.3B
- A validada: 314/314 pruebas VPS, demo y ledger intacto. Contexto serial, referencias locales, scope revisado, pertenencia y cobertura, plan de filtros desde FK_Variable e Id del mismo objeto; admisión de evidencia ficticia y referencias de cálculo.
- 33 pruebas nuevas, 347/347 offline; pendiente VPS. Sin despacho, red, presupuesto ni renderizado de respuesta. [Guía](docs/experiments/F4_3B_CONTEXT.md).

## Agent Contracts 0.1.0 — F4.3A
- F4.2 cerrada y aceptada por responsable el 2026-12-15: 272/272 VPS, conciliación confirmada con limitaciones y presupuesto detenido.
- Seis esquemas estrictos, validación JSON acotada y recepción de propuestas estructuradas o función de propuesta única, sin ejecución. 42 pruebas nuevas, 314/314 offline. Pendiente VPS, referencias contextuales y herramientas ficticias; sin red ni ledger real.

## First Call Recovery 0.1.0 — F4.2C.3
- Primera inferencia y 259/259 pruebas VPS comunicadas; GET de generación 404 inicial, coste corroborado posteriormente. CLI de recuperación específica: GET y conciliación con evidencia privada separada; stop permanece activo, nunca POST.
- 13 pruebas nuevas, 272/272 offline; conciliación VPS pendiente. [Guía](docs/experiments/F4_2C_3_RECONCILIATION.md).

## First Live Probe 0.1.0 — F4.2C.3
- Responsable valida C.2: 235/235 VPS, simulación y ledger real intacto, autoriza una llamada real y acepta riesgo residual. CLI privada interactiva, comprobación fresca, TLS, marcador y journal privado durables, presupuesto single-use; máximo 3 GET generación ante 404, ningún reintento POST.
- 24 pruebas nuevas, 259/259 offline; primera ejecución VPS y conciliación real aún pendientes. Sin LIVE público. [Guía](docs/experiments/F4_2C_3_FIRST_REAL_CALL.md).

## First Call Protocol 0.1.0 — F4.2C.2
- C.1: 193/193 VPS comunicadas; avance offline autorizado. Protocolo fijo con conexión inyectada, conciliación por ID/coste, reserva single-use y guard de despacho; simulación sin red ni ledger real.
- 42 pruebas nuevas, 235/235 ejecutadas offline. Sin inferencia, sin autorización de gasto; quedan validación VPS y condiciones C.3. [Guía](docs/experiments/F4_2C_2_FIRST_CALL_PROTOCOL.md).

## First-call readiness 0.1.0 — F4.2C.1
- B.3 aceptada: 179/179 pruebas VPS y 4/4 intentos.
- Diagnóstico GET fijo de clave y ruta candidata; distingue campos de precio ausentes/null/inválidos, comprueba tope, caducidad, coincidencia de ruta y caps propuestos. Saldo global y máximo completo no verificados, despacho siempre bloqueado.
- 193/193 pruebas offline (179 previas + 14 nuevas). Pendientes diagnóstico VPS, aceptación de método de evidencia, implementación de transporte y autorización explícita de pago.

## OpenRouter Explorer 0.4.0 — F4.2B.3 consola offline
- Aceptación B.2: 159 pruebas VPS y 15/15 escenarios idénticos.
- Modo --simulate excluyente del modo GET: ask, scenario, dry-run, stats y save; reservas y parada acumuladas por sesión, sin texto de preguntas en registros/historial.
- 179/179 pruebas offline (159 previas + 20 nuevas); resultados B.2 conservados; validación VPS pendiente. Sin inferencias reales.

## OpenRouter Simulator 0.1.0 — F4.2B.2 offline
- Aceptación B.1 para el modelo ensayado, 15/15 rutas y estimaciones verificadas.
- 15 escenarios de reserva, conciliación, error con cargo conocido/desconocido, agotamiento, exceso y parada. SQLite temporal aislado, sin clave ni HTTP, Explorer 0.3.0 intacto.
- 159/159 pruebas offline (143 previas + 16 nuevas); validación VPS pendiente. Sin inferencia real ni inicio B.3/C.

## OpenRouter Explorer 0.3.0 — F4.2B.1 proveedores
- GET acotado de endpoints por ID exacto; metadatos por ruta, precios, crédito de clave y dry-run diagnóstico sin reserva. No inferencia, no saldo global verificado.
- 143/143 pruebas offline (132 previas + 11 nuevas); validación real en VPS pendiente.

## OpenRouter Explorer 0.2.1 — corrección de arranque
- TerminalEditor acepta callback opcional complete y conserva comportamiento MCP por defecto. Modo básico no instancia editor. Corrige TypeError comunicado en VPS.
- Tres pruebas de regresión de constructor y arranque; 132 pruebas esperadas, pendientes de ejecución.

## OpenRouter Explorer 0.2.0 — F4.2A análisis de catálogo
- VPS 0.1.2 recupera 434 modelos según evidencia comunicada; validación completa anterior pendiente.
- Ordenación, filtros, estimación de tokens, comparación, páginas configurables, exportación privada CSV/JSON y editor compartido con autocompletado específico. Sin inferencia.
- 14 pruebas nuevas, 129 esperadas; pendientes de ejecución.

## OpenRouter Explorer 0.1.2 — F4.2A cobertura
- Evidencia VPS dev anterior: 434 recibidos, 409 aceptados, 25 IDs descartados, sin duplicados ni entradas inválidas. Cinco ejemplos de longitud normal sin caracteres inesperados apuntan a restricción inicial del patrón.
- Admitir el mismo alfabeto seguro en todas las posiciones, conservar límites y exclusión de controles; diagnóstico de primer código Unicode. Dos pruebas adicionales (115 esperadas), pendientes de validación.

## OpenRouter Explorer 0.1.1 — F4.2A corrección
- Ante Invalid model ID comunicado en VPS, ampliar formato seguro y aislar entradas inválidas y duplicadas; diagnóstico explícito de catálogo parcial, sin imprimir cadenas anómalas. No se conoce el ID real causante. Tres pruebas adicionales (113 esperadas), pendientes de ejecución.

## OpenRouter Explorer 0.1.0 — F4.2A
- Cliente GET privado de clave y catálogo, búsqueda, paginación, candidatos y selección local. Sin inferencia, persistencia ni clave administrativa; saldo global desconocido.
- 14 pruebas nuevas, 110 esperadas. Validación pendiente.

## Aceptación F4.1 — 2026-12-12
- El responsable comunica validación correcta de las pruebas, simulaciones local/VPS, estado sin gasto/reservas y versión 0.4.0.dev2. Cierre offline aceptado; autoriza F4.2A solo lectura. Sin inferencia.

## Backend 0.4.0.dev2 — F4.1 controles offline
- Aceptación comunicada de dev1: 77/77 y lectura privada VPS correcta.
- Coste máximo con aritmética exacta, saldo conservador de clave y cuenta, caducidad de evidencia, dry-run sin reserva, stop persistente y comprobación previa al envío.
- 19 pruebas nuevas; pendientes de ejecución. Sin cliente HTTP, tarifas reales, consultas de saldo reales ni gasto.

## Backend 0.4.0.dev1 — F4.1 parcial
- Lectura privada de clave, reservas SQLite atómicas, conciliación y bloqueo conservador; 12 pruebas nuevas pendientes de ejecución.
- Sin transporte HTTP ni pago; límites de consulta aún no aplicados.

## MCP Explorer v0.1.1 — Consolidación estable aceptada (2026-11-30)
- Promoción de versión desde 0.1.1.dev2, ya aceptada; no cambia el comportamiento ni añade dependencias.
- El responsable confirma 65/65 pruebas automatizadas y 7/7 comprobaciones finales; acepta cierre F3 con sus limitaciones y autoriza integración fast-forward en main y etiqueta v0.1.1. F4 no iniciada.

## F3.9.3 — Diseño aprobado (2026-11-30)
- Cinco documentos de arquitectura, estados, contratos, contexto y plan F4 aceptados por el responsable (5/5, sin observaciones).
- Sin cambios de código ni versión; F4 no iniciada. Pendiente consolidación estable y cierre F3.

## MCP Explorer v0.1.1.dev2 — F3.9.2C (aceptada el 2026-11-30)
- Diagnóstico derivado de errores, truncamientos, cobertura y canales; estados exclusivos y señales independientes.
- stats, diagnose y replay list/preview/N exclusivamente locales; replay N solo muestra un comando para copia manual en otra sesión con prerrequisitos comprobados. No importa ni ejecuta exportaciones.
- Métricas separadas de llamadas y protocolo, series y observaciones, bytes JSON y latencias. Exportaciones originales intactas.
- Sin dependencias nuevas. El responsable comunica 65/65 pruebas offline en 0,229 s y 8/8 comprobaciones visuales VPS, sin incidencias. EXP-009 completado según la evidencia comunicada; se acepta F3.9.2C. No se inicia F3.9.3 ni F4.

## MCP Explorer v0.1.1.dev1 — F3.9.2B (aceptada el 2026-11-30)
- Resumen parcial por herramienta INE, comparación de canales, avisos de error funcional y truncamiento, recuento separado de series y observaciones.
- last, last full, session, next, prev, page N y page size N (1–100; 20 por defecto). Navegación local, originales intactos.
- Sin dependencias nuevas. El responsable comunica 46/46 pruebas offline en 0,340 s y 8/8 comprobaciones visuales en VPS, sin incidencias. Se acepta F3.9.2B. Diagnóstico sistemático y replay pendientes de F3.9.2C; sin inicio de F4 ni merge a main.

## MCP Explorer v0.1.1.dev0 — F3.9.2A (aceptada el 2026-11-30)
- Editor asíncrono Linux con biblioteca estándar, historial en memoria, edición, autocompletado de nombres descubiertos y restauración de terminal.
- Persistencia opt-in limitada a comandos sin argumentos; borrado explícito. Lector básico disponible.
- El responsable comunica 35/35 pruebas offline en 0,225 s y 16/16 comprobaciones funcionales VPS, sin incidencias. Se acepta F3.9.2A. Sin dependencias nuevas ni cambios del entorno oficial u OpenRouter.

## F3.9.1 — 2026-11-30 — Consolidación documental (Explorer v0.1.0)
- F3.8 realizada según el responsable; análisis offline de 17 exportaciones privadas, 3 sesiones, 67 operaciones y 32 llamadas estadísticas únicas. Se contrastan ocho experimentos, sin nuevas consultas reales.
- Informe, peticiones exactas, inventario SHA-256, 36 hallazgos con IDs propios y requisitos verificables del futuro backend. Ratificación posterior: catálogo oficial de 36 hallazgos aceptado sin reconstruir H-001–H-048; etiquetas A–H contrastadas con los JSON.
- Documentados 11 errores funcionales con isError=false, discrepancia acotada del paso 1 en EXP-007, truncamiento EPA y 22,203046 s acumulados en EXP-008; limitaciones de unidad, entorno, cierre y memoria explícitas.
- Ratificación documental: EXP-007 conserva ocho pruebas diseñadas y diez ejecuciones (C tres veces), sin discrepancias entre correspondencias y JSON; se mantiene la discrepancia del servidor en D. EPA 9,11 % según definición ratificada, preservando Tasas; R-10 impide generalizar a cualquier tasa. Persistencia/navegación y descarga documentadas como validaciones manuales comunicadas; pruebas sistemáticas de memoria/concurrencia/ciclo de vida/cierre aplazadas a F4. F3.9.1 completada y validada por el responsable el 2026-11-30.
- Backlog v0.1.1 para F3.9.2 y preparación F3.9.3 registradas, sin implementación. Actualizados estado, arquitectura y decisiones; originales y notas locales excluidos de Git.
- Explorador, frontend, pruebas funcionales y seguridad sin modificaciones; sin acceso al VPS, dependencias nuevas ni OpenRouter. Documentación completada y validada por el responsable el 2026-11-30; commit y push autorizados únicamente en f3-mcp-explorer. F3 abierta, F4 no iniciada y F3.9.2 sin iniciar; sin merge a main.

## MCP Explorer v0.1.0 — 2026-11-30 — F3.5
- Cliente experimental Python/asyncio con SDK oficial MCP stdio, un subproceso y una sesión persistente; sin LLM ni servicios de pago.
- Consola en español: descubrimiento paginado, esquemas, recursos, llamadas JSON, historial y exportación privada explícita.
- Registro completo de inicialización, resultados estructurados, errores MCP/comunicación, fechas UTC, commit y latencias; timeout configurable y cierre mediante contextos del SDK.
- 26 pruebas unitarias offline con mocks superadas; guía de ejecución y lista de validación manual en experiments/README.md.
- Sin dependencias nuevas, acceso al VPS, integración real ni mediciones de memoria. Compatibilidad efectiva con la instalación oficial pendiente de comprobación manual. No se avanza a F3.6 ni se fusiona con main.

## v0.1.0 — 2026-11-28 — F1
- Prototipo estático responsive, tres consultas ficticias, inspector de cinco herramientas y exportación CSV/JSON.
- LIVE bloqueado; CSP sin conexiones externas; gráficos HTML nativos.
- Workflow Pages para main y guía de validación; pruebas de navegador y despliegue pendientes.
- F0 aprobada por el responsable.

## v0.0.1 — 2026-11-27 — F0
- Plan, arquitectura, decisiones y modelo de amenazas iniciales.
- Cloudflare Tunnel elegido; Quick Tunnel temporal sin dominio; HTTP JSON.
- Entornos virtuales y systemd, opción Docker futura.
- Plantilla de configuración sin secretos y reglas para agentes.
- Sin código de ejecución, despliegue, cambios VPS ni llamadas OpenRouter. Validación documental pendiente del responsable.
