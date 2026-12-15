# F4.3B — Referencias contextuales y filtros (0.1.0, offline)

El responsable proporciona F4.3A 314/314 pruebas VPS, demo 12 válidas/6 rechazadas, 0 red/MCP y ledger intacto (960 nano-USD, reserva cero, detenido). Queda validada A y se continúa F4.3 offline autorizado al cierre F4.2.

## Implementación
backend/agent/context.py mantiene una consulta serial en memoria con propietario, ID de consulta, nonce privado de instancia, revisión y etapa. Un Scope emitido por Python vincula la respuesta al contexto exacto y no se obtiene del LLM. Cada transición incrementa revisión; se rechazan scopes de otro contexto, antiguos o de etapa no preparada. Las referencias op/table/group/value/evidence/calc se generan en Python con contador único por proceso, hasta 8 dígitos, sin reutilizar al cerrar la instancia. No se conserva contexto entre procesos ni se promete aislamiento concurrente; futura integración deberá asociar el scope a la solicitud original, no recrearlo para una respuesta retrasada.

La etapa de carga exige proyecciones completas y no vacías (hasta 500 candidatas), suministradas exclusivamente por el adaptador Python tras recuperar metadatos. Cada proyección lleva parent_ref, trace_ref y record. En B solo fixtures; no existe aún el adaptador de respuestas MCP reales ni autenticación de su procedencia. Esquema de proyección: Id y Nombre; en valores exige también FK_Variable en el mismo objeto. La representación original íntegra deberá mantenerse fuera del módulo con trazabilidad; B conserva de modo inmutable los campos proyectados y referencia a traza, no copia bruta de MCP. IDs numéricos positivos canónicos (hasta 12 dígitos, sin bool, ceros iniciales ni separadores) son una decisión provisional de proyección, a contrastar con el esquema efectivo del MCP. No convertir group_id en FK. Una proyección incompleta, duplicada, de tabla/operación no seleccionada o con objeto incompleto se rechaza sin transición. El error no ejecuta recuperación; el adaptador futuro deberá recuperar det=0 o abstenerse.

## Guardas
- Interpretación válida precede carga de operaciones; aclarar/abstener termina la selección.
- Tabla pertenece a operación seleccionada; grupo pertenece a tabla seleccionada; valor pertenece al grupo y tabla seleccionados. Referencia con forma válida pero no recuperada o ajena se rechaza.
- Política conservadora de esta entrega: cubrir todas las operaciones seleccionadas con tablas; seleccionar cada grupo cargado y cubrir cada tabla y grupo con valores. No se deduce que las categorías escogidas sean estadísticamente correctas. Grupos opcionales, refinamiento e invalidaciones descendientes específicas se desarrollarán en C o integración; cerrar descarta todo el contexto.
- Cada filtro tv se construye con el par FK_Variable:Id **del mismo objeto**. Grupos mixtos y mismo Id con FK diferente se soportan, duplicados exactos se rechazan. El plan preserva tabla, operación, grupo, valor y referencia de traza; no incluye periodo aplicado ni instrucción MCP ejecutable. mcp_dispatch_allowed=false incluso si las referencias son válidas.
- Admisión de evidencia y cálculos exclusivamente mediante adaptador Python que aporta validated=True (fixture, no certificación estadística). Respuesta verifica referencias locales y cobertura de tablas, y exige operandos de cálculo como evidencia citada. No renderiza ni usa cifras de la propuesta; los cálculos, unidades, periodos y validez de evidencia siguen pendientes fuera de B.

## Pruebas y uso
```bash
python3 -m unittest discover -s tests -q
python3 -m experiments.agent_context --version
python3 -m experiments.agent_context --demo
python3 -m backend.security.cli status
```
347/347 pruebas offline ejecutadas (314 anteriores + 33 nuevas). Demo: 3 pares ficticios 850001:840001, 850002:840002, 850003:840003; 3 rechazos (grupo incorrecto, valor ajeno, grupo omitido). Dos contextos cerrados, sin red/MCP/ledger ni respuesta renderizada. Todos los ID de la demo son ficticios. El ledger real debe permanecer en 960/0/stopped=true.

Pendiente validación VPS y aceptación B. C: ensayar herramientas ficticias, errores/abstención, secuencia y guardas adicionales. No se autoriza ejecución MCP/LLM real ni reactivación de presupuesto.
