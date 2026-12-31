# Plan inicial — v0.0.1

## Objetivo
Responder preguntas estadísticas en castellano mediante el MCP oficial del INE y un LLM de OpenRouter, con datos, fuentes, filtros, gráficos, cálculos deterministas e inspector de llamadas reales. Ejemplo educativo reproducible de agentes y seguridad. Inicialmente empleo, población y precios; comprobar cobertura antes de prometer respuestas.

## Alcance
DEMO público estático, ejemplos simulados identificados hasta disponer de registros reales anonimizados; LIVE autenticado y limitado; ADMIN solo mediante SSH. Frontend HTML/CSS/JS y Plotly; backend FastAPI/Uvicorn, SDK MCP stdio, HTTPX, SQLite, uv, systemd. Cloudflare Tunnel: Quick Tunnel temporal sin dominio, después decidir dominio y túnel permanente. HTTP JSON sin SSE inicialmente. Docker opcional futuro.

## Fases
| Fase | Versión | Entregable y aceptación |
|---|---|---|
| F0 | 0.0.1 | Documentos, decisiones y amenazas; revisión del responsable |
| F1 | 0.1.0 | Pages, interfaz tres columnas responsive, ejemplos etiquetados; DEMO funciona sin VPS |
| F2 | 0.2.0 | Inventario CPU/RAM/disco/SO/servicios/puertos, acceso de recuperación, usuario dedicado; ninguna interrupción a servicios existentes |
| F3 | 0.3.0 | MCP oficial fijado a versión/commit, cliente stdio, consulta real trazable; medir RAM y latencia |
| F4 | 0.4.0 | Clave OpenRouter dedicada y limitada, modelo con tool calling; llamada privada y coste medido |
| F5 | 0.5.0 | Agente con validación de herramientas, cálculos, límites y abstención; consulta real completa |
| F6 | 0.6.0 | Autenticación, cuotas, CORS, túnel temporal y pruebas negativas antes de LIVE; acceso autorizado funciona y directo no autorizado falla |
| F7 | 0.7.0 | Gráficos, tablas, CSV/JSON, fuentes, inspector y métricas reproducibles |
| F8 | 0.8.0 | Evaluación funcional, abuso, seguridad, rendimiento, costes; registrar resultados y fallos |
| F9 | 1.0.0 | Tutorial reproducible, ejemplos reales revisados, documentación, licencia y publicación; decidir dominio estable antes de servicio permanente |

Cada fase requiere pruebas, CHANGELOG y aprobación explícita antes de avanzar. No modificar VPS ni usar OpenRouter en F0/F1.

## Evaluación inicial
Preguntas: población de España; último paro; IPC cinco años; comparación Madrid/Andalucía; mayores de 65; crecimiento desde 2015; desempleo por sexo; envejecimiento y despoblación (sin inferir causalidad); inflación 2040 (incertidumbre); población de Marte (fuera de alcance). Validar contra tablas originales y guardar fecha, filtros y unidades. Medir exactitud numérica/semántica, trazabilidad, abstención, llamadas MCP/LLM, tokens, coste, latencia y pico RAM. Probar aislamiento de usuarios, fallos y límites; ver modelo de seguridad.

## Pendientes

### Seguimiento de F3 — 2026-11-30

Cliente experimental MCP Explorer v0.1.0 en `f3-mcp-explorer`. F0/F1 y preparación mínima del VPS validadas según el responsable. La [guía F3.5](../experiments/README.md) conserva las instrucciones originales; el estado posterior se recoge en la [evaluación F3.9.1](experiments/F3_MCP_EVALUATION.md).

| Etapa | Estado y siguiente validación |
|---|---|
| F3.5 | Cliente implementado; 26 pruebas unitarias offline registradas en su entrega. No se reejecutan como parte de la consolidación documental |
| F3.8 | Evaluación manual completada según el responsable; ocho experimentos respaldados por 17 exportaciones, con una discrepancia observada en EXP-007. Correspondencia A–H ratificada y contrastada: ocho pruebas diseñadas, diez ejecuciones; discrepancia del servidor en D conservada |
| F3.9.1 | Completada y validada por el responsable el 2026-11-30: informe, inventario, peticiones, hallazgos, requisitos y backlog aceptados; commit y push autorizados en f3-mcp-explorer. Análisis offline sin cambiar el explorador |
| F3.9.2 | F3.9.2A v0.1.1.dev0 aceptada el 2026-11-30 (35/35 offline, 16/16 VPS); B v0.1.1.dev1 aceptada el 2026-11-30 (46/46 offline, 8/8 visuales VPS); C v0.1.1.dev2 aceptada el 2026-11-30 (65/65 offline, 8/8 visuales VPS, EXP-009): [backlog](experiments/F3_EXPLORER_BACKLOG.md) |
| F3.9.3 | Diseño completado y aprobado 2026-11-30 (5/5); [orquestador](experiments/F3_ORCHESTRATOR_DESIGN.md), [plan F4](experiments/F4_IMPLEMENTATION_PLAN.md); sin iniciar integración |
| F4 | Integración OpenRouter no iniciada; requiere autorización específica antes de usar servicios de pago |

**Registro histórico del cierre parcial F3.9.1 (no era cierre de F3).** El responsable adopta los 36 hallazgos oficiales sin reconstruir H-001–H-048 y ratifica EXP-007, la interpretación EPA y las validaciones manuales de persistencia/navegación. Las pruebas sistemáticas de memoria, concurrencia, ciclo de vida y cierre de procesos se aplazan a F4 como limitación aceptada de F3.9.1. El responsable acepta F3.9.1 con sus limitaciones y autoriza exclusivamente su commit y push en `f3-mcp-explorer`. El contraste estadístico externo sigue pendiente y F4 no se inicia. No se autoriza acceso remoto, despliegue, cambios de seguridad o merge a main. El cierre documental no inició F3.9.2 ni F3.9.3. Posteriormente el responsable autorizó y aceptó F3.9.2A; F3.9.2B autorizada, implementada y aceptada; este cierre exclusivamente documental no inicia F3.9.2C. C y F3.9.3 requieren sus respectivas validaciones y autorizaciones.

### Pendientes generales originales

Inventario VPS, versión de cloudflared y compatibilidad de autenticación/CORS entre orígenes, cobertura y consumo MCP, modelo y precios OpenRouter, licencia, decisión de dominio. Los límites son hipótesis iniciales, no garantías ni mediciones.

F3.9.2C autorizada, implementada y aceptada el 2026-11-30. F3.9.2 completa; [registro de aceptación](experiments/F3_9_2C_VALIDATION.md). Este cierre documental no inicia F3.9.3 ni F4 y no consolida aún la versión estable 0.1.1. F3 sigue abierta.

F3.9.3 aceptada por el responsable el 2026-11-30; autorización de commit documental en f3-mcp-explorer. Pendientes consolidación Explorer 0.1.1 estable, cierre F3 y merge autorizado. F4 no iniciada.

Consolidación estable autorizada: versión Explorer 0.1.1 preparada sin cambios funcionales; [validación final](experiments/F3_RELEASE_VALIDATION.md) pendiente. No cerrar F3, fusionar ni etiquetar hasta superar la puerta de aceptación. F4 requiere autorización independiente.

## Cierre F3 — 2026-11-30

F3 completada y aceptada por el responsable con 65/65 pruebas automatizadas y 7/7 comprobaciones finales de Explorer 0.1.1, nueve experimentos y diseño F3.9.3 aprobado. [Registro final](experiments/F3_RELEASE_VALIDATION.md). Las restricciones de merge de cierres parciales anteriores quedan sustituidas por la autorización expresa de integración final en main y etiqueta v0.1.1. Las pruebas sistemáticas aplazadas a F4 y el contraste estadístico externo permanecen pendientes. F4 no iniciada ni autorizada por este cierre.

## F4.1 en curso — 2026-12-12
Preparación inicial confirmada 4/4 por responsable. [Seguridad offline](experiments/F4_1_SECURITY.md), entrega parcial 0.4.0.dev1; pruebas pendientes y controles de transporte/consulta por completar antes de primera llamada real. Sin inicio F4.2.

F4.1 dev2: responsable confirma 77/77 y lectura privada VPS; implementados controles offline de coste, saldo suministrado, dry-run y parada persistente. Pendiente validar 96 pruebas esperadas y simulación. F4.2 requerirá cliente y comprobaciones reales de proveedor antes de autorizar gasto. Sin merge ni acceso VPS del agente.

F4.1 offline aceptada el 2026-12-12 por el responsable (96/96, simulaciones local/VPS, estado inicial y versión). Autorizada F4.2A solo lectura; no se autoriza inferencia ni se da por probado transporte de pago.

F4.2A implementada, Explorer 0.1.0 solo lectura, [guía](experiments/F4_2A_OPENROUTER_EXPLORER.md). Pendiente validación offline y VPS. F4.2B/C no iniciadas; saldo global requiere solución de evidencia antes de gasto.

F4.2A ampliación autorizada: 0.1.2 recupera 434 filas en VPS según responsable; 0.2.0 añade análisis local y exportación privada. Validación acumulada pendiente (129 pruebas esperadas y comandos). No iniciar F4.2B/C ni gasto.

F4.2A aceptada funcionalmente por el responsable (Explorer 0.2.1, 132 pruebas comunicadas en VPS y exportación de catálogo); 132/132 reproducidas offline. F4.2B.1 autorizada el 2026-12-15 e implementada en 0.3.0, 143/143 offline. [Validación de rutas](experiments/F4_2B_1_PROVIDER_METADATA.md). Pendiente comprobación en VPS; sin inicio de F4.2B.2 ni inferencia.

F4.2B.1 aceptada para el modelo ensayado el 2026-12-15: evidencia VPS de 15/15 rutas, 14 candidatas, estimaciones correctas, dry-run bloqueado. F4.2B.2 autorizada e implementada, simulador 0.1.0 independiente, 159/159 pruebas offline y 15 escenarios ficticios; [guía](experiments/F4_2B_2_SIMULATION.md). Pendiente validación VPS y aceptación. Sin pago ni inicio B.3/C.

F4.2B.2 aceptada el 2026-12-15 (159/159 pruebas VPS y 15/15 escenarios idénticos a reproducción local). F4.2B.3 autorizada e implementada, Explorer 0.4.0 con modo offline --simulate, consola ask/dry-run/stats/save y presupuesto ficticio acumulado. 179/179 offline. [Guía](experiments/F4_2B_3_SIMULATION_CONSOLE.md). Pendiente validación VPS y aceptación; F4.2C no iniciada, sin pago.

F4.2B.3 aceptada el 2026-12-15 (179/179 pruebas VPS, 4/4 intentos esperados contrastados y exportación privada). F4.2C autorizada para preparación; C.1 diagnóstico solo GET 0.1.0, 193/193 offline. [Guía](experiments/F4_2C_1_FIRST_CALL_READINESS.md). C.2 transporte/conciliación offline y C.3 llamada real pendientes. Requiere evidencia, validación y autorización explícita de importe antes de pago.

F4.2C.1: 193/193 pruebas VPS comunicadas; saldo global de 5 USD y auto-topup apagado observados en captura; verificación BYOK integral y condiciones frescas pendientes. Responsable autoriza avanzar C.2 el 2026-12-15. C.2 0.1.0 implementa protocolo y conciliación con fixtures; 235/235 offline. [Guía](experiments/F4_2C_2_FIRST_CALL_PROTOCOL.md). Sin pago, pendiente validación VPS y C.3 con autorización separada.

F4.2C.2 aceptada el 2026-12-15 (235/235 VPS, simulación y estado ledger real intacto). El responsable autoriza una única inferencia C.3 y acepta el riesgo residual de la reserva de 0,01 USD (no máxima facturación). CLI privada 0.1.0, 259/259 pruebas offline. [Procedimiento](experiments/F4_2C_3_FIRST_REAL_CALL.md). Pendiente ejecución por responsable, verificación de coste, latencia y Activity. Sin acceso VPS del agente ni apertura LIVE.

F4.2C.3: 259/259 VPS, una inferencia real comunicada; coste corroborado posteriormente mediante GET tras 404 inicial; reserva retenida con stop. Recuperación específica sin POST preparada, 272/272 offline. [Registro](experiments/F4_2C_3_RECONCILIATION.md). Pendiente ejecutar conciliación, sin reactivar el ledger ni iniciar F4.3.

F4.2 cerrada y aceptada el 2026-12-15 (272/272 VPS, conciliación 960 nano-USD, reserva cero y stop activo), con limitaciones sobre respuesta, identidad y ruta. [Cierre](experiments/F4_2_RELEASE_VALIDATION.md). Responsable autoriza F4.3 offline. F4.3A 0.1.0 implementa seis contratos, JSON Schema y recepción de propuestas estructuradas/tool calling sin ejecución; 314/314 offline. [Guía](experiments/F4_3A_CONTRACTS.md). Pendiente validación VPS y aceptación A; B/C aún no iniciadas. Presupuesto permanece bloqueado.

F4.3A validada (314/314 VPS, demo 12 válidas/6 rechazadas, ledger 960/0/detenido). F4.3B 0.1.0 implementa contexto por consulta, pertenencia, secuencia de cargas/selecciones y plan de filtros desde objetos proyectados. 347/347 pruebas offline. [Guía](experiments/F4_3B_CONTEXT.md). Pendiente VPS y aceptación B; C no iniciada, sin LLM/MCP real.

F4.3B validada (347/347 VPS, tres filtros/tres rechazos y ledger intacto). Responsable autoriza F4.3C; flujo fijo LLM/MCP ficticio, 370/370 pruebas offline, 32/32 escenarios, respuesta determinista desde evidencia ficticia y abstención ante errores. [Guía](experiments/F4_3C_OFFLINE_FLOW.md). Pendiente VPS y cierre F4.3. Sin llamadas reales, sin reactivar presupuesto y sin iniciar F4.4.

F4.3 cerrada y aceptada el 2026-12-15: 370/370 VPS, demo 32/32, evidencia ficticia y ledger intacto. [Cierre](experiments/F4_3_RELEASE_VALIDATION.md). F4.4A preparada: inventario de metadatos sin tools/call ni LLM; 378/378 offline, pendiente VPS. [Plan F4.4](experiments/F4_4_IMPLEMENTATION_PLAN.md). B/C/D pendientes y separadas por aceptación; presupuesto detenido.

F4.4A validada (378/378 VPS, inventario completo, esquemas revisados, ledger intacto). F4.4B prepara un recorrido fijo real MCP, cinco llamadas máximo, propuestas Python, sin LLM ni presupuesto. 392/392 offline, reproducción histórica exacta; pendiente ejecutar VPS. [Guía](experiments/F4_4B_MCP_POPULATION.md). C/D pendientes.

F4.4B cerrada y aceptada por responsable: 392/392 VPS, cinco SUCCESS MCP y 7.113.886 Personas definitivas, ledger 960/0/detenido. Autoriza F4.4C offline. C.1 adaptador de propuestas 0.1.0, 414/414 offline, dos formatos, sin transporte ni ledger; pendiente VPS. [Guía](experiments/F4_4C_1_LLM_ADAPTER.md). C.2/C.3/D pendientes; no reactivar presupuesto.

F4.4C.1 validada por el responsable (414/414 VPS, 12 propuestas válidas/8 rechazos y ledger intacto). C.2 0.1.0 prepara protocolo económico con base temporal, seis reservas/liquidaciones, cotas acumuladas, marcador único, evidencia y conciliación tardía sin reanudar; 441/441 offline, pendiente VPS. [Guía](experiments/F4_4C_2_QUERY_BUDGET.md). C.3/D pendientes; stop real activo.

F4.4C.2 validada por el responsable (441/441 VPS, cuatro casos y ledger 960/0/detenido). C.3A 0.1.0 enlaza adaptador, contabilidad temporal y MCP ficticio; 451/451 offline, 39/39 escenarios (siete económicos), sin red. [Guía](experiments/F4_4C_3_INTEGRATED_OFFLINE.md). C.3B preflight/diseño de activación pendiente, D no autorizada; stop real activo.

F4.4C.3A validada (451/451 VPS, 39/39 escenarios, ledger 960/0/detenido). C.3B 0.1.0 prepara [revisión de solo lectura](experiments/F4_4C_3B_READINESS.md), 468/468 offline. Pendiente informe de metadatos VPS y materialización del diseño durable; D no autorizada.

F4.4C.3B cerrada y aceptada (468/468 VPS, tres GET únicamente, ledger 960/0/detenido, límite de entrada y tarifas extra incompletos). F4.4C.3C [ensayo durable](experiments/F4_4C_3C_DURABLE_QUERY.md) 0.1.0, 490/490 offline, seis escenarios. No migra ni usa el ledger real; D pendiente de nueva autorización e integración real.

F4.4C.3C aceptada (490/490 VPS, 6/6 escenarios y ledger 960/0/detenido, según confirmación del responsable). F4.4D.1 [protocolo HTTP integrado offline](experiments/F4_4D_1_WIRE_INTEGRATION.md), 512/512 offline, 18/18 escenarios. Pendiente VPS y aceptación; sin transporte real ni migración productiva. D.2/D.3 requieren autorización separada.

F4.4D.1 aceptada (512/512 VPS, 18/18 escenarios, ledger 960/0/detenido). D.2A [ensayo sobre copia real de solo lectura y metadatos GET](experiments/F4_4D_2A_PRODUCTION_REHEARSAL.md) 0.1.0, 532/532 offline, 8/8 comprobaciones. Pendiente VPS; D.2B diseño/implementación de integración y autorización productiva, D.3 ejecución explícita. Sin migración real ni gasto.

F4.4D.2A aceptada (532/532 VPS, 8/8 controles). D.2B [gate productivo y migración detenida](experiments/F4_4D_2B_PRODUCTION_GATE.md) 0.1.0, 547/547 offline, 3/3 escenarios. Migración solo por confirmación local explícita sin gasto, pendiente VPS; D.3 requiere runner autorizado y aceptación nueva.

F4.4D.2B cerrada (547/547 VPS, migración v1 fresh/stopped, 960/0/detenido, según responsable). D.3 [primera consulta integrada privada](experiments/F4_4D_3_FIRST_QUERY.md) preparada, 565/565 offline y 4/4 casos. Ejecución por responsable con autorización local específica y riesgo residual, aún no realizada. No LIVE.

D.3: primer POST interpret autorizado por responsable, lookup fallido, abstención y recuperación terminal conciliada (33.792 nano-USD, acumulado 34.752, reserva 0, stop; cero tools/call). D.3 sigue abierta. D.3.1 [diagnóstico y ajuste](experiments/F4_4D_3_1_DIAGNOSTICS.md) 0.1.0, 577/577 offline. Solo lectura/GET y trazabilidad, sin relajación de gates ni nuevo POST; evidencia real pendiente.

D.3.1 aceptada (577/577 VPS, 628/130 completion y nativos frente a 220/130 normalizados, ledger 34752/0/detenido). D.3.2 [adaptación de metadatos](experiments/F4_4D_3_2_METADATA_ADAPTATION.md) 0.1.0 preparada, 599/599 offline, 16/16 escenarios; perfil acotado offline y riesgo residual explícito de null, política real anterior intacta. D.3.3 requiere nuevo permiso y aprobación, sin LIVE.


D.3.2 aceptada por el responsable el 2026-12-17 (599/599 VPS, 16/16 escenarios, ledger 34752/0/detenido). D.3.3 — segundo scope privado preparado, 615/615 pruebas offline (16 nuevas); migración v2 con archivo íntegro del primer scope y backup exclusivo, consentimiento independiente y específico de metadatos residuales. Pendiente validación VPS y nueva autorización en terminal. Sin gasto por el asistente ni LIVE. [Guía](experiments/F4_4D_3_3_SECOND_QUERY.md).


D.3.3 ejecutada por el responsable: un POST interpret, abstención query_fields_missing antes de MCP, conciliación automática 33.216 nano-USD, acumulado 67.968, reserva 0, scope v2 closed/stopped. D.3.4 autorizada offline, perfil semantic-v1, diagnóstico de forma sin contenido bruto y equivalencias acotadas de la consulta fija; 637/637 pruebas (22 nuevas) y 18/18 escenarios ficticios. Pendiente VPS. No se habilita el perfil real, no se migra ni se crea otro permiso. [Guía](experiments/F4_4D_3_4_SEMANTIC_REFINEMENT.md).


D.3.4 aceptada por el responsable (637 pruebas y 18 escenarios VPS, ledger detenido 67968/0 según confirmación). D.3.5: tercer scope privado preparado con migración v3/backup exclusivo y archivo del segundo diario, conservación y comprobación de los dos históricos, perfil semantic-v1, canonicalización Python de términos aprobados, consentimiento fresco independiente. 657/657 pruebas offline (20 nuevas) y 18/18 escenarios semánticos. Pendiente VPS y autorización terminal; sin migración real por el asistente, gasto ni LIVE. [Guía](experiments/F4_4D_3_5_THIRD_QUERY.md).


D.3.5 ejecutada por responsable: interpret completo, rechazo fixed_query_policy en dimensions y operation_queries, cero MCP, coste 43.992 nano-USD, conciliación automática, total 111.960, reserva cero y scope v3 cerrado/detenido. D.3.6 autorizada offline: perfil delegated-v1 separa intención/agregación y referencias LLM de búsquedas/dimensiones canónicas Python; mantiene validadores de contexto, semántica y economía y diagnóstico sin texto bruto. 680/680 offline (23 nuevas) y 23/23 escenarios. Pendiente VPS; sin permiso nuevo, migración, gasto ni LIVE. [Guía](experiments/F4_4D_3_6_DELEGATED_FLOW.md).

## F4.4D.3.7 — Cuarto intento privado

D.3.6 validada por el responsable. D.3.7 prepara un cuarto scope privado e independiente, perfil delegated-v1, con migración v3→v4 sin gasto (histórico 111.960 nano-USD, tres diarios archivados, reserva cero y bloqueo global intacto). 703/703 pruebas offline (23 nuevas); 23/23 escenarios delegated-v1. Runner integrado probado con transporte simulado, sin POST ni MCP reales. Requiere inspección VPS de scope fresh/stopped y autorización interactiva específica para una única consulta; máximo local 0,01 USD, reserva 0,0015 por etapa, hasta seis POST y cinco MCP, no máximo de factura garantizado. No repetir POST; recovery GET terminal si procede. Caducidad de autorización de 60 s puede interrumpir una consulta completa. Ruta exacta, metadatos residuales, tarifas adicionales y límite preventivo de entrada no garantizados. [Guía](experiments/F4_4D_3_7_FOURTH_QUERY.md).

## F4.4D.3.8 — Diagnóstico temporal y económico

D.3.7 ejecutada: interpret, operations, tables aceptadas y conciliadas, tres MCP correctos (operación 450, tabla 59238); groups termina wire_post_failed sin completion registrada. 48,817 s desde inicio runner; cuatro marcadores no prueban cuatro POST recibidos. Coste confirmado 75.648 nano-USD, total histórico 187.608, reserva pendiente 1.500.000, scope v4 cerrado/detenido. D.3.8 añade diagnóstico read-only con tiempos durables, margen superior de frescura por marcador y comparación GET de uso agregado de clave, sin atribuir ni liquidar un cargo ambiguo. Permanece bloqueo: no migración, permiso nuevo, cambio de límites, POST, MCP ni LIVE. 712/712 pruebas offline (9 nuevas). Pendiente evidencia VPS/Activity y decisión posterior sobre separar vigencia de consentimiento, frescura tarifaria y tiempo total. [Guía](experiments/F4_4D_3_8_FOURTH_DIAGNOSTICS.md).

## F4.4D.3.9 — Ensayo temporal y reserva histórica

D.3.8 validada y cerrada por responsable como diagnóstico: coste real acumulado 187.608 nano-USD, uso agregado de clave igual (delta 0), Activity tres nuevos registros, reserva incierta de 1.500.000 sin ancla ni recuperación automática, scope v4 cerrado/detenido. Marcador groups a edad de evidencia 59,526066 s, margen máximo 0,473934 s; no se recuperó la excepción exacta. La conciliación de tres llamadas consumió 35,834 s frente a 3,358 s de marca a completion. D.3.9 offline: autorización y scope virtuales de 180 s, evidencia 60 s por etapa, admisión mínima de 32 s (dos exchanges de 15 s + margen 2 s), comprobación antes de marcar y antes de enviar en fixture; revisión realista de metadatos sintéticos mediante gate existente y consumo agregado exacto. Reserva histórica sintética inmutable computada contra límites global, diario y crédito; no se liquida. 723/723 pruebas offline (11 nuevas), 14/14 escenarios, éxito simulado 117,4 s virtuales con seis POST y cinco MCP ficticios. El perfil delegated-v1 permanece. No hay migración v5, cambios al runner real, nuevo permiso, POST/MCP reales ni LIVE. Pendiente VPS y diseño/verificación específica de migración, reloj durable y revalidación real antes de cualquier nuevo intento. [Guía](experiments/F4_4D_3_9_TIMING_REHEARSAL.md).

## F4.4D.3.10 — Quinto intento privado

D.3.9 validada por el responsable. D.3.10 prepara migración v4→v5 sin gasto y runner privado delegated-v1 de quinto intento: backup v4, cuatro diarios archivados, triggers contra modificación/borrado de histórico (incluida conciliación genérica), verificación del histórico y reserva incierta de 1.500.000 nano-USD, gasto histórico 187.608, scope nuevo detenido. Reserva histórica cuenta contra presupuesto global, diario y crédito; no se declara cargo ni se libera. Nuevo permiso TTY específico, autorización 180 s medida desde observación manual, scope máximo 180 s, 60 s frescura por etapa mediante hasta 3 GET (key/model/endpoint), margen mínimo 32 s antes de marcar y reenviar al transporte, 15 s máximo por exchange. Sin cambio de cap local 0,01 USD y reserva 0,0015 por etapa; hasta 6 POST/5 MCP. 741/741 pruebas offline (18 nuevas), runner de seis etapas con mocks, bloqueo por tarifa/consumo/margen, no repetición y recuperación terminal verificados. No se ha accedido al VPS, ejecutado migración real, autorizado gasto ni habilitado LIVE. Pendiente inspección VPS y nueva autorización. Las condiciones del workspace deben mantenerse durante todo el permiso; no se garantiza máximo de factura, ruta exacta o límite preventivo de entrada. [Guía](experiments/F4_4D_3_10_FIFTH_QUERY.md).

## F4.4D.3.11 — Diagnóstico y sincronización de metadatos

D.3.10 validada en VPS y ejecutada por responsable: v5, interpret aceptado y conciliado 28.872 nano-USD, un MCP correcto; operations bloqueada antes de reserva por metadata_denied tras tres GET. Duración 16,153 s; total confirmado 216.480, reserva histórica 1.500.000, nueva reserva cero, scope cerrado/detenido. Hipótesis de retraso del uso agregado de clave, no demostrada: no se retuvo comprobación concreta ni metadata original. D.3.11 añade diagnóstico read-only con checks nombrados, comparación exacta contra 216.480 (no 960), detalles acotados de tarifas y 3 GET opcionales; no recupera causa pasada. Ensayo de sincronización offline: hasta tres GET adicionales de clave con esperas 1/2/4 s, solamente si la única discrepancia es uso igual al checkpoint confirmado inmediatamente previo y todos los demás checks pasan; coincidencia exacta y margen de 32 s obligatorios, sin renovar frescura de 60 s ni autorización de 180 s. 754/754 pruebas offline (13 nuevas), 13/13 escenarios. Sin migración, cambios al runner real, nuevo permiso, POST/MCP reales ni LIVE. Pendiente diagnóstico VPS antes de decidir integración. [Guía](experiments/F4_4D_3_11_METADATA_SYNC.md).

## F4.4D.3.12 — Sexto intento privado

D.3.11 autorizada para avanzar por el responsable; diagnóstico real de metadatos aún pendiente de confirmar antes de migrar o ejecutar. D.3.12 prepara v5→v6 con backup v5 y cinco diarios archivados, historial y triggers preservados, 216.480 nano-USD confirmados y 1.500.000 de reserva incierta histórica intacta. Sexto runner privado delegated-v1: 180 s autorización/scope, 60 s evidencia por etapa, 32 s de margen antes de marcar y enviar, 15 s por exchange. Integra hasta tres GET adicionales key, esperas 1/2/4 s, únicamente si el único fallo es consumo idéntico al checkpoint durable inmediatamente anterior de la consulta actual; primera etapa exige exactitud sin retry histórico. No reinicia plazos; revalida gate completo con uso exacto y timestamp original antes de reservar. Preserva cap 0,01 USD y reserva 0,0015 por etapa (hold anterior descontado en disponibilidad global/diaria/crédito); máximo seis POST/ cinco MCP. 774/774 pruebas offline (20 nuevas), runner simulado completo con retraso y convergencia, fallos persistentes, discrepancias adicionales y no repetición. No se ha accedido al VPS, migrado la base real, emitido nuevas inferencias ni autorizado gasto. Pendiente lectura real, migración manual, inspección y autorización TTY posterior. No hay garantía de coste máximo de factura, ruta exacta o límite preventivo de entrada. [Guía](experiments/F4_4D_3_12_SIXTH_QUERY.md).

## F4.4D.3.13 — Control económico diferido

Sexto intento: 774 pruebas VPS validadas; interpretación aceptada y coste individual conciliado de 25.128 nano-USD, un MCP correcto. Operations denegada antes de reservar: 4 lecturas de clave mostraron 216.480 frente a 241.608; único check no residual fallido: uso agregado. Ledger v6 cerrado/detenido, gasto 241.608 y hold histórico 1.500.000 intacto, reserva nueva cero. D.3.13 ensaya exclusivamente offline una separación de conciliación individual exacta y contador agregado eventualmente actualizado: inicio exacto, luego prefijos no regresivos de costes corroborados de la misma consulta, sin tolerancia ni desfase histórico. Descontar desfase del crédito restante conservando suelo de crédito, cap, hold, límites temporales y demás controles. No afirmar convergencia final sin nueva lectura; coincidencia exacta requerida antes de otro scope. 806/806 pruebas offline (32 nuevas), 15/15 escenarios (3 flujos completos y 12 rechazos). Sin nuevos POST/MCP reales, migración, cambio del runner real, VPS ni autorización de gasto; LIVE bloqueado. Persistencia real y auditoría terminal pendientes de D.3.14. Riesgo residual de coincidencia casual del agregado, ruta efectiva y máximo real de factura no verificados. [Guía](experiments/F4_4D_3_13_DEFERRED_ECONOMICS.md).

## F4.4D.3.14 — Séptima consulta integrada privada

D.3.13 autorizada para avanzar. Runner séptimo privado delegated-v1 con migración v6→v7: respaldo v6, seis diarios archivados, historial y hold de 1.500.000 nano-USD preservados, base conciliada de 241.608. Observación agregada duradera por etapa y ticket ligado a hash/quote antes de reserva; primera lectura exacta, posteriores prefijos corroborados no regresivos de la consulta actual, descuento del desfase del crédito, sin reintentos para forzar convergencia. Se conservan conciliación individual exacta, control semántico, tarifas, cap local 0,01 USD, reserva 0,0015 por etapa, 180 s autorización/scope, 60 s evidencia, margen 32 s, 15 s exchange, seis POST/cinco MCP como máximo. Rechazo de replay histórico; auditoría terminal GET-only explícita y recuperación terminal por ancla, sin autorizar gasto ni liberar hold. 832/832 pruebas locales (26 nuevas), tres flujos completos simulados y controles negativos. Sin acceso VPS, migración real, inferencias ni permiso de gasto. Pendiente validación VPS/migración detenida y posterior confirmación TTY del responsable. Coincidencia de agregado no demuestra exclusividad; coste máximo real, ruta efectiva y límite preventivo de entrada no garantizados. [Guía](experiments/F4_4D_3_14_SEVENTH_QUERY.md).

## F4.4D.3.15 — Contrato de respuesta final

Séptimo intento real validado: 832 pruebas VPS, seis POST conciliados y cinco MCP correctos, 88,362 s, 212.928 nano-USD, cinco propuestas aceptadas y respond rechazado únicamente por limitations no vacía frente a lista vacía. Texto concreto no retenido; no respuesta publicada. Auditoría exacta a 454.536; v7 cerrado/detenido, hold histórico 1.500.000 intacto, reserva nueva cero. D.3.15 ensaya offline el nuevo perfil delegado-final-v2 (delegated-final-v2): primeras cinco peticiones idénticas, contrato final sin texto libre, decisión confirm/abstain, referencias exactas y códigos de alcance single_date/single_territory/total_only opcionales. requires_review o abstain bloquean; código desconocido, mal esquema, referencia indebida, dato inválido o fallo económico también. Python compila representación interna canónica y genera dato y notas de alcance verificadas, no texto del LLM. 870/870 pruebas locales (38 nuevas), 28/28 escenarios (cinco respuestas y 23 abstenciones), con agregado persistentemente atrasado y datos sintéticos. Sin VPS, red real, migración, cambio del runner real ni permiso. Pendiente validación VPS e integración D.3.16, incluyendo revisión del límite interno del adaptador de 90 s frente a autorización 180 s. No hay garantía de factura máxima, ruta efectiva ni ausencia de cargos inciertos. [Guía](experiments/F4_4D_3_15_FINAL_RESPONSE.md).


### F4.4D.3.16 — Integración del octavo runner

F4.4D.3.16: runner privado octavo 0.2.0 con delegated-final-v2, plazo común de 180 s, migración v7→v8 conservadora (siete diarios, observaciones v7, gasto 454536 y retención 1500000 nano-USD). El borrador pasó 876 pruebas en VPS; la integración posterior pasó 880/880 pruebas locales (10 del octavo runner). No se ha migrado ni ejecutado en el VPS; sigue pendiente validación allí y permiso específico. Sin garantía de factura máxima, ruta exacta ni ausencia de cargos adicionales. [Guía](experiments/F4_4D_3_16_EIGHTH.md).


### F4.4D.3.18 — Responsabilidad determinista

D.3.17: octavo intento real cerrado y detenido por group_coverage_missing (4 POST conciliados, 3 MCP correctos, 58,325 s, 109752 nano-USD, gasto acumulado 564288, reserva histórica 1500000 intacta, reserva nueva cero). Auditoría agregada terminal pendiente de recibir. D.3.18: deterministic-fixed-v1 offline para la consulta fija revisada: interpretar con LLM (una única llamada), operaciones/tablas/grupos/valores/respuesta por Python con comprobación independiente de propuestas locales, contexto, datos y gate económico. 29/29 escenarios, 3 respuestas sintéticas y 26 abstenciones, 892/892 pruebas locales. No se toca el runner real, ni se migra el ledger, ni se autoriza gasto. La política económica/secuencia de seis POST requiere rediseño explícito antes de integrar la de un POST; el perfil no generaliza a consultas arbitrarias. [Guía](experiments/F4_4D_3_18_DETERMINISTIC.md).


### F4.4D.3.19 — Control económico de una inferencia

D.3.19: control económico offline de una sola inferencia interpret, con reserva nueva y cap local de 1500000 nano-USD, límite 16000/1500 tokens y retención histórica 1500000 intacta. Diario de un único POST con marcador duradero, observación inicial exacta ligada a hash y plazo, dos diarios locales inmutables separados (hasta cinco intentos MCP y cinco etapas completadas). Sin POST ficticios para Python, no repetir tras fallo, recuperación terminal sin continuación y comprobación agregada terminal simulada. 20/20 escenarios (3 respuestas sintéticas/17 abstenciones), 904/904 pruebas locales (12 nuevas, incluida interrupción de proceso), sin inferencias, migración real o gasto. Baseline 564288 tomado del reporte v8; auditoría real terminal aún pendiente de recibir. Pendiente integración y validación de nuevo runner real v9; no reutilizar la compuerta de seis POST. [Guía](experiments/F4_4D_3_19_SINGLE_BUDGET.md).


### F4.4D.3.20 — Noveno runner privado

D.3.20: runner privado octavo→noveno 0.1.0, ledger v9 con archivo íntegro de ocho diarios y observaciones v7/v8, baseline 564288, hold 1500000 inalterado. Una única inferencia interpret, cap local nuevo 1500000 nano-USD, cinco marcadores de intento MCP y cinco etapas Python en diarios separados, solo tras liquidación aceptada, nueva compuerta de respuesta y plazo de autorización 180 s. 914/914 pruebas locales (10 nuevas, incluyendo réplica sintética v8, migración, sesión MCP simulada, preflight, recuperación y cierre). No se ha ejecutado inferencia, migración real ni auditoría real; antes de preparar en VPS obtener auditoría exacta del octavo (564288), validar suite y después migrar sin gasto. Ejecución requiere autorización específica posterior; no garantía de factura máxima ni ruta efectiva. [Guía](experiments/F4_4D_3_20_NINTH.md).


### F4.4D.3.23 — Décimo runner privado

D.3.22 aceptada por responsable: 928/928 VPS, 10/10 escenarios, noveno conciliado 29160 nano-USD, total auditado exacto 593448, hold histórico 1500000 y reserva nueva cero, scope cerrado/detenido. D.3.23 prepara runner v10 con archivo completo de nueve diarios, observaciones y diarios locales v9, migración detenida sin red ni gasto. Una inferencia deterministic-fixed-v1, cap nuevo 1500000 nano-USD, hasta cinco MCP, deadline POST intacto y ventana GET posterior al ancla de 90 s, margen local 30 s, hasta siete GET solo ante 404, timeout 15 s, autorización 180 s no renovada. 943/943 pruebas locales (15 nuevas), incluyendo retraso virtual de 62 s, reserva ante fallo, recuperación terminal y control de plazo/coste. Pendiente VPS, migración y autorización separada; no se ha realizado inferencia ni se habilita LIVE. Ruta efectiva y máximo real de factura no garantizados. [Guía](experiments/F4_4D_3_23_TENTH.md).


### F4.4D.3.24 cerrada — F4.4D.4.1 consolidación

Décimo intento real autorizado por responsable: deterministic-fixed-v1 respondió 7113886 personas (Madrid, 2025-01-01, tabla INE 59238), un POST, cinco MCP correctos y cinco etapas Python, 20,373 s, 28296 nano-USD, conciliación al tercer GET (404/404/200). Auditoría exacta 621744 nano-USD, delta 0, v10 closed/stopped, reserva histórica 1500000 intacta, reserva nueva cero. 943/943 VPS. Responsable autoriza D.4 sin nuevas inferencias. D.4.1 consolida referencia, inventario reutilizable y plan de generalización, corrige etiqueta de propiedad interpret real/fixture en runner 0.1.1 sin alterar evidencia anterior ni autorización. 945/945 pruebas locales (2 nuevas), pendiente VPS; no se migra, no se consume crédito ni se habilita LIVE. D.4.2 banco de preguntas, D.4.3 adaptación semántica y perfiles, D.4.4 evaluación offline, D.4.5 real solo con autorización independiente. Único caso real validado; no garantiza generalización, ruta exacta o factura máxima. [Guía](experiments/F4_4D_4_1_CONSOLIDATION.md).

## F4.4D.4.2 — Diseño del banco de preguntas estadísticas

Banco v1.0.0 de 20 preguntas: 12 directas, 4 derivadas y 4 casos de seguridad; 15 desarrollo y 5 reservadas (no secretas). Expectativas independientes de preguntas, 1 referencia histórica observada, 15 pendientes de corroboración oficial y 4 no aplicables. 959/959 pruebas locales (14 nuevas); pendiente validación VPS y revisión humana. Sin ejecución estadística, GET/POST/MCP, migración, gasto ni modificación de ledger. El alcance real sigue cerrado; 621744 nano-USD contabilizados y 1500000 de reserva histórica. Próxima fase D.4.3 solo tras aceptación. [Guía](experiments/F4_4D_4_2_QUESTION_BANK.md).

## F4.4D.4.3 — Generalización del contrato de intención y perfiles estadísticos

Contrato semántico v0.1.0 separado de los runners históricos: nueve perfiles estadísticos, periodos fecha/trimestre/mes/año, dimensiones explícitas, identidad/diferencia/serie, aclaración y abstención, unidades/operandos derivados por Python. Selección offline de referencias en contexto y tabla por metadatos previamente revisados, sin generar IDs ni autorizar MCP; adaptación del catálogo crudo y verificación de evidencia pendientes. Plantilla de prompt no conectada al LLM. 22/22 escenarios offline, 12 planes validados; 989/989 pruebas locales (30 nuevas), pendiente VPS. Responsable autorizó avanzar desde D.4.2 (sin resultado VPS comunicado). Sin evaluar banco, sin red estadística, consumo, migración ni modificación de ledger. V10 cerrado: 621744 nano-USD, reserva histórica 1500000. D.4.4 solo tras aceptación. [Guía](experiments/F4_4D_4_3_STATISTICAL_PROFILES.md).

## F4.4D.4.4 — Evaluación offline del agente generalizado

Evaluación v0.1.0 con propuestas LLM escritas a mano, catálogo y observaciones sintéticas independientes, flujo de referencias/contexto por operando, comprobación de evidencia y cálculo decimal, oracle separado del runtime. 20/20 casos concordantes (15/15 desarrollo, 5/5 reservadas), 16 respuestas numéricas sintéticas correctas, 2 aclaraciones y 2 abstenciones; 105 llamadas de proyección ficticias, ninguna real. 21/21 controles negativos: 19 abstenciones ante fallos y 2 errores semánticos detectados por el evaluador tras responder en simulación. No se demuestra seguridad semántica real ni exactitud oficial; 0 referencias oficiales nuevas. 1009/1009 pruebas locales (20 nuevas), pendiente VPS; responsable autorizó avanzar desde D.4.3 sin resultado VPS comunicado. Sin gasto/red estadística, migración ni modificación de ledger v10 cerrado (621744 nano-USD, reserva histórica 1500000). D.4.5 solo preparación tras aceptación: adaptador real, vinculación semántica, evidencia oficial independiente y control económico antes de autorizar gasto. [Guía](experiments/F4_4D_4_4_GENERALIZED_BENCHMARK.md).

## F4.4D.4.5 — Preparación de la evaluación real del agente generalizado

Preparación offline v0.1.0: piloto semántico congelado de seis preguntas de desarrollo (Q01/Q17/Q19/Q04/Q07/Q10), Q13 derivada pospuesta, cinco reservadas excluidas. Hashes de banco, contrato, perfiles, validador/evaluador y paquetes de prompt; revisión local posterior de propuesta sin liberar plan; ficha independiente y validación estructural de referencias, no verificación oficial. 13/13 escenarios (7 concordantes y 6 bloqueados), 1029/1029 pruebas locales (20 nuevas), pendiente VPS; responsable autorizó avanzar desde D.4.4 sin resultado VPS comunicado. Propuesta de 1 POST y reserva 1500000 nano-USD por permiso semántico, 0 MCP, suma piloto 9000000 nano-USD no autorizada ni máximo real de factura. Sin llamadas reales, gasto, migración, clave ni ledger; v10 cerrado esperado 621744 nano-USD y reserva histórica 1500000. D.4.5A preparación de runner semántico aislado, D.4.5B referencia y MCP independiente, D.4.5C integración privada solo tras aprobaciones. No se ha implementado nuevo permiso ni autorizado ejecución. [Guía](experiments/F4_4D_4_5_REAL_EVALUATION_PREPARATION.md).

## F4.4D.4.5A — Runner semántico aislado, primer incremento

Preparación v0.1.0 del núcleo reutilizable de ejecución semántica con protocolo de producción y transporte exclusivamente simulado. Seis casos piloto congelados, una reserva de 1500000 nano-USD por caso en diario temporal ligado a caso y hashes, marca previa al POST, contrato y oracle posterior sin reparación, conciliación de generación con espera acotada del décimo intento, cierre y ausencia de MCP. 21/21 escenarios offline (seis piloto, catorce bloqueados y una conciliación diferida exitosa), 14 pruebas nuevas, 1043 pruebas locales; pendiente VPS. No se toca el ledger real v10 (621744 nano-USD y reserva histórica 1500000 esperados), ni se usa clave ni red. --execute está bloqueado. Falta D.4.5A.2: nuevo permiso/migración durable, transporte real, metadatos frescos y auditoría agregada inicial/final; autorización separada por caso antes de inferencia real. El éxito simulado no prueba aceptación real del esquema ni máximo de factura. Responsable autorizó avanzar desde D.4.5 sin resultado VPS comunicado. [Guía](experiments/F4_4D_4_5A_SEMANTIC_RUNNER.md).

## F4.4D.4.5A.2 — Transporte real y autorización individual

Runner privado v0.1.0 con transporte TLS real tras consentimiento individual, reutilización del núcleo semántico y espera de generación del décimo intento. Migración explícita v10→v11 de un caso piloto (Q01 recomendado): copia verificada, diez diarios y observaciones conservados, caso y hashes protegidos, histórico 621744 y reserva incierta 1500000 nano-USD conservados. Una reserva nueva 1500000 nano-USD, un POST no repetible, 0 MCP, metadatos iniciales exactos, conciliación por ID, cierre obligatorio, recuperación terminal y auditoría agregada final; sin liberar propuesta ni plan. 1053/1053 pruebas locales (10 nuevas con cadena histórica sintética), pendiente VPS. Sin ejecución real, clave, gasto, migración real ni acceso VPS durante desarrollo. Responsable autorizó avanzar desde A sin resultado VPS comunicado. Un único caso por migración; tras cierre se revisará antes de diseñar otro permiso. No autoriza gasto colectivo ni verifica aceptación real del esquema, ruta exacta, cargos adicionales o máximo de factura. [Guía](experiments/F4_4D_4_5A_2_SEMANTIC_LIVE.md).

## F4.4D.4.5A.3 y A.4 — Q01 real y permisos sucesivos

Q01 real validada en VPS: 1053 pruebas, v11, contrato válido y coincidencia semántica, 1 POST/0 MCP, coste 51360 nano-USD, total 673104, reserva histórica 1500000 conservada. Generación GET 404/404/200; agregado inicialmente desfasado, auditoría GET posterior exacta (delta 0). Responsable acepta cierre A.3. A.4 v0.1.0: ledger v12 con permisos sucesivos en orden congelado Q17/Q19/Q04/Q07/Q10; una transición a la vez, GET de auditoría exacta previa, copia verificada y archivo inmutable del caso anterior, recibo de transición ligado a hash, comparación con cadena de copias, bloqueo de repetición/saltos/identidad previa y discrepancia semántica o económica. Un POST por caso bajo nueva autorización, 0 MCP, recuperación terminal y auditoría final, sin liberación del plan. 1063/1063 pruebas locales (10 nuevas, incluyendo secuencia completa sintética); pendiente VPS. No se ha ejecutado inferencia, migración ni auditoría real durante el desarrollo. Se mantienen los riesgos residuales y la reserva incierta; no se autoriza gasto colectivo. [Guía](experiments/F4_4D_4_5A_4_SEMANTIC_SEQUENCE.md).

## F4.4D.4.5A.5 — Revisión del contrato semántico

A.5.1: [baseline original](experiments/F4_4D_4_5A_5_1_SEMANTIC_PILOT_BASELINE.md) (4/6 semántica, 6/6 auditoría, 0 MCP; contraste VPS comunicado conforme: demo 13/13 e inspección local sin red ni variaciones contables). A.5.2 análisis de incumplimientos; A.5.3 diseño de prompt/diagnóstico; A.5.4 validación offline; A.5.5 diseño segunda serie comparable. No reutilizar permisos agotados ni cambiar el original. Nueva inferencia o intervención económica exige autorización y diseño independiente. Se preserva D.4.5B (referencias oficiales y MCP independiente) y D.4.5C (integración), aún pendientes.

### F4.4D.4.5A.5.2 — Análisis de fallos

[Análisis y reproducciones sintéticas](experiments/F4_4D_4_5A_5_2_SEMANTIC_FAILURE_ANALYSIS.md): 21/21 escenarios offline (8 rechazos terminales, 6 de formato temporal, 2 de otras reglas, 2 discordancias y 3 concordantes), sin reconstrucción de respuestas reales ni cambios en los componentes funcionales. Contraste VPS comunicado conforme: 21/21 escenarios y seguridad 21/21, sin red ni ledger. A.5.3 requiere autorización separada.

### F4.4D.4.5A.5.3 — Diseño versionado de mejoras

[Diseño candidato 0.2.0 / diagnóstico 0.1.0](experiments/F4_4D_4_5A_5_3_SEMANTIC_IMPROVEMENT_DESIGN.md): ampliación literal, seis hashes de previsualización, schema/contrato/banco/oráculo y runner original intactos; detalle posterior acotado, sin propuesta cruda ni efecto sobre decisión. Gate A.5.4 de implementación y validación offline. No iniciar ejecución real ni operar sobre el ledger; diseño aprobado por el responsable el 2026-12-31, autorizada A.5.4 offline.

### F4.4D.4.5A.5.4 — Implementación y validación offline

[Candidato 0.2.0 y diagnóstico 0.1.0](experiments/F4_4D_4_5A_5_4_SEMANTIC_CANDIDATE_OFFLINE.md) implementados de forma aislada. Manifiesto externo, 6/6 paquetes candidatos, demos 13/13, 22/22, 21/21 y 21/21; 70/70 selectivas locales (20 nuevas), sin modificación de fuentes congeladas ni permisos. Responsable confirma conformidad VPS y avance el 2026-12-31 (sin nueva traza/HEAD adjuntos); A.5.5 solo diseño de segunda serie, sin autorización de ejecución real.

### F4.4D.4.5A.5.5 — Protocolo comparable de segunda serie

[Protocolo preespecificado](experiments/F4_4D_4_5A_5_5_COMPARABLE_PILOT_PROTOCOL.md): seis pares, mismos controles y única diferencia de prompt, objetivo estricto 6/6 semántica y economía, no usar holdout ni repetir intentos. Sucesor contable propuesto sobre copia verificada, v12 intacto; gates A.5.6A offline, B readiness, C permisos individuales, D cierre (todos separados). Aprobado por el responsable el 2026-12-31; integrado PR #6 (2d8dbe3). Autorizada A.5.6A offline exclusivamente; ninguna operación real, nuevo permiso o gasto.

### F4.4D.4.5A.5.6A — Implementación offline

[Runner candidato y sucesor sintético v13](experiments/F4_4D_4_5A_5_6A_CANDIDATE_SUCCESSOR_OFFLINE.md), seis hashes wire, histórico y autoridad de fixture verificados; sin ruta/credencial/activación real. 1113/1113 regresión y 28/28 selectivas finales locales; suite íntegra a repetir antes de habilitación real. Validación VPS comunicada conforme el 2026-12-31: 28/28 (48,914 s), MANIFEST OK. A.5.6A cerrada. A.5.6B requiere autorización específica; bloqueo global real, retiro de entrypoints y recuperación pendientes de diseño operativo y verificación.

### F4.4D.4.5A.5.6B.1 — Diseño operativo y preparación

[Diseño operativo](experiments/F4_4D_4_5A_5_6B_OPERATIONAL_DESIGN.md): autoridad única mediante aislamiento de credencial/identidad dedicada y bloqueo compartido; registro durable, copia/selección detenidas, recuperación exclusivamente terminal, gates R1/R2 acotados y autorizaciones B.2–B.4 separadas. A.5.6B.1 autorizada solo para documentación; pendiente aprobación, ninguna operación real, nuevo permiso o gasto.
