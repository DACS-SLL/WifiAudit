# Evidencia AM4 — Historial y detalle consultados al backend

**Fecha:** 20/11/2026  
**Responsable de interfaz:** Álvaro Machaca  
**Datos de la ejecución:** sintéticos; no corresponden a un radio de producción.

## Resultado

| Caso | Comando | Resultado observado |
|---|---|---|
| Proxy e inventario vacío | `python -m scripts.demo_frontend_backend` | La ruta devolvió 200 y `items: []`. |
| Evaluación sin permiso | Mismo recorrido | La API devolvió 403; no se creó auditoría. |
| Permiso y evaluación | Mismo recorrido | Se registró permiso y auditoría `completed` con resultado explicado. |
| Historial | Mismo recorrido | `GET /api/v1/audits` devolvió el registro creado. |
| Persistencia tras recargar | `python -m scripts.demo_backend --output docs/evidencias/am4-auditoria-persistencia-sintetica.json` | `sameResultAfterRestart: true`; el backend recreado leyó la misma auditoría. |
| Interfaz sin datos antiguos tras error | `node prototipo/tests/interfaz-local.js` | Pasó; al desconectarse, el inventario se limpia y muestra API SIN CONEXIÓN. |

El archivo [am4-auditoria-persistencia-sintetica.json](../evidencias/am4-auditoria-persistencia-sintetica.json) contiene el resultado saneado de la ejecución. Los identificadores son temporales y los datos son sintéticos.

## Límite del hito

El backend 0.2 solo guarda auditorías `completed` de `configurationAssessment`. La interfaz no presenta una prueba activa o cancelada como un estado real: esas operaciones permanecen pendientes hasta que exista una ruta oficial del backend.
