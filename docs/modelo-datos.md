# Modelo de datos vigente, esquema 5

Responsable: Daniel Casas. SQLite local con `PRAGMA user_version=5` y claves foráneas activas.

| Tabla | Llave | Función |
| --- | --- | --- |
| `assets` | `assetId` público | Mantiene identidad estable y SSID asociado |
| `observations` | UUID interno | Cada medición del activo, con dos señales, dos fechas, estándar y seguridad separados |
| `authorizations` | UUID interno | Permiso por `assetId`, alcance, actor declarado, concesión, vencimiento y revocación |
| `audits` | UUID interno | Referencia activo, observación y permiso; snapshot y reglas versionadas |
| `dictionaries` | UUID interno | Contenido privado de ensayo y metadatos; retiro lógico con `removedAt` y `content=NULL` |
| `alerts` | UUID interno | Indicios saneados de AP sospechoso, ligados a activo, observación y permiso pasivo |
| `jobs` | UUID interno | Prueba de diccionario (DC5): activo, permiso `controlledCredentialTest`, diccionario (por `dictionaryRef`), captura, estado, tiempo y si hubo recuperación; nunca la contraseña |

Una observación nueva no sobreescribe otra. El inventario toma la más reciente según
`observedAt`, luego `createdAt`. Una auditoría conserva la observación exacta que evaluó.
Las inserciones y comprobaciones de permiso se realizan en una transacción; fallos y
rechazos no dejan auditorías parciales. No se guardan capturas ni claves recuperadas.
Los conjuntos de ensayo se almacenan solo en la base privada y no se devuelven por API.

Una base con esquema 1 **no se transforma automáticamente** porque sus IDs anteriores
no permiten deducir con seguridad un `assetId` real. El programa se niega a abrirla.
Respaldar la base y acordar un mapeo explícito antes de migrar datos reales. Si solo
contenía ejemplos sintéticos prescindibles, usar una base nueva con consentimiento del
responsable. La ruta por defecto es `data/wifiaudit.db`, fuera de Git.

Una base de esquema 2, 3 o 4 se migra automáticamente a 5 conservando observaciones,
auditorías, diccionarios y alertas. Respaldar primero cualquier base real. No existe migración inversa.
El contenido retirado puede permanecer en WAL o respaldos privados hasta su
eliminación controlada. La tabla `jobs` guarda solo resultados saneados: tiempo, recuento
de intentos y `secretRef` (SHA-256), nunca la contraseña recuperada.

Esta implementación local no incluye cuentas multiusuario, servicio público, control de
identidad del autorizador ni integración física del motor. Esas condiciones deben cerrarse
antes de un despliegue comercial.
