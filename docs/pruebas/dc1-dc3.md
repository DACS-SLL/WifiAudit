# Verificación del contrato DC1–DC3, versión 0.2

19/11/2026 · rama `feat/backendDc1Dc3` · Python 3.14.

Ejecutar desde la raíz con `python -m pytest -q` usando `.venv`.
La suite local de esta versión aprobó **33 pruebas**. Incluye:

- Dos mediciones con el mismo `assetId`, IDs internos distintos y snapshot histórico.
- Permiso de evaluación ausente, de otro radio, de otro alcance, vencido o revocado.
- Permiso `passiveDiscovery` válido para ingestión `detected` y rechazo de los cinco casos negativos.
- `signalPercent` y `signalDbm` sin conversión, valores faltantes y límites.
- Fechas con zona, futuro incoherente y dato detectado antiguo.
- Rechazo de un mismo `assetId` con otro SSID y de campos legados/extra.
- Clasificación basada en `securityProtocol`; `wifiStandard` no altera el resultado.
- Acceso por token, lista vacía, paginación, rollback de escritura, reinicio y OpenAPI actual.

El ejemplo `python -m scripts.demo_backend` registra una observación sintética,
comprueba rechazo 403, crea permiso de evaluación y recupera el resultado tras reinicio.
El workflow de GitHub ejecuta pytest en cada push y PR. Esta verificación acredita el
backend; no acredita el motor en vivo, interfaz integrada ni revisión humana.

La suite emite un aviso de deprecación del TestClient con httpx, sin fallos.
