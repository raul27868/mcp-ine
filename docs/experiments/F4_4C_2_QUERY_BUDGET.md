# F4.4C.2 — Control económico de una consulta (simulación 0.1.0)

## Validación anterior

El responsable comunica 414/414 VPS en 3,908 s, doce propuestas aceptadas, ocho rechazos esperados con contexto cerrado, cero I/O/LLM/MCP y ledger intacto (960 nano-USD, reserva 0, detenido). Queda validada C.1; C.2 continúa bajo autorización previa de trabajo exclusivamente offline.

## Cuotas de laboratorio (no autorizaciones de gasto real)

La simulación de una consulta de seis etapas usa un tope acumulado ficticio de 10.000.000 nano-USD (0,01 USD), 60.000 tokens de entrada y 9.000 de salida acumulados, seis intentos en orden fijo dentro del máximo provisional de diez y 90 s comprobados en puntos locales. Cada intento usa cotización temporal y límites por llamada de F4.1 (16.000/1.500 máximo). Las tarifas ficticias son 0,10 USD/M de entrada, 0,40 USD/M salida, más 0,00001 USD de otras tarifas máximas por llamada. Son insumos sintéticos completos, no precios de proveedor ni coste máximo de una factura real. El ejemplo reserva 410.000 nano-USD por 2.000/500 tokens acotados, liquida 60.000 por llamada ficticia y seis totalizan 360.000 (0,00036 USD), con reserva final cero. No se asigna ni gasta crédito real.

Se verifican modelo ficticio, autorización de simulación, cotización con límite de crédito de clave y cuenta independiente, vigencia de 60 s al reservar y antes del marcador de intento, coste máximo calculado con aritmética exacta y redondeo hacia arriba. Se suma gasto ya asentado a la nueva reserva, se aplican cotas de 0,25/2 USD diario/global del Budget existente y se descuenta gasto del primer suelo de crédito para que la repetición de una observación no renueve artificialmente saldo. Se verifica presupuesto restante de tokens conservador antes de reservar y al liquidar se contabiliza el mayor entre tokens normales y nativos por categoría. Conteos desconocidos se registran como desconocidos, se impide avanzar; el agregado suma solo conteos conocidos. No existe aún estimación de tokens reales previa a POST ni verificación de tarifa/endpoint real.

## Protocolo offline y persistencia

Nuevo experiments.agent_query_budget ejecuta exclusivamente una base SQLite temporal creada internamente, sin opción de ruta, de llave o transporte. Utiliza Budget y su comprobación de límites; tabla experimental journal y calls/control comparten transacciones. No migra ni abre el ledger del VPS. No muta Budget de producción. Cada conexión reabre la base; reserva y asiento de diario atómicos, marcador de intento monotónico, ID de generación único, SHA-256 de petición sintética, etapas, cotas, timestamps y coste de completion exacto persistidos sin prompts/respuestas. Los casos prueban reapertura de conexión y estado durable durante la vida del directorio temporal, no persistencia del directorio tras finalizar el demo ni recuperación automática de un crash de proceso/servidor real. El directorio se elimina al salir normalmente. La función no envía POST ni GET; marcadores y metadatos de generación son simulados.

1. Reservar antes del intento; una sola reserva abierta; no otra etapa ni segundo marcador del mismo intento. Si falla stop/tiempo/frescura antes del marcador, conservar reserva y stop, sin contabilizar POST (no hay cancelación automática).
2. Marcar intento en transacción durable antes de tratar la respuesta ficticia; nunca repetir marcador. Un intento ambiguo sin ID/coste se detiene reteniendo reserva; recuperación automática no disponible.
3. Registrar ID, coste declarado exacto (fracción), identidad y conteos de completion, sin texto, incluyendo resultado semántico sintético. C.1 todavía no está conectado a este protocolo: el indicador semántico se suministra como fixture y hash sintético; C.3/D deben conectar al adaptador y a la petición real. No se autoriza usar propuestas antes de liquidar.
4. Corroborar de forma independiente mediante un objeto simulado de generation. Exigir mismo id, coste exacto incluso por debajo del nano-USD, y no BYOK. Si falta o discrepa, stop y reserva retenida. Si hay coste corroborado pero modelo/proveedor distinto, propuesta inválida, uso no probado, adicional desconocido/no cero, límites de tokens/tiempo o coste excedido, registrar el coste íntegro y stop atómicamente. No avanzar. Ausencia de metadatos adicionales no equivale a cero. La ruta exacta sigue sin verificarse.
5. Recuperación simulada posterior: solo sobre intento detenido con ancla de completion durable y sin liquidar, recibe una respuesta generation (no efectúa GET). Verifica y liquida una vez aunque el stop siga activo. No POST, reserva, reset ni continuación; no reconstruye respuesta perdida. Si hubo interrupción entre completion y consulta de generation, la reserva pendiente bloquea el siguiente intento; el operador debe señalar incertidumbre y revisar evidencia antes de simular recuperación. No hay automatización de recuperación real.

C.3 debe diseñar conexión real a proveedor con verificación fresca y consentimiento separado, comprobación del presupuesto detenido, política de reactivación explícita, control de concurrencia y lock de envío real (el marcador de laboratorio no es una garantía contra carreras en red), conservación durable fuera de temporales y tratamiento de crash/identidad/fees. D no está autorizado. El riesgo de una factura superior a reserva no desaparece por aritmética ni por reconciliación.

## Validación VPS

```bash
python3 -m unittest discover -s tests -q
python3 -m experiments.agent_query_budget --demo
python3 -m backend.security.cli status
```

441/441 offline (27 nuevas). Demo: consulta completa seis liquidaciones, 360000 nano-USD sintéticos y cero reserva; retraso de generation: stop y 410000 reservados, después 60000 liquidados y stop; POST ambiguo: reserva 410000 y stop, no recuperación automática; exceso de reserva: 500000 contabilizados y stop. Pruebas de límites acumulados, exactitud sub-nano, crédito repetido, reserva/diario, marcador único, temporalidad, BYOK, identidad, costes y uso desconocidos, recuperación no repetible. real_llm_calls=0, real_mcp_calls=0, network_calls=0, real_ledger_used=false. Ledger real debe continuar 960/0/stopped=true. Pendiente VPS y aceptación C.2 antes de C.3.

Actualización 2026-12-16: C.2 validada (441/441 VPS, cuatro casos y ledger real intacto). C.3A integra las propuestas y el control simulado; C.2 0.1.1 añade semántica pendiente/registro único. [Guía](F4_4C_3_INTEGRATED_OFFLINE.md). No modifica ledger real.
