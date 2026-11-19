# Evidencia reproducible — AM2 y AM3

**Responsable de interfaz:** Álvaro Machaca  
**Estado actual:** interfaz preparada para contrato; evidencia visual en modo simulado. No sustituye la validación de un backend real.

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

La prueba verifica que están presentes los módulos, acciones, flujos alternativos, contrato y campos de integración. Para evidencia de integración real se debe registrar la URL de entorno, fecha, respuesta saneada y revisor después de que Daniel publique el backend.
