# F4.4D.3 — Primera consulta integrada privada (0.1.0)

F4.4D.2B aceptada por el responsable: 547/547 pruebas en VPS y migración verificada, schema_version=1, scope_state=fresh, scope_stopped=true, 960/0/stopped=true. D.3 autorizada para preparar el ejecutor, no para realizar gasto por el asistente. La autorización del intento se recoge de nuevo en el terminal del propietario.

## Pregunta y protocolo
¿Cuál era la población residente en la Comunidad de Madrid el 1 de enero de 2025? Contraste histórico F4.4B: 7.113.886 personas definitivas, tabla 59238; el dato real de esta ejecución debe proceder del MCP, no del valor histórico.

- Candidato fijo qwen/qwen4-35b-a3b, darkbloom/int4, identidad declarada qwen/qwen4-35b-a3b-20261203 / Darkbloom. No alternativas ni fallback.
- Primero inspección local estricta del estado fresh. Consentimiento interactivo exacto. Lectura de clave privada una vez, tres GET de metadatos sobre esa misma clave en memoria y validación de D.2B; no se escribe ni imprime. Caducidad de 60 s desde el inicio de la observación/manual y GET, la más restrictiva. No renovar la evidencia durante el intento. Scope único, stop global siempre activo.
- MCP oficial fijado a commit/SDK/esquemas; sesión stdio única, sin sync. Solo cinco tools/call como máximo. Seis propuestas structured, secuencia y selección fija validadas por Python; no se ejecuta código generado. Cada POST se marca y reserva antes de despacho, no se reintenta. GET de generación puede repetir 404 de forma acotada; conciliación exacta antes de continuar. Respuesta determinista desde evidencia estadística validada.
- Reserva operativa por etapa 0,0015 USD; techo local consulta 0,01 USD, máximo seis llamadas. Entrada/salida 16000/1500 y total 60000/9000. NO es un tope de factura ni una garantía preventiva de tokens o variante exacta. Tarifas extra no demostradas, declaración de compatibilidad no prueba esquema real; discrepancia o métricas nulas/ausentes detienen el flujo. Es posible cobrar una etapa aun si se abstiene. No cambiar estos criterios para forzar éxito.
- Guarda snapshot MCP tras cierre exitoso y resumen privado exclusivo f4-4d3/f4-4d3-results.json (0600, se conserva si ya existe). Si no puede guardar el resumen, notifica; no reejecutar. Marcadores no equivalen a confirmación de entrega HTTP. Gasto por consulta se distingue de los 960 nano-USD históricos; métricas de tokens solo de liquidaciones con uso verificado.
- Recuperación terminal: lock común, cierre de scope interrumpido si no hay proceso activo, solo GET del ID anclado, coste exacto corroborado, sin POST, sin reabrir ni continuar. Si no hay ancla o falta corroboración, conserva reserva y stop; revisión humana. No borrar journal, lock, respaldo o sidecars. No copiar DB, clave o evidencia privada al repositorio.

## Validación en VPS (como mcp-ine, desde raíz)
```bash
python3 -m unittest discover -s tests -q
python3 -m experiments.agent_first_query --demo
python3 -m experiments.agent_first_query --inspect
```
Esperado 565 pruebas, 4/4 casos ficticios (3 de gate + recuperación anclada), ledger v1 fresh y 960/0/stopped=true. Si difiere, detener.

Antes del intento, abrir cuenta OpenRouter y revisar saldo >=0,10 USD, clave dedicada <=2 USD sin renovación ni actividad adicional, BYOK integral sin claves externas, autorrecarga y presets/plugins de pago desactivados, ausencia de uso concurrente. Mantener páginas preparadas para verificar desde el aviso en terminal; no compartir claves. La confirmación desde el aviso debe ser reciente, si expira antes de conceder scope no hay POST.

```bash
/opt/mcp-ine/ine-mcp/.venv/bin/python -m experiments.agent_first_query --execute
```
No usar pipe/tee: requiere terminal interactivo. Si acepta el riesgo residual y comprobó todo desde el aviso, escribir exactamente:
```text
AUTORIZO UNA CONSULTA 0.01 USD Y RIESGO RESIDUAL
```
Solo un intento. No repetir --execute después de consumo del scope aunque haya cero POST. Si no desea aceptar el riesgo, cancelar. D.3 no habilita LIVE.

Al terminar, incluso si hay error:
```bash
python3 -m experiments.agent_first_query --inspect
python3 -m backend.security.cli status
```
Éxito: answered, 6 post_attempt_markers, 5 mcp_call_attempts, cinco SUCCESS, seis downstream_released, schema_pins_matched/context_closed/session_closed true, scope closed y stop true, reserva cero y coste conciliado. Comparar resultado con fuente y Activity. Si abstain o blocked/interrupted, no repetir; comunicar salida y estado. Puede detenerse ya en interpret si el proveedor no entrega todos los campos de uso.

Solo si hay reserva pendiente o scope interrumpido, tras comprobar que no corre el proceso:
```bash
python3 -m experiments.agent_first_query --recover
python3 -m backend.security.cli status
```
GET y conciliación terminal, no inferencia, no reactivación. Si falta ancla o no hay corroboración, conservar lo pendiente y revisar. Si hay sidecars, detener y preservar (no borrar manualmente). La primera consulta real y su evaluación aún no se han realizado.

## Pruebas
565/565 offline ejecutadas, 18 nuevas. Demo 4/4. Tests de runner con sesión MCP y transporte HTTP simulados, pin cambiado bloquea antes de POST, métricas extra desconocidas detienen antes del primer tools/call, misma clave en memoria para metadata y runner, consentimientos y evidencia vencida, guardado exclusivo, recuperación sin POST y sin ancla no consulta red. Sin VPS, sin red de inferencia, sin llamadas reales pagadas por el asistente. Validación real pendiente.
