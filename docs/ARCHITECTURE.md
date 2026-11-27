# Arquitectura

```mermaid
flowchart TD
  U[Usuario] --> P[GitHub Pages]
  P --> D[DEMO estática]
  P -->|HTTPS LIVE autenticado| C[Cloudflare]
  T[cloudflared en VPS] -->|Conexión saliente 7844| C
  T --> B[FastAPI localhost:8000]
  B --> A[Agente con límites]
  A -->|stdio| M[MCP oficial INE]
  M --> I[API INE]
  A -->|HTTPS| O[OpenRouter]
  A --> S[SQLite privada]
```

La flecha del túnel indica quién inicia la conexión; el tráfico de aplicación viaja en ambos sentidos. No abrir puertos entrantes 80/443/8000 para este proyecto; mantener administración SSH restringida y servicios preexistentes intactos. Permitir salida 7844 TCP/UDP según transporte, HTTPS y DNS necesarios. MCP no escucha en red. Quick Tunnel genera hostname variable, no requiere dominio, no ofrece garantía de disponibilidad ni SSE; no es producción. Probar con backend inocuo y autenticación antes de conectar servicios de pago. La opción de correo de Quick Tunnel requiere navegador interactivo; no sustituye autorización de backend. Ver [documentación](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/) y [firewall](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/configure-tunnels/tunnel-with-firewall/).

## Componentes
Frontend estático: historial local opcional, chat, gráficos, evidencias y trazas sanitizadas. URL LIVE configurable; ningún secreto permanente. Backend: FastAPI, un worker inicialmente, cola acotada, cliente MCP y OpenRouter, validadores, cálculos permitidos, SQLite con TTL. MCP hijo aislado con entorno mínimo sin clave de inferencia. Agente: interpretar, validar llamada autorizada, obtener datos, comprobar unidad/periodo/territorio, calcular, responder con citas o abstenerse. No confiar en instrucciones del modelo ni ejecutar código que genere. Estado de MCP aislado por consulta/usuario.

## Organización futura
frontend/, backend/{agent,mcp_client,llm,security,analytics,storage}/, deployment/{systemd,cloudflare}/, tests/{unit,integration,security,benchmark}/, .github/workflows/. Publicar solo frontend. Instalación inicial uv + .venv + systemd, dependencias bloqueadas, configuración y datos externos; futura imagen Docker y volúmenes sin reescribir agente. Sin modelos locales, Redis ni bases vectoriales inicialmente.
