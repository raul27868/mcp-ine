# F4.2B.3 — Consola de inferencia simulada (Explorer 0.4.0)

Autorizada el 2026-12-15. El responsable confirma 159/159 pruebas en VPS (1,431 s) y adjunta los 15 resultados B.2, idénticos campo a campo a la reproducción offline. B.2 aceptada; no se publica el fichero privado. El cliente GET de metadatos y su dry-run permanecen íntegros.

## Dos modos excluyentes

- Por defecto, Explorer sigue siendo READ ONLY: clave privada, catálogo/proveedores/crédito GET y dry-run diagnóstico; no dispone de ask, stats o save de inferencia.
- Con `--simulate`, Explorer inicia una consola OFFLINE SIMULATION con prompt mock>. No lee clave ni accede a metadatos, a OpenRouter o al MCP; no se habilita POST. Usa modelo mock/model y tarifas/uso/respuesta fijos de B.2 (no realiza inferencia semántica). No acepta selección de modelo real ni ruta a ledger. La base SQLite se crea en directorio temporal privado y se elimina al salir normalmente; ningún presupuesto real se toca. Cada sesión independiente conserva reservas, conciliación y parada entre comandos. La salida de proceso inicia otro experimento ficticio, no reactiva ningún ledger real.

| Comando | Función |
|---|---|
| info | Versión, modo, escenario, límites y estado ficticio |
| ask TEXTO | Ejecuta el fixture seleccionado; respuesta constante si éxito, nunca una respuesta al contenido de la pregunta |
| scenario | Lista escenarios y selección actual |
| scenario CASO | Cambia fixture (por defecto success), sin restablecer ledger ni parada |
| dry-run | Vista previa sin reserva ni despacho; puede permitir reservar aunque el fixture falle después |
| stats | Conteos, consumo conocido, cargos desconocidos, reserva pendiente, parada, tokens conocidos y tiempo local |
| save | Guarda exclusivamente registros simulados y estadísticas en JSON privado, nombre único, modo 0600 |
| help / exit | Ayuda / salida y limpieza temporal |

El límite provisional de consola es 100 intentos por sesión y 2000 caracteres por pregunta. El texto se recibe para ensayar el flujo, pero no se pasa al fixture, no figura en registros/exportaciones ni historial del editor (solo comandos fijos y escenarios autorizados). El terminal puede mostrar lo tecleado; evitar introducir datos sensibles. Solo se conserva longitud. Latencia medida localmente en microsegundos, abarca trabajo del simulador/SQLite; no mide latencia del proveedor. Los tokens/cargos ausentes no se imputan a cero; se cuentan por separado. Los importes se expresan en nano-USD, incluyendo la reserva pendiente en caso de incertidumbre. No se reintenta automáticamente. Se emplea presupuesto ficticio acumulado de 0,25/día y 2 total; el caso B.2 budget-exhausted con siembra de gasto se mantiene solo en el simulador independiente, no en la sesión. No se han implementado aún cuotas de usuario ni límites temporales de consultas reales.

## Validación reproducible

Desde raíz del repositorio en VPS, como mcp-ine:

```bash
python3 -m unittest discover -s tests -q
python3 -m experiments.openrouter_explorer --version
python3 -m experiments.openrouter_explorer --simulate
```

Introducir en consola:

```text
info
dry-run
ask Cuantos habitantes tiene Madrid?
ask Cual es el IPC?
stats
scenario timeout
ask prueba de timeout
scenario success
ask prueba despues del bloqueo
dry-run
stats
save
exit
```

Resultado esperado: las 2 primeras llamadas ficticias gastan 6.200.000 nano-USD; timeout conserva 5.600.000 nano-USD y para el ledger; último ask bloqueado sin despacho, dry-run denegado, stats registra 4 intentos/3 llamadas ficticias, 1 cargo de cuantía desconocida, 16.000/1.000 tokens conocidos. El fichero de save se genera en /opt/mcp-ine/private/ por defecto (o --export-dir absoluto privado), se indica el nombre en pantalla. El comando save no guarda la clave, preguntas, catálogo ni saldo de cuenta. Verificar permisos y descargar JSON como en fases anteriores. En modo normal, ask continúa deshabilitado.

## Estado

159/159 pruebas previas, 179/179 tras 20 nuevas, y resultados B.2 reproducidos idénticos después de refactorizar el núcleo para compartir ledger temporal por sesión. Ensayo de consola básico de extremo a extremo con guardado y permisos verificados localmente. Falta validación en VPS, y prueba interactiva manual en su terminal. F4.2C no iniciada: siguen pendientes evidencia fiable del saldo global, límite real de coste completo, restricciones de routing y conciliación real; tampoco se ha probado el contrato de inferencia de OpenRouter ni la atomicidad del despacho ante parada concurrente. Requiere autorización explícita aparte.

Aceptación 2026-12-15: 179/179 pruebas VPS (2,528 s), exportación privada analizada y 4/4 intentos esperados. El gasto ficticio conocido 0,0062 y reserva pendiente 0,0056 USD concuerdan; parada persistente durante la sesión, sin otro despacho. F4.2C autorizada en preparación, sin autorización de importe de pago.
