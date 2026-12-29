import {createServer} from 'node:http';
import {randomBytes} from 'node:crypto';
import {readFileSync,writeFileSync,renameSync} from 'node:fs';
import {cardData} from './progress.mjs';
import {report} from './report.mjs';
export {cardData};

const asset=file=>readFileSync(new URL(file,import.meta.url),'utf8');
const panel='../native-swarm/assets/panel/';
const styles='<style>'+asset(panel+'panel.css')+'\n'+asset('report.css')+'</style>';
const client=report.toString()+'\n'+asset('embedded.js')+'\n'+asset(panel+'panel.js')
  .replace('若服务已退出，请让 Codex 重新打开蜂群视窗。','请在当前对话中重新打开工作台。');

// Package the original graph, inspector, message filters, workflow and replay
// as one offline resource. Neither transport carries the private host URL.
function embedded(inline){
  return asset(panel+'index.html')
    .replace('<html ','<html data-embedded '+(inline?'data-mcp ':''))
    .replace(' · Codex',' · 联合协作')
    .replace('<link rel="stylesheet" href="panel.css">',()=>styles)
    .replace('<script src="panel.js" defer></script>','')
    .replace(/<section id="about"[^>]*>[\s\S]*?<\/section>/,
      '<section id="about" hidden class="info"><strong>本机只读工作台</strong> · <span id="checked"></span>'+
      '<p>显示当前批次的协作与交付摘要。如需查看正文、历史批次或暂停与续作，请在对话中说「在浏览器打开完整工作台」。</p>'+
      '<button id="closeAbout">收起</button><button hidden id="shutdown"></button></section>')
    .replace('</nav>','<button type="button" data-tab="delivery" aria-pressed="false"><span data-icon="verify"></span>交付</button></nav>')
    .replace('<div id="mapView"', '<section id="deliveryView" hidden></section><div id="mapView"')
    .replace('</body>',()=>'<script>'+client+'</script></body>');
}
const sidePage=embedded(false);
export const cardPage=embedded(true);

export function documentCard(card){
  return '<!doctype html><html lang="zh-CN"><meta charset="utf-8">'+
    '<meta name="viewport" content="width=device-width,initial-scale=1">'+
    '<meta name="referrer" content="no-referrer"><title>蜂群工作台</title>'+styles+
    '<body><main id="app"><header class="mast"><h1>蜂群工作台</h1><small>本机快照</small></header>'+
    report(card,true)+'</main></body></html>';
}

export function saveDocument(file,summary){
  const temp=file+'.'+randomBytes(8).toString('hex');
  writeFileSync(temp,documentCard(cardData(summary)),{flag:'wx',mode:0o600});
  renameSync(temp,file);
}

export async function sidePanel(snapshot,onRead=()=>{}){
  const prefix='/'+randomBytes(18).toString('hex')+'/';
  const peers=new Set();
  let address;
  const server=createServer((req,res)=>{
    if(req.headers.host!==address||req.method!=='GET'||![prefix,prefix+'snapshot',prefix+'events'].includes(req.url)){
      res.writeHead(404);res.end();return;
    }
    if(req.url===prefix+'events'){
      res.writeHead(200,{'Content-Type':'text/event-stream','Cache-Control':'no-store'});
      res.write(': connected\n\n');
      peers.add(res);
      res.on('close',()=>peers.delete(res));
      return;
    }
    const json=req.url!==prefix;
    let body;
    try{body=json?JSON.stringify(snapshot()):sidePage;}
    catch{res.writeHead(503);res.end();return;}
    if(json)onRead();
    res.writeHead(200,{'Content-Type':json?'application/json':'text/html;charset=utf-8',
      'Cache-Control':'no-store','Referrer-Policy':'no-referrer','X-Content-Type-Options':'nosniff',
      'Content-Security-Policy':"default-src 'none'; connect-src 'self'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; frame-ancestors 'none'"});
    res.end(body);
  });
  await new Promise((ok,fail)=>server.once('error',fail).listen(0,'127.0.0.1',ok));
  address='127.0.0.1:'+server.address().port;
  return {url:'http://'+address+prefix,
    notify(){for(const res of peers)res.write('data: update\n\n');},
    close(){for(const res of peers)res.end();server.close();server.closeAllConnections();}};
}
