# F4.3C — Flujo completo ficticio (0.1.0, offline)

El responsable confirma F4.3B: 347/347 pruebas VPS, demo de tres filtros y tres rechazos, contextos cerrados y ledger 960/0/stopped=true. Autoriza F4.3C sin llamadas reales. Presupuesto permanece bloqueado.

## Entrega
experiments/agent_flow.py ensaya un flujo serial y fijo de laboratorio: una pregunta de población de un territorio ficticio con fecha 2025-01-01. No responde preguntas reales ni implementa un cliente MCP/LLM de producción. Combina los contratos A, el contexto B y el diagnóstico puro de respuestas del explorador, sin usar la consola ni el transporte. Usa las cinco etiquetas de operaciones MCP conocidas, pero las formas de argumentos y proyecciones son contratos del fixture, **no** esquemas oficiales verificados. El adaptador real y su prueba de compatibilidad pertenecen a F4.4. No se llama a OpenRouter, al INE, ni se abre subproceso, clave o ledger. No hay costes ni tokens reales medidos.

Secuencia positiva: propuesta de interpretación -> operación -> tabla -> grupo -> valor -> plan de datos -> comprobación de evidencia -> propuesta de respuesta. Se emite y conserva el scope Python antes de cada respuesta ficticia; se valida etapa, formato y pertenencia antes de avanzar. Las búsquedas y filtros se construyen desde propuestas aceptadas y proyecciones de Python, no desde IDs o tv inventados por LLM. Fixture verifica orden exacto y argumentos esperados. Fecha puntual explícita del fixture se convierte a rango del mismo día, sin nult ni conversión de trimestre; otros periodos y producción multitabla no se implementan aquí.

Diagnóstico: reutiliza diagnose/payload_of únicamente sobre respuestas sintéticas; exige SUCCESS y proyecciones estrictas, comprueba los canales, padres, cobertura y metadatos de la observación. En el fixture valida exactamente tabla, territorio, periodo, Personas, escala 1E0, filtros, fuente ficticia, calidad Definitivo y valor entero no negativo acotado. No es validador estadístico general; no realiza cálculos combinados ni certifica fuentes INE. La respuesta se construye solo en Python desde dicha observación y referencia ficticia; descarta toda prosa del modelo, incluso números inventados. Un error produce abstención sin publicar evidencia ni respuesta. Aclaración y abstención de interpretación no llaman MCP.

Guardas: máximos aprobados 10 LLM, 12 MCP, 90 s (sólo contadores de fixtures y reloj comprobado antes/después de operaciones, no cancelación de I/O ni límites reales de tokens). Límites inferiores se pueden ensayar; no se permiten superiores. Cualquier fallo, truncamiento parcial, timeout, bloqueado, error funcional/de protocolo, canales divergentes o cancelación simulada detiene sin reintento ni ejecución de next_step. finally cierra contexto y fixture MCP en todos los escenarios; no certifica cierre de procesos reales, concurrencia ni memoria. Refinamientos, selección parcial, contexto dinámico, cálculos, comparaciones multitabla en flujo y cancelación real quedan pendientes; esta política conservadora no anticipa F4.4/F4.6.

## Banco de escenarios
32 casos ficticios: 2 contestados (normal y redacción maliciosa descartada), 1 aclaración, 29 abstenciones (incluye abstención explícita). Contrastar referencias inexistentes/ajenas, tool calling erróneo, grupos omitidos, truncamiento y error parcial, BLOCKED, FUNCTIONAL_ERROR, MCP_ERROR, TIMEOUT, COMMUNICATION_ERROR, canales divergentes y respuesta inesperada, FK ausente, evidencia con periodo, unidad, escala, territorio, fuente, filtros, tabla, calidad o valor incorrectos, respuesta con evidencia ajena, interrupción y límites. Las 29 abstenciones son esperadas por diseño de casos negativos, no tasa de acierto en consultas reales ni calidad LLM.

## Validación reproducible
```bash
python3 -m unittest discover -s tests -q
python3 -m experiments.agent_flow --version
python3 -m experiments.agent_flow --demo
python3 -m experiments.agent_flow --case success
python3 -m backend.security.cli status
```
370/370 offline ejecutadas (347 anteriores + 23 nuevas). Demo 32/32 coincidentes, 2 respuestas sintéticas válidas, 1 aclaración, 29 abstenciones, todos los contextos/fixtures cerrados, real_llm_calls=0, real_mcp_calls=0, network_calls=0, ledger_used=false. Caso positivo: 6 llamadas LLM ficticias, 5 MCP ficticias, respuesta 1234 Personas, filtros y referencia ficticios. El coste real del ensayo es no aplicable (null); ledger real debe permanecer en 960/0/stopped=true. No confundir la prueba con capacidad o calidad de un modelo concreto.

Pendiente validación VPS y aceptación C/cierre F4.3. Antes de F4.4 deben diseñarse/verificarse el adaptador real, política de evidencia, periodos/nult, seguridad, tratamiento de variantes de modelo/ruta y autorización de cualquier eventual llamada de pago. No se inicia F4.4 ni se desbloquea el ledger.

Actualización: el responsable confirma 370/370 VPS y 32/32 casos, con ledger intacto, y solicita cerrar F4.3 y preparar F4.4. [Cierre](F4_3_RELEASE_VALIDATION.md) y [plan F4.4](F4_4_IMPLEMENTATION_PLAN.md). La validación pendiente anterior queda satisfecha; las limitaciones técnicas se mantienen.
