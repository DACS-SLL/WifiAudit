# EP5 · Indicadores de AP sospechoso

Fecha: 24/11/2026. Implementación: `motor_wifi/suspicious_ap.py`.

El módulo compara metadatos con un inventario autorizado. Genera **indicios para revisión**,
no una afirmación de suplantación. El BSSID de entrada se transforma en `radioRef` mediante
hash con sal local; no se incluye en la salida pública.

## Integración con motor y aplicación

`evaluate_suspicious_scan()` recibe las observaciones internas `RawNetwork` producidas
por el parser de `netsh`, los radios privados autorizados y la última observación guardada
de cada `assetId`. Seguridad, cifrado, canales y señal de referencia proceden de ese
inventario persistido, no del escaneo que se está evaluando. La lectura del BSSID se usa
solo en memoria para comparar y generar un `radioRef` con `WIFIAUDIT_ALERT_SALT`; ni el
BSSID original ni la sal salen en la alerta.

En una ejecución real el recorrido es:

1. el motor valida todos los permisos `passiveDiscovery` y lee la línea base desde
   `GET /api/v1/networks/{assetId}`;
2. realiza el escaneo y evalúa todos los radios que anuncian cada SSID autorizado;
3. guarda primero la observación autorizada en `POST /api/v1/networks`;
4. entrega cada indicio `review` o `suspicious` a `POST /api/v1/alerts`;
5. el backend vuelve a validar el permiso, persiste únicamente el resultado saneado y
   lo expone por `GET /api/v1/alerts` para la aplicación.

La interfaz visual todavía debe consumir esa lectura en EP6. La ruta ya evita mostrar
datos anteriores si el envío falla y no recibe BSSID, SSID ajenos ni permiso en su
respuesta. Sin `WIFIAUDIT_ALERT_SALT` el motor no produce alertas para evitar un hash
inestable; una sal configurada debe tener al menos 16 caracteres y conservarse fuera de Git.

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

Para la validación de campo (escenario con AP sospechoso, cambio legítimo y falso
positivo) sigue la [guía de laboratorio EP5](ep5-laboratorio.md). EP5 usa un escaneo
normal con `netsh` en Windows y no requiere modo monitor.

## Caso positivo sintético

Línea base: SSID autorizado con WPA3/CCMP y canales 36/40. Observación: mismo alias
desde un radio desconocido, seguridad OPEN, cifrado ausente y canal 6.

Resultado esperado y obtenido: `suspicious`, con radio desconocido, degradación de
seguridad, cifrado distinto y canal inesperado. Esto exige comprobar inventario y
evidencia; **no demuestra por sí solo un evil twin**.

El caso también se ejecuta sin incluir el BSSID legítimo en el escaneo. La línea base
persistida permite obtener la misma alerta en vez de devolver una lista vacía.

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

## Comprobación visual EP5 — 26/11/2026

Tras el ajuste del filtro se regeneraron y revisaron las capturas de escritorio (1440 × 1000) y móvil (390 × 844), con datos y respuestas sintéticas. La etiqueta, el campo y el botón son legibles; el campo y el botón se organizan en una fila en escritorio y se apilan en móvil, sin desbordamiento horizontal. Las imágenes se encuentran en el manual.

Ejecuciones locales, no incluidas en el CI actual:

- `python prototipo/tests/alertas_browser.py`: aprobada; niveles, filtro, carga, lista vacía y error simulado en escritorio y móvil.
- `python prototipo/tests/alertas_integracion.py`: aprobada; navegador, proxy y backend temporal con niveles y filtro usando datos sintéticos.
- `node prototipo/tests/alertas-api.js`: aprobada; filtro y error de API.

Estas pruebas no acreditan captura física ni detección de campo.
