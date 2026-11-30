# F3.9.1 — Evaluación experimental del MCP oficial del INE

Estado: F3.9.1 completada y validada por el responsable el 2026-11-30, con las limitaciones documentadas aceptadas. F3.8 completada según el responsable; F3 permanece abierta. Explorador v0.1.0, sin cambios funcionales en esta consolidación.

## Resumen ejecutivo

El análisis offline de 17 exportaciones del 30 de noviembre de 2026 permite contrastar los ocho experimentos: 321 registros acumulados se reducen a 67 operaciones únicas de tres sesiones, de las que 32 son llamadas a herramientas estadísticas. Las otras 35 son inicializaciones y descubrimientos del protocolo, no consultas estadísticas adicionales. Las dos representaciones de cada respuesta estadística se deserializaron y resultaron equivalentes.

Los resultados recuperados respaldan 7.113.886 residentes en Madrid el 1 de enero de 2025 y un valor de tasa de paro de 9,11 para T1 de 2025. Esta última serie devuelve unidad literal `Tasas`, factor `1E0`; el responsable ratifica la interpretación del indicador EPA como porcentaje de población parada respecto a población activa: **9,11 %**. Esta interpretación estadística se distingue del literal recuperado y no se aplica automáticamente a cualquier unidad `Tasas`. Once llamadas registradas como `ok` e `isError=false` contienen errores funcionales `BLOCKED`. La búsqueda de tablas de EXP-008 se truncó y concentró el 83,47 % de su tiempo de herramientas. EXP-007 presenta la discrepancia acotada de permitir el paso 2 sin un paso 1 previo en esa sesión.

Se verifican contenidos de registros históricos, no se han vuelto a consultar el MCP ni la API del INE ni se ha verificado el estado actual de sus datos. Los registros no certifican integridad del VPS o ausencia de cambios en el checkout oficial.

## Objetivos y referencias

Evaluar descubrimiento, selección semántica, filtros, periodos, metadatos, errores, estado de sesión y latencias con consultas pequeñas de ECP/EPA. Convertir los hallazgos en requisitos comprobables sin implementar el backend.

- [Inventario y procedencia](F3_EVIDENCE_MANIFEST.md): originales privados, hashes, sesiones y referencias `Sx/opN`.
- [Peticiones exactas](F3_MCP_REQUESTS.md): argumentos recuperados, sin ejecutar automáticamente.
- [Hallazgos](F3_FINDINGS.md), [requisitos futuros](F3_BACKEND_REQUIREMENTS.md) y [backlog del explorador](F3_EXPLORER_BACKLOG.md).
- Proyecto evaluado: [es-ine/mcp](https://github.com/es-ine/mcp), identificado por el commit registrado, no por su rama actual.

## Entorno experimental

| Elemento | Valor | Procedencia y alcance |
|---|---|---|
| MCP oficial | `36cba9cd601a14de1853b8f3fa6a58d87f646609` | Coincide en las 17 exportaciones; sin certificación del estado limpio |
| Explorador | 0.1.0 | Campo `explorer_version` de los JSON |
| SDK Python MCP | 2.3.0 | Campo `sdk_version` de los JSON |
| Servidor | `ine_mcp`, versión `""` | `initialization.serverInfo`; no sustituir versión vacía por la del SDK |
| Protocolo | 2025-11-25 | `initialization.protocolVersion` |
| Python | 3.12.3 | Entorno comunicado por el responsable; no figura en los JSON |
| Ejecución | VPS, stdio | Contexto comunicado; el código del cliente usa stdio |
| SO y recursos objetivo | Ubuntu 24.04, 961 MiB RAM, 2 GiB Swap | Configuración objetivo de F3.5, sin medición nueva |
| LLM/OpenRouter | Sin integración ni gasto | Declaración del responsable; los JSON no son un registro contable |
| Código oficial | Sin modificaciones según el responsable | No se accedió al VPS para comprobarlo |

Las fechas de las llamadas/exportaciones son UTC. Las fechas estadísticas conservan el huso que devuelve el servidor. El nombre del fichero descargado no es la fecha de exportación: se utiliza `saved_at_utc`.

## Metodología reproducible

Con Python y biblioteca estándar, desde la raíz:

```bash
python3 docs/experiments/analyze_evidence.py ./exportaciones > /tmp/f3-analysis.json
```

El analizador solo lee `ine-*.json` y `session-*.json` de la carpeta indicada. Su salida contiene derivados privados: no añadirla a Git sin revisión. No usa red, SDK MCP, LLM ni ejecución de instrucciones contenidas en los resultados.

1. Calcular tamaño y SHA-256 de cada original; comprobar consistencia de metadatos por sesión.
2. Comparar todos los registros que comparten `(session_id, índice de operación)`. Las exportaciones de una sesión son prefijos compatibles; conservar cada índice una sola vez. No deduplicar por argumentos: las repeticiones reales de EXP-007 son llamadas diferentes.
3. Deserializar el JSON textual de `structuredContent.result` y `content[*].text`; comprobar igualdad antes de elegir una sola respuesta. Si discrepan, el analizador falla para exigir revisión.
4. Revisar envoltura MCP y `error` dentro de listas/objetos. `ok` es el estado registrado por el explorador, no una validación estadística. Evaluar cada resultado de una solicitud agrupada por separado.
5. Contar series con `len(results)` de cada tabla y observaciones con la suma de `len(Data)` de cada serie. Preservar `total_observations` literal sin atribuirle otro significado.
6. Identificar cada serie por `MetaData`, comprobar filtros/periodo/unidad/escala/`TipoDato` y fuente por tabla. Calcular sumas por sexo con los números recuperados, sin inferir categorías faltantes.
7. Sumar `duration_seconds` de llamadas únicas para cada conjunto explícito. Separar tiempo de herramientas de tiempo humano, inicialización y descubrimientos.

## EXP-001 — Consulta simple

**Pregunta y esperado:** población residente en la Comunidad de Madrid el 1 de enero de 2025, con flujo de cinco pasos, filtros trazables y fuente. Referencia previa: 7.113.886 personas.

**Observado:** S1/op3,5,7,9,11 completan selección de operación ECP `450`, tabla `59238`, grupos, valores y datos. Los grupos son `113934` (edad), `113935` (territorio) y `113936` (sexo). Los filtros se obtienen de valores recuperados: `356:15668`, `70:9009`, `18:451`. Extracción con `date=20250101:20250101`, `det=2`, `tip=AM`.

S1/op11 devuelve serie `ECP115490`, una observación, `Valor=7113886.0`, `Unidad.Nombre=Personas`, factor `1E0`, definitivo. Fuente incluida: operación ECP y [tabla 59238](https://www.ine.es/jaxiT3/Tabla.htm?t=59238), con filtros y periodo. La latencia de extracción es 3,066684 s; el flujo de cinco herramientas suma 9,251313 s.

**Interpretación:** referencia numérica confirmada en los JSON, junto con identidad y periodo. **Validación:** cinco pasos ordenados en S1 y metadatos consistentes. **Pendiente:** contraste independiente con tabla oficial actual y certificación del entorno de ejecución.

## EXP-002 — Serie temporal

**Esperado:** población de Madrid del 1 de enero de 2022 al 1 de enero de 2025, periodicidad y orden explícitos. **Observado:** S1/op13 reutiliza la selección de EXP-001 y pide `date=20220101:20250101` con los mismos filtros. Una serie `ECP115490`, **13 observaciones trimestrales**, orden temporal descendente, todas definitivas; latencia 3,038431 s. La tabla seleccionada anuncia `FK_Periodicidad=3`; la periodicidad trimestral se comprueba también en las fechas devueltas, sin deducirla solo de ese código.

| Fecha estadística, en el orden recibido | Habitantes |
|---|---:|
| 2025-01-01 | 7.113.886 |
| 2024-10-01 | 7.085.755 |
| 2024-07-01 | 7.047.812 |
| 2024-04-01 | 7.026.574 |
| 2024-01-01 | 7.009.268 |
| 2023-10-01 | 6.965.673 |
| 2023-07-01 | 6.933.145 |
| 2023-04-01 | 6.911.020 |
| 2023-01-01 | 6.871.903 |
| 2022-10-01 | 6.851.312 |
| 2022-07-01 | 6.824.710 |
| 2022-04-01 | 6.784.314 |
| 2022-01-01 | 6.743.254 |

**Interpretación:** reutilización del contexto observada; no hubo un flujo nuevo completo. `total_observations=1` coincide con el número de series, no con las 13 observaciones temporales. **Validación:** extremos incluidos, fechas sin duplicar y secuencia trimestral. **Hipótesis:** no se conoce si esta semántica del contador se mantiene en todas las herramientas/tablas.

## EXP-003 — Comparación territorial

**Esperado:** una extracción con Andalucía, Cataluña y Madrid para la misma fecha. **Observado:** S2/op3,5,7,9 preparan el contexto; S2/op11 usa `356:15668`, `70:8997`, `70:9005`, `70:9009`, `18:451` y `date=20250101:20250101`.

| Comunidad | Serie | Habitantes definitivos |
|---|---|---:|
| Andalucía | ECP115502 | 8.676.713 |
| Cataluña | ECP115494 | 8.124.126 |
| Madrid | ECP115490 | 7.113.886 |

**Interpretación:** tres valores de territorio producen tres series con una observación cada una; no asociarlas por posición sino por `MetaData`. **Validación:** cifras coinciden con referencias, misma unidad `Personas`, escala `1E0`, fecha y fuente ECP/59238. Latencia de extracción: 2,857978 s. **Pendiente:** no extrapolar el orden de series a otras consultas.

## EXP-004 — Desagregación multidimensional

**Esperado:** seis series, tres territorios por dos categorías de sexo, cuyas sumas coincidan con EXP-003. **Observado:** S2/op13 conserva edad y territorios y sustituye el sexo total por `18:452` y `18:453`, para la misma fecha y tabla. Latencia 2,956821 s; seis series y seis observaciones, definitivas, en personas con factor `1E0`.

| Comunidad | Hombres (serie) | Mujeres (serie) | Suma calculada | Total EXP-003 | Diferencia |
|---|---:|---:|---:|---:|---:|
| Andalucía | 4.269.107 (ECP113563) | 4.407.606 (ECP111624) | 8.676.713 | 8.676.713 | 0 |
| Cataluña | 4.006.834 (ECP113555) | 4.117.292 (ECP111616) | 8.124.126 | 8.124.126 | 0 |
| Madrid | 3.407.410 (ECP113551) | 3.706.476 (ECP111612) | 7.113.886 | 7.113.886 | 0 |

**Interpretación:** contraste aritmético exacto en esta muestra, sin validar toda posible desagregación del INE. **Validación:** categorías y fecha identificadas por metadatos antes de sumar. **Pendiente:** no aplicar sumas a tasas u otras medidas no aditivas.

## EXP-005 — Periodo predeterminado

**Esperado:** omitir `date` y `nult` debe seleccionar un último periodo, cuya fecha real se debe mostrar. **Observado:** S2/op15 omite ambos campos y devuelve `applied_period` con indicación explícita de `nult=1` automático. Una serie, una observación: **7.230.432 personas, 1 de octubre de 2026, provisional** (`TipoDato.Codigo=P`). Latencia 4,016440 s.

**Interpretación:** último dato de aquella ejecución; no corresponde al 1 de enero de 2025 ni es un resultado definitivo. **Validación:** comprobar que la petición no especifica periodo y que la respuesta sí informa el aplicado. `Fecha` conserva `+02:00`, `Periodo.Nombre=1 de octubre de`, `Anyo=2026`; la consulta fue registrada el 30 de noviembre de 2026 UTC. **Pendiente:** disponibilidad futura del último periodo puede cambiar.

## EXP-006 — Filtros incorrectos y recuperación

Todas las llamadas usan el contexto ya preparado en S2. Peticiones exactas en el [anexo](F3_MCP_REQUESTS.md).

| Subexperimento | Evidencia | Entrada distintiva | Esperado | Observado |
|---|---|---|---|---|
| A | S2/op17 | `70:999999999` | Rechazar valor inventado | `BLOCKED`, valor inexistente |
| B | S2/op19 | `113935:9009` | Rechazar group_id como FK_Variable | `BLOCKED`, mensaje específico sobre Group ID |
| C | S2/op21 | `9009` | Rechazar formato incorrecto | `BLOCKED`, exige formato FK_Variable:Id |
| D | S2/op23 | `70:9009` y filtros válidos completos | Recuperar consulta de control | 7.113.886 personas, definitivo, 2025-01-01 |

**Interpretación:** A–C tienen `status=ok` e `isError=false` pero ningún dato estadístico válido; D demuestra conservación de contexto después de estos tres errores. **Validación:** buscar `results[*].error`, no solo la envoltura MCP, y comparar el control con EXP-001. Duraciones A–D: 0,004794; 0,004122; 0,003439; 3,008226 s. **Límite:** no se ensayaron todos los filtros inválidos ni todos los escenarios de recuperación.

## EXP-007 — Secuencia obligatoria y sesión independiente

Sesión S3, denominada `ine-test` por el responsable; el nombre tmux no figura en los JSON. No hay llamada `ine_select_operation` en sus registros. El objetivo era contrastar dependencias de pasos sin heredar el contexto de S2.

Los originales no contienen etiquetas A–H; el responsable las ha aportado y ratificado el 2026-11-30. Se han contrastado con las herramientas, argumentos, orden y resultados de S3: **las ocho correspondencias coinciden con los JSON**. Se distinguen **ocho pruebas diseñadas** de **diez ejecuciones reales**: C se ejecutó tres veces (op7, op9 y op11), dos repeticiones adicionales sin inflar el denominador de ocho pruebas.

| Caso ratificado | Evidencia S3 | Acción y esperado | Observado | Criterio |
|---|---|---|---|---|
| A | op3 | Datos sin selección previa: bloquear | BLOCKED, required_step=2 | Coincide |
| B | op5 | Valores sin tablas: bloquear | BLOCKED, required_step=2 | Coincide |
| C | op7; repeticiones op9,11 | Grupos sin tablas: bloquear | BLOCKED, required_step=2 en las tres | Coincide |
| D | op13 | Tablas de operación 450 sin paso 1: bloquear | Devuelve catálogo, 58 tablas, sin error funcional | Discrepancia |
| E | op15 | Datos tras tablas, sin grupos: bloquear | BLOCKED, required_step=3 | Coincide |
| F | op17 | Valores tras tablas, sin grupos: bloquear | BLOCKED, required_step=3 | Coincide |
| G | op19 | Grupos tras tablas: permitir | Devuelve los tres grupos de 59238 | Coincide |
| H | op21 | Datos tras grupos, sin valores: bloquear | BLOCKED, required_step=4 | Coincide |

**Interpretación:** siete de ocho comportamientos esperados según la secuencia documentada coinciden bajo la correspondencia ratificada. La prueba D conserva la discrepancia entre instrucciones y comportamiento del servidor; no existe discrepancia entre las correspondencias aportadas por el responsable y las evidencias JSON. Las diez llamadas incluyen ocho bloqueos y dos respuestas funcionales sin error. Las etapas 3–5 comprueban los prerrequisitos ensayados; el paso 2 no exigió aquí la selección previa de operación. No se presenta como vulnerabilidad general ni como prueba completa de aislamiento de usuarios/procesos. Sesiones distintas y rechazos iniciales apoyan independencia del contexto observado; faltan pruebas concurrentes y trazas de PID.

**Instrucción frente a comportamiento:** las instrucciones recogidas en `initialization.instructions` describen cinco pasos estrictos; la dependencia 1→2 está documentada pero no se exigió en este ensayo. Las dependencias previas de 3, 4 y 5 indicadas en la tabla sí fueron probadas. El backend deberá imponer la secuencia completa por su cuenta.

Además, algunas respuestas tienen un `next_step` general que apunta a la siguiente etapa aun cuando el error de un elemento exige regresar. Debe prevalecer el error específico y su `required_step`.

## EXP-008 — ECP y EPA en una consulta

**Pregunta:** población residente y tasa de paro de Madrid a principios de 2025. **Esperado:** agrupar decisiones de ambas operaciones en cinco herramientas, conservando periodos, población de referencia, unidades y fuente por resultado.

S2/op25,27,29,31,33 hacen el recorrido completo. ECP `450`, tabla `59238`: `356:15668`, `70:9009`, `18:451`, `date=20250101:20250101`. EPA `293`, tabla `65335`: `357:10559`, `70:9009`, `18:454`, `date=20250101:20250331`.

**Observado:** op33 devuelve dos resultados de tabla con fuente individual. ECP: serie `ECP115490`, 7.113.886 personas, 1 de enero de 2025, definitivo. EPA: serie `EPA452880`, `Valor=9.11`, unidad `Tasas`, factor `1E0`, `Periodo.Nombre=T1`, `Anyo=2025`, definitivo, edad total con código `Y-GE16` y ambos sexos. Fuente EPA: [tabla 65335](https://www.ine.es/jaxiT3/Tabla.htm?t=65335). Su `Fecha=2025-01-01…` representa el inicio del trimestre; no convierte la tasa en una medición puntual a 1 de enero.

| Herramienta | Evidencia | Segundos |
|---|---|---:|
| Selección de operación | S2/op25 | 0,067819 |
| Selección de tablas | S2/op27 | 18,532945 |
| Grupos | S2/op29 | 1,132879 |
| Valores | S2/op31 | 1,232842 |
| Datos de las dos tablas | S2/op33 | 1,236561 |
| Suma con precisión original | Cinco llamadas | **22,203046** |

Los cinco registros incluyen dos búsquedas, dos tablas en grupos, seis peticiones de valores y dos extracciones en la última llamada. No son cinco HTTP ni dos flujos separados. `tools/list` previo a cada `call` queda fuera de esta suma.

**Truncamiento:** op27 encuentra 58 tablas ECP de un catálogo de 78, sin truncar. Para EPA informa catálogo de 1.093 tablas, 360 coincidencias y devuelve 100 con `truncated=true`. Se continuó con la candidata 65335, presente en la respuesta, sin refinar aquella búsqueda: conducta visible en las llamadas y decisión experimental comunicada por el responsable. No demuestra selección exhaustiva ni óptima. Es la anomalía aceptada para el ensayo, no una política aprobada para el backend.

**Interpretación y validación:** se confirman cifras originales y aproximadamente 22,2 s. La tasa de paro EPA se presenta como **9,11 %**, porcentaje de población parada respecto a la población activa, conforme a la interpretación estadística ratificada por el responsable; el original sigue indicando `Unidad.Nombre=Tasas`, sin modificarlo. La base se determina mediante metadatos y definición del indicador; no toda unidad llamada Tasas es porcentual. Se mantienen las salvedades de periodos diferentes y truncamiento. **Hipótesis:** la selección de operación rápida podría reflejar reutilización de catálogo, pero también otras causas; no se ha demostrado caché ni su política.

## Métricas de rendimiento y límites

Todas las duraciones proceden de `time.perf_counter()` registrado por el cliente. Son mediciones puntuales de llamadas completas; no estimaciones de coste ni garantías para todo el catálogo.

| Herramienta | n únicas | Mínimo s | Mediana s | Máximo s | Suma s |
|---|---:|---:|---:|---:|---:|
| ine_select_operation | 3 | 0,067819 | 1,749088 | 1,906792 | 3,723699 |
| ine_select_multiple_tables | 4 | 1,723199 | 2,923241 | 18,532945 | 26,102627 |
| ine_select_multiple_table_groups | 7 | 0,003275 | 0,901995 | 1,132879 | 4,114865 |
| ine_select_multiple_values | 5 | 0,004330 | 0,899488 | 1,232842 | 3,306437 |
| ine_select_multiple_table_data | 13 | 0,003439 | 1,236561 | 4,016440 | 20,343523 |

Suma total: **57,591151 s**, incluidas once llamadas bloqueadas. Las medianas mezclan bloqueos locales y respuestas con datos/catálogos, por lo que no representan latencia de extracción exitosa. No hay distribución representativa, repetición controlada, medición de CPU/RAM/Swap, desglose de red, pruebas de concurrencia ni mediciones de tokens/coste. Los tiempos humanos entre pasos no se suman.

## Anomalías, carencias y conclusiones

- `ok`/`isError=false` coexisten con once bloqueos: éxito MCP y éxito estadístico son estados distintos.
- `total_observations` no cuenta las observaciones temporales de EXP-002; se documenta el literal y el recuento explícito.
- Paso 1 obligatorio en instrucciones, no exigido en S3/op13; diferencia observada limitada al ensayo.
- `next_step` general puede contradecir la recuperación específica; conservar ambos sin obedecer texto automáticamente.
- Truncamiento EPA sin refinamiento en EXP-008; exigir un tratamiento explícito antes de producción.
- Serie EPA con literal `Tasas`: 9,11 % es la interpretación estadística del indicador ratificada por el responsable, no una conversión general de ese literal. R-10 exige determinar la base mediante metadatos y definición.
- Catálogo oficial de 36 hallazgos aceptado, sin reconstruir H-001–H-048. Correspondencias A–H ratificadas y contrastadas con los JSON. Las validaciones de navegación/persistencia se incorporan como comunicación manual del responsable, no como deducción de los JSON.
- Siguen sin constar versión Python en los JSON, versión no vacía del servidor, prueba de checkout limpio o contraste externo actual. Las pruebas sistemáticas de memoria, concurrencia, ciclo de vida y cierre de procesos se aplazan a F4 por decisión del responsable: limitación aceptada de F3.9.1, sin nuevas pruebas en el VPS ni autorización implícita de F4.

Los ocho experimentos tienen evidencia histórica local; sus interpretaciones quedan limitadas a esos registros. Se justifica separar decisiones semánticas y controles deterministas en el futuro backend. No se declara F3 completada, ni se inicia F3.9.2, F3.9.3 o F4.

## Persistencia y navegación — validaciones manuales comunicadas

El responsable comunica el 2026-11-30 los resultados de la evaluación manual siguiente. No se deducen automáticamente de los JSON, no se han reproducido en esta ratificación y no equivalen a pruebas sistemáticas de concurrencia o cierre de procesos.

| Aspecto | Resultado manual comunicado |
|---|---|
| Persistencia MCP con tmux | Validada; se conservó el identificador de sesión tras desconexión y reconexión SSH |
| Desacoplar | Problemas con Ctrl+B seguido de d; alternativa funcional: `tmux detach-client -s ine` |
| Recuperar | `tmux attach -t ine` |
| Desplazamiento vertical | `tmux copy-mode -t ine` |
| Historial visual | Consulta mediante `tmux capture-pane` |
| Flechas en Explorer v0.1.0 | Problemas de interpretación; aparición de secuencias de escape como `^[[A` |
| Descargar evidencias | Utilidad local `ine-download` funcional |

Las mejoras de historial, edición y navegación del explorador permanecen en el [backlog F3.9.2](F3_EXPLORER_BACKLOG.md), sin implementación. La persistencia manual comunicada no acredita por sí sola todo el ciclo de vida o el cierre del hijo MCP.

## Criterios de aceptación humana de F3.9.1

- [x] Inventario, hashes y asignación de sesiones/experimentos aceptados por el responsable; originales conservados privados.
- [x] Correspondencias A–H ratificadas por el responsable y contrastadas: ocho pruebas, diez ejecuciones (C tres veces); se mantiene la discrepancia del servidor en D sin describirla como vulnerabilidad general.
- [x] Catálogo oficial F3F-001–F3F-036 adoptado por el responsable, sin reconstruir ni exigir conciliación H-001–H-048.
- [x] Interpretación EPA ratificada: 9,11 % de población parada respecto a activa, conservando el literal Tasas.
- [x] Persistencia y navegación documentadas como validaciones manuales comunicadas; pruebas sistemáticas de memoria, concurrencia, ciclo de vida y cierre aplazadas a F4 como limitación aceptada.
- [x] Aceptación final del responsable el 2026-11-30 del conjunto de valores, periodos, fuentes, sumas, métricas, requisitos y distinción entre observación, comunicación manual, interpretación e hipótesis, con las limitaciones documentadas.
- [x] Requisitos futuros y backlog aceptados como documentación, sin autorización implícita de implementación.
- [x] F3.9.1 completada y validada expresamente por el responsable, con commit y push autorizados únicamente en f3-mcp-explorer. F3 sigue abierta, F4 no iniciada y F3.9.2 sin iniciar; no se autoriza merge a main ni acceso al VPS.
