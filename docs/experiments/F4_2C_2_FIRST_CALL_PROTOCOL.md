# F4.2C.2 — Protocolo de primera llamada (0.1.0, offline)

El responsable confirmó 193 pruebas VPS y comunicó saldo global de 5 USD y recarga automática desactivada mediante captura. La evidencia C.1 para el modelo y ruta elegidos contenía 10/11 comprobaciones positivas; las tarifas request/image no estaban publicadas explícitamente. La captura BYOK muestra el modo BYOK-only apagado y los proveedores visibles sin configurar; no prueba toda la cuenta. Tras explicar el control de tarifas adicionales, el responsable autoriza avanzar con C.2 el 2026-12-15. Esta aceptación de avance no es una autorización de consumo real ni prueba de un máximo total. Se mantiene la reserva local propuesta de 0,01 USD como envolvente experimental (no máximo de facturación garantizado).

## Entrega
- Primera petición fija de texto, modelo y ruta de C.1, máximo 64 tokens, sin streaming ni herramientas, sin fallback, filtros de precio y razonamiento solicitado desactivado.
- Protocolo HTTP con conexión inyectada y endpoints fijos; en esta entrega solo se conecta a fixtures de memoria, sin constructor HTTPS real, secretos ni acceso al ledger VPS. Valida tamaño, tipo, codificación, JSON no ambiguo e identificador de generación. No sigue redirects ni reintenta POST.
- Comprobación pura de preparación: reusa el diagnóstico C.1, exige tasas y conjunto de campos observados sin cambios, clave sin uso, no administrativa, sin renovación, saldo de clave suficiente. La evidencia humana de saldo de cuenta >= 0,10 USD debe tener <= 60 s de antigüedad y confirmar ausencia BYOK, autorrecarga, extras predeterminados y concurrencia. No equivale a verificación API; la aceptación de riesgo debe ser explícita en C.3. Los campos ausentes siguen siendo desconocidos y el filtro max_price no constituye un máximo de facturación.
- Reserva SQLite antes de intentar POST. Single-use impide otro intento si el ledger ya contiene cualquier llamada (incluida una conciliada). Un guard serializa la llamada con la parada mediante transacción; la reserva ya es durable. Una parada no interrumpe una petición en curso; si el bloqueo supera el timeout SQLite de 5 s, stop puede fallar y debe repetirse. En C.3 se debe ajustar/revisar esta interacción antes de conectar la red. No se garantiza atomicidad entre la base y el proveedor.
- Contrasta usage.cost con generation.total_cost y mismo ID y exige is_byok=false. Redondeo hacia arriba a nano-USD. Coste corroborado se contabiliza aun con respuesta/modelo/proveedor/tokens discrepantes y se detiene. Coste desconocido, discrepancia de cargos, BYOK, error de transporte o generación no disponible: conserva reserva y activa parada, sin repetición automática. Si proceso muere, la reserva pendiente evita una nueva llamada. Los tokens nativos y normalizados se comprueban; métricas auxiliares ausentes se mantienen null. La granularidad del proveedor de la respuesta no acredita la variante exacta de ruta.
- Salida proyectada sin texto de respuesta ni credenciales; respuesta OK comprobada como booleano. El GET de generación se intenta una vez; si no está disponible, se detiene para intervención manual. No se ha medido latencia real.

Referencias oficiales verificadas: https://openrouter.ai/docs/api/api-reference/chat/send-chat-completion-request ; https://openrouter.ai/docs/api/api-reference/generations/get-generation ; https://learn.openrouter.ai/courses/first-request/read-the-response . Se conservan las limitaciones C.1.

## Validación reproducible
Desde la raíz, como mcp-ine:
```bash
python3 -m unittest discover -s tests -q
python3 -m experiments.openrouter_first_call --version
python3 -m experiments.openrouter_first_call --simulate
python3 -m backend.security.cli status
```
Esperado: 235 pruebas OK (193 anteriores + 42 nuevas); versión 0.1.0; modo offline-fixture, inference_enabled=false, status=settled, post_attempts=1 ficticio, actual_nano_usd=1000 ficticios, ledger temporal spent=1000 / reserved=0 / stopped=false. El ledger real debe permanecer sin cambios; status puede inicializar esquema si no existe. No se necesita conectar a OpenRouter para la simulación. No hay opción real ni --live. El resultado es sintético y no demuestra tarifas ni comportamiento de proveedor. Se han ejecutado 235/235 y la simulación en el entorno de desarrollo; pendiente validación del responsable en VPS.

## Puerta de C.3 (pendiente)
Validación C.2 y autorización específica de una única llamada por 0,01 USD de reserva local con riesgo residual expresamente aceptado. Confirmación fresca del saldo de cuenta, sin BYOK en todo el workspace, sin recarga automática, sin defaults/presets o plugins de pago, sin uso concurrente; GET frescos de clave y rutas inmediatamente antes de envío. Conectar un transporte TLS verificado, con límites de tiempo/tamaño, sin proxies ni redirects, y ledger privado persistente; endurecer parada/timeout y evidencia al instante de despacho. Mantener el límite de clave 2 USD sin renovación y no cambiar las guardas generales de coste máximo. Si cualquier condición cambia, bloquear. Verificar Activity y coste/latencia observados; si hay incertidumbre, no repetir ni limpiar la reserva sin evidencia. C.2 no autoriza esto.
