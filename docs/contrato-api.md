# DC1 · Contrato de API v0.1

> **Actualización 19/11/2026:** el equipo decidió evolucionar este contrato.
> Ver [acuerdos de integración 0.2](decisiones-integracion.md). Los nombres y rutas
> descritos abajo representan la implementación 0.1; aún no son la versión integrada.

Autor responsable: Daniel Casas. Preparado con asistencia de IA el 16/11/2026.
Estado: propuesta implementable; pendiente de revisión de Enyelbert y acuerdo con Álvaro.

## Para qué sirve

Este documento acuerda el idioma de comunicación entre pantalla, servidor y motor.
Álvaro dibuja los datos que responde el servidor. Enyelbert entrega observaciones.
Daniel guarda los datos, comprueba permisos y calcula la evaluación.

Base local: `http://127.0.0.1:8000/api/v1`. JSON UTF-8; campos lowerCamelCase;
fechas ISO 8601 UTC con zona. Los identificadores son opacos: no deducir su formato.
Un nombre de red no identifica por sí solo un equipo. En producción el motor deberá
mantener una identidad estable del activo autorizado; esta versión registra alias manuales.

## Acceso y alcance

Todas las rutas `/api/v1` exigen `Authorization: Bearer <WIFIAUDIT_API_TOKEN>`.
El operador configura un token aleatorio de al menos 32 caracteres, fuera de Git.
Es una API local de un operador; no implementa cuentas, roles ni autenticación multiusuario.
El token da acceso al servicio, pero NO sustituye el consentimiento específico por red.
No guardar el token en el frontend publicado ni en localStorage. El backend no se publica en Vercel.

La operación implementada es `configurationAssessment`: evalúa metadatos ya registrados,
sin capturar tráfico ni ejecutar diccionarios. Las operaciones inalámbricas y trabajos
asíncronos se integrarán en DC4/DC5 y EP4; no se simula su éxito.

## Operaciones

| Método y ruta | Uso | Respuesta correcta |
| --- | --- | --- |
| GET `/health` (fuera de `/api/v1`) | Comprobar que el proceso responde | 200 |
| POST `/networks` | Registrar observación manual/sintética, sin autorización implícita | 201, red |
| GET `/networks?limit=50&offset=0` | Inventario; `limit` entre 1 y 100 | 200, `{items,limit,offset}` |
| GET `/networks/{id}` | Consultar una red | 200, red |
| POST `/networks/{id}/authorizations` | Registrar permiso para esa red | 201, autorización |
| POST `/authorizations/{id}/revoke` | Revocar permiso, conservando trazabilidad | 200, autorización |
| POST `/audits` | Validar permiso y evaluar configuración en una transacción | 201, auditoría |
| GET `/audits?networkId=...&limit=50&offset=0` | Historial persistido, filtro opcional | 200, `{items,limit,offset}` |
| GET `/audits/{id}` | Resultado y observación histórica | 200, auditoría |

Las redes de esta versión son observaciones inmutables. No hay PATCH ni DELETE: evita
que un cambio de identidad herede permisos o reescriba la evidencia de una auditoría.
El refresco del motor con identidad y revisiones requiere un contrato posterior acordado.

### 1. Registrar una red

`POST /networks`:

```json
{"name":"Laboratorio A","channel":6,"signalDbm":-58,"protocol":"WPA2","cipher":"CCMP","authentication":"PSK","source":"synthetic","note":"Ejemplo sin datos reales"}
```

Respuesta: los mismos campos más `id` generado y `createdAt`. `channel`, `signalDbm`,
`protocol`, `cipher`, `authentication` pueden ser `null` cuando no se conocen.
Canal entero 1–233, señal entre -150 y 0 dBm, nombre 1–120 caracteres.
`source`: `synthetic` o `manual`; no declarar detección real todavía.
No se admiten campos extra como `authorized`, `evaluation`, claves o capturas.
Registrar una red no inicia operaciones ni confirma su propiedad.

### 2. Autorizar la red

`POST /networks/{id}/authorizations`:

```json
{"confirmed":true,"actorName":"Daniel Casas","scope":"configurationAssessment","validForMinutes":60}
```

Respuesta: `id`, `networkId`, `actorName`, `scope`, `grantedAt`, `expiresAt`, `revokedAt`.
El servidor calcula las fechas; vigencia entre 1 y 1440 minutos. `confirmed` debe ser
el booleano `true`, nunca un texto. `actorName` es una declaración del operador,
no una identidad verificada. El permiso siempre corresponde a una red y un alcance.
La revocación es idempotente y no elimina auditorías anteriores.

### 3. Evaluar y guardar

`POST /audits`:

```json
{"networkId":"<id de la red>","authorizationId":"<id del permiso>","operation":"configurationAssessment"}
```

Respuesta: `id`, `networkId`, `authorizationId`, `operation`, `status`, `startedAt`,
`finishedAt`, `durationMs`, `networkSnapshot` y `result`.
`status=completed` solo indica que la evaluación de metadatos terminó; no que la red sea segura.
`result` contiene `level`, `explanation`, `ruleId`, `rulesVersion`, `recommendations`, `limitations`.
Valores de `level`: `highRisk`, `review`, `unknown`, `notApplicable`.
El historial conserva la entrada y resultado originales aunque cambien las reglas.
Solicitudes repetidas válidas crean auditorías distintas; la UI debe impedir doble envío.

### Errores

```json
{"error":{"code":"authorization_invalid","message":"El permiso no es válido para esta red u operación."}}
```

| HTTP | Código | Acción de la pantalla |
| --- | --- | --- |
| 401 | `authentication_required` | Solicitar acceso local válido; no repetir indefinidamente |
| 403 | `authorization_invalid` | Pedir permiso nuevo para la red, comprobar vigencia/revocación |
| 404 | `not_found` | Actualizar la selección; no sustituir por la primera red |
| 422 | `validation_error` | Corregir formulario; `fields` identifica campos sin devolver valores sensibles |
| 500 | `internal_error` | Comunicar el fallo; no mostrar una auditoría como completada |
| 503 | `storage_unavailable` | Mostrar indisponibilidad y permitir reintento; no presentar datos falsos |

Un rechazo no crea auditoría. Fallos de escritura revierten la transacción.
Una lista vacía se representa como `items: []`, no como error ni datos precargados.

## Adaptación del prototipo de Álvaro

| Prototipo actual | API propuesta | Qué cambiar |
| --- | --- | --- |
| `name`, `channel`, `protocol`, `cipher` | mismos nombres | No inferir valores faltantes |
| `signal: "−58 dBm"` | `signalDbm: -58` | Formatear unidad en pantalla; `null` → Desconocida |
| `cipher: "SAE"` | `authentication: "SAE"`, cifrado observado aparte | SAE no es cifrado; no inventar CCMP |
| `access`, `authorizations` locales | respuesta del servidor al autorizar/auditar | localStorage no concede permisos |
| `automaticEvaluation()` | `audit.result` | Mostrar explicación y límites; evitar etiqueta «Aprobada» |
| `duration: "00:02:15"` fija | `durationMs` medida | No fabricar tiempos |
| historial precargado | GET `/audits` | Separar claramente modo demostración y API |

No se modifica ni integra la rama `Alvaro` con este contrato. El frontend puede seguir
siendo HTML/JS; no necesita una migración a React para consumir estos endpoints.
La API no habilita CORS por defecto. Para integrar el navegador, acordar un mismo
origen local o una lista explícita de orígenes; no usar `*` con credenciales.

## Revisión humana pendiente

- [ ] Enyelbert confirma identidad, unidades y campos que podrá producir EP2/EP3.
- [ ] Álvaro confirma mapeo de pantallas, estados vacíos y errores.
- [ ] Enyelbert revisa DC1 antes de marcarlo aprobado.
- [ ] Los tres registran su acuerdo y cualquier cambio de versión en el PR.

Referencia de implementación: [FastAPI, pruebas con TestClient](https://fastapi.tiangolo.com/tutorial/testing/).
El esquema ejecutable estará en `/openapi.json` y se exportará a `docs/openapi.json`.
