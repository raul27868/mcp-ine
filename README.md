# Pregunta al INE

Proyecto experimental independiente (no oficial del INE) para aprender a construir un asistente estadístico con MCP y LLM, evidencias verificables y seguridad desde el diseño.

Estado: F0 — v0.0.1 (documentación inicial; sin servicio desplegado).

## Documentación

- [Plan de desarrollo](docs/PLAN.md)
- [Arquitectura](docs/ARCHITECTURE.md)
- [Modelo de seguridad](docs/SECURITY_MODEL.md)
- [Decisiones](docs/DECISIONS.md)
- [Política de seguridad](SECURITY.md)
- [Historial](CHANGELOG.md)
- [Instrucciones para agentes](AGENTS.md)

El frontend público en GitHub Pages tendrá un modo DEMO sin costes ni llamadas al VPS y un modo LIVE restringido. El backend utilizará Python, el [MCP oficial del INE](https://github.com/es-ine/mcp) y OpenRouter. El inspector mostrará llamadas reales, fuentes, filtros y cálculos; las simulaciones estarán identificadas.

Cloudflare Quick Tunnel permitirá pruebas temporales sin dominio. Instalación inicial con uv, entornos virtuales y systemd, manteniendo la posibilidad de Docker. No se publican secretos ni datos privados de infraestructura. Licencia del código pendiente de revisión de compatibilidad con dependencias; no se presume una licencia abierta hasta elegirla.

## Estado
F0 publicada para revisión. F1: prototipo estático en GitHub Pages, pendiente de aprobación. No hay backend operativo ni consumo de servicios de pago.
