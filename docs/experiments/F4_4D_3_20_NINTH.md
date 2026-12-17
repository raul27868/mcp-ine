# F4.4D.3.20 — Integración del noveno runner

D.3.20: runner privado octavo→noveno 0.1.0, ledger v9 con archivo íntegro de ocho diarios y observaciones v7/v8, baseline 564288, hold 1500000 inalterado. Una única inferencia interpret, cap local nuevo 1500000 nano-USD, cinco marcadores de intento MCP y cinco etapas Python en diarios separados, solo tras liquidación aceptada, nueva compuerta de respuesta y plazo de autorización 180 s. 914/914 pruebas locales (10 nuevas, incluyendo réplica sintética v8, migración, sesión MCP simulada, preflight, recuperación y cierre). No se ha ejecutado inferencia, migración real ni auditoría real; antes de preparar en VPS obtener auditoría exacta del octavo (564288), validar suite y después migrar sin gasto. Ejecución requiere autorización específica posterior; no garantía de factura máxima ni ruta efectiva.

## Nueva política
Solo interpret usa el LLM; las otras cinco propuestas son deterministas, con validación de datos y referencias. El flujo anterior se mantiene para experimentos previos; un hook opt-in registra un marcador duradero antes de cada intento MCP. El marcador no prueba entrega. El diario local se escribe después de aceptar la etapa. No se crean POST, tokens ni reservas ficticias para Python. Aceptación final exige sesión y contexto cerrados, esquemas fijados, exactamente una inferencia conciliada, cinco marcadores MCP, cinco validaciones locales, plazo vigente y ninguna reserva nueva pendiente. Respuesta SQL/fuente y notas se generan en Python. No se altera el contrato de interpretación. La consulta permanece fija y privada.

El respaldo v8 y su cadena se comparan con el archivo de v9. La migración preserva los cuatro cargos del octavo intento y la reserva incierta anterior; la réplica sintética usa el total de tokens contabilizados informado, no reconstruye respuestas reales. SQL impide insertar una segunda inferencia, cambiar identidad del diario o borrar diarios y observaciones; el lease excluye concurrencia y no admite recuperación con continuación. El plazo de 180 s se comprueba por reloj de pared y monotónico. Se conserva margen de admisión 32 s y frescura 60 s del metadato antes de POST; tras liquidar, controles locales de alcance y plazo.

## Preparación en VPS
Desde la raíz, actualizar rama `f4-openrouter` y ejecutar:
```bash
python3 -m unittest discover -s tests -q
python3 -m experiments.agent_eighth_query --audit
python3 -m experiments.agent_ninth_query --inspect
```
Esperado 914 pruebas y auditoría octava exact_confirmed_total=564288. El estado previo debe ser v8 cerrado/detenido, 4 marcadores, gasto 564288, reserva histórica 1500000, reserva nueva 0. Detener ante discrepancias.

Solo con estos resultados, migrar sin gasto:
```bash
python3 -m experiments.agent_ninth_query --migrate
python3 -m experiments.agent_ninth_query --inspect
python3 -m backend.security.cli status
```
Confirmación: `PREPARAR NOVENO PERMISO SIN GASTO`. Esperado v9 fresh/stopped, 0 filas nuevas, 0 POST, 0 MCP y 0 etapas locales, gasto 564288, reserva histórica 1500000, nueva 0. No se consulta la red en migración.

El `--execute` queda reservado para autorización posterior explícita, con terminal interactiva y preflight exacto; se rechaza si el consumo de clave no coincide con baseline al comenzar. Límite local nuevo de 0,0015 USD y reserva histórica de 0,0015 USD. No garantiza factura máxima externa; conservamos comprobación conservadora de crédito de 0,01 USD más hold. No repetir después de consumir el permiso. `--audit` y `--recover` son terminales, solo GET cuando aplicable, sin POST ni liberación histórica.
