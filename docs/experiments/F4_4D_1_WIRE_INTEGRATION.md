# F4.4D.1 — Protocolo HTTP integrado offline (0.1.0, 2026-12-16)

C.3C cerrada por el responsable: 490/490 VPS, 6/6 escenarios y ledger real 960/0/detenido, según confirmación de resultados esperados. Autoriza iniciar D.1 sin inferencia ni reactivar presupuesto.

## Implementación y alcance

- `backend/llm/agent_transport.py` implementa framing HTTP para Chat Completions y GET de generación con fábrica de conexión inyectada, host y rutas fijos, sin redirecciones, tamaño y tipo de respuesta acotados, JSON estricto (claves duplicadas y no finitos rechazados), importes exactos, deadline de consulta y límite de 15 s por intercambio en Linux main-thread. No se conecta ninguna fábrica HTTPS real ni lector de credenciales a esta fase.
- Se ensaya la pregunta fija de población de Madrid de F4.4B, con los mismos formatos de argumentos y payloads sintéticos, seis propuestas structured y cinco herramientas simuladas. El candidato (etiquetas qwen/qwen4-35b-a3b, qwen/qwen4-35b-a3b-20261203, darkbloom/int4, Darkbloom) se fija en la copia ficticia; nunca se envía al proveedor.
- Se usa structured exclusivamente: parallel_tool_calls no fue declarado por ruta/catálogo. Solicitud no streaming, reasoning deshabilitado, ruta única sin fallback, require_parameters, 1500 tokens salida y max_price prompt/completion 0.03/0.20 USD/M como topes provisionales de tarifa, no aceptación de compatibilidad real ni máximo de factura. No se convierten campos de tarifa desconocidos en cero. Quote ficticia con componente adicional de laboratorio, presupuesto acumulado de 0.01 USD solo sintético; 16000 tokens por entrada es una hipótesis de reserva, no un límite preventivo probado. No presentar el coste simulado (360000 nano-USD) como estimación de producción.
- Bytes finales, incluido max_price, se hashean y reservan; el ámbito exclusivo vuelve a verificar hash, estado, caducidad y frescura de quote, confirma el marcador en SQLite antes del callback y mantiene lock de proceso y transacción de revalidación durante el intento. Nunca reintenta POST. GET solo por ID de la propia generación, máximo tres intentos ante 404, sin reintentar otros errores, y sin ampliar el deadline. La demo simula las pausas sin esperar.
- Ancla del importe exacto e ID antes de validación semántica. La política fija exige que las selecciones coincidan con las propuestas de referencia de F4.4B (ignora únicamente razón/explicación); una propuesta válida pero para otra consulta se rechaza. Solo tras corroborar el cargo y conciliar identidad, uso y validación se libera la etapa a MCP. Respuestas sin ancla, discrepancia de coste o BYOK retienen reserva y paran. Una respuesta semántica incorrecta puede tener un cargo corroborado y liquidado, sin liberar propuesta. Recuperación tardía terminal, sin reanudar. No se journaliza texto bruto, pregunta ni credencial.
- C.2 0.1.3 permite elegir identidad fija en su copia sintética y C.3C 0.1.1 añade pin de ruta y gate de despacho de bytes; no cambia el esquema de producción, no hay ruta CLI hacia el ledger real. Sigue cerrado el stop global sintético y el real no se toca. Las pruebas C.3C siguen pasando.

## Validación reproducible

```bash
python3 -m unittest discover -s tests -q
python3 -m experiments.agent_wire_integration --demo
python3 -m backend.security.cli status
```

512/512 offline (22 nuevas); 18/18 escenarios, dos éxitos (normal y GET 404 transitorio) y 16 abstenciones esperadas. En éxito: 6 POST ficticios, 6 GET ficticios, 5 MCP ficticios, 6 liquidaciones, 360000 nano-USD de consulta + 960 históricos sintéticos, reserva 0; todos los hashes/verificaciones de cierre correctos. No se imprime el supuesto valor de Madrid ni URL ficticia como evidencia real.

Fallos: timeout POST, redirección, HTTP 429, JSON inválido, GET 404 persistente, HTTP 500 GET, cargo discrepante, modelo/proveedor incorrecto, esquema rechazado, metadato de tarifas extra desconocido, exceso de coste, BYOK, referencia ajena, selección válida incompatible con consulta fija y preflight denegado (0 intentos). Los cargos inciertos conservan reserva; el 404 persistente puede recuperarse fuera del flujo y seguir detenido. Pruebas independientes de bytes, marcador durable, tiempo, pin, tamaño, JSON y ausencia de sockets.

Esperar matched=scenarios=18, mismatches=[], network_calls=0, real_llm_calls=0, real_mcp_calls=0, real_ledger_used=false, spending_authorized=false, live_ready=false; estado real 960/0/stopped=true. Pendiente VPS y aceptación.

## Antes de D.2/D.3

El transporte HTTP se ha ensayado sobre una conexión falsa, no sobre TLS/proveedor reales. El gate persistente se ha integrado únicamente con la copia sintética; no se ha migrado la base real ni se ha conectado este driver al MCP oficial. Debe revisarse y ensayarse la integración productiva del permiso acotado y del stop con todos los procesos, la recuperación privada sin reanudación, comprobación fresca de tarifas/saldo/workspace, límite preventivo de entrada, exactitud de ruta, compatibilidad del esquema y riesgos residuales. D.2 requiere nueva autorización específica antes de cualquier migración o inferencia; D.3 requiere además permiso de ejecución explícito. No abrir LIVE.

## Cierre por el responsable — 2026-12-16

512/512 VPS, 18/18 escenarios contrastados, 2 respuestas y 16 abstenciones esperadas, cero discrepancias y ledger 960/0/detenido. D.1 aceptada; D.2A [ensayo sobre copia real y metadatos GET](F4_4D_2A_PRODUCTION_REHEARSAL.md) autorizada sin gasto ni migración real.
