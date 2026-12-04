# Modo instalable con reglas y aprobación del auditor jefe

**Estado:** implementación local para evaluación con datos de laboratorio; todavía no es un servicio multiusuario ni una plataforma en línea.

## Qué cambia

Al arrancar con `WIFIAUDIT_INSTALLABLE_MODE=1`, la API exige una política firmada por el auditor jefe. La política registra las ocho reglas de clasificación con su explicación, recomendaciones y limitaciones. Si falta, está alterada o intenta convertir una regla de riesgo alto en una clasificación inferior, el backend no arranca. Cada auditoría conserva la versión y el contenido de la regla aplicada en su resultado histórico.

En ese modo, `POST /api/v1/authorizations` exige una credencial adicional del jefe. El proxy de la interfaz **no reenvía** esa credencial; el jefe concede permisos mediante una herramienta local que la solicita sin mostrarla. El operador recibe el ID del permiso y la interfaz consulta su vigencia antes de evaluar. El backend vuelve a validarlo en la operación.

## Preparación fuera de Git

1. Generar una credencial de API y otra distinta para el jefe, ambas aleatorias de al menos 32 caracteres. Guardarlas con los controles del sistema operativo y nunca en Git, capturas o informes.
2. Crear una plantilla privada: `python -m scripts.chief_setup template <ruta-privada-plantilla.json> --organization "Nombre de la organización"`.
3. El jefe revisa las ocho reglas, sus recomendaciones y limitaciones. Las reglas de riesgo conocido no pueden reducirse; las limitaciones técnicas del producto siempre se añaden al resultado.
4. Firmar: `python -m scripts.chief_setup sign <ruta-privada-plantilla.json> <ruta-privada-politica.json>`. La herramienta pide la credencial del jefe de forma privada.
5. Iniciar la API con `WIFIAUDIT_API_TOKEN`, `WIFIAUDIT_CHIEF_TOKEN`, `WIFIAUDIT_ORG_POLICY_PATH=<ruta-privada-politica.json>` y `WIFIAUDIT_INSTALLABLE_MODE=1`. La política se carga al iniciar; para cambiarla, firmar la nueva versión y reiniciar el servicio.
6. Para conceder permiso: `python -m scripts.chief_setup authorize <assetId> --actor "Nombre del jefe" --scope configurationAssessment --minutes 60`. La herramienta muestra solo ID, radio, alcance y vencimiento. El operador introduce el ID en la interfaz local.

`passiveDiscovery` puede aprobarse antes de que exista una observación. Las operaciones restantes requieren un `assetId` ya registrado. Conceder un permiso no inicia una captura ni una prueba de diccionario.

## Límite de seguridad y futuro en línea

Este mecanismo separa la credencial del jefe del navegador y detecta cambios no firmados en las reglas. **No constituye una identidad fuerte si el auditor administra la misma cuenta o puede leer las variables del proceso que aloja el backend.** En una instalación real, el servicio y sus secretos deben pertenecer a una cuenta del sistema separada, con permisos de archivo adecuados; la credencial del jefe se usa solo durante la aprobación. No se debe exponer esta API de loopback a Internet.

Para consultar y aprobar desde otra ubicación se necesita una fase posterior: servidor con TLS, cuentas individuales del jefe y los auditores, roles, registro de aprobación/revocación, sincronización del agente local y resolución de conflictos o trabajo sin conexión. La PC del auditor seguiría ejecutando el motor WiFi junto al adaptador; el servidor recibiría únicamente resultados saneados. No se ha implementado esa sincronización en esta rama.
