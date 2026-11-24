# Pruebas de robustez de la interfaz y la API

Fecha: 24/11/2026. Todas las entradas del recorrido son sintéticas y las bases de datos son temporales. No se consultó ninguna red Wi-Fi.

| Caso | Comprobación |
| --- | --- |
| Inventario y autorización | El recorrido HTTP crea una observación sintética, rechaza la evaluación sin permiso, registra un permiso y crea una auditoría. |
| API desconectada | La interfaz informa el error y retira los datos anteriores para no presentarlos como actuales. |
| Listas mal formadas | Se rechazan respuestas nulas, registros vacíos y auditorías con recomendaciones o limitaciones inválidas. |
| Errores HTTP | Se conserva el estado 403; una respuesta de error vacía se trata sin bloquear la interfaz. |
| Permiso o auditoría de otra red | El adaptador rechaza la respuesta. Una autorización que llega tras cambiar de red no habilita la red nueva. |
| Informe seleccionado | Se prueban dos auditorías distintas y una inexistente; se comprueba que el informe no incluya el identificador ni el nombre del radio de prueba. |
| Textos del informe | Ejemplos sintéticos con SSID, ID, IPv4, MAC, correo y token se omiten antes de descargar. No existe una prueba finita que garantice detectar toda información sensible en texto libre. |
| Persistencia | El recorrido de backend recupera el mismo resultado después de recrear el servicio con la misma base temporal. |

Se observó también la interfaz en `API LOCAL` con una observación sintética, autorización y auditoría completada. Tras recargar el navegador y volver al historial, la auditoría seguía visible. Las [capturas de la versión local](../manual/README.md) no contienen datos de redes reales.

Ejecutar desde la raíz:

```text
node prototipo/tests/contrato-api.js
node prototipo/tests/interfaz-local.js
node prototipo/tests/funcional-basico.js
python -m scripts.demo_frontend_backend
python -m scripts.demo_backend
python -m pytest -q
```

Estas pruebas no acreditan una auditoría de seguridad exhaustiva ni una operación de red real. Las pruebas activas y su cancelación continúan pendientes de rutas `/jobs`.
