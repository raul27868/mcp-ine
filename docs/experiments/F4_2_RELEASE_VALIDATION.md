# Cierre F4.2 — 2026-12-15

Aceptación explícita del responsable: cierre F4.2 con las limitaciones documentadas y avance F4.3 exclusivamente offline; presupuesto continúa detenido. No autoriza gasto, reanudación, acceso remoto del agente, LIVE ni merge a main.

## Evidencia
- F4.2A: catálogo y Explorer GET validado (132/132); B.1 metadatos de proveedores y precios; B.2 simulación (159/159); B.3 consola (179/179).
- C.1 preparación (193/193); C.2 protocolo offline (235/235); C.3 primera inferencia real (259/259); recuperación contable (272/272), todas las últimas pruebas comunicadas en VPS.
- Una petición real, modelo solicitado qwen/qwen4-35b-a3b, ruta solicitada darkbloom/int4; proveedor retornado Darkbloom, modelo qwen/qwen4-35b-a3b-20261203, finalización stop. Latencia local POST 1028 ms. GET inicial de generación 404; posterior recuperación corroboró el coste y no ejecutó nuevo POST.
- Tokens normalizados entrada 5/salida 1; nativos 28/2; 30 nativos coinciden con Activity. Razonamiento 0, caché nativa 0, BYOK false. Cálculo con tarifas de C.1: 28*0,024/1e6 + 2*0,144/1e6 = 0,00000096 USD = 960 nano-USD, igual a coste comunicado y corroborado a precisión nano-USD. No se observa diferencia adicional en esta petición; no generalizar a otros cargos/rutas.
- Ledger final confirmado por responsable: spent_nano_usd=960, reserved_nano_usd=0, stopped=true. Preservar journal original y recuperación privados e IDs fuera del repositorio.

## Limitaciones aceptadas
No se conservó el texto de la respuesta en la ruta de recuperación; answer_ok=null. El ID de modelo retornado no es idéntico al solicitado: no afirmar alias/versionado equivalente sin verificar. No se acredita variante exacta de ruta. Campos auxiliares ausentes permanecen desconocidos. No existe máximo de facturación plenamente demostrado ni verificación API del saldo global; una única prueba no certifica calidad, tool calling o estabilidad. Error 404 inicial y disponibilidad posterior observados, causa no demostrada. F4.3 deberá proteger contratos y trazabilidad; cualquier inferencia futura requiere autorización y política de presupuesto revisadas. No modificar el ledger durante F4.3 offline.
