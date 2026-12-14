import os, sys, time, tempfile, subprocess, secrets
from pathlib import Path
from datetime import datetime, timezone
import requests
from playwright.sync_api import sync_playwright
root=Path.cwd(); token=secrets.token_urlsafe(32); env=os.environ.copy(); env['WIFIAUDIT_API_TOKEN']=token
with tempfile.TemporaryDirectory() as temp:
 env['WIFIAUDIT_DB_PATH']=str(Path(temp)/'test.db')
 flags=getattr(subprocess,'CREATE_NO_WINDOW',0)
 backend=subprocess.Popen([sys.executable,'-m','uvicorn','backend.app:create_app','--factory','--host','127.0.0.1','--port','8000'],cwd=root,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=flags)
 proxy=subprocess.Popen([sys.executable,'-m','scripts.serve_frontend'],cwd=root,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=flags)
 try:
  for _ in range(80):
   try:
    if backend.poll() is not None or proxy.poll() is not None: raise RuntimeError('Puerto ocupado o error al iniciar los servicios de prueba')
    if requests.get('http://127.0.0.1:8000/health',timeout=0.3).ok and requests.get('http://127.0.0.1:8765/',timeout=0.3).ok: break
   except requests.RequestException: time.sleep(.1)
  else: raise RuntimeError('No arrancó backend/proxy de prueba')
  url='http://127.0.0.1:8000/api/v1'; headers={'Authorization':'Bearer '+token}; now=datetime.now(timezone.utc).isoformat()
  for i,level in enumerate(['review','suspicious'],1):
   asset=f'lab-radio-0{i}'
   r=requests.post(url+'/networks',headers=headers,json={'assetId':asset,'ssid':'Laboratorio sintetico','source':'synthetic','observedAt':now}); r.raise_for_status()
   r=requests.post(url+'/authorizations',headers=headers,json={'assetId':asset,'confirmed':True,'actorName':'Prueba sintetica','scope':'passiveDiscovery','validForMinutes':60});r.raise_for_status(); permission=r.json()['id']
   r=requests.post(url+'/alerts',headers=headers,json={'assetId':asset,'passiveAuthorizationId':permission,'observedAt':now,'level':level,'score':40 if i==1 else 75,'radioRef':f'radio-{i:012x}','indicators':['unknownRadioForAuthorizedSsid'],'explanation':'Indicio sintetico para revision.','limitations':['No confirma suplantacion.']});r.raise_for_status()
  with sync_playwright() as p:
   b=p.chromium.launch(headless=True); page=b.new_page(viewport={'width':1280,'height':900});page.goto('http://127.0.0.1:8765/');page.locator('[data-module="alertas"]').click();page.get_by_text('Indicio por comprobar', exact=True).wait_for(); assert page.get_by_text('Varios indicios requieren revisión', exact=True).count()==1
   page.locator('#alert-asset').fill('lab-radio-01');page.get_by_role('button',name='Consultar alertas').click();page.get_by_text('Indicio por comprobar', exact=True).wait_for();assert page.get_by_text('Varios indicios requieren revisión', exact=True).count()==0
   b.close()
  print('Integración real navegador -> proxy -> backend temporal: niveles y filtro correctos; datos sintéticos.')
 finally:
  proxy.terminate();backend.terminate();proxy.wait(timeout=10);backend.wait(timeout=10)
