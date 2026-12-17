# Arquitectura

## Estado experimental y arquitectura prevista

El diagrama siguiente representa la arquitectura futura; FastAPI y agente integrado todavía no están implementados; F4.2 validó una primera llamada privada de OpenRouter con conciliación y presupuesto detenido. En F3.8 el responsable evaluó el trayecto consola MCP Explorer v0.1.0 → subproceso MCP oficial por stdio → API INE, sin LLM. F3.9.1 consolidó las exportaciones históricas offline y quedó completada y validada por el responsable el 2026-11-30, sin nuevas conexiones al VPS ni cambios funcionales. F3 cerrada y aceptada con limitaciones el 2026-11-30; F4.1 offline aceptada el 2026-12-12.

La [evaluación](experiments/F3_MCP_EVALUATION.md) distingue errores MCP de errores funcionales internos, sesiones, periodos y cobertura parcial. El [diseño de requisitos futuros](experiments/F3_BACKEND_REQUIREMENTS.md) propone que el LLM interprete preguntas y seleccione candidatas, mientras Python impone secuencia, propiedad de contexto, validación de IDs, filtros del mismo objeto FK_Variable/Id, normalización, cálculos y fuentes. La especificación documental está aceptada en F3.9.1; su implementación y validación funcional siguen pendientes en sus fases correspondientes; no sustituyen los controles de seguridad existentes.

Las observaciones respaldan reutilización de contexto dentro de sesiones y ciertos rechazos de prerrequisitos, pero no prueban aislamiento concurrente completo. El paso 2 se permitió sin paso 1 en una sesión de control: el backend deberá imponer su propia secuencia. El resultado completo permanecerá como evidencia privada; el futuro contexto del LLM deberá deduplicarse y limitarse sin presentar un resumen parcial como exhaustivo.

```mermaid
flowchart TD
  U[Usuario] --> P[GitHub Pages]
  P --> D[DEMO estática]
  P -->|HTTPS LIVE autenticado| C[Cloudflare]
  T[cloudflared en VPS] -->|Conexión saliente 7844| C
  T --> B[FastAPI localhost:8000]
  B --> A[Agente con límites]
  A -->|stdio| M[MCP oficial INE]
  M --> I[API INE]
  A -->|HTTPS| O[OpenRouter]
  A --> S[SQLite privada]
```

La flecha del túnel indica quién inicia la conexión; el tráfico de aplicación viaja en ambos sentidos. No abrir puertos entrantes 80/443/8000 para este proyecto; mantener administración SSH restringida y servicios preexistentes intactos. Permitir salida 7844 TCP/UDP según transporte, HTTPS y DNS necesarios. MCP no escucha en red. Quick Tunnel genera hostname variable, no requiere dominio, no ofrece garantía de disponibilidad ni SSE; no es producción. Probar con backend inocuo y autenticación antes de conectar servicios de pago. La opción de correo de Quick Tunnel requiere navegador interactivo; no sustituye autorización de backend. Ver [documentación](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/) y [firewall](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/configure-tunnels/tunnel-with-firewall/).

## Componentes
Frontend estático: historial local opcional, chat, gráficos, evidencias y trazas sanitizadas. URL LIVE configurable; ningún secreto permanente. Backend: FastAPI, un worker inicialmente, cola acotada, cliente MCP y OpenRouter, validadores, cálculos permitidos, SQLite con TTL. MCP hijo aislado con entorno mínimo sin clave de inferencia. Agente: interpretar, validar llamada autorizada, obtener datos, comprobar unidad/periodo/territorio, calcular, responder con citas o abstenerse. No confiar en instrucciones del modelo ni ejecutar código que genere. Estado de MCP aislado por consulta/usuario.

## Organización futura
frontend/, backend/{agent,mcp_client,llm,security,analytics,storage}/, deployment/{systemd,cloudflare}/, tests/{unit,integration,security,benchmark}/, .github/workflows/. Publicar solo frontend. Instalación inicial uv + .venv + systemd, dependencias bloqueadas, configuración y datos externos; futura imagen Docker y volúmenes sin reescribir agente. Sin modelos locales, Redis ni bases vectoriales inicialmente.

## Diseño detallado F3.9.3 (aprobado, no implementado)

[Agente controlado](experiments/F3_ORCHESTRATOR_DESIGN.md), [máquina de estados](experiments/F3_STATE_MACHINE.md), [contratos](experiments/F3_LLM_CONTRACTS.md), [contexto](experiments/F3_CONTEXT_STRATEGY.md) y [plan F4](experiments/F4_IMPLEMENTATION_PLAN.md). Mantener los controles de seguridad vigentes. F4.2 aceptada con limitaciones. F4.3A valida contratos y recepción de propuestas offline; F4.3B implementa contexto por consulta y resolución de referencias en fixtures; F4.3C ensaya un flujo serial ficticio, evidencia de un caso y respuesta determinista. Adaptador y ejecución real, validación estadística general y aislamiento concurrente pendientes.

F4.3 aceptada como prueba offline. F4.4A reutiliza el cliente MCP stdio solo para initialize y tools/list con una ruta de descubrimiento fija, snapshot privado tras cierre y huellas de esquemas; no es aún el adaptador funcional. [Plan](experiments/F4_4_IMPLEMENTATION_PLAN.md).

F4.4B: experimento de consola limitado a una pregunta de población; pines de esquema, propuestas deterministas Python validando los contratos/contexto F4.3, adaptador a params oficial y diagnóstico, evidencia estadística específica y respuesta determinista. No es un adaptador general ni un servicio LIVE. [Guía](experiments/F4_4B_MCP_POPULATION.md).

F4.4C.1: adaptador offline de propuestas Chat Completions, vistas de datos por scope (Context 0.1.1), cuerpo inmutable y consumo único, sin despacho ni conexión. Dos vías excluyentes, validación de identidad declarada, estructura, referencias y límites locales; no verifica ruta exacta ni costes. [Guía](experiments/F4_4C_1_LLM_ADAPTER.md).

F4.4C.2: máquina de estados de contabilidad de consulta exclusivamente en SQLite temporal, reserva/diario y liquidación atómicos, cotas acumuladas, recuperación simulada sin reanudación. No está conectada al adaptador C.1, transporte ni ledger real. [Guía](experiments/F4_4C_2_QUERY_BUDGET.md).

F4.4C.3A: integración de propuestas C.1, contabilidad C.2 y F4.3C offline, punto de inyección Python local en flujos, pruebas de forma oficial B sintética, retorno solo tras liquidación, cierre ante error y stop al final. No cliente inferencia ni ledger real. [Guía](experiments/F4_4C_3_INTEGRATED_OFFLINE.md).

F4.4C.3B: comprobador de metadatos separado, tres GET allowlisted, sin transporte de generación ni ledger; informe de candidato, precios/límites y bloqueos. [Diseño durable pendiente](experiments/F4_4C_3B_READINESS.md).

F4.4C.3C: SQLite backup y migración aditiva versionada de una base histórica sintética, ámbito separado de permiso individual, lock Linux de proceso, journal C.2 reutilizado, parada terminal y recuperación solo contable. [Guía](experiments/F4_4C_3C_DURABLE_QUERY.md). No transporte, integración de producción ni apertura LIVE.

F4.4D.1: framing HTTP con fábrica inyectada, hash de bytes finales y diario durable en copia ficticia, propuesta structured en flujo de forma oficial B, corroboración exacta/modelo/uso antes de liberar al MCP simulado. [Guía](experiments/F4_4D_1_WIRE_INTEGRATION.md). Sin fábrica real ni ledger productivo conectados.

F4.4D.2A: backup privado de fuente legado SQLite de solo lectura, migración/ensayo en clones, stop administrativo revoca ámbito y conciliación legada deniega filas del journal; fábrica TLS futura usada exclusivamente para GET de metadatos. [Guía](experiments/F4_4D_2A_PRODUCTION_REHEARSAL.md). Sin permiso, driver ni migración productivos.

F4.4D.2B: migración productiva aditiva con backup privado e inspección de solo lectura, scope detenido, driver compartido D.1 y punto de inyección en MCP B, política de permiso temporal. No runner real D.3 ni ejecución de pago. [Guía](experiments/F4_4D_2B_PRODUCTION_GATE.md).

F4.4D.3: ejecutor de consola fijo que enlaza metadata autenticada y driver TLS con flujo MCP pinneado, permiso temporal y ledger migrado; resumen privado y recuperación terminal por GET. Sin generalización de preguntas, servicio web ni LIVE. [Guía](experiments/F4_4D_3_FIRST_QUERY.md); validación real pendiente.

F4.4D.3.1: proyección de ancla contable local en lectura estricta y metadatos GET de la generación conciliada, comparación de dominios de tokens y coste; conserva código de rechazo y datos acotados del completion previo al lookup en futuras trazas. Sin cambio de política ni reanudación. [Guía](experiments/F4_4D_3_1_DIAGNOSTICS.md).

F4.4D.3.2: hooks de identidad/uso/retry con defaults históricos intactos; perfil adaptado limitado a fixture durable, alias explícito de completion, dominios de tokens diferenciados, verificación de bytes texto-only y advertencias persistentes. [Guía](experiments/F4_4D_3_2_METADATA_ADAPTATION.md). Segundo scope productivo no implementado.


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
