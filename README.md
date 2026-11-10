# AM1 · Diseño, flujo y aceptación — WiFiAudit

Este paquete contiene la entrega inicial de Álvaro Machaca para AM1 y una interfaz modular de demostración que cubre los requisitos funcionales RF01–RF15.

## Abrir la aplicación

Abre `prototipo/index.html` con doble clic. Funciona sin instalar nada ni conectarse a Internet, siempre que se conserve la carpeta `prototipo` completa. El archivo anterior `wifiaudit-prototipo-am1.html` redirige automáticamente a esa aplicación.

La aplicación mantiene datos de demostración en el navegador. Su estructura separa HTML, estilos, datos y lógica para poder convertirla en el frontend real durante AM2.

## Contenido

- `docs/diseno/flujo-usuario.md`: recorrido, pantallas y decisiones de diseño.
- `docs/diseno/imagenes/`: diagramas SVG editables y visibles desde el Markdown.
- `docs/pruebas/aceptacion.md`: matriz inicial de los 15 requisitos funcionales.
- `ENTREGA.md`: guía breve de los archivos que se deben presentar.
- `prototipo/index.html`: dashboard y módulos navegables.
- `prototipo/styles.css`: estilos de la interfaz.
- `prototipo/data.js`: datos de demostración y mapeo de requisitos.
- `prototipo/app.js`: comportamiento de los módulos.
- `prototipo/tests/funcional-basico.js`: comprobación reproducible de navegación, botones y cobertura funcional.
- `scripts/capturar-red-local.ps1`: captura segura de la conexión local activa y genera datos anonimizados para el inventario.

## Revisión propuesta

Enyelbert debe revisar que el recorrido se entienda sin explicación adicional. Daniel debe confirmar los nombres de campos y respuestas que usará el backend antes de AM2. La interfaz no ejecuta operaciones inalámbricas reales: solo representa el flujo autorizado del laboratorio.

## Datos precargados

La aplicación abre con una autorización vigente, una auditoría completada, una cancelada, una fallida, alertas en estados distintos, recursos de prueba y un informe disponible. El selector Vista permite demostrar autorización rechazada, tiempo límite sin evidencia y servicio no disponible en los módulos involucrados. El inventario también incluye una captura anonimizada de la conexión local activa: en esta ejecución se detectó LAN. No se guardan contraseñas, SSID, BSSID, direcciones IP, MAC ni perfiles Wi-Fi.

Para actualizar únicamente esa captura, ejecutar:

```text
powershell -ExecutionPolicy Bypass -File scripts/capturar-red-local.ps1
```

## Comprobación básica

Con Node.js instalado, desde la carpeta `prototipo` ejecutar:

```text
node tests/funcional-basico.js
```
