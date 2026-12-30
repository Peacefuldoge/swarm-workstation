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
      '<p>仅显示当前批次的协作和交付摘要。请在原生对话中查询任务状态或继续已暂停的任务。</p>'+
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

export async function sidePanel(snapshot){
  const prefix='/'+randomBytes(18).toString('hex')+'/';
  const peers=new Set();
  const frames=new Map();
  let address,rendered=null;
  const server=createServer((req,res)=>{
    if(req.headers.host!==address||req.method!=='GET'||![prefix,prefix+'snapshot',prefix+'events',prefix+'rendered'].includes(req.url)){
      res.writeHead(404);res.end();return;
    }
    // One-time receipt for a *served* view. No client-provided status, URLs,
    // commands or task data are accepted. Keep this local to the panel process.
    if(req.url===prefix+'rendered'){
      const key=req.headers['x-swarm-frame'],frame=frames.get(key);
      const at=Date.now();
      if(!frame||at-frame.sent>10000){frames.delete(key);res.writeHead(404);res.end();return;}
      rendered={...frame.view,at};
      // A delayed receipt from another view must not rewind the last render.
      for(const token of frames.keys()){
        frames.delete(token);
        if(token===key)break;
      }
      res.writeHead(204,{'Cache-Control':'no-store'});res.end();return;
    }
    if(req.url===prefix+'events'){
      res.writeHead(200,{'Content-Type':'text/event-stream','Cache-Control':'no-store'});
      res.write(': connected\n\n');
      peers.add(res);
      res.on('close',()=>peers.delete(res));
      return;
    }
    const json=req.url!==prefix;
    let body,card;
    try{
      if(json)card=snapshot();
      body=json?JSON.stringify(card):sidePage;
    }
    catch{res.writeHead(503);res.end();return;}
    if(card?.run?.events?.length){
      const key=randomBytes(16).toString('hex');
      if(frames.size>=64)frames.delete(frames.keys().next().value);
      frames.set(key,{sent:Date.now(),view:{runId:card.run.id,phase:card.phase,
        status:card.status,events:card.run.events.length}});
      res.setHeader('X-Swarm-Frame',key);
    }
    res.writeHead(200,{'Content-Type':json?'application/json':'text/html;charset=utf-8',
      'Cache-Control':'no-store','Referrer-Policy':'no-referrer','X-Content-Type-Options':'nosniff',
      'Content-Security-Policy':"default-src 'none'; connect-src 'self'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; frame-ancestors 'none'"});
    res.end(body);
  });
  await new Promise((ok,fail)=>server.once('error',fail).listen(0,'127.0.0.1',ok));
  address='127.0.0.1:'+server.address().port;
  return {url:'http://'+address+prefix,
    rendered:()=>rendered&&{...rendered},
    notify(){for(const res of peers)res.write('data: update\n\n');},
    close(){for(const res of peers)res.end();server.close();server.closeAllConnections();}};
}
