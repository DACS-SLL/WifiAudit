# Historial de revisión EP1–EP3 frente a DC1–DC3

La revisión inicial del 16/11/2026 pidió `assetId` estable, IDs internos de mediciones,
`ssid`, `wifiStandard` y `securityProtocol` separados, ambas señales, `observedAt` y
`createdAt` distintos, origen `detected` y permisos `passiveDiscovery` separados de
`configurationAssessment`.

Estas decisiones quedaron incorporadas al [contrato oficial 0.2](contrato-api.md),
integrado en `main` mediante PR #1. La interfaz AM1–AM3 se integró mediante PR #2.
La rama EP1–EP3 usa ese contrato. El backend es la autoridad de vigencia y revocación:
el motor consulta un permiso por radio antes de un escaneo real, y la API lo valida
otra vez al guardar cada observación enviada automáticamente. Daniel Casas realiza
la revisión final de esta rama.

La aceptación de laboratorio aún requiere autorización privada real, compatibilidad
de `netsh` y evidencia saneada, según [EP1](laboratorio.md). Una ejecución sintética
no demuestra esas condiciones.
