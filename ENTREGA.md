# Entrega de Álvaro — WiFiAudit

Este paquete contiene AM1 y el adaptador AM2–AM3. El prototipo abierto como archivo
es una demostración sintética; el modo local del puerto 8765 consulta el backend 0.2.

## Archivos principales

- `docs/diseno/flujo-usuario.md`: flujo principal, alternativos, pantallas y decisiones actualizadas.
- `docs/pruebas/aceptacion.md`: matriz de aceptación para RF01–RF15.
- `docs/diseno/imagenes/`: diagramas SVG, incluido `vistas-demostracion.svg`.
- `prototipo/index.html`: aplicación HTML navegable. Abrir conservando toda la carpeta `prototipo`.

## Qué demuestra el prototipo

- Inventario y evaluación de redes autorizadas de laboratorio.
- Autorización por red y prueba controlada.
- Resultados detallados por red e ID de ejecución; el medidor visual corresponde a señal observada, no a velocidad de Internet.
- En modo demostración, historial guardado en ese navegador, descarga individual de
  informes de ejemplo y exportación `.csv`. En modo local, historial consultado al
  backend; la exportación real queda pendiente de una ruta oficial.
- Flujos normal, autorización rechazada, tiempo límite sin evidencia y servicio no disponible.

No se incluyen contraseñas, IP, MAC, BSSID, perfiles inalámbricos ni evidencia privada.
