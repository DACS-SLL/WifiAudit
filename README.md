# WiFiAudit

Avance de una aplicación local para registrar, evaluar y consultar redes WiFi de un laboratorio propio y autorizado. El repositorio contiene código, pruebas y evidencia técnica saneada. Los documentos de planificación del equipo se mantienen en [base_trabajo_ciber](https://github.com/DACS-SLL/base_trabajo_ciber).

## Estado del avance

| Componente | Estado comprobable |
| --- | --- |
| API y SQLite | Inventario, observaciones, permisos por `assetId`, evaluación de metadatos, historial, alertas y metadatos de diccionarios. |
| Interfaz local | Inventario, autorización de evaluación con motivo y registro de permisos, evaluación, resultados, historial, diccionarios, prueba controlada y alertas. Configuración reúne el editor de reglas de TI, la credencial del auditor jefe, la base de las alertas y un único botón de actualización. Informes por auditoría (registro TXT y ejecutivo) e informe ejecutivo consolidado del laboratorio. Marca verde unificada; puede usarse con API local o datos simulados identificados. |
| Motor EP1–EP3 | Descubrimiento en Windows con `netsh` o en Linux con `nmcli` (opción `--scanner`, autodetección por sistema), filtro de radios autorizados, consulta previa de permiso y envío de observaciones al backend. Hay evidencia de laboratorio saneada. |
| EP4 | Ejecutor local y validaciones automatizadas integrados; **captura física real `completed`** el 11/12/2026 en Linux con MediaTek MT7921 (ver [captura.md](docs/pruebas/captura.md)). |
| EP5/RF09 | Indicadores de AP sospechoso y alertas explicables, con validación de campo saneada del 12/12/2026 (sospechoso, falso positivo y cese al retirar el rogue; ver [ep5-laboratorio.md](docs/pruebas/ep5-laboratorio.md#evidencia-de-campo-12122026)). La interfaz ancla cada indicio al estándar que define el personal de TI. |
| DC5 y `/jobs` | Contrato, endpoint `/jobs`, motor de diccionario WPA2-PSK (`motor_wifi.credential_test`) y ejecutor local, con pruebas. Registra tiempo y resultado saneados (RF06/RF08); la corrida de campo contra un handshake real queda pendiente. |

Las pruebas con datos sintéticos verifican el software, pero no acreditan captura física, recuperación de credenciales ni los 15 requisitos funcionales. La [matriz de aceptación](docs/pruebas/aceptacion.md) registra la evidencia y los pendientes. No se debe publicar esta API local en Internet.

## Probar el avance en Windows

Usa Python 3.14 desde PowerShell en la raíz del repositorio:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt -c constraints.txt
.\.venv\Scripts\python.exe -m pytest -q
node prototipo/tests/funcional-basico.js
node prototipo/tests/contrato-api.js
node prototipo/tests/interfaz-local.js
node prototipo/tests/alertas-api.js
.\.venv\Scripts\python.exe -m scripts.demo_avance --check
```

Para abrir la demostración local con datos sintéticos y backend temporal:

```powershell
.\.venv\Scripts\python.exe -m scripts.demo_avance
```

Abre `http://127.0.0.1:8765` y detén el proceso con `Ctrl+C`. La etiqueta de la interfaz distingue **API LOCAL**, **API SIMULADA** y falta de conexión. La demostración no consulta un adaptador WiFi ni representa una medición de campo.

## Usar la API con una base local

En una terminal configura un token aleatorio y arranca el backend:

```powershell
$env:WIFIAUDIT_API_TOKEN = (& .\.venv\Scripts\python.exe -c 'import secrets; print(secrets.token_urlsafe(32))')
.\.venv\Scripts\python.exe -m uvicorn backend.app:create_app --factory --host 127.0.0.1 --port 8000
```

La documentación interactiva está en `http://127.0.0.1:8000/docs`. Para conectar el frontend, configura **el mismo token** en otra terminal y ejecuta:

```powershell
.\.venv\Scripts\python.exe -m scripts.serve_frontend
```

Abre `http://127.0.0.1:8765`. El proxy local añade el token a las solicitudes al backend; el navegador no lo recibe. La base predeterminada se crea en `data/wifiaudit.db`, excluida de Git. No guardes ni compartas tokens, capturas, claves o identificadores reales en el repositorio.

El modo instalable opcional exige una política de reglas firmada y una credencial separada del auditor jefe para conceder permisos. Su preparación y límites se describen en [instalacion-jefe.md](docs/instalacion-jefe.md). No incluye cuentas personales ni sincronización en línea.

## Documentación de la entrega

- [Manual de usuario](docs/manual/README.md): avance de Álvaro, todavía sujeto a revisión final.
- [Memoria técnico descriptiva](docs/memoria/memoria-tecnica.md): arquitectura, alcance demostrado y límites actuales.
- [Contrato API vigente](docs/contrato-api.md), [OpenAPI](docs/openapi.json) y [modelo de datos](docs/modelo-datos.md).
- [Reglas de evaluación](docs/reglas-seguridad.md), [evidencia EP1–EP3](docs/pruebas/ep1-ep3-en-vivo.md), [estado EP4](docs/pruebas/captura.md), [guía de campo EP5](docs/pruebas/ep5-laboratorio.md) y [guía de campo RF06](docs/pruebas/rf06-laboratorio.md).
- [Registro de asistencia de IA](docs/registro-ia.md) y [convenciones de contribución](CONTRIBUTING.md).

Las versiones antiguas del contrato permanecen en el historial Git; el contrato vigente es `docs/contrato-api.md`.

## Descargar para presentar el avance

En GitHub, abre la rama `main` del repositorio y selecciona **Code → Download ZIP**. Descomprime el archivo y ejecuta los comandos anteriores desde esa carpeta. El ZIP incluye código, documentación y pruebas; no incluye `.venv`, la base local ni datos privados.
