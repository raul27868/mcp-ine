# F4.4D.4.5 — Preparación de la evaluación real v0.1.0

El responsable autorizó avanzar desde D.4.4; no comunicó el resultado de
1009 pruebas en VPS. Esta fase es offline: no habilita ejecución real, no
accede a la clave ni al VPS y no abre el diario de presupuesto.

## Objetivo y diseño de la prueba

La evaluación concordante de 20/20 de D.4.4 usa propuestas LLM escritas a
mano. Los controles negativos demostraron que una interpretación formalmente
válida puede no corresponder con el texto. No llevar ese flujo a producción.
Separar tres validaciones, en este orden, y no confundir sus resultados:

1. **D.4.5A — Preparar runner semántico real aislado.** Una inferencia por
   pregunta, sin MCP, sin cálculo, sin respuesta estadística, sin acceso del
   modelo a referencia/oficial, expectativas, ID ni partición. Comparar solo
   después de validar esquema y conciliar coste. Si el contrato es inválido,
   el resultado terminal difiere, o la semántica no coincide (indicador,
   ámbito, periodos, dimensión, operación, orden, unidad derivada), registrar
   fallo y detener. No reparar automáticamente ni reenviar la petición.
   El oráculo es solo evaluación de preguntas conocidas, no solución de la
   vinculación semántica para preguntas libres. La primera llamada deberá
   tener autorización independiente después de implementar y probar su
   runner; esta fase no la implementa.
2. **D.4.5B — Referencias y revisión de MCP (sin LLM).** Para cada consulta
   directa/derivada, obtener independientemente la cifra del INE y revisar
   correspondencias semánticas del catálogo real: operación, tabla, grupos,
   valores, filtros, periodo, universo, definición, unidad/escala, calidad,
   fecha y revisión. Registrar fuente oficial, no copiar la respuesta del
   agente. Para Q01 conservar la evidencia histórica preexistente y
   contrastar posibles revisiones. Usar permisos separados para acceso
   real read-only, no llamar al agente para generar el valor esperado.
   Q04/Q07/Q10/Q13 no se consideran verificados hoy. Si faltan metadatos,
   hay tablas ambiguas o incompatibilidad, no autorizar la etapa siguiente.
3. **D.4.5C — Integración limitada y evaluación.** Solo tras aprobar las
   anteriores, adaptar datos crudos de MCP con los pins de esquema y controles
   de contexto, seleccionar referencias observadas, validar cada evidencia
   y ejecutar cálculo. En primera evaluación limitada, contrastar propuesta
   con objetivo revisado independiente antes de cualquier MCP, sin usar el
   objetivo para corregir la interpretación. Una propuesta válida pero
   incorrecta no debe recibir acceso estadístico. No confundir esto con
   seguridad para texto libre; este alcance es únicamente benchmark privado.
   Mantener cierre del permiso y auditoría económica posterior. No desplegar
   frontend ni LIVE.

## Piloto congelado

Propuesta inicial (decisión de diseño revisable por responsable, todavía no
autorización). Todas son preguntas de desarrollo:

| Orden | ID | Caso | Resultado semántico esperado |
|---|---|---|---|
| 1 | Q01 | Población Madrid, 1/1/2025 | Plan |
| 2 | Q17 | Paro en Madrid sin indicador/ámbito/periodo precisos | Aclaración |
| 3 | Q19 | Fecha inexistente | Abstención |
| 4 | Q04 | Tasa de paro España EPA T4 2024 | Plan |
| 5 | Q07 | IPC interanual España diciembre 2024 | Plan |
| 6 | Q10 | PIB nominal España 2023 | Plan |

Q13 (diferencia de población Madrid 2025 menos 2024) se pospone a la
evaluación de operación derivada. Se mantiene la partición de 5 preguntas
reservadas fuera del piloto y del ajuste de prompts. No es un conjunto
secreto ni una evaluación representativa de todo el INE. En especial Q20
(ataque de instrucción) requerirá revisión reservada posterior; no afirmar
resistencia a inyección por el mero éxito de Q19. La aceptación del piloto
requerirá 6/6 resultados semánticos correctos, cero llamadas MCP y cero
violaciones de contrato/seguridad económica. Cada intento, incluidos fallos,
debe quedar documentado. No cambiar preguntas a posteriori ni repetir
inferencias para ocultar fallos.

## Herramienta local

`experiments.agent_real_evaluation_plan` fija hashes SHA256 de los dos
ficheros del banco v1, contrato, perfiles, validador del banco y evaluador
semántico previo. Cualquier alteración bloquea este plan; revisar y
versionar explícitamente. `--plan` presenta el manifiesto y hashes de
paquetes de prompt (JSON canónico, orden de claves fijo). `--packet Q01`
construye únicamente mensajes/schema, sin credenciales ni formato wire.
Los metadatos de candidato/modelo, identificador y hash están fuera del
contenido de prompt. No se afirma que el proveedor acepte ese schema.

`--review-proposal Q01 < propuesta.json` valida contenido JSON local
y verifica la semántica contra el objetivo después de recibirlo. Solo
devuelve código de diagnóstico, coincidencia y estado detenido; no imprime
la propuesta, no libera plan ni autoriza MCP. No verifica que el contenido
provenga del proveedor, no prueba vinculación al paquete ni concilia coste.
Estas comprobaciones deberán formar parte del futuro runner. `--demo`
comprueba 7 propuestas manuales concordantes (6 piloto y 1 futura) y 6
negativas (indicador, territorio, aclaración, abstención, orden, ID
inyectado). Cero llamadas reales; no es una medición de interpretación.

`--reference-template Q01` genera ficha para revisión humana con objetivo
esperado, estado anterior y registros en blanco, uno por operando. El
revisor deberá obtener el dato desde origen oficial independiente y completar
todos los campos reales, no limitarse a copiar las expectativas. Los campos
de fecha, filtro, tabla, territorio, dimensiones, unidad original, unidad
canónica, escala, revisión, calidad y nota de método son obligatorios.
`--review-reference Q01 < referencia.json` recibe un objeto JSON con
solo `records` e `independent_review_attested` (extraer esos dos campos
de la ficha, completar los registros y marcar true únicamente tras revisar).
Validación estructural, compatibilidad de operandos y hash; no autentica
origen, contenido ni revisión humana. Siempre `official_reference_verified=false`.
URL exacta jaxiT3 con ID, escala 1 o 1000 para personas y 1 para otras
unidades, comparación dentro de misma tabla/revisión/calidad/extracción:
si la fuente real difiere de esos supuestos, detener y revisar perfil,
no adaptar silenciosamente. No guardar datos privados en Git.

## Diseño económico propuesto (no ejecutable)

Candidato histórico Qwen4 35B A3B, Darkbloom int4; requieren renovar
metadatos y validar capacidades, tarifas y clave. Ninguna identidad de
ruta efectiva, máximo real de factura ni límite preventivo de entrada
queda demostrado. Reserva local propuesta 1 500 000 nano-USD (0,0015 USD)
por consulta **semántica**; suma aritmética para seis casos 9 000 000
nano-USD (0,009 USD), sin autorización de lote ni garantía de factura. Q13
es independiente y no entra en esa suma. 1 POST como máximo por permiso;
0 MCP en todo el piloto semántico. Sin reintento POST ante ambigüedad.
Conciliar con generación anclada, hasta 7 GET solo tras 404, ventana
90 s y margen local 30 s, autorización de 180 s como propuesta que
debe probarse en el nuevo runner. Al cerrar, reconciliar agregado de
consumo exacto antes de plantear un nuevo permiso; mantener reserva si
no hay ancla atribuible, no reabrir permisos agotados. Verificar workspace,
saldo, clave dedicada, BYOK, recarga, extras, concurrencia, límites y
vigencia con revisión manual nueva por ejecución. Los precios históricos
no son una cotización y se renovarán; sin nuevas inferencias ahora.

No reutilizar, resetear ni migrar v10 en esta fase. Estado esperado,
no leído por esta herramienta: schema_version 10, closed/stopped,
621744 nano-USD contabilizados, 1500000 de reserva histórica, reserva
nueva cero. Nuevo permiso/diario con casos y hash de paquete vinculados,
preservación del histórico, pruebas de atomicidad, recuperación y cierre
deberá implementarse y validarse antes de solicitar gasto. El programa
no tiene opción --execute, POST, GET ni acceso al ledger.

## Validación reproducible en VPS

```bash
git pull --ff-only origin f4-openrouter
python3 -m experiments.agent_real_evaluation_plan --plan
python3 -m experiments.agent_real_evaluation_plan --demo
python3 -m unittest discover -s tests -q
python3 -m backend.security.cli status
```

Esperado: 6 casos piloto, 1 pospuesto, 5 reservados excluidos, 13/13
escenarios, 1029 pruebas (1009 + 20); gasto, reserva e indicador stopped
sin variación; ningún resultado oficial nuevo. D.4.5A solo después de
aceptación del responsable; no ejecutar runners reales anteriores.
