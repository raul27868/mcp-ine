# F2 — Preparación segura del VPS

F1 validada por el responsable; Pages operativo según su confirmación. Rama f2-vps; versión objetivo 0.2.0, aún no validada.

## F2.1 Inventario de solo lectura
Ejecutar deployment/diagnostics/vps-inventory.sh con Bash como usuario habitual. No instala paquetes, no requiere sudo ni realiza conexiones de red intencionadas. Revisar salida antes de compartir: nombres de servicios, montajes y versiones pueden revelar detalles. Los listeners TCP se agrupan por tipo de dirección; no demuestran exposición efectiva. No compartir IP pública, hostname, claves, tokens, contraseñas ni configuración SSH completa. Confirmar aparte si hay servicios críticos y consola de recuperación del proveedor.

## Secuencia y aceptación
1. F2.1 Inventario: SO soportado, CPU, RAM disponible, swap, disco, herramientas y servicios; identificar restricciones.
2. F2.2 Seguridad: revisar firewall IPv4/IPv6, SSH efectivo, actualizaciones y servicios; confirmar recuperación antes de cambios. No cerrar puertos de servicios existentes.
3. F2.3 Usuario de servicio sin privilegios administrativos y directorios privados; comprobar permisos.
4. F2.4 Python/uv, entorno virtual y dependencias bloqueadas; sin modificar Python del sistema ni instalar Docker.
5. F2.5 FastAPI mínimo en 127.0.0.1 con endpoint health sin información sensible, systemd y límites adaptados al inventario; sin secretos, MCP o OpenRouter.
6. F2.6 Probar health local, reinicio, permisos, límites, consumo RAM/disco y ausencia de listener público nuevo; documentar rollback.

No abrir túnel público en F2; F6 es la fase de acceso LIVE. No usar claves de OpenRouter ni modificar servicios ajenos. No marcar pasos realizados sin evidencia. Configuración real privada fuera del repositorio. Los cambios se propondrán después del diagnóstico.
