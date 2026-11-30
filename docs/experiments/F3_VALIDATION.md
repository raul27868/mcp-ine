# F3.9.1 — Comprobaciones de la consolidación documental

Estado: **F3.9.1 completada y validada por el responsable el 2026-11-30**, con aceptación humana final expresa. Este registro no valida un despliegue ni completa F3.

## Ejecución reproducible

Desde la raíz, con los originales privados disponibles en `exportaciones/`, sin dependencias adicionales:

```bash
python3 docs/experiments/analyze_evidence.py ./exportaciones > /tmp/f3-analysis.json
python3 docs/experiments/check_documentation.py ./exportaciones
git diff --check
git diff --stat
git status --short --branch
git ls-files exportaciones TEMP '*.json'
git check-ignore exportaciones/ine-20261130-144434.json TEMP/info.txt
```

El [analizador](analyze_evidence.py) genera derivados privados en stdout. El [comprobador documental](check_documentation.py) vuelve a analizar los originales y contrasta tablas, peticiones y referencias; falla si el corpus documental ya no coincide. Ninguno invoca MCP, API INE, SSH o servicios web. Los patrones de lectura se limitan a exportaciones del explorador, no a otros JSON de la carpeta. La salida derivada no se incorpora a Git.

No había un comprobador documental previo: el workflow existente publica solo frontend y no constituye validación de esta documentación. Los dos scripts nuevos son utilidades de análisis/revisión offline, no cambios del código funcional del explorador o backend.

## Resultados ejecutados

| Comprobación | Resultado |
|---|---|
| Análisis completo de exportaciones | 17 ficheros, 3 sesiones, prefijos/metadatos compatibles; hashes y tamaños contrastados con el manifiesto |
| Deduplicación de operaciones | 321 registros acumulados → 67 únicos; 152 llamadas acumuladas → 32 únicas |
| Canales de resultado | Dos canales deserializados equivalentes en las 32 llamadas; comprobación adicional rechaza un caso ficticio divergente |
| Estados y errores | 32 status=ok e isError=false; 11 errores funcionales internos; sin error MCP o comunicación registrado en las llamadas de esta muestra |
| EXP-002 | 1 serie, 13 observaciones, fechas descendentes sin duplicar; valores de la tabla documental contrastados |
| EXP-003/004 | Tres sumas por sexo verificadas aritméticamente contra sus totales, diferencia cero |
| EXP-007 ratificado | A op3, B op5, C op7/9/11, D op13, E op15, F op17, G op19, H op21 de S3; herramientas, contexto y bloqueos coinciden con las correspondencias aportadas. Ocho pruebas diseñadas, diez ejecuciones, C tres veces |
| EXP-008 | Cinco llamadas, suma 22,203046 s; tasa literal 9.11, población 7113886; un catálogo truncado |
| Peticiones reproducibles | 32 comandos contrastados por herramienta y argumentos exactos con los originales |
| Hallazgos y requisitos | 36 IDs oficiales únicos, adoptados por el responsable; trazabilidad de referencias a 22 requisitos R, una recomendación REC y dos optimizaciones conservada. H-001–H-048 no requieren reconstrucción ni conciliación; R-10 reforzado sin cambiar IDs |
| Enlaces y formato | Enlaces internos de los documentos revisados resueltos; bloques Markdown cerrados; no se verifican enlaces remotos ni su contenido actual |
| Exclusión Git | 17 JSON y dos notas locales ignorados; `git ls-files exportaciones TEMP '*.json'` no devuelve originales ni notas |
| Diff | `git diff --check` sin incidencias; `git diff --stat` revisado, complementado con listado de documentos nuevos no rastreados |
| Integridad local | Hash del explorador y tests igual al inicio; frontend y modelo de seguridad sin cambios en diff. Notas privadas y originales conservan sus hashes |

No se reejecutó la suite funcional del explorador: esta fase no cambia su implementación. Las 26 pruebas de F3.5 se citan como resultado histórico, no como ejecución nueva. Durante la preparación y ratificación no hubo instalación de dependencias, commits, push, merge, acceso al VPS, cambios de SSH/firewall/servicios ni integración OpenRouter. Para el cierre, el responsable ha autorizado el commit y push descritos a continuación.

En la ratificación se volvieron a ejecutar `analyze_evidence.py ./exportaciones` y `check_documentation.py ./exportaciones`, ambos correctamente: 17 exportaciones, 32 llamadas únicas, métricas sin cambios y 56 enlaces internos comprobados en 13 documentos. Se contrastaron además los prerrequisitos y resultados de A–H directamente con S3, los hashes de todos los JSON y scripts respecto al inicio de estos ajustes, las exclusiones Git y el ancla interna de aceptación. `git diff --check` pasó y `git diff --stat` se revisó junto al listado de documentos no rastreados, que no aparecen en ese resumen. Las utilidades de análisis y comprobación tampoco se modificaron.

## Decisiones ratificadas y cuestiones aplazadas

- Catálogo oficial: el responsable adopta F3F-001–F3F-036 y no exige reconstruir H-001–H-048. Se conserva trazabilidad a experimentos, evidencias y requisitos, sin correspondencias históricas inventadas.
- EXP-007: correspondencias A–H ratificadas y contrastadas con las ejecuciones originales; no hay discrepancias entre lo comunicado y los JSON. Ocho pruebas diseñadas, diez ejecuciones reales; C se ejecutó tres veces. Siete de ocho comportamientos esperados según las instrucciones coinciden; D es la discrepancia de comportamiento ya documentada.
- Las instrucciones declaran paso 1 obligatorio, pero S3/op13 admite paso 2 sin él. Registrar diferencia acotada; no inferir vulnerabilidad general.
- EXP-002: el contador literal total_observations no equivale a observaciones temporales. No modificar el original para resolver la diferencia.
- EXP-008: se conserva `Unidad.Nombre=Tasas`, factor `1E0` y `Valor=9.11`. El responsable ratifica que este indicador EPA expresa porcentaje de población parada respecto a activa; puede presentarse como **9,11 %**, distinguiendo interpretación estadística y literal recuperado. R-10 exige metadatos y definición para determinar la base de cada indicador; no convierte automáticamente toda unidad Tasas a porcentaje. Persisten periodos ECP/EPA distintos y cobertura parcial EPA.
- Persistencia y navegación: el responsable comunica validación manual de persistencia MCP en tmux y conservación del identificador tras desconectar/reconectar SSH; problemas con Ctrl+B seguido de d y alternativa funcional `tmux detach-client -s ine`; recuperación `tmux attach -t ine`; desplazamiento `tmux copy-mode -t ine`; historial visual `tmux capture-pane`; flechas mal interpretadas y secuencias `^[[A` en v0.1.0; descarga funcional con `ine-download`. Son comunicaciones manuales, no resultados deducidos de los JSON ni pruebas repetidas ahora. Las mejoras del explorador permanecen pendientes en F3.9.2.
- El responsable aplaza a **F4** las pruebas sistemáticas de consumo de memoria, concurrencia, ciclo de vida y cierre de procesos: **limitación aceptada del alcance F3.9.1**. No se ejecutan nuevas pruebas en el VPS ni se inicia F4 por esta decisión; la persistencia manual no sustituye las pruebas sistemáticas.
- Siguen sin constar versión no vacía del servidor, versión Python dentro de los JSON o prueba del checkout limpio. Las instantáneas abiertas no prueban cierre/PID; no confundir comunicación manual con evidencia automáticamente medida.

## Entrega y aceptación

Documentos nuevos: [informe](F3_MCP_EVALUATION.md), [hallazgos](F3_FINDINGS.md), [requisitos futuros](F3_BACKEND_REQUIREMENTS.md), [inventario](F3_EVIDENCE_MANIFEST.md), [peticiones](F3_MCP_REQUESTS.md), [backlog](F3_EXPLORER_BACKLOG.md) y este registro; acompañados de las dos utilidades offline.

Documentación general actualizada: README, CHANGELOG, PLAN, ARCHITECTURE, DECISIONS y guía del explorador; `.gitignore` protege originales y notas. Se conservaron e integraron las modificaciones documentales presentes al comenzar, sin descartar notas del usuario. Los originales y notas privadas se excluyen del commit; solo se incorporan los documentos de esta fase, las dos utilidades offline y las reglas de exclusión correspondientes.

El responsable acepta expresamente la entrega y los [criterios de F3.9.1](F3_MCP_EVALUATION.md#criterios-de-aceptación-humana-de-f391) el 2026-11-30. **F3.9.1 queda completada y validada**, incluidas las decisiones ratificadas y las limitaciones aceptadas. Se autoriza el commit `docs: complete F3.9.1 MCP experimental evaluation` y el push exclusivamente a `origin/f3-mcp-explorer`.

La autorización no incluye merge a main, cambios o acceso al VPS ni inicio de F3.9.2. F3 permanece abierta, F3.9.2 y F3.9.3 pendientes, F4 no iniciada. Las pruebas sistemáticas de memoria, concurrencia, ciclo de vida y cierre siguen aplazadas a F4. El identificador de commit y el resultado efectivo del push se comunicarán en la entrega de cierre; este registro recoge la aceptación y autorización humanas, no anticipa el resultado de Git.
