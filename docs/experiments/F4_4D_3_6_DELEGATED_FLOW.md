# F4.4D.3.6 — Reparto LLM/Python (0.1.0)

## Resultado del tercero
Responsable comunica un POST interpret, todos los campos presentes y semánticamente válidos según contrato base, pero el comparador fijo rechaza dimensions y operation_queries. Ningún MCP. Coste 43992 nano-USD automáticamente conciliado, total 111960, reserva cero y stop v3 cerrado. No se retuvo contenido de esos campos: no se puede atribuir el fallo a una interpretación concreta ni afirmar que el modelo eligió parámetros correctos. Los metadatos residuales siguen siendo advertencias.

## Diseño experimental delegated-v1
La finalidad de la consulta fija no es reproducir exactamente las listas de búsqueda de Python. El LLM conserva las decisiones de alto nivel:
- interpret: intent, indicator, territory, date, aggregation, reason. Los escalares sustituyen listas/períodos redundantes para una única fecha, territorio e indicador. aggregation enum total (explícito), unspecified (sin solicitud de desglose), subset, breakdown, unknown. Solo la pregunta fija previamente revisada admite total/unspecified y solo los alias precisos enumerados del indicador y territorio, fecha exacta. Una solicitud de subconjunto/desglose, ambigüedad, territorio o fecha distintos se detiene, nunca se corrige silenciosamente. Clarify/abstain se informan como abstención terminal, no forzar query.
- operations: referencia y motivo. No table_queries.
- tables: contrato previo de referencia exacta.
- groups: referencias de tabla/grupo y motivo, sin value_queries.
- values: referencias exactas de categorías y sus padres.
- respond: referencias de evidencia/cálculo y limitaciones, contrato anterior; Python genera el dato final.

Python construye dimensiones totales y operation_queries para la pregunta exacta, table_queries y value_queries mediante constantes revisadas y etiquetas de los grupos del contexto. Las propuestas nuevas se validan y compilan al contrato anterior: QueryContext comprueba pertenencia, padres y cobertura, semántica, plan FK:Id y población/evidencia de la consulta fija. El comparador conserva protección de referencias y selección exacta, no utiliza términos libres del LLM. Ningún ID oficial o resultado esperado se entrega como respuesta de ejemplo en el prompt. El diagnóstico conserva únicamente estados de campos, enums acotados y nombres de discrepancias; no guarda contenido ni claves desconocidas. Si falla identidad/canal antes de proyectarse no hay diagnóstico. No se modifica la economía ni la política de metadatos; propuestas inválidas se concilian antes de detenerse. Los perfiles anteriores y ejecutores reales quedan intactos.

**Limitación deliberada:** solo una pregunta fija, no es un intérprete general ni un sistema de selección estadística autónomo. Los candidatos y parámetros de la prueba ya están acotados por Python; no se demuestra una búsqueda general. En otros problemas se necesitará un planificador con validación de dimensiones y cobertura, sin asumir valores por defecto. Un LLM real puede rechazar el esquema, producir otra intención o agotar el plazo. No se verifica máximo real de coste ni ruta exacta.

## Validación VPS sin gasto
```bash
cd /opt/mcp-ine/pregunta-ine
git pull --ff-only origin f4-openrouter
python3 -m unittest discover -s tests -q
python3 -m experiments.agent_delegated_flow --demo
python3 -m backend.security.cli status
```
680/680 pruebas offline (23 nuevas); 23/23 escenarios ficticios: tres completan seis POST y cinco MCP simulados con búsquedas Python verificadas; 20 abstenciones (clarify/abstain, campos vacíos, indicador/territorio/fecha incorrectos, subconjunto/desglose/desconocido, intentos de añadir búsquedas del modelo, referencias extranjeras/cobertura, identidad y economía). Ledger real esperado 111960/0/stop. No ejecutar runner anterior ni migrar. Revisión y permiso independiente para cualquier intento real futuro.
