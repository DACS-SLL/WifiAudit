# EP4 · Captura de autenticación controlada

Fecha de comprobación: 24/11/2026. Responsable: Enyelbert Panta.
Revisor: Daniel Casas. Estado: **módulo y estados listos; captura física bloqueada
por incompatibilidad del equipo actual**.

No se incluyen capturas, claves, SSID, BSSID, rutas privadas ni identificadores de
permiso. El escenario declarado por el operador está limitado a radio y cliente propios
o expresamente autorizados para `controlledCapture`.

## Compatibilidad del equipo

| Elemento | Comprobación | Resultado |
| --- | --- | --- |
| Sistema y adaptador | Windows x64 25H2, Intel Wi-Fi 6E AX211 | Detectado en EP1 |
| Servicio WLAN | Servicio presente y en ejecución | Compatible para operación WiFi normal |
| Proveedor de captura | `dumpcap`/`tshark` | No instalados; proveedor real no disponible |
| Monitor mode | Documentación oficial de Intel | No compatible en adaptadores Intel actuales |
| Decisión real | Sonda `DumpcapEapolProvider` | `failed`, `captureToolUnavailable`, sin evidencia |

Referencia: [Intel Wireless Support for Packet Injection and Monitor Mode](https://www.intel.com/content/www/us/en/support/articles/000058933/wireless/intel-wireless-ac-products.html).
El proveedor implementado no inyecta paquetes ni fuerza desconexiones. Si existe un
equipo compatible, limita la fuente a EAPOL del cliente local mediante el filtro
`ether proto 0x888e`; la autenticación debe iniciarse manualmente en el escenario propio.

La ausencia de la herramienta o de paquetes válidos no se representa como éxito. En
este equipo no se ejecutó una captura física y EP4 no debe presentarse como evidencia
real completada hasta disponer de un proveedor aprobado y compatible.

## Módulo entregado

Implementación: `motor_wifi/controlled_capture.py`.

- Valida `assetId`, `clientRef`, `sessionId`, permiso, duración y compatibilidad antes
  de iniciar el proveedor.
- Permite un solo trabajo activo por radio y no reintenta automáticamente.
- Aplica tiempo límite entre 1 y 600 segundos.
- Solo `completed` cuando existe un pcapng válido con al menos un bloque de paquete y
  el proveedor declara intercambio de autenticación.
- Una captura vacía, truncada o ausente termina en `failed` y se elimina inmediatamente.
- Cancelación durante ejecución pasa por `cancelRequested` y termina en `cancelled`.
- El resultado público no contiene cliente, sesión, ruta privada ni contenido capturado.

## Estados y resultados

| Caso | Estado esperado | Resultado automatizado |
| --- | --- | --- |
| Inicio autorizado y compatible | `pending → running` | Aprobado con proveedor sintético identificado |
| Evidencia no vacía y válida | `running → completed` | Aprobado; referencia pública saneada |
| Cancelación solicitada | `running → cancelRequested → cancelled` | Aprobado e idempotente |
| Proveedor falla | `running → failed` | Aprobado; parcial eliminado |
| Tiempo límite | `running → timedOut` | Aprobado; parcial eliminado |
| Evidencia vacía | `running → failed` | Aprobado; nunca se marca `completed` |
| Permiso incorrecto | `pending → failed` | Aprobado antes del proveedor |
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
- `purge_expired()` elimina archivo y manifiesto al vencer el plazo.
- El backend aún no persiste trabajos. Para DC5 se propone conservar únicamente el
  resultado saneado durante 30 días; Daniel debe aprobar o modificar ese plazo.
- SQLite, WAL y respaldos privados requieren una política adicional de borrado seguro.

## Límites

Las pruebas de transiciones usan un proveedor sintético explícito y no acreditan captura
WiFi. La compatibilidad real queda bloqueada en este equipo. No se implementan
desautenticación, inyección, recuperación de claves ni diccionarios en EP4.
