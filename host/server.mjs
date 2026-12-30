import {createServer} from 'node:http';
import {randomBytes} from 'node:crypto';
import {readFileSync,realpathSync} from 'node:fs';
import {pathToFileURL,fileURLToPath} from 'node:url';
import {store} from './store.mjs';
import {summarize} from './metrics.mjs';
import {develop} from './code.mjs';
import {options,bounds} from './planner.mjs';
import {providers} from './providers.mjs';
import {startTeam} from './team.mjs';

const asset = path => readFileSync(new URL(path,import.meta.url),'utf8');
const panel = '../native-swarm/assets/panel/';
const pages = new Map([
  ['',asset('index.html')],['host.css',asset('host.css')],['host.js',asset('host.js')],
  ['panel/',asset(panel+'index.html').replace('<html ','<html data-federated ').replace(' · Codex',' · 联合协作')
    .replace(/<section id="about"[^>]*>[\s\S]*?<\/section>/,
      '<section id="about" hidden class="info">本机联合协作 · 仅显示本次分工、定向消息和交付。<span id="checked"></span><button id="closeAbout">收起</button><button hidden id="shutdown"></button></section>')],
  ['panel/panel.js',asset(panel+'panel.js').replace('等待本对话启动蜂群','等待派发任务')
    .replace('每 2 秒检查本机记录 · 可见性受事件落盘时间影响','实时同步 · 断线后定时刷新')],
  ['panel/panel.css',asset(panel+'panel.css')]
]);

export async function serve(runtime,file=':memory:',code,lead,onSave) {
  if(lead&&!runtime.list.some(p=>p.id===lead))throw Error('指定的主控不可用 · '+lead);
  const db=store(file);
  let current,origin,busy=false,closing=false;
  const compatible=state=>!!code&&state?.schema===4&&state.root===realpathSync.native(code.root)
    &&JSON.stringify(state.plan)===JSON.stringify(code.plan);
  const clients=new Set();
  function persist(state){
    db.save(state);
    if(onSave)onSave(state);
    for(const res of clients)res.write('data: '+state.run.sequence+'\n\n');
  }
  const latest=db.list().find(t=>t.status!=='archive');
  if(latest)current={run:db.read(latest.id).run};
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
    const [route,query]=req.url.slice(prefix.length).split('?');
    const selected=new URLSearchParams(query).get('id');
    try {
      if (req.method==='GET') {
        if (pages.has(route)) {
          const type=route.endsWith('.js')?'text/javascript':route.endsWith('.css')?'text/css':'text/html';
          res.writeHead(200,{'Content-Type':type+'; charset=utf-8'});
          return res.end(pages.get(route));
        }
        if (route==='providers') return json(runtime.list);
        if(route==='lead')return json(lead||code?.plan.team[0].id||null);
        if (route==='code-plan') return json(code?{
          root:code.root,goal:code.plan.goal,files:code.plan.scope||code.plan.files,change:code.plan.change,
          limits:code.plan.scope?bounds(code.plan):{min:2,max:2},
          providers:code.plan.team.map(p=>p.id)
        }:null);
        if (route==='events') {
          res.writeHead(200,{'Content-Type':'text/event-stream','Connection':'keep-alive'});
          res.write(': connected\n\n');
          clients.add(res);
          res.on('close',()=>clients.delete(res));
          return;
        }
        if(route==='history')return json(db.list());
        const entry=selected?db.read(selected):null;
        const view=selected?entry?.run:current?.run;
        if(route==='metrics')return view?json(summarize(view)):json({error:'没有可导出的批次'},404);
        if (route==='panel/state' && req.headers['x-swarm-view']==='1') {
          if (!view) return json({runs:[]});
          const {result,...run}=view;
          if(run.status==='paused')run.status='stop';
          return json({runs:[run]});
        }
        if (route==='status') {
          const {id,status='idle',result='',sessions={}}=view||{};
          const record=entry||(id&&db.read(id));
          const isCode=record?.kind==='code';
          const checks=isCode?record.checks.map(({sha,test,review})=>({
            sha,passed:test.passed,approved:review?.approved,suites:test.suites
          })):[];
          return json({id,status:entry?.archive?'archive':status,result,sessions,readOnly:isCode&&!compatible(record),
            graph:view?.graph,pending:isCode?Object.keys(record.pending||{}):[],phase:record?.phase,
            checks,running:current?.run.status==='running'});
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
      const prior=route==='resume'?db.read(data.id):null;
      if(code&&(route==='code'||(route==='resume'&&prior?.kind==='code'))){
        if(busy||closing||current?.run.status==='running')return json({error:'已有任务运行'},409);
        if(prior&&(!compatible(prior)||!['paused','failed'].includes(prior.run.status)))throw Error('原计划或仓库不匹配');
        const ctrl=new AbortController();
        const job={pause:()=>ctrl.abort(),cancel:()=>ctrl.abort(Error('cancel'))};
        const ready=Promise.withResolvers();
        busy=true;
        job.finished=develop(code.plan,runtime,state=>{
          job.run=state.run;
          persist(state);
          ready.resolve();
        },ctrl.signal,code.root,prior,prior?undefined:code.pauseAfter).catch(e=>{
          ready.reject(e);
          console.error(runtime.scrub(e.message,300));
        });
        try{
          await ready.promise;
          if(closing){job.pause();throw Error('服务正在关闭');}
          current=job;
          return json({id:job.run.id});
        }finally{busy=false;}
      }
      if (route==='start'||route==='resume') {
        if (busy||closing||current?.run.status==='running') return json({error:'请先结束当前批次'},409);
        busy=true;
        try {
          let checkpoint;
          if(route==='resume'){
            checkpoint=db.read(data.id);
            if(checkpoint?.kind==='code'||checkpoint?.archive||!['paused','failed'].includes(checkpoint?.run.status))throw Error('任务不可恢复');
            for(const spec of checkpoint.team)await runtime.probe(spec.id,spec.model);
          }
          if(closing)throw Error('服务正在关闭');
          current=startTeam(checkpoint||data,runtime,persist,checkpoint);
          current.finished.catch(()=>console.error('未能保存任务，请检查数据库与磁盘空间'));
          return json({id:current.run.id});
        } finally {busy=false;}
      }
      if (route==='cancel'||route==='pause') {
        if(current?.run.status!=='running'||data.id!==current.run.id)throw Error('当前批次已改变，请刷新');
        if(!current[route])throw Error('当前批次不支持此操作');
        current[route]();
        await current.finished;
        return json({});
      }
      json({},404);
    } catch(e) { json({error:runtime.scrub(e.message,240)},400); }
  });
  await new Promise((ok,fail)=>server.once('error',fail).listen(0,'127.0.0.1',ok));
  origin='http://127.0.0.1:'+server.address().port;
  return {url:origin+prefix,get finished(){return current?.finished;},snapshot:()=>current?.run.id?db.read(current.run.id):null,async close(){
    if(closing)return;
    closing=true;
    if(current?.run.status==='running')(current.pause||current.cancel)();
    server.close();
    for(const res of clients)res.end();
    server.closeAllConnections();
    try{await current?.finished;}finally{db.close();}
  }};
}

if (process.argv[1] && import.meta.url===pathToFileURL(process.argv[1]).href) {
  const opts=options(process.argv.slice(2));
  const code=opts.plan?opts:undefined;
  const host=await serve(await providers(),process.env.SWARM_DB ||
    fileURLToPath(new URL('../.swarm-local/tasks.sqlite',import.meta.url)),code,opts.lead);
  console.log('本机蜂群工作台（私有地址，请勿分享）\n'+host.url+'\nCtrl+C 停止');
  process.once('SIGINT',host.close);
  process.once('SIGTERM',host.close);
}
