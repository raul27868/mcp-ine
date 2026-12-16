# MCP Explorer — guía de ejecución

**Estado actual:** v0.1.1 estable aceptada; F3.9.2A/B/C aceptadas. Véase la sección final para las novedades. La guía F3.5 y su nota histórica F3.9.1 se conservan a continuación.

## Guía histórica F3.5 (v0.1.0)

Nota de seguimiento F3.9.1: esta es la guía original de implementación F3.5. Después, el responsable completó F3.8 en el VPS; la [evaluación consolidada](../docs/experiments/F3_MCP_EVALUATION.md) contrasta sus ocho experimentos con 17 exportaciones locales. Las afirmaciones de pruebas pendientes y ausencia de integración real más abajo describen la entrega original de F3.5, no la disponibilidad posterior de registros reales. No se han reejecutado las pruebas ni consultas reales durante la consolidación documental. La versión del explorador sigue siendo 0.1.0; [v0.1.1 es un backlog pendiente](../docs/experiments/F3_EXPLORER_BACKLOG.md). F3.9.1 quedó completada y validada por el responsable el 2026-11-30. F3 permanece abierta, F4 no iniciada y F3.9.2 sin iniciar.

Cliente experimental privado de consola en español. Descubre e invoca herramientas reales del MCP oficial mediante stdio, sin LLM, OpenRouter, backend web ni puertos de escucha. Mantiene un único subproceso y una sesión durante toda la consola. F3.6 queda fuera del alcance.

## Ejecución en el entorno objetivo

Ubuntu 24.04, Python 3.12, usuario sin privilegios `mcp-ine`. Se reutiliza **el Python del entorno virtual oficial**, ya instalado con `uv sync --locked --no-dev`. No instalar dependencias del explorador, ejecutar `uv sync` ni modificar el repositorio oficial o su lockfile para usarlo.

Los siguientes comandos son para validación manual por el responsable en un entorno autorizado; no se han ejecutado en el VPS. Sustituir `/ruta/pregunta-al-ine` por la ubicación de esta rama, legible por el usuario de ejecución.

```bash
# Solo comprueba imports y API del SDK instalado. No inicia MCP ni accede al INE.
/opt/mcp-ine/ine-mcp/.venv/bin/python \
  /ruta/pregunta-al-ine/experiments/mcp_explorer.py --check-sdk

/opt/mcp-ine/ine-mcp/.venv/bin/python \
  /ruta/pregunta-al-ine/experiments/mcp_explorer.py \
  --uv /opt/mcp-ine/bin/uv \
  --mcp-dir /opt/mcp-ine/ine-mcp \
  --results-dir /ruta/privada/mcp-explorer-results \
  --timeout 30
```

La ruta privada de resultados debe ser escribible por `mcp-ine` y quedar fuera de cualquier directorio publicado. Sin `--results-dir`, se usa `experiments/results/` junto al script. `--timeout` debe ser positivo y finito; cubre cada operación MCP (incluida inicialización) y cada recorrido completo de paginación. No es un límite global de duración de la consola ni del arranque de `uv`.

El hijo se inicia exactamente mediante argumentos separados:

```text
uv run --directory RUTA_MCP --no-sync ine-mcp
```

`--no-sync` evita sincronizar dependencias. Utilizar el entorno previamente preparado y su versión fijada; el explorador no prepara ni actualiza el servidor. El transporte del SDK selecciona el entorno mínimo heredado; el cliente no incorpora claves, callbacks de inferencia ni ejecución de instrucciones del servidor.

## Compatibilidad del SDK

Se usan `ClientSession`, `StdioServerParameters` y `stdio_client` oficiales. La inicialización conserva la respuesta completa del servidor, incluidos `serverInfo`, `protocolVersion`, `capabilities` e `instructions`. Los modelos se serializan mediante `model_dump(mode="json", by_alias=True)`, preservando campos como `structuredContent`, `isError` y `nextCursor`.

La API se contrastó con las fuentes primarias del [SDK 1.x](https://github.com/modelcontextprotocol/python-sdk/blob/v1.x/src/mcp/client/session.py), el [SDK 2.1.1](https://github.com/modelcontextprotocol/python-sdk/blob/v2.1.1/src/mcp/client/session.py) y el [proyecto oficial INE](https://github.com/es-ine/mcp/blob/main/pyproject.toml). Sus ramas remotas pueden cambiar y **no identifican el commit instalado en el VPS**. No se presume una versión instalada: `--check-sdk` comprueba su API sin cambiarla, y cada sesión registra su versión efectiva y el commit local del INE obtenido mediante `git rev-parse HEAD` (o `null` si no está disponible). El commit por sí solo no certifica que el checkout esté limpio.

La paginación usa `PaginatedRequestParams` cuando la firma admite `params`; para SDK anteriores usa `cursor`. No fija un segundo lockfile ni crea otro entorno virtual. Las pruebas de ambos caminos usan mocks; la compatibilidad efectiva del SDK del VPS y el intercambio stdio real siguen pendientes de la lista manual.

## Consola

El prompt es `ine-mcp>`. Los nombres se toman siempre de `tools`, sin catálogo inventado.

| Comando | Acción |
|---|---|
| `info` | Versión del explorador y SDK, commit, identidad del servidor, protocolo, capacidades e instrucciones |
| `tools` | Todas las páginas de herramientas reales, nombres, descripciones y esquemas |
| `schema NOMBRE` | Esquema de entrada y salida (`null` si el servidor no lo devuelve) |
| `resources` | Todas las páginas de recursos; aviso si no se anuncia la capacidad |
| `read URI` | Leer un recurso a través del servidor MCP |
| `call NOMBRE JSON` | Invocar una herramienta existente con un objeto JSON |
| `history` | Nombre, fecha UTC, estado y latencia de cada invocación enviada |
| `save` | Guardar una instantánea completa local, sin publicación automática |
| `help` | Ayuda |
| `exit` | Salir y cerrar sesión y subproceso |

Ejemplo **ficticio de sintaxis**, no es una herramienta del INE ni una llamada ejecutada:

```text
ine-mcp> call herramienta_ficticia {"territorio": "España", "periodo": "2025"}
```

No envolver el JSON en comillas de shell. Se rechazan arrays, escalares, JSON mal formado y números no finitos. Los argumentos se transmiten como datos al SDK; la validación del esquema de entrada corresponde al servidor. El explorador muestra los esquemas pero no añade un validador propio. Herramientas inexistentes y comandos incorrectos no cierran la sesión. Una capacidad ausente produce un aviso; si el servidor la anuncia pero rechaza la petición, se registra y muestra el error y la consola continúa.

Tras cada invocación enviada se muestran nombre, estado y segundos medidos con `time.perf_counter()`. Estados: `ok`, `mcp_error` para `isError=true`, `communication_error` para excepciones del SDK/transporte o timeout, e `interrupted` para cancelaciones. No hay reintentos automáticos. Un timeout no garantiza que el servidor haya detenido su trabajo; no repetir una invocación sin revisar sus efectos.

La entrada usa un lector cancelable de asyncio en Linux; una redirección desde fichero regular usa un hilo. `exit`, EOF (Ctrl+D) o Ctrl+C abandonan los contextos del SDK en orden, cerrando sesión y transporte. No se crea un proceso por llamada ni se ejecuta código devuelto por MCP. Los controles de terminal se escapan al mostrar datos no confiables; el registro conserva los datos originales.

## Registro experimental

Solo `save` escribe resultados; salir no guarda automáticamente. Cada guardado crea un fichero distinto `session-UUID-SUFIJO.json` con permisos `0600`, sin sobreescritura. Los directorios nuevos se crean con `0700`; no se cambian los permisos de directorios preexistentes. La instantánea contiene:

- ID de sesión, versión del explorador/SDK, fecha UTC y commit oficial disponible.
- Respuesta completa de inicialización (identidad, versión, protocolo, capacidades e instrucciones).
- Operaciones MCP con argumentos, fecha UTC, duración, resultado completo, `isError`, estado y excepciones de comunicación. También se registran descubrimiento y lecturas de recursos.
- Fecha UTC del guardado. `closed_at_utc` queda `null` en una instantánea tomada con la consola abierta; el cierre se actualiza en memoria al terminar.

Los errores de sintaxis o herramientas rechazadas localmente no figuran como llamadas MCP enviadas. Los registros no se interpretan ni se completan con datos supuestos. Pueden contener consultas o contenido sensible: no introducir credenciales en argumentos y revisar los resultados antes de compartirlos. `experiments/results/*` está excluido de Git, excepto `.gitkeep`. Si se elige otra ruta dentro de un repositorio, el responsable debe excluirla también.

Se conservan resultados completos en memoria hasta terminar: aún no hay límite de tamaño ni rotación. En 961 MiB de RAM, evitar consultas masivas y sesiones largas; `save` no vacía el historial. La latencia incluye el tratamiento del resultado en el cliente y no mide solo la red. No se ha medido RAM ni Swap reales.

## Pruebas locales reproducibles

Desde la raíz, sin dependencias adicionales:

```bash
python3 -m unittest discover -s tests -v
python3 experiments/mcp_explorer.py --help
python3 experiments/mcp_explorer.py --version
```

Resultado local (2026-11-30, Python 3.12.3): **26 pruebas unitarias superadas**, con mocks y datos ficticios. Cubren comandos/JSON, resultados completos y estructurados, error MCP, errores de comunicación y timeout, latencia determinista, exportación JSON y permisos, herramientas inexistentes, esquemas opcionales, historial, capacidades ausentes y rechazadas, ambas APIs de paginación, cursores repetidos, lectura no bloqueante de pipes y retirada del lector al cancelar, reutilización del transporte y cierre por exit/EOF/Ctrl+C simulado/cancelación.

No hay `uv`, SDK MCP ni repositorio oficial instalado en este entorno local. `--check-sdk` falla de forma comprensible por esa ausencia. No se han realizado pruebas de integración con el SDK instalado, con el MCP real, acceso al VPS ni consultas reales al INE. No se han instalado dependencias, abierto puertos ni consumido servicios de pago.

## Lista de validación manual del VPS (pendiente)

- [ ] Confirmar autorización de F3.5, rama `f3-mcp-explorer`, usuario `mcp-ine` sin privilegios y Python 3.12; no modificar SSH, firewall ni servicios.
- [ ] Anotar commit y estado del checkout oficial y comprobar que su `uv.lock` permanece intacto antes y después. Usar la instalación existente; no sincronizar dependencias desde el cliente.
- [ ] Ejecutar `--check-sdk` con el Python oficial y anotar la versión efectiva. Esta comprobación no sustituye la conexión real.
- [ ] Iniciar la consola con rutas explícitas y una carpeta privada. Revisar `info`: identidad, versión, protocolo, capacidades e instrucciones efectivamente recibidas.
- [ ] Ejecutar `tools` y `schema` sobre un nombre descubierto. Comprobar todas las páginas si el servidor pagina; los mocks ya cubren este caso cuando el real devuelve una sola página.
- [ ] Probar `resources` y, si existe un recurso apropiado, `read URI`; si no hay capacidad, comprobar el aviso y continuar.
- [ ] Elegir manualmente dos consultas pequeñas y de solo lectura de las herramientas reales. Invocarlas según su esquema, revisar contenido, `structuredContent`, `isError`, fechas y latencias; contrastar los datos con la fuente del INE.
- [ ] Comprobar en otra terminal propia que ambas consultas usan el mismo proceso MCP y que cliente/servidor no añaden listeners. No cambiar configuraciones de red.
- [ ] Probar comando desconocido, JSON incorrecto y herramienta inexistente: debe continuar. Revisar `history` y `save`; verificar JSON completo, permisos y exclusión de Git.
- [ ] Revisar la ruta de error MCP cuando sea reproducible sin efectos; no asumir éxito por recibir un resultado. Probar timeout con una consulta segura y evitar reintentos automáticos.
- [ ] Salir con `exit`, EOF y Ctrl+C en sesiones separadas, también Ctrl+C durante una consulta segura; comprobar que no quedan procesos MCP huérfanos.
- [ ] Medir pico RAM/Swap y latencias con las consultas elegidas, anotar versión, commit y condiciones de medición. No extrapolar los mocks a rendimiento real.
- [ ] Revisar las evidencias privadas y obtener validación explícita del responsable. No avanzar a F3.6, fusionar con main ni publicar resultados automáticamente.

## F3.9.2A — editor de comandos (0.1.1.dev0)

Implementación aceptada por el responsable el 2026-11-30. En terminal interactivo Linux, el editor usa termios/tty y asyncio sin dependencias nuevas. Flechas, Inicio/Fin, Retroceso/Suprimir y Tab; ejecutar tools primero para descubrir nombres, que se actualizan en cada listado completo. No se consulta MCP al pulsar Tab. La entrada redirigida o --basic-input conserva el lector previo. El pegado entre delimitadores de bracketed paste no ejecuta saltos de línea; no se garantiza esa protección en terminales sin dicho protocolo. El historial completo permanece en memoria durante la sesión. --command-history guarda exclusivamente comandos sin argumentos en ~/.mcp-ine-explorer/commands.txt (0700/0600), nunca JSON, URI ni consultas; --clear-command-history lo borra sin iniciar MCP. No compartir el historial ni introducir secretos. La navegación del scrollback sigue siendo responsabilidad de tmux. Se rechaza al enviar una línea que haya superado 16.384 caracteres, en lugar de ejecutar una versión recortada. El editor trabaja por puntos de código y no garantiza tratamiento avanzado de todos los grafemas Unicode.

El responsable ejecutó python3 -m unittest discover -s tests -v: 35/35 en 0,225 s. Comunicó también 16/16 comprobaciones funcionales VPS sin incidencias, incluida consulta INE y exportación. Véase el registro de aceptación.

## F3.9.2B — presentación (0.1.1.dev1)

Las llamadas conocidas muestran un resumen parcial por defecto; last repite el resumen de la última llamada tools/call, last full muestra el resultado MCP íntegro (o el registro del error sin respuesta). session muestra identidad, versiones, protocolo y estado sin repetir initialize. next, prev, page N y page size N navegan filas locales (20 por defecto, 1–100); no cambian la sesión ni generan operaciones. Los encabezados y avisos se repiten en cada página; el tamaño cuenta filas lógicas, no líneas físicas. Una herramienta desconocida o canales divergentes requieren last full. Los errores internos y truncamientos son avisos básicos; no certifican validez estadística. Se muestran unidades literales, sin convertir Tasas genéricamente; datos, categorías, escala, fechas y fuente sin inferir ausencias. Los originales de save se mantienen sin cambios. tools, info y schema conservan su salida anterior.

El responsable comunica 46/46 pruebas offline (python3 -m unittest discover -s tests -v, 0,340 s) y 8/8 comprobaciones visuales VPS, sin observaciones. F3.9.2B aceptada el 2026-11-30. [Registro de aceptación](../docs/experiments/F3_9_2B_VALIDATION.md). El cierre documental no reejecuta pruebas, no accede al VPS ni inicia F3.9.2C.

## F3.9.2C — diagnóstico y métricas (0.1.1.dev2)

stats calcula métricas de la sesión actual sin consultar MCP. diagnose muestra el diagnóstico estructurado de la última llamada. Las clases exclusivas son SUCCESS (sin error explícito y estructura reconocida, no validación estadística), PARTIAL (truncamiento o resultados utilizables junto a errores), BLOCKED (solo bloqueos sin resultados utilizables), FUNCTIONAL_ERROR, MCP_ERROR, COMMUNICATION_ERROR, TIMEOUT, INTERRUPTED y UNEXPECTED_RESPONSE. Los errores y truncamientos también se contabilizan como señales independientes. required_step específico prevalece sobre next_step general; ninguna instrucción se ejecuta automáticamente.

Bytes: tamaño UTF-8 de JSON canónico serializado, no bytes de transporte ni memoria RAM. Se distingue envoltura completa y contenido normalizado; canales equivalentes se cuentan una vez. Latencias de llamadas y auxiliares por separado, sin sumar tiempo humano; series/observaciones acumuladas por llamada, no deduplicadas entre llamadas repetidas. Ausencias de medición se distinguen con contadores.

replay list enumera llamadas tools/call con índices desde 1; replay preview N muestra argumentos y diagnóstico; replay N solo imprime un comando para revisar y copiar manualmente. No carga ficheros, no ejecuta, no modifica historial de operaciones ni inicia otra sesión. Para repetir, utilizar otra sesión MCP independiente, reconstruir prerrequisitos y comprobar IDs/filtros vigentes. No ofrece comando ante resultados inciertos (timeout, cancelación, comunicación, MCP error, respuesta inesperada). No introducir secretos. Se mantienen los originales de save.

El responsable comunica 65/65 pruebas offline (python3 -m unittest discover -s tests -v, 0,229 s) y 8/8 comprobaciones visuales VPS, sin observaciones. EXP-009 completado según evidencia comunicada. F3.9.2C aceptada el 2026-11-30. [Registro de aceptación](../docs/experiments/F3_9_2C_VALIDATION.md). Este cierre no reejecuta pruebas, no accede al VPS ni inicia F3.9.3.

## Consolidación 0.1.1

Solo cambia la constante VERSION respecto a dev2. Ejecutar python3 experiments/mcp_explorer.py --version y python3 -m unittest discover -s tests -v. Comprobación breve en VPS según [validación final](../docs/experiments/F3_RELEASE_VALIDATION.md). No se declara cerrado F3 hasta la aceptación final.

## Aceptación final 0.1.1

Versión estable aceptada el 2026-11-30: 65/65 pruebas automatizadas y 7/7 comprobaciones finales comunicadas por el responsable. F3 cerrada; [registro](../docs/experiments/F3_RELEASE_VALIDATION.md). F4 no iniciada. Las notas previas de validación pendiente son históricas.

## F4.4A — Inventario de metadatos MCP

Véase [plan F4.4](../docs/experiments/F4_4_IMPLEMENTATION_PLAN.md). Desde la raíz del repo con Python del SDK oficial: `/opt/mcp-ine/ine-mcp/.venv/bin/python -m experiments.agent_mcp_inventory`. No ejecuta tools/call; conserva la sesión de descubrimiento en el directorio privado, tras cierre. Sin LLM ni ledger.

## F4.4B — Consulta real MCP fija

[Guía](../docs/experiments/F4_4B_MCP_POPULATION.md). Ejecutar desde raíz `/opt/mcp-ine/ine-mcp/.venv/bin/python -m experiments.agent_mcp_population --execute` solo para el ensayo de lectura autorizado; no invoca LLM, no modifica presupuesto. 392 pruebas offline; VPS pendiente.

## F4.4C.1 — Adaptador LLM offline

[Guía](../docs/experiments/F4_4C_1_LLM_ADAPTER.md). Ejecutar `python3 -m experiments.agent_llm_adapter --demo` desde raíz, 12 propuestas válidas y 8 rechazos; 414 pruebas offline. Sin red, LLM real, MCP ni ledger.

## F4.4C.2 — Control económico offline

[Guía](../docs/experiments/F4_4C_2_QUERY_BUDGET.md). `python3 -m experiments.agent_query_budget --demo` desde raíz, 441 pruebas offline. Cuatro casos simulados en una base temporal independiente; no usa ledger real ni red.

## F4.4C.3A — Integración offline

[Guía](../docs/experiments/F4_4C_3_INTEGRATED_OFFLINE.md). `python3 -m experiments.agent_integrated_offline --demo`, 451 pruebas, 39 escenarios; solo datos y costes ficticios. `--case success` detalle. D bloqueada.

## F4.4C.3B — Revisión de preparación

[Guía](../docs/experiments/F4_4C_3B_READINESS.md). `python3 -m experiments.agent_live_readiness --demo` (offline), `python3 -m experiments.agent_live_readiness --read-only` (solo tres GET de metadatos). 468 pruebas offline. Sin inferencia, reservas ni acceso al ledger; D bloqueada.

## F4.4C.3C — Control persistente offline

[Guía](../docs/experiments/F4_4C_3C_DURABLE_QUERY.md). `python3 -m experiments.agent_durable_query --demo` desde raíz, Linux, 490 pruebas offline y seis escenarios. Usa copia histórica sintética, sin red ni ledger real. D bloqueada.

## F4.4D.1 — Protocolo HTTP integrado offline

[Guía](../docs/experiments/F4_4D_1_WIRE_INTEGRATION.md). `python3 -m experiments.agent_wire_integration --demo` desde raíz, 512 pruebas offline y 18 escenarios. `--case success` muestra solo contabilidad sintética; no hay conexiones reales ni acceso al ledger real. D.2/D.3 bloqueadas.

## F4.4D.2A — Ensayo de preparación productiva

[Guía](../docs/experiments/F4_4D_2A_PRODUCTION_REHEARSAL.md). `python3 -m experiments.agent_production_rehearsal --demo` (offline), `--rehearse` (copia privada del ledger real en solo lectura), `--metadata` (tres GET). 532 pruebas offline y 8/8 comprobaciones. No se migra producción, no se autoriza POST ni gasto.

## F4.4D.2B — Gate productivo

[Guía](../docs/experiments/F4_4D_2B_PRODUCTION_GATE.md). `python3 -m experiments.agent_production_gate --demo` (offline), `--inspect` (solo lectura), `--migrate` (migración local explícita y sin gasto, backup privado, no repetir si falla). 547 pruebas offline y 3/3 escenarios. No comando de inferencia real.

## F4.4D.3 — Primera consulta integrada privada

[Guía](../docs/experiments/F4_4D_3_FIRST_QUERY.md). `python3 -m experiments.agent_first_query --demo` (offline), `--inspect` (ledger solo lectura). `--execute` únicamente con Python del SDK oficial, terminal del responsable y nueva autorización; `--recover` solo conciliación terminal GET. 565/565 offline, 4/4 casos. No repetir ejecución, no LIVE.

## F4.4D.3.1 — Diagnóstico de integración

[Guía](../docs/experiments/F4_4D_3_1_DIAGNOSTICS.md). `python3 -m experiments.agent_query_diagnostics --demo` (offline), `--inspect` (ledger solo lectura), `--metadata` (GET de generación ya conciliada). 577/577 offline. Sin POST, sin reactivar consulta ni habilitar LIVE.

## F4.4D.3.2 — Adaptación de metadatos offline

[Guía](../docs/experiments/F4_4D_3_2_METADATA_ADAPTATION.md). `python3 -m experiments.agent_metadata_adaptation --demo`, `--case observed_shape` o `--case without_residual_consent`. 599/599 offline, 16/16 escenarios. Perfil candidato solo fixture, sin gasto ni cambio del runner real.
