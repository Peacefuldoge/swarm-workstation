import {parseArgs} from 'node:util';
import {readFileSync} from 'node:fs';

export function options(args){
  const {values,positionals}=parseArgs({args,allowPositionals:true,options:{
    lead:{type:'string'},'max-members':{type:'string'},'pause-after':{type:'string'},
    'plan-only':{type:'boolean'},code:{type:'string'},apply:{type:'string'},resume:{type:'string'}
  }});
  const file=values.apply||values.code;
  if(values.resume){
    if(file||positionals.length||values.lead||values['max-members'])throw Error('续作使用原有计划和仓库');
    return {resume:values.resume};
  }
  if(!file)return {lead:values.lead};
  const plan=JSON.parse(readFileSync(file,'utf8').replace(/^\uFEFF/,''));
  if(values.lead){
    const i=plan.team.findIndex(p=>p.id===values.lead);
    if(i<0)throw Error('主控不在计划名单内');
    const first=plan.team[0],chosen=plan.team[i];
    plan.team[i]={...first,role:chosen.role};
    plan.team[0]={...chosen,role:first.role};
  }
  if(values['max-members']!==undefined)plan.maxMembers=Number(values['max-members']);
  const pauseAfter=values['plan-only']?'plan':values['pause-after'];
  if(pauseAfter&&!['plan','work','test','review'].includes(pauseAfter))throw Error('无效暂停阶段');
  return {plan,root:positionals[0]||process.cwd(),pauseAfter};
}

export function bounds(plan){
  const max=plan.maxMembers??4,min=plan.minMembers??1;
  if(!Number.isInteger(min)||!Number.isInteger(max)||min<1||min>max||max>8)
    throw Error('成员数必须在 1–8 之间且下限不能超过上限');
  return {min,max};
}
export function graph(raw,plan,bridge){
  const {min,max}=bounds(plan);
  const jobs=raw.jobs;
  if(!Array.isArray(jobs)||jobs.length<min||jobs.length>max)throw Error('成员数量不符合限制');
  const map={},files=[];
  for(const [i,job] of jobs.entries()){
    const id='M'+(i+1);
    if(job.id!==id||!plan.team.slice(1).some(s=>s.id===job.provider)||
      typeof job.task!=='string'||!job.task.trim()||job.task.length>4000||
      !Array.isArray(job.dependsOn)||new Set(job.dependsOn).size!==job.dependsOn.length)
      throw Error('成员编号、指令、厂商或依赖不合法 '+id);
    bridge.paths(job.files);
    if(job.files.some(f=>!bridge.inScope(f,plan.scope)||(plan.files&&!plan.files.includes(f))))throw Error('写入超出授权范围 '+id);
    files.push(...job.files);
    map[id]={files:job.files,provider:job.provider,task:job.task,dependsOn:job.dependsOn};
  }
  bridge.paths(files);
  if(plan.files&&plan.files.some(f=>!files.includes(f)))throw Error('分工遗漏指定文件');
  const tests=plan.tests||raw.tests;
  bridge.paths(tests);
  if(tests.some(f=>!files.includes(f)))throw Error('测试不在交付清单中');
  for(const file of tests)bridge.language(file);
  if(jobs.length>1&&jobs.some(j=>j.files.some(f=>tests.includes(f))&&j.files.some(f=>!tests.includes(f))))
    throw Error('测试文件应交给独立成员');
  const done=new Set();
  while(done.size<jobs.length){
    const ready=jobs.filter(j=>!done.has(j.id)&&j.dependsOn.every(k=>done.has(k)));
    if(!ready.length)throw Error('任务图有环或依赖了未知成员');
    for(const j of ready)done.add(j.id);
  }
  return {jobs:map,files,tests};
}

export async function explorePlan(plan,bridge,root,ask,log){
  if(!Array.isArray(plan.scope)||!plan.scope.length||!plan.scope.every(s=>typeof s==='string'&&s.length))
    throw Error('自动模式需要授权 scope 路径');
  const {min,max}=bounds(plan);
  const repo=await bridge.explore(root,plan.scope);
  const context={goal:plan.goal,scope:plan.scope,files:plan.files,tests:plan.tests,
    providers:plan.team.slice(1).map(s=>s.id),min,max};
  log('lead','progress','索引授权范围内 '+repo.index.length+' 个文件'+(repo.truncated?'（已截断）':''));
  if(plan.native){
    if(repo.base!==plan.native.base)throw Error('原生会话探索后基线改变，请重新探索');
    const sources=await repo.read(plan.native.read);
    if(plan.native.read.length)log('lead','progress','原生对话已检查 '+plan.native.read.join('、'));
    if(plan.native.read.length)context.inspected=sources;
    if(plan.native.jobs)return {...graph(plan.native,plan,bridge),sources,base:repo.base};
  }
  const selection=await ask('lead','根据目标和 Git 文件目录自主选择最相关的 0–8 个已有文件阅读。只返回 {"read":["相对路径"]}，必须来自 index。',
    {...context,index:repo.index});
  const sources=await repo.read(selection.read);
  log('lead','progress','已检查 '+selection.read.join('、'));
  let error='';
  for(let i=0;i<2;i++){
    const raw=await ask('lead',
      '生成可执行的任务依赖图。在 min 到 max 内按需要决定成员数和分工，优先使用不同厂商。每个成员负责至少一个文件，文件不能重叠。可在 scope 内新建文件，若指定 files 必须精确覆盖。测试和实现分给不同成员（单成员除外）。'+
      'tests 选择需交付的 Node *.test.mjs、Python test_*.py 或 Rust tests/*.rs，用 Rust 时项目根需有 Cargo.toml。先决交付通过 dependsOn 指定，不允许环。按顺序从 M1 编号，说明共同接口与验收要求。'+
      '严格返回 {"jobs":[{"id":"M1","provider":"名单中的厂商标识","files":["路径"],"dependsOn":[],"task":"具体任务"}],"tests":["测试路径"]}。',
      {...context,sources,error});
    try{return {...graph(raw,plan,bridge),sources,base:repo.base};}
    catch(e){error=e.message;if(i)throw e;}
  }
}

// Dispatch a node as soon as its own prerequisites commit. Unrelated jobs
// do not impose a global barrier. Drain outstanding writers before closing.
export async function schedule(jobs,pending,work,signal,abort){
  const active=new Map();
  try{
    while(Object.keys(pending).length){
      signal.throwIfAborted();
      for(const id of Object.keys(pending)){
        if(active.has(id)||jobs[id].dependsOn.some(d=>Object.hasOwn(pending,d)))continue;
        active.set(id,work(id,pending[id]).then(()=>({id}),error=>({id,error})));
      }
      if(!active.size)throw Error('没有可调度的任务');
      const {id,error}=await Promise.race(active.values());
      if(error)throw error;
      active.delete(id);
    }
  }catch(e){abort(e);await Promise.allSettled(active.values());throw e;}
}
