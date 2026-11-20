# Flujo de usuario — WiFiAudit

**Tarea:** AM1 · Diseñar flujo y aceptación  
**Responsable:** Álvaro Machaca  
**Revisor:** Daniel Casas
**Estado:** Diseño inicial para revisión  
**Alcance:** Prototipo de interfaz con datos simulados. Desde el 19/11/2026,
AM2–AM3 también tienen un modo local para inventario, permiso de evaluación y
auditorías según el [contrato 0.2](../contrato-api.md).

## 1. Objetivo

Diseñar un recorrido claro para que una persona autorizada pueda consultar las redes propias del laboratorio, confirmar la autorización de una red específica, iniciar una auditoría controlada, revisar sus resultados y descargar un informe. La interfaz no debe presentar simulaciones, errores o resultados incompletos como si fueran pruebas reales.

## 2. Flujo principal

![Flujo principal de WiFiAudit](imagenes/flujo-principal.svg)

1. La persona abre el inventario de redes disponibles.
2. Selecciona una red del laboratorio mediante su identificador, no solamente por el nombre visible.
3. Confirma que esa red pertenece al laboratorio y que cuenta con autorización para auditarla.
4. El backend valida la confirmación para la red seleccionada.
5. Si la autorización es válida, puede iniciar una auditoría controlada.
6. Consulta el estado y los resultados de la auditoría.
7. Puede volver al historial y descargar el informe de la auditoría elegida.

## 3. Flujos alternativos necesarios

### 3.1 Autorización rechazada o incompleta

![Flujo alternativo de autorización](imagenes/flujo-alternativo-autorizacion.svg)

- Si la persona no confirma propiedad y permiso, el botón para iniciar auditoría permanece deshabilitado.
- Si el backend rechaza la autorización, se explica el rechazo y se vuelve a la selección de red.
- Al cambiar de red se debe solicitar una nueva confirmación; nunca se reutiliza silenciosamente la autorización anterior.

### 3.2 Inventario vacío, carga o error

![Flujo alternativo de estados del inventario](imagenes/flujo-alternativo-estados.svg)

- Durante la consulta se muestra: **“Consultando redes…”**.
- Si el laboratorio no tiene redes detectadas, se muestra: **“No se encontraron redes del laboratorio.”**.
- Si falla la consulta, se muestra: **“No se pudo consultar el servicio. Vuelve a intentarlo.”**, junto con una acción para reintentar.

## 4. Pantallas del prototipo

| Pantalla | Propósito | Elementos principales | Estados previstos |
|---|---|---|---|
| Inventario | Mostrar redes disponibles para revisión. | Tabla o tarjetas: nombre, identificador de prueba, canal, señal, seguridad y estado. | Cargando, lista vacía, error, datos desconocidos. |
| Autorización | Confirmar propiedad y permiso de la red seleccionada. | Red seleccionada, aviso de uso exclusivo de laboratorio, casilla de confirmación y botón Continuar. | Sin confirmar, rechazo del backend, autorización válida. |
| Prueba controlada | Mostrar una red y el avance de una prueba. | Datos de red, estado, inicio, cancelación, fallo o finalización. | Esperando, ejecutando, completada, cancelada, sin evidencia. |
| Resultados | Consultar el detalle de una ejecución. | Selector de red, selector de ID, duración, estado, configuración, medidor de señal observada, recomendaciones, limitaciones y vista previa del informe. | Sin resultados, completada, cancelada, fallida, servicio no disponible. |
| Historial de auditorías | Consultar auditorías persistidas. | Fecha, ID de resultado, red saneada, estado, duración, acceso al detalle, descarga individual, eliminación y exportación de la tabla. | Sin historial, cargando, error, exportación lista. |

## 5. Mensajes mínimos de la interfaz

| Situación | Mensaje propuesto |
|---|---|
| Red sin confirmación | “Confirma que esta red pertenece al laboratorio y que tienes permiso para auditarla.” |
| Autorización rechazada | “El servidor no autorizó la auditoría de esta red. Revisa el permiso o selecciona otra red.” |
| Dato no disponible | “Desconocido” |
| Trabajo cancelado | “Prueba cancelada por el usuario; no se completó la evaluación.” |
| Resultado sintético | “Datos simulados: este resultado no corresponde a una auditoría real.” |

## 6. Prototipo navegable

La aplicación modular está en [`index.html`](../../prototipo/index.html). Se abre con doble clic en un navegador y no requiere Internet, instalación ni servidor local, siempre que se conserve la carpeta `prototipo` completa.

El dashboard agrupa todos los requisitos funcionales. En AM2 se reemplazarán los datos de demostración por las respuestas acordadas con el backend.

## 7. Vistas de demostración y flujos alternativos

![Vistas de demostración globales](imagenes/vistas-demostracion.svg)

El selector **Vista** afecta el comportamiento de los módulos relacionados; no representa una prueba real ni cambia información privada.

| Vista | Módulos afectados | Comportamiento visible |
|---|---|---|
| Flujo normal | Todos | Inventario, autorización y prueba operan sobre los datos de demostración precargados. |
| Autorización rechazada | Autorización, Prueba, Resultados e Historial | Impide iniciar la prueba; presenta la ruta de rechazo y selecciona un resultado cancelado de demostración. |
| Sin evidencia / tiempo límite | Prueba, Resultados e Historial | Finaliza la demostración sin evidencia válida y permite revisar el resultado fallido ya precargado. |
| Servicio no disponible | Dashboard, Inventario, Evaluación, Diccionarios, Alertas, Resultados e Historial | Muestra indisponibilidad y evita presentar datos o acciones como si el servicio respondiera. |

El medidor de Resultados representa **señal observada** a partir de datos de demostración (dBm). No indica Mbps ni mide velocidad de Internet: esa medición no forma parte de los requisitos ni de los datos recibidos.

## 8. Diferencia entre Resultados, Historial e informe

- **Resultados** cumple RF08 y RF11: presenta el detalle de una ejecución elegida y sus recomendaciones.
- **Historial de auditorías** cumple RF12: conserva la lista persistida de ejecuciones y permite abrir su resultado.
- **Informe descargable** cumple RF13: se descarga desde Resultados o desde una fila del Historial y corresponde al ID seleccionado.

Un registro de modificaciones de inventario, diccionarios o alertas sería una futura **Actividad del sistema**. No reemplaza el Historial de auditorías solicitado por RF12.

## 9. Decisiones pendientes con el equipo

1. El contrato 0.2 quedó confirmado con DC1–DC3; el adaptador local usa sus rutas,
   campos y errores. Las operaciones sin ruta siguen pendientes.
2. Enyelbert debe confirmar los nombres, unidades y limitaciones de los datos que produce el motor.
3. El frontend está en `prototipo/` dentro de WifiAudit. El backend permanece local;
   la página pública solo presenta la demostración sintética.

## 10. Criterios para aprobar AM1

- Un integrante puede entender el recorrido sin una explicación oral adicional.
- Cada requisito que afecta a la interfaz tiene una pantalla, mensaje o estado previsto.
- La matriz de aceptación tiene preparados los quince requisitos funcionales.
- Se adjunta evidencia del prototipo y los diagramas en el Pull Request.
