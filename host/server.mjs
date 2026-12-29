import {createServer} from 'node:http';
import {randomBytes} from 'node:crypto';
import {readFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
import {providers} from './providers.mjs';
import {startTeam} from './team.mjs';

const asset = path => readFileSync(new URL(path,import.meta.url),'utf8');
const panel = '../native-swarm/assets/panel/';
const pages = new Map([
  ['',asset('index.html')],['host.css',asset('host.css')],['host.js',asset('host.js')],
  ['panel/',asset(panel+'index.html').replace(' · Codex',' · 联合协作')
    .replace(/<section id="about"[^>]*>[\s\S]*?<\/section>/,
      '<section id="about" hidden class="info">本机联合协作 · 仅显示本次分工、定向消息和交付。<span id="checked"></span><button id="closeAbout">收起</button><button hidden id="shutdown"></button></section>')],
  ['panel/panel.js',asset(panel+'panel.js').replace('等待本对话启动蜂群','等待派发任务')
    .replace('每 2 秒检查本机记录 · 可见性受事件落盘时间影响','每 2 秒同步本机协作事件')],
  ['panel/panel.css',asset(panel+'panel.css')]
]);

export async function serve(runtime) {
  let current,origin;
  const prefix='/'+randomBytes(24).toString('hex')+'/';
  const server=createServer(async(req,res)=>{
    res.setHeader('Cache-Control','no-store');
    res.setHeader('Referrer-Policy','no-referrer');
    res.setHeader('X-Content-Type-Options','nosniff');
    res.setHeader('Content-Security-Policy',"default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'self'; base-uri 'none'; form-action 'none'");
    const json=(data,status=200)=>{
      res.writeHead(status,{'Content-Type':'application/json; charset=utf-8'});
      res.end(JSON.stringify(data));
    };
    if ('http://'+req.headers.host!==origin || !req.url.startsWith(prefix) ||
        (req.headers.origin && req.headers.origin!==origin)) return json({},403);
    const route=req.url.slice(prefix.length);
    try {
      if (req.method==='GET') {
        if (pages.has(route)) {
          const type=route.endsWith('.js')?'text/javascript':route.endsWith('.css')?'text/css':'text/html';
          res.writeHead(200,{'Content-Type':type+'; charset=utf-8'});
          return res.end(pages.get(route));
        }
        if (route==='providers') return json(runtime.list);
        if (route==='panel/state' && req.headers['x-swarm-view']==='1') {
          if (!current) return json({runs:[]});
          const {result,...run}=current.run;
          return json({runs:[run]});
        }
        if (route==='status') {
          const {status='idle',result=''}=current?.run||{};
          return json({status,result});
        }
      }
      if (req.method!=='POST' || req.headers.origin!==origin ||
          req.headers['content-type']!=='application/json') return json({},403);
      let body='';
      req.setEncoding('utf8');
      for await (const part of req) {
        body+=part;
        if (body.length>16000) return json({},413);
      }
      const data=JSON.parse(body);
      if (route==='probe') return json(await runtime.probe(data.id,data.model));
      if (route==='start') {
        if (current?.run.status==='running') return json({error:'请先结束当前批次'},409);
        current=startTeam(data,runtime);
        return json({id:current.run.id});
      }
      if (route==='cancel') { current?.cancel(); return json({}); }
      json({},404);
    } catch(e) { json({error:runtime.scrub(e.message,240)},400); }
  });
  await new Promise((ok,fail)=>server.once('error',fail).listen(0,'127.0.0.1',ok));
  origin='http://127.0.0.1:'+server.address().port;
  return {url:origin+prefix,close(){current?.cancel();server.close();server.closeAllConnections();}};
}

if (process.argv[1] && import.meta.url===pathToFileURL(process.argv[1]).href) {
  const host=await serve(await providers());
  console.log('本机蜂群工作台（私有地址，请勿分享）\n'+host.url+'\nCtrl+C 停止');
  process.once('SIGINT',host.close);
  process.once('SIGTERM',host.close);
}
