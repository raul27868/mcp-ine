# F4.4D.3.10 — Adaptación del runner y preparación del quinto intento

D.3.9 validada por el responsable. D.3.10 prepara migración v4→v5 sin gasto y runner privado delegated-v1 de quinto intento: backup v4, cuatro diarios archivados, triggers contra modificación/borrado de histórico (incluida conciliación genérica), verificación del histórico y reserva incierta de 1.500.000 nano-USD, gasto histórico 187.608, scope nuevo detenido. Reserva histórica cuenta contra presupuesto global, diario y crédito; no se declara cargo ni se libera. Nuevo permiso TTY específico, autorización 180 s medida desde observación manual, scope máximo 180 s, 60 s frescura por etapa mediante hasta 3 GET (key/model/endpoint), margen mínimo 32 s antes de marcar y reenviar al transporte, 15 s máximo por exchange. Sin cambio de cap local 0,01 USD y reserva 0,0015 por etapa; hasta 6 POST/5 MCP. 741/741 pruebas offline (18 nuevas), runner de seis etapas con mocks, bloqueo por tarifa/consumo/margen, no repetición y recuperación terminal verificados. No se ha accedido al VPS, ejecutado migración real, autorizado gasto ni habilitado LIVE. Pendiente inspección VPS y nueva autorización. Las condiciones del workspace deben mantenerse durante todo el permiso; no se garantiza máximo de factura, ruta exacta o límite preventivo de entrada.

## Preparación sin gasto
Como mcp-ine en VPS:

```bash
cd /opt/mcp-ine/pregunta-ine
git switch f4-openrouter
git pull --ff-only origin f4-openrouter
python3 -m unittest discover -s tests -q
python3 -m experiments.agent_fifth_query --migrate
```

Confirmar únicamente con `PREPARAR QUINTO PERMISO SIN GASTO`. Backup privado v4: budget-f4-4d3-fifth-backup.sqlite. La reserva de groups de la cuarta consulta sigue actual=NULL, sin gen, no recuperable automáticamente. No se crea un cargo cero ni se altera la reserva; se cuentan los 1.500.000 contra disponibilidad global, diaria y crédito (se mantiene el cap local de 0,01 USD para la consulta nueva).

```bash
python3 -m experiments.agent_fifth_query --inspect
python3 -m backend.security.cli status
```

Esperado schema_version=5, scope_state=fresh, scope_stopped=true, journal_rows=0, post_markers=0, spent_nano_usd=187608, reserved_nano_usd=1500000, historical_hold_nano_usd=1500000, query_reserved_nano_usd=0, stopped=true. Si difiere, detener y reportar. No repetir migración ni restablecer ledger.

## Ejecución posterior, solo tras revisar estado y nueva autorización
```bash
/opt/mcp-ine/ine-mcp/.venv/bin/python -m experiments.agent_fifth_query --execute
```
Confirmar `AUTORIZO QUINTA CONSULTA 0.01 USD 180 S Y RESERVA HISTORICA INCIERTA` solo tras revisar workspace, saldo >=0,10 USD, clave dedicada <=2 USD no renovable, sin uso concurrente, BYOK, autorrecarga, prestaciones de pago y aceptar riesgos residuales. La autorización se mide con reloj monotónico y UTC desde inicio comprobación manual; el consentimiento debe escribirse antes de 60 s. Deben mantenerse las condiciones manuales durante los 180 s; no es una verificación automática de saldo real ni BYOK. Antes de cada etapa, comprobar uso confirmado, precios, catálogos y parámetros vía tres GET, fresco 60 s desde primer GET; margen mínimo 32 s antes del marcador y antes del envío. Máximo 15 s por exchange y GET retries solo si queda plazo, nunca POST repetido. Una revalidación lenta puede causar abstención; 180 s no garantizan completar seis etapas. Los costes adicionales y ruta exacta siguen no garantizados.

Si se responde correctamente, esperar seis etapas validadas, seis POST, cinco MCP, 0 de nueva reserva pendiente y 1.500.000 de reserva histórica. Informe privado f4-4d3-fifth/f4-4d3-results.json. Inspección y recuperación terminal de la consulta quinta con `--inspect` y `--recover` según estado. La recuperación no considera el hold histórico como una llamada de la consulta nueva. No repetir POST ni usar conciliación manual del hold.

## Validación
741 tests offline, 18 nuevas. Fixture v4 reproduce sumas e identidades/estados, no contiene datos reales de generaciones. Migración, integridad de archivos, triggers, stop, plazo, nueva consulta completa con transporte y MCP simulados, revalidación y recuperación posterior comprobadas. Ninguna inferencia real ni migración real durante desarrollo.
