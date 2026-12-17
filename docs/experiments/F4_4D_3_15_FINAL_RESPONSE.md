# F4.4D.3.15 — Contrato de respuesta final

Estado: revisión y ensayo offline. La D.3.14 ha sido validada para avanzar
por el responsable. No se modifica ningún runner real ni se prepara aún
un nuevo permiso.

## Evidencia del séptimo intento (17-12-2026)

- 832/832 pruebas VPS; migración v7 correcta.
- Seis POST reales conciliados y cinco MCP correctos; pins, contexto y
  sesión cerrados. Las cinco primeras propuestas fueron aceptadas; tras
  la validación estadística Python, respond fue rechazado por
  `fixed_query_policy`, diferencia única `limitations`, no vacía, frente
  a la lista vacía esperada. No se publicó respuesta ni evidencia.
  No se retuvo el texto exacto de las limitaciones, por lo que no se
  sabe si eran justificadas. No se reconstruye ni se ignora ese contenido.
- 88,362 s; gasto del intento 212.928 nano-USD, 3.898 tokens de entrada
  y 863 de salida, cero llamadas de uso no verificado. El control
  económico diferido permitió las seis etapas sin reintentar POST;
  la lectura terminal de clave convergió exactamente a 454.536.
- Ledger real v7 cerrado/detenido, seis filas del diario y seis marcadores en el scope,
  454.536 nano-USD gastados, reserva histórica incierta de 1.500.000
  conservada, reserva nueva cero, sin inferencia autorizada.
  El agregado exacto no demuestra ausencia de cargos inciertos ni
  verifica máximo de factura o ruta efectiva.

## Nuevo perfil aislado: delegated-final-v2

El problema no se corrige ignorando cualquier limitación o permitiendo
texto arbitrario. Se retiran los campos de texto libre del último objeto.
Las primeras cinco peticiones son idénticas byte a byte a delegated-v1.

Ejemplo ficticio de contrato final:

```json
{
  "decision": "confirm",
  "evidence_refs": ["evidence_123"],
  "calculation_refs": [],
  "limitations": ["single_date", "total_only"]
}
```

- El LLM confirma la pertinencia y suficiencia de las referencias, no
  la exactitud numérica (su contexto no contiene el dato).
- Lista de limitaciones conocida y acotada: single_date, single_territory,
  total_only. Son propiedades comprobadas de la consulta fija, opcionales
  en la propuesta. Python genera **siempre** las tres notas de alcance
  en el informe simulado de éxito, independientemente de los códigos.
  No publica explicación ni limitación libre del LLM.
- Si detecta una duda material, evidencia insuficiente, contradicción o
  limitación no prevista, instrucción expresa de abstenerse mediante
  decision=abstain / requires_review. Cualquiera de los dos vetos
  impide la respuesta, incluso si el otro campo intenta confirmar.
  Un código desconocido, duplicado, nulo, campo fuera de esquema,
  referencias incorrectas o ausencia de decisión también impiden
  responder. Los diagnósticos proyectan únicamente forma, códigos
  permitidos y cantidades, no texto libre ni referencias.
- Después de validar todo el nuevo objeto, solo las referencias correctas
  y el contenido fijo de Python se compilan al contrato interno anterior
  (incluye limitations=[]); es una representación interna canónica,
  no una eliminación silenciosa de dudas. Se conserva la validación del
  contexto y comparación exacta del objeto compilado.
- Python obtiene el valor, periodo, territorio, unidad, fuente y filtros
  de los datos validados del MCP. No hay fallback para saltarse una
  propuesta rechazada, un error de fuente o de fecha, ni una falta de
  conciliación económica. En el fixture se conserva la respuesta
  determinista existente y se adjuntan las tres notas de alcance fijas
  solo si fue respondida. La integración de esas notas en el informe
  real corresponde a la fase siguiente.
- Mantener la sexta inferencia en este ensayo permite comprobar las
  mismas garantías del flujo; no se presume necesaria en un diseño
  futuro más general. No se modifica el coste por etapa ni los límites.
  El adaptador heredado tiene además un límite interno de 90 s:
  verificar su coherencia con la autorización de 180 s antes del nuevo
  intento; el séptimo consumió 88,362 s. No se amplía aquí ese límite.

## Pruebas

```bash
cd /opt/mcp-ine/pregunta-ine
git pull --ff-only origin f4-openrouter
python3 -m unittest discover -s tests -q
python3 -m experiments.agent_final_response --demo
python3 -m backend.security.cli status
```

870/870 pruebas locales: 38 nuevas (10 de contrato y 28 escenarios integrados); 28/28 escenarios de la demo.
Cinco respuestas simuladas (sin notas, notas permitidas, orden variado,
valor distinto), 23 abstenciones (veto explícito, dudas, códigos/forma,
referencias, texto/dato extra, contrato previo, JSON inválido, identidad,
POST ambiguo, coste individual discrepante y dato estadístico inválido).
Se ejercita el mismo motor offline D.3.13 con agregado persistentemente
atrasado. Las respuestas ficticias usan 1234 o 9876, nunca el valor real del
INE. La base económica del fixture D.3.13 sigue siendo la sintética
241.608, no el estado v7 real; no usa datos privados ni claves. Se verifica
que no se publique respuesta si el coste no se corrobora y que la
reserva nueva pendiente y la histórica se mantengan cuando corresponde.

Sin acceso al VPS, red, LLM/MCP real, migración, modificación del séptimo
runner o autorización de gasto. El ledger real esperado sigue:
spent_nano_usd=454536, reserved_nano_usd=1500000, stopped=true.
Pendiente validación en VPS, luego D.3.16 (propuesta): adaptar un nuevo
runner y preparar octavo intento privado con confirmación separada.
