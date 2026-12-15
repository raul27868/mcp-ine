# F4.2C.3 — Primera inferencia privada (0.1.0)

El responsable confirma 235/235 pruebas en VPS y salida simulada coincidente con C.2: 1000 nano-USD ficticios, reserva ficticia liberada y ledger real sin gasto, reservas ni parada. Autoriza F4.2C.3 y acepta el riesgo residual expresamente el 2026-12-15. Alcance: una sola petición real, modelo qwen/qwen4-35b-a3b, ruta solicitada darkbloom/int4, texto fijo “Responde solo: OK”, 64 tokens de salida, sin herramientas ni streaming, sin fallback, razonamiento solicitado desactivado. Reserva local de 0,01 USD y clave dedicada <= 2 USD sin renovación. No se afirma que la reserva o el límite de clave sean garantías absolutas de facturación. No extender esta decisión a otras llamadas. No habilita LIVE público.

## Controles
CLI independiente experiments.openrouter_first_live: exige --execute, terminal interactivo y texto exacto CONFIRMO 0.01 USD. El operador confirma el saldo de cuenta >= 0,10 USD observado durante el último minuto, ausencia BYOK en todo el workspace, autorrecarga, presets/plugins de pago y uso concurrente. La evidencia es manual, no API; no se solicita clave de gestión. GET frescos de /key y endpoints, misma clave de inferencia que se usará en el POST. Comprobar tasas idénticas a C.1, estructura, flags, caducidad, uso cero, saldo; no inferir precio cero de omisión. Mantener el filtro max_price del protocolo C.2 y no cambiar parámetros de solicitud. Si varían los metadatos o las condiciones, bloquear. El tiempo de evidencia declarada se verifica antes de reservar y al despachar; la declaración humana de actualidad no puede verificarse automáticamente.

Transporte HTTPS directo al host fijo, verificación de certificado y hostname mediante SSLContext estándar, sin proxies ni redirects, sin SSLKEYLOGFILE. Límite de socket de 15 s y alarma Linux de tiempo transcurrido para cada operación; respuesta POST/GET generación <= 256 KiB, catálogo limitado por cliente GET ya existente. La alarma no garantiza interrupción inmediata de toda operación de sistema subyacente ni cancela una petición ya recibida por el proveedor. Stop espera hasta 25 s por la transacción de despacho (no cancela una llamada en curso; si falla, repetir stop, nunca POST). No hay reintento POST. Cambio específico frente a C.2: GET de generación puede reintentarse solamente ante 404, hasta tres consultas en total, con pausa de 2 s, para tolerar indexación tardía; no reintenta otros fallos.

Ledger real debe existir y no tener llamadas previas, gasto, reservas ni parada; reserva durable previa y guard serializado. Marcador privado exclusivo f4-2c3-results.json, 0600, antes de reserva; se actualiza atómicamente y fsync con intención de envío antes del POST, ID de generación y coste declarado antes de conciliación, coste corroborado antes de actualización SQLite. No contiene clave, texto de respuesta bruto ni datos personales de cuenta. post_attempts=1 indica intención de despacho persistida, no confirmación de recepción por proveedor. El marcador y la reserva se conservan incluso ante fallo, sin reenvíos; no borrarlos ni reactivar el ledger. Aun si se pierde marcador, ledger single-use bloquea una segunda llamada incluso si la primera fue gratuita. No existe atomicidad entre red, journal y SQLite; si hay crash o discrepancia, revisar evidencia privada y Activity, no repetir. Se mide latencia local de POST y de consulta de generación; campo exact_route_verified sigue false por granularidad insuficiente.

Referencia oficial: https://openrouter.ai/docs/api/api-reference/generations/get-generation ; https://learn.openrouter.ai/courses/control-routing/provider-selection ; https://openrouter.ai/support/ . El contrato de coste y normalización de tokens continúa C.2; toda incoherencia bloquea o detiene, nunca se sustituye coste desconocido por cero.

## Procedimiento en VPS (responsable)
Desde raíz del repositorio, como mcp-ine, con la rama f4-openrouter al día:
```bash
python3 -m unittest discover -s tests -q
python3 -m experiments.openrouter_first_live --version
python3 -m backend.security.cli status
```
Esperado 259/259 pruebas, versión 0.1.0, ledger sin gasto/reservas ni parada. Después abrir el panel Credits de OpenRouter, confirmar saldo >= 0,10 USD y Auto Top-Up apagado; en BYOK, toda la lista Not configured, BYOK-only apagado; confirmar workspace correcto y que no hay presets/plugins/defaults que activen extras, ni otro uso de la clave. No cambiar las políticas de seguridad de cuenta. Si no se puede confirmar, no ejecutar.

Con evidencia fresca:
```bash
python3 -m experiments.openrouter_first_live --execute
```
Solo escribir CONFIRMO 0.01 USD si se cumplen todas las condiciones. No canalizar entrada con pipe. Después:
```bash
python3 -m backend.security.cli status
cat /opt/mcp-ine/private/f4-2c3-results.json
```
Si no se crea fichero, compartir mensaje de bloqueo. En Activity, revisar el ID, coste y proveedor: compartir solo los datos de esta petición, no credenciales, otros datos del panel ni registros privados completos. En cualquier salida distinta de settled, no ejecutar de nuevo, no limpiar ledger ni marcador. En settled tampoco repetir: la autorización es de un intento.

## Aceptación
Se han ejecutado 259/259 pruebas offline (235 anteriores + 24 nuevas): mapeo de confirmación, TLS sin red, guard/persistencia, preflight y rechazo de segunda llamada, marcadores, sobrecoste, ambigüedad y consulta GET 404. La única inferencia real queda pendiente de ejecución autorizada por responsable en VPS, coste y latencia observados y contraste en Activity. No se ha usado crédito ni conectado al VPS desde el agente; no se inicia F4.3.
