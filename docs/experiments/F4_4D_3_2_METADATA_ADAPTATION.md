# F4.4D.3.2 — Adaptación de controles a metadatos reales (0.1.0)

## Cierre D.3.1 aceptado
577/577 pruebas VPS, diagnóstico local y GET con ledger intacto: 34.752 nano-USD acumulados, 0 reservados, stop=true. D.3 interpret liquidado por 33.792 nano-USD. Completion: 628/130; GET normalizados: 220/130; GET nativos: 628/130. Modelo GET qwen/qwen4-35b-a3b-20261203, proveedor Darkbloom, finish_reason stop, is_byok=false, coste exacto concordante, cache nativa 0, razonamiento 0; cuatro métricas de modalidades no solicitadas nulas, imágenes de salida nula, cache write ausente. El POST no se guardó completo y no se conoce su identidad exacta ni el motivo final de rechazo semántico. D.3.1 cerrada por responsable; D.3 aún abierta.

## Política propuesta, SOLO en ensayo offline
- Completion: el adaptador y el ancla contable admiten únicamente el slug solicitado qwen/qwen4-35b-a3b o el canónico histórico qwen/qwen4-35b-a3b-20261203, y proveedor exactamente Darkbloom. GET debe declarar el canónico y Darkbloom. No wildcard, prefijo ni caso insensible, sin fallback. La coincidencia no verifica la variante exacta de ruta. Adaptación explícita de RouteSpec; la ruta histórica y runner real permanecen estrictos.
- Contadores: ambos dominios GET (normalizado y nativo) deben estar presentes como enteros positivos, igual que completion. El contador de completion debe coincidir con uno de ellos, y se contabiliza el máximo de los tres para límites de etapa y acumulados. Si falta un dominio, ninguno concuerda, hay valor inválido o exceso: detener. No se afirma límite preventivo real de entrada antes de POST.
- Perfil acotado texto-only sin cache ni razonamiento: la forma de bytes HTTP finales, modelo, ruta/only, ausencia de plugins/herramientas y mensajes de texto se comprueban antes de liberar callback; hash previamente validado por el gate durable. El GET debe tener stop, sin BYOK y coste exacto igual al completion, más igualdad aritmética con tokens nativos a tarifas observadas (24/144 nano-USD por token); cache leída, razonamiento y media salida deben ser ceros explícitos. Diferencias, cache positiva, cargos no explicados o métricas positivas/invalidas bloquean. No generalizar a otros perfiles.
- Los cinco contadores de modalidades no solicitadas (num_search_results, num_fetches, num_media_prompt, num_input_audio_prompt, native_tokens_completion_images) pueden ser cero explícito; null explícito solo se admite como ADVERTENCIA de uso no verificado si la solicitud tiene forma texto-only comprobada, coste nativo coincide, los demás controles se cumplen y hay aceptación separada del riesgo residual. Ausente bloquea en esos cinco. Cache write ausente/null, observada sin declarar, sigue como advertencia únicamente bajo esas mismas condiciones y cache leída cero, no prueba ausencia de escritura. Sin consentimiento, ambas excepciones bloquean; se conserva el estado desconocido en advertencias persistentes del journal; no se transforma en 0. Un contador positivo o inválido siempre bloquea. Coincidencia de coste no demuestra ausencia de extras ni límite de factura.
- Propuesta semántica: mismos contratos y política de consulta fija, sin flexibilización del contenido. Una respuesta equivocada se concilia si procede pero no libera MCP. La nueva traza D.3.1 registra el código de rechazo anterior al lookup.
- GET 404: en el ensayo adaptado, máximo cuatro GET con pausas 2,4,8 s sujetas al deadline; no reintentar otros errores, no POST repetido. No ampliar plazo ni resucitar un scope. Si falla, reserva retenida y recuperación terminal por diseño; el nuevo perfil aún no está conectado a producción.
- Misma cuota 0,01 USD y reserva operativa 0,0015 USD por etapa, 16000/1500 tokens por etapa y 60000/9000 acumulados, seis propuestas, cinco herramientas MCP como máximo. Fakes de todas las respuestas; cada etapa exitosa simulada usa 628/130 y 33.792 nano-USD, no predicción del coste real. Evidencia y cotización reales se exigirán de nuevo si se autoriza otra fase.

## Validación VPS
Desde raíz del repositorio como mcp-ine:
```bash
python3 -m unittest discover -s tests -q
python3 -m experiments.agent_metadata_adaptation --demo
python3 -m backend.security.cli status
```
Esperado 599/599, 16/16 escenarios. Tres éxitos ficticios (observed_shape, normalized_completion, delayed_lookup) con 6 POST/5 MCP simulados. 13 abstenciones antes de primer tools/call. Cuatro GET máximo ante 404, sin reintentar POST; sin consentimiento no continúa. Contabilidad fixture exitosa: 3768/780 tokens, 202752 nano-USD gasto ficticio de consulta, warnings persistentes. real_policy_enabled=false, real_ledger_used=false, network_calls=0. Ledger real 34752/0/stopped=true, no alterado.

Detalle opcional:
```bash
python3 -m experiments.agent_metadata_adaptation --case observed_shape
python3 -m experiments.agent_metadata_adaptation --case without_residual_consent
```

599/599 offline ejecutadas, 22 nuevas, 16/16 escenarios. No se aplica nueva política al ejecutor D.3 ni se migra o restaura ledger productivo. Nueva prueba requiere diseño de un permiso separado que preserve el scope cerrado anterior y su consumo, metadatos frescos, aprobación del residual específico de nullable, y autorización explícita nueva. No se autoriza D.3.3 ni LIVE por este cambio. No ejecutar --execute del runner anterior.
