# F4.2A — OpenRouter Explorer 0.1.0 (solo lectura)

Ejecutar desde raíz del checkout, en VPS como mcp-ine:
python3 -m experiments.openrouter_explorer

Usa la clave privada ya configurada. --version no lee clave ni usa red. info, help y exit son locales. balance consulta GET /api/v1/key; models, refresh y primera búsqueda consultan GET /api/v1/models; catálogo en memoria, búsqueda por ID, páginas de 20, candidates (texto entrada/salida, tools, structured_outputs, contexto >=17500 y precios prompt/completion conocidos), model ID, select ID (solo selección local). next/prev. No ask, estimate, stats ni save en esta versión. No persiste respuestas ni claves, no modifica SQLite. No POST, no inferencia, no reintentos, ni redirecciones, ni proxy de entorno; TLS verificado, host y rutas fijas, respuesta limitada a 8 MiB, timeout socket 15 s y comprobación de plazo durante lectura (no garantía de plazo absoluto DNS/cabeceras). Errores sanitizados, sin cuerpos ni etiqueta de clave. No usar claves administrativas.

Saldo: /key informa límite restante de clave, NO saldo global. /credits requiere clave de gestión según documentación; no se consulta, account_remaining_usd queda null. Mantener separación de privilegios; antes de inferencia definir evidencia fiable de saldo de cuenta, sin relajar fail-closed. No tratar autenticación como autorización de gasto.

Precios prompt/completion del catálogo por token, vista de lista por millón; los demás se conservan literalmente sin inferir unidades. No constituyen límite máximo ni garantizan capacidades de cada ruta. No seleccionar un modelo definitivo por precio sin comprobar endpoint/proveedor, parámetros, cargos y límites. No completar campos ausentes con cero. Selección no autoriza inferencia. Las respuestas de catálogo son datos no confiables; no se muestran descripciones ni URLs externas. Refresco invalida selección. No exportar datos de cuenta a Git.

Documentación consultada 2026-12-12:
- https://openrouter.ai/docs/api/api-reference/api-keys/get-current-key
- https://openrouter.ai/docs/api/api-reference/models/get-models
- https://openrouter.ai/docs/api/api-reference/credits/get-credits

Validar offline: python3 -m unittest discover -s tests -v (110 esperadas: 96 previas + 14 nuevas). No ejecutadas por el agente. Luego, desde VPS, --version, info, balance, models, candidates, search, model/select de ID real, next/prev, refresh, exit. Comprobar límite de clave 2 USD, restante, reset y expiración; si faltan datos, informar sin inventar. No publicar salida completa de cuenta ni clave. Revisar autenticación real y catálogo antes de F4.2B. No se autoriza inferencia ni se modifica main.

## Corrección 0.1.1
Incidencia comunicada: models/candidates rechazan todo el catálogo con Invalid model ID. El patrón anterior ya admitía :free y :thinking; no se conoce el identificador real. Se amplía alfabeto ASCII seguro (+ @ ~) y longitud 512, se excluyen entradas inválidas y todas las copias de IDs duplicados, se muestra cobertura parcial y diagnóstico de caracteres por código Unicode, sin mostrar cadenas anómalas. Si ninguna entrada de un catálogo no vacío es utilizable, se rechaza. Los IDs no se modifican. Solo lectura; los formatos ampliados no autorizan inferencia. 113 pruebas esperadas, no ejecutadas por el agente. Repetir models, candidates e info en VPS y revisar diagnóstico.

## Corrección 0.1.2
Evidencia comunicada 2026-12-12 18:27:56 UTC: 434 recibidos, 409 aceptados, 25 IDs inválidos, 0 duplicados y 0 entradas inválidas. Cinco ejemplos de longitud 26–30 sin códigos inesperados; para estos ejemplos, el patrón anterior solo puede fallar por el primer carácter. No conocemos los IDs reales ni se presupone que los 25 compartan causa. Se admite el mismo alfabeto ASCII seguro en cualquier posición (1–512), manteniendo exclusión de controles, duplicados y aviso parcial. El diagnóstico incluye el primer código Unicode. Solo lectura, sin autorización de inferencia. Dos pruebas nuevas, total 115 esperado, no ejecutadas por el agente. Repetir catálogo e info; el tamaño puede variar.
