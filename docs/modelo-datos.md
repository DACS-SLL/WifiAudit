# DC1 · Modelo de datos y arquitectura

Propuesta v0.1 · 16/11/2026 · Daniel Casas · pendiente de revisión de Enyelbert.

## Decisión

Python + FastAPI para API, SQLite para persistencia local y pruebas con pytest.
SQLite evita instalar un servidor de base de datos durante el laboratorio. Esta
decisión no habilita un servicio comercial multiusuario; requeriría autenticación,
operación, respaldos y una revisión de arquitectura adicionales.

```mermaid
flowchart LR
  UI[Interfaz de Álvaro] --> API[API local de Daniel]
  Motor[Motor de Enyelbert: integración pendiente] -. observaciones .-> API
  API --> Reglas[Reglas explicables]
  API --> SQLite[(SQLite local)]
```

## Entidades implementadas en DC2/DC3

| Entidad | Guarda | Relación |
| --- | --- | --- |
| Red / `networks` | UUID, alias, canal, señal numérica, protocolo, cifrado, autenticación, origen, nota y fecha de registro | Una red tiene muchos permisos y auditorías |
| Autorización / `authorizations` | UUID, red, persona declarada, alcance, concesión, vencimiento y revocación | Pertenece a una red inmutable |
| Auditoría / `audits` | UUID, red, permiso, operación, estado, tiempos, copia de observación y resultado versionado | Referencia la red y el permiso utilizados |

`result` incluye el hallazgo de configuración (`ruleId`, nivel, explicación y recomendaciones).
Por ahora se guarda como JSON dentro de la auditoría: es una evaluación pequeña y atómica.
La separación en varios hallazgos por auditoría se diseñará al integrar otros motores.
`Trabajo` será la entidad de ejecución asíncrona de DC4; no existe todavía una cola.
Sus estados previstos son pendiente, en ejecución, finalizado, cancelado y error.
No se registran estados de trabajos que nunca se hayan ejecutado.

## Integridad y conservación

- Claves foráneas activadas en cada conexión, UUID únicos, consultas parametrizadas.
- La pareja permiso/red se comprueba en servidor y queda relacionada en SQLite.
- Concesión, revocación y auditoría usan transacciones; validar permiso y guardar resultado
  constituye una operación atómica. Un rechazo o fallo no deja registros parciales.
- Una conexión por operación, cierre explícito y espera acotada si otra escritura bloquea SQLite.
- Fechas UTC y duración en milisegundos; mostrar America/Lima solo en interfaz.
- Guardar `networkSnapshot` y `rulesVersion` permite explicar resultados históricos.
- Los registros son inmutables salvo la revocación de permisos. No hay borrado desde API.
- `PRAGMA user_version=1` identifica el esquema. Una versión desconocida debe impedir
  abrir la aplicación en vez de modificar silenciosamente una base incompatible.
- La ruta local por defecto es `data/wifiaudit.db`, excluida de Git junto con sus auxiliares.
- Respaldar con el servicio detenido y acceso restringido; no compartir bases con datos reales.
- Ni contraseñas WiFi, ni archivos de captura, ni tokens se almacenan en estas entidades.

## Estructura acordable del repositorio

```text
backend/           API, esquemas, persistencia y reglas
tests/             pruebas aisladas con redes sintéticas
docs/              contrato, modelo, reglas y evidencia
scripts/           utilidades reproducibles de verificación
.github/workflows/ comprobaciones automáticas
```

El prototipo ya vive en `prototipo/` en la rama de Álvaro. No duplicarlo ni reescribirlo.
Al integrar se conserva esa ubicación hasta que el equipo acuerde una estructura distinta.

## Verificación y cierre

DC1 se revisa comparando contrato, modelo y OpenAPI. DC2 prueba persistencia después
de recrear el proceso, permiso de red equivocada, falta de acceso, vencimiento y revocación.
DC3 prueba cada regla, valores incompletos y reproducción de resultados históricos.
CI ejecutará esas pruebas en cada push y PR. Una ejecución local exitosa no equivale
a revisión humana ni a una demostración con el motor inalámbrico.

Fuente: [documentación oficial de sqlite3](https://docs.python.org/3/library/sqlite3.html).
