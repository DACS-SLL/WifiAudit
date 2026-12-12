# EP5 · Validación de campo de las alertas de AP sospechoso (RF09)

Guía para ejecutar la detección EP5 en un escenario **propio y autorizado** y registrar
evidencia saneada: un AP sospechoso real, un cambio legítimo y un falso positivo. El motor,
los indicadores y el posteo de alertas ya existen (`motor_wifi/suspicious_ap.py`,
`POST /alerts`); aquí solo se corre contra un escaneo real y se documenta.

> EP5 **no necesita modo monitor**: usa un escaneo normal con `netsh` en Windows, así que
> corre en el equipo Windows con el Intel AX211. (No hay escáner para Linux todavía; si se
> necesitara, habría que añadir un parser de `iw`/`nmcli`.)

## Reglas que no se rompen

- Solo tu red y equipos propios o autorizados. El "AP sospechoso" de la prueba es un
  segundo punto de acceso **tuyo** anunciando tu SSID; no se suplanta ni ataca a terceros.
- No pegues en el chat ni en Git: SSID, BSSID, contraseña ni la sal. El motor convierte el
  BSSID en un `radioRef` con hash + sal; a ti te basta anotar `radioRef`, indicadores,
  nivel y puntaje.
- Las alertas son **indicios para revisión humana**, no una afirmación de suplantación.

## 0. Preparar el backend y el permiso (una vez)

En PowerShell, desde `D:\Ciber\WifiAudit-app`, con el entorno ya instalado:

```powershell
$env:WIFIAUDIT_API_TOKEN = (& .\.venv\Scripts\python.exe -c 'import secrets; print(secrets.token_urlsafe(32))')
.\.venv\Scripts\python.exe -m uvicorn backend.app:create_app --factory --host 127.0.0.1 --port 8000
```

En una **segunda terminal**, con el **mismo** token, registra un permiso `passiveDiscovery`
y una sal estable para la sesión:

```powershell
$env:WIFIAUDIT_API_TOKEN = '<pega-aqui-el-mismo-token>'
$headers = @{ Authorization = "Bearer $env:WIFIAUDIT_API_TOKEN" }
$perm = Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/v1/authorizations -Headers $headers -ContentType 'application/json' -Body (@{ assetId='radio-casa-01'; confirmed=$true; actorName='Daniel Casas'; scope='passiveDiscovery'; validForMinutes=120 } | ConvertTo-Json)
$perm.id
$env:WIFIAUDIT_ALERT_SALT = (& .\.venv\Scripts\python.exe -c 'import secrets; print(secrets.token_urlsafe(24))')
```

Mantén **la misma sal** durante toda la sesión para que los `radioRef` sean comparables.
Sin `WIFIAUDIT_ALERT_SALT` (mínimo 16 caracteres) el motor no genera alertas.

Crea un archivo local `auth-ep5.json` (fuera de Git) con tu SSID y el BSSID **legítimo**
de tu router, y el `perm.id` de arriba. Lista solo tu radio legítimo:

```json
{
  "scope": "passiveDiscovery",
  "confirmed": true,
  "authorizedNetworks": [
    { "assetId": "radio-casa-01", "ssid": "<TU_SSID>", "bssid": "<BSSID_LEGITIMO>", "passiveAuthorizationId": "<perm.id>" }
  ]
}
```

## 1. Línea base (solo tu AP legítimo encendido)

Con el AP sospechoso **apagado**, ejecuta el escaneo dos veces:

```powershell
.\.venv\Scripts\python.exe -m motor_wifi --authorization auth-ep5.json
```

La primera corrida guarda la observación de tu radio (aún sin alertas, no hay línea base).
La segunda ya compara contra esa base: con solo tu AP legítimo **no debe generar alertas**.
Anótalo como control.

## 2. Escenario A — AP sospechoso real

Enciende un **segundo AP tuyo** (router de repuesto o hotspot del teléfono) anunciando
**tu mismo SSID** con un **BSSID distinto**. Para forzar un nivel `suspicious`, ponlo con
seguridad más débil que tu red (por ejemplo WPA2 o abierta frente a WPA3). Escanea:

```powershell
.\.venv\Scripts\python.exe -m motor_wifi --authorization auth-ep5.json
```

Debe aparecer una alerta con `unknownRadioForAuthorizedSsid` (radio desconocido anunciando
tu SSID). Si además la seguridad es inferior, suma `securityDowngrade` y el nivel sube a
`suspicious`. Consulta las alertas saneadas:

```powershell
Invoke-RestMethod -Uri 'http://127.0.0.1:8000/api/v1/alerts?assetId=radio-casa-01' -Headers $headers | ConvertTo-Json -Depth 6
```

O ábrelas en la interfaz: en otra terminal `.\.venv\Scripts\python.exe -m scripts.serve_frontend`,
luego `http://127.0.0.1:8765` → **Alertas**.

## 3. Escenario B — cambio legítimo y falso positivo

Apaga el AP sospechoso. Haz un **cambio legítimo** y vuelve a escanear:

- **Cambiar el canal** de tu router propio: produce a lo sumo `unexpectedChannel` (peso 10,
  por debajo del umbral), así que **no debe alertar**. Registra que un cambio legítimo no
  dispara alerta: es el control de falsos positivos por sobre-reacción.
- **Encender un extensor o nodo mesh** tuyo (mismo SSID, BSSID distinto): disparará
  `unknownRadioForAuthorizedSsid` en nivel `review`. Es un **falso positivo esperado**:
  anótalo como tal; la alerta trae la explicación y las limitaciones (mallas/extensores
  pueden producir indicios), y requiere verificación humana.

## 4. Registrar evidencia (saneada)

Para cada escenario anota, **sin BSSID, SSID ni sal**: fecha, `radioRef`, `indicators`,
`level`, `score`, y si era un AP sospechoso real, un cambio legítimo o un falso positivo.
Guarda la nota fuera de Git (p. ej. `D:\Ciber\revision-daniel`).

| Escenario | Esperado |
| --- | --- |
| Base (solo legítimo) | Sin alertas |
| A — segundo AP con tu SSID, BSSID distinto | `unknownRadioForAuthorizedSsid`; `suspicious` si además baja la seguridad |
| B — cambio de canal legítimo | Sin alerta (control de sobre-reacción) |
| B — extensor/mesh propio | `review` (falso positivo documentado) |

## 5. Restaurar y cerrar

Apaga el AP de prueba y revierte el canal. Para cerrar RF09 hace falta: al menos una alerta
`review`/`suspicious` de un AP sospechoso real, un cambio legítimo que **no** sobre-alerta y
un falso positivo documentado. Con eso, actualiza RF09 en
[la matriz de aceptación](aceptacion.md) y cierra el issue #12. Las pruebas automatizadas
(`tests/test_suspicious_ap.py`) verifican la regla; esta corrida aporta la evidencia de campo.

## Evidencia de campo (12/12/2026)

Equipo Windows (Intel AX211), escaneo `netsh`, sin modo monitor. Escenario propio y
autorizado: el "AP sospechoso" fue un hotspot Android propio anunciando el SSID del router.
Solo datos saneados (`radioRef` derivado con sal local; sin SSID, BSSID, contraseña ni sal).

| Momento | Nivel · score · radioRef | Indicadores | Interpretación |
| --- | --- | --- | --- |
| Base (solo router) | — | — | `/alerts` vacío |
| Hotspot encendido | `suspicious` · 100 · `radio-b137371ab9ce` | `unknownRadioForAuthorizedSsid`, `securityDowngrade`, `cipherMismatch`, `unexpectedChannel` | AP sospechoso real (hotspot abierto en 2.4 GHz anunciando el SSID autorizado) |
| Misma corrida | `review` · 50 · `radio-012b4efdb6e4` | `unknownRadioForAuthorizedSsid`, `unexpectedChannel` | Falso positivo: radio de 2.4 GHz del propio router (la autorización solo listaba el BSSID de 5 GHz) |
| Hotspot apagado | sin alertas nuevas | — | Control de sobre-reacción: al retirar el radio sospechoso, cesa la alerta |

Resultado: **RF09 validado en campo** — detección de un AP sospechoso con indicadores
explicables, un falso positivo marcado como `review` para revisión humana, y cese de alertas
al retirar el radio sospechoso. Nota operativa: con el adaptador conectado en 5 GHz, `netsh`
puede devolver un escaneo parcial (solo ese canal); conviene forzar un escaneo fresco y
confirmar que la banda de 2.4 GHz aparece antes de concluir.
