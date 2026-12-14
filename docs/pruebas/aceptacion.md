# Matriz de aceptación del avance — WiFiAudit

**Corte:** 11 de diciembre de 2026. **Revisor de aceptación:** Daniel Casas. Esta matriz separa las funciones reproducibles con datos sintéticos de las que necesitan una prueba física o una integración pendiente. «Parcial» no equivale a requisito aprobado.

| RF | Requisito | Evidencia disponible | Estado para el avance |
| --- | --- | --- | --- |
| RF01 | Detectar y listar redes propias | Motor EP1–EP3, [validación en vivo saneada](ep1-ep3-en-vivo.md) y [validación RF01–RF03/EP5](rf01-rf03-ep5-validacion.md). | Validado en CLI y API con red propia (`source=detected`); recorrido visual en interfaz pendiente de cierre AM6. |
| RF02 | Identificar protocolo de seguridad | [Pruebas de protocolos](protocolos.md) y [validación RF01–RF03/EP5](rf01-rf03-ep5-validacion.md). | Validado `WPA3`/`PERSONAL`/`CCMP` en campo; protocolo desconocido cubierto en pruebas unitarias. |
| RF03 | Mostrar ID, canal, señal y cifrado | Contrato, motor EP1–EP3 y [validación RF01–RF03/EP5](rf01-rf03-ep5-validacion.md). | Validado en CLI y `GET /api/v1/networks/{assetId}` (`channel=36`, `signalPercent=90`, `signalDbm=null`, `cipher=CCMP`). |
| RF04 | Evaluar fortaleza de configuración | [Reglas](../reglas-seguridad.md), API y pruebas de clasificación. | Demostrado con metadatos sintéticos; no certifica seguridad. |
| RF05 | Capturar autenticación controlada | Módulo EP4 y [captura física válida](captura.md) del 11/12/2026 (`completed`, `intercambioCompleto`, Linux/MT7921). | Demostrado: captura física real saneada. |
| RF06 | Ejecutar prueba de diccionario autorizada | DC5 y `/jobs` integrados; motor WPA2-PSK (`motor_wifi.credential_test`) y ejecutor local con pruebas, más [corrida de campo](rf06-laboratorio.md#evidencia-de-campo-12122026) del 12/12/2026 (`recovered: true`). | Demostrado: recuperación real `completed` contra un handshake propio capturado. |
| RF07 | Gestionar diccionarios | [Pruebas de API](diccionarios.md) de formato, tamaño, metadatos y retiro. | Parcial: API disponible; interfaz de gestión pendiente. |
| RF08 | Reportar tiempo y resultado de recuperación | `/jobs` registra `elapsedMs`, `recovered`, intentos y `secretRef` saneado (nunca la contraseña). | Demostrado (software): tiempo y resultado persistidos y consultables. |
| RF09 | Detectar indicios de AP sospechoso | [Reglas EP5](ap-sospechoso.md), [validación RF01–RF03/EP5](rf01-rf03-ep5-validacion.md) y [evidencia de campo](ep5-laboratorio.md#evidencia-de-campo-12122026) del 12/12/2026 (sospechoso `suspicious`, falso positivo `review`, cese al retirar el rogue). | Demostrado: detección en campo con indicadores explicables y falso positivo marcado para revisión. |
| RF10 | Panel de inventario y nivel de seguridad | Pruebas de interfaz con datos, vacío y error; evaluación en vista separada. | Parcial: revisión visual final pendiente. |
| RF11 | Recomendar mejoras | El backend devuelve recomendaciones y limitaciones por regla; la interfaz las muestra. | Demostrado con datos sintéticos; revisión final pendiente. |
| RF12 | Historial de auditorías | [Prueba de persistencia](am4-historial-backend.md) y recorrido integrado con backend temporal. | Demostrado localmente con datos sintéticos. |
| RF13 | Exportar informe | Prueba de dos auditorías con archivos distintos y referencias correspondientes. | Parcial: salida ejecutiva y revisión del informe final pendientes. |
| RF14 | Confirmar propiedad y autorización por radio | Backend rechaza permiso ausente, vencido o de otro radio. Política del auditor jefe integrada en modo instalable. | Demostrado en API; presentación final del permiso pendiente. |
| RF15 | Mostrar advertencias de uso autorizado | Aviso en interfaz y alcance explicado en el manual. | Demostrado en interfaz; revisión final pendiente. |

## Condiciones para cerrar el proyecto

1. ~~Daniel debe completar EP4 con router y cliente propios, permiso `controlledCapture` vigente y evidencia saneada.~~ **Hecho el 11/12/2026** (captura `completed`, Linux con MediaTek MT7921; evidencia saneada en `captura.md`). RF05 queda demostrado.
2. ~~Enyelbert debe validar detección y alertas EP5 en escenario controlado, incluidos cambios legítimos y falsos positivos.~~ **Hecho el 12/12/2026** (evidencia de campo saneada en [ep5-laboratorio.md](ep5-laboratorio.md#evidencia-de-campo-12122026); RF09 demostrado).
3. Álvaro debe cerrar el diseño Audit Ledger, el manual publicable, la presentación de permisos y los informes en escritorio y móvil.
4. ~~DC5 y `/jobs` requieren contrato, implementación y pruebas antes de declarar RF06 y RF08 cumplidos.~~ **Hecho**: contrato DC5, `/jobs`, motor de diccionario y ejecutor local con pruebas, y corrida de campo de RF06 del 12/12/2026 (`recovered: true`, evidencia saneada en [rf06-laboratorio.md](rf06-laboratorio.md#evidencia-de-campo-12122026)).
5. Daniel debe revisar los resultados de cada RF contra el commit exacto de la versión presentada. Las pruebas sintéticas no se deben presentar como mediciones WiFi reales.

La demostración reproducible del avance se ejecuta con `python -m scripts.demo_avance --check` y `python -m scripts.demo_avance`; consulta el [README](../../README.md) para instalación. Las evidencias específicas se conservan en `docs/pruebas/` y los tests automatizados en `tests/` y `prototipo/tests/`.
