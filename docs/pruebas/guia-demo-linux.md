# Guía de demostración en Linux

Montaje de la demo en **una sola laptop Linux**: servidor + interfaz + motor. Con el escáner `nmcli` el descubrimiento (RF01–RF03) corre en vivo en Linux, y la captura (RF05) y la recuperación (RF06) se hacen en ese mismo equipo con un adaptador compatible. Uso exclusivo en redes **propias y autorizadas** del laboratorio.

> **La demo se hace desde la rama `feat/uiMarcaVerdeYLimpieza`.** El rediseño aún no está fusionado a `main`, así que todo esto se ejecuta directamente desde esa rama (el paso 2 incluye el `git switch`); no hace falta esperar la fusión del PR #25.

## 1. Requisitos

- Linux con **NetworkManager** (`nmcli`) y un adaptador WiFi.
- **Python 3.14** y `git`.
- Para RF05/RF06: un adaptador que soporte **modo monitor** (validado con MediaTek MT7921) y un **AP y cliente propios**.

## 2. Preparar el repositorio

```bash
git clone https://github.com/DACS-SLL/WifiAudit.git
cd WifiAudit
git switch feat/uiMarcaVerdeYLimpieza   # rama de la demo, mientras no se fusione a main
python -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt -c constraints.txt
```

Comprueba que todo arranca sin hardware:

```bash
.venv/bin/python -m pytest -q
.venv/bin/python -m scripts.demo_avance --check
```

## 3. Demo guiada (datos sintéticos)

Cubre el comportamiento de RF01–RF04 y RF07–RF15 en el navegador, sin tocar el WiFi:

```bash
.venv/bin/python -m scripts.demo_avance
```

Abre `http://127.0.0.1:8765` y recorre los módulos. La etiqueta indica **API LOCAL** y que los datos son sintéticos (no son mediciones reales).

## 4. Descubrimiento real RF01–RF03 (nmcli)

Tres terminales en la misma laptop. El servidor se monta en `localhost`.

Terminal 1 — API local (genera y fija un token aleatorio):

```bash
export WIFIAUDIT_API_TOKEN=$(.venv/bin/python -c 'import secrets; print(secrets.token_urlsafe(32))'); .venv/bin/python -m uvicorn backend.app:create_app --factory --host 127.0.0.1 --port 8000
```

Terminal 2 — interfaz (el **mismo** token; el navegador no lo recibe):

```bash
export WIFIAUDIT_API_TOKEN="<el mismo token de la terminal 1>"; .venv/bin/python -m scripts.serve_frontend
```

Terminal 3 — motor (detecta Linux y escanea con `nmcli`; para forzarlo, `--scanner nmcli`):

```bash
export WIFIAUDIT_API_TOKEN="<el mismo token>"; .venv/bin/python -m motor_wifi --authorization permiso.json
```

`permiso.json` es una autorización local de alcance `passiveDiscovery` con los radios propios (SSID + BSSID). Formato y ejemplo en [ep1-ep3-en-vivo.md](ep1-ep3-en-vivo.md) y `examples/autorizacion-saneada.json`. Los radios autorizados aparecen en el **Inventario** de la interfaz (`http://127.0.0.1:8765`).

> `nmcli` entrega protocolo y autenticación, pero no siempre el cifrado exacto (CCMP/GCMP); cuando falta, la evaluación lo clasifica como «sin datos suficientes» (reglas U0x). El cifrado fino requeriría `iw scan` con privilegios.

## 5. Captura RF05 y recuperación RF06

Con el adaptador en modo monitor y un escenario **propio y autorizado**:

```bash
.venv/bin/python -m scripts.lab_capture_ep4 --help
.venv/bin/python -m scripts.lab_handshake_extract --help
.venv/bin/python -m scripts.lab_credential_test --help
```

El recorrido completo (captura → extracción del handshake → prueba de diccionario que registra en `/jobs`) está en [captura.md](captura.md) y [rf06-laboratorio.md](rf06-laboratorio.md). El resultado aparece en **Prueba controlada** de la interfaz. Si no hay hardware en la sala, se presenta la evidencia ya registrada (saneada) en esos documentos.

## 6. Cierre

Detén cada proceso con `Ctrl+C`. La base temporal de `demo_avance` se borra al cerrar; la base real queda en `data/wifiaudit.db` (excluida de Git). No publiques esta API en Internet ni subas tokens, capturas o SSID/BSSID reales al repositorio.
