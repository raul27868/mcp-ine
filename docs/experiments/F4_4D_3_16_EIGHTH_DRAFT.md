# F4.4D.3.16 — Borrador offline del octavo intento

**Estado: NO VALIDADO.** Entorno de desarrollo no disponible. No integrar en f4-openrouter ni ejecutar una inferencia. Este borrador no incluye habilitación de producción.

- Reutiliza el contrato delegado-final-v2 de D.3.15: Python renderiza evidencia y notas de alcance; el LLM confirma o se abstiene. Las primeras cinco peticiones conservan el perfil anterior.
- Prototipo de migración v7→v8 exclusivamente sobre fixtures temporales; conserva siete diarios y observaciones económicas, gasto de 454536 nano-USD y retención histórica de 1500000 nano-USD.
- Plazo compartido de 180 s para el permiso y el adaptador, con comprobación del tiempo restante. Sin nuevos POST, permisos ni cambio real del ledger.
- Pruebas propuestas: migración, archivo, permiso no reutilizable, plazo, bloqueo de ejecución real y respuesta final confirmada/abstención.

## Comprobar offline en un worktree separado
```bash
python3 -m unittest discover -s tests -p test_agent_eighth_query.py -q
python3 -m unittest discover -s tests -q
```

No ejecutar migraciones ni inferencias reales. Revisar código y resultados antes de completar la integración productiva. El CLI del módulo borrador no permite dichas operaciones.
