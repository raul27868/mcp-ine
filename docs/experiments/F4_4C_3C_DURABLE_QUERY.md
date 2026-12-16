# F4.4C.3C — Ensayo de control persistente (0.1.0, 2026-12-16)

C.3B cerrada y aceptada por el responsable: 468/468 pruebas VPS, demo y tres GET reales sin POST, 15/15 endpoints, ruta declarada única darkbloom/int4, slug canónico coincide con el ID fechado histórico. Contexto 1048576 y máximo de salida 65536; límite de entrada no declarado, parallel_tool_calls no declarado, tarifas adicionales incompletas. Clave no renovable con límite 2 USD y gasto 960 nano-USD, ledger real 960/0/detenido. Escenario únicamente de tokens: 2736005 nano-USD para seis llamadas con límites acumulados; no representa límite de factura. D sigue bloqueada.

## Alcance e invariantes

- Ensayo exclusivamente offline en Linux. Una fábrica crea directorio temporal privado, ledger histórico **sintético** 960/0/stop y copia mediante SQLite backup. Migración aditiva versionada 0→1 con comprobación de integridad, historial intacto y transacción única. No se lee, migra ni modifica el ledger de producción; no hay argumento CLI para rutas.
- El stop global histórico se mantiene activo incluso durante el ensayo. La autorización **ficticia** de duración máxima 90 s abre un único ámbito separado; una vez usado o interrumpido nunca se vuelve a abrir. No se incluye comando de reactivación global. Los límites de C.2 (seis etapas, costes y tokens acumulados) se reutilizan; los 960 históricos cuentan para límites globales, no para el coste de la consulta ficticia.
- Exclusión entre procesos mediante flock no bloqueante sobre un fichero privado preexistente, y serialización de operaciones del handle. El proceso posee el lock durante toda la consulta. No se sustituye el fichero de lock durante el ensayo. SQLite guarda reservas, journal, marcador individual y liquidación atómicamente. No existe POST ni transporte real; el marcador es una simulación.
- Tras cierre o interrupción, no se reanuda el flujo ni se libera propuesta alguna. Reserva sin marcador se retiene conservadoramente; con marcador y sin ancla es incierta; con ancla puede conciliarse con fixture de metadatos exactos una sola vez, sin reabrir autorización. Tras liquidación ya persistida se mantiene el coste y se impide una nueva consulta. 
- Las pruebas provocan terminación abrupta de procesos (os._exit), incluida transacción de marcador sin commit, y fallos SQL antes de completar reserva/liquidación, además de concurrencia, expiración, marcador duplicado y discrepancia de coste. No son pruebas de corte eléctrico, caída de máquina completa, FS dañado ni robustez ante un proceso hostil con el mismo UID.

## Validación reproducible

```bash
python3 -m unittest discover -s tests -q
python3 -m experiments.agent_durable_query --demo
python3 -m backend.security.cli status
```

490 pruebas offline (22 nuevas); demo 6/6:
- complete_query: seis marcadores/liquidaciones y respuesta ficticia; consulta 360000 nano-USD, total sintético 360960; origen histórico inalterado; proceso competidor y segundo permiso denegados.
- crash_reserved: reserva 410000, 0 marcadores, parada.
- crash_uncommitted: reversión del marcador no comprometido, 0 marcadores, reserva retenida.
- crash_attempted: un marcador, 410000 retenidos, sin ancla.
- crash_anchored: un marcador, 410000 retenidos hasta recuperación ficticia; liquidación 60000, total 60960, reserva cero y sin continuar.
- crash_settled: coste 60000 conservado, reserva cero, no nueva autorización.

Todos los ámbitos usados terminan cerrados; el stop global sintético permanece activo. Esperar real_ledger_used=false, network_calls=0, real_llm_calls=0, real_mcp_calls=0, spending_authorized=false, live_ready=false. El status del ledger real debe seguir 960/0/stopped=true. Pendiente VPS y aceptación.

## Antes de inferencia real

Este es un ensayo de persistencia sobre bases descartables, no una migración productiva o gate de transporte verificado. La implementación real requiere política de permiso separado explícita, integración y prueba de exclusión con *todos* los procesos existentes y stop operativo, protocolo de despacho real y recuperación privada, preflight fresco, comprobaciones manuales de cuenta/BYOK/autorrecarga y decisión explícita sobre incertidumbres de precios, límites y ruta. No hacer migración ni ejecutar POST sin revisión y autorización separadas. Tampoco abrir LIVE.

## Cierre por el responsable — 2026-12-16

Confirmación de todos los resultados esperados: 490/490 VPS, 6/6 casos, ledger 960/0/detenido. C.3C aceptada. D.1 autorizada sin gasto: [integración HTTP offline](F4_4D_1_WIRE_INTEGRATION.md).
