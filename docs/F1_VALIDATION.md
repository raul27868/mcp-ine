# F1 — v0.1.0: validación
F0 aprobada por el responsable. Rama f1-demo, pendiente de revisión. Demo estática sin llamadas a servicios; tres ejemplos ficticios. Gráficos nativos HTML meter (sin Plotly/CDN en esta fase para eliminar dependencias externas); Plotly se reconsiderará en F7. LIVE deshabilitado. No se guardan preguntas de forma persistente.

## Ejecución local
Desde la raíz: python3 -m http.server 8000 --bind 127.0.0.1 --directory frontend
Abrir http://127.0.0.1:8000.

## Publicación en Pages
Settings > Pages > Build and deployment > Source: GitHub Actions. El workflow despliega frontend/ al integrar en main. Para revisar antes de integrar, usar ejecución local o descargar rama. No activar LIVE.

## Aceptación manual (pendiente)
- [ ] Carga sin errores; versión 0.1.0 y DEMO visible; LIVE deshabilitado.
- [ ] Tres ejemplos muestran respuestas claramente simuladas y valores coherentes.
- [ ] Gráfico, Datos, Fuentes y LOG cambian correctamente.
- [ ] Cinco pasos expandibles con parámetros y resultados ilustrativos; cero llamadas reales.
- [ ] CSV y JSON contienen marca de simulación y coinciden con la tabla.
- [ ] Pregunta libre no reconocida: abstención explícita sin traza previa.
- [ ] Nueva consulta limpia la vista; historial permite recuperar ejemplos.
- [ ] Navegación por teclado, móvil y escritorio; sin desbordamiento horizontal.
- [ ] DevTools Network: solo recursos estáticos locales, sin llamadas a VPS/INE/OpenRouter.
- [ ] Texto HTML malicioso se muestra como texto, sin ejecución.
- [ ] Pages carga correctamente tras integración y activación.

No marcar pruebas sin ejecutarlas. No pasar a F2 hasta validar F1.
