# F4.4D.3.5 — Tercer intento integrado privado (0.1.0)

D.3.4 validada según confirmación del responsable; ledger real 67968 nano-USD, reserva cero y stop. D.3.5 preparada; ningún gasto, conexión real o migración real por el asistente.

## Cambios
- Migración atómica v2→v3 con backup exclusivo privado `budget-f4-4d3-third-backup.sqlite`; exige segundo intento cerrado/conciliado, exactamente un interpret liquidado por 33216 nano-USD con identidad válida, semántica rechazada y contadores reportados 628/126 y contabilizados 628/129; histórico total 67968. Conserva calls/control y archiva los tres objetos del segundo scope con sufijo _second; conserva _first y verifica los backups previos. No reset. Nuevo scope fresh/stopped, antiguos ejecutores rechazan v3. Stop administrativo sigue operativo. No se admiten generaciones de los dos journals previos.
- Runner fijo nuevo, mismo modelo/ruta, perfil semantic-v1 y política limitada D.3.4. Las búsquedas de interpret se canonicalizan a un subconjunto aprobado de términos Python; no se envía al MCP texto libre generado por el modelo. Se mantienen los requisitos de selección, fechas, territorio, dimensiones, filtros, evidencia, schemas MCP fijados y conciliación previa a continuación. Diagnóstico de forma y nombres de campos; no contenido bruto.
- Nuevo consentimiento independiente en terminal, metadatos frescos con misma clave y gasto acumulado exacto. Máximo local 0,01 USD y reserva 0,0015 por etapa; no máximo factura garantizado. Hasta seis POST y cinco herramientas; ningún POST repetido. GET de generación 404 acotado y condicionado a deadline. Advertencias de null/cache write no prueban cero; ruta exacta/unidades adicionales/límite preventivo de entrada siguen no verificados. El plazo del permiso puede agotar la consulta antes de seis etapas; se abstiene.

## Validación sin gasto
Desde usuario mcp-ine y raíz repositorio:
```bash
git pull --ff-only origin f4-openrouter
python3 -m unittest discover -s tests -q
python3 -m experiments.agent_semantic_refinement --demo
python3 -m experiments.agent_third_query --inspect
python3 -m experiments.agent_third_query --migrate
python3 -m experiments.agent_third_query --inspect
python3 -m backend.security.cli status
```
Confirmar migración exactamente PREPARAR TERCER PERMISO SIN GASTO, sin otro proceso activo. Esperado versión 3, fresh, scope_stopped=true, journal_rows=0, post_markers=0, spent=67968, reserved=0, stopped=true. Compartir la inspección antes de ejecutar. Si falla o existe backup, no repetir ni editar/restaurar SQLite.

## Ejecución posterior, solo tras revisión y autorización independiente
```bash
/opt/mcp-ine/ine-mcp/.venv/bin/python -m experiments.agent_third_query --execute
```
Comprobar workspace, saldo >=0,10 USD, clave dedicada <=2 USD sin renovación ni uso concurrente, ausencia BYOK, autorrecarga y plugins/presets de pago. Confirmar en TTY dentro de 60 s AUTORIZO TERCERA CONSULTA 0.01 USD Y METADATOS NULOS NO VERIFICADOS. No repetir --execute. Ante fallo, inspección; si existe reserva pendiente recuperable por ancla, --recover exclusivamente GET y conciliación sin continuación. Informe privado `/opt/mcp-ine/private/f4-4d3-third/f4-4d3-results.json`. Si respuesta completa, contrastar evidencia con B (7.113.886 personas en Madrid, 2025-01-01, fuente y filtros comprobados anteriormente). No LIVE.

## Pruebas ejecutadas
657/657 offline (20 nuevas), demo de semántica 18/18. Pruebas de migración, histórico/archivos/backup, consentimiento, uso de clave histórico, revocación, replay, recuperación, ejecución SDK ficticia con equivalencias y canonicalización, campos vacíos, pines alterados, no gasto ante rechazo. Simulaciones no garantizan calidad del LLM real ni éxito del recorrido; todo pendiente VPS. 
