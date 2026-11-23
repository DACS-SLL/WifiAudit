# EP1 · Laboratorio y arquitectura

Responsable: Enyelbert Panta. Fecha de comprobación: 16/11/2026.
Revisor asignado: Daniel Casas. Este registro inicial fue **viable con condición**;
la [validación en vivo saneada](../output/pdf/validacion_ep1_ep3_saneada.pdf) del
21/11/2026 respaldó el cierre posterior de EP1–EP3 en el PR #4.

Este documento no contiene claves, MAC reales, SSID reales, capturas ni identificadores
del equipo. Los valores de red que aparecen en el repositorio son sintéticos.

## Inventario saneado

| Elemento | Evidencia obtenida | Estado |
| --- | --- | --- |
| Sistema | Windows x64, versión 25H2 | Disponible |
| Adaptador WiFi | Intel Wi-Fi 6E AX211 160 MHz; dispositivo iniciado | Detectado por PnP |
| Router de laboratorio | Modelo por completar por el responsable | Pendiente |
| Red autorizada | Alias y BSSID se mantienen en un JSON local fuera de Git | Pendiente de registro local |
| Autorizador | Nombre, rol, fecha y alcance por completar y confirmar humanamente | Pendiente |

La detección PnP confirma presencia del adaptador, pero no demuestra que la sesión pueda
enumerar redes. En la sesión de desarrollo restringida, `netsh wlan show drivers` respondió
que el comando no estaba disponible. No se interpreta ese fallo como incompatibilidad del
hardware: debe repetirse en un PowerShell normal con WLAN AutoConfig activo.

## Prueba de compatibilidad reproducible

1. Abrir PowerShell sin pegar ni exportar claves.
2. Ejecutar `netsh wlan show drivers` y confirmar que aparece el adaptador físico.
3. Ejecutar `netsh wlan show networks mode=bssid` únicamente con autorización de
   descubrimiento pasivo.
4. Guardar una copia saneada que reemplace SSID y BSSID por valores sintéticos.
5. Ejecutar el motor contra la copia saneada:

```powershell
python -m motor_wifi --authorization examples/autorizacion-saneada.json --input examples/netsh-redes-saneadas.txt
```

Resultado de esta rama: el parser y el filtro de autorización son comprobables con fixtures;
la enumeración real sigue pendiente porque `netsh wlan` no estuvo disponible en la sesión.

| Capacidad | Resultado actual | Consecuencia | Acción |
| --- | --- | --- | --- |
| Reconocimiento del adaptador | Correcto | Permite continuar con pruebas de software | Conservar evidencia saneada |
| Lectura de protocolo, canal, señal y cifrado desde fixture | Correcto | EP2/EP3 se pueden revisar sin datos reales | Ejecutar las pruebas automatizadas |
| Enumeración WiFi en vivo | No validada | No se puede afirmar compatibilidad completa | Repetir fuera de la sesión restringida |
| Señal en dBm mediante `netsh` | No disponible | No convertir porcentaje a dBm | Entregar `signalPercent`; dejar `signalDbm=null` |

## Arquitectura

```text
Operador autorizado
        |
        v
registro local de autorización (fuera de Git)
        |
        v
PC Windows -> adaptador WiFi -> router propio/de laboratorio
        |             consulta de redes visibles
        v
parser netsh -> filtro SSID+BSSID -> POST automático con assetId opaco
                                      |
                                      v
                              API local: validar permiso y guardar medición
```

El BSSID solo se usa localmente para comprobar el alcance y no se serializa en la salida.
El `assetId` lo asigna el registro de autorización y es la identidad estable que se comparte.

## Registro de autorización

La autorización real no se versiona. Debe existir localmente antes de ejecutar un escaneo y
contener: confirmación booleana, alcance `passiveDiscovery`, `assetId`, SSID y BSSID de
cada radio propio, y el `passiveAuthorizationId` expedido por la API. El backend
conserva operador, concesión, vencimiento y revocación; el motor consulta su validez
antes de ejecutar `netsh`. La identidad del autorizador y la referencia del acuerdo
quedan en la evidencia privada del laboratorio. `examples/autorizacion-saneada.json`
usa datos sintéticos y solo sirve para `--input`.

Confirmación humana pendiente:

- Autorizador y rol: **por completar**.
- Fecha y vigencia: **por completar**.
- Equipos/radios incluidos: **por completar fuera de Git**.
- Firma o referencia del acuerdo: **por completar**.

## Decisión de viabilidad

Se puede revisar el motor y sus reglas de filtrado con evidencia sintética. No se debe marcar
EP1 como completada ni usar descubrimiento real hasta confirmar la autorización y repetir la
compatibilidad en una sesión donde `netsh wlan` funcione. Responsable de cerrar esas dos
condiciones: Enyelbert Panta; revisión: Daniel Casas.
