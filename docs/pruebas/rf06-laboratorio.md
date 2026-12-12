# RF06 · Prueba de diccionario de campo (recuperación controlada)

Guía para cerrar RF06: capturar un handshake WPA2 **propio** conservando el archivo,
extraerlo a `handshake.json` y ejecutar la prueba de diccionario, que registra en `/jobs`
solo **tiempo y resultado** (nunca la contraseña). Escenario propio y autorizado
(`controlledCredentialTest`). El motor, el extractor y `/jobs` ya existen y están probados.

Hay **dos formas de capturar**, las dos en Linux (Ubuntu):

- **Método B — sin adaptador especial (modo gestionado):** la propia laptop es el cliente y
  captura su **propio** handshake al reconectarse. No necesita modo monitor; funciona con la
  tarjeta integrada. Es el camino más fiable; empieza por aquí.
- **Método A — con el adaptador USB (modo monitor):** el USB observa y captura el handshake
  de **otro** equipo propio (tu teléfono). Requiere que el adaptador soporte modo monitor.

> En ambos se **conserva el pcapng** para derivar el PMK/MIC. El `handshake.json` resultante
> tiene SSID, direcciones y nonces reales: es local y privado, no va a Git ni a ningún chat.

## Reglas que no se rompen

- Solo tu router y tu cliente propios. La captura es pasiva; el handshake se provoca
  reconectando tu propio cliente. Nada de inyección ni desautenticación.
- No pegues SSID, BSSID, MAC, contraseña ni el `handshake.json` en el chat. De la prueba solo
  sale evidencia saneada: `recovered`, `elapsedMs`, intentos y `secretRef` (SHA-256).
- Borra el pcapng y el `handshake.json` al terminar.

---

## Método B — sin adaptador (la laptop como cliente, modo gestionado)

La tarjeta integrada queda en modo normal (gestionado); capturas tu propio intercambio EAPOL,
que en Linux llega como tramas Ethernet.

1. Conéctate a tu router con la tarjeta integrada (p. ej. `wlp2s0`) y confirma la interfaz con
   `iw dev`.
2. Inicia la captura filtrando solo EAPOL (válido en modo gestionado):

   ```bash
   sudo dumpcap -i wlp2s0 -f "ether proto 0x888e" -a duration:90 -w /tmp/hs.pcapng
   ```

3. Mientras corre, fuerza un nuevo handshake reconectando **esta** PC, en otra terminal:

   ```bash
   nmcli dev disconnect wlp2s0 && sleep 2 && nmcli dev connect wlp2s0
   ```

4. Confirma que capturaste el handshake:

   ```bash
   tshark -r /tmp/hs.pcapng -Y eapol -T fields -e wlan_rsna_eapol.keydes.msgnr | sort | uniq -c
   ```

   Deben verse al menos los mensajes **1 y 2**. Continúa en «Extraer y probar».

---

## Método A — con el adaptador USB en modo monitor

El TL-WN422G es **solo 2.4 GHz**: captura en el canal de 2.4 GHz de tu router (el escaneo de
EP5 mostró tu router también en **canal 1**) y asegúrate de que el teléfono esté conectado a
esa banda durante la captura.

1. **¿El adaptador sirve?** Conéctalo e identifícalo:

   ```bash
   lsusb                                   # v2 = Atheros AR9271 (0cf3:1006, driver ath9k_htc); v1 = ZyDAS, no sirve
   iw dev                                  # anota la interfaz nueva y su phy (phyN)
   iw phy phy1 info | sed -n '/Supported interface modes/,/Band/p'
   ```

   En «Supported interface modes» debe aparecer **`* monitor`**. Si no, usa el Método B.

2. Pon el adaptador en modo monitor en el canal 2.4 GHz del router (p. ej. 1):

   ```bash
   CANAL=1
   sudo ip link set wlan1 down
   sudo iw dev wlan1 set type monitor
   sudo ip link set wlan1 up
   sudo iw dev wlan1 set channel "$CANAL"
   iw dev wlan1 info
   ```

3. Captura (sin filtro BPF, porque en monitor las tramas son 802.11) y reconecta el teléfono a
   la banda de 2.4 GHz mientras corre:

   ```bash
   sudo dumpcap -i wlan1 -a duration:90 -w /tmp/hs.pcapng
   ```

4. Confirma el handshake igual que en el Método B (paso 4).

---

## Extraer y probar (común a ambos métodos)

5. Extrae el handshake a JSON (el extractor entiende capturas monitor y gestionadas):

   ```bash
   .venv/bin/python -m scripts.lab_handshake_extract --capture /tmp/hs.pcapng --ssid '<TU_SSID>' --out handshake.json
   ```

   El SSID lo escribes tú (queda solo en el archivo local). Si dice que no encontró el mensaje
   2, vuelve a capturar.

6. Ejecuta la prueba de diccionario con un diccionario local (UTF-8). Para **validar el
   pipeline**, incluye tu propia frase en la lista: `recovered: true` lo confirma de extremo a
   extremo.

   ```bash
   .venv/bin/python -m scripts.lab_credential_test --capture handshake.json --dictionary lista.txt            # comprobación previa
   .venv/bin/python -m scripts.lab_credential_test --capture handshake.json --dictionary lista.txt --execute   # ejecuta y registra
   ```

   El ejecutor levanta una API temporal en loopback, confirma el permiso
   `controlledCredentialTest`, corre la recuperación y registra en `/jobs` un resultado
   saneado. Te pedirá, solo en tu terminal: `assetId`, tu nombre, un `referenceId` de la
   captura y `AUTORIZO`. Imprime `recovered`, `attempts`, `entriesTested`, `elapsedMs` y
   `secretRef`; **nunca la contraseña**.

## Interpretar y registrar

| Resultado | Qué significa |
| --- | --- |
| `completed` · `recovered: true` + `secretRef` | La frase estaba en el diccionario; RF06 demostrado (reporta tiempo y resultado, RF08) |
| `completed` · `recovered: false` | Diccionario agotado sin coincidencia; el pipeline funcionó |
| `failed` / `timedOut` | Sin recuperación; revisa `errorCode` y el handshake |

Registra, **sin datos privados**: fecha, método (A/B), equipo y adaptador (chipset/driver),
canal, `status`, `recovered`, `attempts`, `entriesTested`, `elapsedMs`, `secretRef` y el
commit. Guarda la nota fuera de Git (p. ej. `D:\Ciber\revision-daniel`).

## Restaurar y limpiar

```bash
# Método A: devolver el adaptador a modo gestionado
sudo iw dev wlan1 set type managed
# Ambos: borrar los archivos locales con datos reales
shred -u /tmp/hs.pcapng handshake.json 2>/dev/null || rm -f /tmp/hs.pcapng handshake.json
```

Con un `recovered: true` contra tu propio handshake (por cualquiera de los dos métodos), RF06
queda demostrado en campo; las pruebas automatizadas (`tests/test_credential_test.py`,
`tests/test_lab_handshake_extract.py`) respaldan la lógica. Si el adaptador no entra en modo
monitor o no aparece el mensaje 2, anota el punto exacto y qué método/adaptador usaste.

## Evidencia de campo (12/12/2026)

Corrida real en Ubuntu sobre un handshake propio capturado (escenario autorizado,
`controlledCredentialTest`). Resultado saneado de `/jobs` (sin SSID, BSSID, MAC ni
contraseña; `secretRef`/`dictionaryRef` son hashes SHA-256):

| Campo | Valor |
| --- | --- |
| `status` | `completed` |
| `recovered` | `true` |
| `attempts` | 3 |
| `entriesTested` | 3 |
| `elapsedMs` | 6.386 |
| `captureReferenceId` | `3e7632f7` (captura EP4) |

La frase de prueba estaba en el diccionario, por lo que `recovered: true` demuestra RF06 de
extremo a extremo (captura → extracción → recuperación) y RF08 (reporte de tiempo y
resultado). La contraseña no se registró ni se imprimió.
