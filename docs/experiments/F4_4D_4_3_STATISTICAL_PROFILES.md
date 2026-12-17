# F4.4D.4.3 — Contrato de intención y perfiles estadísticos v0.1.0

El responsable autorizó avanzar desde el banco v1.0.0; la ejecución de las
959 pruebas anteriores en VPS no fue comunicada. Esta fase es offline.
No modifica los runners reales F4.4D.3, el diario v10 ni el MCP oficial.

## Diseño

El LLM propone una interpretación semántica, no una operación MCP. Python
valida JSON limitado con el mismo comprobador estricto de contratos (campos
exactos, tipos, sin números, claves duplicadas, texto de control ni campos
adicionales). El esquema y plantilla nueva no están conectados a OpenRouter.

Campos: `intent`, `indicator`, `territory {level,name}`, `periods`
(lista de kind/value), `dimensions` (lista de nombre y valores),
`operation`, `clarify_fields`, `reason`.

- Query: todos los campos estadísticos explícitos; motivo y aclaraciones vacíos.
- Clarify: pregunta sin información suficiente; solo campos por aclarar.
- Abstain: solo motivo enumerado. Ninguno genera plan ni despacho.
- Las unidades, familia de operación, universo, búsquedas orientativas y
  operandos son propiedad de Python, no del LLM.
- No hay IDs del INE, datos numéricos, URL, código ni búsqueda libre en la
  propuesta; un JSON válido no significa que la interpretación corresponda
  al texto original. La evaluación semántica independiente queda pendiente.
- No se toma el ID de la pregunta ni se lee el banco o sus expectativas.
  Las pruebas de esta fase usan propuestas ficticias, no inferencias.

Ejemplo de propuesta, para una pregunta distinta a la histórica:

```json
{
  "intent": "query",
  "indicator": "resident_population",
  "territory": {"level": "autonomous_community", "name": "Galicia"},
  "periods": [{"kind": "date", "value": "2023-01-01"}],
  "dimensions": [
    {"name": "sex", "values": ["total"]},
    {"name": "age", "values": ["total"]}
  ],
  "operation": "identity",
  "clarify_fields": [],
  "reason": ""
}
```

Salida de Python: plan semántico con universo, familia ECP, unidad personas,
operandos y búsquedas orientativas. No contiene cifra ni autoriza MCP. La
selección posterior debe provenir del catálogo realmente observado.

## Inventario provisional

| Indicador | Familia | Periodo | Unidad canónica | Operaciones |
|---|---|---|---|---|
| Población residente | ECP | Fecha | personas | consulta/diferencia |
| Tasa de paro | EPA | Trimestre | % | consulta/diferencia |
| Ocupados | EPA | Trimestre | personas | consulta |
| Tasa de actividad | EPA | Trimestre | % | consulta |
| IPC interanual general | IPC | Mes | % | consulta/serie |
| IPC mensual general | IPC | Mes | % | consulta |
| PIB nominal | CNA | Año | millones EUR | consulta/diferencia |
| PIB nominal por habitante | CRE | Año | EUR/persona | consulta |
| Crecimiento real PIB | CNA | Año | % | consulta |

El ámbito es España o una de las 17 comunidades autónomas con nombre
canónico local (las ciudades autónomas, municipios y provincias quedan fuera
del alcance inicial). No se presume que todas las combinaciones existan.
PIB nominal y crecimiento real se limitan a España; PIB regional por
habitante a comunidades. Estos son perfiles semánticos, no equivalencias
certificadas de los nombres, unidades o metadatos de tablas oficiales.

ECP exige sexo y total de edades. EPA exige sexo y total dentro de su universo
estadístico elegible, no total de edades de residentes; el denominador de
tasa de paro es población activa y el de actividad es su universo elegible.
IPC exige categoría general. PIB exige valoración nominal o volumen, según
indicador. No hay imputación de dimensiones, fechas ni agregaciones en Python.
La plantilla instruye al modelo a explicitar el total cuando sea inequívoco.

Identidad: un operando. Diferencia: dos operandos, un único eje variable,
orden explícito minuendo-sustraendo; no se confunde diferencia de tasas
(puntos porcentuales) con variación porcentual relativa. Para sexo solo
comparación mujeres/hombres en tasa de paro. Serie IPC interanual: 2–12 meses
consecutivos y ascendentes. No se calculan cifras todavía: falta la evidencia
validada y la normalización de unidades, escala, universo y revisiones.

## Selección a partir de catálogo (solo pruebas de proyección)

Se reutiliza `QueryContext` para referencias opacas, pertenencia, etapas y
cargas completas. `select_reviewed_ref` selecciona un candidato único por
etiqueta exacta proporcionada por Python y padre seleccionado, nunca genera
un ID. `select_profile_table` admite solo descriptores de tabla ya revisados
por un adaptador Python independiente: familia, indicador, universo,
periodicidad, unidad, nivel territorial y dimensiones. Todos los candidatos
del padre requieren revisión; cero o múltiples coincidencias bloquean.
La forma de revisión es una frontera de confianza, no una validación de
metadatos MCP crudos ni una prueba de equivalencia estadística. Los tests
usan IDs/etiquetas ficticios, no fuentes oficiales. La integración con el
nuevo contrato de contexto y la traducción real de etiquetas, grupos, valores,
filtros y evidencia quedan pendientes de la fase de evaluación/conexión.
No se permite `mcp_dispatch_allowed` ni con un plan validado.

## Validación reproducible

```bash
python3 -m experiments.agent_statistical_profiles --demo
python3 -m experiments.agent_statistical_profiles --profiles
python3 -m experiments.agent_statistical_profiles --schema
python3 -m unittest discover -s tests -q
python3 -m backend.security.cli status
```

Esperado: 9 perfiles, 22 escenarios de contrato, 22 coincidencias, 12 planes
validados; 989 pruebas (959 + 30). Ninguna consulta del banco evaluada,
ninguna llamada real, ninguna intervención económica. Ledger cerrado:
621744 nano-USD contabilizados, 1500000 de reserva histórica, stopped=true.
No migrar, ejecutar runners reales ni liberar reserva.

D.4.4 siguiente: implementar un flujo de evaluación con fixtures y evidencia
separados, comprobación estadística/cálculo y métrica por etapa; no confundir
fidelidad del fixture con exactitud oficial. Las 15 referencias oficiales
pendientes siguen pendientes, y la partición de evaluación reservada no se
usa para ajuste de prompts. No pasar a ejecución real sin aprobación.
