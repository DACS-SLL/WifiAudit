# Prueba presencial EP4 en Ubuntu - rama de Daniel

**Alcance:** ejecutar el proveedor real ya integrado en `main` con un radio y un
teléfono propios o expresamente autorizados. Esta herramienta local no añade rutas
`/jobs` ni modifica la rama de Enyelbert. La API, base de datos, token y captura se
crean en un directorio temporal privado y se eliminan al finalizar. El resultado en
pantalla contiene únicamente el estado y la referencia saneada.

## Antes de poner el adaptador en monitor

1. Iniciar Ubuntu directamente desde el SSD. Preparar una segunda conexión si se
   necesita comunicación durante la captura; el WiFi de la PC puede desconectarse.
2. Mientras haya Internet, obtener esta rama y sus dependencias Python:

   ```bash
   git clone --branch feat/danielPruebaCapturaEp4 https://github.com/DACS-SLL/WifiAudit.git
   cd WifiAudit
   python3 -m venv .venv
   .venv/bin/python -m pip install -r requirements-dev.txt -c constraints.txt
   sudo apt update && sudo apt install -y iw tshark
   ```

   Si la rama aún no está publicada, trasladar una copia del checkout local de Daniel
   por un medio privado. Al ser Ubuntu *live* sin persistencia, la instalación y el
   checkout pueden perderse al reiniciar.

3. Enyelbert lleva el router y un teléfono propio, confirma el alcance autorizado y
   consulta en privado el SSID, BSSID del radio, MAC WiFi del teléfono **para esa red**,
   banda y canal. No copiar esos datos a Git ni al informe compartido.
4. Ejecutar `sudo dumpcap -D` e identificar la interfaz WiFi. Las imágenes previas
   mostraron `phy0` y `wlp2s0`; confirmar de nuevo tras cada arranque.

### Escenario alternativo: router y teléfono de Daniel

También se puede ejecutar la misma prueba con un router básico y un teléfono propios
de Daniel. Es preferible un laboratorio separado para no alterar el WiFi familiar.
El router no necesita Internet/WAN: debe emitir un SSID de prueba con WPA2-Personal
o WPA3-Personal y un canal conocido. Si ofrece 2,4 GHz, elegir un canal fijo permitido
como 1, 6 u 11 simplifica la comprobación; anotar el canal realmente configurado y
su BSSID en privado. Si el teléfono avisa que la red no tiene Internet, mantener la
conexión WiFi durante la prueba. Preparar `git clone`, paquetes y dependencias antes
de desconectar el WiFi de Ubuntu. En el ejecutor, escribir `Daniel Casas` como
persona que autoriza y un alias como `router-lab-daniel-01` como `assetId`.

El router de casa también sirve si Daniel es propietario y limita la prueba a su
teléfono; conviene no cambiar su canal ni desconectar otros equipos durante la sesión.

## Interfaz monitor y canal

Estos comandos solo se usan después de confirmar el canal real del router. `6` es un
ejemplo y debe reemplazarse. Se desconecta el WiFi de la PC; no desconectar ni alterar
otros clientes.

```bash
CANAL=6
sudo nmcli device disconnect wlp2s0
sudo iw phy phy0 interface add mon0 type monitor
sudo ip link set mon0 up
sudo iw dev mon0 set channel "$CANAL"
iw dev mon0 info
```

Si alguno falla, anotar el error y detenerse. Si `mon0` ya existe, no repetir el
comando de creación: inspeccionarlo con `iw dev`.

## Ejecutar la prueba del código

Primero se comprueba interfaz, modo monitor, canal y acceso de `dumpcap` sin capturar:

```bash
.venv/bin/python -m scripts.lab_capture_ep4 --interface mon0 --channel "$CANAL"
```

Si el resultado dice que falta permiso de `dumpcap`, Enyelbert debe resolver la
configuración de captura local antes de continuar; no ejecutar toda la aplicación
como root para ocultar ese problema.

Cuando pase la comprobación, ejecutar una prueba de hasta 60 segundos:

```bash
.venv/bin/python -m scripts.lab_capture_ep4 --interface mon0 --channel "$CANAL" --duration 60 --execute
```

El comando solicita en privado el `assetId` (alias, por ejemplo
`router-lab-enyel-01`), SSID, nombre de quien autoriza, BSSID y MAC del teléfono.
Requiere escribir `AUTORIZO`. Luego crea el registro manual del radio y el permiso
`controlledCapture` en una API temporal local, vuelve a comprobar el permiso durante
la captura e informa cuándo reconectar **manualmente solo el teléfono propio**.
Registrar la salida saneada: `status`, `errorCode`, `evidence.referenceId`, hash,
cantidad y fecha. `completed` exige un intercambio coherente 1-4; `failed` o
`timedOut` no acredita captura real. Una captura manual previa en Wireshark/dumpcap
no valida por sí sola este ejecutor.

La captura y la base privadas se borran al salir. Antes de apagar Ubuntu, conservar
solo el resultado saneado, comando, commit, versión, fecha y observaciones. No subir
pcapng, token, SSID, BSSID, MAC ni credenciales al repositorio.

## Restaurar la conexión

Al terminar la captura y cerrar el ejecutor:

```bash
sudo iw dev mon0 del
sudo nmcli device connect wlp2s0
```

Si hubo un error, ejecutar `iw dev` antes de borrar para confirmar que `mon0` existe.
No borrar otras interfaces. Para volver a Windows, apagar Ubuntu y retirar el SSD
después del apagado.

## Límites conocidos

- Esta rama parte de `main`; usa el proveedor existente con una interfaz `mon0` ya
  preparada. No integra todavía los cambios de canal/modo de la rama de Enyelbert.
- El proveedor aplica el filtro `ether proto 0x888e` solo en `--mode managed`; en
  `--mode monitor` captura sin filtro porque ese BPF no coincide con tramas 802.11.
  Tras un fallo, usa el campo `diagnosis` del diagnóstico (`sinPaquetesCapturados`,
  `sinTramasEapol`, `sinTramasDelParAutorizado`, `intercambioIncompleto`) para ubicar
  la etapa antes de tocar el código o revisar permisos de `dumpcap`.
- El backend local de esta prueba es temporal. El registro confirma la autorización
  declarada del laboratorio, pero no constituye autenticación de identidad comercial.
- La ejecución real todavía no ha sido validada. Etiquetar cualquier resultado
  sintético como sintético.
