# Evidencia reproducible — AM2 y AM3

**Responsable de interfaz:** Álvaro Machaca  
**Estado actual:** adaptador actualizado al contrato 0.2. Las verificaciones del
adaptador usan respuestas sintéticas; la demostración integrada con backend local
se registra por separado y no acredita captura inalámbrica.

## Inventario

| Caso | Cómo demostrarlo | Resultado esperado |
|---|---|---|
| Con datos | Seleccionar `Flujo normal` y abrir Inventario. | Se visualizan registros, canal y señal en dBm, evaluación y acceso. |
| Vacío | Seleccionar `Alternativo · inventario vacío` y abrir Inventario. | Se visualiza el mensaje “No hay redes disponibles” y el botón Agregar red. |
| Error | Seleccionar `Alternativo · servicio no disponible`. | Se visualiza un mensaje de error y no se muestran datos antiguos como actuales. |

## Autorización

| Caso | Cómo demostrarlo | Resultado esperado |
|---|---|---|
| Válida | En Flujo normal, elegir una red y marcar la confirmación. | La autorización se registra y la red queda habilitada para la prueba controlada. |
| Sin confirmación | Pulsar Confirmar autorización sin marcar la casilla. | Se muestra “Debes confirmar propiedad y permiso para esta red.” |
| Rechazada | Seleccionar `Alternativo · autorización rechazada`. | Se bloquea la prueba controlada y se comunica el rechazo. |

## Repetición de la prueba local

Desde `prototipo`:

```text
node tests/funcional-basico.js
```

Ejecutar también `node tests/contrato-api.js`. Verifica las rutas oficiales,
`assetId`, el permiso `configurationAssessment`, auditoría, errores 403 y que un
sitio público permanece en modo simulado.
`node tests/interfaz-local.js` comprueba que la pantalla use esas respuestas y
oculte datos anteriores si el backend se desconecta. Desde la raíz,
`python -m scripts.demo_frontend_backend` realiza el recorrido HTTP temporal.

## Recorrido con backend local

1. Iniciar backend y proxy desde el README con el mismo token, en `127.0.0.1`.
2. Registrar una observación sintética por la API; abrir la interfaz en el puerto 8765.
3. Comprobar que el inventario muestra `assetId`, `ssid`, estándar, protocolo,
   señal con unidad y `observedAt` sin valores fabricados.
4. Registrar permiso para ese radio y evaluar. Abrir Historial: el nivel,
   explicación, regla, recomendaciones y límites deben coincidir con la respuesta.
5. Intentar evaluar con permiso vencido/revocado u otro radio: observar 403 y ningún
   resultado nuevo. Desconectar la API y actualizar: aparece error sin datos antiguos.
6. Recargar la pestaña: el historial sigue en el backend y el permiso de esta sesión
   no se conserva en el navegador.

Para aceptar la integración registrar fecha, commit de frontend y backend, resultados
esperados y observados, evidencia saneada y revisión de Daniel. El motor WiFi y los
módulos sin ruta oficial continúan pendientes.
