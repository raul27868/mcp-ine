# Consolidación estable y cierre F3

Estado: preparación autorizada por el responsable; validación final pendiente. Versión 0.1.1. Base aceptada dev2 (65/65 pruebas y 8/8 visuales), diseño F3.9.3 aprobado 5/5. La única modificación Python prevista es VERSION; no hay nuevas dependencias, cambios funcionales ni modificaciones del MCP oficial.

## Puerta de aceptación

1. Checkout limpio en f3-mcp-explorer, actualización fast-forward y versión 0.1.1.
2. Ejecutar python3 -m unittest discover -s tests -v: 65/65 esperadas (no ejecutadas en esta preparación).
3. VPS: actualizar por fast-forward, ejecutar con el entorno oficial; banner 0.1.1, session, tools (cinco herramientas), stats sin llamadas, una consulta real de selección de operación, diagnose, save y exit sin errores. Confirmar que no se alteran respuestas originales. No es necesario repetir los nueve experimentos.
4. Responsable comunica resultados y acepta cierre con limitaciones.
5. Revisar comparación actualizada con main, exclusión de exportaciones/secretos y ámbito de cambios; merge autorizado sin force, etiqueta v0.1.1 sobre commit integrado y verificación de refs.

Comparación preliminar antes de esta preparación: main era ancestro de f3-mcp-explorer, 11 commits por delante y ninguno por detrás. Incluye cambios históricos F2 y F3, no solo el explorador. Revisar nuevamente antes del merge. No se afirma auditoría de secretos completa a partir de nombres de archivos.

## Evidencias y límites

[Evaluación](F3_MCP_EVALUATION.md), [hallazgos](F3_FINDINGS.md), [requisitos](F3_BACKEND_REQUIREMENTS.md), [backlog](F3_EXPLORER_BACKLOG.md), [aceptación dev2](F3_9_2C_VALIDATION.md), [diseño](F3_ORCHESTRATOR_DESIGN.md), [plan F4](F4_IMPLEMENTATION_PLAN.md).

Las pruebas sistemáticas de memoria, concurrencia, aislamiento, ciclo de vida y cierre se mantienen aplazadas a F4; contraste estadístico externo pendiente. F3 no certifica seguridad de producción. No se accede al VPS desde este cierre, no se consumen créditos, no se inicia F4, no se habilita LIVE. La autorización de F4 es independiente.

## Resultados finales

Pendientes de comunicación del responsable. No se ha realizado merge ni etiqueta.
