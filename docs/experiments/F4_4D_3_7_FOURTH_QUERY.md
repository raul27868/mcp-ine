# F4.4D.3.7 — Cuarto intento de consulta integrada real

D.3.6 validada por el responsable. D.3.7 prepara un cuarto scope privado e independiente, perfil delegated-v1, con migración v3→v4 sin gasto (histórico 111.960 nano-USD, tres diarios archivados, reserva cero y bloqueo global intacto). 703/703 pruebas offline (23 nuevas); 23/23 escenarios delegated-v1. Runner integrado probado con transporte simulado, sin POST ni MCP reales. Requiere inspección VPS de scope fresh/stopped y autorización interactiva específica para una única consulta; máximo local 0,01 USD, reserva 0,0015 por etapa, hasta seis POST y cinco MCP, no máximo de factura garantizado. No repetir POST; recovery GET terminal si procede. Caducidad de autorización de 60 s puede interrumpir una consulta completa. Ruta exacta, metadatos residuales, tarifas adicionales y límite preventivo de entrada no garantizados.

## Preparación sin gasto (usuario mcp-ine en VPS)
```bash
cd /opt/mcp-ine/pregunta-ine
git switch f4-openrouter
git pull --ff-only origin f4-openrouter
python3 -m unittest discover -s tests -q
python3 -m experiments.agent_fourth_query --migrate
```
Confirmar únicamente con `PREPARAR CUARTO PERMISO SIN GASTO`. Backup privado v3 `budget-f4-4d3-fourth-backup.sqlite`; se mantienen los anteriores y las tablas históricas.

```bash
python3 -m experiments.agent_fourth_query --inspect
python3 -m backend.security.cli status
```
Esperado: schema_version=4, scope_state=fresh, scope_stopped=true, journal_rows=0, post_markers=0, spent_nano_usd=111960, reserved_nano_usd=0, stopped=true. No ejecutar si difiere; comunicar estado al responsable.

## Ejecución posterior, solo tras revisión y autorización específica
```bash
/opt/mcp-ine/ine-mcp/.venv/bin/python -m experiments.agent_fourth_query --execute
```
Comprobar workspace, saldo >=0,10 USD, clave dedicada <=2 USD no renovable, sin BYOK, autorrecarga, prestaciones de pago ni concurrencia. Confirmar en TTY con `AUTORIZO CUARTA CONSULTA 0.01 USD Y METADATOS NULOS NO VERIFICADOS` solo aceptando los riesgos residuales. El permiso dura 60 s desde la observación: no prolongar ni repetir. Pregunta fija de población Madrid 2025-01-01. Esperado en caso de éxito: evidencia de tabla 59238 y 7.113.886 personas según verificación previa, no valor preinyectado en el modelo; todos los pasos validados y conciliados. Si faltan datos o vence el permiso, abstención y cierre.

Al terminar consultar `--inspect` y `backend.security.cli status`. Informe privado `/opt/mcp-ine/private/f4-4d3-fourth/f4-4d3-results.json`. Si queda una reserva pendiente con generación anclada, revisar antes de `--recover` (GET, sin continuación ni POST). Nunca reintentar la consulta ni resetear el ledger. No habilitar LIVE.

## Validación
703 pruebas offline, incluyendo migración, archivos y backup, rechazo de generaciones previas, permiso antiguo, stop, recuperación terminal, simulación del runner de seis etapas, inyección, fecha incorrecta, grupo ausente y schema pins divergentes. 23/23 escenarios del perfil delegated-v1. Sin gasto ni acceso al VPS en desarrollo.
