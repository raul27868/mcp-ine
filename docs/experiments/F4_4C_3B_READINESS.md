# F4.4C.3B — Revisión de preparación (0.1.0, 2026-12-16)

C.3A aceptada por el responsable: 451/451 pruebas VPS, 39/39 escenarios (2 respuestas, 1 aclaración, 36 abstenciones), siete fallos económicos controlados, ningún recurso real empleado; ledger real 960/0/detenido.

## Ejecución desde la raíz, como mcp-ine

```bash
python3 -m unittest discover -s tests -q
python3 -m experiments.agent_live_readiness --demo
python3 -m experiments.agent_live_readiness --read-only
python3 -m backend.security.cli status
```

La demo usa exclusivamente datos ficticios. El modo read-only realiza tres GET de metadatos (key, models, endpoints del candidato qwen/qwen4-35b-a3b), mediante el cliente allowlisted existente. No solicita generación, ejecuta MCP, crea reservas, modifica ni lee el ledger, ni guarda la clave o respuestas brutas. El estado del ledger se consulta separadamente mediante la CLI existente. El informe no constituye autorización de gasto. El reporte sanitizado nunca incluye clave, etiqueta de clave, respuesta bruta ni identificadores de cuenta. Compartir solo por canal privado.

## Evidencia y límites

- Compara identidad del modelo anunciado, slug canónico si aparece, ruta exacta solicitada darkbloom/int4, diagnósticos de catálogo, límites de contexto y salida, restricciones de entrada explícitas, soporte declarado para modos estructurado/tool. No prueba aceptación de esquemas ni enrutamiento real; la ejecución histórica solo acreditó Darkbloom y el ID fechado qwen/qwen4-35b-a3b-20261203.
- Revisa límite de clave <= 2 USD sin renovación, vigencia, flags de gestión, remanente y uso frente al coste histórico de 960 nano-USD. No demuestra saldo global ni ausencia de actividad concurrente. El uso se compara redondeado hacia arriba al nano-USD, no es conciliación independiente.
- Hipótesis de laboratorio: seis llamadas como máximo, entrada/salida por llamada 16000/1500 tokens; acumuladas 60000/9000. Calcula coste a tarifas de entrada/salida observadas, redondeo conservador por llamada, y comparación con 0.01 USD local propuesto. Los campos ausentes, nulos, inválidos o no reconocidos no son precios cero. Una tarifa no nula de caché no prueba un recargo efectivo; exige revisión de su semántica. No es máximo garantizado de factura ni permiso de gasto.
- Siempre devuelve review_required y live_ready=false. La inspección de parámetros no garantiza la compatibilidad; una ruta ausente, límite desconocido o precio incierto exige revisión, no fallback.

## Antes de D: diseño pendiente de materialización y pruebas

1. Preservar el ledger histórico (incluido stop y coste 960 nano-USD); ensayo de migración sobre copia privada/temporal con comprobaciones de integridad; no reinicio ni borrado.
2. Diario transaccional durable de consulta/intentos, reserva y marcador de POST atómicos; lease exclusivo para una consulta, caducidad y bloqueo de despacho concurrente; ningún mecanismo de desbloqueo genérico. El permiso de un ensayo real debe estar separado, acotado y explícitamente aprobado por el responsable.
3. Preflight fresco y política de tarifas/cotas antes de cada envío; HTTPS sin redirecciones, un único POST por etapa, ningún reintento de POST. Registrar identidad y coste antes de permitir que la propuesta semántica avance. Conciliar mediante GET por ID con reintentos de lectura acotados, sin reanudar tras recuperación; incertidumbre retiene reserva y detiene. Cerrar contextos y sesiones y conservar el stop.
4. Comprobación manual en workspace correcto de saldo, límite sin renovación, ausencia de BYOK en toda la lista, autorrecarga, plugins/presets de pago y uso concurrente. Si no se puede demostrar un máximo total, informar explícitamente el riesgo residual y pedir autorización separada o mantener D bloqueada.

La lista es diseño, no implementación ni prueba de seguridad real. No realizar inferencia real ni reactivar presupuesto en C.3B.

## Cierre por el responsable — 2026-12-16

468/468 VPS, demo correcta; 3 GET, 15/15 rutas, una coincidencia, slug canónico coincide con ID fechado histórico. Contexto 1048576, máximo salida 65536, máximo entrada no declarado. Tarifas extra no declaradas, caché no nula, saldo global sin verificar. Escenario token-only acumulado 2736005 nano-USD, no máximo de factura. Ledger 960/0/detenido, cero POST/reservas. C.3B aceptada con limitaciones; siguiente [C.3C ensayo durable offline](F4_4C_3C_DURABLE_QUERY.md), D sigue bloqueada.
