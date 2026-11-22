# EP3 · Protocolos y parámetros

Fecha: 16/11/2026. Evidencia reproducible y saneada; no es una captura de laboratorio real.

## Contrato producido por el motor

Cada observación representa un radio autorizado y entrega JSON en lowerCamelCase:

| Campo | Tipo/unidad | Significado |
| --- | --- | --- |
| `assetId` | texto opaco | Identidad estable asignada en la autorización; no es el SSID |
| `ssid` | texto | Nombre anunciado, solo para presentación y cotejo |
| `wifiStandard` | texto o `null` | Estándar de radio, por ejemplo `802.11ax` |
| `securityProtocol` | texto o `null` | Protección: `OPEN`, `WEP`, `WPA`, `WPA2`, `WPA3` o transición |
| `authentication` | texto o `null` | Método observado; no se infiere SAE si la fuente solo dice Personal |
| `cipher` | texto o `null` | Cifrado informado por la fuente, por ejemplo `CCMP` |
| `channel` | entero o `null` | Número de canal IEEE, sin unidad, rango 1–233 |
| `signalPercent` | entero o `null`, `%` | Calidad que informa `netsh`, rango 0–100 |
| `signalDbm` | número o `null`, dBm | Reservado para fuentes que midan dBm; `netsh` lo deja `null` |
| `observedAt` | fecha ISO 8601 UTC | Instante de la observación |
| `source` | `synthetic` o `detected` | Fixture con `--input` o escaneo real |
| `passiveAuthorizationId` | texto, solo `detected` | Permiso validado por la API antes de escanear y al guardar |
| `note` | texto | Vacío por defecto; campo del contrato 0.2 |

No se convierte porcentaje a dBm porque no existe una equivalencia universal y verificable.
Tampoco se incluye BSSID en la salida pública.
`createdAt` lo genera exclusivamente el backend al guardar la observación.

## Resultado esperado y obtenido

Fixture: `examples/netsh-redes-saneadas.txt`. Autorización:
`examples/autorizacion-saneada.json`.

| Comprobación | Esperado | Obtenido |
| --- | --- | --- |
| Identidad | `lab-ap-01-radio-5g` | Igual |
| Estándar WiFi | `802.11ax` | Igual |
| Seguridad | `WPA3` | Igual |
| Autenticación | `PERSONAL`, sin inventar SAE | Igual |
| Cifrado | `CCMP` | Igual |
| Canal | `36` | Igual |
| Señal | `74 %`; dBm desconocido | `signalPercent=74`, `signalDbm=null` |
| Red fuera de alcance | No debe aparecer | Filtrada antes de serializar |

Pruebas:

```powershell
python -m unittest discover -s tests -v
python -m motor_wifi --authorization examples/autorizacion-saneada.json --input examples/netsh-redes-saneadas.txt
```

Esta prueba sintética precedió la [validación en vivo saneada](../../output/pdf/validacion_ep1_ep3_saneada.pdf)
del 21/11/2026, integrada mediante el PR #4.
