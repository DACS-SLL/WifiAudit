# Guía del equipo de TI · Primera captura controlada y montaje de la app con datos reales

Procedimiento operativo para que el **equipo de TI** ponga el sistema en marcha por primera vez
con **datos reales de laboratorio**: realizar la primera captura controlada del intercambio de
autenticación (RF05), ejecutar la prueba de diccionario (RF06/RF08) y dejar esos resultados
**saneados** visibles en la aplicación. No es la guía de demostración sintética
([`guia-demo-linux.md`](guia-demo-linux.md)); aquí la evidencia proviene de un radio y un cliente
**propios o expresamente autorizados**.

> ## ⚠️ Se tiene que usar Linux
>
> La captura del *four-way handshake* requiere **modo monitor**, que **no está disponible en
> Windows con adaptadores Intel** (p. ej. AX211). Toda esta guía se ejecuta en **Linux (Ubuntu)**
> sobre una tarjeta o adaptador que sí soporte modo monitor. El descubrimiento con `netsh` corre
> en Windows, pero la captura —y por tanto el montaje con datos reales— es **solo Linux**.
> Validado el 11/12/2026 en Ubuntu 26.04 con adaptador MediaTek MT7921 (`mt7921e`).

## Reglas que no se rompen

- **Solo radios y clientes propios o autorizados.** La captura es pasiva: el handshake se provoca
  reconectando tu propio cliente. Nada de inyección ni de desautenticación.
- **Nunca** subas a Git ni pegues en ningún chat: SSID, BSSID, MAC, contraseñas, la sal, el
  `pcapng` ni el `handshake.json`. De la evidencia solo sale lo **saneado**: alias, `referenceId`,
  `status`, `recovered`, `attempts`, `elapsedMs` y `secretRef` (SHA-256).
- La API local **no se publica en Internet**. Vive en `127.0.0.1`.
- Una evaluación o una captura `completed` **no certifican** que la red sea segura: son evidencia
  para revisión humana.

## 0. Requisitos

- **Ubuntu** (probado en 24.04 / 26.04), con uno de estos caminos de captura:
  - **Método A (modo monitor):** adaptador que soporte monitor mode (integrado MediaTek MT7921, o
    USB Atheros AR9271 `ath9k_htc`). Captura el handshake de **otro** equipo propio (tu teléfono).
  - **Método B (modo gestionado):** la propia laptop es el cliente y captura **su** handshake al
    reconectarse. No necesita modo monitor; es el camino más fiable. Empieza por aquí si dudas.
- Herramientas del sistema: `iw`, `dumpcap` y `tshark` (paquetes `iw` y `wireshark`/`tshark`).
- **Python 3.14** y el repositorio clonado. Crea el entorno una vez:

  ```bash
  python3 -m venv .venv
  .venv/bin/python -m pip install -r requirements-dev.txt -c constraints.txt
  ```

## 1. Montar la aplicación con base persistente

La app se «monta con datos» cuando el backend guarda en una base **persistente** (no temporal).
Fija `WIFIAUDIT_DB_PATH` a un archivo propio para que los datos sobrevivan entre reinicios.

En la **terminal 1**, arranca el backend con un token aleatorio y base persistente:

```bash
export WIFIAUDIT_API_TOKEN="$(.venv/bin/python -c 'import secrets; print(secrets.token_urlsafe(32))')"
export WIFIAUDIT_DB_PATH="$PWD/laboratorio.db"
.venv/bin/python -m uvicorn backend.app:create_app --factory --host 127.0.0.1 --port 8000
```

En la **terminal 2**, con el **mismo** token, levanta el proxy del frontend y abre la interfaz:

```bash
export WIFIAUDIT_API_TOKEN="<pega-el-mismo-token>"
.venv/bin/python -m scripts.serve_frontend
```

Abre `http://127.0.0.1:8765`. El proxy mantiene el token fuera del navegador. Deja estas dos
terminales abiertas: el backend es el que conserva los datos reales.

Guarda, para los pasos siguientes, la cabecera de autenticación en la terminal 2:

```bash
AUTH="Authorization: Bearer $WIFIAUDIT_API_TOKEN"
API="http://127.0.0.1:8000/api/v1"
```

## 2. Registrar el radio en el inventario

Registra una observación del radio propio para que aparezca en **Inventario** (el SSID queda solo
en la base local, nunca en Git). Sustituye los valores por los tuyos:

```bash
curl -s -X POST "$API/networks" -H "$AUTH" -H 'Content-Type: application/json' \
  -d '{"assetId":"radio-lab-01","ssid":"<TU_SSID>","wifiStandard":"802.11ax",
       "securityProtocol":"WPA2","cipher":"CCMP","authentication":"PSK",
       "channel":36,"signalPercent":70,"source":"manual","observedAt":"'"$(date -u +%Y-%m-%dT%H:%M:%SZ)"'"}'
```

En **Configuración → Actualizar datos** de la app verás el radio en Inventario. (El descubrimiento
automático con `nmcli` en Linux llega en una entrega posterior; en `main` el radio se registra así
o con `netsh` desde Windows.)

## 3. Primera captura controlada (RF05) — modo monitor

Pon el adaptador en modo monitor en el canal de **tu** router (Método A). Para 2.4 GHz usa el
canal 1; para 5 GHz, el 36 — ajusta a tu red:

```bash
CANAL=36
sudo ip link set wlan1 down
sudo iw dev wlan1 set type monitor
sudo ip link set wlan1 up
sudo iw dev wlan1 set channel "$CANAL"
iw dev wlan1 info                 # confirma "type monitor"
```

Comprueba primero que el equipo está listo (sin capturar aún):

```bash
.venv/bin/python -m scripts.lab_capture_ep4 --interface wlan1 --channel "$CANAL" --mode monitor
```

Ejecuta la captura real. El ejecutor levanta una **API temporal** en loopback (aparte de tu app),
registra la observación y el permiso `controlledCapture` de la sesión, corre el proveedor real y
**borra su base y la captura al salir**:

```bash
.venv/bin/python -m scripts.lab_capture_ep4 --interface wlan1 --channel "$CANAL" --mode monitor --duration 90 --execute
```

Te pedirá, **solo en tu terminal**: `assetId` (el mismo `radio-lab-01`), el SSID, tu nombre, el
BSSID del router, la MAC del teléfono y `AUTORIZO`. Cuando diga «Captura iniciada», **reconecta el
teléfono** a esa banda para provocar el handshake.

Resultado esperado: `status: completed` con `intercambioCompleto` y una **`referenceId` pública**.
Anótala: es el único dato de la captura que sale de la sesión. Un intercambio incompleto o una
captura vacía terminan en `failed` y la evidencia parcial se elimina sola.

> Si el adaptador no entra en modo monitor, usa el **Método B** de
> [`rf06-laboratorio.md`](rf06-laboratorio.md) (`--mode managed`, la laptop como cliente).

## 4. Prueba de diccionario (RF06/RF08)

Con el `pcapng` propio capturado, extrae el handshake y corre la prueba de diccionario. Incluye tu
propia frase en la lista para validar el flujo de extremo a extremo (`recovered: true`). El detalle
y la limpieza del adaptador están en [`rf06-laboratorio.md`](rf06-laboratorio.md):

```bash
.venv/bin/python -m scripts.lab_handshake_extract --capture /tmp/hs.pcapng --ssid '<TU_SSID>' --out handshake.json
.venv/bin/python -m scripts.lab_credential_test --capture handshake.json --dictionary lista.txt --execute
```

También usa una API temporal y te pedirá `assetId`, tu nombre, el `referenceId` del paso 3 y
`AUTORIZO`. Imprime el resultado **saneado** (`status`, `recovered`, `attempts`, `entriesTested`,
`elapsedMs`, `secretRef`, `captureReferenceId`); **nunca la contraseña**. Copia ese JSON: es la
«data» real con la que montarás la app.

## 5. Montar la app con esa data (persistir el resultado saneado)

Los ejecutores de los pasos 3 y 4 son **efímeros** por privacidad: no escriben en tu backend
persistente. Para que la app muestre la corrida real en **Prueba controlada**, registra en el
backend del paso 1 **solo los valores saneados** (nunca la clave, el `pcapng` ni el `handshake`).

Registra un permiso `controlledCredentialTest` y un diccionario de referencia, y publica el
resultado en `/jobs` usando los valores que imprimió el paso 4:

```bash
# 5.1 Permiso del alcance sensible (si configuraste la credencial del jefe, añade la cabecera
#     X-WiFiAudit-Chief-Token con ella).
PERM=$(curl -s -X POST "$API/authorizations" -H "$AUTH" -H 'Content-Type: application/json' \
  -d '{"assetId":"radio-lab-01","actorName":"Equipo de TI","confirmed":true,
       "scope":"controlledCredentialTest","validForMinutes":60,
       "reason":"Prueba controlada de credenciales sobre captura propia."}' | python3 -c 'import sys,json;print(json.load(sys.stdin)["id"])')

# 5.2 Diccionario de referencia (su contenido no se vuelve a mostrar).
DICT=$(curl -s -X POST "$API/dictionaries?name=corpus-laboratorio" -H "$AUTH" \
  -H 'Content-Type: text/plain; charset=utf-8' --data-binary @lista.txt | python3 -c 'import sys,json;print(json.load(sys.stdin)["id"])')

# 5.3 Resultado saneado del paso 4 (sustituye por tus valores y la referenceId del paso 3).
curl -s -X POST "$API/jobs" -H "$AUTH" -H 'Content-Type: application/json' \
  -d '{"assetId":"radio-lab-01","authorizationId":"'"$PERM"'","dictionaryId":"'"$DICT"'",
       "captureReferenceId":"<referenceId-del-paso-3>","operation":"controlledCredentialTest",
       "result":{"status":"completed","recovered":false,"attempts":3,"entriesTested":3,
                 "elapsedMs":1875.0,"secretRef":null,"errorCode":null}}'
```

Abre `http://127.0.0.1:8765`, pulsa **Configuración → Actualizar datos** y verás:

- **Inventario:** el radio del paso 2.
- **Prueba controlada:** la corrida real con su tiempo y resultado (RF08), ligada a la captura.
- **Diccionarios:** la lista de referencia registrada.

La app queda montada con datos reales y saneados; la clave, el handshake y la captura nunca
entraron en el backend ni en Git.

## 6. Limpiar y cerrar

```bash
# Devolver el adaptador a modo gestionado
sudo iw dev wlan1 set type managed
# Borrar de forma segura los archivos locales con datos reales
shred -u /tmp/hs.pcapng handshake.json 2>/dev/null || rm -f /tmp/hs.pcapng handshake.json
```

La evidencia privada de captura y su manifiesto viven fuera de Git y vencen por la política de
retención (24 h por defecto). Conserva, fuera de Git, solo una nota saneada con fecha, método
(A/B), equipo y chipset, canal, `status`, `recovered`, `elapsedMs`, `secretRef` y el `referenceId`.

## Resumen del recorrido

| Paso | Qué hace | Dónde queda |
| --- | --- | --- |
| 1 | Backend persistente + interfaz | `laboratorio.db` local |
| 2 | Observación del radio propio | Inventario de la app |
| 3 | Captura controlada RF05 (Linux, monitor) | `referenceId` saneado |
| 4 | Prueba de diccionario RF06/RF08 | Resultado saneado en terminal |
| 5 | Persistir lo saneado en la app | Prueba controlada de la app |
| 6 | Restaurar y borrar datos reales | — |
