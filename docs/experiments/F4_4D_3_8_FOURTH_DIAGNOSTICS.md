# F4.4D.3.8 — Diagnóstico temporal, conciliación económica y revisión de tiempos

D.3.7 ejecutada: interpret, operations, tables aceptadas y conciliadas, tres MCP correctos (operación 450, tabla 59238); groups termina wire_post_failed sin completion registrada. 48,817 s desde inicio runner; cuatro marcadores no prueban cuatro POST recibidos. Coste confirmado 75.648 nano-USD, total histórico 187.608, reserva pendiente 1.500.000, scope v4 cerrado/detenido. D.3.8 añade diagnóstico read-only con tiempos durables, margen superior de frescura por marcador y comparación GET de uso agregado de clave, sin atribuir ni liquidar un cargo ambiguo. Permanece bloqueo: no migración, permiso nuevo, cambio de límites, POST, MCP ni LIVE. 712/712 pruebas offline (9 nuevas). Pendiente evidencia VPS/Activity y decisión posterior sobre separar vigencia de consentimiento, frescura tarifaria y tiempo total.

## Ejecutar sin inferencia
Como mcp-ine en VPS:

```bash
cd /opt/mcp-ine/pregunta-ine
git switch f4-openrouter
git pull --ff-only origin f4-openrouter
python3 -m unittest discover -s tests -q
python3 -m experiments.agent_fourth_diagnostics --inspect
python3 -m experiments.agent_fourth_diagnostics --metadata
python3 -m backend.security.cli status
```

El segundo diagnóstico realiza exclusivamente GET /api/v1/key con la clave privada. No imprime la clave ni identificadores de generación; no cambia el ledger. El delta de uso agregado no atribuye cargo a un marcador concreto; coincidencia tampoco prueba ausencia de cargo tardío. Si existe ancla durable, la recuperación previa `python3 -m experiments.agent_fourth_query --recover` solo permite GET por identificador anclado, sin nueva petición ni continuación. Si no hay ancla, resultado esperado ambiguous_without_recoverable_anchor, ningún GET y reserva intacta. No fabricar anclas ni liberar manualmente reserva. No repetir execute. En Activity comprobar número de inferencias, costes y estado en ventana temporal correcta y clave dedicada; ocultar datos personales. Solicitar evidencia adicional antes de decidir conciliación; si no es suficiente, mantener la reserva.

## Análisis temporal
- Frescura de evidencia económica: 60 s; el permiso interactivo también vence a los 60 s desde el inicio de la observación o metadatos, lo primero. Tiempo máximo de scope: 90 s; exchange HTTP máximo: 15 s, además recortado por plazo restante.
- El cronómetro de 48,817 s empieza en el runner, no en la comprobación manual. Los 60 s podrían haberse agotado aunque el runner marque menos. El marcador precede al envío y al recheck. Sin excepción original o telemetría de transporte no se puede atribuir wire_post_failed a una causa exacta.
- El margen del informe es el máximo a la marca considerando quote_time; no garantiza que hubiera margen al enviar ni que el servidor recibiera POST. Los tiempos entre settlement y reserva subsiguiente mezclan MCP y procesamiento local.
- Para una fase posterior, evaluar autorización total específica más larga (p. ej. 180 s como hipótesis), preservar frescura de tarifas y clave con GET por etapa y control acumulado, reservar tiempo mínimo para POST/GET antes de marcar, instrumentar fases con reloj monotónico y códigos saneados; no relajar tiempo por exchange, ni reintentar POST, ni ampliar límites económicos sin aprobación. Si no hay evidencia concluyente de cargo, no liberar el histórico pendiente.

## Pruebas
712 offline, incluidas 9 nuevas; inspect y metadata sin mutación, compare exacto, rechazo de recarga periódica, marker sin ancla, discrepancias agregadas, margen temporal y detección de cambio concurrente. Sin acceso VPS ni inferencias reales.
