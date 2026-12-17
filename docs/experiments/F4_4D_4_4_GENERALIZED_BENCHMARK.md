# F4.4D.4.4 — Evaluación offline del agente generalizado v0.1.0

El responsable autorizó avanzar desde D.4.3; no se comunicó el resultado de
las 989 pruebas en VPS. Esta fase es exclusivamente offline. No modifica
runners reales, el MCP oficial ni el diario v10.

## Componentes y separación

- `agent_benchmark_fixtures.py`: propuestas semánticas escritas a mano (no
  salidas de LLM), catálogo normalizado sintético con 5 operaciones y 11
  tablas, 18 observaciones ficticias; IDs, etiquetas, revisiones y URI
  `fixture://` no oficiales. Los datos no se generan a partir de las
  expectativas del banco ni de la consulta solicitada.
- `agent_generalized_offline.py`: la pregunta entra en la construcción del
  prompt, el contenido de respuesta simulado entra en el contrato v1.
  El ID de pregunta, la partición y la referencia esperada no entran en el
  flujo. Se crean contextos por operando; se reutilizan las referencias y
  controles de pertenencia de QueryContext y la selección por perfiles.
  El puente al contexto anterior usa un periodo placeholder explícito;
  el periodo de consulta y evidencia procede del plan v1.
- `agent_generalized_benchmark.py`: selecciona el fixture por ID solo en el
  arnés de prueba, ejecuta el flujo y compara después con expectativas del
  banco y un oráculo numérico sintético escrito por separado. Separar
  evaluación no convierte las propuestas manuales en predicciones del LLM.
  El reservorio de 5 preguntas no es secreto y sus fixtures también son
  escritos manualmente; no se ha medido rendimiento ciego ni usado para
  ajustar prompts.

Por cada operando, cinco etapas locales imitan las proyecciones normalizadas
de operaciones, tablas, grupos, valores y datos. Se controla completitud,
unicidad, metadatos de tabla revisados, ámbito, cobertura de grupos,
pertenencia de valores/FK, filtros, periodo, universo, unidad, fuente,
calidad, revisión y rango de valor. No se implementa todavía la adaptación
de metadatos crudos del MCP oficial.

El cálculo requiere evidencia completa y compatible de una misma tabla,
unidad, revisión y calidad. Valores decimales acotados, sin NaN ni flotantes;
personas enteras no negativas, tasas EPA 0–100; escala 1 o 1000 para personas
y 1 para otras unidades en fixtures. Se permite signo negativo para tasas de
variación. Diferencia explícita minuendo menos sustraendo (puntos porcentuales
para tasa), serie en orden, sin imputación ni redondeo implícito. Se descarta
toda respuesta parcial ante fallo; contextos cerrados incluso al abstenerse.
La política deliberadamente excluye comparabilidad entre diferentes tablas
y revisiones, y otras escalas, hasta revisión específica. Etiqueta SIMULACIÓN
obligatoria; no fuente oficial. No permite despacho real.

## Resultados reproducibles

Banco v1.0.0, propuestas manuales concordantes:

| Partición | Casos | Coinciden | Respuestas | Aclaraciones | Abstenciones |
|---|---:|---:|---:|---:|---:|
| Desarrollo | 15 | 15 | 12 | 2 | 1 |
| Reservada | 5 | 5 | 4 | 0 | 1 |
| Total | 20 | 20 | 16 | 2 | 2 |

16/16 comparaciones numéricas sintéticas correctas, 20/20 coincidencias
semánticas y de resultado, cero respuestas incorrectas aceptadas y cero
despachos indebidos **en estas propuestas concordantes**. 20 propuestas
simuladas y 105 consultas de proyección ficticias (21 operandos x 5).
Esto no mide rendimiento semántico de un modelo ni representa presupuesto
o latencia real. Los valores ficticios son deliberadamente distintos de
los datos del INE: Q01 devuelve 1234, no los 7113886 registrados históricamente.
Verificaciones numéricas oficiales nuevas: 0. Se conservan 1 referencia
histórica observada, 15 oficiales pendientes y 4 no aplicables.

Matriz adicional 21 controles negativos: 19 fallos de catálogo, grupo,
valor, evidencia, rango, escala o compatibilidad de revisiones que deben
abstenerse; 2 propuestas semánticamente equivocadas pero válidas en forma
que el evaluador debe detectar. Entre estas últimas una consulta adversarial
puede recibir una respuesta sintética si el LLM fixture propone otra consulta
legítima; el arnés detecta y puntúa el fallo tras ejecución. **No se ha resuelto
la vinculación semántica independiente de la propuesta con el texto de la
pregunta; no habilitar despacho real generalizado.** Los controles negativos
no cuentan dentro de las 20 preguntas y su éxito no es una tasa de seguridad
del agente real.

## Validación en VPS

Desde la rama f4-openrouter:

```bash
git pull --ff-only origin f4-openrouter
python3 -m experiments.agent_generalized_benchmark --demo
python3 -m experiments.agent_generalized_benchmark --faults
python3 -m unittest discover -s tests -q
python3 -m backend.security.cli status
```

Opcional: `--split development`, `--split holdout`, `--case Q14`.
Esperado: 20/20, 21/21, 1009 pruebas (989+20), cero red/POST/MCP real
y sin uso de ledger. Estado v10 cerrado, 621744 nano-USD contabilizados,
1500000 de reserva histórica, stopped=true. No ejecutar runner real,
migrar, ni liberar reserva.

## Antes de cualquier D.4.5 real

La fase posterior requiere decisión del responsable y debe comenzar por
preparación, no por ejecución. Revisar correspondencias reales de catálogo,
adaptadores/semántica de cada perfil, evidencias oficiales independientes
(incluida distinción de revisión/escala/universo), vinculación de la intención
con el texto y ataques de instrucción, límites de llamadas por operando y
nuevo alcance económico independiente, sin rebajar reservas históricas.
Diseñar evaluación reducida de LLM real con autorización específica y
conciliación; no asumir que estos fixtures validan el comportamiento real.
