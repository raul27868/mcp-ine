# F4.4D.3.23 — Décimo runner privado (0.1.0)

## Estado aceptado

D.3.22 validada por el responsable en VPS (928/928 pruebas, 10/10 escenarios). La recuperación del noveno ya no encuentra cargo pendiente: 29.160 nano-USD conciliados, 531/121 tokens contabilizados, gasto confirmado y auditado 593.448 nano-USD, delta 0. v9 closed/stopped, una fila y un marcador POST, cero MCP/etapas locales, reserva histórica 1.500.000 intacta, reserva nueva cero. No se rehabilita el noveno scope.

## Integración

Nuevo `experiments.agent_tenth_query` separado del noveno, migración v9→v10 con respaldo exclusivo `budget-f4-4d3-tenth-backup.sqlite`, archivo de los nueve diarios, observaciones y diarios locales v9 (estos últimos vacíos), verificación del historial y protección de archivos SQL contra INSERT/UPDATE/DELETE ordinarios. No se modifica la reserva histórica, no se autoriza gasto mediante migración y el stop global permanece.

Se mantiene deterministic-fixed-v1, una sola inferencia interpret, cinco etapas Python y cinco MCP como máximo, cap y reserva nueva 1.500.000 nano-USD; permiso de 180 s, preflight agregado exacto y margen 32 s/frescura 60 s antes de POST. Una vez registrado el ancla durable (gen, coste y decisión semántica), la consulta de metadatos usa una ventana independiente solo GET: 2/4/8/12/16/20 s de espera tras 404, máximo siete GET, ventana 90 s, margen 30 s para etapas locales, timeout por intercambio hasta 15 s. No cambia el plazo del POST ni se repite; plazo absoluto de permiso y de scope sigue vigente mediante reloj monotónico y de pared. No se acepta un GET fuera de ventana. Rechazo de 404 persistente, plazo insuficiente, otros errores y coste no corroborado; conservar reserva pendiente si no hay liquidación. La recepción de metadatos no autoriza MCP: se exigen los gates económicos y semánticos existentes. La recuperación sigue siendo terminal, no reanuda trabajo aunque liquide. Los 30 s son margen experimental, no garantía temporal. No se garantiza coste máximo de factura externa, límite preventivo de entrada, ruta efectiva o ausencia de tarifas extras.

Pruebas offline con copias sintéticas, transporte ficticio y reloj desplazado: una secuencia integrada con seis 404 y un 200 tras 62 s virtuales; no se espera realmente ni se contacta OpenRouter. Se comprueba no repetición, control por margen, cargo discrepante, reserva persistente, cierre, recuperación terminal, y archivos v9 inmutables. La fixture reconstruye solo una forma coherente con los agregados históricos, no respuestas reales. No se ha desplegado, migrado en el VPS ni realizado inferencias.

## Validación en VPS (sin gasto)

Desde la raíz de la rama `f4-openrouter`:

```bash
git pull --ff-only origin f4-openrouter
python3 -m unittest discover -s tests -q
python3 -m experiments.agent_ninth_query --audit
python3 -m experiments.agent_tenth_query --inspect
```

Esperado: 943/943 pruebas; auditoría v9 exact_confirmed_total=593448; estado v9 cerrado/detenido, reserva 1500000 histórica, nueva cero, una fila/marcador y cero MCP. Ante discrepancia, no migrar.

Solo con los resultados esperados:

```bash
python3 -m experiments.agent_tenth_query --migrate
python3 -m experiments.agent_tenth_query --inspect
python3 -m backend.security.cli status
```

Consentimiento de migración sin gasto: `PREPARAR DECIMO PERMISO SIN GASTO`. Esperado v10 fresh/stopped, 0 filas nuevas, 0 marcas POST/MCP/etapas, 593448 gastado, 1500000 reserva histórica, reserva nueva 0. La migración no usa red. Comunicar resultados antes de iniciar el décimo intento. `--execute` requiere autorización separada, terminal interactiva y nueva verificación de cuenta, clave y condiciones; no ejecutar aún. `--recover` y `--audit` no emiten POST ni reabren scope. No se habilita LIVE general.
