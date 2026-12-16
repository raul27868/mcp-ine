# F4.4D.3.4 — Prompts y diagnóstico semántico (0.1.0)

## Evidencia D.3.3 (comunicada por responsable)
Segundo intento: un POST interpret, 0 MCP, abortó en query_fields_missing, identidad de completion y forma de uso aceptadas; coste 33216 nano-USD conciliado sin recuperación manual, total histórico 67968, reserva cero y stop. Antes del envío siguiente se exige siempre gate semántico/económico. La respuesta original no se retuvo, así que no puede saberse qué campo exacto quedó vacío. Los contadores declarados 628/126 y contabilizados conservadores 628/129 no son necesariamente del mismo dominio; la política exige concordancia y coste nativo corroborado. Las advertencias de null/caché no prueban ausencia de cargos. No se verifica máximo real ni ruta exacta.

## Análisis
El schema permite listas vacías para que clarify/abstain sean expresables. El validador semantic exige indicator, territory, period y operation_queries no vacíos cuando intent=query. El prompt base decía seleccionar candidatas aunque interpret empieza sin ellas; faltaba instrucción explícita de los cuatro campos. El comparador de D.1 exige igualdad de toda la propuesta salvo reason/explanation: incluso orden y todos los términos de búsqueda; un resultado semánticamente equivalente podía rechazarse. No sabemos si habría sido el siguiente fallo real.

## Cambios, solo perfil experimental
- semantic-v1: instrucciones específicas para seis etapas, interpret con condiciones query/clarify/abstain, contexto stage explícito, fecha ISO y scope, dimensiones y búsqueda. Resto: cobertura, parentesco, selección y evidencia. No se codifica el valor esperado de población ni referencias de fixture en los prompts.
- Diagnóstico acotado después de proyectar completion y antes de aceptar contexto: nombre de campo conocido, estado missing/null/wrong_type/empty/nonempty, número de campos desconocidos, intent enum o null, lista de campos query no satisfechos y contador de table_queries ausentes/vacíos. Sin valores de esos campos, texto libre, nombres de claves desconocidas, referencias, generación o respuesta bruta. Si falla identidad/canal antes de proyectar, diagnóstico no disponible. El diagnóstico no concede permiso ni cambia la validación.
- Comparador fijo experimental: permite equivalencias lingüísticas enumeradas para territorio/magnitud/dimensiones de esta consulta, ignora orden solo donde selección independiente, y permite subconjuntos de términos aprobados (interpret requiere término preciso; vacío solo donde el patrón esperado lo permite). Referencias exactas, fecha, dimensiones requeridas, padres, filtros, evidencia, limitaciones y validación estadística intactos. Se devuelve lista de campos discrepantes, no el contenido. Operaciones y grupos usan búsquedas Python predefinidas; interpret pasa términos aprobados a MCP, donde una búsqueda insuficiente sigue provocando abstención si no aparece el candidato exacto. No es un comparador semántico general ni garantiza equivalencia lingüística arbitraria.
- Perfil y comparador se activan exclusivamente en Driver de agent_semantic_refinement, con fixture durable AdaptedFixture y transporte ficticio. Runners antiguos conservan perfil y comparación originales. No se cambia schema, presupuesto, tarifas, reglas de metadatos ni ledger real. No se reabre scope v2.

## Pruebas y ejecución VPS
```bash
cd /opt/mcp-ine/pregunta-ine
git pull --ff-only origin f4-openrouter
python3 -m unittest discover -s tests -q
python3 -m experiments.agent_semantic_refinement --demo
python3 -m backend.security.cli status
```
637 pruebas offline superadas (22 nuevas). 18/18 escenarios ficticios: dos completan seis POST ficticios y cinco MCP ficticios (propuesta exacta y equivalente); 16 se abstienen ante campos vacíos, ausencia, clarify (política de consulta fija), territorio/fecha cambiados, búsquedas fuera de allowlist o imprecisas, falta de consultas de tabla, término de grupo incorrecto, referencia extranjera, campo no autorizado, identidad o metadatos económicos. Ledger temporal cerrado, costes ficticios conciliados, ningún POST real/repetido. Se pueden inspeccionar casos con `--case empty_operation_queries` u otro nombre del demo.
Estado real esperado: spent_nano_usd=67968, reserved_nano_usd=0, stopped=true. No ejecutar --execute ni migrar. Revisión externa del LLM real y eficacia de prompts pendientes; éxito de fixtures no prueba que Qwen produzca propuestas correctas. Un tercer intento requerirá fase independiente, permiso nuevo, revisión del perfil y aceptación explícita del riesgo residual.
