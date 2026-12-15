# Seguimiento técnico — decisiones y follow-ups

Decisiones tomadas durante la revisión del rediseño (PR #25) y mejoras que quedan como posibles follow-ups. No bloquean la entrega; se documentan para no perderlas.

## Credencial del auditor jefe (hash)

- **Decisión:** se mantiene el almacenamiento con **SHA-256 con sal** (una ronda) en `app_config`, adecuado para el alcance local (SQLite en el equipo del operador, uso en laboratorio propio).
- **Follow-up posible:** si la base pudiera filtrarse o salir del equipo, endurecer el derivado a **PBKDF2 o scrypt** (con coste de trabajo), sin cambiar la interfaz. El punto único de cambio es `_chief_digest` / `verify_local_chief` en `backend/app.py`.

## Motivo del permiso (RF14)

- **Estado:** el **motivo es obligatorio en la interfaz**; el modelo del backend (`AuthorizationInput.reason`) lo acepta vacío por compatibilidad con los clientes y pruebas existentes.
- **Follow-up posible:** exigirlo también en el servidor (`min_length`) y actualizar los llamadores (motor y scripts) para enviarlo siempre, si se quiere garantizar que ningún permiso quede sin motivo en el registro.

## Diccionarios (RF07)

- **Comportamiento:** el contenido del diccionario **no se vuelve a exponer** por seguridad (la API solo devuelve metadatos: nombre, entradas, tamaño, SHA-256). Por eso **«Corregir» reemplaza**: retira el diccionario anterior y registra uno nuevo con la lista corregida completa.
- **Nota de integridad:** los trabajos de prueba controlada (`/jobs`) referencian el diccionario por su `id`/`sha256`; al corregir, el anterior queda **retirado** (no borrado), conservando la trazabilidad histórica.

## Informe de auditoría (RF13)

- El **log técnico** se exporta en **JSON Lines** (un evento por línea), alineado con **NIST SP 800-53 AU-3** (contenido del registro: qué evento, cuándo en ISO 8601 UTC, origen, resultado y referencias saneadas). Es distinto del **informe ejecutivo** (vista de impresión / PDF), que es la narrativa para personas.
