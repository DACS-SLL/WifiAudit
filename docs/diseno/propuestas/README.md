# Propuestas visuales — Incidencia #3

Estas propuestas son maquetas de revisión, no cambios aplicados a la interfaz aprobada. Cada una incluye las vistas de Inventario, Autorización, Evaluación e Historial en escritorio y móvil, y conserva el flujo y contrato API 0.2.

## Propuesta A · Signal Console

Abrir [propuesta-signal.html](propuesta-signal.html).

- **Dirección:** consola técnica sobria para revisar datos de laboratorio con rapidez.
- **Colores:** tinta `#071522`, superficie `#0f2436`, cian `#2dd4bf`, azul `#38bdf8`, alerta `#f59e0b`, error `#fb7185`.
- **Tipografía:** `IBM Plex Sans` como referencia; alternativa local `Segoe UI` / sans-serif.
- **Componentes:** barra de contexto, panel lateral compacto, tablas densas legibles, chips de estado, trazabilidad por `assetId` y tarjeta de detalle.
- **Uso recomendado:** si Daniel prioriza lectura operativa, auditorías y diferenciación fuerte entre API LOCAL y API SIMULADA.

## Propuesta B · Audit Ledger

Abrir [propuesta-ledger.html](propuesta-ledger.html).

- **Dirección:** producto institucional claro, orientado a evidencia, revisión y trazabilidad.
- **Colores:** fondo `#f6f7fb`, texto `#18233a`, índigo `#4f46e5`, violeta `#7c3aed`, verde `#0f766e`, alerta `#b45309`.
- **Tipografía:** `Manrope` como referencia; alternativa local `Segoe UI` / sans-serif.
- **Componentes:** encabezado de auditoría, bloques de evidencia, timeline, tabla amplia, mensajes vacíos y errores con acciones visibles.
- **Uso recomendado:** si Daniel busca una interfaz más institucional para exposiciones, informes y manual de usuario.

## Criterios que ambas propuestas mantienen

- Etiqueta visible **API LOCAL**, **API SIMULADA** o **API SIN CONEXIÓN**.
- Datos reales identificados por su fuente; los datos sintéticos nunca se presentan como medición real.
- Inventario vacío y error de API tienen vistas separadas y no conservan datos anteriores.
- Autorización vinculada a `assetId`, alcance y vencimiento.
- Auditorías `completed` consultadas al backend; pruebas activas o canceladas quedan como pendientes mientras no exista una ruta oficial.
