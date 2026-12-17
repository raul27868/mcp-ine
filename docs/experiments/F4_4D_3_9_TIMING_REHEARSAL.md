# F4.4D.3.9 — Rediseño temporal y reserva histórica incierta

D.3.8 validada y cerrada por responsable como diagnóstico: coste real acumulado 187.608 nano-USD, uso agregado de clave igual (delta 0), Activity tres nuevos registros, reserva incierta de 1.500.000 sin ancla ni recuperación automática, scope v4 cerrado/detenido. Marcador groups a edad de evidencia 59,526066 s, margen máximo 0,473934 s; no se recuperó la excepción exacta. La conciliación de tres llamadas consumió 35,834 s frente a 3,358 s de marca a completion. D.3.9 offline: autorización y scope virtuales de 180 s, evidencia 60 s por etapa, admisión mínima de 32 s (dos exchanges de 15 s + margen 2 s), comprobación antes de marcar y antes de enviar en fixture; revisión realista de metadatos sintéticos mediante gate existente y consumo agregado exacto. Reserva histórica sintética inmutable computada contra límites global, diario y crédito; no se liquida. 723/723 pruebas offline (11 nuevas), 14/14 escenarios, éxito simulado 117,4 s virtuales con seis POST y cinco MCP ficticios. El perfil delegated-v1 permanece. No hay migración v5, cambios al runner real, nuevo permiso, POST/MCP reales ni LIVE. Pendiente VPS y diseño/verificación específica de migración, reloj durable y revalidación real antes de cualquier nuevo intento.

## Validación sin gasto
Como mcp-ine en VPS:

```bash
cd /opt/mcp-ine/pregunta-ine
git switch f4-openrouter
git pull --ff-only origin f4-openrouter
python3 -m unittest discover -s tests -q
python3 -m experiments.agent_timing_rehearsal --demo
python3 -m backend.security.cli status
```

Esperado: 723 tests; demo 14/14, modo offline-virtual-timing, network_calls=0, real_ledger_used=false; éxito virtual a 117,4 s. El ledger real permanece spent_nano_usd=187608, reserved_nano_usd=1500000, stopped=true. No ejecutar cuarta consulta, ni cambiar esquema, ni usar CLI de conciliación manual.

## Diseño ensayado
- Plazo virtual de autorización y scope de 180 s, evidencia de 60 s renovada por etapa; margen mínimo propuesto de 32 s permite una petición y una consulta de generación de hasta 15 s cada una y 2 s adicionales. No es garantía de terminar, ni de poder completar los GET de reintento. El transporte simulado conserva el límite de exchange de 15 s. En futuro GET solo con plazo restante; sin reintentar POST.
- El fixture usa reloj virtual y validación de metadatos existente sobre payloads fabricados; mantiene la protección real de tiempo del harness original, sin alterar los límites de producción. El tiempo virtual no mide ni promete una latencia real. Los metadatos de cada etapa se confrontan con el uso acumulado confirmado, no se introduce una liquidación ficticia para la reserva anterior.
- La reserva histórica incierta simulada sigue como actual=NULL; triggers del fixture impiden update/delete, y se deduce conservadoramente de los límites global, diario y crédito. No se cuenta como gasto confirmado ni se resta de nuevo del cap de nueva consulta, que continúa en 0,01 USD. Una nueva reserva incierta bloquea más pasos. Los fixtures condensan historia confirmada en una fila sintética, no son una migración ni una copia de la base original.
- Los casos de evidencia caducada, margen insuficiente, cambio de tarifa/uso, crédito insuficiente, stop, expiración, error de identidad y POST ambiguo terminan sin continuación indebida. Los fallos tardíos en validación bloquean la cuarta llamada; el fallo entre reserva y marcador deja una reserva conservadora sin marcador.
- Para un futuro runner real: diseñar archivado inmutable de v4 con histórico exacto, protección frente a conciliación genérica e historial de generaciones, nuevo permiso TTY específico, actualización de evidencia key/catalog/endpoints por etapa asociada al reloj monotónico y a anclas de tiempo durables, plazos global/local y GET compatibles con revocación, protección de reserva ante pre-marcado y recuperación terminal. Revisar la contabilidad conservadora de retención cada día. No se aprueba todavía ninguna de estas operaciones sobre la base real.

## Criterio de cierre
Recibir resultados del VPS sin gasto y revisar el diseño antes de preparar migración o autorización para otra consulta.
