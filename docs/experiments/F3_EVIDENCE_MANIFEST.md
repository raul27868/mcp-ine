# F3.9.1 — Inventario de evidencias

Estado: inventario aceptado en F3.9.1, completada y validada por el responsable el 2026-11-30. Inventario obtenido por lectura local el 2026-11-30. Originales sin modificar ni copiar al repositorio.

## Alcance y referencias

La fuente indicada por el responsable es `exportaciones/`: contiene 17 exportaciones `ine-*.json`. Sus hashes coinciden individualmente con las copias localizadas inicialmente en descargas; se analizan una sola vez, usando `exportaciones/` como fuente canónica local. No se inspeccionaron contenidos de otros ficheros de descargas. Los originales están dentro del árbol local pero excluidos de Git; no se movieron ni modificaron. Los nombres corresponden a descargas, no a la fecha interna de exportación.

Todas las filas JSON comparten `official_commit=36cba9cd601a14de1853b8f3fa6a58d87f646609`, `explorer_version=0.1.0`, `sdk_version=2.3.0`, `initialization.protocolVersion=2025-11-25`, servidor `ine_mcp` con versión vacía. Estos valores aplican individualmente a las 17 filas; no se deducen del nombre del fichero.

## Sesiones

| Alias | session_id | Inicio UTC | Última exportación | Operaciones únicas | Llamadas estadísticas | Experimentos |
|---|---|---|---|---:|---:|---|
| S1 | `051a5258-8189-4740-8600-3ca6c69f4913` | 2026-11-30T09:56:33.200449+00:00 | ine-20261130-113740.json | 13 | 6 | EXP-001–002 |
| S2 | `c85d3971-ab48-4f97-a853-60d8453a1415` | 2026-11-30T12:38:07.455546+00:00 | ine-20261130-144434.json | 33 | 16 | EXP-003–006 y EXP-008 |
| S3 | `5ecd9687-4af9-4f27-9f00-92a1d6dc5102` | 2026-11-30T13:20:53.913011+00:00 | ine-20261130-142812.json | 21 | 10 | EXP-007; nombre ine-test comunicado |

Las referencias `S2/op33`, por ejemplo, usan el índice desde 1 dentro de `operations`, incluidos los registros de protocolo. En un JSON, equivale a `operations[32]`. Las etiquetas de experimentos se asignan por argumentos y orden; los JSON no contienen un campo de experimento. Dos sesiones principales y una sesión de control no prueban por sí solas aislamiento concurrente de usuarios.

## Ficheros JSON acumulativos

| ID | Nombre | Bytes | SHA-256 | Sesión | saved_at_utc | Operaciones | Calls | Contenido |
|---|---|---:|---|---|---|---:|---:|---|
| E01 | ine-20261130-112215.json | 526120 | `45daf9350b83499643bd2111b493e55a37389e9c7814770b62882642b774c9bb` | S1 | 2026-11-30T10:16:54.873574+00:00 | 7 | 3 | EXP-001 parcial |
| E02 | ine-20261130-113242.json | 568912 | `d99ec1c17ce2b7061af27afe7f3f9f1772f3fd62efde16e2cd65ce9f1fd45347` | S1 | 2026-11-30T10:32:26.916325+00:00 | 9 | 4 | EXP-001 parcial |
| E03 | ine-20261130-113508.json | 614408 | `44e1a5fa3bdc946f854528e6af570b76ccd296df350413b91290ff8b4bf0f289` | S1 | 2026-11-30T10:34:49.616717+00:00 | 11 | 5 | EXP-001 |
| E04 | ine-20261130-113740.json | 669996 | `746669d7ba20323adf2f89b597cedbdfcd35b0e638f9ebd14e26369145e25b52` | S1 | 2026-11-30T10:37:14.615948+00:00 | 13 | 6 | EXP-001–002 |
| E05 | ine-20261130-140726.json | 416367 | `87716d3463e4c15cdc529440c9c5e344a20f357173d7cc2ac7d4b0d3c90cd970` | S2 | 2026-11-30T13:06:58.612318+00:00 | 9 | 4 | Preparación EXP-003 |
| E06 | ine-20261130-140937.json | 471765 | `2a55755b6c5ae19b0a548f9cd192c24224551a2cd77fa7007d6d1fcf7b3f86c4` | S2 | 2026-11-30T13:09:29.026608+00:00 | 11 | 5 | EXP-003 |
| E07 | ine-20261130-141126.json | 541871 | `6702eb433d2e314e58253ed0f3fa47d238366327487d2d3b52573a17dbabf9b8` | S2 | 2026-11-30T13:11:15.638349+00:00 | 13 | 6 | EXP-003–004 |
| E08 | ine-20261130-141337.json | 587533 | `b4d4ded7557bc285da8afa9ed59847dd5ef84b56672295e78cc611f12e451e21` | S2 | 2026-11-30T13:13:28.245103+00:00 | 15 | 7 | EXP-003–005 |
| E09 | ine-20261130-141609.json | 753530 | `2a83527e24878263a8f0f8daadb31f24276f255832986b541b9a6aa0569bb34c` | S2 | 2026-11-30T13:16:01.436387+00:00 | 23 | 11 | EXP-003–006 |
| E10 | ine-20261130-142517.json | 313692 | `8996bec31f96d6187a6d20124bdd36ed256d7a794653a7f645dc46c490f52e53` | S3 | 2026-11-30T13:25:06.414585+00:00 | 13 | 6 | EXP-007 parcial (hasta D y repeticiones de C) |
| E11 | ine-20261130-142812.json | 472705 | `7aa4bc77591ad220822bc3175b69d303e7713000f73554e3cefe1e1f0a62d3f9` | S3 | 2026-11-30T13:28:03.803224+00:00 | 21 | 10 | EXP-007 A–H ratificados |
| E12 | ine-20261130-143125.json | 980934 | `6a9991444a42782b2be185acc42d30d6b7e3ee5ebc3b5cd06eb6e0d9f9b8017e` | S2 | 2026-11-30T13:31:09.699901+00:00 | 25 | 12 | EXP-003–006; EXP-008 parcial |
| E13 | ine-20261130-143449.json | 1201249 | `c9607abf22990358044cf25f9e6077fa3c03d38caab7630d47db63238ffa366b` | S2 | 2026-11-30T13:34:40.960681+00:00 | 27 | 13 | EXP-003–006; EXP-008 parcial |
| E14 | ine-20261130-143643.json | 1241781 | `9dd5a732adee54d08100a9fbb2f0d60f0d975a99f0ae78697abe79e9e3a542cd` | S2 | 2026-11-30T13:36:36.925365+00:00 | 29 | 14 | EXP-003–006; EXP-008 parcial |
| E15 | ine-20261130-143832.json | 1288774 | `5aac38460e777b44f779036f6a59a7c69ddabb4f2ccaabb21415d9c42f7db609` | S2 | 2026-11-30T13:38:23.803745+00:00 | 31 | 15 | EXP-003–006; EXP-008 parcial |
| E16 | ine-20261130-144103.json | 1288774 | `37862389a099dde806585b23745f532c5c8eb9d12bb9e53428f2ee0cdbaf4c69` | S2 | 2026-11-30T13:40:53.471376+00:00 | 31 | 15 | EXP-003–006; EXP-008 parcial |
| E17 | ine-20261130-144434.json | 1340544 | `7281889db63ac7265af265fa36a653783ade01e23dd2ff084a3131c65b32c654` | S2 | 2026-11-30T13:44:25.350211+00:00 | 33 | 16 | EXP-003–006; EXP-008 completo |

Volumen total de originales: **13.278.955 bytes**. Las 321 operaciones y 152 llamadas sumadas entre ficheros incluyen repeticiones por exportación: no usarlas como denominador experimental. Tras comparar los prefijos de cada sesión quedan **67 operaciones y 32 llamadas únicas**. Hay 254 operaciones repetidas entre exportaciones, incluidas 120 llamadas estadísticas repetidas. E15 y E16 contienen las mismas 31 operaciones; difieren en `saved_at_utc` y por ello en el hash del fichero.

## Material auxiliar local

| Referencia | Nombre | Bytes | SHA-256 | Alcance |
|---|---|---:|---|---|
| T1 | TEMP/info.txt | 45023 | `c2eb66dfb72f84362623b07f5cf71decf0faf5fbdd592d2204b1bd7458bd4cf2` | Transcripción de info, tools, resources, schema y read; no exportación de operaciones estadísticas |
| T2 | TEMP/AYUDA.txt | 1526 | `3bf50a77d64c72a44e25d4d806f43a789bc39ebdfe7e525b87a187cab19de82b` | Notas privadas de operación y tmux; contiene referencias de infraestructura que no se reproducen |

T1: seis bloques JSON completos, líneas 2–37 (info), 39–51 (resources), 56–646 (cinco herramientas), 648–660 (resources repetido), 662–716 (schema), 718–731 (read). Sesión `5db45048-88bf-4222-a60e-d7d5a53c7820`, distinta de S1–S3; no se le atribuyen experimentos. No incluye fecha de exportación ni `operations`, por lo que su número de operaciones registradas es **no disponible**, no cero. Confirma Explorer 0.1.0, SDK 2.3.0, el mismo commit/protocolo y servidor. T2 no identifica sesión, versión, commit ni fecha de exportación: no disponibles. Los ficheros auxiliares permanecen privados en TEMP, sin modificación.

## Protección y carencias

Los JSON contienen consultas estadísticas, IDs de sesión y grandes instrucciones/catálogos del servidor. El examen del contenido relevante no identificó credenciales; esto no es una certificación exhaustiva de ausencia de secretos. No publicar los originales sin revisión humana. T2 contiene datos operativos de infraestructura y debe seguir privado. `exportaciones/` y `TEMP/` quedan excluidos; también los nombres de exportación `ine-*.json` y `session-*.json`, además de `experiments/results/*` salvo `.gitkeep`. El manifiesto y los derivados documentales seleccionados sí son versionables.

El responsable ha ratificado las etiquetas A–H, contrastadas con S3, y adoptado el catálogo oficial F3F-001–F3F-036 sin exigir reconstrucción de H-001–H-048. Su comunicación del 2026-11-30 aporta las validaciones manuales de persistencia, navegación tmux, flechas y descarga descritas en el [informe](F3_MCP_EVALUATION.md); no se presentan como nuevos ficheros de evidencia ni datos deducidos de los JSON. Las pruebas sistemáticas de memoria, concurrencia, ciclo de vida y cierre se aplazan a F4 como limitación aceptada; no hay mediciones nuevas de memoria/PID/cierre ni una versión de servidor no vacía. Todos los JSON tienen `closed_at_utc=null`: son instantáneas abiertas y no acreditan el cierre del subproceso. Python 3.12.3, stdio/VPS y ausencia de modificaciones/gasto proceden del contexto comunicado, no de campos añadidos al inventario.

## Reproducción

```bash
python3 docs/experiments/analyze_evidence.py ./exportaciones > /tmp/f3-analysis.json
```

Comparar `files` con esta tabla y `counts` con el [informe](F3_MCP_EVALUATION.md). El analizador comprueba igualdad de prefijos/metadatos y de canales de respuesta, y falla ante divergencias; no verifica la autenticidad remota de los originales. Conservar su salida fuera de Git. No hace llamadas MCP ni de red.
