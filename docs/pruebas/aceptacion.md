# Matriz inicial de aceptación — WiFiAudit

**Tarea:** AM1 · Diseñar flujo y aceptación  
**Responsable de coordinación:** Álvaro Machaca  
**Estado:** Plantilla inicial. Se completa con resultados reales durante AM6.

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

## Coordinación de aceptación — entrega 27/11/2026

La matriz anterior cubre los 15 requisitos. Para el 27/11 deben asociarse a cada fila versión candidata, evidencia saneada, resultado observado, fecha y revisión de sus responsables indicados. Registrar como **pendiente** cualquier requisito sin evidencia de integración o validación; las pruebas sintéticas no acreditan captura física ni resultados DC5. RF09 dispone de pruebas del contrato y de interfaz con datos sintéticos; la validación integral queda pendiente de revisión. La coordinación y aprobación por los responsables quedan pendientes de confirmación.
