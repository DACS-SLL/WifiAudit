# RF06 · Prueba de diccionario de campo (recuperación controlada)

Guía para cerrar RF06: capturar un handshake WPA2 **propio** conservando el archivo,
extraerlo a `handshake.json` y ejecutar la prueba de diccionario, que registra en `/jobs`
solo **tiempo y resultado** (nunca la contraseña). Escenario propio y autorizado
(`controlledCredentialTest`). El motor y `/jobs` ya existen y están probados; aquí se corre
en campo con tu adaptador USB en modo monitor.

> A diferencia de EP4, aquí **se conserva el pcapng** para poder derivar el PMK/MIC. El
> `handshake.json` resultante tiene SSID, direcciones y nonces reales: es local y privado,
> no va a Git ni a ningún chat.

## Reglas que no se rompen

- Solo tu router y tu cliente propios. No se inyecta ni se desautentica a nadie: la captura
  es pasiva y el handshake se provoca reconectando **tu propio** cliente.
- No pegues SSID, BSSID, MAC, contraseña ni el `handshake.json` en el chat. De la prueba
  solo sale evidencia saneada: `recovered`, `elapsedMs`, intentos y `secretRef` (SHA-256).
- Borra el pcapng y el `handshake.json` al terminar.

## 0. ¿El adaptador USB sirve? (lo primero)

En Ubuntu, conecta el adaptador e identifícalo:

```bash
iw dev                 # anota la interfaz nueva, p. ej. wlan1, y su phy (phyN)
iw phy phy1 info | sed -n '/Supported interface modes/,/valid interface combinations/p'
```

En «Supported interface modes» debe aparecer **`* monitor`**. Si no aparece, ese adaptador
no sirve para la opción monitor y habría que probar otro chipset. Si aparece, continúa.

## 1. Poner el adaptador en modo monitor

Sustituye `wlan1`/`phy1` y el canal por los tuyos (el canal de 5 GHz de tu router, p. ej. 36):

```bash
CANAL=36
sudo ip link set wlan1 down
sudo iw dev wlan1 set type monitor
sudo ip link set wlan1 up
sudo iw dev wlan1 set channel "$CANAL"
iw dev wlan1 info      # confirma type monitor y el canal
```

## 2. Capturar el handshake (conservando el archivo)

Captura corta en ese canal y, mientras corre, **reconecta tu propio cliente** (apaga y
enciende el WiFi del teléfono) para provocar el four-way handshake:

```bash
sudo dumpcap -i wlan1 -a duration:90 -w /tmp/hs.pcapng
```

No se usa filtro BPF porque en modo monitor las tramas son 802.11; el archivo es temporal,
local y se borra al final. Confirma que capturaste el handshake:

```bash
tshark -r /tmp/hs.pcapng -Y eapol -T fields -e wlan_rsna_eapol.keydes.msgnr | sort | uniq -c
```

Debes ver al menos los mensajes **1 y 2** (idealmente 1–4). Si no aparecen, repite la
reconexión; asegúrate de que el canal coincide y el cliente se asocia durante la captura.

## 3. Extraer el handshake a JSON

```bash
.venv/bin/python -m scripts.lab_handshake_extract --capture /tmp/hs.pcapng --ssid '<TU_SSID>' --out handshake.json
```

El SSID lo escribes tú (queda solo en el archivo local). El extractor toma del pcapng las
direcciones, los nonces, el MIC y la trama EAPOL (con el MIC a ceros) y escribe
`handshake.json`. Si dice que no encontró el mensaje 2, vuelve al paso 2.

## 4. Ejecutar la prueba de diccionario

Usa un diccionario local (UTF-8). Para **validar el pipeline**, incluye tu propia frase de
acceso en la lista: si sale `recovered: true`, RF06 quedó demostrado de extremo a extremo.

```bash
.venv/bin/python -m scripts.lab_credential_test --capture handshake.json --dictionary lista.txt           # comprobación previa
.venv/bin/python -m scripts.lab_credential_test --capture handshake.json --dictionary lista.txt --execute  # ejecuta y registra
```

El ejecutor levanta una API temporal en loopback, confirma el permiso
`controlledCredentialTest`, corre la recuperación y registra en `/jobs` un resultado
saneado. Te pedirá, solo en tu terminal: `assetId`, tu nombre, el `referenceId` de la
captura y `AUTORIZO`. Imprime `recovered`, `attempts`, `entriesTested`, `elapsedMs` y
`secretRef`; **nunca la contraseña**.

## 5. Interpretar y registrar

| Resultado | Qué significa |
| --- | --- |
| `completed` · `recovered: true` + `secretRef` | La frase estaba en el diccionario; RF06 demostrado (reporta tiempo y resultado, RF08) |
| `completed` · `recovered: false` | Diccionario agotado sin coincidencia; el pipeline funcionó |
| `failed` / `timedOut` | Sin recuperación; revisa `errorCode` y el handshake |

Registra, **sin datos privados**: fecha, equipo y adaptador USB (chipset/driver), canal,
`status`, `recovered`, `attempts`, `entriesTested`, `elapsedMs`, `secretRef` y el commit.
Guarda la nota fuera de Git (p. ej. `D:\Ciber\revision-daniel`).

## 6. Restaurar y limpiar

```bash
sudo iw dev wlan1 set type managed
shred -u /tmp/hs.pcapng handshake.json 2>/dev/null || rm -f /tmp/hs.pcapng handshake.json
```

Con un `recovered: true` contra tu propio handshake, RF06 queda demostrado en campo y la
prueba de diccionario (`tests/test_credential_test.py`, `tests/test_lab_handshake_extract.py`)
respalda la lógica. Si el adaptador no entra en modo monitor o no aparece el mensaje 2, anota
el punto exacto que bloqueó y qué adaptador se usó.
