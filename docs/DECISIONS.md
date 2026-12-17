# Registro de decisiones — 2026-11-27

| ID | Decisión | Estado |
|---|---|---|
| DEC-001 | GitHub Pages frontend público | Aprobada |
| DEC-002 | VPS backend ligero | Aprobada |
| DEC-003 | MCP oficial stdio privado | Aprobada |
| DEC-004 | OpenRouter clave dedicada | Aprobada |
| DEC-005 | Secretos fuera de Git y navegador | Aprobada |
| DEC-006 | DEMO público, LIVE restringido, ADMIN SSH | Aprobada |
| DEC-007 | Cuotas y presupuesto independientes del LLM | Aprobada; valores provisionales |
| DEC-008 | Cloudflare Tunnel | Aprobada |
| DEC-009 | Python uv/.venv + systemd; sin frameworks complejos | Aprobada |
| DEC-010 | Inspector MCP con trazas reales | Aprobada |
| DEC-011 | Fases con validación explícita | Aprobada |
| DEC-012 | Documentación y resultados reproducibles | Aprobada |
| DEC-013 | Sin dominio inicialmente; Quick Tunnel temporal; HTTP JSON sin SSE | Decisión de diseño derivada; validar F6 |
| DEC-014 | Mantener opción Docker futura, configuración y datos externos | Aprobada |
| DEC-015 | Licencia, modelo LLM, mecanismo auth concreto y dominio permanente | Pendientes |
| DEC-016 | F3.5: explorador experimental independiente v0.1.0; reutilizar SDK y entorno bloqueado del MCP oficial, stdio persistente, registros privados con guardado explícito; sin LLM ni nuevos servicios | Implementado; evaluación F3.8 realizada según el responsable y contrastada en exportaciones locales durante F3.9.1. F3.9.1 aceptada por el responsable el 2026-11-30 con sus limitaciones; pruebas sistemáticas aplazadas a F4; ver [informe](experiments/F3_MCP_EVALUATION.md) |
| DEC-017 | F3.9.1: consolidar evidencia offline, deduplicar exportaciones acumulativas y canales equivalentes; conservar originales privados y distinguir observación, interpretación e hipótesis | Completada y validada por el responsable el 2026-11-30; commit y push autorizados en f3-mcp-explorer, sin cambios funcionales ni cierre de F3 |
| DEC-018 | Futuro backend: propuestas semánticas del LLM y controles deterministas en Python, incluida secuencia completa aunque el servidor no la exija en todos los ensayos | Especificación aceptada como entregable documental de F3.9.1; sin implementar, validación funcional pendiente en sus fases. [Especificación](experiments/F3_BACKEND_REQUIREMENTS.md). No altera decisiones de seguridad/infraestructura |
| DEC-019 | Adoptar F3F-001–F3F-036 como catálogo oficial del proyecto, conservando trazabilidad; no reconstruir H-001–H-048 | Ratificado por el responsable el 2026-11-30; F3.9.1 completada y validada por el responsable el 2026-11-30 |
| DEC-020 | Ratificar A–H de EXP-007: ocho pruebas diseñadas, diez ejecuciones, C tres veces; interpretar EPA 9,11 % respecto a población activa, preservando literal Tasas y exigiendo base por indicador (R-10) | Contrastado con JSON para EXP-007; interpretación estadística ratificada por el responsable. Se mantiene discrepancia del servidor en D |
| DEC-021 | Incorporar persistencia/navegación/descarga como validaciones manuales comunicadas y aplazar pruebas sistemáticas de memoria, concurrencia, ciclo de vida y cierre a F4 | Limitación aceptada por el responsable el 2026-11-30; sin pruebas nuevas en el VPS ni inicio de F4. [Registro](experiments/F3_VALIDATION.md) |
| DEC-022 | Cierre humano de F3.9.1 con sus limitaciones y autorización de commit `docs: complete F3.9.1 MCP experimental evaluation` y push únicamente a origin/f3-mcp-explorer | Aceptado por el responsable el 2026-11-30. F3 abierta; F4 sin iniciar; sin merge a main, VPS ni inicio de F3.9.2 |
| DEC-023 | F3.9.2A: editor de línea propio con biblioteca estándar Linux, sin prompt_toolkit ni cambios del entorno oficial; persistencia opt-in restringida a comandos sin argumentos | Aceptada por el responsable el 2026-11-30, 35/35 offline y 16/16 VPS; sin merge |
| DEC-024 | F3.9.2B: vistas locales parciales separadas del registro original, comparación de canales, paginación de filas y unidades literales | Aceptada por el responsable el 2026-11-30; 46/46 offline y 8/8 visuales VPS. [Registro](experiments/F3_9_2B_VALIDATION.md). C no iniciada |
| DEC-025 | F3.9.2C: diagnóstico y métricas derivados; replay restringido a revisión y copia manual, sin ejecución automática ni carga de exportaciones | Aceptada por el responsable el 2026-11-30; 65/65 offline, 8/8 visuales VPS y EXP-009. [Registro](experiments/F3_9_2C_VALIDATION.md). F3.9.3 no iniciada |
| DEC-026 | F3.9.3: agente controlado, estados y referencias por consulta, contexto proyectado, límites y evaluación F4 | Aprobada 5/5 el 2026-11-30; [diseño](experiments/F3_ORCHESTRATOR_DESIGN.md) y [plan](experiments/F4_IMPLEMENTATION_PLAN.md); sin implementación ni inicio F4 |
| DEC-027 | Consolidar Explorer 0.1.1 desde dev2 sin cambios funcionales; cierre F3 sujeto a validación final y revisión de main | Aceptada 2026-11-30: 65/65 automatizadas y 7/7 finales; cierre F3 y merge/etiqueta autorizados. [Registro final](experiments/F3_RELEASE_VALIDATION.md). F4 no iniciada |
| DEC-028 | F4.1: lectura de clave privada y ledger SQLite con reserva única pendiente, importes enteros nano-USD, día UTC, bloqueo ante incertidumbre | Dev1 validada por el responsable: 77/77 y lectura privada VPS; sin pago |
| DEC-029 | F4.1 dev2: coste máximo exacto, saldo mínimo clave/cuenta, evidencia máxima 60 s, simulación aislada, stop persistente sin reactivación automática | Aceptado offline por el responsable el 2026-12-12 (96/96 y comprobaciones VPS/local). Transporte y comprobación real del proveedor en F4.2 antes de gasto |
| DEC-030 | Explorador OpenRouter GET solo lectura con catálogo temporal y clave de inferencia; no usar /credits con clave de gestión, saldo global desconocido | F4.2A candidata; validación pendiente, sin inferencia |
| DEC-031 | Explorer 0.2.0: análisis local, estimación solo tokens, alias señalados por heurística, exportación privada de catálogo aceptado y editor compartido sin historial persistente | Autorizado e implementado; validación pendiente, sin inferencia |

No se autoriza despliegue remoto ni gasto en F0. Referencias Cloudflare: https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/ y https://developers.cloudflare.com/tunnel/get-started/.


- DEC-032 — F4.2B.1: metadatos frescos GET por modelo exacto; catálogo y rutas no son cotización ni garantía de disponibilidad; saldo de cuenta desconocido, dry-run solo diagnóstico sin reserva. Autorizada e implementada, 143 pruebas offline OK, aceptación VPS pendiente. Sin clave administrativa ni POST.

- DEC-033 — F4.2B.1 aceptada para el modelo ensayado; B.2 autorizada el 2026-12-15. Simulador independiente con fixtures explícitos, SQLite temporal por escenario, coste conocido conciliado e incertidumbre con reserva retenida y parada. 159/159 pruebas offline; validación VPS pendiente. Sin clave, red, ledger real ni cambio de Explorer. Despacho real no autorizado.

- DEC-034 — B.2 aceptada (159/159 VPS, 15/15 escenarios idénticos), B.3 autorizada 2026-12-15. Explorer 0.4.0 con modos excluyentes GET y --simulate, ledger temporal acumulativo por sesión, parada persistente durante la sesión, preguntas no almacenadas en registros/historial, exportación privada. 179/179 offline; aceptación VPS pendiente. Sin inferencia real.

- DEC-035 — B.3 aceptada (179/179 VPS y 4/4 intentos). F4.2C se divide en diagnóstico C.1, implementación offline C.2 y primera llamada C.3. C.1 implementado, 193/193 offline; modelo/ruta y máximo local 0,01 USD propuestos, no autorizados para pago. Saldo global por verificar, no clave de gestión en VPS; método manual puntual por aceptar o evidencia de administración separada. Sin POST ni reserva real.

- DEC-036 — F4.2C.2 autorizada para desarrollo offline el 2026-12-15 tras explicación de tarifas adicionales. Reserva experimental local propuesta 0,01 USD, no máximo de facturación verificado; comprobaciones de evidencia humana y tarifas observadas, protocolo de un intento con presupuesto temporal y conciliación. 235/235 pruebas offline; validación VPS pendiente. No se autoriza consumo ni se activa LIVE. C.3 requiere aceptación explícita del riesgo residual y de importe/condiciones de despacho.

- DEC-037 — C.2 aceptada (235/235 VPS, simulación y ledger real intacto). C.3 autorizada el 2026-12-15, aceptación expresa del riesgo residual para una sola llamada fija con reserva local 0,01 USD; se admite evidencia humana fresca de cuenta como condición, no como verificación API ni máximo completo. CLI con confirmación, TLS directo, journal exclusivo, ledger single-use; solo GET generación puede repetir ante 404, nunca POST. 259/259 offline; ejecución real pendiente del responsable, sin LIVE público ni autorización de nuevas llamadas.

- DEC-038 — F4.2C.3: una inferencia ejecutada por responsable, 259/259 VPS; GET inicial 404, coste corroborado después. Recuperación contable de la reserva concreta contra journal, ID, coste y ledger detenido, sin POST ni reactivación. Modelo reportado con sufijo no equivale automáticamente al solicitado; respuesta textual no comprobada. 272/272 offline; validación VPS y cierre pendientes.

- DEC-039 — Responsable cierra F4.2 el 2026-12-15 tras 272/272 VPS y conciliación confirmada (960 nano-USD, reserva cero, detenido). Acepta limitaciones de respuesta textual, modelo y ruta. Autoriza F4.3 exclusivamente offline, sin reactivar presupuesto ni autorizar nuevas llamadas reales. F4.3A implementa seis esquemas y recepción segura de propuestas, 314/314 offline; B pertenencia contextual y C ensayo integrado ficticio pendientes. No se autoriza ejecución MCP en A.

- DEC-040 — F4.3A validada por el responsable (314/314 VPS, demo esperada y ledger intacto). F4.3B 0.1.0: referencias generadas por Python únicas por proceso, scope de contexto y revisión, pertenencia por consulta/tabla/grupo y plan de pares del mismo objeto. Política conservadora de cobertura, proyecciones completas y sin ejecución. 347/347 offline, VPS pendiente; C no iniciada, presupuesto bloqueado.

- DEC-041 — F4.3B validada por el responsable (347/347 VPS, demo y ledger intacto). Autoriza F4.3C offline: flujo de cinco operaciones MCP ficticias, seis propuestas, fuente/periodo/unidad de fixture comprobados y respuesta determinista, cierre y parada ante errores. 370/370 offline y 32/32 escenarios; pendiente VPS y cierre F4.3. No autoriza I/O real ni reactivar presupuesto. Refinamiento, adaptador real y evaluación general pendientes.

- DEC-042 — F4.3 cerrada y aceptada por responsable el 2026-12-15 (370/370 VPS, 32/32 escenarios y ledger 960/0/detenido). F4.4A 0.1.0 prepara inventario MCP de solo metadatos, sin herramientas estadísticas ni LLM; 378/378 offline, VPS pendiente. Compatibilidad funcional y nueva autorización de inferencia quedan pendientes; no reactivar presupuesto.

- DEC-043 — F4.4A validada por el responsable (378/378 VPS, cinco herramientas y hashes contrastados con inventario aportado, cierre y ledger intacto). F4.4B 0.1.0 prepara una consulta fija Madrid comunidad, 2025-01-01, con propuestas Python, cinco llamadas reales MCP máximo, sin LLM ni ledger. 392/392 offline y replay de EXP-001 verificado sin nuevas llamadas; VPS pendiente. C/D no iniciadas.

- DEC-044 — B cerrada por responsable: 392/392 VPS, cinco SUCCESS, dato de población coincidente con F3, schema pins y cierre, ledger 960/0/detenido. Autoriza C offline. C.1 0.1.0 adaptador de propuestas con vistas por scope, dos formatos, identidad declarada, consumo único y límites locales; 414/414 offline, 12 válidas/8 rechazadas, VPS pendiente. C.2/C.3/D pendientes; no se autoriza inferencia real ni reactivar presupuesto.

- DEC-045 — C.1 validada (414/414 VPS, 12 válidas/8 rechazos, ledger 960/0/detenido). C.2 0.1.0 simula control económico multicall, topes acumulados de laboratorio, diario atómico en SQLite temporal, marcador único, incertidumbre y conciliación tardía sin reanudar. 441/441 offline; VPS pendiente. No migra ledger real, C.3/D pendientes; no autorización de gasto.

- DEC-046 — C.2 validada (441/441 VPS, cuatro escenarios y ledger 960/0/detenido). C.3A 0.1.0 integra offline C.1/C.2/F4.3 y prueba forma B sintética; 451/451 offline, 39/39 escenarios. Pendiente VPS. C.3B preflight y diseño real separados, no autorizada inferencia ni reactivar presupuesto.

- DEC-047 — C.3A validada (451/451 VPS, 39/39 escenarios, ledger 960/0/detenido). C.3B 0.1.0 revisión GET del candidato histórico, 468/468 offline, sin gasto. Diseño durable documentado, no implementado; D requiere aceptación y autorización separadas.

- DEC-048 — Responsable acepta y cierra C.3B el 2026-12-16 (468/468 VPS, metadatos de solo lectura y ledger 960/0/detenido); continúa C.3C exclusivamente offline. Ensayo durable 0.1.0 sobre copia sintética con stop global intacto, permiso de ámbito separado, lock, migración y recuperación sin reanudar. 490/490 offline, 6/6 escenarios; VPS pendiente. No migra ledger real ni autoriza D.

- DEC-049 — C.3C aceptada por responsable (490/490 VPS y seis escenarios según confirmación; ledger intacto). D.1 autorizada offline, protocolo HTTP inyectado y flujo B sintético structured con gate durable, 512/512 offline, 18/18 escenarios. Pendiente VPS. D.2/D.3, activación y migración productiva requieren autorización separada.

- DEC-050 — Responsable acepta D.1 (512/512 VPS y 18/18 escenarios, ledger 960/0/detenido). D.2A 0.1.0 autorizada para ensayo de copia de solo lectura y metadatos GET, 532/532 offline, 8/8 comprobaciones. Stop de ámbito y protección contra conciliación legada ensayados en clones. D.2B integración/permiso productivos y D.3 ejecución separadas y pendientes; sin migración real ni gasto.

- DEC-051 — Responsable acepta D.2A y autoriza preparar D.2B (532/532 VPS y 8/8 controles según validación comunicada). D.2B 0.1.0: gate de una consulta, migración confirmada sin gasto, TLS y MCP con punto de inyección, 547/547 offline, 3/3 casos; VPS pendiente. D.3 exige nueva autorización y comprobaciones actualizadas; no se habilita inferencia.

- DEC-052 — Responsable confirma y cierra D.2B (547/547 VPS, scope fresh detenido v1, 960/0/stop). Autoriza preparar D.3 0.1.0, 565/565 offline, 4/4 escenarios. Consentimiento terminal específico de una consulta y riesgo residual, mismo candidato y clave, recuperación terminal GET, no repetición ni LIVE. Ejecución y evaluación reales pendientes.

- DEC-053 — D.3 ejecutada por responsable: abstención wire_lookup_failed en interpret, recuperación settled_stopped (33.792 nano-USD, acumulado 34.752, reservas 0); Activity coincide en coste redondeado. D.3 abierta. Responsable autoriza D.3.1 diagnóstico GET/solo lectura y corrección de trazabilidad, 577/577 offline; evidencia VPS pendiente, no nuevo POST ni relajación de gates.

- DEC-054 — D.3.1 aceptada por responsable (577/577 VPS, diagnóstico real y ledger 34752/0/detenido). Autoriza D.3.2 offline: adaptación explícita de identidad/contadores y política condicional de metadatos nulos como advertencias con consentimiento simulado, sin alterar la política real. 599/599 y 16/16 casos. Nuevo permiso, autorización residual específica y ejecución real pendientes.


- DEC-055 — D.3.2 aceptada por el responsable el 2026-12-17 (599/599 VPS, 16/16 escenarios, ledger 34752/0/detenido). D.3.3 — segundo scope privado preparado, 615/615 pruebas offline (16 nuevas); migración v2 con archivo íntegro del primer scope y backup exclusivo, consentimiento independiente y específico de metadatos residuales. Pendiente validación VPS y nueva autorización en terminal. Sin gasto por el asistente ni LIVE. [Guía](experiments/F4_4D_3_3_SECOND_QUERY.md).


- DEC-056 — D.3.3 ejecutada por el responsable: un POST interpret, abstención query_fields_missing antes de MCP, conciliación automática 33.216 nano-USD, acumulado 67.968, reserva 0, scope v2 closed/stopped. D.3.4 autorizada offline, perfil semantic-v1, diagnóstico de forma sin contenido bruto y equivalencias acotadas de la consulta fija; 637/637 pruebas (22 nuevas) y 18/18 escenarios ficticios. Pendiente VPS. No se habilita el perfil real, no se migra ni se crea otro permiso. [Guía](experiments/F4_4D_3_4_SEMANTIC_REFINEMENT.md).


- DEC-057 — D.3.4 aceptada por el responsable (637 pruebas y 18 escenarios VPS, ledger detenido 67968/0 según confirmación). D.3.5: tercer scope privado preparado con migración v3/backup exclusivo y archivo del segundo diario, conservación y comprobación de los dos históricos, perfil semantic-v1, canonicalización Python de términos aprobados, consentimiento fresco independiente. 657/657 pruebas offline (20 nuevas) y 18/18 escenarios semánticos. Pendiente VPS y autorización terminal; sin migración real por el asistente, gasto ni LIVE. [Guía](experiments/F4_4D_3_5_THIRD_QUERY.md).


- DEC-058 — D.3.5 ejecutada por responsable: interpret completo, rechazo fixed_query_policy en dimensions y operation_queries, cero MCP, coste 43.992 nano-USD, conciliación automática, total 111.960, reserva cero y scope v3 cerrado/detenido. D.3.6 autorizada offline: perfil delegated-v1 separa intención/agregación y referencias LLM de búsquedas/dimensiones canónicas Python; mantiene validadores de contexto, semántica y economía y diagnóstico sin texto bruto. 680/680 offline (23 nuevas) y 23/23 escenarios. Pendiente VPS; sin permiso nuevo, migración, gasto ni LIVE. [Guía](experiments/F4_4D_3_6_DELEGATED_FLOW.md).

## DEC-059 — F4.4D.3.7 — Cuarto intento privado

D.3.6 validada por el responsable. D.3.7 prepara un cuarto scope privado e independiente, perfil delegated-v1, con migración v3→v4 sin gasto (histórico 111.960 nano-USD, tres diarios archivados, reserva cero y bloqueo global intacto). 703/703 pruebas offline (23 nuevas); 23/23 escenarios delegated-v1. Runner integrado probado con transporte simulado, sin POST ni MCP reales. Requiere inspección VPS de scope fresh/stopped y autorización interactiva específica para una única consulta; máximo local 0,01 USD, reserva 0,0015 por etapa, hasta seis POST y cinco MCP, no máximo de factura garantizado. No repetir POST; recovery GET terminal si procede. Caducidad de autorización de 60 s puede interrumpir una consulta completa. Ruta exacta, metadatos residuales, tarifas adicionales y límite preventivo de entrada no garantizados. [Guía](experiments/F4_4D_3_7_FOURTH_QUERY.md).

## DEC-060 — F4.4D.3.8 — Diagnóstico temporal y económico

D.3.7 ejecutada: interpret, operations, tables aceptadas y conciliadas, tres MCP correctos (operación 450, tabla 59238); groups termina wire_post_failed sin completion registrada. 48,817 s desde inicio runner; cuatro marcadores no prueban cuatro POST recibidos. Coste confirmado 75.648 nano-USD, total histórico 187.608, reserva pendiente 1.500.000, scope v4 cerrado/detenido. D.3.8 añade diagnóstico read-only con tiempos durables, margen superior de frescura por marcador y comparación GET de uso agregado de clave, sin atribuir ni liquidar un cargo ambiguo. Permanece bloqueo: no migración, permiso nuevo, cambio de límites, POST, MCP ni LIVE. 712/712 pruebas offline (9 nuevas). Pendiente evidencia VPS/Activity y decisión posterior sobre separar vigencia de consentimiento, frescura tarifaria y tiempo total. [Guía](experiments/F4_4D_3_8_FOURTH_DIAGNOSTICS.md).

## DEC-061 — F4.4D.3.9 — Ensayo temporal y reserva histórica

D.3.8 validada y cerrada por responsable como diagnóstico: coste real acumulado 187.608 nano-USD, uso agregado de clave igual (delta 0), Activity tres nuevos registros, reserva incierta de 1.500.000 sin ancla ni recuperación automática, scope v4 cerrado/detenido. Marcador groups a edad de evidencia 59,526066 s, margen máximo 0,473934 s; no se recuperó la excepción exacta. La conciliación de tres llamadas consumió 35,834 s frente a 3,358 s de marca a completion. D.3.9 offline: autorización y scope virtuales de 180 s, evidencia 60 s por etapa, admisión mínima de 32 s (dos exchanges de 15 s + margen 2 s), comprobación antes de marcar y antes de enviar en fixture; revisión realista de metadatos sintéticos mediante gate existente y consumo agregado exacto. Reserva histórica sintética inmutable computada contra límites global, diario y crédito; no se liquida. 723/723 pruebas offline (11 nuevas), 14/14 escenarios, éxito simulado 117,4 s virtuales con seis POST y cinco MCP ficticios. El perfil delegated-v1 permanece. No hay migración v5, cambios al runner real, nuevo permiso, POST/MCP reales ni LIVE. Pendiente VPS y diseño/verificación específica de migración, reloj durable y revalidación real antes de cualquier nuevo intento. [Guía](experiments/F4_4D_3_9_TIMING_REHEARSAL.md).

## DEC-062 — F4.4D.3.10 — Quinto intento privado

D.3.9 validada por el responsable. D.3.10 prepara migración v4→v5 sin gasto y runner privado delegated-v1 de quinto intento: backup v4, cuatro diarios archivados, triggers contra modificación/borrado de histórico (incluida conciliación genérica), verificación del histórico y reserva incierta de 1.500.000 nano-USD, gasto histórico 187.608, scope nuevo detenido. Reserva histórica cuenta contra presupuesto global, diario y crédito; no se declara cargo ni se libera. Nuevo permiso TTY específico, autorización 180 s medida desde observación manual, scope máximo 180 s, 60 s frescura por etapa mediante hasta 3 GET (key/model/endpoint), margen mínimo 32 s antes de marcar y reenviar al transporte, 15 s máximo por exchange. Sin cambio de cap local 0,01 USD y reserva 0,0015 por etapa; hasta 6 POST/5 MCP. 741/741 pruebas offline (18 nuevas), runner de seis etapas con mocks, bloqueo por tarifa/consumo/margen, no repetición y recuperación terminal verificados. No se ha accedido al VPS, ejecutado migración real, autorizado gasto ni habilitado LIVE. Pendiente inspección VPS y nueva autorización. Las condiciones del workspace deben mantenerse durante todo el permiso; no se garantiza máximo de factura, ruta exacta o límite preventivo de entrada. [Guía](experiments/F4_4D_3_10_FIFTH_QUERY.md).

## DEC-063 — F4.4D.3.11 — Diagnóstico y sincronización de metadatos

D.3.10 validada en VPS y ejecutada por responsable: v5, interpret aceptado y conciliado 28.872 nano-USD, un MCP correcto; operations bloqueada antes de reserva por metadata_denied tras tres GET. Duración 16,153 s; total confirmado 216.480, reserva histórica 1.500.000, nueva reserva cero, scope cerrado/detenido. Hipótesis de retraso del uso agregado de clave, no demostrada: no se retuvo comprobación concreta ni metadata original. D.3.11 añade diagnóstico read-only con checks nombrados, comparación exacta contra 216.480 (no 960), detalles acotados de tarifas y 3 GET opcionales; no recupera causa pasada. Ensayo de sincronización offline: hasta tres GET adicionales de clave con esperas 1/2/4 s, solamente si la única discrepancia es uso igual al checkpoint confirmado inmediatamente previo y todos los demás checks pasan; coincidencia exacta y margen de 32 s obligatorios, sin renovar frescura de 60 s ni autorización de 180 s. 754/754 pruebas offline (13 nuevas), 13/13 escenarios. Sin migración, cambios al runner real, nuevo permiso, POST/MCP reales ni LIVE. Pendiente diagnóstico VPS antes de decidir integración. [Guía](experiments/F4_4D_3_11_METADATA_SYNC.md).
