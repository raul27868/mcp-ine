# F4.4D.3.22 — Disponibilidad diferida de los metadatos de generación (0.1.0)

## Resultado real anterior

D.3.20 validada por el responsable: 914 pruebas VPS, auditoría v8 exacta (564288 nano-USD), migración v9 detenida. D.3.21 ejecutada con consentimiento independiente: una completion recibida, identidad de completion y forma de uso aceptadas, interpretación válida (531/114 tokens declarados, sin diferencias semánticas), cuatro GET con último HTTP 404. Abstención `wire_lookup_failed`; ningún MCP, ninguna respuesta, 21,268 s, scope cerrado/detenido. El gasto confirmado permanece 564288, reserva total 3000000 (1500000 histórica y 1500000 del noveno). El coste noveno no es cero verificado. Causa exacta del 404 no demostrada: disponibilidad diferida es hipótesis a comprobar.

## Propuesta ensayada

Separar tres controles temporales: frescura tarifaria previa al POST (60 s, margen previo de 32 s intacto), permiso/scope absoluto vigente (180 s sin renovación) y ventana posterior al anclaje de completion para obtener `/generation`. Solo GET del mismo identificador durable, sin repetir POST. Esperas 2/4/8/12/16/20 s exclusivamente tras 404, hasta siete GET, ventana de 90 s desde inicio de polling, mínimo 30 s de margen para etapas Python/MCP y hasta 15 s por exchange. No iniciar un GET sin presupuesto temporal para el exchange completo; comprobar plazo también al recibir, no aceptar respuesta fuera de plazo. Otros HTTP, errores de transporte o forma bloquean sin retry. Los 30 s son un margen experimental, no promesa de duración suficiente. Los 90 s no extienden autorización ni son un SLA de OpenRouter.

La llamada GET no autoriza continuar. Deben mantenerse anclaje durable previo, verificación exacta de coste individual, identidad, uso, semántica y todos los gates existentes. Si no se logra durante la ventana, cerrar y conservar reserva; recuperar después por ancla mediante GET terminal, nunca continuar el scope consumido. No atribuir ni liberar reserva histórica del cuarto intento. No sustituir liquidación por uso agregado o coste estimado.

Implementación exclusivamente offline: `experiments.agent_generation_wait` (política con reloj, pausa y exchange inyectados; CLI solo demo), 10 escenarios virtuales y 14 pruebas nuevas (928 pruebas totales locales). Pruebas sobre transporte ficticio y clon sintético del ledger v9 verifican integración con el driver existente: recepción tardía (69 s virtuales; una sola POST ficticia y cinco MCP/etapas ficticias), 404 persistente con recuperación terminal, discrepancia de coste y margen insuficiente. Los tiempos del polling se simulan; no reproducen caducidad real del lease ni latencias del proveedor. La integración productiva queda pendiente: separar el deadline de POST del de GET, usar mínimo de relojes real/monotónico y deadline del scope, imponer timeout efectivo por exchange, probar cancelación/caídas y no relajar controles de liquidación ni reapertura. El módulo no cambia el runner real.

## Validación VPS (sin inferencias)

Actualizar exclusivamente la rama de trabajo y ejecutar desde la raíz:

```bash
python3 -m unittest discover -s tests -q
python3 -m experiments.agent_generation_wait --demo
python3 -m experiments.agent_ninth_query --recover
python3 -m experiments.agent_ninth_query --audit
python3 -m backend.security.cli status
```

La recuperación y auditoría pueden consultar red mediante GET; no envían POST. Solo recuperación terminal puede liquidar un cargo pendiente si los metadatos y ancla permiten corroborarlo; no libera el hold histórico ni concede gasto. Comunicar ambos resultados incluso si sigue pendiente o el agregado aún no coincide. No ejecutar `--execute` ni migrar otro scope. No continuar a D.3.23 sin validación explícita y estado económico revisado.
