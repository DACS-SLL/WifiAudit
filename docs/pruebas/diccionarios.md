# DC4 · Validación de diccionarios y estados

Fecha: 21/11/2026. Responsable y revisor: Daniel Casas. Rama: `feat/backendDc4`.
Esta fase usa datos sintéticos y no consulta adaptadores ni ejecuta pruebas WiFi.
La primera ejecución de la suite completa tuvo 45 casos aprobados y un fallo en
una prueba nueva por una cabecera `Content-Type` errónea del propio test; la cabecera
se corrigió. La repetición de ese caso sigue pendiente porque la revisión automática
del entorno bloqueó la ejecución por límite de uso, no por una alerta de seguridad.

## Comportamiento implementado

- `POST /api/v1/dictionaries?name=...` recibe `text/plain` UTF-8 con token local.
  Límite: 64 KiB, 1000 entradas y 128 caracteres por entrada. No acepta nombre
  que parezca ruta, archivo vacío, bytes binarios, líneas vacías o controles.
- El contenido se almacena en la base privada ignorada por Git. La API responde
  únicamente ID, nombre, tamaño, cantidad, hash y fechas.
- `GET /dictionaries` lista disponibles; `GET /dictionaries/{id}` consulta metadatos;
  `DELETE /dictionaries/{id}` retira contenido de forma lógica e idempotente.
- La base 0.2 migra de esquema 2 a 3 sin borrar las tablas existentes. Se requiere
  respaldo previo para cualquier base real; la migración inversa no está prevista.
- El módulo interno `backend/controlled.py` define transiciones de trabajo y
  cancelación idempotente, pero **ninguna ruta inicia ni cancela un trabajo real**.

## Casos reproducibles

| Caso | Esperado | Comprobación |
| --- | --- | --- |
| Archivo sintético válido | 201, metadatos sin entradas | `tests/test_dictionaries_api.py` |
| Sin token | 401 | `tests/test_dictionaries_api.py` |
| Vacío, binario, nombre de ruta o línea excesiva | 422, sin almacenar | `tests/test_controlled.py` y API |
| Más de 64 KiB | 413, sin almacenar | `tests/test_dictionaries_api.py` |
| Retiro repetido | Mismo registro, contenido `NULL` | `tests/test_dictionaries_api.py` |
| Base anterior 0.2 | Conserva activos y crea tabla nueva | `tests/test_dictionaries_api.py` |
| Cancelación pendiente y en ejecución | Estados definidos, sin falso `completed` | `tests/test_controlled.py` |

Ejecutar desde la raíz con el entorno instalado:

```powershell
.\.venv\Scripts\python.exe -m pytest -q tests/test_controlled.py tests/test_dictionaries_api.py
```

El retiro lógico no garantiza borrado forense de páginas SQLite, WAL ni respaldos.
La referencia de evidencia EP4, el ejecutor real y la política de retención son
dependencias pendientes; ver [decisiones DC4](../decisiones-dc4.md).
