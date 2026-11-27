# Plan inicial — v0.0.1

## Objetivo
Responder preguntas estadísticas en castellano mediante el MCP oficial del INE y un LLM de OpenRouter, con datos, fuentes, filtros, gráficos, cálculos deterministas e inspector de llamadas reales. Ejemplo educativo reproducible de agentes y seguridad. Inicialmente empleo, población y precios; comprobar cobertura antes de prometer respuestas.

## Alcance
DEMO público estático, ejemplos simulados identificados hasta disponer de registros reales anonimizados; LIVE autenticado y limitado; ADMIN solo mediante SSH. Frontend HTML/CSS/JS y Plotly; backend FastAPI/Uvicorn, SDK MCP stdio, HTTPX, SQLite, uv, systemd. Cloudflare Tunnel: Quick Tunnel temporal sin dominio, después decidir dominio y túnel permanente. HTTP JSON sin SSE inicialmente. Docker opcional futuro.

## Fases
| Fase | Versión | Entregable y aceptación |
|---|---|---|
| F0 | 0.0.1 | Documentos, decisiones y amenazas; revisión del responsable |
| F1 | 0.1.0 | Pages, interfaz tres columnas responsive, ejemplos etiquetados; DEMO funciona sin VPS |
| F2 | 0.2.0 | Inventario CPU/RAM/disco/SO/servicios/puertos, acceso de recuperación, usuario dedicado; ninguna interrupción a servicios existentes |
| F3 | 0.3.0 | MCP oficial fijado a versión/commit, cliente stdio, consulta real trazable; medir RAM y latencia |
| F4 | 0.4.0 | Clave OpenRouter dedicada y limitada, modelo con tool calling; llamada privada y coste medido |
| F5 | 0.5.0 | Agente con validación de herramientas, cálculos, límites y abstención; consulta real completa |
| F6 | 0.6.0 | Autenticación, cuotas, CORS, túnel temporal y pruebas negativas antes de LIVE; acceso autorizado funciona y directo no autorizado falla |
| F7 | 0.7.0 | Gráficos, tablas, CSV/JSON, fuentes, inspector y métricas reproducibles |
| F8 | 0.8.0 | Evaluación funcional, abuso, seguridad, rendimiento, costes; registrar resultados y fallos |
| F9 | 1.0.0 | Tutorial reproducible, ejemplos reales revisados, documentación, licencia y publicación; decidir dominio estable antes de servicio permanente |

Cada fase requiere pruebas, CHANGELOG y aprobación explícita antes de avanzar. No modificar VPS ni usar OpenRouter en F0/F1.

## Evaluación inicial
Preguntas: población de España; último paro; IPC cinco años; comparación Madrid/Andalucía; mayores de 65; crecimiento desde 2015; desempleo por sexo; envejecimiento y despoblación (sin inferir causalidad); inflación 2040 (incertidumbre); población de Marte (fuera de alcance). Validar contra tablas originales y guardar fecha, filtros y unidades. Medir exactitud numérica/semántica, trazabilidad, abstención, llamadas MCP/LLM, tokens, coste, latencia y pico RAM. Probar aislamiento de usuarios, fallos y límites; ver modelo de seguridad.

## Pendientes
Inventario VPS, versión de cloudflared y compatibilidad de autenticación/CORS entre orígenes, cobertura y consumo MCP, modelo y precios OpenRouter, licencia, decisión de dominio. Los límites son hipótesis iniciales, no garantías ni mediciones.
