# WifiAudit

Repositorio de desarrollo de la aplicación WifiAudit para auditar redes inalámbricas propias de laboratorio.

## Equipo

- Enyelbert Panta: motor inalámbrico y laboratorio.
- Daniel Casas: backend, datos y evaluación.
- Alvaro Machaca: interfaz, informes e integración.

## Estado

Esta rama prepara EP1–EP3 para revisión: inventario saneado del laboratorio, descubrimiento
pasivo limitado a radios autorizados y extracción de estándar WiFi, seguridad, canal, señal y
cifrado. La enumeración real sigue pendiente de autorización y de repetir la compatibilidad
fuera de la sesión restringida; no se presenta como completada.

La planificación y sus documentos se mantienen en [base_trabajo_ciber](https://github.com/DACS-SLL/base_trabajo_ciber).

## Revisar EP1–EP3

- [Laboratorio y compatibilidad](docs/laboratorio.md)
- [Descubrimiento autorizado](docs/pruebas/ep2-descubrimiento.md)
- [Contrato y evidencia de protocolos](docs/pruebas/protocolos.md)
- [Cambios solicitados a DC1–DC3](docs/revision-dc1-dc3.md)

No hay dependencias externas. En PowerShell:

```powershell
python -m unittest discover -s tests -v
python -m motor_wifi --authorization examples/autorizacion-saneada.json --input examples/netsh-redes-saneadas.txt
```

Para una prueba real, mantener el JSON de autorización fuera de Git y omitir `--input`.
El motor no conecta a redes, no captura tráfico y no prueba contraseñas.

## Convenciones de commits

Usar el formato `alias(ámbito): descripcionEnCamelCase` con la descripción en español y el ámbito en camelCase cuando tenga varias palabras.

Ejemplo: `feat(redes): listarRedesAutorizadas`.

Consultar [CONTRIBUTING.md](CONTRIBUTING.md) para ver los alias y ejemplos.
