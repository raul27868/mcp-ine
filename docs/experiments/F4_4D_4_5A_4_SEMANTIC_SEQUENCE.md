# F4.4D.4.5A.3 — Cierre de Q01 real

Validado por el responsable en VPS (1053 pruebas, todas superadas; v11).
Q01: 1 POST, 0 MCP, contrato válido y coincidencia semántica. Coste confirmado
51360 nano-USD, total histórico 673104, reserva histórica incierta 1500000.
Dos GET de generación 404 y un tercero 200; el agregado inicialmente
desfasado se concilió posteriormente con GET terminal exacto (delta 0).
Scope cerrado, sin nueva autorización ni liberación de la reserva histórica.
La evaluación verifica la intención, no una nueva respuesta estadística.

# F4.4D.4.5A.4 — Permisos individuales sucesivos

Versión 0.1.0, ledger v12. Se mantiene la secuencia congelada del piloto:
Q01 (ya evaluada), Q17 (aclaración), Q19 (abstención), Q04, Q07 y Q10
(intenciones de consulta directa). Q13 derivada y holdout excluidos.
No se permite saltar, repetir ni abrir un caso concurrente, ni permisos
colectivos. Se detiene la secuencia ante desacuerdo semántico, fallo,
coste incierto o pendiente; requiere revisión expresa antes de modificar
la política. No se repite el POST ni siquiera tras fallo o interrupción.

## Transición

- Caso previo cerrado, un único intento marcado, liquidación exacta y
  propuesta semántica aceptada, sin reserva nueva pendiente. Q01 se ancla
  específicamente al gasto confirmado observado (673104 nano-USD).
- Confirmación separada para preparar el siguiente caso. Solo GET de clave
  para auditoría exacta en ese momento; en producción no admite auditorías
  fixture inyectadas. No llama a completions ni MCP.
- Bajo el mismo bloqueo exclusivo, copia privada, verificada y sincronizada
  del ledger previo; archivo inmutable del diario, observación, binding,
  scope y diarios locales. Guarda transición auditada, hash de copia,
  identidad de caso previo y agregado. Nunca elimina el histórico.
- Estado fresco y detenido con nuevo binding. v12 permanece en sucesivas
  transiciones; no admite v11 ni otro caso para ejecución de v12.
- Verificación de cadena contra las copias anteriores, modelo global
  detenido, reserva histórica conservada, rechazo de generaciones previas,
  comprobación de hashes congelados. Informe de casos archivados y estado
  semántico/coste local; auditoría registrada al preparar el sucesor.
- Nueva autorización interactiva por caso, mismo transporte, controles de
  metadatos exactos iniciales, una reserva local 1500000 nano-USD y máximo
  de 1 POST, 0 MCP. Cierre obligatorio; auditoría terminal GET y recuperación
  terminal con ancla. Sin inferencia colectiva ni liberación de plan.
- Si POST o recuperación no permiten demostrar éxito semántico y económico,
  no se prepara otro caso. La auditoría exacta no acredita ausencia de
  concurrencia, ruta exacta, límite preventivo del prompt o factura máxima.

## Validación en VPS

```bash
python3 -m unittest discover -s tests -p test_agent_semantic_sequence.py -v
python3 -m unittest discover -s tests -q
python3 -m experiments.agent_semantic_sequence --inspect
python3 -m backend.security.cli status
```

Antes de preparar Q17, v11 cerrado, Q01, spent=673104, reserved=1500000,
query_reserved=0, stopped=true. No ejecutar de nuevo Q01.

```bash
python3 -m experiments.agent_semantic_sequence --prepare Q17
# PREPARAR SIGUIENTE EVALUACION SIN GASTO Q17
python3 -m experiments.agent_semantic_sequence --inspect
python3 -m backend.security.cli status
```

Se realiza un GET de clave (sin POST de inferencia). Ante discrepancia
agregada, no prepara el nuevo caso. Resultado esperado: v12 Q17 fresco,
archived_cases=[Q01], spent=673104, reserved=1500000, query_reserved=0,
0 POST, 0 MCP, stopped=true. Una copia fallida queda para diagnóstico;
no eliminar manualmente ni repetir a ciegas.

Tras validar y autorizar explícitamente el caso Q17 en otra interacción,
`python3 -m experiments.agent_semantic_sequence --execute Q17` será el
comando previsto. La pregunta «¿Cuál es el paro en Madrid?» se evalúa
contra el resultado de aclaración, sin contestar con cifras ni MCP.
Después, --inspect, --audit y estado del ledger. La salida privada por caso
se guarda bajo /opt/mcp-ine/private/f4-4d45a4-q17/f4-4d3-results.json.
Los demás casos usan su nombre fijo y el mismo protocolo, uno a uno.

Pruebas offline con historial sintético, no se ha ejecutado inferencia ni
migración real, auditado la clave ni accedido al VPS durante desarrollo.
