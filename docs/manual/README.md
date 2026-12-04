# Manual de usuario — WiFiAudit

**Estado:** borrador AM4 · 20/11/2026

**Responsable:** Álvaro Machaca
**Alcance:** interfaz local conectada a la API 0.3.1 para inventario, autorización de evaluación, historial de auditorías y alertas EP5.

## 1. Antes de empezar

WiFiAudit está diseñado únicamente para radios y laboratorios propios autorizados. La interfaz no captura contraseñas, no prueba claves y no sustituye las validaciones del backend ni los permisos de laboratorio.

El modo instalable con política firmada y aprobación separada del auditor jefe se describe en [instalacion-jefe.md](../instalacion-jefe.md). En el modo de demostración la confirmación sigue siendo una declaración del operador; no equivale a una identidad verificada.

Para la integración local se requiere Python 3.13 o posterior y las dependencias del repositorio. Desde la raíz del proyecto:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt -c constraints.txt
$env:WIFIAUDIT_API_TOKEN = (& .\.venv\Scripts\python.exe -c 'import secrets; print(secrets.token_urlsafe(32))')
.\.venv\Scripts\python.exe -m uvicorn backend.app:create_app --factory --host 127.0.0.1 --port 8000
```

En otra terminal, configura el mismo token de forma privada en la variable `WIFIAUDIT_API_TOKEN` y ejecuta `.\.venv\Scripts\python.exe -m scripts.serve_frontend`. Abre `http://127.0.0.1:8765`. El proxy local mantiene el token fuera del navegador. No abras el archivo HTML directamente cuando necesites datos del backend.

## 2. Identificar el modo de datos

La etiqueta superior comunica el origen de la información:

- **API LOCAL:** datos consultados mediante el proxy local y el backend 0.3.
- **API SIMULADA:** datos de demostración del prototipo. No son resultados reales.
- **API SIN CONEXIÓN:** el backend no respondió; la pantalla elimina los datos anteriores para no presentarlos como actuales.

## 3. Inventario

Abre **Inventario** para consultar la última observación de cada `assetId`. Cada fila resume SSID, protocolo, cifrado, canal, señal y último nivel evaluado. **Datos de la observación** despliega estándar Wi‑Fi, autenticación, fecha observada, fecha guardada y origen. Si llegó una medición después de la última auditoría, el nivel se marca como una evaluación anterior; una red sin auditoría muestra **Sin evaluar**.

La señal puede aparecer como porcentaje, dBm o ambas. La interfaz no convierte entre ambas medidas. Una lista vacía significa que la API respondió correctamente sin radios disponibles; no se agregan datos simulados en el modo local.

## 4. Autorización por radio

1. Selecciona un radio desde el inventario.
2. En **Autorización**, escribe el nombre del operador que declara el permiso.
3. Indica una vigencia entre 1 y 1440 minutos.
4. Marca la confirmación de propiedad y permiso.
5. Registra el permiso.

El permiso se vincula al `assetId`, al alcance `configurationAssessment` y a su fecha de vencimiento. El backend vuelve a comprobar su validez al evaluar. Un permiso no habilita otros radios.

En el modo instalable, el jefe registra el permiso mediante la herramienta local privada. La pantalla pide únicamente el ID del permiso y consulta su vigencia; nunca solicita la credencial del jefe. Sin política firmada el backend de ese modo no arranca.

## 5. Evaluación de seguridad

En **Evaluación** selecciona el radio y pulsa **Evaluar con permiso registrado**. La clasificación, explicación, regla, versión de reglas, recomendaciones y limitaciones vienen del backend. El estado `completed` indica que la evaluación terminó; no significa que la red sea segura.

La pantalla presenta primero el nivel, el motivo y la acción recomendada. **Ver evidencia y límites** muestra regla, versión y limitaciones técnicas. En el modo instalable el auditor jefe debe registrar las ocho reglas con sus recomendaciones y limitaciones antes del arranque; sus cambios quedan versionados en las nuevas auditorías.

Esta versión solo evalúa metadatos de configuración. La interfaz local no ofrece `/jobs`, captura inalámbrica, pruebas activas ni cancelación. Los permisos de alcance controlado no ejecutan esas operaciones.

## 6. Historial y detalle de auditorías

Abre **Historial de auditorías** para consultar la tabla cronológica de registros persistidos por el backend. **Ver resultado** abre el detalle de cada auditoría, con operación, duración, resultado, recomendaciones y limitaciones del momento de la evaluación.

Para verificar persistencia, actualiza la página o reinicia el frontend local y vuelve a abrir el historial. Una auditoría completada debe mantenerse porque se guarda en la base local del backend, no en el navegador.

Para descargar un registro, abre **Ver resultado** de la auditoría elegida y pulsa **Descargar registro TXT**. El archivo incluye una referencia SHA-256 del ID de auditoría y un alias SHA-256 del radio, además del alcance, inicio, fin, duración, estado, regla, versión, hallazgos, recomendaciones y limitaciones. Al final contiene eventos con fecha ISO 8601 UTC, nivel y campos con nombres consistentes. El nombre incorpora la referencia de auditoría para distinguir descargas.

**Informe ejecutivo PDF** abre un documento imprimible de esa misma auditoría; usa la opción del navegador **Imprimir o guardar como PDF**. Resume nivel, hallazgo, acciones y límites. Ambos formatos se basan en metadatos de configuración y omiten el SSID, identificador original del radio y otros datos sensibles. El PDF no se genera en el servidor.

El alias es seudónimo, no anonimización irreversible: si el identificador original es predecible, su hash puede compararse con valores conocidos. Los filtros de texto tampoco garantizan detectar todos los datos sensibles; revisa el informe antes de compartirlo.

La interfaz emplea la propuesta visual Audit Ledger, con superficies claras, navegación lateral e indicadores de origen de datos. Las capturas siguientes muestran **API SIMULADA** con ejemplos; no son evidencia de una auditoría real. En móvil y tablet, el botón de tres líneas muestra u oculta el panel lateral. Las tablas mantienen sus columnas y pueden desplazarse dentro de su área cuando no caben en pantalla.

![Inventario en escritorio, con datos simulados](capturas/inventario-escritorio.jpg)
![Autorización en escritorio, con datos simulados](capturas/autorizacion-escritorio.jpg)
![Evaluación en escritorio, con datos simulados](capturas/evaluacion-escritorio.jpg)
![Historial en escritorio, con datos simulados](capturas/historial-escritorio.jpg)
![Inventario en tablet, con datos simulados](capturas/inventario-tablet.jpg)
![Inventario en móvil, con datos simulados](capturas/inventario-movil.jpg)

Las siguientes capturas muestran **API LOCAL** conectada al backend con una base temporal y datos sintéticos:

![Inventario consultado al backend local](capturas/inventario-api-local.jpg)
![Autorización en modo local](capturas/autorizacion-api-local.jpg)
![Evaluación guardada por el backend local](capturas/evaluacion-api-local.jpg)
![Historial consultado al backend local](capturas/historial-api-local.jpg)

Para reproducir estas pantallas de prueba, ejecuta `python -m scripts.demo_visual` desde la raíz y abre `http://127.0.0.1:8765`. La demostración usa una base temporal y termina con Ctrl+C.

## 7. Diccionarios y alcances disponibles en la API 0.3

La API local autenticada permite crear y consultar diccionarios de ensayo con `POST /api/v1/dictionaries?name=...`, `GET /api/v1/dictionaries` y `GET /api/v1/dictionaries/{id}`; `DELETE /api/v1/dictionaries/{id}` retira el contenido y conserva sus metadatos. El archivo debe ser texto UTF-8, con un máximo de 64 KiB y 1000 entradas; las respuestas devuelven metadatos, no el contenido. La eliminación es lógica: respaldos y archivos SQLite/WAL pueden conservar restos. Estas operaciones aún no están integradas en la interfaz local.

La API admite los alcances `passiveDiscovery`, `configurationAssessment`, `controlledCapture` y `controlledCredentialTest`. El primero puede registrarse antes de la observación; los demás requieren un radio existente. La interfaz local solo registra permisos `configurationAssessment`; la API permite revocarlos y consultar la vigencia de `passiveDiscovery` o `configurationAssessment`. Los alcances controlados no ejecutan captura ni pruebas de credenciales.

## 8. Mensajes y solución de problemas

| Mensaje | Qué significa | Acción recomendada |
|---|---|---|
| No hay redes disponibles | El backend respondió con una lista vacía. | Registra una observación autorizada o confirma el entorno seleccionado. |
| API SIN CONEXIÓN | No se pudo llegar al proxy o backend local. | Inicia el backend y proxy; luego pulsa Actualizar. |
| El permiso no es válido | El permiso falta, venció, fue revocado o pertenece a otro radio/alcance. | Registra un permiso válido para el radio seleccionado. |
| Origen no permitido | La solicitud no vino del frontend local autorizado. | Usa `http://127.0.0.1:8765`; no publiques el backend local. |

## 9. Limitaciones conocidas

- La API también dispone de gestión de diccionarios y alcances controlados; la interfaz local aún no los gestiona.
- `/jobs`, captura y cancelación no están disponibles en la interfaz local; los alcances controlados no ejecutan operaciones.
- Los datos sintéticos sirven para verificar integración y no demuestran una medición de campo.
- No se guardan secretos, tokens, contraseñas, MAC, BSSID o direcciones IP en evidencias compartidas.

## Alertas EP5 en API local

En `http://127.0.0.1:8765`, abre **Alertas** para consultar `GET /api/v1/alerts`. Introduce un `assetId` y pulsa **Consultar alertas** para solicitar el filtro al backend; déjalo vacío para consultar todos los radios. Las alertas muestran referencia pública `radioRef`, fecha observada, nivel, puntaje, indicadores, explicación y limitaciones. `review` y `suspicious` son indicios para revisión humana: no confirman suplantación. La pantalla distingue carga, lista vacía y error; ante error permite reintentar. El navegador no recibe el token del backend.

La captura física sigue pendiente de validación, y los resultados DC5 siguen pendientes de integración y pruebas reales. Las imágenes siguientes usan respuestas de API simuladas y saneadas para verificar la interfaz; no acreditan captura física.

![Alertas EP5 en escritorio con datos sintéticos](imagenes/ep5-api-sintetica-escritorio.png)

![Alertas EP5 en móvil con datos sintéticos](imagenes/ep5-api-sintetica-movil.png)

Las comprobaciones `python prototipo/tests/alertas_browser.py` y `node prototipo/tests/alertas-api.js` verifican la vista y el cliente con respuestas simuladas; `python -m pytest -q` comprueba el backend con una base temporal y datos sintéticos.

La prueba `python prototipo/tests/alertas_integracion.py` usa backend y proxy locales temporales con datos sintéticos y comprueba los dos niveles y el filtro desde el navegador.
