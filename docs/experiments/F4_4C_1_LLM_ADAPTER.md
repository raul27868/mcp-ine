# F4.4C.1 — Adaptador de propuestas LLM offline (0.1.0)

## Cierre B

El responsable comunica 392/392 pruebas VPS en 4,898 s y una consulta real MCP el 2026-12-15 con cinco SUCCESS, pines coincidentes, contextos y sesión cerrados, sin LLM ni ledger. El resultado informado es 7.113.886 personas definitivas en la Comunidad de Madrid a 2025-01-01, tabla 59238 de ECP, escala 1E0, con fuente y filtros consistentes con F3. Esta cifra fue obtenida realmente según la ejecución comunicada, no fijada por el cliente. Ledger posterior 960 nano-USD, reserva cero y stop=true. El responsable acepta cierre B y autoriza C exclusivamente offline, manteniendo el bloqueo. Se conserva el snapshot en el VPS privado; no se ha accedido al VPS ni publicado la evidencia bruta. B es un ensayo de una sola pregunta, no una evaluación de generalización ni de concurrencia.

## Desglose C

- C.1: construcción de petición y adaptación de respuesta de proveedor, fixtures de ambos formatos y pertenencia contextual.
- C.2: diseño y pruebas offline de protocolo de presupuesto por consulta (incluyendo reserva, liquidación, discrepancias, POST sin reintento, evidencia duradera y recuperación GET tardía).
- C.3: diseño de puesta en marcha acotada, preflight de modelo, endpoint, capacidades, costes, saldo y autorización de reactivación; revisión de límites y riesgo residual. No incluye reactivar el ledger real.
- D: primera integración real LLM+MCP previa aceptación específica separada, sin LIVE.

## C.1 — Implementación

backend/agent/llm_adapter.py construye un cuerpo similar a Chat Completions sin transportarlo. No contiene cliente HTTP, clave, endpoint de red, ni ledger. El modelo/versión observada, ruta solicitada y proveedor declarado se configuran explícitamente desde Python; el demo usa solo nombres ficticios. Una variante de modelo no se acepta automáticamente: el identificador de salida debe ser el explícitamente esperado, sin inferir equivalencias. La coincidencia del proveedor declarado no certifica el endpoint exacto (exact_route_verified=false) ni costes (cost_verified=false, billing_authorized=false). No se ha seleccionado un modelo real para C1 ni probado que sus capacidades sean compatibles con estos esquemas.

Se construye una solicitud no streaming, max_tokens=1500, sin fallback solicitado y con require_parameters, reasoning desactivado solicitado. Dos alternativas excluyentes: response_format JSON Schema estricto o una función propose_etapa con selección forzada, sin llamadas paralelas solicitadas. Estas son especificaciones para revisar en etapas posteriores; no certifican que el proveedor las acepte o cumpla.

Contexto: QueryContext.proposal_view expone solo candidatos de la etapa, etiquetas, referencias locales, padres, selecciones previas y campos de interpretación; no expone campos de IDs oficiales, trace_ref, propietario, nonce ni claves. Las etiquetas y la pregunta son datos no confiables, no instrucciones; el control efectivo es validación Python, no confiar en el prompt. La propuesta no autoriza despacho, incluso si es válida. No se publica texto del modelo como respuesta. Etiquetas/interpretación no proporcionan aún toda la riqueza semántica que requerirá el agente real.

Scope de Python unido a una preparación inmutable, máximo una pendiente, consumo único incluso ante rechazo, IDs de generación no repetidos dentro de la sesión. Cualquier error de contrato cierra adaptador y contexto sin reintento. Máximos provisionales: 10 preparaciones por consulta, 90 segundos comprobados antes/después de operaciones locales, pregunta 2000 caracteres; 16.000 bytes de petición serializada incluyendo esquema, 128 KiB de respuesta, sin truncar candidatos. El límite de bytes no es un contador de tokens ni una garantía de coste. Se exige uso declarado prompt_tokens <=16000 y completion_tokens <=1500 por respuesta y suma consistente; eso es control a posteriori, no presupuesto preventivo ni prueba de facturación. Los límites acumulados y el control antes del envío corresponden a C.2/C.3.

Recepción: JSON acotado y sin claves duplicadas, una elección index=0, finish_reason esperado (stop / tool_calls), rol assistant, una sola vía de salida, rechazo de error, negativa, reasoning no vacío, canales desconocidos/competidores, identidad discrepante y uso declarado inválido. Se valida el contrato F4.3 y el scope/contexto/parentalidad antes de aceptar. No se ejecutan funciones reales de MCP.

## Validación reproducible

```bash
python3 -m unittest discover -s tests -q
python3 -m experiments.agent_llm_adapter --demo
python3 -m backend.security.cli status
```

414/414 offline (22 nuevas). Demo: 12 propuestas ficticias válidas (6 etapas x 2 formatos), 8 respuestas rechazadas (modelo/proveedor incorrectos, múltiples choices, truncada, refusal, límite de tokens, función ajena, canal mixto), cierre en escenarios negativos. Pruebas adicionales de scope/replay, referencia ajena, padres, límites, privacidad de campos y JSON. No se realizan llamadas de red, MCP o LLM, ni se abre ledger. Presupuesto real debe continuar 960/0/stopped=true. Pendiente VPS y aceptación C.1; C.2/C.3/D no implementadas ni autorizadas para ejecución de pago.

Actualización: responsable comunica 414/414 VPS, 12 válidas/8 rechazos esperados y ledger 960/0/detenido. C.1 validada. Se prepara [C.2](F4_4C_2_QUERY_BUDGET.md) bajo autorización offline existente.
