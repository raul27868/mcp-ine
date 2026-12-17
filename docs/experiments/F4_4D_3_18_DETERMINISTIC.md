# F4.4D.3.18 — Revisión de responsabilidad determinista

## Motivación

D.3.17: octavo intento real cerrado y detenido por group_coverage_missing (4 POST conciliados, 3 MCP correctos, 58,325 s, 109752 nano-USD, gasto acumulado 564288, reserva histórica 1500000 intacta, reserva nueva cero). Auditoría agregada terminal pendiente de recibir. D.3.18: deterministic-fixed-v1 offline para la consulta fija revisada: interpretar con LLM (una única llamada), operaciones/tablas/grupos/valores/respuesta por Python con comprobación independiente de propuestas locales, contexto, datos y gate económico. 29/29 escenarios, 3 respuestas sintéticas y 26 abstenciones, 892/892 pruebas locales. No se toca el runner real, ni se migra el ledger, ni se autoriza gasto. La política económica/secuencia de seis POST requiere rediseño explícito antes de integrar la de un POST; el perfil no generaliza a consultas arbitrarias.

El octavo intento no llegó a respond; el nuevo contrato final se validó offline en D.3.15–16, no en real. Se conoce que la selección no cubría todos los grupos, pero no cuál omitió. En el recorrido fijo Python ya verifica tres dimensiones, operación y tabla exactas y categoría única. No tiene sentido pedir confirmación probabilística de una decisión ya resuelta.

| Etapa | Antes | Propuesta fija | Condición de abstención |
| --- | --- | --- | --- |
| interpret | LLM | LLM, contrato delegado existente | intención, magnitud, territorio, fecha y agregación incompatibles; error económico |
| operations | LLM | Python, nombre y código exactos | ausencia, ambigüedad, incompletitud |
| tables | LLM | Python, nombre y código, padre validado | ausencia, ambigüedad, incompletitud |
| groups | LLM | Python, las tres dimensiones requeridas (edad, territorio, sexo) | grupo faltante, extraño o padre incorrecto |
| values | LLM | Python, categoría revisada única por dimensión | valor faltante, ambiguo o relación incorrecta |
| respond | LLM | Python, evidencia validada y notas de alcance | unidad/escala, calidad, fuente, periodo, filtros, evidencia o cierre inválidos |

Conservar seis pasos lógicos, solo uno facturable. 6→1 POST en el recorrido sin incidencias (83,3% menos llamadas LLM); cinco MCP se mantienen. No se estiman costes ni tiempos reales garantizados. No se inventan refs, no se completa una propuesta inválida del LLM, no se acepta una selección parcial. El LLM nunca recibe candidatos ni cifras en este perfil fijo. La interpretación sigue sujeta al contrato y a la compuerta económica anterior en el fixture. El reporte distingue propietarios de etapas y no publica cifra real: 1234 es un dato sintético.

La validación local deriva las referencias del registro confiable de contexto, compara contra la propuesta del flujo Python y aplica el contrato de contexto. El flujo existente valida la evidencia estadística antes de construir respuesta. La validación no demuestra seguridad ante todos los datos reales; no habilita LIVE. Generalización futura: resolver por reglas solo cuando sean explícitas, completas y verificadas; si existen varias operaciones o tablas semánticamente plausibles, usar selección LLM acotada o aclaración, y abstenerse ante ambigüedad no resuelta. No eliminar dimensiones ni imputar categorías por defecto en consultas nuevas.

## Prueba offline
```bash
python3 -m unittest discover -s tests -q
python3 -m experiments.agent_deterministic_flow --demo
python3 -m experiments.agent_deterministic_flow --case total
```
892 pruebas (12 nuevas), 29 escenarios (3 respuestas/26 abstenciones). Solo fixtures y ledger temporal, sin red; modo --case muestra las etapas y el ledger ficticio. No hay --execute ni --migrate.

## Pendiente antes de un noveno intento
- Recibir auditoría terminal de octavo intento: exact_confirmed_total=564288 nano-USD. No liberar hold histórico.
- Formalizar el contrato de diario de un único POST y auditoría separada de cinco etapas locales, sin marcar POST inexistentes, sin permitir reuso y con nueva autorización independiente.
- Validar temporalidad, recuperación, migración conservadora v8 y cierre de consulta ante fallos de datos posteriores a la liquidación; no reutilizar la compuerta real de seis POST sin rediseño.
- Validar fixtures y VPS antes de decidir un nuevo intento.
