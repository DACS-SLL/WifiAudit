# EP1–EP3 · Validación en vivo antes de cerrar el hito

Responsable de ejecución: Enyelbert Panta. Revisor y decisión de aceptación: Daniel Casas.
Ejecutar sobre el commit exacto del PR #4, en un Windows con adaptador WiFi y un radio
propio o de laboratorio. La suite sintética y CI permiten fusionar el código; este
recorrido acredita por separado el funcionamiento con hardware.

## Preparación privada

1. Registrar fuera de Git la autorización del dueño del radio: autorizador y rol,
   referencia o firma, fecha, vigencia, alcance `passiveDiscovery`, `assetId`, SSID y
   BSSID del equipo incluido. No copiar aquí esos valores reales ni ninguna clave.
2. Confirmar modelo de adaptador y controlador, Windows y servicio WLAN AutoConfig.
   `Get-Service WlanSvc`, `netsh wlan show drivers` y `netsh wlan show interfaces`
   ayudan a comprobar compatibilidad. Sanear cualquier salida antes de compartirla.
3. Iniciar la API en `127.0.0.1:8000` con una base de laboratorio separada y un
   `WIFIAUDIT_API_TOKEN` aleatorio de al menos 32 caracteres. Mantener el mismo token
   de forma privada en la terminal desde la que se ejecutará el motor.
4. Con el token, crear en `/docs` un permiso por `assetId` mediante
   `POST /api/v1/authorizations`:

   ```json
   {"assetId":"<alias-del-radio>","confirmed":true,"actorName":"<operador>","scope":"passiveDiscovery","validForMinutes":60}
   ```

5. Guardar el `id` devuelto como `passiveAuthorizationId` en el archivo privado de
   autorización del motor, junto con el SSID y BSSID exactos de ese radio. El
   archivo debe permanecer fuera del repositorio y no incluir contraseñas.

## Recorrido obligatorio

| Paso | Acción | Resultado para aceptar |
| --- | --- | --- |
| 1. Permiso previo | Con la API apagada o token erróneo, intentar el motor sin `--input` | Sale con código 2 antes de `netsh`; no hay observación nueva |
| 2. Lectura autorizada | Restaurar API/token y ejecutar `python -m motor_wifi --authorization <archivo-privado>` | Sale con código 0; solo radios autorizados; `source=detected`, `observedAt` y `createdAt` presentes |
| 3. Datos de radio | Comparar localmente con `netsh wlan show networks mode=bssid` | `ssid`, estándar, protocolo, autenticación, cifrado, canal y porcentaje reflejan lo observado; `signalDbm=null` si no se midió; no se infiere SAE ni dBm |
| 4. Privacidad | Inspeccionar JSON de la CLI y respuesta API | No aparecen BSSID, redes ajenas, token ni `passiveAuthorizationId` en la respuesta pública; la evidencia compartida está saneada |
| 5. Persistencia | Consultar `GET /api/v1/networks/{assetId}` y reiniciar la API | La misma observación se recupera; `createdAt` procede del servidor |
| 6. Historial | Repetir una lectura autorizada con el mismo `assetId` y consultar `/observations` | Hay dos mediciones internas, una entrada en inventario y la más reciente se muestra primero |
| 7. Revocación | Revocar con `POST /api/v1/authorizations/{id}/revoke` y repetir el motor | Sale con código 2 antes de `netsh` y no aparece una nueva observación |
| 8. Alcance incorrecto | Con un permiso de otro `assetId` o de `configurationAssessment` en el archivo privado, repetir el motor | Sale con código 2 antes de `netsh`; no aparece una nueva observación |
| 9. Interfaz | Abrir el frontend local con la API activa | El inventario muestra la medición real y sus unidades, sin confundir `wifiStandard` con `securityProtocol` |
| 10. Evaluación | Conceder un permiso nuevo `configurationAssessment` para ese `assetId` y ejecutar la auditoría desde la interfaz | La evaluación devuelve nivel, explicación, regla y límites; aparece en historial; `completed` no se interpreta como «red segura» |

El comando `netsh` muestra redes visibles; no debe describirse como prueba de que
Windows no emitió tramas durante la búsqueda. Solo se usa con la autorización previa.
Si no aparece el radio esperado, comprobar `WlanSvc`, controlador, banda y cobertura;
registrar el fallo sin convertir datos antiguos en una lectura actual.

## Registro de resultados

Para cada paso anotar fecha y hora, commit, Windows/adaptador/controlador, referencia
privada del permiso, resultado esperado, resultado observado, incidencia y firma de
revisión de Daniel. Adjuntar únicamente evidencia saneada. Si un envío falla después
de guardar otros radios, revisar el historial antes de repetir para evitar duplicados.
Cerrar la API y el frontend con `Ctrl+C` al terminar y comprobar que los puertos
locales 8000 y 8765 no permanecen abiertos.
