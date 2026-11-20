# AM2–AM3 · Integración con el contrato oficial 0.2

La única fuente normativa es [docs/contrato-api.md](../contrato-api.md). Este documento
explica qué consume la interfaz; no crea rutas ni campos alternativos.

## Modos

- `file://` y sitios públicos: demostración con datos sintéticos, identificada como
  **API SIMULADA**. No hay permisos ni auditorías reales.
- `http://127.0.0.1:8765`: interfaz y proxy local, identificada como **API LOCAL**.
  `scripts/serve_frontend.py` reenvía `/api/v1/*` al backend en `127.0.0.1:8000` y
  añade el token desde el entorno del proceso. El navegador nunca recibe ese token.
  No se usa `apiBase`, parámetro de URL, `localStorage` ni CORS para credenciales.

## Inventario

`GET /api/v1/networks?limit=100&offset=0` devuelve `{items,limit,offset}`.
Cada fila contiene `assetId`, `ssid`, `wifiStandard`, `securityProtocol`, `cipher`,
`authentication`, `channel`, `signalPercent`, `signalDbm`, `observedAt`, `createdAt`,
`source` y `note`. La pantalla muestra los valores presentes con sus unidades;
no convierte una medida de señal en otra. El estándar no se interpreta como seguridad.
La lista vacía muestra un estado vacío; un error oculta los datos anteriores.

## Permiso de evaluación

`POST /api/v1/authorizations` usa `assetId`, `confirmed: true`, `actorName`,
`scope: "configurationAssessment"` y `validForMinutes` (1–1440). La respuesta trae
`id`, `grantedAt`, `expiresAt` y `revokedAt`. La interfaz conserva el ID únicamente en
memoria de la pestaña actual; al recargar se vuelve a confirmar. Un permiso registrado
puede vencer o revocarse: el backend decide su validez al ejecutar la operación.

`passiveDiscovery` pertenece al motor y a la ingestión de observaciones detectadas;
esta pantalla no lo concede ni inicia captura WiFi.

## Auditoría e historial

`POST /api/v1/audits` usa `assetId`, `authorizationId` y
`operation: "configurationAssessment"`. El backend devuelve el resultado y su ID
interno. `GET /api/v1/audits?limit=100&offset=0` devuelve resultados persistidos.
La interfaz muestra `level`, `explanation`, `ruleId`, `rulesVersion`, recomendaciones
y limitaciones sin calcular ni modificar el nivel. `completed` significa evaluación
terminada, no que la red sea segura.

## Errores y límites

El cuerpo de error oficial es `{ "error": { "code": "...", "message": "..." } }`.
La interfaz muestra `message` y conserva el código para diagnóstico. 401 indica token
local inválido; 403, permiso inválido; 404, registro ausente; 409, conflicto de
identidad; 422, entrada inválida; 503, servicio o almacenamiento no disponible.

El backend 0.2 no ofrece rutas para pruebas activas, diccionarios, alertas ni informes.
Esos módulos permanecen pendientes de integración en modo local. El prototipo abierto
como archivo permite enseñar su flujo simulado de forma separada.
