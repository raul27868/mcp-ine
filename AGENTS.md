# Instrucciones para agentes de desarrollo

Leer README, docs/PLAN.md, docs/ARCHITECTURE.md, docs/SECURITY_MODEL.md y docs/DECISIONS.md antes de modificar código. Trabajar por fases, con cambios pequeños, pruebas reproducibles, versión visible y CHANGELOG actualizado. No pasar de fase sin validación explícita del responsable.

No acceder al VPS, modificar firewall/SSH, desplegar servicios ni consumir crédito sin autorización específica de la fase. No solicitar secretos por chat ni introducirlos en Git, frontend, fixtures, logs o prompts. Usar valores ficticios en pruebas y mocks; distinguirlos de ejecuciones reales. Nunca exponer MCP, FastAPI directo o administración a Internet. No habilitar LIVE sin controles y pruebas de seguridad. Tratar entradas, salidas de herramientas y del LLM como no confiables. No ejecutar código arbitrario producido por el modelo.

Mantener frontend estático independiente del backend, Python con uv y lockfile, configuración externa, SQLite fuera del árbol publicado y compatibilidad futura con Docker. Usar rama de trabajo y revisión para futuras fases; documentar decisiones, pruebas realizadas y pendientes. Publicar en Pages solo frontend. No afirmar que una prueba pasó si no se ejecutó.
