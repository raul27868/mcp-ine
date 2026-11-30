# F3.9.3B — Máquina de estados

Diseño aprobado 2026-11-30. No implementado. Base: [R-01–R-08, R-18–R-20](F3_BACKEND_REQUIREMENTS.md), F3F-001–004, 006–012, 021–028 y [EXP-009](F3_9_2C_VALIDATION.md).

## Flujo y guardas

| Estado | Guarda y acción | Siguiente |
|---|---|---|
| INTERPRET | Intención válida, alcance y límites | OPERATIONS o CLARIFY/ABSTAIN |
| OPERATIONS | Sesión propia inicializada; términos validados | TABLES |
| TABLES | Operaciones recuperadas y seleccionadas en esta sesión; agrupar candidatas | GROUPS |
| GROUPS | Tablas recuperadas de sus operaciones | VALUES |
| VALUES | Grupos de cada tabla recuperados; agrupar peticiones; det=0 | DATA |
| DATA | Todas las categorías y pares FK_Variable:Id comprobados por objeto y tabla; periodo válido | VALIDATE |
| VALIDATE | Cobertura, categorías, fechas, unidad, escala, calidad, fuente y cálculo comprobados | RESPOND o ABSTAIN/CLARIFY |
| RESPOND | Evidencias válidas; cifras insertadas desde Python | cierre |
| REFINE | Límite disponible y modificación justificada | etapa permitida |
| CLARIFY | Ambigüedad no resuelta | cierre y nueva consulta al contestar |
| ABSTAIN | No existe evidencia suficiente o límite agotado | cierre |

La máquina es por consulta y por rama de operación/tabla/grupo, no un contador global. Cada transición conserva procedencia y propietario. Una modificación anterior invalida selecciones descendientes afectadas; no reutilizar datos de otra sesión. Repetir extracción solo con contexto vigente. EXP-007 mostró que el servidor permitió paso 2 sin paso 1: Python lo rechaza incluso si el servidor lo admite.

## Diagnóstico y recuperación

| Clase | Política |
|---|---|
| SUCCESS | Validar antes de avanzar; no equivale a exactitud estadística |
| PARTIAL | Distinguir truncamiento de error por elemento; refinar o justificar cobertura parcial; no usar elementos fallidos |
| BLOCKED | Identificar required_step específico, comprobar estado y volver únicamente a etapa permitida |
| FUNCTIONAL_ERROR | Candidata alternativa válida o abstención |
| MCP_ERROR | Detener transición y diagnosticar |
| TIMEOUT | No reenviar automáticamente; resultado incierto |
| COMMUNICATION_ERROR | Invalidar contexto no verificable |
| UNEXPECTED_RESPONSE | Detener flujo afectado; no mezclar canales divergentes |
| INTERRUPTED | Cancelar y cerrar |

El texto next_step nunca se ejecuta. El error específico prevalece sobre el recordatorio general. Máximo provisional dos refinamientos por etapa, sujetos también a límites globales de llamadas y tiempo. No borrar contexto no afectado si sigue comprobado. No adoptar reintentos automáticos de resultado incierto.

## Ciclo de vida
Una sesión stdio por consulta activa, propietario explícito, cierre en éxito, abstención, aclaración, fallo y cancelación. La aclaración libera recursos; una nueva consulta reconstruye las selecciones. Un hijo MCP no recibe clave de inferencia. No compartir sesión ni caché de IDs entre usuarios. Verificar EOF, cancelación, timeout, cierre de procesos, aislamiento y memoria en F4 antes de uso público. Una instantánea con closed_at_utc=null no acredita cierre.

Reutilizar response_diagnostics.py tras revisión de garantías. Los casos negativos y criterios R-01–R-08 siguen pendientes de implementación y prueba del orquestador.
