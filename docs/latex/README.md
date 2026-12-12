# Documentos LaTeX de WiFiAudit

Fuentes LaTeX del **Manual de Usuario** y la **Memoria Técnico Descriptiva (MTD)**, con el
formato institucional del curso. Comparten el estilo `wifiaudit-doc.sty` (portada, índice,
cabeceras, cuadros «Consejo»/«Nota», figuras y bloques de código).

## Archivos

- `wifiaudit-doc.sty` — estilo común.
- `manual-usuario.tex` → `manual-usuario.pdf`.
- `mtd.tex` → `mtd.pdf`.

## Compilar

Con una distribución LaTeX (MiKTeX o TeX Live):

```powershell
latexmk -pdf manual-usuario.tex
latexmk -pdf mtd.tex
```

## Pendiente (a cargo de Enyelbert)

Las pantallas aparecen como **[Captura pendiente]**: faltan las capturas reales de la interfaz
y la prueba de seguir el manual sin ayuda (issue #13). Al añadir cada imagen, reemplaza el
marcador `\capturapendiente{...}` por una figura con `\includegraphics`.
