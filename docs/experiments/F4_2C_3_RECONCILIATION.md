# F4.2C.3 — Recuperación contable (0.1.0)

El responsable ejecutó 259/259 pruebas VPS y una única inferencia el 2026-12-15. El POST respondió en 1028 ms y comunicó coste, pero el GET de generación devolvió 404 tras el sondeo acotado: el ledger retuvo la reserva y activó stop. Consulta posterior del mismo ID confirmó el coste a precisión nano-USD, proveedor Darkbloom, no BYOK, finalización stop. La identidad del modelo reportado contiene un sufijo de fecha que no estaba en el solicitado. Activity muestra una petición, volumen 30 tokens y gasto redondeado a 0,00 USD. La consulta de generación mostró 5 tokens de prompt y 1 de salida; se debe distinguir tokens normalizados y nativos y verificar los campos nativos, no asumir que miden lo mismo. La respuesta escrita no quedó proyectada antes del fallo de conciliación y no puede darse por comprobada. No se afirma causa exacta del 404; se confirmó disponibilidad posterior de la generación.

## Recuperación restringida
Nuevo CLI privado, exclusivamente GET de generación y conciliación contable. Verifica el journal original privado de C.3, el estado exacto 404/uncertain_stopped, una sola petición, identificadores, ledger detenido con exactamente una reserva coincidente y coste declarado válido. Recupera generación con misma clave y mismo ID y exige is_byok=false y concordancia de coste redondeado hacia arriba a nano-USD. La comparación no puede demostrar igualdad de fracciones de nano-USD porque el original solo conservó enteros; para el ledger ambos importes son iguales. Campo answer_ok=null: no podemos reconstruir texto original. Registra el modelo realmente devuelto sin aceptar alias o variante como equivalentes; proveedor reportado no demuestra ruta exacta. Conserva metadatos de tokens y cargos auxiliares ausentes como null.

Persistencia: crea evidencia privada exclusiva f4-2c3-reconciliation.json antes de contabilizar, dentro de una transacción que revalida el único registro pendiente y stop. Actualiza solo el campo actual; no se modifica control ni se borra el original. Incluso cuando el coste es conciliado el presupuesto queda detenido y no se autoriza otra inferencia. Si el journal ya existe, se bloquea el intento para inspección manual. Si falla la persistencia tras commit, se debe cotejar journal y ledger, no repetir la inferencia. No hay reanudación, nuevas reservas ni POST.

## Validación
```bash
python3 -m unittest discover -s tests -q
python3 -m experiments.openrouter_first_reconcile --reconcile
python3 -m backend.security.cli status
```
272/272 pruebas offline ejecutadas (259 anteriores + 13 nuevas). Resultado esperado en VPS: settled_stopped, 960 nano-USD contabilizados, 0 reserva pendiente, stopped=true; sin nueva inferencia. Confirmar con resultado antes de cerrar C.3. No publicamos IDs reales, capturas ni archivos privados. Referencia API de generación: https://openrouter.ai/docs/api/api-reference/generations/get-generation .
