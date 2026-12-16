# F4.4C.3A — Integración completa offline (0.1.0)

## Cierre C.2

El responsable comunica 441/441 pruebas VPS (5,074 s), cuatro escenarios con resultados esperados: seis liquidaciones y 360000 nano-USD sintéticos en consulta completa, recuperación tardía sin reanudar, POST ambiguo retenido y exceso contabilizado con stop. Ledger real 960 nano-USD gastados, reserva 0, detenido. C.2 validada; C continúa bajo autorización offline existente (2026-12-16).

## Integración C.3A

experiments.agent_integrated_offline enlaza propuestas C.1, contabilidad C.2 y flujo F4.3C: se prepara el cuerpo de petición inmutable desde scope, se genera su SHA-256, se reserva, se registra el marcador de intento, se ancla ID y coste de completion antes de validar semántica, se registra resultado semántico una vez, se liquida contra metadato generation independiente y solo entonces se devuelve autorización interna de continuación al flujo simulado. No se despacha MCP ni se emite respuesta si la liquidación está pendiente, es incierta o el modelo/contrato/contexto/uso es inválido. La aceptación interna de contexto puede ocurrir antes de liquidar; el driver no devuelve control hasta liquidación y cierra contexto ante fallo. Si una propuesta no válida tiene coste corroborado, se contabiliza igualmente.

La simulación usa RouteSpec ficticio, estimación de entrada de 8000 tokens asumida por fixture y salida de 1500 (max_tokens solicitado), tarifas de C.2. Reserva por intento 1410000 nano-USD; gasto ficticio 60000, total nominal 360000. No hay estimador/tokenizador real ni cota garantizada de factura. Los 0,01 USD y topes de tokens son cuotas de laboratorio, no autorización. Se conserva solo hash del cuerpo y metadatos de coste/identidad en base SQLite temporal, sin texto ni credenciales. Ledger temporal se detiene al terminar cada consulta, incluso la exitosa; no hay reanudación. Una recuperación tardía concilia después de cerrar contexto, sin volver a comenzar. No se accede al ledger real ni a ninguna red/SDK MCP.

C.2 0.1.1 incorpora ancla de completion con semántica pendiente y registro semántico único; no libera una propuesta que no se ha validado. Los flujos F4.3C y B (0.1.1) admiten un punto de inyección Python local para ensayos; sus CLI existentes conservan comportamiento (sin LLM). No se proporciona vía de ejecución real con este driver. Se verifica además el flujo B con payloads sintéticos de forma oficial y decisiones fijas recodificadas como respuestas de fixture; no constituye prueba de calidad de selección LLM libre, ni de compatibilidad real del proveedor con JSON Schema. Se mantienen limitaciones de B y F4.3.

## Validación reproducible

```bash
python3 -m unittest discover -s tests -q
python3 -m experiments.agent_integrated_offline --demo
python3 -m experiments.agent_integrated_offline --case success
python3 -m backend.security.cli status
```

451/451 offline ejecutadas (10 nuevas). 39/39 escenarios (32 previos más siete económicos), 2 respuestas sintéticas, 1 aclaración, 36 abstenciones previstas, todos contextos/fixtures cerrados, todos ledger temporales detenidos. El caso exitoso registra seis liquidaciones, cinco herramientas ficticias, 360000 nano-USD sintéticos y cero reserva. Fallos nuevos: presupuesto inicial insuficiente (0 marcadores/0 MCP), POST ambiguo, lookup tardío, coste discrepante, exceso de coste, identidad declarada errónea y metadato de uso adicional desconocido (todos antes de la cuarta herramienta MCP, sin respuesta). 7/7 nuevos rechazos conforme esperado; reserva retenida en casos inciertos, recuperación tardía no reanuda. Pruebas adicionales de ancla/semántica y B con forma oficial sintética. real_llm_calls=0, real_mcp_calls=0, network_calls=0, real_ledger_used=false, live_ready=false. El ledger real debe permanecer 960/0/stopped=true. Pendiente VPS y aceptación expresa.

## C.3B — Preparación de autorización (pendiente, no implementación ni gasto)

Antes de D, completar una revisión separada **solo de lectura** y diseño durable de ejecución. No ejecutar el primer probe de F4.2, que era específico de una única inferencia y no del agente. No reactivar ledger ni habilitar transporte de inferencia en C.3A.

1. Elegir candidato y formato (structured o tool); recopilar metadatos de catálogo y endpoint exacto frescos (GET) y revisar compatibilidad declarada de parámetros, contexto, máximo salida, identidad del modelo solicitado y versión que devuelve. Candidato histórico qwen/qwen4-35b-a3b / darkbloom/int4: la versión devuelta fue distinta y la ruta exacta no probada. No asumir vigencia de tarifas o disponibilidad. Fijar por separado los IDs esperados y proveedor, no aceptar variantes automáticamente; verificar qué metadatos permiten identificar endpoint real. Probar compatibilidad semántica en un ensayo separado si no puede verificarse a priori.
2. Verificar límites de entrada/salida reales, presupuesto acumulado, todas tarifas conocidas incluidas request, reasoning, búsquedas, medios, herramientas, cache y extras; campos no anunciados no son cero. El máximo real sigue sin probarse. Aplicar cota conservadora y límites explícitos; cuantificar y documentar los riesgos residuales antes de pedir autorización. No usar la tarifa ficticia ni presentar su gasto simulado como estimación de un proveedor.
3. Verificar cuenta y clave dedicada, límite y saldo (clave y cuenta independientemente), no renovación, sin autorrecarga, BYOK, plugins/presets o uso concurrente. La clave anterior tiene gasto histórico; no exigir falsamente que sea virgen. Elegir nueva clave dedicada o reconciliar y revisar explícitamente el uso anterior. No compartir secretos. Evidencia fresca y consentimiento separado previo al envío, con límite total de una consulta, sin gasto autorizado por ahora.
4. Diseñar diario real en directorio privado, migración versionada (no modificar ledger actual en C.3A), marcadores de intento únicos, recuperación de crash, revalidación antes de POST, exclusión mutua/lock de envío y stop persistente. Conservar 960 nano-USD históricos y todas reservas; no resetear ni borrar. Reactivación solo para una consulta expresamente autorizada, sin endpoints públicos, con parada al finalizar o incertidumbre. No liberar reservas ambiguas; GET de reconciliación sin POST ni reanudar. Probar con fixtures, incluyendo fallos de persistencia, reinicio y concurrencia. C.2 temporal no es prueba de estos aspectos reales.
5. Conectar adaptador y flujo B con política semántica acotada a pregunta fija y argumentos oficiales, validación de evidencia y generación determinista. B integrado aquí utiliza decisiones Python codificadas en fixture; falta la decisión real del modelo. No permitir que modelo elija herramientas arbitrarias, IDs u otros datos no autorizados. No LIVE.
6. Si persiste cualquier impedimento, no ejecutar D. Requiere aprobación explícita nueva y evidencia fresca, no solo el OK de las 451 pruebas. El gate final debe devolver bloqueado por defecto.

D y LIVE no autorizados. C.3A termina en ensayo offline; C.3B (preflight de metadatos y diseño del protocolo real) es el siguiente punto de control, no implica gasto.

## Validación del responsable — 2026-12-16

451/451 VPS, 39/39 escenarios, 2 respuestas, 1 aclaración, 36 abstenciones y siete fallos económicos conforme esperado. Sin red, LLM/MCP real ni ledger real; éste conserva 960/0/detenido. C.3A aceptada. Siguiente punto de revisión: [C.3B](F4_4C_3B_READINESS.md).
