# F4.4D.4.1 — Consolidación y plan de generalización

## Cierre de F4.4D.3 y referencia experimental

Validación aportada por el responsable el 17-12-2026. Décimo intento privado, perfil `deterministic-fixed-v1`, commit de referencia `64c3c20eae511ec035893f8afc8660f38b3667b3`, runner 0.1.0; 943 pruebas VPS. Pregunta fija: ¿Cuál era la población residente en la Comunidad de Madrid el 1 de enero de 2025?

| Campo | Evidencia comunicada |
|---|---|
| Resultado | answered, 7.113.886 personas, definitivo, escala 1 |
| Fuente | https://www.ine.es/jaxiT3/Tabla.htm?t=59238 |
| Operación / tabla | 450 / 59238 |
| Filtros | 356:15668, 70:9009, 18:451 |
| Inferencia / MCP / etapas Python | 1 marcador POST, 5 llamadas MCP exitosas, 5 etapas locales aceptadas |
| Modelo / proveedor declarado | qwen/qwen4-35b-a3b / Darkbloom |
| Tokens declarados completion | 531 entrada, 108 salida |
| Tokens contabilizados | 531 entrada, 110 salida |
| Tiempo total | 20,373 s |
| GET de conciliación | 404 a 0 s, 404 a 3,075 s, 200 a 7,112 s (tiempo de inicio del GET) |
| Coste corroborado | 28296 nano-USD = 0,000028296 USD |
| Auditoría posterior | exact_confirmed_total, observado y confirmado 621744 nano-USD, delta 0 |
| Ledger | v10, closed/stopped, reserva histórica 1500000 nano-USD, reserva nueva 0 |

No se copia el snapshot privado ni la respuesta bruta del proveedor. Datos anteriores proceden del reporte y de la auditoría comunicados, no de una segunda consulta. El séptimo intento costó 212928 nano-USD con seis POST y no publicó respuesta (contrato final). La diferencia observada de coste es 86,7 %, no un benchmark controlado ni estimación generalizable. El décimo confirmó que la disponibilidad de metadatos de generación puede diferirse; el éxito ocurrió al tercer GET, no prueba que cada fallo anterior tuviera esa misma causa ni valida en real la ventana máxima de siete GET.

Limitaciones: solo una consulta, un modelo/proveedor declarado, una tabla y filtros revisados. No se garantiza ruta efectiva exacta, máximo exterior de factura, límite preventivo de entrada ni ausencia de tarifas extras; campos no solicitados nulos/ausentes siguen siendo advertencias no verificadas. La reserva histórica del cuarto intento sigue sin atribución y no se libera. `live_ready=false`. Se mantiene el stop y no se reutiliza el décimo permiso.

### Corrección de trazabilidad 0.1.1

`agent_deterministic_flow.Handler` admite propiedad de diagnóstico `interpret_owner` (por defecto `llm_fixture`); `agent_tenth_query.Handler` distingue configuración real privada de fixture según raíz, fábrica TLS y clave de prueba. `llm_real` describe el responsable configurado de la etapa, no demuestra entrega efectiva de POST; se mantienen marcador durable y compuerta económica independientes. No se modifica la evidencia histórica, el contrato de consulta, el presupuesto, el transporte ni la migración. No se vuelve a ejecutar el décimo runner. El resultado histórico 0.1.0 conserva su etiqueta errónea `llm_fixture`.

## Aprendizajes y mapa de reutilización

| Componente | Conservar | Adaptación posterior |
|---|---|---|
| `backend/agent/contracts.py`, `context.py` | Validación de forma, referencias locales, pertenencia, cierre, filtros FK:Id | Ampliar esquema de intención/dimensiones y evidencia solo cuando el banco lo requiera |
| `llm_adapter.py`, `semantic_prompts.py` | Separación de propuesta y autorización; rechazo de texto no confiable | Interpretación general: indicador, territorio, periodo, granularidad, unidad, agregación, aclaración |
| `agent_mcp_population.py` | Inventario con pins, clasificador de herramientas, proyección, fuente, fecha, unidad, calidad | Actualmente fija consulta, operación, tabla, tres grupos, fecha y unidad. Extraer perfil de consulta y políticas estadísticas; no extrapolar sus selectores |
| `agent_deterministic_flow.py` | Candidatos únicos, pertenencia, control de cobertura e independencia de proyección | Selección por catálogo/perfil revisado y resolución explícita de candidatos múltiples |
| `agent_tenth_query.py`, `agent_generation_wait.py` | POST único, reserva previa, ancla, espera GET, verificación de coste, cierre y recuperación terminal | Extraer una interfaz económica reutilizable antes de otro runner; no copiar historial/permiso para cada pregunta |
| `backend/security` y diarios | Controles de límites, stop persistente, referencia de coste, guardas históricas | Diseñar permiso por consulta y diario multi-consulta con migración separada; no abrir v10 |
| Respuesta final | Python genera dato, unidad, periodo, fuente y notas desde evidencia | Renderizado para series, comparaciones y cálculos explícitos con operandos, compatibilidad y reglas revisadas |

No eliminar experimentos previos: constituyen evidencia de fallos y regresiones. No cambiar el MCP oficial ni las cinco herramientas en esta fase. La ruta de población validada es el caso de regresión obligatorio.

## Arquitectura objetivo (propuesta, no implementada)

1. LLM interpreta lenguaje natural a intención estructurada, sin elegir IDs ni inventar datos.
2. Python valida, normaliza términos y determina si existe un perfil estadístico suficiente. Ante ambigüedad relevante, ofrece aclaración o abstención, no adivina.
3. Python consulta MCP para descubrir operaciones/tablas/grupos/valores y verifica candidatos. Los IDs solo provienen de respuestas observadas y validadas dentro del contexto. Si no hay selección inequívoca, detener; un segundo LLM sería una extensión futura explícita, con coste y gate propio, no fallback silencioso.
4. Python valida la evidencia (universo, territorio, periodo, dimensiones, unidad, escala, calidad, filtros, fuente) y calcula solo operaciones estadísticas autorizadas con operandos comparables.
5. Python construye la respuesta con trazabilidad; no puede sustituir evidencia ausente por conocimiento del modelo. Si no hay datos, comunicarlo sin cifra inventada.

Separar semántica, plan estadístico, ejecución y control económico. Preferir una inferencia por consulta cuando sea suficiente, sin convertirlo en exigencia para casos que necesiten más interpretación. Conservar límites de seguridad y abstención antes de ampliar llamadas.

## Plan de F4.4D.4

| Subfase | Entregable | Validación antes de avanzar |
|---|---|---|
| D.4.1 (esta) | Referencia auditada, inventario, corrección de etiqueta y plan | Suite de regresión; v10 intacta y detenida |
| D.4.2 | Banco inicial versionado de 20 preguntas con resultados esperados, criterios y evidencias/fixtures separados | Revisión humana de cobertura, respuesta/clarificación/abstención, resultados que requieren auditoría estadística |
| D.4.3 | Contrato de intención y perfiles estadísticos; resolución determinista por datos y catálogo, no por códigos inventados | Pruebas unitarias de contexto, candidatos, dimensión, fuente y fecha; sin red ni permiso |
| D.4.4 | Evaluación offline ciega al resultado esperado durante ejecución | Matriz intención → plan → evidencia → respuesta; ningún falso dato aceptado ni despacho indebido en adversariales; medir cobertura, abstención, exactitud y coste/latencia simulados |
| D.4.5 | Lote reducido de consultas reales seleccionadas por el responsable, diseño de nuevo permiso/diario aprobado antes del gasto | Evidencia oficial independiente para cada caso, conciliación exacta posterior, informe de fallos, costes y límites; sin LIVE público |

Propuesta D.4.2: 12 consultas simples (cuatro temas, p. ej. población, empleo, precios, actividad económica), cuatro comparaciones o series acotadas (no necesariamente soportadas aún) y cuatro preguntas ambiguas/incompletas o adversariales. Incorporar el caso Madrid ya verificado; el resto no tiene cifras presumidas. Distinguir resultados de fixture sintética de valores reales y reservar un subconjunto no usado para ajustar prompts. Las cuotas son diseño inicial, revisable por el responsable. Los casos sin catálogo o dato corroborado serán etiquetados como pendientes, no fabricados.

Métricas: exactitud de intención y dato contra referencia, cobertura de respuestas válidas, tasa de aclaración/abstención por tipo, respuestas incorrectas aceptadas, violaciones de fuente/periodo/unidad, llamadas y coste corroborado por consulta, tiempo extremo a extremo. Cero respuestas incorrectas aceptadas y cero despachos indebidos como condición de seguridad en el banco; cobertura y eficiencia se reportan, no se confunden con garantía en producción.

No se autorizan nuevas inferencias, migraciones, VPS remoto ni exposición pública en D.4.1–D.4.4. D.4.5 requerirá aprobación independiente, auditoría de la clave y diseño de control económico sin debilitar reservas.

## Validación manual de D.4.1 (VPS)

Desde la rama de trabajo y raíz, sin repetir migración ni ejecución:

```bash
git pull --ff-only origin f4-openrouter
python3 -m unittest discover -s tests -q
python3 -m experiments.agent_tenth_query --inspect
python3 -m backend.security.cli status
```

Esperado: 945 pruebas, scope v10 closed/stopped, spent=621744, reserved=1500000, historical_hold=1500000, query_reserved=0, 1 POST marker, 5 MCP y 5 etapas locales. La auditoría exacta ya fue comunicada; no hace falta repetirla ahora. Sin GET externo, sin POST, sin migración. 
