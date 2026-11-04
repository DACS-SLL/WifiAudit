# Convenciones de contribución

## Commits

Formato: `alias(ámbito): descripcionEnCamelCase`.

- Describir el cambio en español y en lowerCamelCase: primera palabra en minúscula y palabras siguientes con inicial mayúscula, sin espacios.
- Mantener los alias habituales de Conventional Commits en minúsculas.
- Usar un ámbito breve del componente o funcionalidad afectada: `redes`, `api`, `ui`, `bd`, `auth`, `informes`, `capturaWifi` o `repo`.
- Escribir un cambio concreto por commit; evitar descripciones como `cambios`, `actualizarTodo` o `final`.
- El cuerpo opcional puede usar texto normal en español para explicar motivo, pruebas o limitaciones.

| Alias | Uso | Ejemplo |
| --- | --- | --- |
| `feat` | Nueva funcionalidad | `feat(redes): listarRedesAutorizadas` |
| `fix` | Corrección de errores | `fix(auth): validarAutorizacionDeRed` |
| `docs` | Documentación | `docs(manual): explicarExportacionDeInformes` |
| `refactor` | Reorganización sin cambiar el comportamiento | `refactor(api): separarServiciosDeAuditoria` |
| `test` | Pruebas | `test(redes): verificarClasificacionDeSeguridad` |
| `style` | Formato del código sin cambio de lógica | `style(ui): normalizarFormatoDelCodigo` |
| `perf` | Rendimiento | `perf(bd): optimizarConsultaDelHistorial` |
| `build` | Compilación y dependencias | `build(frontend): configurarCompilacion` |
| `ci` | Integración continua | `ci(pruebas): ejecutarPruebasEnCadaPush` |
| `chore` | Mantenimiento | `chore(repo): inicializarRepositorio` |
| `revert` | Reversión de un cambio | `revert(redes): revertirCambioDeClasificacion` |

Los ejemplos omiten tildes para facilitar su escritura en herramientas; las palabras siguen siendo españolas. Para cambios incompatibles, añadir `!` antes de los dos puntos, por ejemplo `feat(api)!: actualizarContratoDeAuditoria`, y explicar el impacto en el cuerpo.

## Flujo de trabajo

Crear una rama por cambio, revisar los archivos antes del commit y abrir un pull request para integrar en `main`. Aplicar la misma convención al título del PR si se utilizará squash merge. No subir secretos, claves WiFi ni capturas reales del laboratorio.
