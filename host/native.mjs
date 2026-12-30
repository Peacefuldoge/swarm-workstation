import {parseArgs} from 'node:util';
import {fileURLToPath,pathToFileURL} from 'node:url';
import {createHash} from 'node:crypto';
import {isAbsolute,join,dirname,relative,sep} from 'node:path';
import {realpathSync,statSync,existsSync} from 'node:fs';
import {cardPage,sidePanel,cardData} from './card.mjs';
import {visual,progress} from './progress.mjs';
import {setTimeout as sleep} from 'node:timers/promises';
import {serve} from './server.mjs';
import {delivery,providers,load,bridge as bridgeHome} from './providers.mjs';
import {refreshable} from './refresh.mjs';
import {graph,bounds} from './planner.mjs';
import {store} from './store.mjs';
import {DatabaseSync} from 'node:sqlite';

export const harnesses=['deepseek','antigravity','codex'];
// Some MCP clients filter KEY_* variables but retain Git's indexed count.
// Preserve every complete pair, never combine keys with a different value.
export function repairGitEnv(env){
  const count=Number(env.GIT_CONFIG_COUNT);
  if(!Number.isInteger(count)||count<1||count>1024)return;
  let next=0;
  for(let i=0;i<count;i++){
    const key=env['GIT_CONFIG_KEY_'+i],value=env['GIT_CONFIG_VALUE_'+i];
    if(key!==undefined&&value!==undefined){
      env['GIT_CONFIG_KEY_'+next]=key;
      env['GIT_CONFIG_VALUE_'+next++]=value;
    }
  }
  for(let i=next;i<count;i++){
    delete env['GIT_CONFIG_KEY_'+i];
    delete env['GIT_CONFIG_VALUE_'+i];
  }
  env.GIT_CONFIG_COUNT=String(next);
}
export function binding(args){
  const {values:v,positionals:[lead,...rest]}=parseArgs({args,allowPositionals:true,options:{
    root:{type:'string'},scope:{type:'string',multiple:true},'max-members':{type:'string'},
    'no-open':{type:'boolean'},registered:{type:'boolean'},'allow-dir':{type:'string',multiple:true}
  }});
  if(!harnesses.includes(lead)||rest.length)throw Error('请选择 deepseek、antigravity 或 codex');
  if(v.root&&v['allow-dir'])throw Error('固定仓库和自动识别不可同时启用');
  const allowed=v['allow-dir']?.map(p=>{
    const dir=realpathSync.native(p);
    if(!statSync(dir).isDirectory()||dir===dirname(dir))throw Error('请指定项目目录，不能授权整块磁盘');
    return dir;
  });
  const root=realpathSync.native(v.root||process.cwd()),scope=v.scope||['.'];
  const {max}=bounds({maxMembers:Number(v['max-members']??4)});
  const key=createHash('sha256').update(JSON.stringify([root,scope,lead,max])).digest('hex').slice(0,24);
  const file=join(fileURLToPath(new URL('../.swarm-local/',import.meta.url)),'chat-'+key+'.sqlite');
  return {root,scope,lead,max,file,allowed,quiet:!!v['no-open'],registered:v.registered};
}

export function panelAction(lead){
  const open={
    codex:'Immediately open sideUrl in this conversation’s native browser using open_in_codex (target browser, placement right). A queued reply is not a loaded panel. Check the in-app browser in THIS thread via cua_repl. If absent, create a visible tab with cua.createBrowserTab("iab",sideUrl,{visible:true}). Verify 蜂群工作台 and 已连接 during work and 交付 when finished. Keep the tab visible.',
    antigravity:'Immediately open sideUrl in this conversation’s Antigravity native browser panel using your built-in browser tool. Keep it open during work and confirm the dashboard loads.',
    deepseek:'The Workstation sidebar plugin opens sideUrl automatically in this DeepSeek conversation. Leave the built-in tab open. No browser action is required.'
  };
  return open[lead]+' Never launch a system browser, use shell commands or publish the URL. Poll swarm_status until finished. Report missing native support honestly.';
}

export async function controls(config,rt){
  const {root,lead,file,scope,max}=config;
  const bridge=await delivery();
  const available=rt.list.map(p=>p.id);
  const workers=harnesses.filter(p=>p!==lead&&available.includes(p));
  const team=[lead,...workers].map(id=>id==='deepseek'?
    {id,model:process.env.SWARM_DSH_MODEL||'["deepseek-account","deepseek-flash"]'}:{id});
  let host,index,read=[],busy=false,ownId,closing;
  const panels=new Map();
  function panelState(id=ownId){
    const active=host?.snapshot();
    if(active&&(!id||id===active.run.id))return active;
    // Another MCP session may own this scheduler. Viewing a run must never
    // acquire its owner lock or perform interrupted-task recovery.
    if(file===':memory:'||!existsSync(file))return;
    const db=new DatabaseSync(file,{readOnly:true});
    try{
      const row=id?db.prepare('SELECT data FROM tasks WHERE id=?').get(id):
        db.prepare('SELECT data FROM tasks ORDER BY rowid DESC LIMIT 1').get();
      if(!row)return;
      const state=JSON.parse(row.data);
      if(state.kind==='code'&&state.root===root&&state.plan.team[0].id===lead)return state;
    }finally{db.close();}
  }
  async function show(result){
    const {id}=result;
    try{
      // A second conversation must not retarget an already open webview.
      if(!panels.has(id)){
        if(panels.size>=8){
          const oldest=panels.keys().next().value;
          panels.get(oldest).then(p=>p.close(),()=>{});
          panels.delete(oldest);
        }
        panels.set(id,sidePanel(()=>cardData(summary(panelState(id)))));
      }
      const panel=await panels.get(id);
      return {...result,sideUrl:panel.url,autoOpen:'native',panelAction:panelAction(lead)};
    }catch{
      panels.delete(id);
      return {...result,panelError:'面板暂不可用，请用 swarm_panel side 重试，勿重复启动任务'};
    }
  }
  const error=e=>rt.scrub(e.message||String(e),400);
  function archived(id){
    const db=store(file);
    try{return db.read(id||db.list()[0]?.id);}finally{db.close();}
  }
  function summary(s){
    if(!s)return {status:'idle'};
    // Symbol survives object spreads but stays out of tool text and JSON logs.
    return {[visual]:progress(s),id:s.run.id,status:s.run.status,phase:s.phase,lead,graph:s.run.graph,
      pending:Object.keys(s.pending||{}),commits:s.commits,branch:s.target,result:s.run.result,
      checks:(s.checks||[]).map(c=>({sha:c.sha,passed:c.test.passed,suites:c.test.suites,approved:c.review?.approved,
        issues:c.review?.issues.slice(0,8).map(i=>({file:i.file,reason:rt.scrub(i.reason,320)}))}))};
  }
  function preview(state){
    panels.get(state.run.id)?.then(p=>p.notify(),()=>{});
  }
  async function release(){
    const previous=host;
    host=null;
    if(previous)closing=previous.close();
    await closing;
  }
  async function launch(input,id){
    if(busy||host?.snapshot()?.run.status==='running')throw Error('已有批次运行，请查询 swarm_status');
    busy=true;
    try{
      let plan;
      if(id){
        await release();
        const prior=archived(id);
        if(!prior||prior.kind!=='code'||!prior.plan.native||prior.root!==root||
           prior.plan.team[0].id!==lead||JSON.stringify(prior.plan.scope)!==JSON.stringify(scope)||
           prior.plan.maxMembers>max||!['paused','failed'].includes(prior.run.status))
          throw Error('没有匹配的可续作任务');
        plan=prior.plan;
      }else{
        if(!index)throw Error('请先调用 swarm_explore');
        if(!workers.length||!available.includes(lead))throw Error('需要可用的主控和至少一个其他客户端');
        const {goal,jobs,tests,maxMembers=max}=input;
        if(maxMembers>max)throw Error('超过本机人数上限');
        if(!!jobs!==!!tests)throw Error('请同时提供 jobs 和 tests，或都省略');
        plan={goal,scope,team,maxMembers,native:{base:index.base,read,jobs,tests}};
        if(jobs)graph(plan.native,plan,bridge);
        if((await bridge.explore(root,scope)).base!==index.base)throw Error('仓库已改变，请重新探索');
        await release();
      }
      host=await serve(rt,file,{plan,root},undefined,preview);
      const response=await fetch(host.url+(id?'resume':'code'),{method:'POST',
        headers:{origin:new URL(host.url).origin,'content-type':'application/json'},
        body:JSON.stringify(id?{id}:{})});
      const body=await response.json();
      if(!response.ok)throw Error(body.error);
      index=null;
      ownId=body.id;
      const result=summary(host.snapshot());
      // Release the scheduler lock on completion, even when this desktop
      // keeps its stdio process and the read-only panel alive indefinitely.
      const owner=host;
      if(file!==':memory:')owner.finished.then(async()=>{
        if(host===owner)await release();
      }).catch(e=>console.error(error(e)));
      return config.quiet?{...result,autoOpen:'disabled'}:await show(result);
    }catch(e){
      if(host&&host.snapshot()?.run.status!=='running')await release();
      throw e;
    }finally{busy=false;}
  }
  return {
    error,
    registered:config.registered,
    verify(project){
      if(config.registered&&(!isAbsolute(project||'')||realpathSync.native(project)!==root))
        throw Error('当前项目与注册的 Git 根目录不匹配，请在目标项目重新注册');
    },
    async explore({read:selection}){
      if(!selection||!index){index=await bridge.explore(root,scope);read=[];}
      const chosen=[...new Set([...read,...(selection||[])])];
      const sources=await index.read(chosen);
      read=chosen;
      return {project:root,base:index.base,lead,workers,scope,maxMembers:max,
        ...(selection?{sources}:{index:index.index,truncated:index.truncated})};
    },
    start:input=>launch(input),
    resume:({id})=>launch(null,id),
    async status({waitSeconds=0}){
      const until=Date.now()+waitSeconds*1000;
      let s;
      try{s=host||ownId?panelState():archived();}
      catch(e){if(e.errcode!==5)throw e;s=panelState();}
      while(s?.run.status==='running'&&Date.now()<until){
        await sleep(400);
        s=panelState();
      }
      const result=summary(s);
      const viewer=await panels.get(result.id)?.catch(()=>null);
      const frame=viewer?.rendered();
      if(frame&&frame.runId===result.id)result.panel=frame;
      return result;
    },
    async panel({view='inline'}={}){
      if(!['inline','side'].includes(view))throw Error('仅支持原生面板 side 或 inline');
      const state=panelState();
      if(!state)throw Error('当前仓库尚无蜂群记录');
      const result=summary(state);
      return view==='side'?show(result):result;
    },
    active:()=>busy||host?.snapshot()?.run.status==='running',
    async close(){
      await Promise.allSettled([...panels.values()].map(async p=>(await p).close()));
      panels.clear();
      await release();
    }
  };
}

const within=(parent,path)=>{
  const rel=relative(parent,path);
  return rel!=='..'&&!rel.startsWith('..'+sep)&&!isAbsolute(rel);
};
export function projectRoot(allowed,project,roots=[]){
  const permitted=p=>allowed.some(a=>within(a,p));
  function local(path){
    if(!isAbsolute(path)||/^[/\\]{2}/.test(path))throw Error('需要本地绝对路径');
    const dir=realpathSync.native(path);
    if(!statSync(dir).isDirectory()||!permitted(dir))throw Error('项目不在已授权的开发目录内');
    return dir;
  }
  function git(dir){
    while(permitted(dir)){
      if(existsSync(join(dir,'.git')))return dir;
      dir=dirname(dir);
    }
    throw Error('工作区不是已授权的 Git 仓库');
  }
  const workspaces=[];
  for(const uri of roots){
    try{
      const u=new URL(uri);
      if(u.protocol==='file:'&&!u.host)workspaces.push(local(fileURLToPath(u)));
    }catch{/* Reject untrusted or non-local roots. */}
  }
  if(roots.length&&!workspaces.length)throw Error('客户端没有提供已授权的本地工作区');
  if(!project){
    if(workspaces.length!==1)throw Error('请从当前对话工作区取得项目绝对路径并传入 project，不能猜测或使用上个项目');
    return git(workspaces[0]);
  }
  const root=git(local(project));
  if(workspaces.length&&!workspaces.some(w=>within(w,root)||within(root,w)))
    throw Error('项目与客户端工作区不匹配');
  return root;
}

export async function router(config,rt){
  const sessions=new Map();
  return {
    registered:config.registered,dynamic:!!config.allowed,cardPage,cardData,
    error:e=>rt.scrub(e.message||String(e),400),
    async invoke(name,input,roots){
      const root=config.allowed?projectRoot(config.allowed,input.project,roots):config.root;
      const scoped=config.allowed?binding([config.lead,'--registered','--root',root,'--max-members',String(config.max),
        ...config.scope.flatMap(s=>['--scope',s])]):config;
      scoped.quiet=config.quiet;
      if(!sessions.has(root))sessions.set(root,controls(scoped,rt));
      const api=await sessions.get(root);
      api.verify(config.allowed?root:input.project);
      const result=await api[name](input);
      return {...result,project:root};
    },
    active:async()=> (await Promise.all([...sessions.values()].map(async p=>(await p).active()))).some(Boolean),
    close:()=>Promise.allSettled([...sessions.values()].map(async p=>(await p).close()))
  };
}

export async function makeRouter(config){return router(config,await providers());}

if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href){
  // stdout belongs exclusively to the MCP transport.
  console.log=console.error;
  repairGitEnv(process.env);
  if(process.platform==='win32')process.env.SWARM_TEST_TMPDIR??=
    fileURLToPath(new URL('../.swarm-local/runner-temp',import.meta.url));
  const {serveWorkstation}=await load('native');
  const config=binding(process.argv.slice(2));
  const initial=await makeRouter(config);
  const api=config.registered?refreshable(initial,bridgeHome,config):initial;
  const close=()=>api.close().finally(()=>process.exit(0));
  process.stdin.once('end',close);
  process.once('SIGINT',close);
  process.once('SIGTERM',close);
  await serveWorkstation(api);
}
