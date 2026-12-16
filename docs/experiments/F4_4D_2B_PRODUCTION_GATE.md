# F4.4D.2B — Preparación del control productivo (0.1.0)

D.2A aceptada por el responsable: 532/532 en VPS y 8/8 controles del ensayo; tres GET y ledger histórico intacto. D.2B prepara la migración y el gate de una consulta. No habilita LIVE ni incorpora comando de inferencia real. D.3 requiere aceptación separada, implementación del punto de entrada autorizado y nueva evidencia.

## Qué cambia
- `agent_production_gate --inspect`: lectura SQLite mode=ro/query_only, versiones 0/1, compara huella, permisos y ausencia de sidecars; no reserva.
- `--migrate`: acto local explícito y sin gasto; exige TTY y texto MIGRAR SIN GASTO. Debe ejecutarse sin procesos concurrentes. Valida histórico único 960 nano-USD, stop global y esquema legado. Backup SQLite exclusivo privado `budget-f4-4d2-backup.sqlite` (0600), fsync, lock `f4-4d-query.lock` y migración aditiva en transacción; conserva todas las filas antiguas. Nunca sobrescribe backup o lock, ni restablece el presupuesto. Si falla, conservar archivos y revisar; no repetir ni borrar ni restaurar automáticamente.
- Ámbito durable candidato: fresh/stopped tras migración, una activación posible, cierre irreversible; el stop administrativo también revoca el ámbito. Reserva y marcador de POST antes de envío, comprobación del hash, conciliación antes de permitir siguiente etapa. Los POST no se reintentan; GET 404 acotado.
- Driver compartido con D.1, admite fábrica TLS verificada y punto de inyección en flujo MCP B con inventario fijado. El runner real que ate metadatos frescos a la misma clave, compruebe workspace y obtenga consentimiento en terminal NO se entrega en D.2B. La prueba usa exclusivamente fábrica ficticia y MCP ficticio.
- Política propuesta para D.3: pregunta fija de población Madrid 2025-01-01, máximo seis llamadas, 16000/1500 tokens por llamada, acumulados 60000/9000. 1.500.000 nano-USD por reserva local (0,0015 USD), incluye 720.000 nano-USD de margen operativo para riesgo de cargos adicionales, no una cota demostrada; techo local consulta 0,01 USD y stop ante exceso, no máximo de factura. Resto de evidencia y precios igual a D.2A, rechazo si cambia candidato/tarifa o clave. Evidencia manual y metadata <=60 s, sin refresh, no se reanuda si caduca. Consentimiento futuro específico: AUTORIZO UNA CONSULTA 0.01 USD Y RIESGO RESIDUAL. No reutilizar F4.2.
- Para D.3: comprobar manualmente saldo >=0,10 USD, clave dedicada no renovable <=2 USD, BYOK desactivado sin claves externas, sin auto-recarga, presets/plugins de pago o uso concurrente. Vincular misma clave a GET y POST; revisar coste real exacto, límites de entrada no demostrados, tarifas desconocidas, variante de ruta no verificada, aceptación del esquema no probada. Un fallo de metadatos de uso puede detener la primera llamada aun si fue cobrada. Recuperación real terminal específica sigue pendiente; preservar reservas inciertas, nunca reactivar/reintentar.

## Validación VPS

Desde raíz como mcp-ine:
```bash
python3 -m unittest discover -s tests -q
python3 -m experiments.agent_production_gate --demo
python3 -m experiments.agent_production_gate --inspect
python3 -m backend.security.cli status
```
Esperado: 547/547, demo 3/3, real_llm_calls=0, real_mcp_calls=0, network_calls=0, spending_authorized=false, live_ready=false. Antes de migrar: schema_version=0, ledger 960/0/stopped=true. Si difiere, detener.

La migración real solo tras revisión y autorización local del responsable, sin procesos concurrentes:
```bash
python3 -m experiments.agent_production_gate --migrate
# Escribir MIGRAR SIN GASTO cuando lo solicite
python3 -m experiments.agent_production_gate --inspect
python3 -m backend.security.cli status
```
Esperado: migrated_stopped, schema_version=1, scope_state=fresh, scope_stopped=true, journal_rows=0, post_markers=0; 960/0/stopped=true. No copiar el DB ni su backup a Git. Si falla, preservar y comunicar solo diagnóstico seguro. No llamar al programa de primera inferencia F4.2, no activar gasto. Pendiente aceptación D.2B y decisión D.3.

547/547 offline ejecutadas, 15 nuevas; tres escenarios: éxito ficticio 6 POST/6 GET/5 MCP, 360960 nano-USD totales incluidos 960 históricos; POST incierto y lookup no disponible conservan 1500000 nano-USD, detienen consulta y deniegan segundo permiso. No prueba TLS real POST ni el comportamiento real del proveedor. Migración VPS todavía no efectuada por el asistente.
