# F4.4 — Integración experimental acotada

Objetivo: pasar del flujo F4.3 ficticio a una consulta real trazable por consola, sin habilitar LIVE. Aceptación independiente de cada etapa; no se presupone autorización para llamadas reales de pago.

| Etapa | Alcance | Criterio de aceptación |
|---|---|---|
| A | Inventario real de metadatos MCP: initialize, tools/list y cierre | Cinco nombres conocidos, esquemas completos conservados, commit/SDK, sin tools/call, sin LLM, sin ledger |
| B | Adaptador MCP real con propuestas controladas por Python, una consulta estadística de población y fecha concretas | Argumentos cotejados con esquemas A, IDs descubiertos en sesión, cobertura y filtros, evidencia con unidad/periodo/escala/territorio/fuente; aborto seguro y cierre; presupuesto bloqueado |
| C | Adaptador LLM y protocolo de coste, inicialmente offline | Contratos de salida, variantes de modelo/ruta, reconciliación tardía y registro duradero, límites acumulados, no repetir POST ambiguo; diseño de reactivación explícito, sin modificar ledger real |
| D | Ensayo integrado real de una consulta por consola | Autorización separada del responsable, control actualizado de gasto, modelo y proveedor, respuestas validadas, conciliación y bloqueo ante incertidumbre, prueba de trazabilidad y cierre |

B pendiente de revisar inventario A y de autorización de tools/call reales. Como caso candidato (no definitivo) se considera población de Madrid a 1 de enero de 2025, aclarando el ámbito territorial antes de la consulta. No reutilizar IDs ficticios ni asumir estructuras de F4.3. Verificar reglas de periodo/nult y metadatos contra el MCP real. C/D no autorizan reactivar presupuesto: F4.2 dejó limitaciones de coste máximo, identidad exacta y ruta; gestionar expresamente el riesgo y dejar stop activo por defecto. F4.5/F4.6 y LIVE quedan fuera.

## F4.4A — Inventario 0.1.0

Nuevo comando sin consola interactiva reutiliza la sesión stdio de MCP Explorer. Solo permite la ruta fija initialize y todas las páginas tools/list; no realiza tools/call, lectura de recursos, llamada OpenRouter, uso del ledger ni cambios en el MCP oficial. El MCP oficial sí se inicia como proceso local real; no se afirma que su implementación interna no pueda acceder a la red. Con --no-sync no se solicita actualizar dependencias. Se conserva el snapshot original de metadatos en /opt/mcp-ine/private/f4-4a/session-*.json, modo 0600 tras cierre exitoso del proceso. Reporta cinco nombres, huellas SHA-256 canónicas de esquemas y versión SDK/commit; un esquema de salida ausente se representa como null y no demuestra compatibilidad. Si faltan herramientas o esquemas esenciales o el commit, no da inventario listo. El resultado inventory_ready significa inventario disponible para revisar, no validación formal del JSON Schema ni compatibilidad funcional. No ejecutar herramientas ni utilizar datos del catálogo como instrucciones.

Desde el usuario mcp-ine y raíz del repositorio:
```bash
python3 -m unittest discover -s tests -q
/opt/mcp-ine/ine-mcp/.venv/bin/python -m experiments.agent_mcp_inventory
python3 -m backend.security.cli status
```

378/378 offline ejecutadas (8 nuevas). En VPS esperamos 378 pruebas, inventory_ready, 5 herramientas requeridas, tools_call_count=0, real_llm_calls=0, ledger_used=false, session_closed=true, schema_compatibility_verified=false y ledger 960/0/stopped=true. Revisar JSON de metadatos privado antes de compartir; no incluir credenciales, datos de cuenta, rutas privadas innecesarias ni evidencias en Git. No confundir la prueba local con la verificación VPS. El responsable debe comunicar resultado y aportar los esquemas reales para decidir B.

Actualización 2026-12-15: A validada 378/378 VPS e inventario revisado (diez huellas). B preparada: [consulta fija MCP](F4_4B_MCP_POPULATION.md), 392/392 offline y reproducción histórica. Pendiente VPS y aceptación B. No se inicia C ni se reactiva ledger.

Actualización 2026-12-15: B aceptada (392/392 VPS, cinco SUCCESS y 7.113.886 Personas, ledger detenido). C se divide en C.1 adaptación de propuestas, C.2 presupuesto/conciliación offline y C.3 preflight/autorización para D. C.1 preparada (414/414 offline, 12 válidas/8 rechazadas), pendiente VPS; [guía](F4_4C_1_LLM_ADAPTER.md). No se inicia C.2/C.3/D ni se reactiva ledger.

Actualización 2026-12-15: C.1 validada (414/414 VPS, demo y ledger intacto). C.2 [control económico offline](F4_4C_2_QUERY_BUDGET.md) preparada, 441/441 offline, cuatro casos reproducibles. Pendiente VPS y aceptación C.2; C.3/D y reactivación real pendientes.

Actualización 2026-12-16: C.2 validada (441/441 VPS, cuatro casos). C.3A [integración offline](F4_4C_3_INTEGRATED_OFFLINE.md) preparada, 451/451 offline y 39/39 casos; pendiente VPS. Se distingue C.3B revisión de metadatos de solo lectura y diseño durable previo a D. Sin autorización de gasto, ledger real bloqueado.

Actualización 2026-12-16: C.3A aceptada (451/451 VPS y 39/39 escenarios, ledger 960/0/detenido). C.3B [revisión de solo lectura](F4_4C_3B_READINESS.md) preparada, 468/468 offline. Pendiente informe real de metadatos y materialización del protocolo durable; D y LIVE no autorizados.

Actualización 2026-12-16: C.3B aceptada (468/468 VPS, tres GET de metadatos, límites/tarifas incompletos). C.3C [control durable offline](F4_4C_3C_DURABLE_QUERY.md) preparada, 490/490 offline, seis escenarios. Pendiente VPS y aceptación C.3C; gate real, migración productiva y permiso separado pendientes. D no autorizada.

Actualización 2026-12-16: C.3C aceptada (490/490 VPS, 6/6 escenarios y ledger real intacto según responsable). D se divide en D.1 [integración HTTP offline](F4_4D_1_WIRE_INTEGRATION.md), D.2 revisión/ensayo de integración productiva y autorización económica individual, D.3 ejecución privada y evaluación. D.1 preparada (512/512 offline, 18/18); pendiente VPS. No se autoriza D.2/D.3, migración real ni LIVE por este cambio.

Actualización 2026-12-16: D.1 aceptada (512/512 VPS y 18/18). D.2A [ensayo de integración productiva sobre copia y revisión GET](F4_4D_2A_PRODUCTION_REHEARSAL.md), 532/532 offline y 8/8 controles. D.2B queda para validar y preparar integración/permiso productivos separados; D.3 ejecución requiere nueva autorización. No se aplica migración real ni se activa presupuesto en A.

Actualización 2026-12-16: D.2A aceptada (532/532 VPS, 8/8 controles). D.2B [gate productivo](F4_4D_2B_PRODUCTION_GATE.md) preparado, 547/547 offline y 3/3 escenarios, pendiente VPS y migración local explícita sin gasto (stop global y scope detenidos). D.3 requiere runner, autorización nueva, evidencia fresca, recuperación real y evaluación; LIVE no habilitado.

Actualización 2026-12-16: D.2B aceptada por responsable (547/547 VPS, migración v1 verificadas, scope fresh detenido, 960/0). D.3 [primera consulta integrada privada](F4_4D_3_FIRST_QUERY.md) preparada, 565/565 offline y 4/4 escenarios. Ejecución solo con autorización local nueva; recuperación terminal y evaluación pendientes en VPS; sin LIVE.

Actualización: D.3 realizada por el responsable; abstención en interpret, cero tools/call, conciliación terminal 33.792 nano-USD, acumulado 34.752, reserva cero, detenido. D.3 abierta. [D.3.1 diagnóstico](F4_4D_3_1_DIAGNOSTICS.md) 577/577 offline, ajuste de trazabilidad y diagnóstico real de solo lectura/GET pendiente; no nuevo POST, no relajación de controles.

Actualización 2026-12-17: D.3.1 aceptada (577/577 VPS, diagnóstico completo, ledger 34752/0/detenido); D.3.2 [perfil adaptado offline](F4_4D_3_2_METADATA_ADAPTATION.md) preparado, 599/599 y 16/16 casos. Validación VPS pendiente; no nuevo permiso, política real anterior intacta, D.3.3 no autorizada, LIVE bloqueado.
