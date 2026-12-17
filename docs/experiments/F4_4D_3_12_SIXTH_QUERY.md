# F4.4D.3.12 — Integración de sincronización económica y preparación del sexto intento

D.3.11 autorizada para avanzar por el responsable; diagnóstico real de metadatos aún pendiente de confirmar antes de migrar o ejecutar. D.3.12 prepara v5→v6 con backup v5 y cinco diarios archivados, historial y triggers preservados, 216.480 nano-USD confirmados y 1.500.000 de reserva incierta histórica intacta. Sexto runner privado delegated-v1: 180 s autorización/scope, 60 s evidencia por etapa, 32 s de margen antes de marcar y enviar, 15 s por exchange. Integra hasta tres GET adicionales key, esperas 1/2/4 s, únicamente si el único fallo es consumo idéntico al checkpoint durable inmediatamente anterior de la consulta actual; primera etapa exige exactitud sin retry histórico. No reinicia plazos; revalida gate completo con uso exacto y timestamp original antes de reservar. Preserva cap 0,01 USD y reserva 0,0015 por etapa (hold anterior descontado en disponibilidad global/diaria/crédito); máximo seis POST/ cinco MCP. 774/774 pruebas offline (20 nuevas), runner simulado completo con retraso y convergencia, fallos persistentes, discrepancias adicionales y no repetición. No se ha accedido al VPS, migrado la base real, emitido nuevas inferencias ni autorizado gasto. Pendiente lectura real, migración manual, inspección y autorización TTY posterior. No hay garantía de coste máximo de factura, ruta exacta o límite preventivo de entrada.

## Preparación sin gasto
Como mcp-ine en VPS:

```bash
cd /opt/mcp-ine/pregunta-ine
git switch f4-openrouter
git pull --ff-only origin f4-openrouter
python3 -m unittest discover -s tests -q
python3 -m experiments.agent_metadata_sync --metadata
```

Esperar 774 tests. Diagnóstico de solo lectura previo a migración: current_metadata.exact_match=true, observed_usage_nano_usd=216480, failed_checks=[] (se mantienen los riesgos residuales documentados). Si difiere, detener y reportar; no atribuir éxito actual a prueba del motivo histórico del fallo.

Solo si coincide:

```bash
python3 -m experiments.agent_sixth_query --migrate
```

Confirmar únicamente `PREPARAR SEXTO PERMISO SIN GASTO`. Backup privado v5: budget-f4-4d3-sixth-backup.sqlite. La reserva de groups de la cuarta consulta sigue actual=NULL, sin gen, no recuperable automáticamente. No se declara coste cero ni se altera la reserva; se cuentan los 1.500.000 contra disponibilidad global, diaria y crédito (se mantiene el cap local de 0,01 USD para la consulta nueva).

```bash
python3 -m experiments.agent_sixth_query --inspect
python3 -m backend.security.cli status
```

Esperado schema_version=6, scope_state=fresh, scope_stopped=true, journal_rows=0, post_markers=0, spent_nano_usd=216480, reserved_nano_usd=1500000, historical_hold_nano_usd=1500000, query_reserved_nano_usd=0, stopped=true. Si difiere, detener y reportar. No repetir migración ni resetear ledger.

## Ejecución posterior, solo tras revisar estado y nueva autorización
```bash
/opt/mcp-ine/ine-mcp/.venv/bin/python -m experiments.agent_sixth_query --execute
```
Confirmar `AUTORIZO SEXTA CONSULTA 0.01 USD 180 S Y SINCRONIZACION ECONOMICA` solo tras revisar workspace, saldo >=0,10 USD, clave dedicada <=2 USD no renovable, sin uso concurrente, BYOK, autorrecarga, prestaciones de pago y aceptar riesgos residuales. Se mide con reloj monotónico y UTC desde inicio comprobación manual; confirmar antes de 60 s. Deben mantenerse las condiciones manuales durante los 180 s; no es una verificación automática de saldo real ni BYOK. Antes de cada etapa, calcular checkpoint desde las liquidaciones durables en la consulta actual. Revalidar uso, precios, catálogos y parámetros vía tres GET, fresco 60 s desde primer GET. Si únicamente falla el uso y coincide exactamente con el previo local, tres posibles GET key, esperas 1/2/4 s. Mantener el plazo inicial; después de sincronizar revalidar gate completo con importe exacto y tiempo original; margen 32 s antes de marcar y antes de enviar. Primera etapa no reintenta por retraso histórico; discrepancia no reconocida, tarifa/cap cambiante, sincronización persistente o falta de tiempo bloquea. Máximo 15 s por exchange, GET retries solo si queda plazo, nunca POST repetido. Una revalidación lenta puede causar abstención; 180 s no garantizan completar seis etapas. Los costes adicionales y ruta exacta siguen no garantizados.

Si se responde correctamente, esperar seis etapas validadas, seis POST, cinco MCP, 0 de nueva reserva pendiente y 1.500.000 de reserva histórica. Informe privado f4-4d3-sixth/f4-4d3-results.json conserva comprobaciones y discrepancias nombradas, no payload bruto; metadata_get_count cuenta intentos, no confirma recepción. Inspección y recuperación terminal según estado; no se considera el hold histórico como una llamada de la consulta nueva. No repetir POST ni usar conciliación manual del hold.

## Validación
774 pruebas offline, 20 nuevas. Fixture v5 reproduce las sumas y estados de la prueba quinta, sin datos reales de generaciones. Migración, integridad de archivos, triggers, stop, plazo, consulta completa con GET de clave adicional simulado, fallo persistente y de otros checks, margen y recuperación terminal comprobados. Ninguna inferencia real ni migración real durante desarrollo.
