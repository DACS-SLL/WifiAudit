from pathlib import Path
import tempfile
import markdown
from playwright.sync_api import sync_playwright
base=Path(__file__).resolve().parents[1] / 'docs' / 'manual'
body=markdown.markdown((base/'README.md').read_text(encoding='utf-8'),extensions=['tables','fenced_code'])
css='''@page{size:A4;margin:17mm}body{font:10pt Segoe UI,sans-serif;color:#17233b;line-height:1.35}h1,h2{color:#252075;break-after:avoid;margin:15px 0 6px}p{margin:6px 0}img{display:block;max-width:100%;max-height:72mm;object-fit:contain;margin:3px auto}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#f2f3f8;padding:8px;font-size:8pt}table{width:100%;border-collapse:collapse;font-size:9pt}td,th{border:1px solid #ddd;padding:4px;text-align:left}p:has(img){break-inside:avoid}'''
with tempfile.NamedTemporaryFile(mode='w',suffix='.html',dir=base,encoding='utf-8',delete=False) as f:
 f.write('<!doctype html><html lang="es"><meta charset="utf-8"><style>'+css+'</style><body>'+body+'</body></html>');path=Path(f.name)
try:
 with sync_playwright() as p:
  browser=p.chromium.launch(headless=True);page=browser.new_page();page.goto(path.as_uri());page.pdf(path=str(base/'manual-am7-borrador.pdf'),format='A4',print_background=True);browser.close()
finally:path.unlink(missing_ok=True)
