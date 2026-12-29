import {createServer} from 'node:http';
import {randomBytes} from 'node:crypto';
import {writeFileSync,renameSync} from 'node:fs';

// No prompts, file contents, control URLs or model output in the read-only view.
export function cardData(s){
  return {status:s.status,phase:s.phase,lead:s.lead,commits:s.commits?.length||0,
    nodes:(s.graph||[]).map(n=>({id:n.id,provider:n.provider,after:n.dependsOn,
      waiting:s.pending?.includes(n.id),count:n.files.length})),
    checks:(s.checks||[]).map(c=>({sha:c.sha.slice(0,8),passed:c.passed,approved:c.approved}))};
}

// DeepSeek's document tab can follow a local HTML file. No script, iframe,
// control URL, prompt or credentials are needed for this renderer.
export function documentCard(card){
  const esc=x=>String(x).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;');
  const line=(a,b,c,wait)=>'<div class="row"><b class="'+(wait?'wait':'')+'">'+esc(a)+
    '</b>'+esc(b)+'<span>'+esc(c)+'</span></div>';
  const jobs=card.nodes.map(n=>line((n.after.join(' + ')||'主控')+' → '+n.id,n.provider+' · '+n.count+' 个文件',
    n.waiting?'待交付':'已交付',n.waiting)).join('');
  const checks=card.checks.map(c=>line(c.sha,c.passed?'测试通过':'测试失败',
    c.approved===undefined?'待审':c.approved?'审查通过':'退回',!c.approved)).join('');
  const status=({running:'协作中',paused:'已暂停',done:'已合并',failed:'失败',stop:'已取消'})[card.status]||'待命';
  return cardPage.split('<header>')[0]+'<header><h1>蜂群工作台</h1>'+esc(card.lead)+' · '+status+
    ' · '+card.commits+' 次提交</header><section>'+jobs+'</section>'+checks+
    '<small>只读进度 · 工作台在每次保存后更新此文件</small></html>';
}

export function saveDocument(file,summary){
  const temp=file+'.'+randomBytes(8).toString('hex');
  writeFileSync(temp,documentCard(cardData(summary)),{flag:'wx',mode:0o600});
  renameSync(temp,file);
}
export const cardPage=`<!doctype html>
<html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>蜂群协作进度</title>
<style>
:root{font:14px/1.6 system-ui;color-scheme:light dark}
body{max-width:610px;margin:auto;padding:18px}
header,section{border-bottom:1px solid #8498a54a;padding:12px 0}
h1{margin:0 0 4px;font-size:19px}
small{opacity:.75}
.row{display:flex;gap:10px;align-items:center;padding:9px 0;flex-wrap:wrap}
b{background:#16967d23;color:light-dark(#086958,#7ce3cc);padding:4px 9px;border-radius:6px}
.wait{background:#dca55022;color:light-dark(#89530a,#ffca80)}
span{margin-left:auto}
</style>
<header><h1>蜂群工作台</h1><div id="state">连接中…</div></header>
<section id="jobs"></section><div id="checks"></div>
<small>只读视图 · 在原生对话中管理任务</small>
<script>
const el=id=>document.getElementById(id);
function row(group,label,detail,result,wait){
 const line=document.createElement('div'),tag=document.createElement('b'),value=document.createElement('span');
 line.className='row';tag.textContent=label;tag.className=wait?'wait':'';
 value.textContent=result;line.append(tag,document.createTextNode(detail),value);el(group).append(line);
}
function draw(data){
 const d=data?.card||data;
 if(!d?.status)return;
 el('state').textContent=[d.lead,({running:'协作中',paused:'已暂停',done:'已合并',failed:'失败',stop:'已取消',idle:'待命'})[d.status]||d.status,d.phase,d.commits+' 次提交'].filter(Boolean).join(' · ');
 el('jobs').replaceChildren();el('checks').replaceChildren();
 for(const n of d.nodes)row('jobs',(n.after.join(' + ')||'主控')+' → '+n.id,n.provider+' · '+n.count+' 个文件',n.waiting?'待交付':'已交付',n.waiting);
 for(const c of d.checks)row('checks',c.sha,c.passed?'测试通过':'测试失败',c.approved===undefined?'待审':c.approved?'审查通过':'退回',!c.approved);
}
if(window.parent===window){
 async function refresh(){try{draw(await (await fetch('snapshot',{cache:'no-store'})).json())}catch{el('state').textContent='连接中断，请重新打开工作台'}}
 refresh();setInterval(refresh,2200);
}else{
 let host,project,serial=1;
 const send=(method,params,id)=>parent.postMessage({jsonrpc:'2.0',method,params,id},'*');
 addEventListener('message',ev=>{
   if(ev.source!==parent||ev.data?.jsonrpc!=='2.0')return;
   const m=ev.data;
   if(m.id===1&&m.result){host=true;send('ui/notifications/initialized',{});return;}
   const d=m.method==='ui/notifications/tool-result'?m.params?.structuredContent:m.result?.structuredContent;
   if(d?.card){project=d.project;draw(d.card);send('ui/notifications/size-changed',{height:document.body.scrollHeight+36});}
 });
 send('ui/initialize',{appInfo:{name:'workstation',version:'0.6.0'},appCapabilities:{},protocolVersion:'2026-01-26'},1);
 setInterval(()=>{if(host&&project)send('tools/call',{name:'swarm_status',arguments:{project}},++serial)},5000);
}
</script></html>`;

export async function sidePanel(snapshot){
  const prefix='/'+randomBytes(18).toString('hex')+'/';
  let address;
  const server=createServer((req,res)=>{
    if(req.headers.host!==address||req.method!=='GET'||![prefix,prefix+'snapshot'].includes(req.url)){
      res.writeHead(404);res.end();return;
    }
    const json=req.url!==prefix;
    res.writeHead(200,{'Content-Type':json?'application/json':'text/html;charset=utf-8',
      'Cache-Control':'no-store','Referrer-Policy':'no-referrer','X-Content-Type-Options':'nosniff',
      'Content-Security-Policy':"default-src 'none'; connect-src 'self'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; frame-ancestors 'none'"});
    res.end(json?JSON.stringify(snapshot()):cardPage);
  });
  await new Promise((ok,fail)=>server.once('error',fail).listen(0,'127.0.0.1',ok));
  address='127.0.0.1:'+server.address().port;
  return {url:'http://'+address+prefix,close(){server.close();server.closeAllConnections();}};
}
