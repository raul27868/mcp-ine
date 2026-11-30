# F3.9.3A — Diseño del orquestador

Aprobado por el responsable el 2026-11-30 (5/5 bloques, sin observaciones). Especificación, no implementación. F4 no iniciada.

## Base
[Requisitos R-01–R-22](F3_BACKEND_REQUIREMENTS.md), [36 hallazgos](F3_FINDINGS.md), [EXP-009 y aceptación F3.9.2C](F3_9_2C_VALIDATION.md), [arquitectura](../ARCHITECTURE.md) y [seguridad](../SECURITY_MODEL.md). No se sustituyen los requisitos existentes.

## Decisión
Agente controlado: LLM interpreta y propone; Python valida, controla y calcula; MCP recupera; LLM explica mediante referencias a evidencias. Frente al agente libre, se controla secuencia, coste y pertenencia de IDs; frente a un flujo rígido, se conserva selección semántica y refinamiento. No se garantiza exactitud semántica por validar un esquema.

```mermaid
flowchart TD
 Q[Pregunta] --> P[Orquestador Python]
 P <--> L[LLM OpenRouter]
 P <--> M[Cliente MCP stdio]
 M <--> I[API INE]
 P <--> E[Contexto y evidencia privada]
 P --> V[Validación estadística y cálculos]
 V --> P
 P --> R[Respuesta verificable]
```

| Componente | Responsabilidad |
|---|---|
| LLM | Intención, términos, selección semántica justificada, aclaración y propuesta de redacción |
| Python | Estado por consulta/tabla/grupo, esquemas, allowlist, IDs, filtros, tiempo, presupuesto, recuperación y cierre |
| MCP | Cinco herramientas oficiales, misma sesión stdio durante la consulta |
| Validador | Categorías, periodo, unidad, escala, calidad, fuentes, cálculos permitidos |
| Evidencia | Original privado, representación normalizada, referencias a datos y trazas |
| Renderizador | Inserta cifras y fuentes desde evidencias verificadas; no confía en transcripciones libres |

Una consulta activa inicialmente; nueva sesión independiente por consulta. OpenRouter solo inferencia, sin MCP remoto. Sin LangChain, LangGraph, Redis, bases vectoriales o modelo local. Explorador independiente, reutilización de lógica pura previa revisión y pruebas de regresión; no acoplar interfaz de consola al agente.

## Organización futura (orientativa)
- backend/agent: orchestrator, state_machine, context, contracts, prompts.
- backend/mcp_client: client, diagnostics, normalizer.
- backend/llm: provider, openrouter.
- backend/analytics: validation, calculations.
- backend/security: budget, limits.
- backend/storage: evidence.
- tests: unit, integration, security, benchmark.

No obliga a crear todos los módulos en F4. F4 prueba privada acotada; agente general y backend F5; LIVE F6.

## Trazabilidad
R-01–R-05, R-08, R-09–R-14, R-16–R-20, R-22. Véanse [estados](F3_STATE_MACHINE.md), [contratos](F3_LLM_CONTRACTS.md), [contexto](F3_CONTEXT_STRATEGY.md) y [plan F4](F4_IMPLEMENTATION_PLAN.md).
