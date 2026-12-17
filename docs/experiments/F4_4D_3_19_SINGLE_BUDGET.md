# F4.4D.3.19 — Control económico de una única inferencia (offline)

D.3.19: control económico offline de una sola inferencia interpret, con reserva nueva y cap local de 1500000 nano-USD, límite 16000/1500 tokens y retención histórica 1500000 intacta. Diario de un único POST con marcador duradero, observación inicial exacta ligada a hash y plazo, dos diarios locales inmutables separados (hasta cinco intentos MCP y cinco etapas completadas). Sin POST ficticios para Python, no repetir tras fallo, recuperación terminal sin continuación y comprobación agregada terminal simulada. 20/20 escenarios (3 respuestas sintéticas/17 abstenciones), 904/904 pruebas locales (12 nuevas, incluida interrupción de proceso), sin inferencias, migración real o gasto. Baseline 564288 tomado del reporte v8; auditoría real terminal aún pendiente de recibir. Pendiente integración y validación de nuevo runner real v9; no reutilizar la compuerta de seis POST.

## Contrato de responsabilidades

La consulta revisada sigue teniendo seis etapas lógicas, pero solo interpret es facturable. La cantidad 0,0015 USD es un máximo **local** nuevo, más restrictivo que 0,01 USD anterior; no garantiza factura máxima externa. Límites preventivos de tokens/tarifas adicionales/ruta efectiva siguen sin verificar. Se mantiene la comprobación conservadora de crédito de 0,01 USD más el hold antes de reservar, aunque el nuevo cap local es menor. No se toca la reserva histórica ni se considera gasto confirmado.

- Antes de reservar: único GET de metadatos en forma de tres payloads simulados; agregado exactamente igual al gasto contabilizado, precios y ruta anunciados revisados, margen mínimo de 32 s de autorización/evidencia. Observación vinculada al hash del único POST y fecha de cotización. Prohibición de segunda reserva tanto en el motor como en el diario SQLite.
- Antes del POST: reserva y marcador duradero, revalidación temporal; sin reintentar POST. Coste exacto corroborado por generación, identidad, propuesta y uso aceptados antes de permitir MCP. Ausencia de ancla o cargo contradictorio mantiene reserva nueva pendiente y scope detenido. Recuperación terminal contabiliza solo si hay ancla corroborable; nunca reactiva el scope.
- MCP: un marcador de intento (no prueba entrega) antes de cada una de las cinco operaciones, orden fijo; una entrada local después de que Python valide y acepte la etapa correspondiente. No hay filas económicas, reservas, tokens ni POST para estas etapas. Se comprueba plazo y liquidación previa antes de ambos eventos. Los diarios locales y la observación son append-only; la identidad de la fila económica es inmutable.
- Respuesta: exige cierre, exactamente un POST liquidado, cinco marcadores MCP y cinco validaciones locales, contexto cerrado y plazo vigente. Un error posterior a liquidación conserva el coste, no crea nueva reserva y no permite reutilizar permiso. Una interrupción real de proceso en fixture conserva el prefijo del diario y fuerza cierre. Auditoría agregada terminal clasifica exacto/desfase confirmado/consumo extraño/pendiente; no concede permiso, no libera reservas y la siguiente autorización exigiría agregado exacto.

## Reproducción offline
```bash
python3 -m unittest discover -s tests -q
python3 -m experiments.agent_single_inference_budget --demo
python3 -m experiments.agent_single_inference_budget --case success
python3 -m experiments.agent_single_inference_budget --case expired_after_mcp
```

20 escenarios, 904 pruebas locales. Fixtures creados desde cero en directorio temporal; los valores 564288 y 1500000 se usan únicamente para ensayar el estado conocido. Las simulaciones de latencia no prueban comportamiento real de red. Cifra sintética 1234 no es un dato de Madrid. No hay --execute ni --migrate.

## Pendiente antes de una inferencia real

Recibir `python3 -m experiments.agent_eighth_query --audit` con exact_confirmed_total=564288. Validar tests en VPS y perfil offline. Adaptar migración v8→v9 conservando ocho diarios, observaciones y hold. Integrar nueva compuerta económica y plazos reales de pared/monotónicos, persistencia de marcadores y validaciones locales, cierre, recuperación y auditoría con el nuevo runner. Probar v9 offline y después preparar migración sin gasto y pedir una autorización específica. Sin cambios en runner v8 ni en su ledger real.
