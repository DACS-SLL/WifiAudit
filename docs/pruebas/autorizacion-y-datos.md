# DC2 · Evidencia reproducible de autorización y persistencia

Fecha: 16/11/2026. Responsable: Daniel Casas. Desde el 19/11/2026, revisor: Daniel Casas (decisión pendiente).

Pruebas: `tests/test_api.py`. Ejecutar desde la raíz:

```powershell
.\.venv\Scripts\python.exe -m pytest -q tests/test_api.py
```

Datos: alias sintéticos, tokens exclusivos de pruebas y bases temporales por caso.
No requieren adaptador, router ni apertura de un servidor HTTP persistente.

| Caso | Comprobación |
| --- | --- |
| Reinicio | Crear red, permiso y auditoría; recrear la aplicación con la misma base; recuperar exactamente el resultado |
| Permiso inexistente | 403, evaluador no invocado y ninguna auditoría guardada |
| Permiso para otra red | 403 con red B aunque exista permiso de red A; evaluador no invocado |
| Vencimiento | Al minuto de vencimiento exacto el permiso deja de ser válido |
| Revocación | Rechazo posterior, repetición de revocación conserva la fecha original |
| Consentimiento | `false`, texto `"true"`, número y `null` se rechazan |
| Acceso al servicio | Cada endpoint de datos exige token; un token incorrecto devuelve 401 |
| Entradas inválidas | Canal inválido, autorización inyectada y clave como campo extra producen 422 sin eco del secreto |
| Historial | Lista vacía, paginación y filtro por red; identificador inexistente devuelve 404 |
| Esquema futuro | Una base con versión desconocida no se migra silenciosamente |
| Configuración | Token corto impide iniciar y no crea base |
| Fallo del evaluador | No queda auditoría parcial después de un fallo |

El evaluador aislado de estos casos es un doble de prueba explícito, no evidencia de RF4.
DC3 agrega pruebas de reglas y el recorrido con evaluación real de metadatos.
La prueba de reinicio recrea la aplicación y sus conexiones SQLite; no simula un corte eléctrico.

Pendiente para aceptación: Daniel debe ejecutar los casos sobre el commit vigente y registrar su revisión y decisión en el PR.
La integración con datos del motor EP2/EP3 y la interfaz de Álvaro sigue pendiente.
