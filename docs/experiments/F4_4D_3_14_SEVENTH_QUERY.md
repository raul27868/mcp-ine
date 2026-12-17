# F4.4D.3.14 — Séptima consulta integrada privada

D.3.13 autorizada para avanzar por el responsable. Se integra la política
de agregado diferido en un runner real, sin ejecutar inferencias durante
el desarrollo. Los resultados del sexto intento son la referencia de la
migración: v6 cerrado/detenido, un diario, 241.608 nano-USD confirmados
(25.128 del sexto intento), reserva histórica incierta de 1.500.000,
sin reserva nueva. No se presupone que hoy el contador remoto ya haya
convergido.

## Controles

- Migración local v6→v7 con confirmación propia, bloqueo exclusivo,
  backup v6 con permisos 0600, comprobaciones de integridad, seis diarios
  archivados y triggers de inmutabilidad. El global sigue detenido;
  solo se crea un scope fresco y detenido. No liberar hold anterior.
- Nuevo diario duradero `aggregate_observation`: etapa, observado,
  esperado, desfase, crédito neto, hash de petición y timestamp de
  evidencia. Triggers impiden editar/borrar observaciones; inspección
  comprueba orden, correspondencia con el diario, prefijos de costes,
  monotonía y crédito. Cada nueva reserva exige el ticket de observación
  una sola vez, ligado a petición/quote/etapa y límites fijos.
- Tres GET de metadatos frescos por etapa. Todas las comprobaciones del
  gate anteriores se conservan excepto la exigencia de exactitud
  instantánea del agregado después de la primera etapa. La política de
  D.3.13 solo permite un prefijo no regresivo del gasto confirmado de las
  etapas de la consulta actual; no admite atrasos de consultas previas.
  Se descuenta el desfase del crédito de clave y se exige espacio para
  cap y hold, manteniendo el suelo de crédito inicial y límites globales,
  diarios y de consulta. No se falsifica la respuesta de metadatos para
  reutilizar el gate exacto. No se reintenta POST.
- Conciliación individual exacta por ID y coste, identidad y uso, esquema
  y semántica, validación de referencias y todos los pins MCP. El replay
  de una generación de cualquiera de los seis diarios históricos se
  rechaza. Si falla el cargo individual, se detiene y conserva la reserva.
- Scope y autorización 180 s; evidencia por etapa 60 s; margen de
  admisión 32 s; exchanges hasta 15 s. 0,01 USD máximo local nueva
  consulta, reserva 0,0015 por etapa, 6 POST/5 MCP como máximo.
- `--audit` es un GET de clave explícito, terminal y read-only después
  de cerrar v7. Bloqueo exclusivo, sin mutar el ledger; distingue total
  confirmado exacto, prefijo atrasado, regresión, uso inesperado o cargo
  nuevo pendiente/no verificado. Nunca libera la reserva incierta ni
  autoriza más gasto. Si existe un POST pendiente con ancla, `--recover`
  es la recuperación GET-only existente, terminal y sin continuación.
  No se verifica convergencia final hasta efectuar auditoría posterior.
  Una futura consulta debe volver a exigir exactitud inicial.

## Validación offline

832/832 pruebas locales (26 nuevas). Se ejercita migración con toda la
cadena de backups, guards de archivo y observaciones, denegación de
permiso antiguo y ticket ausente/modificado, rechazo de replay histórico,
abstención con desfase anterior a la consulta, regresión, uso ajeno,
crédito insuficiente, cambio tarifa, caducidad, POST ambiguo o diferencia
de cargo, recuperación terminal y auditoría exacta/atrasada/regresiva/
inesperada/pendiente. Los tres flujos completos (exacto, retraso completo,
avance parcial) usan SDK y HTTP simulados, 6 POST/5 MCP ficticios;
202.752 nano-USD ficticios, total simulado 444.360, hold 1.500.000.
No se ha accedido al VPS ni a OpenRouter/INE; no se ha migrado ledger
real ni concedido permiso de gasto. No hay LIVE.

## Validación en VPS (sin gasto)

```bash
cd /opt/mcp-ine/pregunta-ine
git pull --ff-only origin f4-openrouter
python3 -m unittest discover -s tests -q
python3 -m experiments.agent_seventh_query --migrate
# introducir PREPARAR SEPTIMO PERMISO SIN GASTO
python3 -m experiments.agent_seventh_query --inspect
python3 -m backend.security.cli status
```

Esperado: schema_version 7, scope_state fresh, scope_stopped true,
journal_rows 0, post_markers 0, spent 241608, reserved 1500000,
historical_hold 1500000, query_reserved 0, stopped true.
Si no coincide, detener y reportar; no volver a migrar ni editar SQLite.

## Ejecución posterior, solo tras validación y decisión expresa

```bash
/opt/mcp-ine/ine-mcp/.venv/bin/python -m experiments.agent_seventh_query --execute
```

Consulta fija histórica de población de Madrid al 1/1/2025.
Antes de autorizar: workspace y saldo ≥0,10 USD, clave dedicada ≤2 USD
no renovable, sin uso concurrente, BYOK, autorrecarga o funciones de pago.
La primera lectura de uso debe igualar exactamente 241.608; si no,
no se reserva ni se hace POST. Solo si se han verificado las condiciones
y se aceptan los riesgos residuales, el TTY exige
`AUTORIZO SEPTIMA CONSULTA 0.01 USD 180 S Y CONTADOR DIFERIDO`.
La coincidencia casual de sumas no prueba exclusividad, el coste máximo
real, la ruta efectiva ni el límite preventivo de entrada siguen sin
garantía. Los metadatos adicionales nulos no son cero probado.
No repetir --execute ni reabrir el scope. Tras cierre:

```bash
python3 -m experiments.agent_seventh_query --inspect
python3 -m backend.security.cli status
python3 -m experiments.agent_seventh_query --audit
cat /opt/mcp-ine/private/f4-4d3-seventh/f4-4d3-results.json
```

Si hay reserva nueva pendiente, no continuar; evaluar recuperación
terminal por ID si existe ancla. La auditoría no demuestra ausencia de
cargos de la reserva histórica incluso si el agregado coincide.
