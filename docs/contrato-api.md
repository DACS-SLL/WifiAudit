# DC1 · Contrato oficial de API 0.2

Preparado por Daniel Casas el 19/11/2026 e integrado en main mediante el PR #1.
La interfaz de Álvaro adapta AM2–AM3 a este contrato en su rama. La [versión anterior](contrato-api-v01.md)
queda archivada para trazabilidad. Campos JSON lowerCamelCase y fechas ISO 8601 con zona.

Base local: `http://127.0.0.1:8000/api/v1`. Todas las rutas de datos exigen
`Authorization: Bearer <token local>`; `/health` no exige token. No poner el token
en una página pública, URL ni localStorage. No hay CORS habilitado por defecto.

## Identidad y medición

`assetId` es la identidad pública estable del radio. `ssid` es su nombre y no concede permiso.
Cada POST de observación crea un ID **interno** y conserva las anteriores. `GET /networks`
devuelve la última medición de cada `assetId`. Auditorías conservan un snapshot de la
medición exacta utilizada. Un `assetId` con otro SSID devuelve 409 y requiere revisión.

`POST /networks` con token:

```json
{
  "assetId":"lab-radio-01","ssid":"Laboratorio sintético",
  "wifiStandard":"802.11ax","securityProtocol":"WPA2",
  "authentication":"PSK","cipher":"CCMP","channel":6,
  "signalPercent":74,"signalDbm":null,
  "observedAt":"2026-11-19T15:00:00Z","source":"synthetic","note":"Ejemplo"
}
```

La respuesta 201 contiene estos datos y `createdAt` generado por el servidor, sin ID
interno. `source` admite `manual`, `synthetic` y `detected`. Para `detected` se exige
además `passiveAuthorizationId` válido para ese `assetId` y alcance antes de guardar.
El motor debe comprobar su autorización privada **antes de consultar** el entorno;
el backend comprueba el permiso otra vez al recibir el dato detectado. La API no ejecuta
una consulta WiFi por sí misma. El registro privado delimita SSID y BSSID; la API
valida vigencia y revocación. Ambos controles deben aprobarse antes del escaneo real.
Después del filtro, el motor envía automáticamente cada lectura real a `POST /networks`.
La ejecución con un fixture `--input` es sintética y no se guarda automáticamente.

Ambas señales son opcionales e independientes: porcentaje 0–100 y potencia -150–0 dBm.
La medida ausente es `null`, sin conversión. `observedAt` requiere zona y se normaliza a UTC;
`createdAt` viene del reloj del servidor. Más de cinco minutos en el futuro se rechaza.
Una observación `detected` de más de 24 horas se rechaza para evitar mostrarla como actual.
Las manuales/sintéticas históricas se admiten con su fecha original.

## Permisos y evaluación

`POST /authorizations`:

```json
{"assetId":"lab-radio-01","confirmed":true,"actorName":"Operador de prueba","scope":"configurationAssessment","validForMinutes":60}
```

`scope` puede ser `passiveDiscovery` o `configurationAssessment`. El primero puede
registrarse antes de la medición; el segundo exige una observación existente. La respuesta
201 trae `id`, `assetId`, alcance, actor declarado, `grantedAt`, `expiresAt` y `revokedAt`.
`actorName` es una declaración, no una identidad verificada. Vigencia 1–1440 minutos.
`POST /authorizations/{id}/revoke` revoca sin borrar historial.
`GET /authorizations/{id}/validity?assetId=...&scope=passiveDiscovery` exige token y
devuelve el permiso solo si está vigente, corresponde al radio y tiene el alcance
solicitado; en otro caso devuelve 403. El motor consulta esta ruta para **todos** los
radios configurados antes de ejecutar `netsh`. El backend vuelve a comprobar el permiso
en `POST /networks` para cerrar la ventana entre escaneo y guardado.

`POST /audits`:

```json
{"assetId":"lab-radio-01","authorizationId":"<id del permiso>","operation":"configurationAssessment"}
```

La respuesta 201 incluye ID interno de auditoría, snapshot, `startedAt`, `finishedAt`,
`durationMs`, estado `completed` y `result` (`level`, explicación, regla, versión,
recomendaciones y límites). `completed` significa evaluación terminada, no red segura.
El backend rechaza permiso ausente, vencido, revocado, de otro `assetId` o de otro alcance
antes de evaluar o guardar. Las reglas leen `securityProtocol`; `wifiStandard` no afecta
el nivel. No hay captura ni prueba de contraseñas en esta versión.

## Rutas de lectura

| Ruta | Resultado |
| --- | --- |
| GET `/networks?limit=50&offset=0` | Última observación por `assetId`, lista vacía `[]` |
| GET `/networks/{assetId}` | Última observación del radio |
| GET `/networks/{assetId}/observations` | Mediciones anteriores, sin exponer sus IDs internos |
| GET `/audits?assetId=...&limit=50&offset=0` | Historial, filtro opcional |
| GET `/audits/{id}` | Resultado histórico exacto |

Las listas devuelven `{items,limit,offset}`; `limit` va de 1 a 100.
Los errores devuelven `{ "error": { "code": "...", "message": "..." } }`.
401: token ausente o inválido; 403: permiso inválido; 404: registro inexistente;
409: conflicto de identidad; 422: entrada/fecha inválida; 503: almacenamiento no disponible.
Los detalles internos y los valores sensibles no se reflejan en la respuesta.

El [OpenAPI ejecutable](openapi.json) corresponde a este contrato y se verifica en CI.
La [matriz de integración](decisiones-integracion.md) especifica responsables y evidencias.
