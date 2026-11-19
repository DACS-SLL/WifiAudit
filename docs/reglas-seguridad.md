# DC3 · Reglas explicables de configuración

Versión de reglas **2.0.0**, actualizada el 19/11/2026. Autor: Daniel Casas;
revisión y decisión de Daniel pendientes. Implementación: `backend/rules.py`.

Esta es una política conservadora del proyecto para interpretar metadatos declarados.
No es una certificación, escáner de vulnerabilidades ni prueba de contraseñas.
La selección de niveles es una decisión del proyecto fundamentada en las referencias siguientes.
Las reglas leen `securityProtocol`, nunca `wifiStandard`; un estándar de radio no
prueba la protección de la red.

## Orden de reglas

Se aplica la primera coincidencia. Un riesgo conocido (por ejemplo WEP) se conserva
aunque falte el cifrado. Los demás datos desconocidos nunca producen aprobación.
Se normalizan mayúsculas y espacios; no se inventa una configuración a partir de texto ambiguo.

| Regla | Entrada | Nivel | Motivo / acción |
| --- | --- | --- | --- |
| N01 | Cableada, WIRED o ETHERNET | `notApplicable` | La evaluación WiFi no corresponde |
| R01 | Abierta / OPEN | `highRisk` | Falta protección de acceso WiFi; revisar configuración |
| R02 | WEP, WPA, WPA1, WPA/WPA2 o cifrado con token TKIP | `highRisk` | Configuración heredada; migrar según compatibilidad |
| U01 | Cifrado informado como SAE | `unknown` | SAE es autenticación; obtener el cifrado real |
| U02 | Protocolo ausente o no reconocido | `unknown` | Completar observación |
| U03 | Cifrado ausente o fuera de la lista admitida | `unknown` | Completar o desambiguar; AES solo no identifica la suite |
| R03 | WPA2/WPA3 con cifrado reconocido | `review` | Revisar modo de transición y negociación efectiva |
| R04 | WPA2 o WPA3 con cifrado reconocido | `review` | La configuración declarada no prueba seguridad completa |

Cifrados reconocidos: CCMP, CCMP-128, CCMP-256, GCMP, GCMP-128, GCMP-256.
Esta lista permite interpretar observaciones, no certifica que toda combinación sea válida.
La autenticación, el modo Personal/Enterprise, PMF y compatibilidad requieren ampliación posterior.
Una pareja contradictoria no se presenta como segura: queda como `review` o `unknown`.

Cada resultado incluye nivel, explicación, identificador de regla, versión,
recomendaciones y limitaciones. Ejemplo de mensaje para Álvaro:

> Se declara WPA2 con CCMP; estos datos no bastan para aprobar la seguridad.

Mostrar **nivel y explicación juntos**. `completed` significa evaluación terminada,
no red aprobada. Los cuatro niveles sugeridos en español son «Riesgo alto»,
«Requiere revisión», «Información insuficiente» y «No aplica».

## Fundamento y límites

La [FTC](https://consumer.ftc.gov/articles/how-secure-your-home-wi-fi-network)
recomienda WPA3 o WPA2 y considera obsoletos WPA y WEP. Esto fundamenta la advertencia
para protocolos heredados, sin afirmar que conocer el protocolo permita medir la clave.

[Apple](https://support.apple.com/en-us/102766) identifica WPA, WEP y TKIP como opciones
débiles y explica el modo de transición WPA2/WPA3. Sus recomendaciones orientan R02/R03;
no convierten nuestros niveles en una certificación de Apple.

[Microsoft](https://learn.microsoft.com/en-us/windows-hardware/drivers/netcx/wificx-wpa3-sae-authentication)
distingue WPA3-SAE como autenticación y su combinación con CCMP. De ahí que SAE no
se acepte en el campo de cifrado ni se sustituya automáticamente por CCMP.

Referencias consultadas el 16/11/2026. Las reglas son conservadoras ante datos desconocidos.
No evalúan fuerza de contraseña, firmware, WPS, PMF, vulnerabilidades ni suplantación.
Toda modificación futura de criterios debe incrementar `rulesVersion`, incorporar pruebas
y conservar resultados históricos sin recalcularlos al consultar.

## Pruebas

`tests/test_rules.py` cubre casos por protocolo, TKIP mixto, SAE mal ubicado,
datos ausentes, protocolo futuro, cadenas engañosas, normalización y determinismo.
Incluye un recorrido HTTP real de la API con evaluación y persistencia de la versión,
recuperación tras recrear la app y rechazo de una operación de captura no implementada.
Todos los datos son sintéticos; no acreditan integración con EP3 ni revisión humana.
