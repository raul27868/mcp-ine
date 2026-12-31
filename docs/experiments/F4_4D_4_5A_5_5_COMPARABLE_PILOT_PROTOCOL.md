# F4.4D.4.5A.5.5 — Protocolo de segunda serie semántica comparable

Fecha: 2026-12-31. Autorizado el diseño tras la conformidad A.5.4 comunicada por el responsable. Base Git `ec3901177728dee489c7d4128a01897d277a0cc6`. [Baseline original A.5.1](F4_4D_4_5A_5_1_SEMANTIC_PILOT_BASELINE.md) y [candidato offline A.5.4](F4_4D_4_5A_5_4_SEMANTIC_CANDIDATE_OFFLINE.md) cerrados. **Protocolo propuesto, no runner real, no permiso de gasto, no GET/POST/MCP ni operación sobre el ledger.**

## 1. Hipótesis y unidad de comparación

Evaluar si el candidato de prompt 0.2.0 reduce los incumplimientos de contrato observados en la serie original 0.1.0 sin degradar las otras cuatro preguntas. El diagnóstico 0.1.0 es observacional: no cambia el dictamen ni se envía al LLM. Unidad de comparación: el par de resultados de una misma pregunta, un intento por variante; la primera variante es el resultado histórico congelado, **no se vuelve a inferir con el prompt original**.

Identidad local propuesta de la segunda serie: `semantic_candidate_v2_pilot`, distinta de A.4. Orden prefijado, mismo texto exacto, expectativa y score; Q13 y cinco preguntas reservadas excluidas de esta serie y del ajuste. El ID de serie/caso, hash, expectativa y diagnóstico no forman parte del contenido enviado al modelo.

| Caso | Tipo | Original: semántica | Coste original nano-USD | Código original | Candidato |
|---|---|---|---:|---|---|
| Q01 | consulta directa | Sí | 51360 | — | Pendiente |
| Q17 | aclaración | No | 45960 | `terminal_query_fields` | Pendiente |
| Q19 | abstención | Sí | 45288 | — | Pendiente |
| Q04 | consulta directa | No | 48912 | `period_format` | Pendiente |
| Q07 | consulta directa | Sí | 49344 | — | Pendiente |
| Q10 | consulta directa | Sí | 48936 | — | Pendiente |

Referencia: 4/6 éxitos (66,67 %); 4/6 válidas por contrato y concordantes, dos rechazos de contrato, 6/6 auditorías económicas exactas comunicadas. Suma 289800 nano-USD, media 48300, coste por éxito 72450; 0 MCP. No modificar esta tabla a posteriori.

## 2. Variables constantes y factores de confusión

| Elemento | Condición fijada |
|---|---|
| Tratamiento | Única diferencia de input: sufijo aprobado de 938 bytes UTF-8 en mensaje system; seis hashes de paquete candidato del [manifiesto congelado](F4_4D_4_5A_5_4_SEMANTIC_CANDIDATE_MANIFEST.json). |
| Contrato y medida | Schema statistical_intent_v1, validador 0.1.0, banco 1.0.0, oráculo, perfiles, mensajes user y orden original iguales. |
| Modelo y transporte | Solicitado `qwen/qwen4-35b-a3b`, `darkbloom/int4`; un POST estructurado por caso, stream=false, reasoning.enabled=false, max_tokens=1500, provider.only/order, allow_fallbacks=false, require_parameters=true; reutilizar builder wire y transporte TLS verificado, con parámetros idénticos al original. |
| Controles | Entrada contabilizada acotada a 16000, salida 1500; reserva local de 1500000 nano-USD por permiso, 180 s; sin reintento POST, sin herramientas/MCP/liberación de plan. Misma política de metadatos frescos, conciliación por generación y auditoría exacta. |
| Evidencia | Códigos, dictamen, metadatos económicos y diagnosis permitida; sin propuesta cruda, secreto ni datos privados en Git. |

Los hashes presentes en el manifiesto son de **paquete local**, no del body wire; no prueban aceptación de schema, ruta real ni tope preventivo de factura. La etapa de implementación deberá construir y congelar los seis wire hashes nuevos con el mismo builder y demostrar igualdad de todos los campos del body salvo el sufijo del system; verificar desde código y hash, no sustituir el runner original ni alterar sus pins.

Si cambia el modelo solicitado/ruta, parámetro, schema, evaluador, texto, manifest o cotización de modo incompatible con controles anteriores: detener y revisar protocolo; no cambiar de proveedor, reducir límites o sustituir preguntas para continuar. Registrar metadatos realmente observables de modelo, generación, cuenta económica y tarifas/uso, sin credenciales. Aunque se solicite la misma ruta, puede haber revisión no observable de modelo, infraestructura, aleatoriedad y condiciones temporales distintas; esta serie secuencial no es aleatorizada ni ciega. No atribuir causalidad exclusiva al sufijo.

## 3. Desenlaces y regla de aceptación predefinida

**Principal:** número de las seis preguntas con propuesta contractualmente válida y concordante (`semantic_match=true`, no basta JSON schema). En el original fueron 4/6. Desglosar por pregunta y por tipo de resultado:

- Contrato válido / no válido (código fijo), coincidencia semántica posterior, y fallo de proveedor/transporte/uso/economía por separado. Un fallo sin propuesta evaluable no es un juicio semántico del LLM.
- Métricas separadas: aciertos en Q17/Q04 (2 objetivos), conservación de Q01/Q19/Q07/Q10 (4 controles), delta en puntos porcentuales, coste confirmado por intento y por éxito, tokens prompt/completion y cargos nativos solo si existe evidencia comparable y auditada para ambas series. No inventar métricas históricas faltantes.
- Diagnóstico del candidato solo para los dos códigos objetivo: campos residuales o índice/clase temporal, según allowlist; no confirmar retrospectivamente cómo eran las dos propuestas rechazadas históricas.

Tabla pareada al cierre (denominador 6 si la serie es completa y comparable):

| Original / candidato | Candidato éxito | Candidato fallo evaluable |
|---|---:|---:|
| Original éxito | n11 | n10 (regresiones) |
| Original fallo | n01 (mejoras) | n00 |

Para seis pares evaluables: cambio = (n01−n10)/6, en puntos porcentuales al multiplicar por 100. El objetivo estricto, definido antes de inferir: **6/6 semántica**, n01=2, n10=0, 6/6 auditorías económicas exactas, cero MCP, cero violaciones de contrato/seguridad económica y cero reintentos. Equivale a +33,33 p. p. descriptivos frente a 4/6. Un resultado 5/6 es mejora descriptiva si corresponde, pero no alcanza el gate original de aceptación; el neto agregado tampoco oculta regresiones.

Si se detiene antes de completar: informar seis previstas, N intentadas, N evaluables y N auditadas; preservar todos los fallos y no imputar casos no ejecutados ni reintentar para completar. No declarar porcentaje final comparable, mejora confirmada o gate superado sin seis pares evaluables y conciliación exacta. Detener por discrepancia económica aun cuando la semántica sea correcta.

Muestra pequeña, intencional de desarrollo; el prompt se diseñó después de observar estos fallos. La proporción y tabla son descriptivas, no inferencia de fiabilidad general, prueba estadística confirmatoria ni evidencia de generalización. La evaluación reservada deberá tener protocolo y autorizaciones independientes, después de congelar candidato; no usarla para optimizarlo.

## 4. Diseño económico y de continuidad (no operativo)

El ledger real v12 se encuentra en Q10 cerrado/detenido, sin sucesor ni nueva reserva, con histórico confirmado comunicado `911544`, hold incierta `1500000` y reserva de consulta 0 nano-USD. Los seis permisos de A.4 están consumidos; `agent_semantic_sequence.prepare` requiere el sucesor de ORDER y `runner.request` fija el paquete original. No es posible ni admisible repetir Q01 con esos permisos, cambiar binding, sustituir el prompt en el runner v0.1.0, borrar un caso o simular que v12 fue reiniciado.

Reserva local propuesta idéntica por caso: 1500000 nano-USD (0,0015 USD), **individual**, no colectiva. Seis reservas nominales suman 9000000 nano-USD (0,009 USD), expresión aritmética, no gasto autorizado ni garantía de factura. Si las seis liquidaciones confirmadas quedaran dentro de su reserva, el acumulado pasaría a un máximo aritmético de 9911544 nano-USD, además de la reserva histórica 1500000; un cargo no conciliado o superior exige stop y conservación de reservas, no se presume ese máximo real. Mantener `QUERY_CAP=10000000` como límite local de consulta (no cap agregado nuevo de serie), los límites globales/día existentes, cota efectiva conservadora de metadatos (`CAP+HOLD` exigida por el protocolo anterior), reserva exacta de 1500000, condiciones de clave/saldo/ruta, parámetros y cotización original verificados por caso. Si los controles no permiten el mismo permiso, no forzar ni aumentar caps.

### Propuesta de sucesor contable para revisión — un único escritor activo

Diseñar un nuevo ámbito/versionado de contabilidad (candidato a ledger v13, todavía no especificado ni implementado) sobre **copia privada verificada de v12**, manteniendo el original y toda su cadena de copias/archivos intactos. No crear un diario aislado que arranque en cero ni dos autoridades que puedan reservar contra la misma clave. El sucesor debe conservar todas las filas, anchors, fechas, cargos históricos y hold, no solo el total, con referencia criptográfica a la evidencia v12 íntegra. Crear/activar únicamente tras autorización específica distinta de la aprobación de este documento. No migrar v12 en su sitio, ni modificarlo desde A.5.5. Si no puede probarse la unicidad de la autoridad de gasto bajo un bloqueo global compartido y el cierre de todos los entrypoints históricos, no habilitar ejecución.

Requisitos del futuro diseño técnico:

1. Verificar de forma local la cadena v12 exacta, íntegra, Q10, cinco archivados, seis liquidaciones, flags detenidos, sin sidecars/reservas nuevas; registrar hash y enlace del antecesor sin exponer rutas privadas. Evidencia GET-only exacta fresca contra el mismo ámbito económico, solo mediante autorización separada y lectura; delta cero y sin modificación del histórico. No usar como autorización la auditoría histórica de Q10.
2. Binding durable e inmutable: (serie, caso), commit, versión del candidato y diagnóstico, hash manifiesto, packet SHA-256, wire SHA-256; identidad económica, copia previa y recibos de transición, sin reutilizar IDs de generación o permisos. Orden estricto, sin saltos/repetición/concurrencia, no reservar sin nueva autorización individual ligada al binding, ventana 180 s. Cada intento registra marca durable ANTES del POST, como máximo uno.
3. Tras cada intento, conciliar uso/coste por ancla de generación, preservar hold histórico y cerrar siempre. GET de generación/clave solo como en protocolo original (hasta siete reintentos exclusivamente ante 404, ventana 90 s, margen 30 s; auditoría agregada exacta al cierre). Si POST incierto, metadatos no verificables, coste no confirmado, ámbito no cerrado, reserva nueva pendiente, uso extraño o delta distinto de cero, bloquear transición conservando reservas; ninguna repetición de POST.
4. Si el fallo es exclusivamente de contrato/oráculo y la liquidación exacta/identidad/uso/estado y allowlist económica originales se verifican, conservar fallo y permitir únicamente preparar el siguiente caso tras nueva decisión del responsable; no ampliar la allowlist ni aceptar errores económicos como semánticos. Registrar diagnosis 0.1.0 solo en informe acotado separado; no introducirla en `journal.issues` ni cambiar `invalid_proposal_or_usage`.
5. Auditoría exacta de cada caso, seis permisos como máximo, sin lote, sin reconectar MCP, sin plan liberado. Scope/ledger detenidos en toda salida; `next_case=null` al final. No modificar v12 ni liberar hold; ninguna autorización automática del siguiente paso.

El diseño del sucesor y del runner deberá revisar compatibilidad con los mecanismos de bloqueo y verificación existentes. La alternativa de ledger separado sin continuidad y exclusión mutua no es aceptable: duplicaría autoridad de gasto. A.5.5 no decide ni ejecuta ruta concreta de ficheros, migración o nuevo permiso real.

## 5. Evidencias y siguientes gates

Informe por caso (privado y redactado para comunicación): ID serie/caso, hashes y versiones, resultado de contrato/semántica o fallo no evaluable; diagnóstico bounded o no disponible, POST/MCP, tokens/coste confirmados, estado de scope y liquidación, reserva histórica/nueva y acumulado, delta de auditoría, sin texto del modelo, credenciales, IDs externos privados ni rutas de infraestructura. Exportar a Git solo resumen revisado/agregado y hash de evidencia, nunca ledger, diario, credencial o propuesta. En conclusión, completar tabla pareada y comparar costes con idéntica unidad, sin conclusiones de exactitud estadística del INE.

Secuencia propuesta posterior, cada gate con autorización explícita:

| Gate | Trabajo permitido | Criterio |
|---|---|---|
| A.5.6A | Implementar y probar offline builder/runner candidato y diseño de sucesor, exclusivamente fixtures/snapshots sintéticos. | 6 hashes wire congelados, igualdad de body salvo system, 6/6 casos y fallos sintéticos: binding, orden, bloqueo, doble escritor, historia/hold, permiso obsoleto, ruta/coste/timeout, reserva pendiente, auditoría no exacta, semántica inválida, diagnóstico auxiliar sin filtración, cero POST/MCP reales. Revisión de regresión y pruebas de seguridad completas antes de LIVE por cambio económico. |
| A.5.6B | Readiness real explícitamente autorizado: inspección local, nueva auditoría GET-only separada, metadatos y evidencia de seguridad, propuesta de creación/activación de sucesor. | Commit y hashes exactos, v12 intacto, ancla/delta exactos, misma autoridad económica, condiciones frescas y revisión riesgo residual. Cualquier creación o activación real de ledger requiere permiso separado. Ningún POST. |
| A.5.6C | Serie real individual, solo tras gates aprobados. | Autorización nueva ligada a serie/caso/hash, 0,0015 USD local, 180 s y riesgo residual, uno por uno, stop si falla un gate, auditoría exacta. |
| A.5.6D | Cierre y comparación de pares, sin nuevas inferencias. | Informe completo/incompleto, gasto/hold trazados, criterios predefinidos y limitaciones, decidir si corresponde protocolo holdout independiente. |

D.4.5B (referencias oficiales/MCP) y D.4.5C (integración) siguen pendientes, sin autorización. La aprobación de A.5.5 autoriza como máximo el diseño y, si se indica expresamente, el incremento A.5.6A offline; no otorga permisos de GET/POST, creación de sucesor real, modificación de ledger ni gasto. No hay comandos live ejecutables en esta fase.
