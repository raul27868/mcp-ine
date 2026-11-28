# Pregunta al INE

Proyecto experimental independiente (no oficial del INE) para aprender a construir un asistente estadístico con MCP y LLM, evidencias verificables y seguridad desde el diseño.

Estado: F1 — v0.1.0, prototipo DEMO pendiente de validación.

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
F0 aprobada. F1 disponible para revisión en rama f1-demo. [Guía de ejecución y validación](docs/F1_VALIDATION.md). No hay backend operativo ni consumo de servicios de pago.
