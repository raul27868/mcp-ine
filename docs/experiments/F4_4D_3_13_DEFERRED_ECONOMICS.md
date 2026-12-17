# F4.4D.3.13 — Control económico con metadatos de actualización diferida

Estado: implementación y validación offline; pendiente validación del responsable en VPS.
No hay permiso nuevo, migración v6→v7 ni modificación del runner real.

## Evidencia del sexto intento (17-12-2026)

- 774 pruebas VPS superadas; perfil delegated-v1.
- Interpretación aceptada y coste individual conciliado: 25.128 nano-USD;
  una llamada MCP de operaciones correcta.
- La siguiente etapa fue denegada antes de reservar. Los cuatro GET de
  contador de clave (inicial y tres reintentos) siguieron mostrando 216.480
  frente a 241.608 esperados. La única comprobación no residual fallida:
  `key_usage_matches_historical_ledger_to_nano`. Diferencia exacta: 25.128.
  Aún quedaban 52,439 s en la ventana de evidencia del último GET.
- No se identificó un sobrecoste ni un error semántico: fue la persistencia
  del contador en un checkpoint anterior lo que causó el bloqueo. No se
  demuestra el tiempo real de propagación ni la causa interna de OpenRouter.
  La causa exacta de la denegación del quinto intento sigue sin recuperarse.
- Ledger real comunicado: v6 cerrado/detenido, un diario y un marcador,
  241.608 nano-USD confirmados, 1.500.000 de reserva histórica incierta,
  reserva nueva cero. No liberar ni convertir esa reserva en gasto.

## Política propuesta

Dos fuentes con responsabilidades separadas:

1. Conciliación individual: el POST nunca se repite; su generación se
   contrasta por ID, coste exacto, identidad, uso y validación semántica
   antes de cualquier etapa siguiente. Si no se puede conciliar, detener.
2. Contador agregado: primera etapa exige coincidencia exacta con el
   gasto histórico conciliado. En etapas posteriores se admite únicamente
   un prefijo de sumas acumuladas de costes ya conciliados en esta consulta.
   No hay tolerancia porcentual, redondeo del uso, ni autorización de
   desfase desde una consulta histórica. El contador no puede retroceder.
3. Déficit ya conciliado = esperado menos observado. Restarlo del crédito
   restante comunicado por clave (redondeado hacia abajo); exigir que el
   resultado cubra el cap de 0,01 USD y el hold histórico de 0,0015 USD.
   El motor conserva asimismo el suelo de crédito inicial menos gasto
   actual, y límites globales, diarios y por consulta. No sumar el déficit
   de nuevo al gasto: ya está contabilizado en el diario.
4. Cada etapa renueva los metadatos completos y exige todos los demás
   checks (tarifas, identidad de ruta declarada, clave, caducidad, crédito,
   capacidades, etc.) como antes. Se conservan las dos salvedades aceptadas
   (tarifas adicionales desconocidas y límite de entrada no explícito).
   Sin esperar una convergencia artificial ni renovar autorización.
5. Autorización y scope de 180 s, evidencia 60 s, margen preventivo 32 s,
   15 s por exchange, hasta 6 POST / 5 MCP, reserva 0,0015 USD por etapa.
   Los límites son locales, no garantía contractual de factura.
6. Al terminar, distinguir el gasto conciliado de la última observación
   agregada, efectuada antes de la última etapa aceptada. No declarar
   sincronización final sin una nueva lectura. Propuesta para siguiente
   fase: auditoría GET-only terminal del agregado y coincidencia exacta
   obligatoria antes de abrir cualquier nuevo scope. No reanudación ni
   liberación automática de reserva incierta.

Ejemplo ficticio: base 241.608, costes 33.792 y 33.792. Se admiten
241.608, 275.400, 309.192, si no hay regresión. Si se observa 241.608
el desfase a descontar del crédito es 67.584; 241.609 no es un checkpoint.
Una clave dedicada sin concurrencia sigue siendo una condición esencial:
un agregado que coincide casualmente con un prefijo no prueba ausencia de
uso externo. No se demuestra la ruta efectiva, tarifas adicionales cero,
coste máximo de factura ni límite preventivo de entrada.

## Validación reproducible

```bash
cd /opt/mcp-ine/pregunta-ine
python3 -m unittest discover -s tests -q
python3 -m experiments.agent_deferred_economics --demo
python3 -m backend.security.cli status
```

Local: 806/806 pruebas (32 nuevas), 15/15 escenarios. Tres éxitos
simulados (exacto, retraso completo y avance parcial): 6 POST simulados,
5 MCP simulados y 117,4 s virtuales; costo ficticio 202.752 nano-USD.
Desfase persistente hasta última observación: diferencia final 202.752,
sin afirmar que el contador final permanezca retrasado (no medido).
Doce rechazos: regresión, prefijo no reconocido, uso superior, histórico
atrasado, crédito neto insuficiente, cambio tarifa, privilegio de clave,
uso subnano, evidencia caducada, scope caducado, discrepancia de cargo
individual y POST ambiguo. Los dos últimos mantienen la reserva de la
etapa incierta además del hold histórico en el fixture.

El prototipo utiliza un diario SQLite temporal y una tabla de observaciones
aceptadas ligada al orden y costes corroborados de las etapas. No acepta
ruta al ledger real, no consume API, no accede al VPS, no migra y no emite
autorización de gasto. Todo dato de respuestas MCP/LLM es ficticio.
Pendiente F4.4D.3.14: integrar persistencia y controles en runner real,
revisar auditoría terminal y preparar nuevo intento solo tras aprobación.
