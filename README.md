# WifiAudit

Repositorio de desarrollo de la aplicación WifiAudit para auditar redes inalámbricas propias de laboratorio.

## Equipo

- Enyelbert Panta: motor inalámbrico y laboratorio.
- Daniel Casas: backend, datos y evaluación.
- Alvaro Machaca: interfaz, informes e integración.

## Estado

DC1, DC2 y DC3 quedaron revisados por Daniel e integrados en `main` mediante el PR #1.
AM1–AM3 se integró mediante el PR #2. El motor EP1–EP3 y su validación en vivo se
integraron mediante el PR #4. DC4 preparó la gestión privada de diccionarios y los
estados internos de trabajo para el contrato 0.3. EP4 añade el ejecutor local, pero
la captura física todavía no produjo evidencia válida en la prueba del 02/12/2026; EP5
añade indicadores explicables de AP sospechoso sin afirmar suplantación.
La API ahora utiliza `assetId`, `ssid`, estándar y protocolo separados, ambas formas
de señal y fechas de medición y almacenamiento independientes. Los permisos de
descubrimiento y evaluación tienen alcances distintos. Ver [contrato vigente](docs/contrato-api.md).

La evaluación usa metadatos manuales o sintéticos. No realiza capturas ni pruebas de
contraseñas. `completed` significa evaluación terminada, no red segura.

La rama de mejora de producto añade un **modo instalable** opcional: exige una política
de reglas firmada al iniciar y una credencial separada del auditor jefe para conceder
permisos. La guía y sus límites están en [instalacion-jefe.md](docs/instalacion-jefe.md).
La sincronización en línea y las cuentas personales todavía no están implementadas.

La planificación y sus documentos se mantienen en [base_trabajo_ciber](https://github.com/DACS-SLL/base_trabajo_ciber).

## Empezar por aquí

- [Guía de Daniel, tarea por tarea](docs/daniel-paso-a-paso.md)
- [Contrato API](docs/contrato-api.md) y [OpenAPI](docs/openapi.json)
- [Modelo de datos](docs/modelo-datos.md) y [reglas de seguridad](docs/reglas-seguridad.md)
- [Reporte de verificación DC1–DC3](docs/pruebas/dc1-dc3.md)
- [Integración de interfaz AM2–AM3](docs/api/contrato-am2.md)
- [Preparación DC4, límites y decisiones](docs/decisiones-dc4.md)
- [Pruebas de diccionarios y estados](docs/pruebas/diccionarios.md)
- [Motor EP1–EP3 y permisos previos al escaneo](docs/pruebas/ep2-descubrimiento.md)

## Instalar y comprobar en Windows

Requiere Python 3.14. Ejecutar en PowerShell desde la carpeta de este repositorio:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt -c constraints.txt
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m scripts.demo_backend
```

La demostración crea datos temporales, comprueba rechazo sin permiso, concede permiso,
evalúa y verifica recuperación tras recrear la aplicación. Elimina su base temporal
al terminar y no deja servidor abierto. Esperar `sameResultAfterRestart: true`.

## Iniciar la API solo cuando la necesites

```powershell
$env:WIFIAUDIT_API_TOKEN = (& .\.venv\Scripts\python.exe -c 'import secrets; print(secrets.token_urlsafe(32))')
.\.venv\Scripts\python.exe -m uvicorn backend.app:create_app --factory --host 127.0.0.1 --port 8000
```

El token queda en la sesión de PowerShell, no en un archivo. Para usarlo desde otra
terminal, transferirlo localmente de forma privada; no publicarlo ni pegarlo en Git.
El servidor se detiene con `Ctrl+C`. Regenerar el token no borra los datos.

La documentación interactiva está en `http://127.0.0.1:8000/docs`; Authorize permite
introducir el token para probar rutas de datos. `/health` y el esquema no requieren token.
La base persiste en `data/wifiaudit.db`; puede cambiarse con `WIFIAUDIT_DB_PATH`.
Una base creada con el esquema 0.1 se bloquea; respáldala y acuerda una migración
explícita antes de reutilizar datos reales. Para ejemplos prescindibles usa una base nueva.
La rama DC4 migra una base de esquema 2 o 3 a 4 para añadir diccionarios privados
y alertas saneadas.
Haz un respaldo antes de abrir una base real con esta rama; no hay migración inversa.
No publicar esta API local en Vercel ni exponerla en una interfaz pública.

## Preparación DC4

La API 0.3 de esta rama acepta archivos de ensayo UTF-8 de hasta 64 KiB y 1000
entradas mediante `POST /api/v1/dictionaries?name=...` con `Content-Type: text/plain`.
Lista metadatos sin devolver entradas y permite retirar el contenido. Los dos
alcances nuevos, `controlledCapture` y `controlledCredentialTest`, no habilitan
por sí solos captura ni prueba de credenciales. Todavía no hay rutas de trabajos
activos; los estados de trabajo se verifican internamente con datos sintéticos.

## Interfaz de Álvaro

Para recorrer el prototipo sintético, abre `prototipo/index.html` como archivo. La
insignia **API SIMULADA** indica que los datos, permisos y resultados son ejemplos.
Los módulos no acreditan por sí solos los 15 requisitos funcionales.

Para conectar la interfaz al backend local, abre **dos terminales PowerShell** desde
esta carpeta. En cada una configura el **mismo** `WIFIAUDIT_API_TOKEN` de al menos
32 caracteres; guárdalo solo en la sesión, nunca en el repositorio ni en una URL.
En la primera inicia la API como se indica arriba. En la segunda ejecuta:

```powershell
.\.venv\Scripts\python.exe -m scripts.serve_frontend
```

Abre `http://127.0.0.1:8765`. La insignia **API LOCAL** indica que inventario,
permisos de evaluación y auditorías proceden del backend. El proxy local añade el
token al reenviar `/api/v1/*`; el navegador no lo recibe. Si la API falla, la pantalla
oculta los datos anteriores y ofrece reintentar. El modo local no crea observaciones,
no realiza capturas WiFi ni permite operaciones sin ruta oficial. Para ver datos,
registra una observación manual o sintética con la API siguiendo
[el contrato](docs/contrato-api.md). Un permiso creado en la interfaz se conserva
solo durante esa pestaña; tras recargar debe confirmarse otra vez.

Prueba básica del adaptador y la estructura de interfaz:

```powershell
node prototipo/tests/funcional-basico.js
node prototipo/tests/contrato-api.js
node prototipo/tests/interfaz-local.js
.\.venv\Scripts\python.exe -m scripts.demo_frontend_backend
```

## Motor WiFi EP1–EP3

El ejemplo saneado no consulta el adaptador ni la API y produce observaciones `synthetic`:

```powershell
.\.venv\Scripts\python.exe -m motor_wifi --authorization examples/autorizacion-saneada.json --input examples/netsh-redes-saneadas.txt
```

Para un escaneo real, registra primero un permiso `passiveDiscovery` por `assetId` en la
API local, guarda su `id` como `passiveAuthorizationId` en el archivo privado de cada
radio y configura el mismo `WIFIAUDIT_API_TOKEN` del servidor. El motor consulta la
vigencia de todos los permisos antes de ejecutar `netsh`; si falta la API, el token o
un permiso válido, cancela la operación. Consulta [EP1](docs/laboratorio.md) y
[EP2](docs/pruebas/ep2-descubrimiento.md) para el alcance y las condiciones de laboratorio.
La [lista de validación en vivo](docs/pruebas/ep1-ep3-en-vivo.md) define las comprobaciones
con hardware, evidencia y decisión de aceptación de Daniel.

Tras el filtro, el motor envía automáticamente cada observación real a
`POST /api/v1/networks` con `source=detected` y `passiveAuthorizationId`. El backend
vuelve a validar el permiso, genera `createdAt` y devuelve el registro guardado;
el motor lo imprime sin BSSID ni identificador del permiso. Si algún envío falla,
el proceso sale con error y comunica cuántos registros se confirmaron. No reintenta
automáticamente para evitar duplicados. El BSSID solo se usa para filtrar localmente.
La ejecución con `--input` permanece sintética y no guarda nada en la API.

## Motor WiFi EP4–EP5

EP4 incorpora un ejecutor local para `controlledCapture` con permiso previo, un trabajo
activo por radio, estados de finalización/cancelación/fallo/tiempo límite, rechazo de
evidencia vacía y referencia privada ligada a activo, cliente y sesión. El permiso se
valida en el backend antes, durante y justo antes de guardar; una revocación en curso
cancela y limpia la captura. Una evidencia solo es válida con los cuatro mensajes EAPOL
ordenados y contadores coherentes del mismo intercambio. La cancelación durante el guardado elimina
artefacto y manifiesto, y la retención vencida se purga automáticamente. La comprobación
del equipo Windows termina en `failed`: no hay proveedor `dumpcap` allí. Ubuntu Live
reconoció el adaptador en modo monitor, pero los tres intentos reales del 02/12/2026
terminaron sin evidencia válida. Ver [evidencia inicial EP4](docs/pruebas/captura.md).

EP5 añade indicadores explicables de AP sospechoso sobre metadatos autorizados, con un
caso positivo y un falso positivo de malla. Las alertas no afirman suplantación sin
revisión adicional. La línea base procede del inventario guardado, así que un radio
desconocido puede alertar aunque el legítimo no aparezca en el escaneo. El motor entrega
alertas saneadas a `POST /alerts` y la aplicación
podrá leerlas desde `GET /alerts`; su presentación visual corresponde a EP6. Ver
[evidencia EP5](docs/pruebas/ap-sospechoso.md).

## Documentación de entrega

El [manual de usuario](docs/manual/README.md) lo prepara Álvaro. La
[memoria técnico descriptiva](docs/memoria/memoria-tecnica.md) la consolida Daniel con
aportes de los tres. Deben acompañar la candidata del 1/12 y entrega del 4/12.
Declarar asistencia de IA en [el registro](docs/registro-ia.md).

## Convenciones de commits

Usar el formato `alias(ámbito): descripcionEnCamelCase` con la descripción en español y el ámbito en camelCase cuando tenga varias palabras.

Ejemplo: `feat(redes): listarRedesAutorizadas`.

Consultar [CONTRIBUTING.md](CONTRIBUTING.md) para ver los alias y ejemplos.
