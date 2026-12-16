# F4.4D.3.3 — Segundo intento integrado privado (0.1.0)

D.3.2 aceptada por el responsable: 599/599 pruebas, 16/16 casos en VPS y 34752/0/stop confirmados. D.3.3 preparada, 615/615 pruebas offline; no se ha ejecutado ni migrado la base real desde el asistente.

## Alcance
Misma pregunta Madrid 2025-01-01, modelo y ruta solicitados, structured, seis etapas y cinco tools/call como máximo. Mismo ledger SQLite, sin reset. Backup exclusivo privado `budget-f4-4d3-second-backup.sqlite`; migración atómica v2 archiva journal, query_scope y query_policy anteriores con sufijo _first, conserva calls/control y crea scope nuevo fresh/stopped. El ejecutor antiguo rechaza v2. Histórico exacto 34752 nano-USD, reserva cero y stop global. Comparación de histórico con backup antes de abrir permiso y clave dedicada con uso acumulado exacto. No restaurar ni editar SQLite manualmente. Cualquier divergencia, fallo de migración o backup existente exige revisión; no repetir migración.

## Validación sin gasto
Desde el usuario mcp-ine, raíz del repositorio:
```bash
git pull --ff-only origin f4-openrouter
python3 -m unittest discover -s tests -q
python3 -m experiments.agent_second_query --inspect
python3 -m experiments.agent_second_query --migrate
python3 -m experiments.agent_second_query --inspect
python3 -m backend.security.cli status
```
Confirmar migración mediante PREPARAR SEGUNDO PERMISO SIN GASTO, sin otros procesos activos. Esperado versión 2, fresh, scope_stopped=true, journal_rows=0, post_markers=0, spent=34752, reserved=0, stopped=true. Compartir resultado antes de ejecutar.

## Ejecución posterior, solo tras revisión y autorización independiente
```bash
/opt/mcp-ine/ine-mcp/.venv/bin/python -m experiments.agent_second_query --execute
```
Comprobar workspace, saldo >=0,10 USD, clave dedicada <=2 USD sin renovación y sin uso concurrente, ausencia BYOK, autorrecarga y plugins/presets de pago. Confirmar en TTY dentro de 60 s con AUTORIZO SEGUNDA CONSULTA 0.01 USD Y METADATOS NULOS NO VERIFICADOS. Tres GET de metadatos sobre misma clave; discrepancia bloquea. Reserva local 0,0015 USD por etapa, cap local 0,01 USD; no máximo de factura garantizado. Perfil D.3.2 solo admite null/ausencia bajo condiciones acotadas, igualdad de precio nativo, texto-only, identidad y ceros requeridos; conserva advertencias. No prueba ausencia de tarifas, variante exacta ni cota preventiva de entrada. GET generación 404 puede repetir con 2/4/8 s, sujeto a plazo global; jamás POST.

Informe privado `/opt/mcp-ine/private/f4-4d3-second/f4-4d3-results.json`. Inspeccionar y, solo si hay reserva pendiente anclada, `python3 -m experiments.agent_second_query --recover` para GET terminal sin continuación. No repetir --execute, no usar runner antiguo, no LIVE. Validar respuesta y evidencia contra consulta B; abstención también puede ser resultado correcto, no declara éxito del objetivo.

## Pruebas
615/615 offline: 16 nuevas (migración, no repetición, stop administrativo, histórico/archivo alterado, permiso/uso antiguo, flujo simulado y runner SDK ficticio, generación anterior repetida, conciliación terminal, negativa sin clave/red). Sin conexiones reales ni credenciales. Pendiente comprobar VPS y cuenta en tiempo real.
