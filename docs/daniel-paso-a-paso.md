# Daniel · Qué se preparó y cómo revisarlo

Fecha: 16/11/2026. Alcance: DC1, DC2 y DC3, las tareas previstas hasta hoy.
La implementación está preparada para revisión, no aceptada por el equipo automáticamente.

## Paso 1 — DC1: el acuerdo entre las partes

1. Lee `contrato-api.md`. Una petición es lo que la pantalla solicita al servidor;
   una respuesta es lo que el servidor devuelve para dibujarla.
2. Sigue el ejemplo: registrar red → conceder permiso → evaluar → consultar resultado.
3. Lee `modelo-datos.md`: Red identifica la observación; Autorización permite una operación;
   Auditoría conserva lo que se evaluó y el resultado.
4. Revisa con Álvaro la tabla que traduce los campos del prototipo al contrato. La señal
   será un número; la unidad se dibuja en pantalla. Él debe sustituir datos simulados
   por respuestas reales cuando se integre, conservando un modo demostración explícito.
5. Pide a Enyelbert confirmar campos, unidades y cómo se identificará cada activo real.

Evidencia: contrato, modelo y `openapi.json`. No digas que ya fue acordado:
deja el comentario de aceptación de tus compañeros en el PR.

## Paso 2 — DC2: guardar y exigir permiso

1. Sigue la instalación del README; no vuelvas a ejecutar `git init`.
2. Ejecuta las pruebas y `python -m scripts.demo_backend` usando el Python de `.venv`.
3. Busca `rejectedWithoutPermission`: debe mostrar 403. Significa «rechazado».
4. Busca `authorization`: el permiso tiene red, alcance y vencimiento propios.
5. Busca `sameResultAfterRestart: true`: la auditoría se recupera desde SQLite.
6. Lee `pruebas/autorizacion-y-datos.md` y explica por qué la casilla de la pantalla
   no basta: el servidor comprueba el permiso incluso en solicitudes directas.

Evidencia: código de `backend/`, pruebas y reporte. La demostración no deja un puerto abierto.
El token local da acceso al servicio; el permiso por red es una comprobación distinta.

## Paso 3 — DC3: explicar el resultado

1. Lee `reglas-seguridad.md` y el pequeño archivo `backend/rules.py`.
2. Comprueba WEP: `highRisk`, con motivo y acción recomendada.
3. Comprueba WPA2/CCMP: `review`; el protocolo no demuestra fuerza de contraseña.
4. Comprueba un protocolo ausente: `unknown`, nunca «seguro».
5. Explica que SAE corresponde a autenticación; no debe copiarse como cifrado.
6. Comparte `ejemplos/recorrido-api.json` con Álvaro como ejemplo de estructura; sus UUID
   pertenecen a una base temporal eliminada, así que no sirven en otra base.

Evidencia: reglas, referencias, pruebas y resultado con `rulesVersion`.

## Antes de registrar tu decisión de revisión

- [ ] Puedo explicar el recorrido sin leer una respuesta de IA.
- [ ] Ejecuté las pruebas y guardé el resultado y commit utilizados.
- [ ] Revisé contrato, autorización, datos y reglas; registré commit, pruebas, observaciones y decisión en el PR.
- [ ] Álvaro confirmó qué debe cambiar para consumir la API.
- [ ] Registré bloqueos y evidencia; no marqué tareas como aceptadas sin revisión.

## Lo que debes revisar de Enyelbert

EP1: equipo, compatibilidad y autorización del laboratorio. EP2: descubrimiento de redes
autorizadas y comportamiento sin datos/equipo. EP3: protocolo, canal, señal y cifrado,
incluido «desconocido». Actualmente no hay evidencia en esta rama para aprobar esas tareas.
El contrato no sustituye la prueba del adaptador ni del motor.

## Después

DC4 (17–20/11) gestiona diccionarios y estados/cancelación/límite de ejecución.
No está implementado todavía. Primero cerrar revisión de DC1–DC3 y acordar integración.
Si no se pudo demostrar el inventario integrado del 16/11, registrar el hito pendiente y
proponer recuperación con el equipo; esta rama no cambia los plazos aprobados.
