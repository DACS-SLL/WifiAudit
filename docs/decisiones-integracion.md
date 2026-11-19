# Acuerdos de integración · versión de diseño 0.2

Fecha: 19/11/2026. Responsable de consolidación: Daniel Casas.
Origen: decisiones del responsable del proyecto tras revisar las ramas de Álvaro y Enyelbert.
**Estado: acuerdos de diseño; implementación y pruebas de integración pendientes.**
Este documento prevalece sobre los campos contradictorios de `contrato-api.md` v0.1 y
`docs/api/contrato-am2.md` de la rama `Alvaro` hasta publicar un contrato ejecutable 0.2.
La API actual todavía usa el esquema 0.1; no declarar esta versión implementada.

## Identidad y mediciones

`assetId` es la identidad pública y estable del radio autorizado. `ssid` es el nombre
observado, nunca la identidad ni una prueba de propiedad. Cada medición y cada auditoría
reciben un ID interno propio para conservar historial; el inventario público se agrupa por
`assetId` y muestra la medición más reciente. El permiso se vincula a `assetId`, no a una
medición concreta. La base debe preservar las mediciones anteriores y sus resultados.
Si el mismo `assetId` aparece con otro SSID u otra identidad física, se registra un
conflicto para revisión; no se cambia el permiso silenciosamente.

## Campos de observación

| Campo | Acuerdo |
| --- | --- |
| `assetId` | Identidad pública opaca del radio autorizado |
| `ssid` | Nombre observado, protegido/saneado en evidencias compartidas |
| `wifiStandard` | Estándar de radio, por ejemplo `802.11ax`; no alimenta las reglas de seguridad |
| `securityProtocol` | Protocolo de protección, por ejemplo `WPA2` o `WPA3`; alimenta las reglas |
| `authentication` | Método observado; no inferir SAE desde una etiqueta genérica |
| `cipher` | Cifrado observado; SAE no pertenece aquí |
| `channel` | Entero 1–233 o `null` si se desconoce |
| `signalPercent` | Calidad 0–100 informada por la fuente; `null` si no se midió |
| `signalDbm` | Potencia recibida en dBm; `null` si no se midió |
| `observedAt` | Fecha de la medición con zona horaria, normalizada a UTC |
| `createdAt` | Fecha en que el servidor guardó la medición, generada por el servidor |
| `source` | `manual`, `synthetic` o `detected`, según el origen real |

Se conservan ambas formas de señal, cada una con su valor original y su unidad. No hay
conversión entre porcentaje y dBm. Cuando una fuente solo mida una, la otra es `null`.
La interfaz muestra la medida disponible con su unidad; si ambas existen, puede mostrar
ambas etiquetadas. Ninguna determina por sí sola el nivel de seguridad.

El servidor debe exigir `observedAt` con zona horaria, guardar `createdAt` con su propio
reloj y señalar o rechazar mediciones futuras/incoherentes según una tolerancia documentada.
Nunca reemplaza silenciosamente la hora declarada por la hora de recepción. La política
exacta de tolerancia y tratamiento de importaciones históricas se documentará antes de
habilitar ingestión `detected`.

## Permisos separados

1. `passiveDiscovery`: se comprueba **antes** de consultar el entorno. El motor de
   Enyelbert usa un registro local privado que identifica autorizador, fecha, vigencia,
   alcance y radios incluidos. El ejemplo sintético del repositorio no sustituye ese
   registro. Motor y backend deben acordar cómo se verifica revocación antes de integrar.
2. `configurationAssessment`: se comprueba en el backend antes de evaluar y guardar.
   Incluye `assetId`, operador que confirma, concesión, vencimiento y revocación.
   Un permiso para otro `assetId` o alcance se rechaza antes de crear auditoría.

Un token de acceso al servicio no sustituye ninguno de los dos permisos. La UI no
puede ser la única que los valida. No se guardan identificadores privados del laboratorio
en Git ni se presenta la declaración del operador como identidad verificada.

## Contrato único

La línea base es el contrato del backend en este repositorio. Daniel lo actualizará a
versión 0.2 y publicará OpenAPI antes de pedir revisión de integración. La interfaz de
Álvaro adaptará rutas, solicitudes, respuestas y errores a ese contrato; las rutas
`/v1/inventory` y `/v1/authorizations` de su rama no quedan adoptadas como oficiales.
Se mantiene el prefijo `/api/v1` hasta resolver la preferencia de rutas en español y
coordinar un cambio conjunto de backend, documentación, pruebas y frontend.

El backend permanece local. La conexión del navegador debe diseñarse sin poner el token
en una URL pública ni en `localStorage`; el origen permitido y la forma de entregar el
token al cliente se acuerdan antes de habilitar CORS o una interfaz remota.

## Criterios de aceptación por responsable

| Caso | Ejecuta | Revisa | Evidencia necesaria |
| --- | --- | --- | --- |
| Equipo, autorización y vigencia | Enyelbert | Daniel | Registro privado referenciado, compatibilidad y equipo saneado; sin permiso válido no hay prueba en vivo |
| Radio propio y otro fuera de alcance | Enyelbert | Daniel | Solo se serializa el autorizado; SSID/BSSID ajenos no salen en respuesta |
| Adaptador ausente o error de lectura | Enyelbert | Daniel | Error claro, sin inventario antiguo presentado como actual |
| WPA2, WPA3 y desconocido | Enyelbert | Daniel | Estándar, seguridad, autenticación, cifrado y canal comparados con evidencia saneada |
| Señal disponible en una o ambas medidas | Enyelbert | Daniel | Unidades correctas; campo no medido `null`; ninguna conversión inventada |
| Dos mediciones de un `assetId` | Daniel | Enyelbert | Identidad estable, IDs internos distintos, historial y snapshot conservados |
| `observedAt` frente a `createdAt` | Daniel | Enyelbert | UTC válido, fecha de servidor independiente y caso de fecha incoherente |
| Permiso ausente, vencido, revocado o de otro radio | Daniel | Enyelbert | Rechazo sin auditoría ni evaluación iniciada |
| Protocolo conocido, ambiguo y ausente | Daniel | Enyelbert | Nivel, razón, regla, versión y límites; `wifiStandard` no altera el nivel |
| Inventario con datos, vacío y error | Álvaro | Enyelbert | Pantalla conectada al contrato 0.2; modo simulado distinguible |
| Consentimiento de un radio y rechazo de otro | Álvaro | Enyelbert | La interfaz muestra estado real del backend y no concede permisos por sí sola |

Cada ejecución registra commit, fecha, caso, resultado esperado, resultado observado,
evidencia saneada y revisor. El recorrido conjunto de aceptación es: permiso de
descubrimiento → observación del radio propio → guardado con `assetId` y `observedAt` →
inventario → permiso de evaluación → resultado explicado → consulta tras reinicio.
Las pruebas sintéticas verifican componentes; el hito integrado requiere este recorrido
con el equipo autorizado y la versión exacta del código.

## Trabajo técnico pendiente

- Daniel: migrar esquema/API/reglas y pruebas del contrato 0.1 al 0.2; conservar datos
  existentes mediante migración explícita o bloquear bases antiguas con instrucciones.
- Enyelbert: completar autorizador, vigencia y prueba de compatibilidad en vivo del
  permiso local; acordar revocación y salida conforme al contrato 0.2.
- Álvaro: retirar la referencia a un script ausente y adaptar `api.js` al contrato único;
  probar inventario, errores y autorización contra el backend real.
- Equipo: revisar y aprobar el contrato 0.2 antes de declarar integración o cerrar el
  PR #1. El manual y la memoria deben describir la versión que realmente se entregue.
