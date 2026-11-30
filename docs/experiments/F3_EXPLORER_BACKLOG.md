# F3.9.2 — Backlog propuesto de MCP Explorer v0.1.1

Estado: **F3.9.2A completada y aceptada**; F3.9.2B aceptada v0.1.1.dev1; C aceptada v0.1.1.dev2. F3.9.2 completa (EX-01–EX-13). [F3.9.1](F3_MCP_EVALUATION.md) está completada y validada por el responsable. La versión de F3.9.2A validada es 0.1.1.dev0. Estas mejoras no incluyen backend, LLM, OpenRouter ni cambios del MCP oficial.

## Mejoras y criterios propuestos

| ID | Mejora pendiente | Criterio de aceptación propuesto |
|---|---|---|
| EX-01 | Historial de comandos mediante flechas | Arriba/abajo recorre comandos sin transmitir escapes a MCP ni ejecutar una selección automáticamente |
| EX-02 | Edición con flechas | Izquierda/derecha permite editar Unicode y JSON conservando el contenido enviado |
| EX-03 | Historial persistente | Opt-in configurable, ubicación privada fuera del árbol publicado, permisos restrictivos, borrado disponible y exclusión Git; no registrar credenciales |
| EX-04 | Autocompletado de herramientas | Solo usa nombres descubiertos de la sesión vigente; contempla actualización del catálogo y herramienta retirada |
| EX-05 | Visualización resumida de respuestas | Resumen marcado como parcial, con contadores/error/truncamiento, manteniendo respuesta original completa en exportaciones |
| EX-06 | `last` | Muestra resumen de última invocación y estado MCP/funcional separados |
| EX-07 | `last full` | Permite consultar respuesta íntegra en una vista segura, sin ejecutar controles de terminal |
| EX-08 | `session` | Muestra ID, versiones, commit, protocolo e inicio; distingue ausencias y sesión abierta/cerrada |
| EX-09 | `stats` | Cuenta llamadas reales por estado/herramienta y suma latencias; no confunde protocolo, canales duplicados, series u observaciones |
| EX-10 | `replay` | Diseñar antes su política: vista previa, selección explícita y sesión destino independiente; no ejecutar automáticamente exports no confiables ni reintentar acciones de resultado desconocido |
| EX-11 | Avisos de truncamiento | Señala ruta/tabla afectada, cantidad devuelta y cobertura conocida; no afirma catálogo completo |
| EX-12 | Detección de errores funcionales | BLOCKED interno con isError=false se muestra como error funcional, sin alterar la respuesta original exportada |
| EX-13 | Paginación de resultados en consola | Navegación de vista sin perder filas ni recortar exportaciones; distinguir paginación visual de nextCursor MCP y de catálogos truncated |

Evaluar primero biblioteca estándar para edición de línea en Ubuntu. Cualquier dependencia adicional necesitará justificación y decisión de fase, manteniendo la compatibilidad con el entorno oficial; no se instala ninguna en F3.9.1. Conservar siempre la respuesta completa en exportaciones, incluso si la pantalla se resume o pagina.

## Navegación en tmux: evidencia y pendientes

El responsable comunica el 2026-11-30 las siguientes validaciones manuales, que no se deducen de los JSON ni se han vuelto a ejecutar en esta fase:

- Persistencia de la sesión MCP mediante tmux validada, con conservación del identificador tras desconectar y reconectar SSH.
- Problemas con Ctrl+B seguido de d; alternativa funcional utilizada: `tmux detach-client -s ine`.
- Recuperación de sesión con `tmux attach -t ine`.
- Desplazamiento vertical con `tmux copy-mode -t ine` y consulta del historial visual con `tmux capture-pane`.
- Problemas de interpretación de las flechas en MCP Explorer v0.1.0 y aparición de secuencias de escape como `^[[A`.
- Descarga de evidencias funcional mediante la utilidad local `ine-download`.

La comunicación del responsable complementa las notas privadas T2 sin modificar los originales. Se distinguen navegación del historial y edición de comandos del explorador, desplazamiento del terminal y modo de copia de tmux. Las alternativas de tmux y descarga sí se comunican como utilizadas; EX-13 aceptado en F3.9.2B; EX-01–EX-04 aceptados en F3.9.2A. La persistencia observada manualmente no sustituye pruebas sistemáticas de ciclo de vida/cierre o concurrencia, aplazadas a F4.

## Secuencia posterior

Validación humana F3.9.1 → autorización e implementación F3.9.2 → F3.9.3 preparación de F4 → autorización específica de F4. Ninguna flecha constituye aprobación automática. No realizar commits, push o merge sin autorización expresa.

## Seguimiento F3.9.2A

EX-01–EX-04 implementados como candidata 0.1.1.dev0 con editor estándar Linux. EX-03 persiste únicamente comandos sin argumentos para no guardar consultas ni credenciales; historial completo en memoria. Validación comunicada por el responsable: 35/35 pruebas offline (0,225 s), 16/16 comprobaciones VPS, ninguna incidencia. Aceptada el 2026-11-30. EX-05–EX-08 y EX-13 aceptados en dev1. EX-09–EX-12 quedan para C, con avisos básicos EX-11/12 en B. No se inicia C ni F4.

## Seguimiento F3.9.2B

Aceptada el 2026-11-30 por el responsable: 46/46 pruebas offline (0,340 s) y 8/8 comprobaciones visuales VPS, sin observaciones. Véase [registro de aceptación](F3_9_2B_VALIDATION.md). EX-09–EX-12 permanecen pendientes de F3.9.2C, incluidos el diagnóstico sistemático y el diseño seguro de replay. Este cierre no inicia C, F3.9.3 ni F4.

## Seguimiento F3.9.2C

EX-09–EX-12 implementados y aceptados en dev2. EX-10 se limita a enumerar, revisar y mostrar una llamada para copia manual, con advertencia de sesión destino independiente; no hay ejecución, importación de exportaciones ni reintentos automáticos. Aceptada el 2026-11-30 por el responsable: 65/65 pruebas offline (0,229 s), 8/8 comprobaciones visuales VPS y EXP-009, sin observaciones. Véase [registro de aceptación](F3_9_2C_VALIDATION.md). F3.9.3 y F4 no iniciadas; la versión estable y el cierre de F3 siguen pendientes.

## Consolidación final

F3.9.3 aprobada (5/5). EX-01–EX-13 aceptados; versión 0.1.1 preparada sin cambios funcionales, pendiente de [validación final](F3_RELEASE_VALIDATION.md). No se añade backlog funcional ni se inicia F4.

Cierre final 2026-11-30: 0.1.1 estable aceptada, F3 cerrada, sin nuevas funcionalidades. [Validación](F3_RELEASE_VALIDATION.md). F4 no iniciada.
