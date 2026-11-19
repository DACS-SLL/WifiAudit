# Contrato de integración — AM2 y AM3

Este documento define el contrato que consume la interfaz de Álvaro. El prototipo sigue funcionando sin servidor mediante un adaptador simulado, pero usa las mismas formas de datos y mensajes que deberá exponer el backend.

## Base y formato

- Base configurable: `?apiBase=https://servidor-ejemplo` o `localStorage.wifiaudit-api-base`.
- Las rutas se resuelven desde la base, por ejemplo `https://servidor-ejemplo/v1/inventory`.
- Contenido: `application/json; charset=utf-8`.
- Las fechas se entregan en ISO 8601 con zona horaria, por ejemplo `2026-11-19T19:30:00-05:00`.
- La interfaz presenta fechas en formato local y duraciones como `HH:MM:SS`.
- No se transmiten ni almacenan contraseñas, BSSID, MAC, direcciones IP ni perfiles inalámbricos.

## Inventario

### `GET /v1/inventory`

Respuesta con datos:

```json
{
  "items": [
    {
      "id": "lab-01",
      "name": "Laboratorio-A",
      "channel": 6,
      "signalDbm": -58,
      "protocol": "WPA2",
      "cipher": "CCMP",
      "access": "Pendiente",
      "evaluation": "Revisar",
      "note": "Configuración observada en datos de laboratorio."
    }
  ],
  "meta": {
    "source": "Inventario de laboratorio",
    "observedAt": "2026-11-19T19:30:00-05:00"
  }
}
```

- `id`: identificador de la red de laboratorio, texto no sensible.
- `name`: nombre saneado de la red.
- `channel`: número de canal; para conexión cableada puede ser `null`.
- `signalDbm`: número expresado en **dBm**; para conexión cableada puede ser `null`.
- `protocol` y `cipher`: texto controlado por el backend.
- `access`: `Pendiente` o `Autorizada`.
- `evaluation`: `Pendiente`, `Aprobada`, `Revisar`, `No apta` o `No aplica`.

Respuesta vacía válida:

```json
{ "items": [], "meta": { "source": "Inventario de laboratorio" } }
```

## Autorización por red

### `POST /v1/authorizations`

Solicitud:

```json
{ "networkId": "lab-01", "confirmed": true }
```

Respuesta:

```json
{
  "networkId": "lab-01",
  "status": "Autorizada",
  "message": "Autorización registrada.",
  "authorizedAt": "2026-11-19T19:31:00-05:00"
}
```

La confirmación es específica por red. Una autorización no habilita otra red.

## Resultados y alertas para las siguientes integraciones

- Resultado: `id` (`AUD001` y consecutivos), `networkId`, `createdAt`, `status`, `durationSeconds`, `result`.
- Alerta: `id`, `networkId`, `reason`, `confidence`, `status`.
- Diccionario: `id`, `name`, `status`, `allowed`.

## Errores que debe devolver el backend

Todos los errores usan `{ "code": "CODIGO", "message": "Mensaje comprensible" }`.

| HTTP | Código | Mensaje mostrado |
|---|---|---|
| 400 | `VALIDATION_ERROR` | Revisa los campos obligatorios e inténtalo otra vez. |
| 403 | `NETWORK_NOT_AUTHORIZED` | La red seleccionada no tiene autorización vigente. |
| 404 | `NETWORK_NOT_FOUND` | La red seleccionada ya no está disponible. |
| 409 | `JOB_ALREADY_RUNNING` | Ya existe una prueba en curso para esta red. |
| 422 | `AUTH_CONFIRMATION_REQUIRED` | Debes confirmar propiedad y permiso para esta red. |
| 503 | `SERVICE_UNAVAILABLE` | No se pudo consultar el servicio. Intenta nuevamente. |

## Condiciones para declarar integración real

La integración se considera real solo cuando el backend implementa estas rutas, acepta solicitudes desde el origen del frontend mediante CORS y se ejecutan las evidencias documentadas. Mientras no haya URL y respuestas del servidor, el indicador de la interfaz debe decir **API simulada**.
