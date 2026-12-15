# F4.4B — Consulta real MCP acotada (Agent MCP Population 0.1.0)

## Aceptación A y alcance

Responsable comunica 378/378 VPS, inventory_ready, cinco herramientas, SDK 2.3.0, commit oficial 36cba9cd601a14de1853b8f3fa6a58d87f646609, una página, cierre y ledger 960/0/detenido. Entrega el inventario privado; se revisan los cinco esquemas de entrada/salida y se recalculan sus 10 SHA-256, coincidentes con la salida VPS. A queda validada. Todos los inputs oficiales requieren envoltura params; las salidas declaran un objeto con result de tipo string (JSON interior). Las formas de fixture F4.3 no eran las del transporte oficial.

Se prepara una sola consulta: **¿Cuál era la población residente en la Comunidad de Madrid el 1 de enero de 2025?** Se elige esta por ser la misma pregunta de EXP-001 (F3). El ámbito es Comunidad Autónoma, no municipio. Sin pregunta libre, sin modelo, sin OpenRouter, sin ledger, sin LIVE.

## Flujo y guardas

- Un proceso y sesión stdio reutilizando MCP Explorer. Descubrir las cinco herramientas y comprobar exactamente las huellas de ambos esquemas contra A, commit registrado y SDK previo a tools/call. No certifica checkout limpio, compatibilidad semántica general ni identidad del proceso por criptografía. --no-sync, sin actualizar SDK.
- Cinco llamadas estadísticas como máximo, en orden fijo, sin reintentos. Cada llamada tiene timeout de 30 s, además de un timeout global de 90 s para el flujo/transportes. La limpieza del SDK puede prolongar la salida; no se garantiza un máximo físico de 90 s. No hay acceso a claves ni presupuesto. No se ejecutan textos del servidor, next_step, comandos o URLs.
- Selección de una única candidata por nombre y código ECP y CCAA_SDET; todos los IDs provienen de respuestas de esta sesión. El contexto F4.3 valida propuestas estructuradas construidas por Python y referencias por consulta. Solo se proyectan candidatas que cumplen la política fija; completitud de la respuesta no equivale a catálogo universal. Se exigen las tres dimensiones conocidas, una categoría por grupo (Todas las edades, Madrid, Comunidad de, Total), y los pares FK:Id provienen del mismo objeto. No se reusan IDs históricos como entrada.
- Fecha explícita, date=20250101:20250101, no nult; det=2 y tip=AM. Diagnóstico de canales/errores/truncamiento; exigir coincidencias completas en operación/tablas/grupos, no truncamiento en valores. Abortar ante ausencia/ambigüedad, padre incorrecto, error funcional/de protocolo, interrupción o incompatibilidad. No afirma conformidad general del JSON Schema.
- Validación de una serie/observación, fuente de tabla INE con IDs y nombres seleccionados, filtros y periodo aplicado, metadatos de las tres categorías y las dos categorías adicionales de población/número, unidad Personas, escala 1E0, fecha de medianoche local +01:00, periodo 1 de enero, año 2025 y calidad Definitivo, entero no negativo. El literal observado históricamente "Conceptos demógraficos" se reconoce tal cual. Si cambia un literal o revisión estadística, abstenerse para revisar, no adivinar.
- Respuesta determinista desde evidencia; el número histórico no se introduce como criterio de aceptación. No hay cálculos ni validación estadística universal. Snapshot de operaciones en privado 0600 después de cierre correcto. No mostrar respuesta si falla cierre/guardado. Si hay error de comunicación con cierre no confirmado no se afirma que haya quedado cerrado ni se reintenta. No reutilizar sesión.
- Pruebas independientes offline con fixtures ficticios (IDs y 1234 personas sintéticos), SDK falso y guardas, sin red. Adicionalmente se reprodujeron offline las cinco peticiones iguales a S1/op3,5,7,9,11 de E03 (SHA-256 histórico corroborado, véase F3_EVIDENCE_MANIFEST.md), con respuesta histórica de 7.113.886 Personas. La evidencia original queda privada, no es una consulta actual ni se añade a Git.

## Validación VPS

Desde mcp-ine, raíz del repositorio:
```bash
python3 -m unittest discover -s tests -q
/opt/mcp-ine/ine-mcp/.venv/bin/python -m experiments.agent_mcp_population --execute
python3 -m backend.security.cli status
```

392/392 pruebas offline ejecutadas (14 nuevas). El segundo comando ejecuta realmente hasta cinco consultas MCP de lectura al INE, explícitamente mediante --execute. No invoca LLM. Esperamos status=answered, schema_pins_matched=true, mcp_call_attempts=5, 5 SUCCESS, context_closed/session_closed=true, fuente y filtros comprobados, snapshot privado /opt/mcp-ine/private/f4-4b/session-*.json. Estado real del ledger debe seguir 960/0/stopped=true. Si se abstiene, conservar evidencia, no forzar ni reintentar sin diagnosticar.

Aprobación de B pendiente de resultado VPS y revisión. C no iniciada, D y LIVE no autorizados.

Actualización: responsable comunica 392/392 VPS, cinco SUCCESS, dato definitivo 7.113.886 Personas, schema_pins_matched=true, context_closed/session_closed=true, ledger 960/0/detenido. Acepta cierre B y autoriza C offline. Véase [C.1](F4_4C_1_LLM_ADAPTER.md). Las limitaciones anteriores se mantienen.
