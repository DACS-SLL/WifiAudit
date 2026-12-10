# Validación RF01–RF03 y EP5/RF09 (Issue #12)

- **Fecha de ejecución:** 2026-12-10
- **Commit base validado:** `3e02953` (`origin/main`)
- **Responsable:** Enyelbert Panta
- **Revisor:** Daniel Casas
- **Entorno:** Windows (`Intel(R) Wi-Fi 6E AX211 160MHz`, interfaz `Wi-Fi`), backend FastAPI local temporal en `127.0.0.1:8000` (SQLite temporal fuera del repositorio).
- **Privacidad:** No se incluyen SSID reales, BSSID reales, tokens, sales (`WIFIAUDIT_ALERT_SALT`) ni identificadores de permiso.

## 1. Validación RF01–RF03 con detección real de red propia (`netsh`)

Se registró un permiso temporal `passiveDiscovery` en `POST /api/v1/authorizations` para el alias autorizado `lab-radio-ep-02` y se ejecutó `python -m motor_wifi --authorization <archivo-privado>` sin `--input`.

### Datos medidos y observados

| Campo | Valor observado (CLI y `GET /api/v1/networks/lab-radio-ep-02`) |
| --- | --- |
| `assetId` | `lab-radio-ep-02` |
| `ssid` | `<SSID_PROPIO_SANEADO>` |
| `source` | `detected` |
| `wifiStandard` | `802.11ac` |
| `securityProtocol` | `WPA3` |
| `authentication` | `PERSONAL` |
| `cipher` | `CCMP` |
| `channel` | `36` (banda `5 GHz`) |
| `signalPercent` | `90` |
| `signalDbm` | `null` |
| `observedAt` / `createdAt` | Presentes en UTC (`2026-12-10T14:29:49Z`), `createdAt` asignado por el servidor |

### Comprobaciones RF01–RF03 y controles

- **RF01 (Detectar y listar redes propias):** La CLI salió con código `0` y devolvió únicamente el radio autorizado `lab-radio-ep-02`, excluyendo cualquier otra red del entorno. Tras revocar el permiso (`POST /api/v1/authorizations/{id}/revoke`), la CLI salió con código `2` antes de invocar `netsh`.
- **RF02 (Identificar protocolo de seguridad):** El motor clasificó correctamente `WPA3` / `PERSONAL` / `CCMP` coincidiendo con `netsh wlan show networks mode=bssid`. El comportamiento ante protocolos desconocidos o `OPEN` permanece cubierto por las pruebas unitarias de `tests/test_rules.py` y `tests/test_discovery.py`.
- **RF03 (Mostrar identificador, canal, señal y cifrado):** El registro persistido en `GET /api/v1/networks/lab-radio-ep-02` coincidió campo a campo con la medición real (`channel: 36`, `signalPercent: 90`, `signalDbm: null`, `cipher: "CCMP"`).
- **Privacidad:** Ni la salida de la CLI ni la respuesta de la API incluyeron el BSSID real, la sal ni `passiveAuthorizationId`.

## 2. Validación EP5 / RF09 (Línea base, caso legítimo y cambio controlado)

1. **Línea base real:** La primera lectura real de `lab-radio-ep-02` (`WPA3`, `CCMP`, canal `36`, señal `90 %`) quedó persistida como línea base. `GET /api/v1/alerts` devolvió `0` alertas.
2. **Caso legítimo en vivo:** Se ejecutó una segunda detección real con `python -m motor_wifi` sobre la misma red sin cambios de configuración (`WPA3`, `CCMP`, canal `36`, señal `90 %`). `GET /api/v1/alerts` se mantuvo en `0` alertas.
3. **Caso legítimo de malla/extensor (simulación controlada sobre línea base real):** Se evaluó con `evaluate_suspicious_scan` un segundo radio con el mismo SSID, `WPA3`/`CCMP`, canal `36` y señal `85 %`:
   - Antes de incorporarlo a la lista autorizada: generó alerta `review` (`score: 40`, indicador `unknownRadioForAuthorizedSsid`, `radioRef` con hash opaco).
   - Después de incorporarlo a la lista autorizada: devolvió `[]` (sin alerta).
4. **Cambio controlado sospechoso (simulación controlada sobre línea base real):** Contra la línea base real persistida en `GET /api/v1/networks/lab-radio-ep-02`, se evaluó una observación controlada con mismo SSID, BSSID distinto (`02:aa:bb:cc:dd:ee`), seguridad degradada (`OPEN` / `Ninguna`) y canal `6` (`92 %`), enviándola a `POST /api/v1/alerts`:
   - **Resultado:** Alerta persistida y recuperada en `GET /api/v1/alerts` con `level: "suspicious"`, `score: 100`, `radioRef: "radio-bb776efda2c9"` e indicadores `["unknownRadioForAuthorizedSsid", "securityDowngrade", "cipherMismatch", "unexpectedChannel"]`, junto con sus 4 limitaciones explícitas.
   - **Privacidad:** Ni el BSSID de prueba ni `WIFIAUDIT_ALERT_SALT` aparecieron en la alerta persistida.

## 3. Limitaciones y pruebas dependientes de EP4

- **Protocolo desconocido en campo:** No se dispuso de una red propia sin cifrado o con protocolo desconocido en el entorno de prueba; ese caso sigue validado de forma sintética en `tests/test_rules.py`.
- **Cambio controlado en EP5:** Para no alterar la configuración del router de producción ni emitir tramas externas, la línea base y el caso legítimo repetido se midieron en vivo con `netsh`, mientras que el cambio controlado degradado y el segundo radio de malla se evaluaron con `evaluate_suspicious_scan` sobre la línea base real persistida en el backend.
- **Dependencias de EP4 (Daniel) y DC5:** `RF05` (captura física controlada EP4), `RF06` y `RF08` (dependientes de EP4 y DC5/`/jobs`) permanecen **Pendiente** y fuera del alcance de este PR.

## 4. Resumen de verificación (Issue #12)

| Caso / Requisito | Tipo de ejecución | Resultado | Estado |
| --- | --- | --- | --- |
| RF01 · Detección de red propia | Real (`netsh` + API local) | Solo `lab-radio-ep-02`, `source=detected` | Aprobado (CLI/API) |
| RF02 · Protocolo de seguridad | Real (`WPA3`/`CCMP`) + unitarias (`OPEN`/desconocido) | Clasificación fiel sin inferir SAE/dBm | Aprobado con alcance documentado |
| RF03 · Canal, señal y cifrado | Real (`netsh` + `GET /networks/{assetId}`) | `channel=36`, `signalPercent=90`, `signalDbm=null`, `cipher=CCMP` | Aprobado (CLI/API) |
| EP5/RF09 · Línea base y caso legítimo | Real (`netsh` repetido contra API local) | `0` alertas generadas | Aprobado |
| EP5/RF09 · Malla / segundo radio autorizado | Simulación controlada sobre línea base real + prueba integrada | `review` antes de autorizar; `0` alertas tras autorizar | Aprobado |
| EP5/RF09 · Cambio controlado sospechoso | Simulación controlada sobre línea base real (`POST /api/v1/alerts`) | `suspicious` (`score=100`), sin BSSID ni sal expuestos | Aprobado |
| Revocación de permiso `passiveDiscovery` | Real (`POST /authorizations/{id}/revoke` + CLI) | Salida código `2` antes de `netsh` | Aprobado |
| RF05 · Captura física controlada (EP4) | Asignada a Daniel | Sin ejecución física en este PR | Pendiente |
| RF06 / RF08 · Diccionarios DC5 y `/jobs` | Dependiente de EP4 y DC5 | Fuera del alcance de este PR | Pendiente |

Pruebas automatizadas ejecutadas sobre el código:

```powershell
.\.venv\Scripts\python.exe -m pytest -q tests/test_discovery.py tests/test_motor_integration.py tests/test_suspicious_ap.py tests/test_rules.py tests/test_contract.py
```
