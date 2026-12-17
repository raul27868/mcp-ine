# F4.4D.4.5A.2 — Transporte real y autorización individual

Versión 0.1.0. Runner privado de evaluación semántica, sin MCP, sin cálculo
estadístico ni liberación de plan. Se reutilizan el núcleo de D.4.5A y el
transporte TLS verificado y control de metadatos de D.3.23. El responsable
autorizó avanzar desde el incremento anterior sin comunicar resultado VPS.

## Permiso individual y estado persistente

- Solo preguntas de desarrollo del piloto congelado: Q01/Q17/Q19/Q04/Q07/Q10.
  Se prepara **un único caso** por migración v10 → v11 (se recomienda Q01).
  No hay función para abrir un nuevo caso después del cierre; se revisará el
  resultado antes de diseñar otro permiso. No se toca Q13 ni el holdout.
- Migración local explícita, sin clave ni red. Verifica v10 cerrado con su
  resultado conocido de 28296 nano-USD, cinco etapas locales y cinco MCP,
  histórico total 621744, reserva antigua 1500000. Copia exclusiva y fsync.
  Conserva las diez series históricas, tablas de observaciones y diarios
  locales. Guarda caso, hash de paquete y hash de bytes en tabla protegida.
  Verifica las filas archivadas contra la copia v10 y la cadena previa.
- Gasto global siempre detenido. Una autorización interactiva de 180 s,
  distinta por caso, con las comprobaciones manuales de saldo, workspace,
  clave dedicada sin renovación, sin BYOK, autorrecarga, prestaciones de
  pago ni concurrencia. No acepta una autorización del décimo intento.
- Tres GET de metadatos iniciales, agregado exacto respecto al histórico;
  controles de modelo/ruta anunciados, tarifas y crédito. Ventana de 60 s,
  revalidación en el despacho. Reserva local de 1500000 nano-USD nueva,
  adicional a la reserva histórica de 1500000. Límites globales conservados.
- Un único POST al proveedor por permiso, marca durable anterior al despacho.
  No se permite repetir POST, incluso ante error de transporte o interrupción.
  No se envían las expectativas ni resultados oficiales. Sin MCP.
- Conciliación por ID de generación: hasta siete GET, reintentos únicamente
  tras 404, ventana de 90 s, margen de 30 s. La aceptación semántica por el
  oráculo y la conciliación económica son controles separados. No persiste
  salida cruda. Si no se puede conciliar, conserva la reserva y cierra.
- Auditoría agregada terminal con la misma clave en la ejecución y GET
  separado si es necesario. Si una propuesta concordante no tiene agregado
  exacto, estado awaiting_audit. La auditoría no autoriza continuar, no
  libera reservas, no demuestra ausencia de concurrencia. Recuperación
  terminal solo con ancla durable; sin POST ni reapertura.
- Persistencia privada del informe (ruta fija), sin credencial en reporte.

## Validación antes de inferencia real

Desde la raíz del repositorio en el VPS, usuario mcp-ine:

```bash
python3 -m unittest discover -s tests -p test_agent_semantic_live.py -v
python3 -m unittest discover -s tests -q
python3 -m experiments.agent_semantic_live --inspect
python3 -m backend.security.cli status
```

10 pruebas de integración nuevas con cadena histórica sintética: migración,
inmutabilidad, permisos previos o ajenos rechazados, bloqueo antes de clave,
coincidencia, desacuerdo semántico liquidado, metadatos denegados sin POST,
404 diferido, POST ambiguo, recuperación terminal, rechazo MCP y hashes.

Preparación individual solo tras validar pruebas y estado previo:

```bash
python3 -m experiments.agent_semantic_live --migrate Q01
# Escribe PREPARAR EVALUACION SEMANTICA SIN GASTO Q01
python3 -m experiments.agent_semantic_live --inspect
python3 -m backend.security.cli status
```

Esperado: schema_version 11, case Q01, scope fresh/stopped, 0 intentos POST
y MCP, spent=621744, reserved=1500000, query_reserved=0. Si falla, inspeccionar
sin repetir migración ni ejecutar. No se elimina copia ni reserva histórica.

## Ejecución posterior, solo con autorización específica

No ejecutar como parte de las pruebas anteriores. Tras revisión y autorización
individual, el comando previsto es
`python3 -m experiments.agent_semantic_live --execute Q01`.
Exige terminal interactiva y frase de autorización de Q01. No hay permiso
colectivo. Después del intento, inspeccionar, auditar y, si hay una reserva
nueva con ancla recuperable, usar --recover (terminal, GET-only). Nunca repetir
--execute. Informe en /opt/mcp-ine/private/f4-4d45a2/f4-4d3-results.json.

La prueba del esquema real, la ruta exacta, el límite preventivo de entrada,
los cargos adicionales y el máximo de factura siguen sin garantizarse.
El éxito sintético no prueba exactitud semántica general ni evidencia oficial.
No se ha accedido al VPS ni usado claves ni consumido crédito durante desarrollo.
