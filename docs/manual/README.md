# Manual de usuario — WiFiAudit

**Edición AM7:** 09/12/2026 · Prueba independiente del manual pendiente.

**Responsable:** Álvaro Machaca
**Alcance:** interfaz local conectada a la API 0.3.1 para inventario, autorización de evaluación, historial de auditorías y alertas EP5.

## 1. Antes de empezar

WiFiAudit está diseñado únicamente para radios y laboratorios propios autorizados. La interfaz no captura contraseñas, no prueba claves y no sustituye las validaciones del backend ni los permisos de laboratorio.

El modo instalable con política firmada y aprobación separada del auditor jefe se describe en [instalacion-jefe.md](../instalacion-jefe.md). En API LOCAL sin política de jefe, el operador declara el permiso. El prototipo abierto como archivo guarda únicamente confirmaciones simuladas.

Para la integración local se requiere Python 3.14 y las dependencias del repositorio. Desde la raíz del proyecto:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt -c constraints.txt
$env:WIFIAUDIT_API_TOKEN = (& .\.venv\Scripts\python.exe -c 'import secrets; print(secrets.token_urlsafe(32))')
.\.venv\Scripts\python.exe -m uvicorn backend.app:create_app --factory --host 127.0.0.1 --port 8000
```

En otra terminal, configura el mismo token de forma privada en la variable `WIFIAUDIT_API_TOKEN` y ejecuta `.\.venv\Scripts\python.exe -m scripts.serve_frontend`. Abre `http://127.0.0.1:8765`. El proxy local mantiene el token fuera del navegador. No abras el archivo HTML directamente cuando necesites datos del backend.

Para ensayar con datos sintéticos, ejecuta `python -m scripts.demo_avance --check` y luego `python -m scripts.demo_avance` con el Python del entorno virtual. La base de la demo se elimina al detener ese proceso. Los puertos 8000 y 8765 deben estar libres.

## 2. Identificar el modo de datos

La etiqueta superior comunica el origen de la información:

- **API LOCAL:** datos consultados mediante el proxy local y el backend 0.3.1. La demo local también lleva esta etiqueta porque consulta el backend; sus registros tienen origen sintético.
- **API SIMULADA:** prototipo abierto como archivo. **Simular autorización** registra una confirmación de ejemplo y permite ensayar el recorrido.
- **API SIN CONEXIÓN:** el backend no respondió; la pantalla elimina los datos anteriores para no presentarlos como actuales.

## 3. Inventario

Abre **Inventario** para consultar la última observación de cada `assetId`. Cada fila resume SSID, protocolo, cifrado, canal, señal y último nivel evaluado. **Datos de la observación** despliega estándar Wi‑Fi, autenticación, fecha observada, fecha guardada y origen. Si llegó una medición después de la última auditoría, el nivel se marca como una evaluación anterior; una red sin auditoría muestra **Sin evaluar**.

La señal puede aparecer como porcentaje, dBm o ambas. La interfaz no convierte entre ambas medidas. Una lista vacía significa que la API respondió correctamente sin radios disponibles; no se agregan datos simulados en el modo local.

![Inventario desplegado con datos sintéticos](capturas/am7-inventario.jpg)

## 4. Autorización por radio

1. En Inventario, pulsa **Seleccionar radio**.
2. En **Autorización**, escribe el nombre del operador que declara el permiso.
3. Indica una vigencia entre 1 y 1440 minutos.
4. Escribe el **motivo del permiso**; queda en el registro.
5. Marca la confirmación de propiedad y permiso.
6. Pulsa **Registrar permiso**.

El permiso se vincula al `assetId`, al alcance `configurationAssessment` y a su fecha de vencimiento. El backend vuelve a comprobar su validez al evaluar. Un permiso no habilita otros radios. Cada permiso queda en el **Registro de permisos** de la pantalla, con alcance, operador, motivo y vigencia. Para los alcances sensibles (captura y prueba de credenciales), el laboratorio puede exigir la credencial del auditor jefe configurada en **Configuración**.

En el modo instalable, el jefe registra el permiso mediante la herramienta local privada. La pantalla pide únicamente el ID del permiso y consulta su vigencia; nunca solicita la credencial del jefe. Sin política firmada el backend de ese modo no arranca.

![Autorización local con un radio sintético](capturas/am7-autorizacion.jpg)

## 5. Evaluación de seguridad

En **Evaluación** selecciona el radio y pulsa **Evaluar con permiso registrado**. La clasificación, explicación, regla, versión de reglas, recomendaciones y limitaciones vienen del backend. El estado **Completada** (`completed` en el log de auditoría) indica que la evaluación terminó; no significa que la red sea segura.

La pantalla presenta primero el nivel, el motivo y la acción recomendada. **Ver evidencia y límites** muestra regla, versión y limitaciones técnicas. En modo local, el personal de TI edita las ocho reglas —con un nombre descriptivo, explicación, recomendaciones y limitaciones— desde **Configuración**; en modo instalable las registra el auditor jefe con su credencial. Los cambios quedan versionados en las nuevas auditorías.

La evaluación solo usa metadatos de configuración. La captura inalámbrica y la recuperación de credenciales las ejecuta el motor del laboratorio fuera del navegador; la interfaz muestra sus resultados (**Prueba controlada**) y administra los **Diccionarios**, pero no ejecuta esas operaciones.

## 6. Historial y detalle de auditorías

Abre **Historial de auditorías** para consultar la lista cronológica de registros persistidos por el backend. **Ver resultado** abre el detalle de cada auditoría, con operación, duración, resultado, recomendaciones y limitaciones del momento de la evaluación.

Para verificar persistencia, actualiza la página o reinicia el frontend local y vuelve a abrir el historial. Una auditoría completada debe mantenerse porque se guarda en la base local del backend, no en el navegador.

Para descargar un registro, abre **Ver resultado** de la auditoría elegida y pulsa **Descargar log (JSON Lines)**. El archivo es un registro estructurado —un evento JSON por línea, alineado con **NIST SP 800-53 AU-3**— con una referencia SHA-256 del ID de auditoría, un alias SHA-256 del radio, el alcance, marcas de tiempo ISO 8601 UTC, la regla, el resultado y el hallazgo saneado. Es el log técnico, distinto del informe ejecutivo. El nombre incorpora la referencia de auditoría para distinguir descargas.

**Vista de impresión / PDF** abre el informe ejecutivo de esa misma auditoría. Pulsa **Imprimir o guardar como PDF** y elige el destino en el diálogo del navegador. Usa **Cerrar** o Escape para volver al detalle. Resume nivel, hallazgo, acciones y límites. Además, desde el **Panel**, **Informe ejecutivo** genera un informe consolidado del laboratorio (resumen por nivel y radios que requieren atención), también imprimible a PDF. Todos se basan en metadatos de configuración y omiten el SSID, el identificador original del radio y otros datos sensibles; el PDF no se genera en el servidor.

El alias es seudónimo, no anonimización irreversible: si el identificador original es predecible, su hash puede compararse con valores conocidos. Los filtros de texto tampoco garantizan detectar todos los datos sensibles; revisa el informe antes de compartirlo.

En móvil o tablet, el botón de tres líneas muestra el panel lateral. En móvil el historial se presenta en tarjetas.

![Vista del informe ejecutivo con datos sintéticos](capturas/am7-informe.jpg)

## 7. Diccionarios y alcances disponibles en la API 0.3.1

La API local autenticada permite crear y consultar diccionarios de ensayo con `POST /api/v1/dictionaries?name=...`, `GET /api/v1/dictionaries` y `GET /api/v1/dictionaries/{id}`; `DELETE /api/v1/dictionaries/{id}` retira el contenido y conserva sus metadatos. El archivo debe ser texto UTF-8, con un máximo de 64 KiB y 1000 entradas; las respuestas devuelven metadatos, no el contenido. La eliminación es lógica: respaldos y archivos SQLite/WAL pueden conservar restos. Estas operaciones ya están integradas en la interfaz local (módulo **Diccionarios**: cargar, listar, corregir y retirar).

La API admite los alcances `passiveDiscovery`, `configurationAssessment`, `controlledCapture` y `controlledCredentialTest`. El primero puede registrarse antes de la observación; los demás requieren un radio existente. La interfaz local registra permisos `configurationAssessment` desde Autorización y muestra el registro de pruebas controladas (`/jobs`) en **Prueba controlada**; la API permite revocar permisos y consultar la vigencia de `passiveDiscovery` o `configurationAssessment`. Los alcances controlados no ejecutan captura ni pruebas de credenciales desde el navegador: eso corre en el motor.

## 8. Mensajes y solución de problemas

| Mensaje | Qué significa | Acción recomendada |
|---|---|---|
| No hay redes disponibles | El backend respondió con una lista vacía. | Registra una observación autorizada o confirma el entorno seleccionado. |
| API SIN CONEXIÓN | No se pudo llegar al proxy o backend local. | Inicia el backend y proxy; luego pulsa Actualizar. |
| El permiso no es válido | El permiso falta, venció, fue revocado o pertenece a otro radio/alcance. | Registra un permiso válido para el radio seleccionado. |
| Origen no permitido | La solicitud no vino del frontend local autorizado. | Usa `http://127.0.0.1:8765`; no publiques el backend local. |

## 9. Limitaciones conocidas

- La gestión de diccionarios y el registro de pruebas controladas (`/jobs`) ya están en la interfaz local.
- La captura y la recuperación de credenciales las ejecuta el motor del laboratorio, fuera del navegador; la interfaz solo muestra sus resultados.
- Los datos sintéticos sirven para verificar integración y no demuestran una medición de campo.
- No se guardan secretos, tokens, contraseñas, MAC, BSSID o direcciones IP en evidencias compartidas.

## 10. Alertas EP5 en API local

En `http://127.0.0.1:8765`, abre **Alertas** para consultar `GET /api/v1/alerts`. Introduce un `assetId` y pulsa **Consultar alertas** para solicitar el filtro al backend; déjalo vacío para consultar todos los radios. Las alertas muestran referencia pública `radioRef`, fecha observada, nivel, puntaje, indicadores, explicación y limitaciones. Las etiquetas **Revisar** (`review`) y **Sospechosa** (`suspicious`) son indicios para revisión humana: no confirman suplantación. La pantalla distingue carga, lista vacía y error; ante error permite reintentar. El navegador no recibe el token del backend. La tarjeta **Alertas** del panel muestra el número de la última consulta hecha en esta pantalla y, si se aplicó, el filtro usado; antes de consultar muestra «—».

**Referencia y limitaciones** abre el alias público del radio y el contexto necesario para interpretar la alerta. Si la consulta falla, usa **Reintentar**. Para volver a ver todos los registros, borra el identificador y pulsa **Consultar alertas**.

![Filtro de alertas aplicado en móvil con datos sintéticos](capturas/am7-alertas-movil.jpg)

RF09 cuenta con validación de campo saneada (12/12/2026); en la interfaz, cada indicio se ancla al estándar que define el personal de TI, con su significado y la acción recomendada. RF05 (captura física) y RF06/RF08 (recuperación de credenciales y su resultado) también cuentan con evidencia de campo saneada (11–12/12/2026).

## 11. Evidencia de revisión de AM7

El 09/12/2026 se ensayó el recorrido con Chromium a 1440 × 950 y 390 × 844, una base temporal y registros sintéticos. Se comprobó inventario, permiso por radio, evaluación, persistencia del historial al recargar y después de reiniciar el backend con la misma base, rechazo 403 tras revocar un permiso, dos archivos TXT, correspondencia del informe imprimible, foco del diálogo y filtro de alertas. La prueba usó el backend de la aplicación mediante un cliente de prueba. Los casos de inventario vacío y error de alertas también se comprobaron en el entorno automatizado. La vista de prueba controlada indica que la integración está pendiente.

Queda pendiente que una segunda persona siga esta guía sin ayuda y registre los pasos que necesitó aclarar.
