# F4.2C.1 — Preparación de la primera inferencia real (diagnóstico 0.1.0)

Autorizado el 2026-12-15 el avance a F4.2C después de validar F4.2B.3 (179/179 pruebas VPS, 4/4 intentos con estados esperados; evidencia privada contrastada). La fase C queda dividida en C.1 (evidencia y diseño de límites, este cambio), C.2 (transporte de una sola llamada y conciliación probados sin red, previa aceptación de C.1) y C.3 (primera ejecución real privada, autorización explícita de importe y condiciones, seguida de contraste con Activity). No se autoriza consumo en este cambio. No se toca el cliente GET ni el ledger de producción.

## Candidato y propuesta (no autorización)

Se elige provisoriamente el modelo qwen/qwen4-35b-a3b y la ruta darkbloom/int4: fue la ruta de menor coste de tokens observada para el modelo en la evidencia B.1 del responsable. No se afirma calidad superior ni acceso efectivo. Una única pregunta fija, pública e inocua: “Responde solo: OK”. Sin MCP, herramientas, ficheros, imágenes, web ni sesión conversacional; salida máxima propuesta de 64 tokens, razonamiento desactivado donde se soporte. Contabilizar entrada contra el máximo de proyecto 16000 tokens, hasta demostrar un límite conservador para la pregunta fija. No se usa un conteo de caracteres como prueba de tokens.

Propuesta de techo local para una única llamada: 0,01 USD (por autorizar, no constituye garantía de facturación). Filtro de precio por millón 0,03 USD entrada/0,20 USD salida, por petición e imagen 0 USD. Escenario de techo SOLO de tokens: 16000 * 0,03 / 1e6 + 64 * 0,20 / 1e6 = 0,0004928 USD. No es un coste máximo completo. Las tarifas deben comprobarse de nuevo antes de despachar; si cambian, no enviar. No inferir cargos cero de null, ausencia o inválidos. Resolver y documentar todos los componentes aplicables (incluidos cache, razonamiento, request y extras, y efectos de presets/guardrails/workspace/BYOK) antes de aceptar un máximo completo. No se suman precios con unidades desconocidas.

Las opciones de ruta propuestas usan only/order con el slug específico, allow_fallbacks=false y require_parameters=true; según documentación, un slug puede hacer match con descendientes regionales/especializados. Diagnóstico comprueba coincidencia exacta y ausencia de otros prefijos en el catálogo íntegro observado, no garantiza el despacho futuro. max_price filtra tarifas, no garantiza coste total. La respuesta debe mostrar modelo y proveedor esperado; si el nivel de granularidad no permite comprobar la ruta exacta, marcar como no verificada en vez de inventar certeza. Un exceso confirmado se contabiliza y para el ledger.

## Diagnóstico sin pago

`experiments.openrouter_first_probe` usa solo GET /key y /models/:author/:slug/endpoints con clave de inferencia; la identidad del modelo se valida y los campos de salida se proyectan, sin datos de cuenta sensibles (p. ej. etiqueta o ID de usuario) ni respuesta bruta. Distingue precio ausente/null/inválido/conocido, comprueba tope y caducidad de clave, flags no administrativos y no renovación, ruta y filtros propuestos. No lee ni escribe el ledger ni manda POST. Siempre devuelve bloqueo explícito de despacho y saldo global desconocido, aunque todas las comprobaciones parciales dieran true. Exit 0 significa que se generó el diagnóstico, no que la llamada esté autorizada.

Desde la raíz, como mcp-ine:

```bash
python3 -m unittest discover -s tests -q
python3 -m experiments.openrouter_first_probe --version
umask 077
python3 -m experiments.openrouter_first_probe | tee /opt/mcp-ine/private/f4-2c1-readiness.json
```

El fichero no contiene la clave; conserva metadatos de crédito de clave, por tanto privado. Revisarlo antes de compartir. Comprobar también `python3 -m backend.security.cli status` (ledger real; no reserva, puede inicializar esquema si no existe). Nunca ejecutar stop para este diagnóstico.

## Evidencia de saldo de cuenta: decisión pendiente del responsable

La API /credits requiere clave de gestión; queda prohibido guardar una clave de gestión en el VPS o solicitarla por chat. /key informa de límite restante de la clave, no demuestra crédito global. Para una primera llamada manual se propone consultar el panel oficial https://openrouter.ai/settings/credits, verificar el saldo disponible y consignar localmente una cota conservadora y hora de observación (se propone al menos 0,10 USD, con margen respecto del techo local de 0,01 USD). Confirmar que no hay BYOK ni recarga automática habilitados para el experimento. Si se adopta esta evidencia manual, debe distinguirse de verificación API; se requiere aceptación explícita de su limitación, evidencia fresca, clave dedicada, sin uso concurrente, y autorización puntual antes de despacho. No se reutiliza el valor histórico de B.1. Una alternativa más fuerte requiere diseñar obtención de evidencia de /credits desde un equipo de administración separado, con credencial de gestión nunca en el VPS; no se ha implementado. La prueba sigue bloqueada mientras la decisión y evidencia no estén completas.

## Contrato de conciliación previsto para C.2/C.3

Formato no streaming: leer usage.cost explícito, tokens de entrada/salida y generación ID; cotejar el coste con generation.total_cost y actividad de la clave, y confirmar que no es BYOK. La ausencia de uso/coste, fallo de transporte o inconsistencia se trata como cargo incierto: conservar reserva y parada; no reintentar automáticamente ni estimar pago a cero. La respuesta podría contradecir límites de tokens/ruta: reconciliar el cargo explícitamente comprobado y detener ante exceso o identidad incoherente. El GET de generación y el parser/transport POST no forman parte de C.1; se implementarán y probarán con mocks en C.2. Se debe serializar despacho y parada y limitar a un intento autorizado; no se afirma atomicidad entre SQLite y red.

Documentación verificada el 2026-12-15: https://openrouter.ai/docs/api/api-reference/credits/get-credits, https://openrouter.ai/docs/api/api-reference/api-keys/get-current-key, https://openrouter.ai/docs/guides/routing/provider-selection, https://openrouter.ai/docs/guides/best-practices/reasoning-tokens, https://openrouter.ai/docs/api/api-reference/endpoints/list-endpoints, https://openrouter.ai/docs/api/api-reference/generations/get-generation. Los límites de una clave no son una garantía absoluta de facturación: https://learn.openrouter.ai/courses/first-request/create-an-api-key.

Validación: 179/179 pruebas anteriores y 193/193 tras 14 nuevas offline; sin inferencia ni nuevas conexiones del agente al VPS. Pendiente diagnóstico real GET, saldo global, aceptación y desarrollo C.2/C.3.
