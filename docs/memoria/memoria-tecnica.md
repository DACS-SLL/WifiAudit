# Memoria técnico descriptiva — avance WiFiAudit

**Corte:** 6 de diciembre de 2026. **Responsables:** Enyelbert Panta (motor y laboratorio), Daniel Casas (API, datos y evaluación), Álvaro Machaca (interfaz e informes). Este documento describe el avance verificable del repositorio; la aceptación final requiere completar la [matriz de requisitos](../pruebas/aceptacion.md).

## Objetivo y alcance

WiFiAudit permite registrar observaciones de radios propios o autorizados, evaluar sus metadatos de configuración con reglas explicables, consultar el historial y revisar indicios de AP sospechoso. El sistema está pensado para uso local de laboratorio. Una clasificación `completed` indica que terminó una evaluación; no certifica que la red sea segura.

El avance permite una demostración reproducible con datos sintéticos. La validación física de EP4, los resultados DC5 y las rutas de trabajos `/jobs` continúan pendientes. El código y los ejemplos no deben confundirse con una auditoría de campo completada.

## Arquitectura

| Componente | Implementación y responsabilidad |
| --- | --- |
| Motor inalámbrico | `motor_wifi/` interpreta salida de `netsh`, filtra por radios autorizados, consulta permisos vigentes y envía observaciones. Contiene además un proveedor local para EP4 y reglas de indicios EP5. |
| API local | `backend/app.py` expone rutas `/api/v1` para observaciones, permisos, auditorías, diccionarios, alertas y estado de la política. Requiere Bearer para rutas de datos. |
| Persistencia | `backend/database.py` utiliza SQLite local. La auditoría conserva una instantánea de la observación y del resultado aplicado. Las bases de datos no se versionan. |
| Evaluación | `backend/rules.py` clasifica metadatos declarados y entrega nivel, explicación, recomendaciones y limitaciones. `backend/org_policy.py` permite una política local firmada para el modo instalable. |
| Interfaz | `prototipo/` es una aplicación web local. `scripts/serve_frontend.py` actúa como proxy para que el token de API no se entregue al navegador. |

El identificador público `assetId` representa el radio. Las observaciones y auditorías tienen IDs internos distintos. `wifiStandard` describe la tecnología WiFi; `securityProtocol` describe el mecanismo de seguridad. `signalPercent` y `signalDbm` conservan medidas diferentes sin convertirlas entre sí. `observedAt` identifica cuándo se observó la red y `createdAt` cuándo se guardó. El [modelo de datos](../modelo-datos.md) y el [contrato vigente](../contrato-api.md) detallan campos, rutas y errores.

## Autorización y protección de datos

Los permisos se vinculan a `assetId`, alcance y vigencia. `passiveDiscovery`, `configurationAssessment`, `controlledCapture` y `controlledCredentialTest` son alcances separados; conceder uno no inicia una operación. El backend comprueba los permisos antes de evaluar o aceptar datos detectados. El modo instalable exige una política de reglas firmada y una credencial adicional del auditor jefe para conceder permisos. No hay identidad multiusuario ni sincronización remota; el [documento de instalación](../instalacion-jefe.md) explica los límites.

El repositorio solo debe contener ejemplos y evidencia saneada. Las capturas brutas, MAC, BSSID, SSID reales, claves, tokens y bases locales quedan fuera de Git. Los informes exportados deben revisarse antes de compartirlos porque un seudónimo o un filtro de texto no garantiza anonimato irreversible.

## Funciones y evidencia disponible

- **Inventario y evaluación:** la API conserva observaciones, valida un permiso de evaluación y registra el resultado con regla y versión. Las pruebas del backend cubren rechazo sin permiso, persistencia y clasificación.
- **Interfaz e informes:** el modo local muestra inventario, evaluación, historial persistido y alertas. Las pruebas de integración sintéticas verifican dos auditorías y que cada descarga corresponde a la seleccionada. El manual está en [docs/manual/README.md](../manual/README.md).
- **Descubrimiento EP1–EP3:** el motor filtra radios autorizados y envía observaciones con `source=detected` cuando se ejecuta el escaneo real. La [evidencia saneada](../pruebas/ep1-ep3-en-vivo.md) separa pruebas de software y laboratorio.
- **Captura EP4:** el módulo controla permiso, tiempo límite, cancelación, retención y validez de una secuencia EAPOL. La [prueba física](../pruebas/captura.md) todavía no produjo evidencia válida; Daniel debe repetirla en laboratorio.
- **Indicios EP5/RF09:** el motor compara metadatos con una línea base autorizada y publica alertas con indicadores y limitaciones. Las pruebas disponibles son sintéticas; falta validación de campo.

## Verificación y pendientes

`python -m pytest -q` comprueba API y motor con bases temporales. Las pruebas Node en `prototipo/tests/` comprueban la interfaz y el contrato de API; `python -m scripts.demo_avance --check` comprueba el recorrido local sintético. Los comandos de reproducción están en el [README principal](../../README.md).

Para la aceptación final faltan la prueba física EP4, la validación de campo de EP5, el contrato e integración de DC5 y `/jobs`, la revisión final del manual y el cierre de cada requisito con resultado observado y evidencia en la matriz. No se declara cumplimiento de los 15 requisitos solo por pasar pruebas sintéticas.
