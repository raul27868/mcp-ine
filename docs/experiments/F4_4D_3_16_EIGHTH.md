# F4.4D.3.16 — Octavo intento integrado

Runner 0.2.0, integración de delegated-final-v2 y plazo de autorización/adaptador de 180 s. El LLM confirma o se abstiene; Python determina el valor estadístico y las notas de alcance. Las otras cinco peticiones se mantienen.

## Validación reproducible
El borrador 0.1.1 pasó 876 pruebas en VPS. La integración posterior pasó 880/880 pruebas locales, incluidas 10 del octavo runner (migración, aislamiento, autorización, plazos, respuesta final y conciliación terminal). Solo fixtures y mocks para estas pruebas; no se ha migrado el ledger real ni realizado una consulta real.

## Preparación en VPS, desde la raíz de la rama f4-openrouter
```bash
python3 -m unittest discover -s tests -q
python3 -m experiments.agent_eighth_query --inspect
python3 -m backend.security.cli status
```
Antes de migrar: v7 cerrado, 6 filas y 6 marcadores, gasto 454536 nano-USD, retención 1500000, reserva nueva cero, stopped=true. No continuar ante discrepancias.

Tras validar, migrar únicamente con confirmación `PREPARAR OCTAVO PERMISO SIN GASTO`:
```bash
python3 -m experiments.agent_eighth_query --migrate
python3 -m experiments.agent_eighth_query --inspect
python3 -m backend.security.cli status
```
Resultado esperado v8 fresh, scope_stopped=true, filas y marcadores 0, gasto 454536, retención histórica 1500000, reserva nueva 0 y stopped=true. Se conservan siete diarios, las observaciones agregadas de v7, y una copia de seguridad. La migración no causa gasto. La compatibilidad con el ledger real aún debe verificarse allí.

## Ejecución posterior, solo con nueva autorización explícita
El CLI privado exige permiso interactivo y un ámbito fresh. Hasta 6 POST y 5 MCP, 0,01 USD máximo local nuevo, 0,0015 por etapa; sin reintentos de POST. Evidencia por etapa y prefijos agregados confirmados no regresivos; agregado inicial exacto, retención histórica intacta. Permiso máximo 180 s desde comprobación manual; la red y la reserva también quedan sujetas a plazos más cortos. No se garantiza máximo de factura, ruta exacta, límite preventivo de entrada ni tarifas adicionales. Campos nulos acotados no son ceros comprobados.

No realizar la consulta hasta validar la migración y obtener autorización específica. Revisión terminal con --inspect y --audit, recuperación --recover solo si procede, nunca volver a ejecutar tras consumir el permiso.
