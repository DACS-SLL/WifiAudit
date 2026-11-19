# AM1 · Diseño, flujo y aceptación — WiFiAudit

Este paquete contiene la entrega inicial de Álvaro Machaca para AM1 y una interfaz modular de demostración que cubre los requisitos funcionales RF01–RF15.

## Abrir la aplicación

Abre `prototipo/index.html` con doble clic. Funciona sin instalar nada ni conectarse a Internet, siempre que se conserve la carpeta `prototipo` completa. El archivo anterior `wifiaudit-prototipo-am1.html` redirige automáticamente a esa aplicación.

La aplicación mantiene datos de demostración en el navegador. Incluye un adaptador de API: funciona con datos simulados por defecto y puede apuntar al backend cuando este publique el contrato acordado.

## Contenido

- `docs/diseno/flujo-usuario.md`: recorrido, pantallas y decisiones de diseño.
- `docs/diseno/imagenes/`: diagramas SVG editables y visibles desde el Markdown.
- `docs/pruebas/aceptacion.md`: matriz inicial de los 15 requisitos funcionales.
- `docs/api/contrato-am2.md`: contrato de inventario y autorización para AM2–AM3.
- `docs/evidencias/am2-am3.md`: guía para demostrar datos, inventario vacío, error y autorización.
- `ENTREGA.md`: guía breve de los archivos que se deben presentar.
- `prototipo/index.html`: dashboard y módulos navegables.
- `prototipo/styles.css`: estilos de la interfaz.
- `prototipo/data.js`: datos de demostración y mapeo de requisitos.
- `prototipo/api.js`: adaptador de API; usa modo simulado si no se configura una URL.
- `prototipo/app.js`: comportamiento de los módulos.
- `prototipo/tests/funcional-basico.js`: comprobación reproducible de navegación, botones y cobertura funcional.
- `scripts/capturar-red-local.ps1`: captura segura de la conexión local activa y genera datos anonimizados para el inventario.

## Integración preparada

La interfaz usa el contrato descrito en `docs/api/contrato-am2.md`. Sin una URL configurada, la insignia superior indica **API SIMULADA** y no se afirma una integración real.

Cuando Daniel publique el backend compatible, abre la aplicación con:

```text
prototipo/index.html?apiBase=https://servidor-del-equipo
```

El servidor debe aceptar CORS desde el origen del frontend y exponer `GET /v1/inventory` y `POST /v1/authorizations` con el formato documentado.

## Datos precargados

La aplicación abre con una autorización vigente, una auditoría completada, una cancelada, una fallida, alertas en estados distintos, recursos de prueba y un informe disponible. El selector Vista permite demostrar inventario vacío, autorización rechazada, tiempo límite sin evidencia y servicio no disponible en los módulos involucrados. El inventario incluye datos de laboratorio y una conexión LAN anonimizada precargada. No se guardan contraseñas, SSID, BSSID, direcciones IP, MAC ni perfiles Wi-Fi.

## Comprobación básica

Con Node.js instalado, desde la carpeta `prototipo` ejecutar:

```text
node tests/funcional-basico.js
```
