import {parseArgs} from 'node:util';
import {fileURLToPath,pathToFileURL} from 'node:url';
import {createHash} from 'node:crypto';
import {spawn} from 'node:child_process';
import {isAbsolute,join} from 'node:path';
import {realpathSync} from 'node:fs';
import {setTimeout as sleep} from 'node:timers/promises';
import {serve} from './server.mjs';
import {delivery,providers,load} from './providers.mjs';
import {graph,bounds} from './planner.mjs';
import {store} from './store.mjs';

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
    'no-open':{type:'boolean'},registered:{type:'boolean'}
  }});
  if(!harnesses.includes(lead)||rest.length)throw Error('请选择 deepseek、antigravity 或 codex');
  const root=realpathSync(v.root||process.cwd()),scope=v.scope||['.'];
  const {max}=bounds({maxMembers:Number(v['max-members']??4)});
  const key=createHash('sha256').update(JSON.stringify([root,scope,lead,max])).digest('hex').slice(0,24);
  const file=join(fileURLToPath(new URL('../.swarm-local/',import.meta.url)),'chat-'+key+'.sqlite');
  return {root,scope,lead,max,file,auto:!v['no-open'],registered:v.registered};
}

async function openLocal(url){
  const [cmd,...args]=process.platform==='win32'?[join(process.env.SystemRoot,'explorer.exe'),url]:
    process.platform==='darwin'?['open',url]:['xdg-open',url];
  await new Promise((ok,fail)=>{
    const child=spawn(cmd,args,{shell:false,windowsHide:true,stdio:'ignore'});
    child.on('error',fail).once('spawn',()=>{child.unref();ok();});
  });
}

export async function controls(config,rt,open=openLocal){
  const {root,lead,file,scope,max,auto}=config;
  const bridge=await delivery();
  const available=rt.list.map(p=>p.id);
  const workers=harnesses.filter(p=>p!==lead&&available.includes(p));
  const team=[lead,...workers].map(id=>id==='deepseek'?
    {id,model:process.env.SWARM_DSH_MODEL||'["deepseek-account","deepseek-flash"]'}:{id});
  let host,index,read=[],busy=false;
  const error=e=>rt.scrub(e.message||String(e),400);
  function archived(id){
    const db=store(file);
    try{return db.read(id||db.list()[0]?.id);}finally{db.close();}
  }
  function summary(s){
    if(!s)return {status:'idle'};
    return {id:s.run.id,status:s.run.status,phase:s.phase,lead,graph:s.run.graph,
      pending:Object.keys(s.pending||{}),commits:s.commits,branch:s.target,result:s.run.result,
      checks:s.checks.map(c=>({sha:c.sha,passed:c.test.passed,suites:c.test.suites,approved:c.review?.approved,
        issues:c.review?.issues.slice(0,8).map(i=>({file:i.file,reason:rt.scrub(i.reason,320)}))}))};
  }
  async function launch(input,id){
    if(busy||host?.snapshot()?.run.status==='running')throw Error('已有批次运行，请查询 swarm_status');
    busy=true;
    try{
      let plan;
      if(id){
        if(host){await host.close();host=null;}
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
        if(host){await host.close();host=null;}
      }
      host=await serve(rt,file,{plan,root});
      const response=await fetch(host.url+(id?'resume':'code'),{method:'POST',
        headers:{origin:new URL(host.url).origin,'content-type':'application/json'},
        body:JSON.stringify(id?{id}:{})});
      const body=await response.json();
      if(!response.ok)throw Error(body.error);
      index=null;
      const opened=auto&&await open(host.url).then(()=>true,()=>false);
      return {...summary(host.snapshot()),opened};
    }finally{busy=false;}
  }
  return {
    error,
    registered:config.registered,
    verify(project){
      if(config.registered&&(!isAbsolute(project||'')||realpathSync(project)!==root))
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
      let s=host?host.snapshot():archived();
      while(s?.run.status==='running'&&Date.now()<until&&host){
        await sleep(400);
        s=host?.snapshot();
      }
      return summary(s);
    },
    async panel(){
      if(!host){
        if(busy)throw Error('正在启动工作台');
        const latest=archived();
        if(!latest)throw Error('当前仓库尚无蜂群记录');
        busy=true;
        try{host=await serve(rt,file,{plan:latest.plan,root});}finally{busy=false;}
      }
      await open(host.url);
      return {opened:true};
    },
    close:async()=>{await host?.close();}
  };
}

if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href){
  // stdout belongs exclusively to the MCP transport.
  console.log=console.error;
  repairGitEnv(process.env);
  const {serveWorkstation}=await load('native');
  const api=await controls(binding(process.argv.slice(2)),await providers());
  const close=()=>api.close().finally(()=>process.exit(0));
  process.stdin.once('end',close);
  process.once('SIGINT',close);
  process.once('SIGTERM',close);
  await serveWorkstation(api);
}
