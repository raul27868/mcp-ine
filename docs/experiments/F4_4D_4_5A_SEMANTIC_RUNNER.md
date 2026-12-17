# F4.4D.4.5A — Runner semántico aislado (primer incremento)

Versión 0.1.0. Preparación con protocolo de producción y transporte **simulado**;
no se autoriza ninguna inferencia real. El responsable autorizó avanzar desde
D.4.5 sin comunicar el resultado VPS de esa fase.

## Flujo y límites

- Solo Q01/Q17/Q19/Q04/Q07/Q10 del piloto congelado. Q13 y holdout excluidos.
- Verificación de hashes de entradas del plan. Petición canónica basada
  exclusivamente en el paquete de prompt y schema; expectativas fuera del POST.
- Qwen y ruta histórica, modo estructurado, sin herramientas, sin fallback,
  razonamiento desactivado; límites 16000/1500 tokens y reserva local 1500000
  nano-USD por caso. Cotización ficticia, no garantía del proveedor.
- Diario SQLite temporal ligado a caso y hashes del paquete y bytes del POST.
  Un único intento, marca durable previa al despacho. No reutilización del permiso.
- Proyección de una sola respuesta final; validación del contrato y comparación
  semántica con el oracle congelado, sin reparar ni publicar la propuesta.
- Conciliación con ID, identidad, coste, uso y advertencias acotadas de metadatos;
  hasta siete GET solo ante 404, política de ventana 90 s y margen 30 s
  del décimo intento. Los descansos se registran sin dormir en esta simulación;
  las pruebas del reloj virtual previo comprueban los límites temporales.
- Cierre obligatorio; cargo corroborado registrado aunque la semántica falle,
  reserva incierta conservada si falta corroboración. Nunca se libera un plan
  ni se llama a MCP. La coincidencia semántica es específica del banco.
- Comunicación solo de códigos, hashes y metadatos de prueba, sin texto crudo
  de la respuesta en la salida. Los datos y cargos son ficticios.

## Pruebas

Desde la raíz del repositorio:

```bash
python3 -m unittest discover -s tests -p test_agent_semantic_runner.py -v
python3 -m unittest discover -s tests -q
python3 -m experiments.agent_semantic_runner --demo
python3 -m experiments.agent_semantic_runner --case Q01
python3 -m backend.security.cli status
```

21/21 escenarios de simulación: seis casos del piloto y quince variantes (catorce
bloqueos y una conciliación 404 diferida exitosa). 14 pruebas nuevas.
En el ledger real v10 se espera gasto 621744, reserva histórica 1500000 y
stopped=true. No se ha consultado ni modificado ese fichero en este incremento.

## Pendiente antes de evaluación real

Separar el permiso semántico del permiso de consulta integrada; implementar
migración durable compatible con v10 que preserve diarios y reserva histórica,
asocie caso/hash y permita exactamente un POST, recuperación terminal y auditoría
agregada inicial y final. Conectar exclusivamente el transporte TLS verificado y
los metadatos económicos actuales, con nueva autorización explícita por caso.
No se ha comprobado aceptación real del esquema ni ejecutado el piloto. La
opción --execute devuelve production_disabled. El diario temporal usa histórico
sintético y no sustituye al real. D.4.5A.2 deberá validar el enlace de producción
antes de pedir autorización para Q01; no es necesario un permiso colectivo.
