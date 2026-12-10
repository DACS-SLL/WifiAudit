from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from playwright.sync_api import sync_playwright
import json, os
root = Path(__file__).resolve().parents[2]
os.chdir(root / 'prototipo')
class Handler(SimpleHTTPRequestHandler):
    def log_message(self, *args): pass
server = ThreadingHTTPServer(('127.0.0.1', 8765), Handler)
Thread(target=server.serve_forever, daemon=True).start()
alerts = [dict(assetId='lab-radio-01', radioRef='radio-012345abcdef', observedAt='2026-11-23T15:30:00Z', level='review', score=40, indicators=['Canal diferente'], explanation='Requiere revisión humana.', limitations=['Datos sintéticos; sin captura física validada.']), dict(assetId='lab-radio-02', radioRef='radio-abcdef123456', observedAt='2026-11-23T15:45:00Z', level='suspicious', score=75, indicators=['Configuración diferente'], explanation='Varios indicios para revisión.', limitations=['No confirma suplantación.'])]
try:
  with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    for name,width,height in [('escritorio',1440,1000),('movil',390,844)]:
      page = browser.new_page(viewport={'width':width,'height':height})
      mode = {'value':'data'}
      def route_handler(route):
        url=route.request.url
        if '/alerts?' in url:
          assert page.get_by_text('Consultando alertas de la API local…').count() == 1
          if mode['value']=='error': return route.fulfill(status=503, content_type='application/json', body=json.dumps({'error':{'code':'unavailable','message':'Servicio de alertas no disponible.'}}))
          if mode['value']=='loading': page.wait_for_timeout(300)
          from urllib.parse import parse_qs, urlparse
          asset=parse_qs(urlparse(url).query).get('assetId',[''])[0]
          items=[] if mode['value']=='empty' else [a for a in alerts if not asset or a['assetId']==asset]
          return route.fulfill(status=200, content_type='application/json', body=json.dumps({'items':items,'limit':100,'offset':0}))
        return route.fulfill(status=200, content_type='application/json', body=json.dumps({'items':[],'limit':100,'offset':0}))
      page.route('**/api/v1/**', route_handler)
      page.goto('http://127.0.0.1:8765/')
      if width < 560: page.locator('#toggle-sidebar').click()
      page.locator('[data-module="alertas"]').click()
      page.get_by_text('Indicio por comprobar', exact=True).wait_for()
      assert page.get_by_text('Varios indicios requieren revisión', exact=True).count()==1
      if width < 560: page.locator('#toggle-sidebar').click()
      assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
      out=root/'docs'/'manual'/'imagenes'; out.mkdir(exist_ok=True)
      page.screenshot(path=str(out/f'ep5-api-sintetica-{name}.png'),full_page=True)
      page.locator('#alert-asset').fill('lab-radio-01')
      page.get_by_role('button',name='Consultar alertas').click()
      page.get_by_text('Indicio por comprobar', exact=True).wait_for()
      assert page.get_by_text('Varios indicios requieren revisión', exact=True).count()==0
      mode['value']='empty'; page.get_by_role('button',name='Consultar alertas').click(); page.get_by_text('Sin alertas').wait_for()
      mode['value']='error'; page.get_by_role('button',name='Consultar alertas').click(); page.get_by_text('Servicio de alertas no disponible.').wait_for()
      page.close()
    browser.close()
  print('EP5: escritorio y móvil; niveles, filtro, vacío y error API simulado: OK')
finally: server.shutdown()
