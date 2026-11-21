# DC4 · Propuesta de contrato para pruebas controladas

**Fecha:** 21/11/2026. **Responsable y revisor:** Daniel Casas.
**Estado:** propuesta para acordar con Enyelbert y Álvaro; no habilita ejecución real.
**Base:** contrato API 0.2 integrado en `main`, plan DC4 y RF05–RF08.

## Situación y límite actual

La API 0.2 solo evalúa metadatos de configuración mediante una auditoría síncrona
`configurationAssessment` con estado `completed`. No hay captura de autenticación,
prueba de diccionario, trabajo en segundo plano ni cancelación. El token local controla
acceso al servicio; los permisos por radio son independientes. Enyelbert aún debe
aportar equipo compatible, autorización específica y evidencia de EP4. Hasta entonces,
la interfaz debe mostrar esas operaciones como pendientes, sin simular éxito real.

## Decisión propuesta: permisos y alcance

Mantener `passiveDiscovery` y `configurationAssessment` sin cambios. Para operaciones
nuevas, proponer **dos alcances separados**:

| Alcance | Autoriza | No autoriza |
| --- | --- | --- |
| `controlledCapture` | Captura limitada a un radio y cliente propios del laboratorio | Descubrir otros radios, probar diccionarios o alterar la conexión |
| `controlledCredentialTest` | Probar un conjunto de ensayo aprobado contra evidencia privada válida del mismo radio | Capturar, escanear otros radios o usar evidencia de otra sesión |

Ambos permisos deben tener `assetId`, operador, confirmación, concesión, vencimiento y
revocación. Para producción vendible hará falta identidad verificable y gestión de
roles; `actorName` en 0.2 es una declaración y no prueba propiedad. La API debe
rechazar permiso ausente, vencido, revocado, de otro radio o alcance **antes** de
crear trabajo. El adaptador o ejecutor también comprobará el permiso justo antes de
actuar. Una revocación durante la operación solicitará cancelación.

## Decisión propuesta: recursos de API 0.3

Esta ampliación requiere versión 0.3 de contrato y OpenAPI. No se reutiliza
`POST /audits` para trabajos activos; seguirá representando la evaluación de
configuración síncrona ya integrada.

| Ruta propuesta | Función | Regla principal |
| --- | --- | --- |
| `POST /dictionaries` | Registrar un archivo de ensayo local | Aceptar UTF-8, máximo 64 KiB y 1–1000 entradas; rechazar vacío, binario y líneas >128 caracteres; sin ruta arbitraria del cliente |
| `GET /dictionaries` | Listar solo metadatos | ID opaco, nombre, tamaño, cantidad, hash, fecha y disponibilidad; nunca palabras |
| `DELETE /dictionaries/{id}` | Retirar el archivo privado | Mantener metadatos necesarios para trazabilidad, sin servir el contenido |
| `POST /jobs` | Solicitar `controlledCapture` o `controlledCredentialTest` | Exigir permiso válido, límite y radio; para prueba de diccionario, ID de diccionario y evidencia privada del mismo radio |
| `GET /jobs/{id}` | Consultar estado y resultado saneado | No exponer ruta privada, candidatos, claves ni captura |
| `POST /jobs/{id}/cancel` | Solicitar cancelación | Idempotente; no convertir un trabajo terminado en cancelado |

El archivo y la evidencia se guardan fuera de Git y fuera de respuestas públicas.
Los IDs son opacos. El hash permite comprobar integridad, no autoriza el contenido.
Los errores siguen `{error:{code,message}}` y los campos JSON siguen lowerCamelCase.
La UI debe distinguir trabajos `synthetic` de trabajos con evidencia real.

## Ciclo de vida y límites

`pending → running → completed | cancelled | timedOut | failed`.
Desde `pending` puede pasar directamente a `cancelled` o `failed`. Una solicitud de
cancelación durante `running` queda registrada como `cancelRequested`; el ejecutor
debe reconocerla y finalizar como `cancelled`. Un límite de tiempo se aplica tanto
al ejecutor como al registro del estado; no se afirma éxito por ausencia de error.
Una solicitud repetida de cancelación devuelve el estado actual sin duplicar trabajo.

Propuesta de límites iniciales del MVP: **1 trabajo activo por radio**, duración
máxima configurable entre **1 y 10 minutos**, archivo de ensayo máximo **64 KiB**.
No habrá reintento automático. Un proceso interrumpido no debe reaparecer como
`running` tras reiniciar el servidor: se registra `failed` con causa saneada.

## Secuencia de entrega de Daniel

1. Acordar esta propuesta con Enyelbert (tipo de evidencia que EP4 producirá,
   capacidad real del adaptador y punto de cancelación) y Álvaro (estados y mensajes).
2. Implementar validación y gestión privada de diccionarios con casos de archivo
   vacío, formato inválido, exceso de tamaño, ID inexistente y retiro.
3. Implementar persistencia y estados de trabajos usando un ejecutor sintético
   marcado como tal para probar transiciones y cancelación. No llamarlo prueba WiFi.
4. Conectar el ejecutor real **solo después** de la evidencia y autorización EP4;
   repetir autorización, tiempo límite, cancelación y recuperación tras reinicio.
5. Actualizar contrato 0.3, OpenAPI, manual, memoria y matriz RF05–RF08. Daniel
   registra su auto revisión en el PR con commit, resultados y límites.

## Decisiones que Daniel debe cerrar con el equipo

1. ¿Se adoptan los dos alcances propuestos o el laboratorio exige permisos aún
   más específicos por sesión y cliente? Elegir un solo alcance daría más autoridad
   de la necesaria a una operación.
2. ¿Qué referencia privada, producida por EP4, demuestra que la evidencia pertenece
   al mismo `assetId`, cliente y sesión? Sin esa relación DC5 no puede ejecutarse.
3. ¿Los límites propuestos (64 KiB, 1000 entradas, 10 minutos, un trabajo por radio)
   caben en el equipo de laboratorio y en el plazo del proyecto?
4. ¿Qué política de retención aplica a diccionarios y evidencia privada al terminar
   la demostración? Registrar responsable y plazo de eliminación.

La entrega DC4 puede aprobarse parcialmente como preparación técnica y validación
si EP4 no está disponible; la ejecución real y RF05–RF08 permanecerán pendientes.
No atribuir los resultados sintéticos a una red o cliente reales.
