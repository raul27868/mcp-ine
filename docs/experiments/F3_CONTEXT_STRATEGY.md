# F3.9.3D — Estrategia de contexto y tokens

Aprobada 2026-11-30. Diseño, sin mediciones nuevas de tokens. Base [R-06, R-07, R-15–R-17, R-22](F3_BACKEND_REQUIREMENTS.md), F3F-029–036 y [EXP-009](F3_9_2C_VALIDATION.md).

## Cuatro representaciones
1. Respuesta MCP original privada, íntegra cuando los límites lo permitan; si excede límites, interrupción explícita, no pérdida silenciosa.
2. JSON normalizado: decodificar capas de texto y comparar canales canónicos. Solo deduplicar equivalentes; divergencia impide combinar.
3. Contexto semántico por etapa: referencias y campos necesarios para elegir.
4. Evidencia final: observaciones, unidades, escalas, categorías, calidad, periodos, fuentes y cálculos aprobados.

| Etapa | Proyección |
|---|---|
| Operaciones | ref, código, nombre, descripción relevante, términos coincidentes |
| Tablas | ref, operación, nombre, periodicidad, metadatos temporales disponibles |
| Grupos | ref, variable, tabla |
| Valores | ref, categoría, jerarquía, variable y tabla |
| Datos | valores, fechas, unidades, escalas, categorías, calidad, fuentes |

Las descripciones extensas pueden proyectarse mediante extractos relevantes; indicar recorte y acceso al texto original dentro del presupuesto. No eliminar candidatas silenciosamente. Conservar cobertura del servidor y de la proyección por separado: devueltos, coincidencias conocidas, truncamiento, seleccionados y omitidos. nextCursor MCP no es truncamiento de catálogo ni página de consola. Refinar con límites y justificar cualquier selección parcial. No asumir ranking nativo ni exhaustividad.

## Contexto por llamada
En vez de acumular toda la conversación, reconstruir intención, etapa, selecciones válidas, candidatas y esquema. Referencias op/table/group/value asociadas a propietario y objeto original. No transferir trazas privadas ajenas, credenciales ni instrucciones arbitrarias. El LLM recibe datos, no autoridad para alterar límites. Máximo provisional 16.000 tokens de entrada por llamada, sujeto al modelo y presupuesto; contabilizar mensajes y esquemas, no solo payload. Si no cabe, reducir de forma explícita o abstenerse.

## Medición futura
Comparar original, normalizado y proyección usando las mismas evidencias y tareas; medir bytes UTF-8, tokens reales comunicados por proveedor, latencia, coste, selección correcta y cobertura. Los bytes no son tokens ni RAM. No atribuir ahorro monetario a la reducción de bytes sin medir. Dos canales equivalentes cuentan una vez; dos invocaciones reales iguales son dos eventos. Registrar modelo/proveedor, versión, configuración, duración, presupuesto reservado y consumo conciliado; tokens/coste no aplicables sin proveedor. No cachear sesiones globalmente. Evaluar optimizaciones O-01/O-02 solo tras mediciones.
