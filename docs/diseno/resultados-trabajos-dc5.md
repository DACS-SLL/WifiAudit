# Diseño preliminar: resultados de pruebas controladas

Estado: propuesta para discusión. El contrato `/jobs` y los resultados DC5 aún no están acordados; los siguientes estados no representan operaciones disponibles en la interfaz.

| Estado propuesto | Presentación | Significado pendiente de contrato |
|---|---|---|
| pending | Pendiente | Solicitud registrada, aún sin iniciar. |
| running | En ejecución | Operación en curso. |
| cancelRequested | Cancelación solicitada | Solicitud de cancelación pendiente de confirmación. |
| cancelled | Cancelada | Finalización por cancelación confirmada. |
| timedOut | Tiempo agotado | La operación terminó por límite de tiempo. |
| failed | Fallida | Error; presentar explicación saneada. |

El resultado deberá distinguir su origen real o sintético con una etiqueta visible y un texto explicativo; los datos de demostración nunca se mostrarán como mediciones reales. Incluir referencia pública, fecha, duración y limitaciones solo cuando el contrato los defina. El informe actual de evaluación no se modifica: sus campos DC5 y la correspondencia de descargas se revisarán tras acordar el contrato.

No habilitar botones de captura, credenciales ni cancelación hasta que exista integración y autorización real. Validar con Daniel las transiciones, campos y errores; Enyelbert deberá validar las condiciones del motor y laboratorio. Captura física y resultados DC5 permanecen pendientes de evidencia real.
