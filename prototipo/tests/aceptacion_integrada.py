import hashlib, os, secrets, subprocess, sys, tempfile, time
from datetime import datetime, timezone
from pathlib import Path
import requests
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[2]; token=secrets.token_urlsafe(32); env=os.environ.copy(); env['WIFIAUDIT_API_TOKEN']=token
with tempfile.TemporaryDirectory() as tmp:
 env['WIFIAUDIT_DB_PATH']=str(Path(tmp)/'test.db'); flags=getattr(subprocess,'CREATE_NO_WINDOW',0)
 backend=subprocess.Popen([sys.executable,'-m','uvicorn','backend.app:create_app','--factory','--host','127.0.0.1','--port','8000'],cwd=root,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=flags)
 proxy=subprocess.Popen([sys.executable,'-m','scripts.serve_frontend'],cwd=root,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=flags)
 try:
  for _ in range(100):
   if backend.poll() is not None or proxy.poll() is not None: raise RuntimeError('Puerto ocupado o servicio no iniciado')
   try:
    if requests.get('http://127.0.0.1:8000/health',timeout=.3).ok and requests.get('http://127.0.0.1:8765/',timeout=.3).ok: break
   except requests.RequestException: time.sleep(.1)
  else: raise RuntimeError('Servicios no disponibles')
  api='http://127.0.0.1:8000/api/v1';headers={'Authorization':'Bearer '+token}
  with sync_playwright() as pw:
   browser=pw.chromium.launch();page=browser.new_page(accept_downloads=True);page.goto('http://127.0.0.1:8765/');page.get_by_text('No hay redes disponibles').wait_for()
   now=datetime.now(timezone.utc).isoformat()
   for i in (1,2):
    response=requests.post(api+'/networks',headers=headers,json={'assetId':f'lab-radio-0{i}','ssid':f'Laboratorio sintetico {i}','source':'synthetic','observedAt':now,'securityProtocol':'WPA2','cipher':'CCMP','channel':6,'signalPercent':74});response.raise_for_status()
   page.locator('[data-module="configuracion"]').click();page.get_by_role('button',name='Actualizar datos').click();page.locator('[data-module="inventario"]').click();page.get_by_text('Laboratorio sintetico 1').wait_for();page.get_by_text('74 %').first.wait_for()
   for i in (1,2):
    page.locator(f'[data-live="select"][data-id="lab-radio-0{i}"]').click();page.locator('#live-actor').fill('Operador sintetico');page.locator('#live-reason').fill('Evaluacion de prueba del laboratorio');page.locator('#live-consent').check();page.get_by_role('button',name='Registrar permiso').click();page.get_by_role('button',name='Evaluar con permiso registrado').click();page.get_by_text('Evaluación registrada por el backend.').wait_for();page.locator('[data-module="inventario"]').click()
   audits=requests.get(api+'/audits',headers=headers).json()['items'];assert len(audits)==2
   page.reload()
   page.locator('[data-module="auditorias"]').click()
   page.locator('.history-table [data-live="open-audit"]').first.wait_for()
   assert page.locator('.history-table [data-live="open-audit"]').count() == 2
   names=[]
   for audit in audits:
    page.locator(f'.history-table [data-live="open-audit"][data-id="{audit["id"]}"]').click()
    with page.expect_download() as info:
     page.get_by_role('button', name='Descargar log (JSON Lines)').click()
    download=info.value; content=Path(download.path()).read_text(encoding='utf-8');digest=hashlib.sha256(audit['id'].encode()).hexdigest();assert digest in download.suggested_filename and digest in content;names.append(download.suggested_filename)
   assert len(set(names))==2
   browser.close()
  print('OK: inventario vacio y con datos, autorizacion, evaluacion, historial tras recarga y dos informes; backend real temporal, datos sinteticos.')
 finally:
  proxy.terminate();backend.terminate();proxy.wait(timeout=10);backend.wait(timeout=10)
