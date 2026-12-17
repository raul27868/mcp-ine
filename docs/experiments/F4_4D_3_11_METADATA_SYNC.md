# F4.4D.3.11 — Diagnóstico y sincronización económica

D.3.10 validada en VPS y ejecutada por responsable: v5, interpret aceptado y conciliado 28.872 nano-USD, un MCP correcto; operations bloqueada antes de reserva por metadata_denied tras tres GET. Duración 16,153 s; total confirmado 216.480, reserva histórica 1.500.000, nueva reserva cero, scope cerrado/detenido. Hipótesis de retraso del uso agregado de clave, no demostrada: no se retuvo comprobación concreta ni metadata original. D.3.11 añade diagnóstico read-only con checks nombrados, comparación exacta contra 216.480 (no 960), detalles acotados de tarifas y 3 GET opcionales; no recupera causa pasada. Ensayo de sincronización offline: hasta tres GET adicionales de clave con esperas 1/2/4 s, solamente si la única discrepancia es uso igual al checkpoint confirmado inmediatamente previo y todos los demás checks pasan; coincidencia exacta y margen de 32 s obligatorios, sin renovar frescura de 60 s ni autorización de 180 s. 754/754 pruebas offline (13 nuevas), 13/13 escenarios. Sin migración, cambios al runner real, nuevo permiso, POST/MCP reales ni LIVE. Pendiente diagnóstico VPS antes de decidir integración.

## Validación sin gasto
Como mcp-ine en VPS:

```bash
cd /opt/mcp-ine/pregunta-ine
git switch f4-openrouter
git pull --ff-only origin f4-openrouter
python3 -m unittest discover -s tests -q
python3 -m experiments.agent_metadata_sync --inspect
python3 -m experiments.agent_metadata_sync --metadata
python3 -m experiments.agent_metadata_sync --demo
python3 -m backend.security.cli status
```

Esperado: 754 tests, 13/13 escenarios. inspect valida ancla quinta de 28.872 y v5 cerrado, 216.480 confirmados, 1.500.000 hold anterior, reserva nueva cero. metadata realiza tres GET allowlist key/models/endpoints y revela checks que fallan hoy, no los originales. Si current_metadata.exact_match=true, la hipótesis de retraso temporal es compatible, pero no queda demostrada. Si failed_checks contiene otros motivos, revisar antes de decidir cualquier cambio. No imprimir clave, generación ID ni respuesta cruda. No repetir quinta consulta ni liquidar hold.

## Sincronización propuesta y ensayada offline
El esperado es el total de liquidaciones corroboradas del ledger; se permite esperar solo si el uso coincide exactamente con el checkpoint inmediatamente anterior de una liquidación real, sin discrepancias adicionales. Consumo menor distinto, mayor, inválido, diferencia incluso sub-nano, cambios de modelo/ruta/tarifa, parámetros, clave o crédito bloquean. Sin redondear ni corregir ledger por uso agregado. Solo lecturas adicionales de clave, máximo tres, esperas 1/2/4 s; cada GET limitado al menor de 15 s o tiempo restante descontando margen 32 s; no refrescar ventana del catálogo ni autorización por reintentar clave. Después de cada respuesta se revalida el conjunto completo; si no coincide exactamente o no hay margen, detener. El ensayo no emite permiso para inferir. La futura integración debe reutilizar gate._permission completo después de la coincidencia y mantener bloqueo, límites y test de no-replay. No se ha modificado el runner real.

## Pruebas
754 pruebas offline (13 nuevas), 13/13 escenarios: exacto inicial, convergencia tras uno/dos GET, retraso persistente, uso inesperado alto/bajo, tarifas cambiadas, crédito, vigencia insuficiente, cambio de privilegios, dato inválido y fallo GET. Diagnóstico de ledger sintético y protección contra alteración. Sin red real en pruebas.
