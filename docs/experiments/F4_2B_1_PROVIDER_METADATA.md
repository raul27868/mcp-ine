# F4.2B.1 — Metadatos de proveedores y precios (Explorer 0.3.0)

Autorizada por el responsable el 2026-12-15. Reutiliza el transporte GET limitado y la clave dedicada; añade exclusivamente /api/v1/models/:author/:slug/endpoints, con dos segmentos estrictos y coincidencia exacta del ID devuelto. Las variantes cuyo endpoint no devuelve el mismo ID se rechazan, sin sustituir el modelo por otro. No se consultan URLs aportadas por usuarios ni se siguen redirecciones.

## Prueba manual desde la raíz en VPS

```bash
python3 -m unittest discover -s tests -q
python3 -m experiments.openrouter_explorer --version
python3 -m experiments.openrouter_explorer
```

En la consola (los IDs se tomaron del catálogo facilitado; comprobar que siguen disponibles):

```text
info
credit
select qwen/qwen4-35b-a3b
providers
pricing
dry-run
providers upstage/solar-mini-4-5
providers meta/muse-ember-1.1:free
providers deepseek/deepseek-v4.1-flash-1214
ask hola
exit
```

- `providers [MODEL_ID]`: rutas publicadas del modelo seleccionado o indicado, contexto, máximo de salida, parámetros, tarifas por token y otros campos conocidos. No modifica la selección. Los tags válidos y únicos se conservan; entradas ambiguas o inválidas se omiten con contador de cobertura.
- `provider TAG`: detalle de la ruta del modelo seleccionado, usando un tag exacto obtenido de providers. No selecciona una ruta para inferencia.
- `pricing`: tarifas por ruta y estimación de entrada/salida según las hipótesis de estimate (inicialmente 12000/1500 tokens); no incluye otros cargos ni acredita un máximo. Los campos ausentes o inválidos son null; campos de precio desconocidos se cuentan, no se presumen gratuitos.
- `credit`: consulta la clave, no una clave administrativa; el saldo de cuenta queda desconocido. `balance` conserva su comportamiento anterior.
- `dry-run`: vista previa de metadatos frescos de rutas y crédito, sin reserva ni escritura en el ledger; siempre bloqueada para inferencia. No sustituye a la futura prevalidación de despacho.
- `ask`: debe seguir siendo desconocido/no disponible, sin acceso a red.

Cada consulta de rutas solicita datos nuevos. No garantiza acceso efectivo al proveedor, precio final, disponibilidad, privacidad ni compatibilidad real de herramientas. La marca technical_candidate exige contexto >=17500, salida >=1500, tools y structured_outputs declarados y precios prompt/completion conocidos; es solo cribado adicional al catálogo, no certificación. Los alias con ~ no se consultan por este endpoint. El modo gratuito no implica coste máximo cero.

Documentación oficial: https://openrouter.ai/docs/api/api-reference/endpoints/list-endpoints y https://openrouter.ai/docs/api/api-reference/credits/get-credits (saldo global requiere clave de gestión; no introducirla en VPS). No se habilita POST, no se cambia el ledger y no se autoriza gasto. Antes de inferencia faltan evidencia fiable de saldo global, coste máximo incluyendo extras, controles de ruta y pruebas de reconciliación.

## Validación

Replica local de fuentes de la rama: 132 pruebas previas OK; 143 pruebas totales OK tras los cambios (11 adicionales, mocks sin red). El responsable comunicó 132 pruebas en VPS y confirmó arranque de 0.2.1; falta validar 0.3.0 y respuesta real de endpoints. No se ha accedido al VPS ni realizado inferencia. F4.2B.2 queda pendiente de aceptación.

Aceptación 2026-12-15: el responsable confirma avance a B.2 tras revisar la evidencia suministrada. Para el modelo ensayado se observaron 15/15 rutas aceptadas, 14 candidatas, estimaciones correctas 15/15 y bloqueo del dry-run. No se generaliza a otros modelos ni a inferencia real. No se ha recibido confirmación separada de las 143 pruebas en VPS; sí se ejecutaron offline. Saldo global y máximo real desconocidos.
