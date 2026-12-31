# F4.4D.4.5A.5.3 — Diseño versionado de mejoras semánticas

Fecha: 2026-12-31. Autorizado por el responsable. Base: `ec7f12e2476d59d0a6d9eebcdc09ea08d55dfb8a`; [baseline A.5.1](F4_4D_4_5A_5_1_SEMANTIC_PILOT_BASELINE.md) y [análisis A.5.2](F4_4D_4_5A_5_2_SEMANTIC_FAILURE_ANALYSIS.md) cerrados. Diseño aprobado expresamente por el responsable el 2026-12-31, autorizando integración e inicio de A.5.4 offline. Este documento no implementa, autoriza inferencia ni intervención sobre el ledger. Las propuestas reales de Q17 y Q04 no se conservan; las hipótesis no son diagnósticos retrospectivos del contenido concreto.

## Decisión experimental

Separar tres componentes:

| Componente | Referencia original | Propuesta A.5.4 |
|---|---|---|
| Prompt y paquete | plan 0.1.0, congelado | candidato offline 0.2.0 (ampliación literal) |
| Contrato y schema `statistical_intent_v1`, perfiles, oráculo y banco | contrato/perfiles 0.1.0, banco 1.0.0 | idénticos, mismos pins |
| Diagnóstico | código fijo del contrato | diagnóstico opcional 0.1.0, posterior al rechazo |

Solo cambia la instrucción enviada al modelo en el paquete candidato. El diagnóstico es observacional, no entrada para el LLM, corrector ni nuevo criterio de aceptación. No añadir restricciones al schema del proveedor en esta revisión: cambiarlo también introduciría otra variable experimental y exigiría revisar compatibilidad. Ningún código original, paquete histórico, pregunta, expectativa, permiso, límite o registro económico se sustituye. Los resultados 4/6 y los dos fallos originales permanecen inalterados.

## P1 — Ampliación exacta del prompt

Mantener íntegro el mensaje system de `backend/agent/statistical_profiles.py:prompt_messages` en el paquete construido por `experiments/agent_real_evaluation_plan.py:packet`. Añadir exactamente dos LF (`\n\n`) y el siguiente texto, sin LF final; codificación UTF-8. No añadir otro mensaje, ID, expectativa, ejemplo del banco ni respuesta oficial. No utilizar el holdout para diseñar o ajustar el prompt.

```text
Codificación obligatoria:
- Las ocho claves siguen presentes. En clarify o abstain: indicator="", territory={"level":"","name":""}, periods=[], dimensions=[], operation="". No conserves datos parciales. En clarify: clarify_fields contiene todos y solo los campos esenciales no resueltos, del enum y sin duplicados; reason="". En abstain: clarify_fields=[]; reason es un valor no vacío del enum. En query: clarify_fields=[]; reason="".
- Usa el kind del perfil y dígitos ASCII. Formatos exactos de value: date AAAA-MM-DD (2001-02-03), month AAAA-MM (2001-02), quarter AAAA-Qn (2001-Q2, Q mayúscula y n de 1 a 4), year AAAA (2001). No emitas los marcadores literales, T, espacios ni formatos alternativos. Año 0001–9999 y calendario válido. Si el periodo es inequívoco, conviértelo a formato canónico; no inventes datos.
- Antes de emitir el JSON comprueba la rama, los vacíos por tipo y los periodos. No añadas explicación.
```

Motivación: explicitar la representación vacía de cada tipo y las dos claves obligatorias del territorio en cualquier salida terminal; cerrar la ambigüedad de formato de todos los periodos, no solo el trimestre. Los ejemplos de calendario son genéricos, no respuestas esperadas de preguntas piloto. Se mantienen las instrucciones originales de aclaración, abstención, dimensiones, orden de operandos y prohibición de invención. Añadido deliberadamente breve: **938 bytes UTF-8**, incluidos los dos LF, no una estimación de tokens ni de coste real.

SHA-256 del sufijo completo (incluidos dos LF iniciales, sin LF final): `c6667d727f96deec001171b14c536a7bb0d93f254b5f29461d9e8636fd33d7a9`.

Previsualización offline de paquetes candidatos, usando el mismo JSON canónico de `plan.digest`. No son hashes wire, ni permisos, ni pruebas de aceptación del proveedor.

| Caso | SHA-256 esperado del paquete candidato |
|---|---|
| Q01 | `11cf4cd255a2853762f965e676179c7847a055234da852fbdf61cb012aa9a45c` |
| Q17 | `8d991d192fc5f33f4be80a9dee6ecf44bd200fd3500d2eb31eee19217aceca22` |
| Q19 | `de23f7e0b0ee1214c72ea674278d1c9c8bc9387e59f451494355a281d9538a8a` |
| Q04 | `dc1902a43a6e73188ed7fc83f4af2f945406825f2e804f8c369b1fc4b675c9d6` |
| Q07 | `3fd8d8af2f9172573bb7b69b7c86f1b7830c17939cec6a4e4e704356ec46a1da` |
| Q10 | `74840eb45dc0a831b97e3eca6fa91af02a6f90c08c91213529f983f8b84c3cfd` |

Se han verificado localmente los 6 pins de la referencia y la proyección 6/6: el mensaje user, el schema, los roles y las claves de content son idénticos; solo se añade el sufijo al mensaje system y los seis hashes cambian. Python ejecutado con conexiones bloqueadas, sin ejecutar un LLM, MCP o ledger. Estos hashes son especificación de la variante diseñada; si el texto se modifica, revisar explícitamente el diseño y sus hashes, no regenerar los pins históricos.

## D1 — Diagnóstico posterior, acotado y no sensible

La validación y el oráculo originales mantienen el control. El resultado de `plan.review_proposal` es autoridad para `status`, `reason`, `contract_valid` y `semantic_match`. Solo tras `blocked` + `contract_valid=false` con `reason` exactamente `terminal_query_fields` o `period_format`, analizar de forma local la propuesta transitoria. Volver a pasar `parse_json` y `_check` con `sp.schema()`; si esto no resulta coherente con el código original, diagnóstico no disponible. El mecanismo **no** repara, reintenta, reenvía ni convierte un fallo en éxito.

Añadir al resultado offline candidato la clave `contract_diagnostic` con objeto de campos estrictamente fijados, versionados y no derivado del texto de error. Ejemplos sintéticos de formas permitidas:

```json
{"version":"0.1.0","status":"available","kind":"terminal_residue",
 "fields":["indicator","territory.name"]}
```

Para `terminal_query_fields`: comprobar rama terminal y devolver todas las posiciones residuales no vacías en orden fijo, sin sus valores. Lista cerrada: indicator, territory.level, territory.name, periods, dimensions, operation. Cantidad 1–6, sin duplicados. No deducir problemas posteriores de aclaración o abstención.

```json
{"version":"0.1.0","status":"available","kind":"period_format",
 "path":"periods.value","period_index":0,"period_kind":"quarter","category":"syntax"}
```

Para `period_format`: comprobar rama query y recorrer los periodos **en orden del array**, usando el tipo del perfil elegido, no el esperado por el banco. Reutilizar `sp.period_check(kind,value)` y señalar exclusivamente el primer incumplimiento confirmado; si el primer error es de otro tipo, o no se reproduce el rechazo, devolver no disponible. Separar `syntax` (patrón no canónico) de `calendar` (patrón correcto, calendario irrepresentable), mediante los mismos cuatro patrones fijos de `period_check`, usados **solo para clasificar un rechazo ya verificado**, con pruebas de paridad. `period_index` entero 0–11, `period_kind` uno de date, month, quarter, year, `path` fijo (no una ruta recibida del modelo). Ejemplos: Q mayúscula mal escrita → syntax; año 0000 con forma correcta → calendar. No registrar el valor, el indicador elegido ni el territorio.

Para códigos fuera de alcance, incluso `semantic_mismatch` o propuestas aceptadas, usar `{"version":"0.1.0","status":"not_applicable"}`. Ante incoherencia interna, excepción del diagnóstico o detalle fuera de su vocabulario, usar `{"version":"0.1.0","status":"unavailable"}`. Validar forma y cotas antes de retornar; no propagar mensajes de excepción ni valores de entrada, ni ocultar una excepción de la revisión original. Estado, código y dictamen originales nunca se alteran: un rechazo permanece rechazado aunque falte diagnóstico.

### Frontera de seguridad

- La propuesta cruda permanece transitoria; no guardarla, imprimirla, incorporarla al diagnóstico, enviar a proveedor, ni exponer mensajes de excepciones. Preservar `proposal_retained=false`. Solo enumeraciones, rutas estáticas, índices acotados y versión; no valores, texto libre, credenciales ni datos estadísticos.
- Mantener `plan_released=false`, `provider_response_verified=false`, `packet_binding_verified=false` y todos los indicadores de permisos detenidos.
- En A.5.4 el diagnóstico es local/offline, separado del ledger y del transporte. Una futura integración real de este detalle deberá ser revisada por separado; no insertar nuevos códigos en `journal.issues`, no variar `invalid_proposal_or_usage`, ni modificar la allowlist de transición de v12. El valor de `reason` ya establecido por el contrato sigue siendo el único código de rechazo original.

## Arquitectura candidata para A.5.4 (propuesta)

- Crear un módulo aislado `experiments/agent_semantic_candidate_v2.py`, VERSION 0.2.0, con solo generación de paquetes/inspección de manifiesto/revisión local/demo; sin importación de transporte, credenciales, contabilidad ni acceso al ledger y sin entrada de ejecución real. Restringir primero a `plan.PILOT` (seis IDs). Q13 y preguntas reservadas excluidas. Reusar `plan.verify_pins`, `plan.packet`, `plan.digest` y `plan.review_proposal` sin editar esas funciones.
- `candidate_packet(case)`: copia del original, ampliación única del system, hash nuevo de content. Metadatos versionados fuera de content: versión prompt/plan candidato, versión de contrato original, `baseline_packet_sha256` y hash candidato. No construir bytes POST. `review_candidate(case, raw)`: invoca el revisor original y conserva su dictamen; como aquel devuelve el hash esperado **original**, trasladarlo a `baseline_packet_sha256` y declarar explícitamente el hash del nuevo paquete en `expected_packet_sha256` (no prueba vinculación con una generación). Adjuntar D1 como dato adicional y versiones explícitas, sin alterar resultados históricos.
- Diagnostics 0.1.0 separado, por ejemplo `experiments/agent_semantic_contract_diagnostics.py` con función local llamada dentro de la envoltura candidata. No duplicar el validador u oráculo: solo clasificación auxiliar tras diagnóstico original. Registrar el hash de ambos ficheros nuevos externamente en el manifiesto/documentación una vez implementados, sin auto-pins circulares.
- Mantener `backend/agent/statistical_profiles.py`, `backend/agent/contracts.py`, banco, plan original, runner, ledger y tests históricos intactos. Conservar schema/response_format, modelo/ruta solicitados como metadatos de referencia y mismas restricciones; ningún permiso real se deriva del manifiesto.

## Gate A.5.4 — aceptación offline propuesta

| Grupo | Condición verificable |
|---|---|
| Integridad histórica | Pins 6/6 y seis hashes de paquete original coinciden con A.5.1; demos previos 13/13, 22/22 y 21/21 sin cambios. |
| Paquetes candidato | 6/6 hashes coinciden con la tabla P1; solo cambia el system por sufijo exacto; usuario, schema y roles iguales; se rechazan Q13 e IDs fuera del piloto. Sin expectativas, datos oficiales o metadatos externos en content. |
| Equivalencia de revisión | Repetir las 21 fixtures A.5.2 bajo el envoltorio candidato: 16 rechazos de contrato, 2 discrepancias y 3 concordancias, mismos códigos, dictamen, seguridad y flags. No confundir equivalencia de un mismo input sintético con rendimiento del nuevo prompt. |
| Detalle D1 | Todos los residuos simples/múltiples con paths exactos; abstención residual; cinco variantes trimestrales y fecha de otro perfil con categoría correcta; probar los 4 tipos de periodo, primer fallo entre varios y límites de índice; otros códigos sin diagnóstico específico. |
| Robustez y no filtración | Probar fallo deliberado del accesorio diagnóstico (unavailable, dictamen intacto); entrada canario no canónica de longitud válida y verificación de ausencia en JSON/stdout/stderr; cotas/allowlist y sin valores libres. Todos los flags y recuentos de red, LLM, MCP, POST, ledger y permiso en cero/falso. |
| Trazabilidad | Pruebas selectivas reproducibles con conexiones bloqueadas; resumen local y VPS; manifiesto candidato externo, versión y hashes; diff sin cambios funcionales originales. Suite completa solo si se justifica por alcance o regresión. |

Criterio de aceptación: cumplimiento de todos los grupos, sin nuevas inferencias. Diseñar la segunda serie en A.5.5 manteniendo fijas las seis preguntas, orden, schema, evaluador, condiciones del modelo y controles económicos; el sufijo será la única alteración del input y D1 solo observación. No se estimará la ganancia real de fiabilidad hasta ejecutar una segunda evaluación autorizada. Cualquier ejecución deberá tener permisos nuevos y un diseño económico separado compatible con el ledger final v12 cerrado (911544 nano-USD, reserva histórica 1500000, reserva nueva 0, sin sucesor). No reutilizar, resetear, migrar ni intervenir el ledger actual. D.4.5B (referencias oficiales/MCP) permanece pendiente y no se autoriza aquí.

A.5.3 entrega el diseño, la previsualización offline de paquetes y las condiciones de aceptación. No se han implementado ni probado todavía el envoltorio candidato o D1, ni se ha repetido la suite: es una revisión documental. El diseño fue aprobado el 2026-12-31 para iniciar A.5.4 exclusivamente offline.
