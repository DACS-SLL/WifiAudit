# Verificación de DC1, DC2 y DC3

Fecha: 16/11/2026. Entorno comprobado: Windows, Python 3.14.6, dependencias fijadas
en `requirements*.txt` y `constraints.txt`. Rama: `feat/backendDc1Dc3`.

## Resultado ejecutado

**46 pruebas aprobadas**, sin fallos. Comando:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

- `tests/test_api.py`: 22 casos, incluyendo persistencia al recrear la aplicación,
  acceso por token, permiso de otra red, vencimiento, revocación, entradas inválidas,
  filtro/paginación y reversión ante fallo de evaluación o escritura.
- `tests/test_rules.py`: 23 casos, incluyendo 21 combinaciones de protocolo/cifrado,
  recorrido API con reglas reales, historial sin recálculo y operaciones no implementadas.
- `tests/test_contract.py`: 1 caso, verifica que OpenAPI publicado coincide con el código
  y que declara autenticación y el formato personalizado de errores.

Aviso no bloqueante del entorno: Starlette indica que su compatibilidad de pruebas con
`httpx` está deprecada y propone `httpx2`. No produjo fallos. La migración del cliente
de pruebas queda como mantenimiento; las versiones verificadas están fijadas.

El sandbox de Windows bloqueó el socket interno del bucle de eventos de Python.
Las pruebas se ejecutaron fuera de ese aislamiento; no se dejó un servidor escuchando.

## Demostración ejecutada

```powershell
.\.venv\Scripts\python.exe -m scripts.demo_backend --output docs/ejemplos/recorrido-api.json
.\.venv\Scripts\python.exe -m scripts.export_openapi
```

El [JSON de ejemplo](../ejemplos/recorrido-api.json) contiene únicamente datos sintéticos:
red, rechazo 403 sin permiso, autorización, resultado versionado y comprobación
`sameResultAfterRestart: true`. El token no forma parte del archivo.
La base usada era temporal; los identificadores del ejemplo no corresponden a la base del usuario.

## Estado por tarea

| Tarea | Preparado | Pendiente para cerrar |
| --- | --- | --- |
| DC1 | Contrato, OpenAPI, modelo, estructura y CI | Acuerdo con Álvaro/Enyelbert y revisión del PR |
| DC2 | Persistencia y validación de permiso en servidor | Revisión de Enyelbert; integración con UI/motor |
| DC3 | Reglas, fundamentos, pruebas y resultados explicados | Revisión de Enyelbert y verificación de observaciones de EP3 |

El workflow `.github/workflows/backend.yml` ejecuta pytest en pushes y PR.
Este reporte acredita ejecución local; no supone por sí mismo que GitHub Actions haya pasado.
No se marcaron tareas como aceptadas en el portal ni se modificaron fechas.
No se probó hardware, captura, diccionario, UI integrada ni cumplimiento de los 15 RF.
El hito de inventario integrado requiere una demostración conjunta pendiente.
