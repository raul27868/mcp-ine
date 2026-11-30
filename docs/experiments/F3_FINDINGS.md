# F3.9.1 — Catálogo de hallazgos verificables

Estado: catálogo oficial del proyecto ratificado por el responsable el 2026-11-30; F3.9.1 completada y validada por el responsable el 2026-11-30. Base: [informe](F3_MCP_EVALUATION.md), [inventario](F3_EVIDENCE_MANIFEST.md) y [peticiones](F3_MCP_REQUESTS.md). `Sx/opN` identifica una operación original, no una nueva ejecución.

El responsable adopta los 36 hallazgos consolidados `F3F-001`–`F3F-036` como **catálogo oficial del proyecto**, conservando sus IDs y la trazabilidad a experimentos, evidencias y requisitos. Los H-001–H-048 de las conversaciones exploratorias no se reconstruirán artificialmente ni requieren conciliación para cerrar F3.9.1. No se afirma una correspondencia uno a uno con esos identificadores históricos.

Grados: **O** = observado en los registros citados, con alcance limitado a ellos; **D** = descrito por instrucciones/esquemas, sin prueba general; **I** = interpretación de la muestra; **H** = hipótesis pendiente. Una observación no certifica seguridad, disponibilidad ni cobertura de todo el INE. Los requisitos `R-*` y optimizaciones `O-*` se definen en [requisitos futuros](F3_BACKEND_REQUIREMENTS.md).

## Funcionamiento general

| ID | Descripción | Origen y evidencia | Grado | Implicación técnica y requisito derivado |
|---|---|---|---|---|
| F3F-001 | Hay cinco herramientas para operación, tablas, grupos, valores y datos; el orden estricto está documentado, pero no todas sus dependencias se exigieron | EXP-001 S1/op3–11; EXP-008 S2/op25–33; EXP-007 S3/op13; T1/tools | O+D | Controlar el flujo localmente, R-01 |
| F3F-002 | El servidor comprueba estado de selección asociado a sesión y tabla en los rechazos ensayados | EXP-007 S3/op3,5,7,15,17,21 | O | Gestionar contexto explícito, R-01, R-02 |
| F3F-003 | Se reutiliza contexto sin repetir las selecciones en cada extracción | EXP-002 S1/op13; EXP-004–006 S2/op13–23 | O | Reutilizar solo contexto válido de la consulta propietaria, R-02 |
| F3F-004 | La sesión nueva S3 no admite inicialmente tablas/grupos/valores preparados en S2; aislamiento entre todos los procesos y usuarios no queda demostrado | EXP-007, UUID S3 distinto, op3–11 | O limitado; aislamiento general pendiente | Ensayar concurrencia y separación entre propietarios antes de servicio multiusuario, R-02 |
| F3F-005 | La selección necesita leer nombres/descripciones; los términos amplios devuelven múltiples candidatas, sin ranking semántico garantizado | EXP-001 S1/op3,5; EXP-008 S2/op27; instrucciones T1 | O+D | LLM propone candidatas con justificación; backend valida pertenencia, R-03, R-20, R-21 |

## Identificadores y filtros

| ID | Descripción | Origen y evidencia | Grado | Implicación técnica y requisito derivado |
|---|---|---|---|---|
| F3F-006 | group_id `113935` identifica el grupo territorial de 59238; el objeto Madrid aporta FK_Variable `70` e Id `9009`, de donde sale `70:9009` | EXP-001 S1/op7,9; EXP-006 S2/op19 | O | Construir pares del mismo objeto; no usar el group_id como prefijo, R-04 |
| F3F-007 | Los grupos dependen de la tabla: 59238 usa 113934–113936; 65335 usa 133222–133224 | EXP-008 S2/op29 | O | Clave contextual de selección incluye sesión, tabla y grupo, R-03, R-04 |
| F3F-008 | Categorías conceptualmente equivalentes tienen IDs diferentes: Total de sexo ECP `451` y Ambos sexos EPA `454` | EXP-008 S2/op31 | O | No reutilizar equivalencias por nombre o memoria, R-03, R-09 |
| F3F-009 | Un mismo grupo puede devolver FK_Variable diferentes: edad EPA 133222 devuelve `357:10559` y `360:283906` | EXP-008 S2/op31 | O | No atribuir un único FK_Variable al grupo, R-04 |
| F3F-010 | Los valores incluyen jerarquías: Madrid con FK_JerarquiaPadres y Ambos sexos EPA con padre 451 | EXP-001 S1/op9; EXP-008 S2/op31 | O | Preservar jerarquías sin sustituir automáticamente un valor por su padre, R-03, R-09 |
| F3F-011 | Varios valores de territorio seleccionados producen varias series en una extracción | EXP-003 S2/op9,11 | O | Admitir multiselección y verificar correspondencia por metadatos, R-09, R-18 |
| F3F-012 | Varias dimensiones combinadas producen seis series: tres territorios por dos sexos | EXP-004 S2/op13 | O | Comprobar cardinalidad y categorías, sin asumir un producto cartesiano general, R-09 |

## Resultados estadísticos

| ID | Descripción | Origen y evidencia | Grado | Implicación técnica y requisito derivado |
|---|---|---|---|---|
| F3F-013 | Las series identifican categorías, unidad y escala mediante COD, Nombre, MetaData, Unidad y Escala | EXP-001–005 y EXP-008; S1/op11,13; S2/op11,13,15,33 | O | Normalizar sin perder metadatos; no asociar por posición, R-06, R-09 |
| F3F-014 | `total_observations=1` coexiste con una serie y 13 observaciones temporales | EXP-002 S1/op13 | O | Contar series y elementos Data por separado; no renombrar el literal, R-06 |
| F3F-015 | El intervalo explícito recupera 13 fechas trimestrales; sin periodo el servidor informa nult=1 aplicado automáticamente | EXP-002 S1/op13; EXP-005 S2/op15 | O | Registrar periodo solicitado y aplicado; no confundir último dato con fecha solicitada, R-09 |
| F3F-016 | Fecha, Periodo y Anyo cumplen papeles distintos; EPA Fecha=2025-01-01 junto a Periodo=T1 indica trimestre | EXP-002; EXP-005; EXP-008 S2/op33 | O+I | Mostrar periodo estadístico preciso y huso original, R-09 |
| F3F-017 | La población de 2025 es definitiva; el último dato recuperado (2026-10-01) es provisional | EXP-001 S1/op11; EXP-005 S2/op15 | O | Propagar TipoDato y evitar comparar sin advertir revisiones/fechas, R-09 |
| F3F-018 | ECP devuelve Personas, EPA Tasas; ambas con factor 1E0. El símbolo % no está explícito en Unidad de EPA | EXP-008 S2/op33 | O (unidad literal) + interpretación estadística ratificada por el responsable: EPA 9,11 % de población parada respecto a activa | No interpretar todas las unidades Tasas como porcentajes; determinar base mediante metadatos y definición, R-10 |
| F3F-019 | Cada resultado de tabla aporta source con operación, tabla, URL, filtros y periodo | EXP-001 S1/op11; EXP-008 S2/op33 | O | Conservar fuentes individuales y asociarlas a cada cifra, R-12 |
| F3F-020 | Las sumas Hombres+Mujeres coinciden exactamente con los totales en las tres comunidades | EXP-003/004 S2/op11,13; cálculo detallado en informe | O+cálculo reproducible | Cálculos deterministas sobre datos compatibles y medidas aditivas, R-11 |

## Errores y recuperación

| ID | Descripción | Origen y evidencia | Grado | Implicación técnica y requisito derivado |
|---|---|---|---|---|
| F3F-021 | El valor inventado 999999999 se rechaza en la consulta ensayada | EXP-006 A, S2/op17 | O | Validar pertenencia antes de extracción, R-03, R-04 |
| F3F-022 | Confundir group_id con FK_Variable produce un error específico | EXP-006 B, S2/op19 | O | Conservar el vínculo entre grupo y objeto de valor, R-04 |
| F3F-023 | Un filtro sin separador, `9009`, es rechazado | EXP-006 C, S2/op21 | O | Formar filtros determinísticamente, sin aceptar texto libre del LLM, R-04 |
| F3F-024 | Once errores funcionales BLOCKED llegan con isError=false y status=ok | EXP-006 A–C y EXP-007; 11 llamadas únicas | O | Separar estado MCP y funcional por elemento, R-05 |
| F3F-025 | Los bloqueos de secuencia incluyen required_step y next_step; no todos los errores de filtros tienen esos campos | EXP-007 S3/op3,5,7,15,17,21; EXP-006 A–C | O | Recuperación basada en estado y esquema; abstenerse si falta información, R-05, R-08 |
| F3F-026 | El next_step general puede sugerir avanzar mientras un elemento exige volver al paso 2/3 | EXP-007 S3/op5,7,17 | O | Dar prioridad al error específico; no ejecutar texto del servidor, R-05, R-19 |
| F3F-027 | La consulta de control funciona tras tres filtros erróneos sin redescubrir todo el contexto | EXP-006 D, S2/op23 tras op17,19,21 | O | No borrar todo el contexto ante cualquier error; invalidar solo lo demostrado, R-02, R-08 |
| F3F-028 | Paso 2 con operación conocida se permite sin paso 1 en S3; otras dependencias probadas sí bloquean | EXP-007 D, S3/op13, frente a instrucciones T1 | O+D discrepantes | Imponer secuencia propia; registrar discrepancia acotada, R-01 |

## Rendimiento, volumen y trazabilidad

| ID | Descripción | Origen y evidencia | Grado | Implicación técnica y requisito derivado |
|---|---|---|---|---|
| F3F-029 | Latencias varían: selección de tablas 1,723199–18,532945 s; los bloqueos rápidos no representan consultas con datos | EXP-001/003/007/008; métricas del informe | O | Medir por herramienta, estado y volumen, R-08, R-15 |
| F3F-030 | El catálogo EPA se trunca en EXP-008 y se continúa con una candidata disponible | S2/op27: 360 coincidencias, 100 devueltas; op29–33 | O; justificación comunicada | No confundir cobertura parcial con exhaustiva; política de refinamiento, R-07 |
| F3F-031 | Tamaños de catálogos difieren: ECP 78 tablas, EPA 1093; la comparación no prueba causalidad de latencia | EXP-008 S2/op27 | O+I | Acotar resultados y contexto LLM; límites de tamaño, R-16, R-22 |
| F3F-032 | Selección de operación en 0,067819 s después de otra previa podría aprovechar reutilización de catálogo | EXP-008 S2/op25 frente a S2/op3 | H | No asumir caché; medir versiones, frescura y estado antes de optimizar, O-01 |
| F3F-033 | Selección de tablas consume 18,532945 de 22,203046 s en EXP-008 (83,47 %) | S2/op25–33 | O+cálculo | Cuello de botella de este ensayo; perfilar antes de generalizar, R-15 |
| F3F-034 | ECP/EPA se agrupan en cinco llamadas; una extracción devuelve dos tablas con periodos distintos | EXP-008 S2/op25–33 | O | Tratar estados/fuentes por elemento; no homogeneizar periodos, R-18; optimización O-02 |
| F3F-035 | Exportaciones son acumulativas y respuestas aparecen duplicadas en dos canales equivalentes | 17 JSON; 152 llamadas acumuladas → 32 únicas; canales iguales en las 32 | O | Deduplicar trazas y contexto sin eliminar llamadas reales repetidas, R-06, R-22 |
| F3F-036 | Servidor devuelve versión vacía y exportaciones tienen closed_at_utc=null; no acreditan versión semántica ni cierre | S1–S3/initialization y metadatos de todos los JSON | O | Registrar versión/commit sin completar campos, R-17; cierre requiere validación independiente R-02 |

## Ratificación y alcance pendiente

El responsable ratifica las correspondencias A–H de EXP-007, contrastadas con S3: ocho pruebas diseñadas y diez ejecuciones reales, incluidas tres de C. La discrepancia de comportamiento del paso 1 se conserva; no hay discrepancia entre las correspondencias comunicadas y los JSON. El catálogo de 36 hallazgos queda adoptado sin reconstruir H-001–H-048.

Las validaciones manuales comunicadas de persistencia y navegación se documentan en el [informe](F3_MCP_EVALUATION.md) y el [backlog](F3_EXPLORER_BACKLOG.md), sin atribuirlas a los JSON ni añadir hallazgos que alteren este catálogo. Las pruebas sistemáticas de memoria, concurrencia, ciclo de vida y cierre se aplazan a F4 como limitación aceptada de F3.9.1; no se considera probado el aislamiento concurrente ni el cierre a partir de las instantáneas.
