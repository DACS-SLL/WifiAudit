# Registro de asistencia de IA

| Fecha | Tarea | Herramienta | Archivos y alcance | Verificación | Responsable humano |
| --- | --- | --- | --- | --- | --- |
| 16/11/2026 | DC1 | Codex | Contrato API y modelo de datos; comparación con rama Alvaro bca6c85 | Lectura del prototipo y documentación oficial FastAPI/SQLite; acuerdo de equipo pendiente | Daniel Casas; revisor Enyelbert Panta |
| 16/11/2026 | DC2 | Codex | API, modelos, SQLite, configuración, CI y pruebas | 21 pruebas iniciales aprobadas; ver reporte consolidado | Daniel Casas; revisión de Enyelbert pendiente |
| 16/11/2026 | DC3 | Codex | Reglas, pruebas, OpenAPI, demostración y guía | Fuentes primarias FTC/Apple/Microsoft; casos sintéticos y recuperación histórica; ver reporte consolidado | Daniel Casas; revisión de Enyelbert pendiente |
| 19/11/2026 | Integración DC1–DC3 | Codex | Contrato 0.2, esquema SQLite, permisos por alcance, observaciones, reglas, pruebas y ejemplo | 33 pruebas locales aprobadas; integración con motor/interfaz y revisión humana pendientes | Daniel Casas; revisión de Enyelbert pendiente |
| 19/11/2026 | AM1–AM3 | Codex | Revisión de la rama Alvaro, adaptación de interfaz, proxy local, documentación y pruebas | 33 pruebas de backend, 3 comprobaciones Node y recorrido HTTP sintético; revisión del PR pendiente | Daniel Casas revisará y decidirá la integración |
| 19/11/2026 | Alineación EP1–EP3 | Codex | Unión con main, consulta de vigencia en API, salida 0.2 y documentación | Comprobaciones sintéticas mínimas; validación de laboratorio pendiente | Daniel Casas revisará la rama y evidencia |
| 19/11/2026 | Envío automático EP1–EP3 | Codex | Motor envía observaciones reales filtradas a la API local; manejo de errores parciales y documentación | Prueba sintética del recorrido motor → API; escaneo real pendiente | Daniel Casas revisará la rama y evidencia |
| 21/11/2026 | DC4 fase de preparación | Codex | Propuesta de contrato 0.3, validación de diccionarios, migración local, rutas de metadatos y estados internos | Pruebas sintéticas de límites y persistencia; captura real bloqueada hasta EP4 | Daniel Casas revisa decisiones, diff y evidencia |
| 24/11/2026 | EP4–EP5 | Codex | Ejecutor de captura controlada, referencia privada, retención e indicadores explicables de AP sospechoso | Estados probados con proveedor sintético; captura física bloqueada por incompatibilidad y herramienta ausente; casos de AP sintéticos | Daniel Casas revisa módulo, límites y política de retención |
| 24/11/2026 | Correcciones de revisión EP4–EP5 | Codex | Carrera de cancelación y limpieza, validación EAPOL ligada a identidad, permiso real de backend, purga periódica e integración de alertas motor–API | Pruebas automatizadas de carrera, identidad, permiso, retención y alerta saneada; validación física continúa bloqueada | Daniel Casas repetirá la revisión del PR #6 |
| 24/11/2026 | Segunda revisión EP4–EP5 | Codex | Revocación durante captura, secuencia EAPOL agrupada por contadores y línea base EP5 desde inventario persistido | Casos reproducidos con backend y datos sintéticos; captura física continúa bloqueada | Daniel Casas repetirá la revisión del PR #6 sobre main con PR #7 |

Desde el 19/11/2026, Daniel Casas asume todas las revisiones; las entradas anteriores
conservan la asignación vigente cuando se escribieron. La revisión de DC1–DC3 quedó
registrada en el PR #1 sin observaciones. La asistencia no sustituye la explicación del código,
la revisión documentada ni la aprobación académica. No se proporcionaron claves ni capturas reales.
