# WifiAudit

Repositorio de desarrollo de la aplicación WifiAudit para auditar redes inalámbricas propias de laboratorio.

## Equipo

- Enyelbert Panta: motor inalámbrico y laboratorio.
- Daniel Casas: backend, datos y evaluación.
- Alvaro Machaca: interfaz, informes e integración.

## Estado

Al 19/11/2026, esta rama prepara **DC1, DC2 y DC3 para revisión**: contrato API 0.2,
modelo de datos, persistencia SQLite, permisos por red y evaluación explicable.
La decisión de revisión de Daniel sigue pendiente. El frontend de la rama `Alvaro` y el motor
de Enyelbert todavía no están conectados a este backend.
La API ahora utiliza `assetId`, `ssid`, estándar y protocolo separados, ambas formas
de señal y fechas de medición y almacenamiento independientes. Los permisos de
descubrimiento y evaluación tienen alcances distintos. Ver [contrato vigente](docs/contrato-api.md).

La evaluación usa metadatos manuales o sintéticos. No realiza capturas ni pruebas de
contraseñas. `completed` significa evaluación terminada, no red segura.

La planificación y sus documentos se mantienen en [base_trabajo_ciber](https://github.com/DACS-SLL/base_trabajo_ciber).

## Empezar por aquí

- [Guía de Daniel, tarea por tarea](docs/daniel-paso-a-paso.md)
- [Contrato API](docs/contrato-api.md) y [OpenAPI](docs/openapi.json)
- [Modelo de datos](docs/modelo-datos.md) y [reglas de seguridad](docs/reglas-seguridad.md)
- [Reporte de verificación DC1–DC3](docs/pruebas/dc1-dc3.md)

## Instalar y comprobar en Windows

Requiere Python 3.14. Ejecutar en PowerShell desde la carpeta de este repositorio:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt -c constraints.txt
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m scripts.demo_backend
```

La demostración crea datos temporales, comprueba rechazo sin permiso, concede permiso,
evalúa y verifica recuperación tras recrear la aplicación. Elimina su base temporal
al terminar y no deja servidor abierto. Esperar `sameResultAfterRestart: true`.

## Iniciar la API solo cuando la necesites

```powershell
$env:WIFIAUDIT_API_TOKEN = (& .\.venv\Scripts\python.exe -c 'import secrets; print(secrets.token_urlsafe(32))')
.\.venv\Scripts\python.exe -m uvicorn backend.app:create_app --factory --host 127.0.0.1 --port 8000
```

El token queda en la sesión de PowerShell, no en un archivo. Para usarlo desde otra
terminal, transferirlo localmente de forma privada; no publicarlo ni pegarlo en Git.
El servidor se detiene con `Ctrl+C`. Regenerar el token no borra los datos.

La documentación interactiva está en `http://127.0.0.1:8000/docs`; Authorize permite
introducir el token para probar rutas de datos. `/health` y el esquema no requieren token.
La base persiste en `data/wifiaudit.db`; puede cambiarse con `WIFIAUDIT_DB_PATH`.
Una base creada con el esquema 0.1 se bloquea; respáldala y acuerda una migración
explícita antes de reutilizar datos reales. Para ejemplos prescindibles usa una base nueva.
No publicar esta API local en Vercel ni exponerla en una interfaz pública.

## Documentación de entrega

El [manual de usuario](docs/manual/README.md) lo prepara Álvaro. La
[memoria técnico descriptiva](docs/memoria/memoria-tecnica.md) la consolida Daniel con
aportes de los tres. Deben acompañar la candidata del 1/12 y entrega del 4/12.
Declarar asistencia de IA en [el registro](docs/registro-ia.md).

## Convenciones de commits

Usar el formato `alias(ámbito): descripcionEnCamelCase` con la descripción en español y el ámbito en camelCase cuando tenga varias palabras.

Ejemplo: `feat(redes): listarRedesAutorizadas`.

Consultar [CONTRIBUTING.md](CONTRIBUTING.md) para ver los alias y ejemplos.
