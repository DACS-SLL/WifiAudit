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

## Capturas (issue #13)

Las capturas sintéticas generadas contra la demostración local (`scripts.demo_avance`) se almacenan en `img/` (`01-dashboard.png` a `08-alertas-movil.png`) e integran las vistas de escritorio (`1440x950`) y móvil (`390x844`) sin datos reales de red.
