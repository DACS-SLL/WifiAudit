# DC4 · Contrato de API 0.3.1 en preparación

Preparado por Daniel Casas el 21/11/2026 en `feat/backendDc4`. La versión 0.2
integrada en main queda [archivada](contrato-api-v02.md). Las rutas 0.2 siguen
vigentes; esta rama añade gestión local de diccionarios, validación previa de captura
controlada y entrega de alertas saneadas. La captura se ejecuta localmente y no tiene
una ruta HTTP de inicio: el ejecutor consulta al backend antes, durante y justo antes de
confirmar una captura. Campos JSON
lowerCamelCase y fechas ISO 8601 con zona.

Base local: `http://127.0.0.1:8000/api/v1`. Todas las rutas de datos exigen
`Authorization: Bearer <token local>`; `/health` no exige token. No poner el token
en una página pública, URL ni localStorage. No hay CORS habilitado por defecto.

## Extensión local de política de organización

`GET /policy/status` (con Bearer) devuelve `mode`, `organization`, `rulesVersion` y
`chiefApprovalRequired`. En el modo de demostración, `mode=demonstration` y las
reglas fijas siguen vigentes. Con `WIFIAUDIT_INSTALLABLE_MODE=1`, el servidor solo
arranca si se cargó una política firmada con las ocho reglas obligatorias.

En ese modo `POST /authorizations` exige además
`X-WiFiAudit-Chief-Token: <credencial del jefe>`. Su ausencia o un valor incorrecto
devuelve 403 `chief_approval_required`. El operador nunca envía esa credencial desde
el navegador: el jefe usa la herramienta local documentada en
[instalacion-jefe.md](instalacion-jefe.md). Las auditorías nuevas registran la versión
de la política aplicada; las ya guardadas conservan su resultado anterior. Esta
extensión no crea usuarios ni sincronización en línea.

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

`scope` admite `passiveDiscovery`, `configurationAssessment`, `controlledCapture` y
`controlledCredentialTest`. Solo el primero puede registrarse antes de la medición;
los otros tres exigen una observación existente. Los alcances controlados no disponen
de rutas que ejecuten captura o prueba. La respuesta
201 trae `id`, `assetId`, alcance, actor declarado, `grantedAt`, `expiresAt` y `revokedAt`.
`actorName` es una declaración, no una identidad verificada. Vigencia 1–1440 minutos.
`POST /authorizations/{id}/revoke` revoca sin borrar historial.
`GET /authorizations/{id}/validity?assetId=...&scope=controlledCapture` exige token y
devuelve el permiso solo si está vigente, corresponde al radio y tiene el alcance
solicitado; en otro caso devuelve 403. Admite cualquiera de los cuatro alcances. El motor
consulta `passiveDiscovery` para **todos** los radios configurados antes de ejecutar
`netsh`; el ejecutor EP4 consulta `controlledCapture` antes de invocar el proveedor,
lo vuelve a consultar periódicamente mientras captura y otra vez antes de guardar.
Una revocación durante la ejecución activa la cancelación y elimina la evidencia parcial.
El backend vuelve a comprobar `passiveDiscovery` en `POST /networks` para cerrar la
ventana entre escaneo y guardado.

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
| POST `/alerts` | Registra una alerta EP5 saneada ligada a observación y permiso `passiveDiscovery` |
| GET `/alerts?assetId=...&limit=50&offset=0` | Alertas para la aplicación, filtro opcional |

Las listas devuelven `{items,limit,offset}`; `limit` va de 1 a 100.
Los errores devuelven `{ "error": { "code": "...", "message": "..." } }`.
401: token ausente o inválido; 403: permiso inválido; 404: registro inexistente;
409: conflicto de identidad; 422: entrada/fecha inválida; 503: almacenamiento no disponible.
Los detalles internos y los valores sensibles no se reflejan en la respuesta.

El [OpenAPI ejecutable](openapi.json) corresponde a este contrato y se verifica en CI.
La [matriz de integración](decisiones-integracion.md) especifica responsables y evidencias.

## DC4 · Diccionarios locales de ensayo

Estas rutas requieren el mismo token local. Guardan el contenido únicamente en la
base SQLite privada y devuelven metadatos; nunca devuelven entradas del diccionario.
No inician captura ni pruebas de credenciales.

| Ruta | Solicitud / respuesta |
| --- | --- |
| POST `/dictionaries?name=lab-01` | Cuerpo `text/plain` UTF-8, máximo 64 KiB y 1000 entradas; 201 con ID, nombre, tamaño, cantidad, SHA-256, `createdAt` y `removedAt=null` |
| GET `/dictionaries?limit=50&offset=0` | Lista paginada de diccionarios disponibles, sin contenido |
| GET `/dictionaries/{id}` | Metadatos del registro, incluso si fue retirado |
| DELETE `/dictionaries/{id}` | Retira el contenido y conserva metadatos; repetir no duplica cambios |

El nombre admite 1–80 caracteres alfanuméricos iniciales y después letras, números,
espacio, punto, guion o guion bajo. Se rechazan archivos vacíos, binarios, líneas
vacías, entradas de más de 128 caracteres y más de 1000 entradas. 413 indica exceso
de tamaño; 422 indica entrada inválida. El contenido no se refleja en errores.
La eliminación es **lógica**: SQLite, su WAL y las copias de respaldo pueden conservar
restos hasta el mantenimiento y eliminación de los archivos privados de laboratorio.

La base migra automáticamente de los esquemas 2 o 3 al 4 sin borrar observaciones,
auditorías ni diccionarios. Respaldar cualquier base real antes de abrirla con la versión 0.3.1;
no hay migración inversa. El esquema 1 sigue bloqueado.

Se admiten dos nuevos alcances de permiso, `controlledCapture` y
`controlledCredentialTest`, cada uno ligado a un `assetId`. Conceder el permiso no
ejecuta nada. Las rutas de trabajos y cancelación aún no están habilitadas; ver
[decisiones DC4](decisiones-dc4.md).

## EP4 · Captura controlada local

El ejecutor local valida `controlledCapture` mediante la ruta de vigencia antes y durante
el proveedor, además de una comprobación final antes del commit de evidencia. Una captura
válida debe corresponder al radio, cliente y sesión privados autorizados y demostrar una
secuencia ordenada de mensajes 1–4 del mismo intercambio EAPOL: 1/2 comparten contador de
repetición y 3/4 comparten el contador siguiente. Un paquete
EAPOL aislado, una captura vacía o una identidad distinta terminan en `failed` y no
producen referencia pública. La cancelación durante el guardado elimina tanto el
artefacto como el manifiesto privado antes de terminar en `cancelled`.

Los manifiestos privados se purgan al iniciar el servicio, antes de cada trabajo y cada
cinco minutos mientras el servicio está activo. La retención predeterminada es de 24 horas.
No existe una ruta HTTP de captura ni se exponen BSSID, MAC del cliente o sesión.

## EP5 · Alertas saneadas

El motor obtiene la línea base de la última observación persistida por `assetId`, no del
escaneo actual. Por ello puede alertar si solo aparece un radio desconocido anunciando el
SSID autorizado y el radio legítimo está ausente. Si está configurada la sal local privada,
deriva un `radioRef` no reversible para cada candidato. Envía únicamente
indicadores, nivel, puntaje, límites, `assetId` y fecha a `POST /alerts`. El backend
exige una observación existente y un permiso `passiveDiscovery` vigente. La aplicación
puede consumir `GET /alerts`; la presentación visual se completa en EP6. Las respuestas
no incluyen BSSID, sal local ni identificador del permiso.
