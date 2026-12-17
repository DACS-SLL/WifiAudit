# EP4 · Captura de autenticación controlada

Fecha de comprobación: 24/11/2026. Responsable: Enyelbert Panta.
Revisor: Daniel Casas. Estado: **módulo y estados listos; captura física real `completed`
con `intercambioCompleto` el 11/12/2026 en equipo Linux con monitor mode** (ver la sección
«Captura física válida»). El bloqueo previo correspondía al equipo Windows/Intel.

No se incluyen capturas, claves, SSID, BSSID, rutas privadas ni identificadores de
permiso. El escenario declarado por el operador está limitado a radio y cliente propios
o expresamente autorizados para `controlledCapture`.

> **Procedimiento operativo del equipo de TI:** para montar el sistema por primera vez con datos
> reales (primera captura en Linux y su registro saneado en la app), sigue
> [`guia-captura-ti.md`](guia-captura-ti.md). Este documento es la evidencia/estado del módulo.

## Compatibilidad del equipo

| Elemento | Comprobación | Resultado |
| --- | --- | --- |
| Sistema y adaptador | Windows x64 25H2, Intel Wi-Fi 6E AX211 | Detectado en EP1 |
| Servicio WLAN | Servicio presente y en ejecución | Compatible para operación WiFi normal |
| Proveedor de captura | `dumpcap`/`tshark` | No instalados; proveedor real no disponible |
| Monitor mode | Documentación oficial de Intel | No compatible en adaptadores Intel actuales |
| Decisión real | Sonda `DumpcapEapolProvider` | `failed`, `captureToolUnavailable`, sin evidencia |
| Equipo Linux (11/12/2026) | Ubuntu 26.04.1 LTS, MediaTek MT7921 / `mt7921e` | Monitor mode disponible; captura física `completed` (ver sección siguiente) |

Referencia: [Intel Wireless Support for Packet Injection and Monitor Mode](https://www.intel.com/content/www/us/en/support/articles/000058933/wireless/intel-wireless-ac-products.html).
El proveedor implementado no inyecta paquetes ni fuerza desconexiones. Si existe un
equipo compatible, `dumpcap` limita la fuente a EAPOL mediante `ether proto 0x888e` y
`tshark` verifica localmente el BSSID del radio, la MAC privada del cliente y una secuencia
ordenada de mensajes 1–4 del four-way handshake. Los mensajes 1/2 deben compartir contador
de repetición y 3/4 el contador inmediatamente siguiente. Esas direcciones no forman parte del resultado público ni
del manifiesto; la autenticación debe iniciarse manualmente en el escenario propio.

La ausencia de la herramienta o de paquetes válidos no se representa como éxito. El
11/12/2026 se ejecutó una captura física real en equipo Linux con un proveedor compatible;
su evidencia saneada se registra en la sección siguiente. El bloqueo descrito arriba
corresponde al equipo Windows/Intel.

## Captura física válida — EP4 completado (11/12/2026)

Ejecución: Daniel Casas. Escenario propio y autorizado (`controlledCapture`). No se
incluyen SSID, BSSID, MAC, claves, rutas privadas ni identificadores de permiso.

| Elemento | Valor saneado |
| --- | --- |
| Sistema | Ubuntu 26.04.1 LTS (live USB no persistente) |
| Kernel | 7.0.0-30-generic |
| Adaptador y controlador | MediaTek MT7921 / Filogic 330 [14c3:7961] · driver `mt7921e` |
| Opción | A — monitor mode (`mon0`); la PC solo observa, cliente propio aparte |
| Banda / canal | 5 GHz / canal 36 |
| Commit | `849350a` (feat/danielPruebaCapturaEp4) |
| Comando | `python -m scripts.lab_capture_ep4 --interface mon0 --channel 36 --mode monitor --duration 90 --execute` |
| Estado | `completed` |
| diagnosis | `intercambioCompleto` |
| Diagnóstico saneado | capturedPackets 6240 · eapolFrames 4 · matchingFrames 4 · parsedFrames 4 · messageNumbers [1,2,3,4] · integrity `intercambioCompleto` |
| referenceId público | `3e7632f7-585a-445b-be89-a57bbd679b17` |

El monitor mode quedó operativo en Linux con el adaptador MediaTek MT7921 (`mt7921e`), a
diferencia del bloqueo documentado en Windows/Intel. La captura se inició manualmente
reconectando solo el cliente propio en 5 GHz; el proveedor no inyecta tramas ni fuerza
desconexiones. La evidencia y el manifiesto privados viven fuera de Git y vencen según la
política de retención; aquí solo consta el resultado saneado.

## Módulo entregado

Implementación: `motor_wifi/controlled_capture.py`.

- Valida `assetId`, `clientRef`, `sessionId`, duración y compatibilidad. Inmediatamente
  antes del proveedor consulta en la API local un `authorizationId` vigente con alcance
  `controlledCapture`, correspondiente al mismo `assetId`. Repite la consulta cada segundo
  durante la captura y justo antes de confirmar la referencia.
- Permite un solo trabajo activo por radio y no reintenta automáticamente.
- Aplica tiempo límite entre 1 y 600 segundos.
- Solo `completed` cuando existe un pcapng válido, ligado exactamente al radio, cliente
  y sesión privados, que contiene la secuencia EAPOL 1, 2, 3 y 4 de un único intercambio.
- Mensajes reunidos desde intercambios con contadores distintos se rechazan aunque el
  conjunto observado contenga los números 1–4.
- Un único paquete EAPOL, una identidad distinta o un intercambio incompleto termina
  en `failed`; la evidencia parcial se elimina.
- Una captura vacía, truncada o ausente termina en `failed` y se elimina inmediatamente.
- Cancelación durante ejecución o guardado pasa por `cancelRequested` y termina en
  `cancelled`; el commit de referencia es atómico y retira archivo y manifiesto.
- El resultado público no contiene cliente, sesión, ruta privada ni contenido capturado.

## Estados y resultados

| Caso | Estado esperado | Resultado automatizado |
| --- | --- | --- |
| Inicio autorizado y compatible | `pending → running` | Aprobado con proveedor sintético identificado |
| Evidencia no vacía y válida | `running → completed` | Aprobado; referencia pública saneada |
| Cancelación solicitada | `running → cancelRequested → cancelled` | Aprobado e idempotente |
| Cancelación durante guardado | `running → cancelRequested → cancelled` | Aprobado; sin referencia, archivo ni manifiesto |
| Proveedor falla | `running → failed` | Aprobado; parcial eliminado |
| Tiempo límite | `running → timedOut` | Aprobado; parcial eliminado |
| Evidencia vacía, de un paquete o identidad distinta | `running → failed` | Aprobado; nunca se marca `completed` |
| Permiso incorrecto o revocado | `pending → failed` | Aprobado contra el backend antes del proveedor |
| Permiso revocado durante captura | `running → cancelled` | Aprobado; `authorizationRevoked`, proveedor detenido y parcial eliminado |
| Equipo actual | `pending → failed` | `captureToolUnavailable`, sin evidencia |

Ejecutar:

```powershell
.\.venv\Scripts\python.exe -m pytest -q tests\test_controlled_capture.py
```

## Referencia privada

Al completar una captura válida, el almacén privado crea un manifiesto fuera de Git:

```json
{
  "referenceId": "<id-opaco>",
  "assetId": "<alias-del-radio>",
  "clientRef": "<alias-opaco-del-cliente>",
  "sessionId": "<sesion-controlada>",
  "artifactPath": "<ruta-privada>",
  "sha256": "<integridad>",
  "byteSize": 1234,
  "packetCount": 4,
  "authenticationCriterion": "eapolFourWayHandshake",
  "eapolMessageNumbers": [1, 2, 3, 4],
  "eapolReplaySequence": [
    {"message": 1, "replayCounter": 10},
    {"message": 2, "replayCounter": 10},
    {"message": 3, "replayCounter": 11},
    {"message": 4, "replayCounter": 11}
  ],
  "capturedAt": "<ISO-8601-UTC>",
  "expiresAt": "<ISO-8601-UTC>"
}
```

El resultado público solo entrega `referenceId`, hash, tamaño, cantidad y fechas. La
relación con radio, cliente, sesión y ruta permanece exclusivamente en el manifiesto
privado. Un `clientRef` es un alias local; no debe ser una MAC ni un dato personal.

## Retención propuesta y aplicada

- Evidencia válida y manifiesto privado: **24 horas por defecto**, configurable de
  1 a 168 horas, para permitir revisión del laboratorio.
- Evidencia vacía, fallida, cancelada o vencida: eliminación inmediata.
- El servicio ejecuta `purge_expired()` al iniciar, antes de cada trabajo y cada cinco
  minutos mientras permanezca activo. La prueba usa un reloj controlado y confirma que
  archivo y manifiesto vencidos desaparecen sin invocación manual.
- El backend aún no persiste trabajos. Para DC5 se propone conservar únicamente el
  resultado saneado durante 30 días; Daniel debe aprobar o modificar ese plazo.
- SQLite, WAL y respaldos privados requieren una política adicional de borrado seguro.

## Prueba de diccionario controlada (DC5)

Con un handshake propio ya capturado se puede ejecutar la prueba de diccionario (RF06) y
registrar su tiempo y resultado (RF08) en `/jobs`, sin exponer la contraseña. El ejecutor
`scripts/lab_credential_test.py` lee un **JSON local** del handshake y un diccionario
local, confirma el permiso `controlledCredentialTest` y registra un resultado saneado.

El JSON del handshake se mantiene solo en el equipo (nunca a Git ni al chat) y contiene,
en hexadecimal: `ssid`, `apMac`, `clientMac`, `anonce`, `snonce`, `eapolFrame` (la trama
EAPOL-Key, normalmente el mensaje 2, con el campo MIC a ceros), `mic` (16 bytes) y
`keyVersion` (1 o 2). Esos campos se obtienen del handshake capturado con `tshark -T json`
(`wlan.ra`/`wlan.ta`, `wlan_rsna_eapol.keydes.nonce`, `wlan_rsna_eapol.keydes.mic`,
`wlan_rsna_eapol.keydes.key_info`). El motor calcula PMK (PBKDF2) y el MIC de cada
candidato; solo informa si hubo recuperación y el `secretRef` (SHA-256), nunca la clave.

```powershell
.\.venv\Scripts\python.exe -m scripts.lab_credential_test --capture handshake.json --dictionary lista.txt
.\.venv\Scripts\python.exe -m scripts.lab_credential_test --capture handshake.json --dictionary lista.txt --execute
```

El resultado público del trabajo no incluye SSID, BSSID, MAC ni la contraseña recuperada.
Para la corrida de campo completa (capturar el handshake con un adaptador USB en modo
monitor, extraerlo y ejecutar la prueba) sigue la [guía RF06](rf06-laboratorio.md).

## Límites

Las pruebas de transiciones usan un proveedor sintético explícito y no acreditan captura
WiFi; esa acreditación la aporta la captura física del 11/12/2026 en Linux (ver arriba).
La compatibilidad quedó bloqueada en el equipo Windows/Intel, no en Linux con MediaTek
MT7921. No se implementan desautenticación, inyección, recuperación de claves ni
diccionarios en EP4; RF06 y RF08 siguen pendientes de DC5.
