# F3.9.3C — Contratos LLM–Python–MCP

Diseño aprobado 2026-11-30. Ejemplos ilustrativos, no nuevos resultados ni esquemas ejecutables. Base [R-03–R-06, R-09–R-13, R-18–R-21](F3_BACKEND_REQUIREMENTS.md).

## Contratos
Cada salida del modelo se valida contra un esquema estricto, con campos requeridos, tipos, enumeraciones, límites y rechazo de propiedades desconocidas. La etapa, propietario y referencias se resuelven desde contexto Python, nunca por autoridad del LLM. No shell/eval/exec/URLs arbitrarias. Las instrucciones del usuario, de herramientas y del modelo son entradas no confiables.

| Intercambio | Campos conceptuales | Validación |
|---|---|---|
| Interpretación | intent, indicator, territory, period, dimensions, operation_queries | alcance, fechas, longitud, ambigüedad, términos hasta 15 |
| Selección operaciones | selected_operations[{candidate_ref,reason,table_queries}] | referencias vigentes, máximo 10 operaciones agrupadas |
| Selección tablas | selected_tables[{table_ref,reason}] | pertenencia a operación y adecuación temporal |
| Selección grupos | selected_groups[{table_ref,group_ref,value_queries}] | pertenencia a tabla; detectar dimensiones omitidas |
| Selección valores | selections[{table_ref,selected_values}] | referencias del grupo/tabla, objetos originales completos |
| Respuesta | evidencias/cálculos referenciados, texto explicativo, limitaciones | referencias existentes y cifras/fuentes renderizadas por Python |

Cada propuesta se registra con justificación; una referencia inexistente, de otra etapa o propietario, se rechaza antes del MCP. El modelo no genera tv finales. Esquemas concretos y validación de rechazo se desarrollarán en F4/F5.

## Ejemplo: Madrid, 1 de enero de 2025
Interpretación: población residente, comunidad autónoma Madrid, fecha 2025-01-01, edad y sexo totales. Términos: Estadística Continua de Población, ECP, población residente. El LLM propone op_001; Python lo resuelve en la operación 450 observada, después table_001 en 59238. Referencias ficticias de interfaz, IDs históricos, no autorizan reutilización real.

| Ref | Categoría | FK_Variable | Id |
|---|---|---|---|
| value_001 | Todas las edades | 356 | 15668 |
| value_002 | Madrid | 70 | 9009 |
| value_003 | Total de sexos | 18 | 451 |

Python construye pares del mismo objeto recuperado (no group_id ni FK inferida). Si falta un campo, recuperar paso 4 con det=0; si persiste, abstenerse. No sustituir automáticamente jerarquías ni equivalencias por nombre.

```json
{"params":{"requests":[{"table_id":"59238","tv":["356:15668","70:9009","18:451"],"date":"20250101:20250101"}],"det":2,"tip":"AM"}}
```

En ejecución real recuperar nuevamente IDs y verificar todas las dimensiones. Paso 2 agrupa operaciones; paso 4 y 5 agrupan hasta 20 peticiones según esquema; respetar límites descubiertos y lista cerrada de herramientas. nult prevalece sobre date según servidor; evitar enviar ambos; registrar periodo solicitado y aplicado. No periodo implica nult=1 explícito o documentado.

## Evidencia y respuesta
Ejemplo histórico EXP-001:

```json
{"evidence_id":"E001","indicator":"Población residente","territory":"Comunidad de Madrid","period":"2025-01-01","value":7113886,"unit":"Personas","scale_factor":"1E0","data_status":"Definitivo","source":{"operation_id":"450","operation_name":"Estadística Continua de Población","table_id":"59238","url":"https://www.ine.es/jaxiT3/Tabla.htm?t=59238","filters":["356:15668","70:9009","18:451"]}}
```

En el contrato real conservar también nombre de tabla, COD, metadatos de categoría, periodo aplicado y referencia a traza. Fecha, Periodo y Anyo no son equivalentes; T1 no se transforma en dato puntual. Tasas no implica porcentaje: validar denominador. No mezclar escalas/periodos ni sumar tasas. Cálculos permitidos: operandos referenciados, fórmula y redondeo explícitos, unidades compatibles, faltantes controlados. Cada cifra se inserta desde evidencia o cálculo validado; si la redacción introduce cifras no respaldadas, rechazarla o usar plantilla determinista. No afirmar verificación completa sin fuente. Resultados parciales y provisionalidad se muestran explícitamente. No extrapolar ni inventar datos.
