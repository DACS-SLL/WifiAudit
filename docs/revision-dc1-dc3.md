# Revisión de integración EP1–EP3 con DC1–DC3

Revisión de la propuesta de Daniel en `feat/backendDc1Dc3`, realizada el 16/11/2026.
Estos puntos deben resolverse en el PR #1 antes de integrar el motor.

## Cambios solicitados al contrato

1. Añadir `assetId` (máximo 80 caracteres) como identidad opaca estable del radio autorizado.
   El `id` generado por la API puede seguir identificando una observación almacenada; el SSID
   o `name` no deben usarse como identidad.
2. Separar `protocol` en `wifiStandard` y `securityProtocol`. El primero contiene valores como
   `802.11ax`; el segundo contiene `WPA2`/`WPA3` y alimenta las reglas de evaluación.
3. Admitir `signalPercent` entero 0–100 además de `signalDbm`. Exigir al menos uno cuando la
   fuente mida señal, sin convertir entre unidades. Para Windows/netsh, `signalDbm` es `null`.
4. Añadir `detected` a `source`. Los datos de EP2/EP3 no deben etiquetarse como `manual` ni
   `synthetic` cuando provengan del adaptador.
5. Añadir `observedAt` ISO 8601 UTC. `createdAt` indica persistencia en servidor y no reemplaza
   el instante de medición.
6. Definir un permiso previo con alcance `passiveDiscovery` ligado a `assetId`. El permiso
   `configurationAssessment` actual se valida después de registrar la red y no autoriza que
   el motor la descubra. Ambos alcances deben permanecer explícitos y separados.
7. Acordar si la API recibe `ssid` o conserva `name`. Si conserva `name`, documentar el mapeo
   `ssid -> name` y que no funciona como identificador ni concede autorización.

## Cambios solicitados a autorización y evaluación

- La autorización del backend debe vincularse a `assetId`, no solo al `networkId` efímero de
  una observación, para impedir que una medición nueva pierda o herede alcance por error.
- Las reglas de `backend/rules.py` deben leer `securityProtocol`; `wifiStandard` no determina
  si una red usa WPA2 o WPA3.
- Mantener `authentication` y `cipher` separados. `WPA3-Personal` no basta para afirmar `SAE`
  si la fuente no lo declara, y `AES` no debe transformarse silenciosamente en `CCMP`.
- Conservar la conducta conservadora de DC3: datos ausentes o ambiguos producen `unknown` y
  `completed` nunca significa «red segura».
- Añadir casos de contrato para señal porcentual, origen `detected`, identidad repetida con
  observaciones distintas y rechazo de una autorización de otro `assetId`.

## Puntos aprobables sin cambio

- JSON lowerCamelCase y fechas ISO 8601 UTC.
- Canal entero 1–233.
- Campos desconocidos representados por `null`, sin inferir valores.
- Separación entre token de acceso al servicio y consentimiento por red.
- Rechazo de campos extra y preservación del snapshot histórico.
- Niveles `highRisk`, `review`, `unknown` y `notApplicable`, mostrando explicación y límites.

La revisión no aprueba todavía DC1–DC3: requiere que Daniel responda estos cambios y que
Enyelbert ejecute las pruebas de su rama antes de registrar aprobación humana.
