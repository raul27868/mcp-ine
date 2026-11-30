# Historial

## MCP Explorer v0.1.0 — 2026-11-30 — F3.5
- Cliente experimental Python/asyncio con SDK oficial MCP stdio, un subproceso y una sesión persistente; sin LLM ni servicios de pago.
- Consola en español: descubrimiento paginado, esquemas, recursos, llamadas JSON, historial y exportación privada explícita.
- Registro completo de inicialización, resultados estructurados, errores MCP/comunicación, fechas UTC, commit y latencias; timeout configurable y cierre mediante contextos del SDK.
- 26 pruebas unitarias offline con mocks superadas; guía de ejecución y lista de validación manual en experiments/README.md.
- Sin dependencias nuevas, acceso al VPS, integración real ni mediciones de memoria. Compatibilidad efectiva con la instalación oficial pendiente de comprobación manual. No se avanza a F3.6 ni se fusiona con main.

## v0.1.0 — 2026-11-28 — F1
- Prototipo estático responsive, tres consultas ficticias, inspector de cinco herramientas y exportación CSV/JSON.
- LIVE bloqueado; CSP sin conexiones externas; gráficos HTML nativos.
- Workflow Pages para main y guía de validación; pruebas de navegador y despliegue pendientes.
- F0 aprobada por el responsable.

## v0.0.1 — 2026-11-27 — F0
- Plan, arquitectura, decisiones y modelo de amenazas iniciales.
- Cloudflare Tunnel elegido; Quick Tunnel temporal sin dominio; HTTP JSON.
- Entornos virtuales y systemd, opción Docker futura.
- Plantilla de configuración sin secretos y reglas para agentes.
- Sin código de ejecución, despliegue, cambios VPS ni llamadas OpenRouter. Validación documental pendiente del responsable.
