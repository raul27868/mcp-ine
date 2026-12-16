# F4.4D.2A — Ensayo de preparación productiva (0.1.0, 2026-12-16)

D.1 aceptada por el responsable: 512/512 VPS y 18/18 escenarios, 2 respuestas y 16 abstenciones previstas, cero discrepancias, conexiones/contextos cerrados y ledger 960/0/detenido. Autoriza iniciar D.2, no ejecutar inferencia ni desbloquear presupuesto.

D.2 se separa en A (ensayo sobre copia real de solo lectura y revisión fresca de metadatos) y B (revisión de resultados, diseño/implementación de migración y permiso productivos, con aprobación específica antes de aplicar cambios reales). D.3 será la ejecución privada, que requiere autorización distinta. No se habilita LIVE.

## Qué se ha implementado

- backend/llm/agent_transport.py 0.1.1: fábrica TLS para el host fijo OpenRouter con verificación de certificado y nombre, rechazo de SSLKEYLOGFILE, timeout acotado y sin redirecciones en el cliente. No se conecta a POST en D.2A; el único uso real es la consulta GET de metadatos por la CLI explícita. No se lee clave para --demo/--rehearse.
- backend/security/budget.py: el stop administrativo también revoca el ámbito específico si ya existe la tabla query_scope, aunque el stop histórico esté activo; journal y control se actualizan en una transacción. Antes del marcador retiene y bloquea la reserva; con marcador retiene como incierta. Nunca descarta el coste. El reconciliador legado rechaza reservas del journal de ámbito. La parada espera el lock del intento en curso (no puede cancelarlo). No altera el esquema de una base legado; no se ejecuta stop sobre producción en este ensayo.
- experiments/agent_durable_query.py 0.1.2: schema de copia temporal query_scope (antes fixture_scope); todas las copias descartables se crean de nuevo. Admisión ligada a identidad de candidato y a fila histórica conservada, no reset global. No se proporciona vía para activar la base de producción. Reutiliza el driver D.1 únicamente en copias.
- --rehearse abre el fichero fijo /opt/mcp-ine/private/budget.sqlite **en SQLite mode=ro y query_only**. Rechaza enlaces, permisos laxos, fichero excesivo, sidecars/WAL/journal pendiente, esquema o estado no esperado. Exige schema legado v0, una fila histórica conciliada (reserva histórica 0.01 USD, coste 960 nano-USD), ninguna pendiente y stop. Si el entorno no coincide, se bloquea, no intenta corregir. Copia por SQLite backup a directorio temporal privado bajo el mismo directorio privado, comprueba integridad y filas; huella del original antes/después sin exponer ID ni huella. Migra exclusivamente copias; las elimina al finalizar normalmente. Ante SIGKILL puede quedar copia privada temporal; no publicarla ni usarse como ledger real.
- --metadata hace exactamente tres GET (key/models/endpoints) con la nueva fábrica TLS, deadline 15 s por GET, evidencia de antigüedad <=60 s. Compara los campos y valores de tarifas históricos, identidad declarada, slug canónico y structured/response_format. No consulta /credits, ni usa clave de gestión, ni crea autorización. El resultado sigue siendo review_required/live_ready=false, no un permiso. La inspección no garantiza aceptación de schemas, tarifa final, máximo de entrada ni variante real.

## Validación reproducible

```bash
python3 -m unittest discover -s tests -q
python3 -m experiments.agent_production_rehearsal --demo
python3 -m experiments.agent_production_rehearsal --rehearse
python3 -m experiments.agent_production_rehearsal --metadata
python3 -m backend.security.cli status
```

Usar desde raíz como mcp-ine; cerrar cualquier ejecución de prueba concurrente. --demo usa una base ficticia; --rehearse lee la real y ejecuta el ensayo en clones privados; --metadata usa red solo de lectura, clave ya instalada en VPS y el mismo candidato anterior. No compartir copias de base ni claves; pegar únicamente JSON sanitizado de comandos. No ejecutar nada con --execute ni cambiar stop. En --rehearse no usar ruta alternativa; si devuelve blocked, comunicarlo antes de intentar corregir.

532/532 pruebas locales (20 nuevas). --demo 8/8 comprobaciones: integridad del original y snapshot, seis POST/GET y cinco MCP simulados, parada administrativa (subproceso real de CLI sobre copia) antes del marcador y con ancla, bloqueo de reserva/dispatch/reconcile legados, prohibición segunda autorización y revocación de permiso aún no usado. También test de stop concurrente con intento simulado, rechazo de fuente incoherente y configuración TLS sin sockets reales. En éxito, gasto simulado 360000 nano-USD, histórico 960 conservado, reserva 0; incertidumbre de parada retiene reserva hasta corroboración terminal. Son valores de clones, no gasto real.

En VPS esperar --rehearse status=rehearsal_passed, matched=scenarios=8, source_unchanged=true, production_ledger_read=true, production_ledger_migrated=false y real_ledger_modified=false. --metadata status=review_required, meta GET=3, revisar indicadores reales; no es necesario que todos sean true y un cambio no se autoriza automáticamente. Ledger real final 960/0/stopped=true.

## Límites / siguiente puerta

No se ha aplicado migración productiva ni implementado un comando de concesión del permiso real; la política de stop, integración y TLS se ha ensayado en copia/mocks. No se prueba TLS real hasta que el responsable ejecute GET. El siguiente paso D.2B requiere validar resultados de copia real y metadatos, revisar integración de driver real y MCP oficial, observación fresca de cuenta (saldo >=0.10 USD, clave dedicada no renovable limit<=2 USD, BYOK/pagos/autorrecarga y concurrencia desactivados), cap local propuesto de 0.01 USD por consulta, cotas y riesgo residual. La aceptación histórica de riesgo para F4.2 no autoriza esta consulta nueva. Cargos extra e identidad exacta y cota preventiva de prompt siguen sin demostrarse: se bloquea por defecto y no se presenta la estimación de tokens como máximo facturable. La autorización D.3 será explícita e individual.
