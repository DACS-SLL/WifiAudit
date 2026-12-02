const assert = require('node:assert/strict'), fs = require('node:fs'), vm = require('node:vm'), path = require('node:path');
const source = fs.readFileSync(path.join(__dirname, '..', 'api.js'), 'utf8');
const calls=[]; let fail=false;
const entry={assetId:'lab & 1',radioRef:'radio-012345abcdef',observedAt:'2026-11-23T15:30:00Z',level:'review',score:40,indicators:['Canal'],explanation:'Revisar',limitations:['Sin captura']};
const context={window:{location:{hostname:'127.0.0.1',port:'8765',protocol:'http:'}},fetch:async url=>{calls.push(url);return fail?{ok:false,status:503,json:async()=>({error:{message:'No disponible'}})}:{ok:true,status:200,json:async()=>({items:[entry]})}},structuredClone};
vm.runInNewContext(source,context);
(async()=>{const api=context.window.WifiAuditApi; assert.equal((await api.listAlerts('lab & 1'))[0].radioRef,entry.radioRef);assert.match(calls[0],/assetId=lab%20%26%201/); fail=true; await assert.rejects(api.listAlerts(),/No disponible/); console.log('Contrato EP5: filtro codificado y error API correctos.');})().catch(e=>{console.error(e);process.exitCode=1});
