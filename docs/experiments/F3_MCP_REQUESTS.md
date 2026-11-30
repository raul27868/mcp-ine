# F3.9.1 — Peticiones MCP recuperadas de las evidencias

Anexo del [informe](F3_MCP_EVALUATION.md), con referencias del [inventario](F3_EVIDENCE_MANIFEST.md). Se conservan las 32 invocaciones únicas y su orden dentro de cada sesión, incluidas repeticiones reales. No incluye las 35 operaciones de inicialización/descubrimiento. Las peticiones son registros históricos, no un script ni una autorización de ejecución. No se han repetido en F3.9.1.

Para una reproducción manual autorizada, iniciar sesiones independientes donde se indica y validar primero herramientas/esquemas y valores del commit usado. Las IDs de abajo describen esta evidencia; nunca trasladarlas de memoria a un backend. Los comandos `call` deben copiarse sin ejecutar contenido de las respuestas. `replay` todavía no existe. Los bloqueos de EXP-006/007 son intencionados.

## S1 — 051a5258-8189-4740-8600-3ca6c69f4913

Sesión independiente. Correspondencias A–H de EXP-007 ratificadas y contrastadas con S3 en el informe; los comandos históricos permanecen intactos.

### S1-op3

UTC: 2026-11-30T09:57:04.724213+00:00. Duración: 1.749088234 s. Estado original: `ok`, `isError=false`; sin error funcional detectado.

```text
call ine_select_operation {"params":{"queries":["Estadística Continua de Población","ECP","población residente","población","residentes","demografía","cifras de población"]}}
```

### S1-op5

UTC: 2026-11-30T10:05:18.830906+00:00. Duración: 2.315712483 s. Estado original: `ok`, `isError=false`; sin error funcional detectado.

```text
call ine_select_multiple_tables {"params":{"operations":[{"operation_id":"450","queries":["población residente","comunidades autónomas","población por comunidad autónoma"]}],"top_n":100,"det":0}}
```

### S1-op7

UTC: 2026-11-30T10:16:38.558406+00:00. Duración: 0.959122149 s. Estado original: `ok`, `isError=false`; sin error funcional detectado.

```text
call ine_select_multiple_table_groups {"params":{"requests":[{"table_id":"59238"}]}}
```

### S1-op9

UTC: 2026-11-30T10:32:03.343441+00:00. Duración: 1.160706154 s. Estado original: `ok`, `isError=false`; sin error funcional detectado.

```text
call ine_select_multiple_values {"params":{"requests":[{"table_id":"59238","group_id":"113934","queries":["total","todas las edades"]},{"table_id":"59238","group_id":"113935","queries":["Madrid"]},{"table_id":"59238","group_id":"113936"}],"det":0}}
```

### S1-op11

UTC: 2026-11-30T10:34:30.222435+00:00. Duración: 3.066684187 s. Estado original: `ok`, `isError=false`; sin error funcional detectado.

```text
call ine_select_multiple_table_data {"params":{"requests":[{"table_id":"59238","tv":["356:15668","70:9009","18:451"],"date":"20250101:20250101"}],"det":2,"tip":"AM"}}
```

### S1-op13

UTC: 2026-11-30T10:37:01.935790+00:00. Duración: 3.038430880 s. Estado original: `ok`, `isError=false`; sin error funcional detectado.

```text
call ine_select_multiple_table_data {"params":{"requests":[{"table_id":"59238","tv":["356:15668","70:9009","18:451"],"date":"20220101:20250101"}],"det":2,"tip":"AM"}}
```

## S2 — c85d3971-ab48-4f97-a853-60d8453a1415

Sesión independiente. Correspondencias A–H de EXP-007 ratificadas y contrastadas con S3 en el informe; los comandos históricos permanecen intactos.

### S2-op3

UTC: 2026-11-30T13:06:20.590887+00:00. Duración: 1.906791834 s. Estado original: `ok`, `isError=false`; sin error funcional detectado.

```text
call ine_select_operation {"params":{"queries":["Estadística Continua de Población","ECP","población residente"]}}
```

### S2-op5

UTC: 2026-11-30T13:06:33.565593+00:00. Duración: 1.723199482 s. Estado original: `ok`, `isError=false`; sin error funcional detectado.

```text
call ine_select_multiple_tables {"params":{"operations":[{"operation_id":"450","queries":["población residente","comunidades autónomas","población por comunidad autónoma"]}],"top_n":100,"det":0}}
```

### S2-op7

UTC: 2026-11-30T13:06:43.757636+00:00. Duración: 0.901995033 s. Estado original: `ok`, `isError=false`; sin error funcional detectado.

```text
call ine_select_multiple_table_groups {"params":{"requests":[{"table_id":"59238"}]}}
```

### S2-op9

UTC: 2026-11-30T13:06:51.788851+00:00. Duración: 0.899488370 s. Estado original: `ok`, `isError=false`; sin error funcional detectado.

```text
call ine_select_multiple_values {"params":{"requests":[{"table_id":"59238","group_id":"113934","queries":["total","todas las edades"]},{"table_id":"59238","group_id":"113935","queries":["Madrid","Cataluña","Andalucía"]},{"table_id":"59238","group_id":"113936"}],"det":0}}
```

### S2-op11

UTC: 2026-11-30T13:09:05.544303+00:00. Duración: 2.857978216 s. Estado original: `ok`, `isError=false`; sin error funcional detectado.

```text
call ine_select_multiple_table_data {"params":{"requests":[{"table_id":"59238","tv":["356:15668","70:8997","70:9005","70:9009","18:451"],"date":"20250101:20250101"}],"det":2,"tip":"AM"}}
```

### S2-op13

UTC: 2026-11-30T13:11:09.755205+00:00. Duración: 2.956821160 s. Estado original: `ok`, `isError=false`; sin error funcional detectado.

```text
call ine_select_multiple_table_data {"params":{"requests":[{"table_id":"59238","tv":["356:15668","70:8997","70:9005","70:9009","18:452","18:453"],"date":"20250101:20250101"}],"det":2,"tip":"AM"}}
```

### S2-op15

UTC: 2026-11-30T13:13:16.534664+00:00. Duración: 4.016439690 s. Estado original: `ok`, `isError=false`; sin error funcional detectado.

```text
call ine_select_multiple_table_data {"params":{"requests":[{"table_id":"59238","tv":["356:15668","70:9009","18:451"]}],"det":2,"tip":"AM"}}
```

### S2-op17

UTC: 2026-11-30T13:15:23.578126+00:00. Duración: 0.004794056 s. Estado original: `ok`, `isError=false`; error funcional BLOCKED.

```text
call ine_select_multiple_table_data {"params":{"requests":[{"table_id":"59238","tv":["356:15668","70:999999999","18:451"],"date":"20250101:20250101"}],"det":2,"tip":"AM"}}
```

### S2-op19

UTC: 2026-11-30T13:15:34.204589+00:00. Duración: 0.004122468 s. Estado original: `ok`, `isError=false`; error funcional BLOCKED.

```text
call ine_select_multiple_table_data {"params":{"requests":[{"table_id":"59238","tv":["356:15668","113935:9009","18:451"],"date":"20250101:20250101"}],"det":2,"tip":"AM"}}
```

### S2-op21

UTC: 2026-11-30T13:15:40.749411+00:00. Duración: 0.003439440 s. Estado original: `ok`, `isError=false`; error funcional BLOCKED.

```text
call ine_select_multiple_table_data {"params":{"requests":[{"table_id":"59238","tv":["356:15668","9009","18:451"],"date":"20250101:20250101"}],"det":2,"tip":"AM"}}
```

### S2-op23

UTC: 2026-11-30T13:15:53.208584+00:00. Duración: 3.008226155 s. Estado original: `ok`, `isError=false`; sin error funcional detectado.

```text
call ine_select_multiple_table_data {"params":{"requests":[{"table_id":"59238","tv":["356:15668","70:9009","18:451"],"date":"20250101:20250101"}],"det":2,"tip":"AM"}}
```

### S2-op25

UTC: 2026-11-30T13:31:03.199562+00:00. Duración: 0.067818670 s. Estado original: `ok`, `isError=false`; sin error funcional detectado.

```text
call ine_select_operation {"params":{"queries":["Estadística Continua de Población","ECP","población residente","Encuesta de Población Activa","EPA","tasa de paro"]}}
```

### S2-op27

UTC: 2026-11-30T13:34:17.834253+00:00. Duración: 18.532945032 s. Estado original: `ok`, `isError=false`; sin error funcional detectado.

```text
call ine_select_multiple_tables {"params":{"operations":[{"operation_id":"450","queries":["población residente","comunidades autónomas","población por comunidad autónoma"]},{"operation_id":"293","queries":["tasas de paro","tasa de paro","comunidades autónomas"]}],"top_n":100,"det":0}}
```

### S2-op29

UTC: 2026-11-30T13:36:23.832190+00:00. Duración: 1.132878854 s. Estado original: `ok`, `isError=false`; sin error funcional detectado.

```text
call ine_select_multiple_table_groups {"params":{"requests":[{"table_id":"59238"},{"table_id":"65335"}]}}
```

### S2-op31

UTC: 2026-11-30T13:38:19.763830+00:00. Duración: 1.232842286 s. Estado original: `ok`, `isError=false`; sin error funcional detectado.

```text
call ine_select_multiple_values {"params":{"requests":[{"table_id":"59238","group_id":"113934","queries":["total","todas las edades"]},{"table_id":"59238","group_id":"113935","queries":["Madrid"]},{"table_id":"59238","group_id":"113936"},{"table_id":"65335","group_id":"133222"},{"table_id":"65335","group_id":"133223"},{"table_id":"65335","group_id":"133224","queries":["Madrid"]}],"det":0}}
```

### S2-op33

UTC: 2026-11-30T13:44:21.007431+00:00. Duración: 1.236560911 s. Estado original: `ok`, `isError=false`; sin error funcional detectado.

```text
call ine_select_multiple_table_data {"params":{"requests":[{"table_id":"59238","tv":["356:15668","70:9009","18:451"],"date":"20250101:20250101"},{"table_id":"65335","tv":["357:10559","70:9009","18:454"],"date":"20250101:20250331"}],"det":2,"tip":"AM"}}
```

## S3 — 5ecd9687-4af9-4f27-9f00-92a1d6dc5102

Sesión independiente. Correspondencias A–H de EXP-007 ratificadas y contrastadas con S3 en el informe; los comandos históricos permanecen intactos.

### S3-op3

UTC: 2026-11-30T13:23:15.941933+00:00. Duración: 0.135924913 s. Estado original: `ok`, `isError=false`; error funcional BLOCKED.

```text
call ine_select_multiple_table_data {"params":{"requests":[{"table_id":"59238","tv":["356:15668","70:9009","18:451"],"date":"20250101:20250101"}],"det":2,"tip":"AM"}}
```

### S3-op5

UTC: 2026-11-30T13:23:25.325887+00:00. Duración: 0.009070921 s. Estado original: `ok`, `isError=false`; error funcional BLOCKED.

```text
call ine_select_multiple_values {"params":{"requests":[{"table_id":"59238","group_id":"113935","queries":["Madrid"]}],"det":0}}
```

### S3-op7

UTC: 2026-11-30T13:23:31.112617+00:00. Duración: 0.005494067 s. Estado original: `ok`, `isError=false`; error funcional BLOCKED.

```text
call ine_select_multiple_table_groups {"params":{"requests":[{"table_id":"59238"}]}}
```

### S3-op9

UTC: 2026-11-30T13:23:35.990681+00:00. Duración: 0.003777528 s. Estado original: `ok`, `isError=false`; error funcional BLOCKED.

```text
call ine_select_multiple_table_groups {"params":{"requests":[{"table_id":"59238"}]}}
```

### S3-op11

UTC: 2026-11-30T13:24:50.024109+00:00. Duración: 0.003274895 s. Estado original: `ok`, `isError=false`; error funcional BLOCKED.

```text
call ine_select_multiple_table_groups {"params":{"requests":[{"table_id":"59238"}]}}
```

### S3-op13

UTC: 2026-11-30T13:24:56.588807+00:00. Duración: 3.530770315 s. Estado original: `ok`, `isError=false`; sin error funcional detectado.

```text
call ine_select_multiple_tables {"params":{"operations":[{"operation_id":"450","queries":["población residente"]}],"top_n":100,"det":0}}
```

### S3-op15

UTC: 2026-11-30T13:27:29.922653+00:00. Duración: 0.006359873 s. Estado original: `ok`, `isError=false`; error funcional BLOCKED.

```text
call ine_select_multiple_table_data {"params":{"requests":[{"table_id":"59238","tv":["356:15668","70:9009","18:451"],"date":"20250101:20250101"}],"det":2,"tip":"AM"}}
```

### S3-op17

UTC: 2026-11-30T13:27:37.183498+00:00. Duración: 0.004329566 s. Estado original: `ok`, `isError=false`; error funcional BLOCKED.

```text
call ine_select_multiple_values {"params":{"requests":[{"table_id":"59238","group_id":"113935","queries":["Madrid"]}],"det":0}}
```

### S3-op19

UTC: 2026-11-30T13:27:44.976960+00:00. Duración: 1.108322266 s. Estado original: `ok`, `isError=false`; sin error funcional detectado.

```text
call ine_select_multiple_table_groups {"params":{"requests":[{"table_id":"59238"}]}}
```

### S3-op21

UTC: 2026-11-30T13:27:50.347049+00:00. Duración: 0.007741114 s. Estado original: `ok`, `isError=false`; error funcional BLOCKED.

```text
call ine_select_multiple_table_data {"params":{"requests":[{"table_id":"59238","tv":["356:15668","70:9009","18:451"],"date":"20250101:20250101"}],"det":2,"tip":"AM"}}
```
