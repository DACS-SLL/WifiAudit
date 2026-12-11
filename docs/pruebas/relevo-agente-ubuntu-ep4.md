# Relevo para el agente que acompañará la prueba EP4 en Ubuntu

**Fecha del relevo:** 02/12/2026. **Operador y revisor:** Daniel Casas.
**Objetivo:** comprobar una captura EAPOL real del WiFi propio de Daniel con el
ejecutor local EP4 y registrar un resultado saneado. Guiar **un paso por vez** según
la salida observada; no asumir que una captura ya ocurrió.

## Contexto ya comprobado

- La PC de Daniel usa MediaTek Wi-Fi 6 MT7921. En Windows informa que el modo
  monitor de red no es compatible. Al arrancar Ubuntu desde un SSD externo, `iw dev`
  mostró `phy0` y `wlp2s0`, y `iw list` incluyó `monitor` entre los modos admitidos.
- En una sesión Ubuntu anterior, `command -v dumpcap` devolvió `/usr/bin/dumpcap` y
  `command -v tshark` devolvió `/usr/bin/tshark`. El Ubuntu live se creó sin
  persistencia; comprobar o reinstalar herramientas después de cada reinicio.
- **No se ha acreditado una captura real todavía.** El canal exacto del WiFi de casa
  se confirmó como 36 en Ubuntu el 02/12/2026. El teléfono mostró banda 5 GHz,
  pero no se pudo confirmar su BSSID ni su canal exacto.
- El 02/12/2026 hubo tres intentos reales: todos terminaron en `failed`,
  `emptyOrInvalidEvidence`, con `evidence: null`. Dos intentos localizaron el
  rechazo en la validación del intercambio EAPOL; cambiar el ancho de 20 a 40 MHz
  no lo resolvió. La suite automatizada reportó 94 pruebas aprobadas. **EP4 sigue
  pendiente.** El parche temporal de Ubuntu Live no quedó confirmado en Git.
- Daniel es propietario del router de Internet de casa y del teléfono que usará
  como cliente. No localizaron el router básico. No cambiar el canal, seguridad ni
  servicio del router de casa ni afectar a otros usuarios.
- Rama publicada: `feat/danielPruebaCapturaEp4`, commit de la guía y ejecutor
  `5cef1cb` o posterior; ejecutor `scripts/lab_capture_ep4.py`. Partió de `main`,
  sin integrar aún la rama experimental de Enyelbert. En Windows pasaron 94 pruebas
  automatizadas, incluida la integración de permiso con backend local temporal; esas
  pruebas no acreditan radio real. No hay PR de esta rama para fusionar todavía.
- La guía completa de laboratorio está en
  `docs/pruebas/daniel-laboratorio-ep4.md` de esta misma rama.

## Reglas para acompañar la sesión

1. El router de casa es el punto de acceso; el teléfono de Daniel es el cliente; la
   PC Ubuntu es el observador. El teléfono se reconecta **manualmente** a su propio
   WiFi después de comenzar la captura. No usar desautenticación ni inyección.
2. Nunca pedir que Daniel pegue en el chat SSID real, BSSID, MAC de su teléfono,
   contraseña WiFi, token, captura pcapng ni rutas privadas. Los introduce solo en
   su terminal. Pedir únicamente canal, estado, `errorCode`, cantidad de mensajes y
   una descripción saneada de errores. Si envía una foto, indicarle cómo redactar
   identificadores antes de usarla como evidencia.
3. El ejecutor crea una base, API y permiso `controlledCapture` **temporales en
   127.0.0.1**. Requiere que Daniel escriba `AUTORIZO`; la autorización ya declarada
   no sustituye ese registro técnico. La API y la captura privadas se eliminan al
   terminar el proceso. No afirmar persistencia de esa evidencia.
4. Detenerse si cambia la interfaz, el canal no coincide, no se puede usar
   `dumpcap`, falla el permiso o el resultado no es `completed`. Diagnosticar el
   mensaje antes de repetir. Una prueba sintética o manual no equivale a EP4 real.
5. La conexión de la PC se puede cortar al poner el WiFi en monitor. Daniel puede
   seguir hablando con el agente desde el teléfono con datos móviles. Preparar
   repositorio y dependencias antes de desconectar `wlp2s0`.

## Recorrido que debe guiar el agente

### 1. Preparación con Internet todavía disponible

En Ubuntu live, si aún no existe el checkout:

```bash
git clone --branch feat/danielPruebaCapturaEp4 https://github.com/DACS-SLL/WifiAudit.git
cd WifiAudit
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt -c constraints.txt
sudo apt update && sudo apt install -y iw tshark
```

Comprobar `git branch --show-current`, `command -v iw`, `command -v dumpcap` y
`command -v tshark`. Si ya existe un checkout, inspeccionar su rama y estado antes
de usarlo; no sobrescribir trabajo local. Comprobar `sudo dumpcap -D` e `iw dev`.

### 2. Identificar el radio propio y el canal, todavía en modo normal

Conectar temporalmente Ubuntu al mismo WiFi de casa que usará el teléfono y ejecutar:

```bash
iw dev wlp2s0 link
nmcli -f IN-USE,SSID,BSSID,CHAN,FREQ dev wifi list
```

Daniel anota **en privado** el BSSID y el `CHAN` de la red conectada. Confirmar que
la fila corresponde a la banda 5 GHz si el teléfono usa esa banda. No deducir canal
de la palabra «5 GHz». Si el teléfono se reconecta en otra banda o a otro BSSID,
ajustar la prueba al canal realmente utilizado antes de ejecutar EP4.

El teléfono muestra en sus detalles WiFi una dirección **MAC aleatoria** para esa
red; esa es la MAC privada que el ejecutor solicita. No pedirla en el chat.

### 3. Crear la interfaz monitor

Solo después de confirmar que `phy0` y `wlp2s0` siguen siendo los nombres correctos.
Reemplazar el ejemplo `36` por el canal real anotado:

```bash
CANAL=36
sudo nmcli device disconnect wlp2s0
sudo iw phy phy0 interface add mon0 type monitor
sudo ip link set mon0 up
sudo iw dev mon0 set channel "$CANAL"
iw dev mon0 info
```

Si `mon0` ya existe, inspeccionar `iw dev` y no repetir su creación. Si un comando
falla, pedir solo el error saneado y no continuar con una interfaz o canal inciertos.

### 4. Comprobar y ejecutar el código EP4

Desde la raíz del repositorio clonado:

```bash
.venv/bin/python -m scripts.lab_capture_ep4 --interface mon0 --channel "$CANAL"
```

Este primer comando no captura. Debe decir que el equipo está listo. Si falla por
permisos de `dumpcap`, resolver ese acceso local antes de seguir; no iniciar toda la
aplicación como root para ocultar el problema. Si pasa:

```bash
.venv/bin/python -m scripts.lab_capture_ep4 --interface mon0 --channel "$CANAL" --duration 60 --execute
```

Daniel escribe en su terminal un alias como `router-casa-daniel-01`, el SSID privado,
`Daniel Casas`, el BSSID privado, la MAC WiFi privada del teléfono y `AUTORIZO`.
Cuando el ejecutor imprima «Captura iniciada», Daniel apaga y enciende **solo el WiFi
de su teléfono** para reconectarlo al router. Esperar el resultado; no reiniciar el
router ni desconectar a otros usuarios.

### 5. Interpretar sin exagerar el resultado

| Resultado | Acción del agente |
| --- | --- |
| `completed` con `evidence.referenceId`, hash y paquetes | Registrar como prueba EP4 real de esta sesión, con commit y límite de retención temporal. Pedir solo salida saneada. |
| `failed` con `authorizationInvalid` | Revisar el flujo local y el token; no declarar captura. |
| `failed` con `captureFailed` o `captureToolFailed` | Comprobar permisos de `dumpcap`, interfaz y filtro EAPOL del proveedor. Comparar con captura manual privada antes de modificar código. |
| `failed` con `emptyOrInvalidEvidence` | Leer el nuevo diagnóstico local: distinguir paquetes capturados, EAPOL detectado, tramas vinculadas y secuencia. Comprobar canal, BSSID y MAC privados localmente. |
| `timedOut` o `cancelled` | Registrar causa, sin referencia de éxito. |

El proveedor aplica el filtro `ether proto 0x888e` **solo en modo `managed`** (la PC
es el cliente y EAPOL llega con trama Ethernet). En modo `monitor` ese filtro BPF
descartaría todas las tramas 802.11, así que el proveedor captura sin filtro y el
analizador acota el archivo temporal a las dos direcciones autorizadas; fue la causa
probable de los `emptyOrInvalidEvidence` del 02/12/2026. Elige el modo con
`--mode monitor` (opción A) o `--mode managed` (opción B). Tras una captura fallida,
lee el campo `diagnosis` del diagnóstico: `sinPaquetesCapturados` (canal, asociación
o permisos de `dumpcap`), `sinTramasEapol` (filtro o modo de enlace: en monitor
confirma canal y que no haya filtro), `sinTramasDelParAutorizado` (BSSID, MAC del
cliente o canal no coinciden) o `intercambioIncompleto` (faltó parte del handshake;
repite la reconexión). No afirmar la causa sin evidencia.

El ejecutor imprime después del resultado un **diagnóstico local saneado**:
`capturedPackets` cuenta bloques de paquetes del PCAPNG temporal;
`eapolFrames` cuenta los que tshark identifica como EAPOL;
`matchingFrames` cuenta los que contienen ambas direcciones privadas buscadas;
`parsedFrames` cuenta los que además tienen un único número de mensaje y contador
de repetición; `messageNumbers` enumera solo números 1–4; `integrity` describe
si la secuencia está completa. No imprimir ni compartir direcciones ni capturas.
Si el estado `stage` queda antes de `analyzed`, un fallo técnico impidió completar
alguna etapa y los contadores posteriores no están disponibles. Un `completed`
del ejecutor sigue siendo el criterio de aceptación; el diagnóstico no lo sustituye.

### 6. Restauración y evidencia

Tras terminar el proceso, confirmar `iw dev` y, si existe `mon0`:

```bash
sudo iw dev mon0 del
sudo nmcli device connect wlp2s0
```

Conservar fuera de Git una nota saneada con fecha, versión de Ubuntu, adaptador,
banda/canal, commit de la rama, comando, estado y `errorCode` o referencia pública.
No subir pcapng, contraseña, SSID/BSSID/MAC reales ni token. Si la prueba queda
pendiente, indicar exactamente qué bloqueó el hito y cuál es la siguiente prueba.

## Enlaces para el agente

- Rama: https://github.com/DACS-SLL/WifiAudit/tree/feat/danielPruebaCapturaEp4
- Ejecutable: https://github.com/DACS-SLL/WifiAudit/blob/feat/danielPruebaCapturaEp4/scripts/lab_capture_ep4.py
- Guía de laboratorio: https://github.com/DACS-SLL/WifiAudit/blob/feat/danielPruebaCapturaEp4/docs/pruebas/daniel-laboratorio-ep4.md
