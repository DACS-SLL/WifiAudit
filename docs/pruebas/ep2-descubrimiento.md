# EP2 · Descubrimiento de redes autorizadas

## Alcance

El módulo consulta redes visibles con `netsh`, interpreta salida en español o inglés
y filtra por la pareja exacta SSID+BSSID del registro local. Solo después del filtro crea el
JSON público. No conecta, desconecta, captura tráfico ni prueba contraseñas.
El alcance contractual del permiso se llama `passiveDiscovery`; esta denominación no
acredita que el adaptador no emita tramas durante la búsqueda administrada por Windows.

## Ejecución segura

Primero crear fuera del repositorio un archivo de autorización con alcance
`passiveDiscovery`. No registrar claves. Para revisar sin hardware:

```powershell
python -m motor_wifi --authorization examples/autorizacion-saneada.json --input examples/netsh-redes-saneadas.txt
```

Para una ejecución real, iniciar la API y registrar un permiso `passiveDiscovery` por
`assetId` con `POST /api/v1/authorizations`. Añadir a cada entrada privada el
`passiveAuthorizationId` devuelto y configurar el mismo `WIFIAUDIT_API_TOKEN` del
servidor. Omitir `--input` solo después de confirmar permisos y alcance:

```powershell
python -m motor_wifi --authorization C:\ruta\privada\autorizacion-local.json
```

El archivo privado permanece fuera de Git. Si falta una red, el alcance, confirmación,
`assetId` o BSSID son inválidos, o la API no confirma un permiso vigente para el mismo
radio y alcance, el proceso termina con código 2 antes de ejecutar `netsh`.
Una revocación bloquea el siguiente escaneo. El backend vuelve a validar al guardar;
puede rechazar una medición si el permiso se revoca entre escaneo y almacenamiento.
Después de filtrar, el motor guarda automáticamente cada observación detectada mediante
`POST /api/v1/networks` y muestra la respuesta del servidor con `createdAt`. No hay
envío automático al ejecutar con `--input`: ese modo solo imprime datos `synthetic`.
Si se guardan algunos radios y otro falla, la CLI indica cuántos se confirmaron y
termina con código 3. Antes de repetir, revisar el historial para evitar duplicados.

## Evidencia saneada

El fixture contiene una red autorizada y otra fuera de alcance, ambas sintéticas. Las pruebas
confirman que solo se entrega `lab-ap-01-radio-5g`, que el BSSID no sale en el JSON y que el
nombre de la red ajena tampoco aparece serializado. `--input` produce `synthetic` y
no acredita una medición real.
