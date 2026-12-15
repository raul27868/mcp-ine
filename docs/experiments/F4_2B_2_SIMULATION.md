# F4.2B.2 — Ciclo de inferencia ficticio (simulador 0.1.0)

Autorizada el 2026-12-15 tras aceptar F4.2B.1 para el modelo ensayado. El fichero privado de evidencias de B.1 mostró 15/15 rutas, 14 candidatas técnicas, 15/15 estimaciones de tokens correctas, coincidencia de las tres consultas, clave sin consumo comunicado, y bloqueo de despacho. El saldo global y el máximo de cargos reales siguen sin verificar. No se publica el fichero privado ni se reproducen sus datos de cuenta.

## Alcance

Módulo independiente `experiments.openrouter_simulator`. No altera Explorer 0.3.0 ni el ledger de producción, no acepta ruta de ledger, no lee la clave, no recibe preguntas y no dispone de transporte HTTP. Cada escenario usa una base SQLite temporal nueva con el mecanismo Budget de F4.1; se vuelve a abrir para comprobar persistencia y se elimina al terminar. No se admite una ruta de usuario ni se utiliza ningún dato de precios o crédito reales. Modelo mock/model y tarifas ficticias de 0,30 / 1,20 USD por millón; máximo adicional ficticio 0,0002 USD, entrada/salida acotadas a 12000/1500 tokens; reserva máxima 0,0056 USD (5.600.000 nano-USD). El ejemplo de éxito contiene 8000/500 tokens, cálculo de tokens 0,003 USD y coste ficticio facturado 0,0031 USD. Reconciliación usa el coste explícito de la respuesta simulada redondeado hacia arriba al nano-USD, no la estimación de tokens.

Secuencia: validar autorización, vigencia de evidencia, coste y dos saldos ficticios; reservar; revalidar evidencia y parada; enviar a fixture local; exigir uso y cargo válidos; reconciliar; impedir continuación ante incertidumbre o exceso. Si no se despachó y se sabe que no hubo cargo, liberar reconciliando a cero; si se desconoce el cargo después del despacho simulado, conservar reserva y parada persistente. No reintentar automáticamente. La comprobación de continuidad es solo preview con evidencia ficticia válida actualizada, no una segunda reserva; no implica que la evidencia inicialmente desconocida haya sido resuelta en el mundo real.

## Casos reproducibles

| Escenario | Resultado esperado |
|---|---|
| success | Reserva, una llamada ficticia, cargo 0,0031, reserva liquidada |
| charged-error | Error de respuesta con cargo conocido 0,0031, reconciliado |
| uncharged-error | Error con cargo explícito cero, reconciliado |
| timeout | Cargo desconocido, reserva conservada y parada |
| malformed-response | Igual, sin suponer coste cero |
| missing-usage | Igual, sin suponer coste cero |
| invalid-cost | Igual, sin suponer coste cero |
| cost-overrun | Cargo 0,006 contabilizado, parada |
| token-overrun | Cargo conocido contabilizado, parada aun bajo límite de coste |
| budget-exhausted | Gasto ficticio previo 0,25 del día; no reserva ni llamada nueva |
| unknown-credit | Bloqueo previo, sin reserva ni llamada |
| unknown-extra | Bloqueo previo, sin reserva ni llamada |
| stale-evidence | Bloqueo previo, sin reserva ni llamada |
| stop-before-dispatch | Reserva previa liquidada a cero al constatar que no hubo despacho; parada sigue activa |
| unauthorized | Bloqueo previo, sin reserva ni llamada |

El escenario de presupuesto agotado siembra gasto ficticio mediante el ledger, no ejecuta una llamada. La transición de preflight/check_dispatch a llamada no garantiza atomicidad con un futuro envío HTTP; ese control y el tratamiento de fallos ambiguos reales quedan pendientes. No se da por validado el esquema de respuesta real de OpenRouter ni la reconciliación externa. No se habilita POST, no se reserva presupuesto real ni se aplica una nueva política al VPS.

## Validación reproducible

Desde raíz del repositorio en VPS, como usuario habitual del proyecto:

```bash
python3 -m unittest discover -s tests -q
python3 -m experiments.openrouter_simulator --version
python3 -m experiments.openrouter_simulator all
```

Para guardar el JSON completo en directorio privado, ejecutar como mcp-ine:

```bash
umask 077
python3 -m experiments.openrouter_simulator all > /opt/mcp-ine/private/f4-2b2-results.json
```

Validación local del agente: 143/143 previas; 159/159 tras añadir 16 pruebas. Los 15 escenarios se ejecutaron offline. Se probaron redondeo, cargos desconocidos, exceso, parada antes del despacho, persistencia, aislamiento y limpieza temporal, y ausencia de acceso a socket y lectura de clave. Pendiente ejecución por responsable en VPS y aceptación explícita. F4.2B.3, integración de comandos de inferencia y F4.2C real no iniciadas. Antes de inferencia real deben resolverse saldo de cuenta, cotización completa, límites de ruta y uso, y reconciliación de cargos reales, además de aprobación expresa para gasto.

Aceptación 2026-12-15: el responsable confirma 159 pruebas OK en 1,431 s y autoriza B.3. La evidencia privada contiene 15/15 escenarios con igualdad exacta frente a la reproducción offline. Se conserva el comportamiento independiente de B.2; B.3 incorpora otra consola con sesión acumulada y no inicia F4.2C.
