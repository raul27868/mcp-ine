# F3.9.1 — Requisitos derivados para F4 y fases posteriores

Estado: especificación documental aceptada como parte de F3.9.1, completada y validada por el responsable el 2026-11-30; **sin implementación ni validación funcional del futuro backend**. No constituye autorización para OpenRouter, despliegue, LIVE o nuevas dependencias. F4 no iniciada. Mantienen vigencia el [modelo de seguridad](../SECURITY_MODEL.md), la [arquitectura](../ARCHITECTURE.md) y las aprobaciones por fase del [plan](../PLAN.md).

Base verificable: [hallazgos F3F](F3_FINDINGS.md) e [informe experimental](F3_MCP_EVALUATION.md). Los casos de aceptación siguientes son futuros: no se presentan como pruebas ya ejecutadas.

## Separación de responsabilidades

El LLM podrá interpretar la pregunta, generar términos de búsqueda, proponer operaciones/tablas candidatas, interpretar dimensiones/categorías, resolver ambigüedades y redactar una respuesta usando resultados verificados. Sus propuestas son datos no confiables; no autorizan llamadas, IDs, filtros, cálculos o cifras por sí mismas.

Python controlará la secuencia, el ciclo de sesiones, las validaciones, filtros, normalización, recuperación, truncamientos, cálculos, fuentes y registros. Las herramientas MCP también son una frontera de confianza: ni instrucciones ni textos de recuperación se ejecutarán como código u órdenes. La futura integración deberá mantener los controles de presupuesto, autenticación y aislamiento ya previstos, según sus fases correspondientes.

## Obligatorios para el componente al incorporarse a su fase

| ID | Requisito verificable | Origen | Criterio de aceptación futuro |
|---|---|---|---|
| R-01 | Máquina de estados Python de cinco pasos por sesión/consulta y tabla; reutilizar selecciones solo si ya están validadas en ese contexto | F3F-001,002,028 | Prueba negativa rechaza localmente paso 2 sin paso 1 aunque el MCP lo permita; rechaza 3/4/5 sin prerrequisitos y permite repetir datos con contexto válido |
| R-02 | Ciclo de vida stdio persistente durante la consulta, propietario explícito y contexto independiente por consulta/usuario; cierre controlado | F3F-002–004,027,036 | Dos consultas concurrentes no comparten IDs/estado; EOF, cancelación y fallo cierran hijo; timeout no provoca reintento ni reutilización dudosa automáticamente |
| R-03 | Validar operación/tabla/grupo/valor contra resultados anteriores de la misma consulta; claves contextualizadas por tabla y grupo | F3F-005,007,008,010,021 | Una ID válida en otra tabla/sesión o no recuperada se rechaza; conservar objeto de origen, jerarquía y procedencia; propuesta LLM no basta |
| R-04 | Construir cada tv únicamente con FK_Variable e Id del **mismo objeto recuperado**; no asignar FK_Variable al grupo | F3F-006–009,021–023 | Fixture con grupo EPA que mezcla FK 357/360 produce pares correctos; falta de cualquiera de los campos bloquea extracción y exige recuperar valores con det=0; group_id y texto libre nunca forman filtros |
| R-05 | Distinguir éxito/error de protocolo, éxito/error funcional y éxito estadístico por cada resultado | F3F-024–026 | Con isError=false y results[*].error o results_by_table[*].error clasifica error funcional, conserva required_step/next_step y no presenta datos; error específico prevalece sobre next_step general |
| R-06 | Normalizar capas de JSON textual y preservar original; comparar canales antes de deduplicar | F3F-013,014,035 | Dos canales iguales generan un objeto normalizado; distintos provocan discrepancia explícita; 1 serie con 13 Data produce contadores 1/13 y conserva total_observations=1 sin reinterpretarlo |
| R-07 | Detectar truncamientos de cada elemento de catálogos y paginación MCP de herramientas/recursos; separar ambos mecanismos | F3F-030 | truncated=true impide afirmar búsqueda exhaustiva; se refina consulta/top_n dentro de límites o se registra cobertura parcial y se solicita decisión; nextCursor se sigue hasta terminar con protección frente a bucles |
| R-08 | Timeouts y reintentos acotados, sin ejecutar instrucciones de recuperación automáticamente; reconciliar estado antes de repetir | F3F-025,027,029 | Error específico lleva solo a un paso permitido por máquina de estados; timeout con resultado desconocido no reenvía por defecto; límites de intentos/tiempo se prueban con mocks |
| R-09 | Verificar territorio, sexo/edad y otras categorías por MetaData; periodo solicitado/aplicado, Fecha/Periodo/Anyo, periodicidad y TipoDato | F3F-008,010–017 | Detecta serie de otro territorio, omisiones o duplicados; EXP-005 se etiqueta 2026-10-01 provisional y EPA como T1 2025, sin confundir con fecha de consulta o dato puntual |
| R-10 | Validar unidades, escalas y población/denominador estadístico antes de comparar o convertir. **No interpretar automáticamente todas las unidades Tasas como porcentajes**; determinar la base mediante metadatos y definición del indicador | F3F-018; ratificación del responsable | Preserva Personas/Tasas y factor 1E0. EPA: permite 9,11 % por definición de población parada respecto a activa, manteniendo separado el literal Tasas; un indicador con otra base (por ejemplo por mil) no recibe % por compartir ese literal. Si faltan metadatos/definición suficientes, declara la carencia; rechaza mezcla de unidades incompatibles |
| R-11 | Cálculos deterministas reproducibles con operandos y fórmula trazables; solo sobre medidas compatibles | F3F-020 | Reproduce las tres sumas de EXP-004 y diferencias cero contra EXP-003; no suma tasas ni mezcla fechas/escala; registra entradas, resultado y tratamiento de faltantes/redondeo |
| R-12 | Fuente individual por cifra y cálculo: operación, tabla, URL oficial, filtros, periodo, serie y trazas | F3F-019,034 | Respuesta de dos tablas mantiene dos fuentes; cálculo cita sus operandos; falta de fuente se expresa y bloquea la atribución de verificación completa |
| R-13 | Redacción del LLM limitada a datos recuperados y cálculos aprobados; abstención explícita ante carencias | F3F-005,024 | Ensayo adversarial con cifra inventada o consulta bloqueada no termina en una cifra presentada como recuperada; cada afirmación numérica enlaza a un dato/cálculo validado |
| R-14 | Al incorporar OpenRouter, aplicar presupuesto, autorización y límites previos independientemente del LLM | Modelo de seguridad; separación de responsabilidades | Antes de primera llamada real hay autorización de fase; pruebas de saldo desconocido/agotado, concurrencia y revocación impiden gasto; secretos no llegan a MCP, frontend o trazas |
| R-15 | Registrar latencia por herramienta/estado/volumen; tokens y coste solo cuando exista integración de pago | F3F-029,031,033 | Métricas separan bloqueos, éxito, tiempo humano y protocolo; tokens/coste sin proveedor real figuran como no aplicables, nunca como medición; con proveedor se reconcilia consumo según política vigente |
| R-16 | Límites configurables de tamaño, memoria, número de resultados, contexto y persistencia, sin perder evidencia completa de forma silenciosa | F3F-031; entorno de recursos limitado | Mocks de salida grande activan límite explícito y almacenamiento privado o interrupción controlada; el LLM recibe una selección trazable y sabe que es parcial; se mide RAM antes de despliegue |
| R-17 | Trazabilidad de entorno y configuración efectiva sin completar datos ausentes | F3F-036 | Registro distingue versión explorador/SDK/servidor/protocolo/commit; servidor con versión vacía permanece vacío; registrar Python y estado de checkout cuando se pueda comprobar, indicando ausencia si no |
| R-18 | Solicitudes agrupadas con estado, selección y fuente por operación/tabla; no imponer un periodo único | F3F-011,034 | Lote ECP+EPA conserva 2025-01-01 y T1 2025; lote con un elemento bloqueado no se clasifica como éxito global; respeta límites de esquema y flujo |
| R-19 | Esquemas/allowlist y tratamiento de toda entrada/salida como datos no confiables | F3F-026; modelo de seguridad | Parámetros desconocidos o herramienta fuera de allowlist se rechazan; texto que pide ejecutar código, acceder a secretos o cambiar instrucciones no tiene efectos; no eval/exec/shell del modelo |
| R-20 | Separar selección semántica de validación determinista y conservar la justificación de candidatas | F3F-005,030 | Modelo puede proponer IDs presentes y describir su adecuación; backend verifica pertenencia, dimensiones, periodo y cobertura antes de extracción; selección fallida produce aclaración o abstención |
| R-22 | Contexto LLM sin duplicidades de canales/exportaciones, manteniendo trazas completas privadas | F3F-031,035 | Las 17 exportaciones no multiplican las 32 llamadas; dos representaciones de un resultado no duplican tokens; dos llamadas reales con argumentos iguales siguen siendo dos eventos |

La reserva R-21 se utiliza en recomendaciones a continuación; los IDs no implican orden de implementación. R-01–R-13 y R-16–R-20/R-22 deberán validarse al construir el backend, R-14/R-15 de pago antes de llamadas reales en F4 o su fase autorizada. Los ensayos de autenticación/LIVE siguen perteneciendo a F6; esta especificación no los adelanta ni reduce.

Las pruebas sistemáticas de memoria, concurrencia, ciclo de vida y cierre de procesos de R-02/R-16 se aplazan a F4 por decisión del responsable (2026-11-30), como limitación aceptada de F3.9.1. No se declaran superadas ni se ejecutan ahora; este aplazamiento no inicia F4 ni autoriza acceso al VPS.

## Recomendaciones

| ID | Recomendación | Origen | Criterio de aceptación futuro |
|---|---|---|---|
| R-21 | Pedir aclaración cuando distintas operaciones/categorías o periodos sean semánticamente plausibles | F3F-005,008,016 | Ante ambigüedad, presenta candidatas con sus diferencias y no inventa preferencia del usuario; la respuesta elegida queda registrada |
| REC-02 | Vista legible de evidencia y calidad con avisos de provisionalidad, error funcional y cobertura parcial | F3F-017,024,030 | Un revisor identifica periodo, unidad, fuente y limitaciones sin leer toda la exportación, conservando acceso privado al resultado íntegro |

## Optimizaciones futuras, condicionadas a mediciones

| ID | Posibilidad | Hipótesis y aceptación antes de adoptarla |
|---|---|---|
| O-01 | Reutilización/caché de catálogos | F3F-032 no prueba caché. Comparar ejecuciones controladas, fijar frescura/versión y medir RAM/latencia; nunca compartir estado privado ni saltarse R-01/R-03 |
| O-02 | Agrupar selecciones y extracciones compatibles de varias operaciones | F3F-034 demuestra viabilidad en dos operaciones, no ganancia general. Comparar latencia/volumen con misma cobertura y límites; conservar periodos/fuentes/errores por elemento según R-18 |

No se propone caché global de sesiones ni ejecución autónoma de texto de recuperación. Ningún requisito modifica decisiones de infraestructura o seguridad previamente aprobadas.
