# F4.4D.4.5A.5.4 — Implementación y validación offline del candidato

Fecha: 2026-12-31. Autorizado por el responsable al aprobar el [diseño A.5.3](F4_4D_4_5A_5_3_SEMANTIC_IMPROVEMENT_DESIGN.md), integrado en `0e5dc10450fb8c06b881b550aa1f49c2653c3787`. **Sin autorización de inferencia real, red operativa, MCP, gasto o intervención sobre el ledger.** Se usa exclusivamente la secuencia piloto de seis preguntas de desarrollo.

## Implementación aislada

- `experiments/agent_semantic_candidate_v2.py` 0.2.0: genera el paquete candidato, manifiesto y revisión local. Conserva íntegro el mensaje system original y añade literalmente el sufijo aprobado de 938 bytes UTF-8. Rechaza Q13 e IDs fuera del piloto antes de llamar al constructor original. Verifica versión, fuente del plan original SHA-256, seis pins, hash del sufijo y hashes históricos/candidatos aprobados; no los repina. El usuario, schema, roles y las claves de content permanecen idénticos. No construye bytes wire ni ofrece --execute.
- `experiments/agent_semantic_contract_diagnostics.py` 0.1.0: detalla exclusivamente los rechazos confirmados `terminal_query_fields` y `period_format`. Reutiliza el contrato original de forma determinista para confirmar coherencia entre raw y código de rechazo, sin reimplementar reglas de aceptación ni repetir una inferencia. Distingue residuos terminales por posiciones permitidas (todas, sin valores), y primer periodo rechazado por forma/calendario (índice 0–11, kind permitido). La clasificación de sintaxis reutiliza los patrones originales únicamente después de que `sp.period_check` confirme rechazo. Forma estricta, vocabulario cerrado, sin log, mensajes de excepción ni valores de propuesta. Un error auxiliar devuelve `unavailable`; en otros códigos no se invoca el accesorio y se devuelve `not_applicable`.
- El dictamen se obtiene una vez de `baseline.review_proposal`. En resultado candidato se conservan todos los campos originales de decisión y seguridad, se distinguen versión/modo y hashes esperado candidato/original. `packet_binding_verified=false`, `provider_response_verified=false`, `proposal_retained=false`, `plan_released=false`. Los diagnósticos se adjuntan solo a la revisión offline; no se modifican códigos en diario, validadores, oráculo, esquema, transporte, plan de permisos o ledger original.
- `tests/test_agent_semantic_candidate_v2.py`: 20 tests nuevos, incluyendo comprobación exacta del manifiesto externo, no alteración de dictámenes, fallo auxiliar, canario sintético sin filtración, primer incumplimiento y límites, todas las frecuencias y no entrada LIVE.

## Manifiesto congelado

[Manifiesto candidato 0.2.0](F4_4D_4_5A_5_4_SEMANTIC_CANDIDATE_MANIFEST.json), salida local de `--plan` (no petición wire). Contiene seis pares de hashes y los hashes SHA-256 de los dos módulos. Coinciden los seis hashes de paquete aprobados en A.5.3 y los seis de A.5.1; no se ha modificado la referencia histórica ni se incluyen respuestas originales, expectativas, datos privados, IDs de generación o permisos.

| Fichero | SHA-256 |
|---|---|
| `experiments/agent_semantic_candidate_v2.py` | `ec65cab383edbe544d9449729d8e881069eb841c8a7fe7ded210d231208d8904` |
| `experiments/agent_semantic_contract_diagnostics.py` | `ec42a2caa0f6a564b6b87374b182fda94bd1f664a15e42023ba7fd8d520eb24c` |
| `tests/test_agent_semantic_candidate_v2.py` | `983514a9e3c0bad84988efd276607685c11236767f65acbe7b623997d466cdbf` |
| `docs/experiments/F4_4D_4_5A_5_4_SEMANTIC_CANDIDATE_MANIFEST.json` | `5c611a318cfbecd40a7c109bd4dbf4f8a484dd418adab504b34988ebe8ea8371` |

Los hashes de código se registran externamente y el test del manifiesto compara la salida completa; no hay auto-pin circular. SHA-256 del sufijo: `c6667d727f96deec001171b14c536a7bb0d93f254b5f29461d9e8636fd33d7a9`.

## Resultados locales reproducibles

Validación en copia temporal con fuentes originales verificadas, tests extraídos de Git y conexiones Python bloqueadas (socket connect, connect_ex, create_connection y getaddrinfo).

| Control | Resultado |
|---|---:|
| Pins de entradas originales | 6/6 |
| Hashes de paquete originales / candidatos | 6/6 y 6/6 |
| Demo de plan original | 13/13 |
| Demo de perfiles | 22/22 |
| Demo de análisis A.5.2 | 21/21 |
| Demo candidato (dictamen original idéntico, diagnóstico esperado y seguridad) | 21/21 |
| Tests de plan original | 20/20 |
| Tests de perfiles | 30/30 |
| Tests nuevos de candidato/diagnóstico | 20/20 |
| Total tests selectivos | 70/70 |

Demo candidato: 16 rechazos de contrato, 2 discrepancias semánticas y 3 concordantes; 21/21 dictámenes inalterados y diagnósticos concordantes; seguridad 21/21. Canario sintético: no figura en salida JSON, stdout ni stderr; fallo deliberado del accesorio mantiene dictamen original y devuelve diagnóstico no disponible. El manifiesto declara `prepared_stopped`, seis casos, `not_a_wire_request=true`; tanto revisión como demo mantienen 0 red, LLM, MCP, POST, sin uso del ledger, permisos ni inferencia. No se repite la suite completa (sin cambios en componentes funcionales originales; solo módulos nuevos offline y pruebas).

Estos resultados comprueban que la variante genera los paquetes diseñados y que las mismas entradas sintéticas reciben el mismo dictamen. No demuestran que un LLM produzca mejores propuestas ni prueban aceptación de un schema por un proveedor real.

## Contraste en VPS (aceptado)

En checkout temporal de la rama de revisión, ejecutar exclusivamente:

```bash
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=tests python3 -m unittest -q \
  test_agent_real_evaluation_plan test_agent_statistical_profiles \
  test_agent_semantic_candidate_v2

PYTHONDONTWRITEBYTECODE=1 python3 -m experiments.agent_semantic_candidate_v2 --plan \
  | cmp - docs/experiments/F4_4D_4_5A_5_4_SEMANTIC_CANDIDATE_MANIFEST.json

PYTHONDONTWRITEBYTECODE=1 python3 -m experiments.agent_semantic_candidate_v2 --demo
```

Ejecutar con pipefail para detectar fallo de cualquier comando. Esperado: 70 tests OK, manifiesto idéntico byte a byte; demo `scenarios=21`, `matched=21`, `verdicts_unchanged=21`, `diagnostics_matched=21`, `safety_checks_passed=true`; indicadores de permisos bloqueados y cero llamadas reales/red. Comunicar solo resumen y discrepancias. No ejecutar runners reales, --prepare, --audit, --recover ni --execute. No abrir el ledger.

El 2026-12-31 el responsable confirma «Todo O, siguiente paso» tras los tres controles solicitados (70 tests, manifiesto, demo) y autoriza avanzar. Se registra esta aceptación comunicada, sin salida detallada de consola, nuevo SHA del checkout ni duración de pruebas VPS; no se afirma una comprobación independiente de esos datos. No hubo acceso directo al VPS desde desarrollo.

## Frontera de la fase

Referencia final comunicada del ledger: v12 Q10 cerrado/detenido, acumulado 911544 nano-USD, reserva histórica 1500000, consulta 0; no se ha reconsultado ni modificado ese fichero. No hay sucesor ni nuevo permiso. El candidato queda exclusivamente offline. A.5.4 aceptada por el responsable. A.5.5 será el diseño de un segundo protocolo comparable, no una autorización de gasto, migración, inferencia ni MCP.
