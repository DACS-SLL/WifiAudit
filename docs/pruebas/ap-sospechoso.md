# EP5 · Indicadores de AP sospechoso

Fecha: 24/11/2026. Implementación: `motor_wifi/suspicious_ap.py`.

El módulo compara metadatos con un inventario autorizado. Genera **indicios para revisión**,
no una afirmación de suplantación. El BSSID de entrada se transforma en `radioRef` mediante
hash con sal local; no se incluye en la salida pública.

## Indicadores

| Indicador | Peso | Interpretación |
| --- | ---: | --- |
| `unknownRadioForAuthorizedSsid` | 40 | El SSID conocido aparece desde un radio no inventariado |
| `securityDowngrade` | 35 | La protección observada es inferior a la línea base |
| `securityMismatch` | 15 | La seguridad difiere sin poder ordenar el cambio |
| `cipherMismatch` | 20 | El cifrado difiere del autorizado |
| `unexpectedChannel` | 10 | El canal no figura en la línea base |
| `abruptSignalChange` | 10 | La señal cambia 35 puntos porcentuales o más |

Umbrales: `suspicious` desde 60, `review` desde 30 y `none` por debajo de 30.
Los pesos son una regla explicable del proyecto y deben versionarse si cambian.

## Caso positivo sintético

Línea base: SSID autorizado con WPA3/CCMP y canales 36/40. Observación: mismo alias
desde un radio desconocido, seguridad OPEN, cifrado ausente y canal 6.

Resultado esperado y obtenido: `suspicious`, con radio desconocido, degradación de
seguridad, cifrado distinto y canal inesperado. Esto exige comprobar inventario y
evidencia; **no demuestra por sí solo un evil twin**.

## Falso positivo sintético

Un nodo legítimo de malla anuncia el mismo SSID, WPA3/CCMP y canal permitido. Antes de
registrarlo produce `review` por radio desconocido. Después de añadirlo al inventario
autorizado produce `none`. El caso demuestra que mallas, extensores, reemplazos y roaming
pueden compartir SSID sin ser suplantación.

## Límites

- Un SSID compartido no prueba identidad ni intención.
- Canal y señal cambian por selección automática, posición, interferencia y adaptador.
- El inventario desactualizado produce falsos positivos.
- No se analizan firmas criptográficas, tramas, fabricante, ubicación ni comportamiento
  del cliente.
- Una alerta requiere revisión humana y evidencia adicional antes de atribuir un ataque.

Ejecutar:

```powershell
.\.venv\Scripts\python.exe -m pytest -q tests\test_suspicious_ap.py
```
