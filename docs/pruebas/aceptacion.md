# Matriz inicial de aceptación — WiFiAudit

**Tarea:** AM1 · Diseñar flujo y aceptación  
**Responsable de coordinación:** Álvaro Machaca  
**Estado:** preparación AM6; resultados sujetos a revisión. Entrega prevista: 27/11/2026. Daniel valida API y resultados; Enyelbert valida motor y laboratorio.

## Cómo usar esta matriz

Para cada requisito se debe registrar, cuando exista una versión integrada: versión, precondiciones, pasos ejecutados, resultado esperado, resultado observado, enlace a evidencia saneada, autor, revisor y fecha. Un estado “Pendiente” no es una aprobación.

| RF | Requisito funcional | Escenario de aceptación | Resultado esperado | Responsable principal | Estado inicial |
|---|---|---|---|---|---|
| RF01 | Detectar y listar redes propias de laboratorio. | Con el laboratorio autorizado disponible, abrir el inventario. | Se muestran solamente las redes identificadas como autorizadas. | Enyelbert / Daniel | Pendiente |
| RF02 | Identificar protocolo de seguridad. | Consultar el detalle de una red con protocolo conocido y otra sin información suficiente. | Se muestra la clasificación observada o “Desconocido”; no se infiere una clasificación. | Enyelbert | Pendiente |
| RF03 | Mostrar identificador, canal, señal y cifrado. | Abrir una red del inventario. | Los campos coinciden con la respuesta del backend e incluyen sus unidades. | Enyelbert / Álvaro | Pendiente |
| RF04 | Evaluar fortaleza de configuración. | Consultar una red clasificada por el backend. | Se muestra la evaluación, su evidencia y sus límites sin afirmar recuperación de claves. | Daniel | Pendiente |
| RF05 | Capturar autenticación de una red de prueba. | Con autorización válida y equipos propios, iniciar la prueba controlada. | Se presentan estados de inicio, éxito, fallo y límite de tiempo; la evidencia real no se sube al repositorio. | Enyelbert | Pendiente |
| RF06 | Ejecutar prueba de diccionario autorizada. | Usar una configuración compatible y autorizada. | La prueba solo puede iniciarse con autorización y se informa resultado o ausencia de coincidencia. | Daniel / Enyelbert | Pendiente |
| RF07 | Configurar y gestionar diccionarios. | Cargar o seleccionar un diccionario permitido. | Se validan formato, procedencia y errores sin publicar archivos no autorizados. | Daniel | Pendiente |
| RF08 | Reportar tiempo y resultado de recuperación. | Elegir una red y un ID de resultado en la vista Resultados. | Se muestran duración, estado y resultado detallado sin presentar un fallo como éxito. | Daniel | Pendiente |
| RF09 | Detectar indicios de AP no autorizado o gemelo. | Comparar inventario autorizado con una red conocida y un registro desconocido. | La alerta explica el indicio y sus limitaciones; no declara una suplantación como certeza. | Enyelbert | Pendiente |
| RF10 | Panel de inventario y nivel de seguridad. | Abrir inventario con datos, sin datos y con error de conexión. | La interfaz muestra cada estado claramente y permite abrir el detalle de una red. | Álvaro | Pendiente |
| RF11 | Recomendar mejoras. | Consultar el detalle de un resultado con hallazgos. | Se muestran recomendaciones relacionadas con los resultados disponibles y limitaciones. | Daniel / Álvaro | Pendiente |
| RF12 | Historial de auditorías. | Completar una auditoría, recargar la aplicación y abrir Historial. | Se consultan datos persistidos; cancelada o fallida no aparece como exitosa y se puede abrir el detalle. | Álvaro / Daniel | Pendiente |
| RF13 | Exportar informe. | Abrir un resultado A desde Resultados o Historial y descargar su informe. | El archivo abre correctamente y corresponde a A, no a otra auditoría. | Álvaro | Pendiente |
| RF14 | Confirmar propiedad y autorización por red. | Elegir una red, confirmar permiso y repetir con una segunda red. | El backend valida cada red; no se permite continuar sin confirmación ni reutilizar la previa. | Álvaro / Daniel | Pendiente |
| RF15 | Mostrar advertencias de uso en laboratorio. | Abrir la autorización y una prueba controlada. | El aviso de uso exclusivo con redes propias y autorizadas es visible antes de operar. | Álvaro | Pendiente |

## Casos transversales obligatorios

| Caso | Resultado esperado | Estado |
|---|---|---|
| Red no autorizada | El backend la rechaza y la interfaz no permite iniciar auditoría. | Pendiente |
| Adaptador ausente | Se informa el problema de forma comprensible y se puede volver a intentar. | Pendiente |
| Protocolo desconocido | Se muestra “Desconocido”, sin datos inventados. | Pendiente |
| Captura vacía o límite de tiempo | Se comunica que no se obtuvo evidencia válida; no se marca como éxito. | Pendiente |
| Cancelación | La interfaz muestra estado cancelado y evita crear trabajos duplicados. | Pendiente |
| Exportación incompleta | El informe conserva la advertencia de resultado incompleto. | Pendiente |
| Pantalla pequeña y teclado | Los controles se leen y se pueden usar sin depender exclusivamente del mouse. | Pendiente |
| Autorización rechazada | No se permite iniciar la prueba y se comunica el rechazo. | Pendiente |
| Tiempo límite sin evidencia | Se muestra un resultado fallido; no se marca como éxito. | Pendiente |
| Servicio no disponible | Los módulos afectados no muestran datos desactualizados como si fueran actuales. | Pendiente |

## Registro de evidencia por ejecución

Copiar este bloque debajo del RF que se pruebe durante AM6:

```md
### Ejecución RFXX — AAAA-MM-DD

- Versión:
- Precondiciones:
- Pasos ejecutados:
- Resultado esperado:
- Resultado observado:
- Evidencia saneada:
- Autor de la prueba:
- Revisor:
- Estado: Aprobado / Fallido / Pendiente
- Incidencia relacionada:
```

## Pasos y registro de evidencia AM6

Todos los casos permanecen pendientes de aceptación conjunta. La evidencia sintética no acredita captura física, prueba de credenciales ni detección de campo. Para cada caso completar fecha, versión, resultado observado, enlace saneado y revisor.

| RF | Pasos | Resultado esperado | Evidencia / resultado observado | Estado |
|---|---|---|---|---|
| RF01 | Abrir inventario con una observación sintética; contrastar con GET /networks y repetir con lista vacía. | La observación aparece y la lista vacía se identifica; la detección física queda pendiente. | Pendiente de adjuntar y revisar | Pendiente |
| RF02 | Consultar radios con protocolo conocido y desconocido. | La interfaz refleja el protocolo recibido sin inferir datos ausentes. | Pendiente de adjuntar y revisar | Pendiente |
| RF03 | Comparar ID, canal, señal y cifrado en inventario con GET /networks. | Valores y unidades coinciden; los ausentes se indican. | Pendiente de adjuntar y revisar | Pendiente |
| RF04 | Autorizar el radio, ejecutar evaluación y comparar detalle con la auditoría del backend. | Clasificación, explicación y limitaciones coinciden con la respuesta. | Pendiente de adjuntar y revisar | Pendiente |
| RF05 | En laboratorio autorizado verificar disponibilidad de captura y su evidencia. | La captura solo se acepta con ejecución y validación física reales. | Pendiente de adjuntar y revisar | Pendiente |
| RF06 | Verificar contrato y ejecución de prueba de credenciales autorizada. | Solo se acepta con integración, permiso y evidencia real. | Pendiente de adjuntar y revisar | Pendiente |
| RF07 | Consultar diccionarios con el contrato y verificar disponibilidad en interfaz. | Metadatos y permisos coinciden; interfaz pendiente si no existe. | Pendiente de adjuntar y revisar | Pendiente |
| RF08 | Consultar resultado de recuperación de una prueba controlada integrada. | Tiempo y resultado proceden del backend; no se inventa resultado. | Pendiente de adjuntar y revisar | Pendiente |
| RF09 | Consultar alertas review y suspicious, vacío y error; contrastar GET /alerts. | Muestra indicios y límites sin confirmar suplantación; detección de campo pendiente. | Pendiente de adjuntar y revisar | Pendiente |
| RF10 | Abrir inventario con datos, lista vacía y backend desconectado. | Distingue las tres situaciones sin datos antiguos. | Pendiente de adjuntar y revisar | Pendiente |
| RF11 | Abrir resultado de una evaluación y contrastar recomendaciones y límites. | Muestra recomendaciones y limitaciones del backend. | Pendiente de adjuntar y revisar | Pendiente |
| RF12 | Completar evaluación, recargar y abrir historial. | La auditoría persistida se recupera del backend. | Pendiente de adjuntar y revisar | Pendiente |
| RF13 | Descargar informes de dos auditorías distintas y comparar contenido. | Cada archivo corresponde a la auditoría seleccionada. | Pendiente de adjuntar y revisar | Pendiente |
| RF14 | Registrar autorización por radio y probar falta o revocación del permiso. | El backend rechaza permisos ausentes o inválidos. | Pendiente de adjuntar y revisar | Pendiente |
| RF15 | Abrir autorización y revisar avisos antes de evaluar. | Se muestra el uso exclusivo autorizado y sus límites. | Pendiente de adjuntar y revisar | Pendiente |

## Ejecuciones disponibles en la rama base

- `python -m pytest -q`: 88 pruebas aprobadas con datos sintéticos y bases temporales.
- `node prototipo/tests/interfaz-local.js`: inventario, autorización, evaluación y errores con respuestas simuladas.
- `node prototipo/tests/contrato-api.js` y `node prototipo/tests/funcional-basico.js`: aprobadas; las respuestas de interfaz se simulan.
- El PR #8 se integró en main en `5cffb05`. Consulta el ensayo del 02/12 para la evidencia posterior.
- Daniel debe validar API y resultados; Enyelbert debe validar motor y laboratorio. Ninguna fila queda aprobada por ejecutar únicamente pruebas sintéticas.

## Evidencia integrada ejecutada

- `python prototipo/tests/aceptacion_integrada.py`: aprobado con navegador Chromium, proxy y backend local real con base temporal y datos sintéticos. Se comprobó inventario vacío y con observaciones, autorización por dos radios, evaluación, historial tras recargar y descarga de dos informes con referencias y nombres distintos. No acredita detección ni captura física.
- El error de conexión se cubrió en `node prototipo/tests/interfaz-local.js` con API simulada; falta validación de aceptación por los responsables.
- Alertas: verificación inicial en el PR #8, repetida en la build del avance el 02/12.
- Pendiente la revisión de Daniel para API y resultados y de Enyelbert para motor y laboratorio.


## Registro de resultados parciales — 26/11/2026

Versión probada: `d8743f9` (rama AM6, base `133a247`). Los resultados siguientes son pruebas sintéticas; la revisión de Daniel y Enyelbert permanece pendiente y no constituyen aceptación de los requisitos. La prueba integrada se ejecutó localmente, no en CI.

| RF | Resultado observado | Evidencia | Revisión |
|---|---|---|---|
| RF01 | Inventario vacío y dos observaciones sintéticas visibles; detección de campo no comprobada. | [Recorrido integrado](../../prototipo/tests/aceptacion_integrada.py) | Pendiente |
| RF02 | WPA2 visible en prueba de interfaz simulada; caso desconocido pendiente de aceptación integrada. | [Interfaz local](../../prototipo/tests/interfaz-local.js) | Pendiente |
| RF03 | Señal 74 % visible; contraste completo de todos los campos pendiente. | [Recorrido integrado](../../prototipo/tests/aceptacion_integrada.py) | Pendiente |
| RF04 | Dos evaluaciones ejecutadas en backend temporal; contraste detallado pendiente. | [Recorrido integrado](../../prototipo/tests/aceptacion_integrada.py) | Pendiente |
| RF05 | Sin prueba de captura física. | Pendiente | Pendiente |
| RF06 | Sin prueba de credenciales real. | Pendiente | Pendiente |
| RF07 | Sin prueba de gestión de diccionarios en interfaz. | Pendiente | Pendiente |
| RF08 | Sin resultado integrado de recuperación DC5. | Pendiente | Pendiente |
| RF09 | Sin validación de campo; consulta el ensayo posterior del 02/12 para la interfaz integrada. | Pendiente en esta versión | Pendiente |
| RF10 | Inventario vacío y poblado en backend temporal; desconexión cubierta mediante API simulada. | [Integrada](../../prototipo/tests/aceptacion_integrada.py), [error simulado](../../prototipo/tests/interfaz-local.js) | Pendiente |
| RF11 | Recomendaciones y límites comprobados con respuestas simuladas; contraste con backend pendiente. | [Interfaz local](../../prototipo/tests/interfaz-local.js) | Pendiente |
| RF12 | Dos auditorías visibles tras recargar desde el backend temporal. | [Recorrido integrado](../../prototipo/tests/aceptacion_integrada.py) | Pendiente |
| RF13 | Dos archivos con referencias y nombres distintos correspondientes a sus auditorías. | [Recorrido integrado](../../prototipo/tests/aceptacion_integrada.py) | Pendiente |
| RF14 | Autorizaciones separadas para dos radios; rechazo de permiso ausente o revocado pendiente en recorrido integrado. | [Recorrido integrado](../../prototipo/tests/aceptacion_integrada.py) | Pendiente |
| RF15 | Aviso visible en código de autorización; sin comprobación visual de aceptación registrada. | Pendiente | Pendiente |
## Coordinación de aceptación — entrega 27/11/2026

La matriz anterior cubre los 15 requisitos. Para el 27/11 deben asociarse a cada fila versión candidata, evidencia saneada, resultado observado, fecha y revisión de sus responsables indicados. Registrar como **pendiente** cualquier requisito sin evidencia de integración o validación; las pruebas sintéticas no acreditan captura física ni resultados DC5. RF09 dispone de pruebas del contrato y de interfaz con datos sintéticos; la validación integral queda pendiente de revisión. La coordinación y aprobación por los responsables quedan pendientes de confirmación.

## Ensayo de Álvaro — 02/12/2026

Build `fdf77f0` de `feat/danielBuildAvance`, basada en `main` `5cffb05`. Evidencia local del ensayo en Chromium (1440 × 900 y 390 × 844), con proxy y backend temporal. `python -m scripts.demo_avance --check` pasó. Los casos siguen pendientes de la revisión correspondiente.

| RF | Observado en el ensayo | Estado |
|---|---|---|
| RF01–RF03 | Dos radios sintéticos. Estándar, protocolo, cifrado, canal y señal visibles en ambos tamaños. La detección en campo y el protocolo desconocido no se comprobaron en este ensayo. | Evidencia parcial |
| RF04, RF11 | Se pudo autorizar y evaluar un radio. El resultado se registró en el backend y se mostró el bloque de recomendaciones. | Pendiente de revisión |
| RF05, RF06, RF08 | Captura física, credenciales y resultado DC5 pendientes. | Pendiente |
| RF07 | Gestión de diccionarios pendiente en la interfaz. | Pendiente |
| RF09 | Ambos niveles visibles. El filtro por `assetId` dejó únicamente la alerta solicitada en ambos tamaños. Evidencia sintética; falta validación en campo. | Avance sintético |
| RF10 | Inventario con datos visible en ambos tamaños. El inventario vacío y el error tienen evidencia previa en las pruebas citadas arriba. | Evidencia parcial |
| RF12, RF13 | Historial visible tras recargar. Dos informes por tamaño con nombres distintos y referencias SHA-256 correspondientes a la auditoría seleccionada. | Pendiente de revisión |
| RF14, RF15 | Se registró el permiso y se observó el aviso de uso exclusivo autorizado. El chequeo HTTP confirmó el rechazo 401 sin token. | Pendiente de revisión |
