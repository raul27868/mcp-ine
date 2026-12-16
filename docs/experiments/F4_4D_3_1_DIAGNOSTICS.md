# F4.4D.3.1 — Diagnóstico y ajuste de la integración (0.1.0)

## Evidencia D.3 comunicada por el responsable

Una inferencia real de interpret, cero tools/call, schema pins correctos, contexto/sesión cerrados, abstain/wire_lookup_failed, reserva 1.500.000 nano-USD retenida y scope closed. Recuperación terminal posterior GET sin POST: settled_stopped, 33.792 nano-USD reales de D.3, total acumulado 34.752, reserva 0, global stop=true. Activity muestra Qwen4 35B A3B, Darkbloom, 628 tokens de entrada, 130 de salida, coste redondeado 0,0000338 USD. Tarifa histórica 0,024/0,144 USD por millón: 628*24+130*144=33792 nano-USD. Es una igualdad aritmética para esta llamada, no prueba de ausencia de cargos extra, tope preventivo o ruta exacta.

La recuperación marcó identity_mismatch, invalid_proposal_or_usage, prompt_usage_unverified y cuatro contadores extra desconocidos o no cero. La respuesta POST original no se conservó; el journal solo conserva el indicador combinado de identidad, el combinado semántica/uso y los tokens reportados. No reconstruir ni inventar el texto o los labels exactos originales. La causa exacta de rechazo semántico tampoco se puede recuperar si no se retuvo. D.3 continúa abierta.

## Diagnóstico sin coste de inferencia

`agent_query_diagnostics --inspect` abre el ledger solo mode=ro/query_only, exige scope cerrado, único interpret settled_stopped, 1 marcador, reserva cero y consistencia de histórico/coste. Comprueba huella y ausencia de sidecars antes/después. No imprime IDs, credenciales, nonce, textos o respuestas completas. `--metadata` consulta únicamente GET de generación mediante el ID anclado, no configurable; hasta tres intentos GET en 404, sin POST, sin reactivar scope ni modificar ledger. Proyecta modelo/proveedor, cost match, BYOK, finish reason permitido, tokens de completion/generation/native y estados absent/null/zero/positive/invalid. Compara tres escenarios de coste token-only a tarifas históricas, no trata coincidencia como prueba de ausencia de extras. No confirma el endpoint exacto.

Referencias oficiales consultadas: https://openrouter.ai/docs/api/api-reference/generations/get-generation (metadatos GET de la generación) y https://learn.openrouter.ai/courses/first-request/read-the-response (respuesta de chat con campos de identidad y uso). Los valores reales se cotejarán con evidencia del VPS, no se presupone que una documentación transforme null en cero.

Ajuste de instrumentación de D.1/D.3: el registro de etapa conserva en futuras pruebas la proyección segura de modelo/proveedor y uso de completion, el indicador de forma de uso, código de validación de propuesta previo al lookup y número de GET/HTTP status si falla. No conserva contenido, generación ID ni clave en esa traza; ningún criterio de validación, autorización, ruta, conciliación, tarifa ni cuota se relaja. No se toca el journal histórico ni se reejecuta una inferencia. Los cambios sustantivos de aceptación quedan pendientes de revisar el diagnóstico real.

## Prueba VPS
Como mcp-ine, desde raíz:
```bash
python3 -m unittest discover -s tests -q
python3 -m experiments.agent_query_diagnostics --demo
python3 -m experiments.agent_query_diagnostics --inspect
python3 -m experiments.agent_query_diagnostics --metadata
python3 -m backend.security.cli status
```
Esperado 577/577 offline; demo exclusivamente sintética con costes/contadores ilustrativos, no una copia de la respuesta real; inspect y metadata diagnostic_ready, ledger_unchanged=true, post_attempts=0, policy_relaxed=false, spent_nano_usd=34752, reserved_nano_usd=0, stopped=true. Si falla GET, aportar inspect y diagnóstico de error; no repetir POST. Compartir únicamente salida proyectada; no copiar la clave, DB o snapshot completo a Git. No usar --execute.

577/577 offline ejecutadas (12 nuevas), incluyendo fixture de metadatos mixtos, comprobación de coste, GET anclado y salida redactada, rechazo de scope fresh, preservación de diagnóstico semántico cuando lookup 404. No se ha leído ledger real ni llamado a OpenRouter desde el asistente. Pendiente recopilar evidencia real y decidir corrección, validación y autorización separadas para cualquier nuevo intento privado. LIVE bloqueado.
