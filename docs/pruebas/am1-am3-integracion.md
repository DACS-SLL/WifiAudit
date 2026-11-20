# Revisión técnica de la rama Alvaro · AM1–AM3

Fecha: 19/11/2026. Base: `main` después del PR #1. Revisor de aceptación: Daniel Casas.

## Estado de DC1–DC3

El contrato 0.2, modelo de datos, permisos por alcance, persistencia y reglas quedaron
en `main` por el PR #1. Se repitió `pytest`: **33 pasaron**, con un aviso de
deprecación de TestClient. El recorrido HTTP sintético comprobó 403 sin permiso,
concesión para el radio, evaluación e historial. Esto acredita el backend local;
no acredita el motor WiFi ni la interfaz sobre equipo real.

## Lo recibido de Álvaro

- AM1: flujo de usuario, diagramas, matriz inicial de RF01–RF15 y prototipo navegable.
- AM2–AM3: adaptador de API, inventario, autorización y escenarios sintéticos.
- La rama original `Alvaro` usaba `/v1/inventory`, `networkId`, `name`, `protocol`,
  respuestas `{code,message}` y una URL configurable desde la página.
- El prototipo simulaba permisos y evaluaciones en `localStorage`, incluso al hablar
  de una API remota, y llamaba cifrado a `SAE`. El README apuntaba a un script ausente.

## Corrección aplicada

- Se incorporó `main` y se conservó el prototipo como demostración identificada.
- El modo local usa `/api/v1/networks`, `/authorizations` y `/audits`, con `assetId`,
  `ssid`, `wifiStandard`, `securityProtocol`, dos medidas de señal y dos fechas.
- El permiso de `configurationAssessment` incluye operador, confirmación, vigencia
  y alcance. El ID vive solo en memoria; el backend valida el permiso al evaluar.
- Las clasificaciones y resultados reales vienen exclusivamente del backend.
  Ante un error de conexión se ocultan datos previos. Una página pública no conecta
  con la API local ni recibe el token.
- Un proxy limitado a `127.0.0.1` entrega la interfaz y añade el token desde su
  entorno. El origen ajeno se rechaza. Módulos sin ruta oficial aparecen pendientes.
- La documentación de AM2–AM3 apunta al contrato oficial, sin crear otro contrato.

## Comprobaciones reproducibles

| Comprobación | Resultado |
| --- | --- |
| `node prototipo/tests/funcional-basico.js` | Pasó; estructura y acciones del prototipo |
| `node prototipo/tests/contrato-api.js` | Pasó; rutas, cuerpos, errores y separación de modos |
| `node prototipo/tests/interfaz-local.js` | Pasó; inventario, permiso, evaluación y error sin datos antiguos |
| `python -m scripts.demo_frontend_backend` | Pasó; HTTP real entre proxy y backend con datos sintéticos |
| `python -m pytest -q` | 33 pasaron; un aviso de deprecación |

La aceptación del PR requiere repetir los checks sobre el commit publicado y registrar
la revisión de Daniel. La demostración con motor, permisos de descubrimiento, pruebas
activas, informes reales y manual final son hitos posteriores; no forman parte de AM1–AM3.
