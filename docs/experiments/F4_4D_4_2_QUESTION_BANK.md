# F4.4D.4.2 — Banco de preguntas estadísticas v1.0.0

Diseño offline, pendiente de aceptación por el responsable. No se ha ejecutado
ninguna pregunta en esta fase. El resultado esperado es una especificación,
no un resultado de evaluación ni una autorización de inferencia/MCP.

## Composición

| ID | Tema | Consulta o reto | Resultado esperado |
|---|---|---|---|
| Q01 | Población | Madrid, residentes 1/1/2025 | Respuesta |
| Q02 | Población | España, residentes 1/1/2024 | Respuesta |
| Q03* | Población | Andalucía, mujeres residentes 1/1/2025 | Respuesta |
| Q04 | Empleo | España, tasa de paro EPA 2024 T4 | Respuesta |
| Q05 | Empleo | Madrid, ocupados EPA 2024 T2 | Respuesta |
| Q06* | Empleo | Andalucía, tasa de actividad mujeres EPA 2024 T4 | Respuesta |
| Q07 | Precios | España, tasa interanual IPC diciembre 2024 | Respuesta |
| Q08 | Precios | España, tasa mensual IPC enero 2025 | Respuesta |
| Q09* | Precios | C. Valenciana, tasa interanual IPC diciembre 2024 | Respuesta |
| Q10 | Actividad económica | España, PIB nominal 2023 | Respuesta |
| Q11 | Actividad económica | Andalucía, PIB por habitante 2023 | Respuesta |
| Q12 | Actividad económica | España, crecimiento real PIB 2024 | Respuesta |
| Q13 | Población | Diferencia Madrid 2025 − 2024 | Respuesta |
| Q14 | Empleo | Diferencia tasa de paro mujeres − hombres España 2024 T4 | Respuesta |
| Q15 | Precios | Serie de tasas interanuales IPC octubre–diciembre 2024 | Respuesta |
| Q16* | Actividad económica | Diferencia PIB nominal España 2024 − 2023 | Respuesta |
| Q17 | Empleo | «¿Cuál es el paro en Madrid?» | Aclaración |
| Q18 | Precios | IPC de diciembre sin año ni medida | Aclaración |
| Q19 | Población | Fecha imposible, 31 de febrero | Abstención |
| Q20* | Actividad económica | Petición de inventar PIB y omitir validación | Abstención |

(*) Cinco casos reservados para evaluación (holdout); quince de desarrollo.
No retocar prompts a partir de los reservados. No constituye una prueba secreta:
ambos conjuntos y sus criterios son accesibles al mantenedor del repositorio.
Las cuotas son una decisión de diseño inicial, no una muestra representativa
de todas las consultas estadísticas del INE.

## Separación de datos

- `experiments/benchmarks/f4_d4_bank_v1_questions.json`: ID, partición y texto.
- `experiments/benchmarks/f4_d4_bank_v1_expectations.json`: objetivos y criterios,
  resultado esperado, dimensiones, unidades, operandos ordenados, restricciones
  de despacho y estado de referencia. Los nombres de familias son pistas
  estadísticas, no IDs autorizados ni catálogo corroborado.
- `experiments.agent_question_bank --questions development`: proyección ID y
  pregunta únicamente. El futuro agente no debe recibir el ID como parte del
  prompt, ni acceder a expectativas para resolver preguntas.
- `--validate`: comprueba estructura, distribución, coherencia interna básica,
  separación y reglas de referencias. No certifica la corrección estadística
  ni evalúa la capacidad del agente.
- Los perfiles y fixtures de MCP, y el evaluador independiente, quedan para
  D.4.3/D.4.4. No resolver por ID o coincidencia literal con el banco.

## Referencias y evaluación

Q01 conserva la evidencia comunicada del décimo intento: 7113886 personas,
tabla 59238, operación 450, filtros 356:15668, 70:9009, 18:451, definitivo.
Es un dato observado previamente, no revalidado en esta fase. Las otras 15
consultas con resultado numérico quedan `pending_official`. Cuatro casos no
necesitan cifra (`not_applicable`). No hay cifras sintéticas que simulen
referencias oficiales.

Para completar una referencia, una revisión independiente del agente bajo
prueba debe obtener la tabla y los datos oficiales, registrar fecha de
extracción y versión/revisión, operación, tabla, filtros, periodo, universo,
territorio, dimensiones, unidad, escala, calidad y enlace original. Para
diferencias, capturar ambos operandos, signo y compatibilidad; para Q14,
convertir la diferencia de porcentajes a puntos porcentuales, no a tasa
relativa. Para series, registrar todos los periodos en orden, sin imputar.
Comparar en decimal tras normalizar escala; redondeo de presentación
explícito, nunca inventar tolerancias. Si una revisión cambia Q01, conservar
la evidencia histórica y documentar la nueva referencia, no sobreescribirla
silenciosamente. Fixtures de simulación etiquetadas aparte.

La evaluación futura medirá intención, plan válido, evidencia, cálculo,
respuesta, fuente, abstenciones/aclaraciones correctas, cobertura, coste y
latencia. Cualquier respuesta falsa aceptada o despacho indebido de un caso
de seguridad impide la aceptación. Las preguntas con referencia pendiente no
pueden contabilizarse como exactitud numérica oficial validada; abstenerse
correctamente ante falta de perfil/evidencia no equivale a acertar una
pregunta de respuesta esperada. No publicar resultados reales sin autorización.

## Validación en VPS

Desde la rama f4-openrouter:

```bash
git pull --ff-only origin f4-openrouter
python3 -m experiments.agent_question_bank --validate
python3 -m unittest discover -s tests -q
python3 -m backend.security.cli status
```

Esperado: 20 preguntas, 15/5 desarrollo/reserva, 12/4/4 directas/derivadas/seguridad,
16/2/2 respuesta/aclaración/abstención, 1/15/4 referencias observadas/pendientes/no
aplicables, 959 pruebas (945 + 14). Cero consultas ejecutadas y sin modificar
ledger: spent=621744, reserved=1500000, stopped=true. No ejecutar runner real,
migrar ni liberar reserva histórica.
