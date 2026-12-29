import {summarize} from './metrics.mjs';

// Only project orchestration metadata. Task text, source files, review evidence,
// stdout, credentials, absolute paths and the control URL stay in the host.
export const visual=Symbol('workstation progress');

function modelName(id){
  if(!id?.startsWith('['))return id;
  try{
    const pair=JSON.parse(id);
    if(Array.isArray(pair)&&typeof pair[1]==='string')return pair[1];
  }catch{/* Plain provider model name. */}
  return id;
}

function languages(files){
  const names={mjs:'JS',cjs:'JS',js:'JS',ts:'TS',py:'Python',rs:'Rust',go:'Go',java:'Java',css:'CSS',html:'HTML'};
  return [...new Set(files.map(f=>names[f.split('.').at(-1)]).filter(n=>typeof n==='string'))].join(' / ');
}

function describe(e,code){
  const lead=e.who==='/root';
  const generic={start:'开始执行',resume:'继续执行',progress:'更新进度',done:'交付完成',
    message:'定向消息',stop:'已停止',failed:'执行失败，请在主控对话查看原因'};
  if(!code)return generic[e.kind]||'状态更新';
  const t=e.text||'';
  if(e.kind==='message'){
    if(lead)return t.startsWith('swarm/')?'派发独立工作树任务':'发送审查意见与返工要求';
    const sha=t.match(/^(?:依赖)?交付 ([a-f0-9]{8,64})$/)?.[1];
    return (e.to==='/root'?'提交交付':'依赖交接')+(sha?' · '+sha.slice(0,8):'');
  }
  if(e.kind==='progress'){
    if(/^(?:已规划 \d+ 名成员，依赖图通过校验|索引授权范围内 \d+ 个文件(?:（已截断）)?|第 \d+ 次集成与测试|独立审查通过|审查退回 · \d+ 项)$/.test(t))return t;
    if(/^(原生对话)?已检查 /.test(t))return '主控检查项目文件';
    if(t.startsWith('集成分支 '))return '创建独立集成分支';
    const check=t.match(/^(测试通过|测试失败) · ([a-f0-9]{8,64})$/);
    if(check)return check[1]+' · '+check[2].slice(0,8);
  }
  if(e.kind==='done')return lead?'审查完成，已合并到专用分支':'工作树提交完成';
  if(e.kind==='resume'&&!lead)return '按审查意见返工';
  if(e.kind==='start')return lead?'主控开始规划':'开始首次交付';
  return generic[e.kind]||'状态更新';
}

export function progress(state){
  const {run,models={},tests=[]}=state;
  const agents={},code=state.kind==='code';
  for(const [key,a] of Object.entries(run.agents)){
    const id=key==='/root'?'lead':key.split('/').pop();
    const job=run.graph?.find(j=>j.id===id);
    const spec=models[id];
    const role=!job?'协作':job.files.every(f=>tests.includes(f))?'测试':
      job.files.some(f=>tests.includes(f))?'开发与测试':'开发';
    const duty=[modelName(spec?.model),spec?.effort,job&&languages(job.files),job&&job.files.length+' 个文件',
      job?.dependsOn.length&&'依赖 '+job.dependsOn.join(' + '),
      run.sessions?.[id]&&run.sessions[id]+' 次会话'].filter(Boolean).join(' · ');
    agents[key]={name:a.name,role:id==='lead'?'主控':id+' · '+role,
      parent:id==='lead'?'':'/root',duty:duty||'等待分工'};
  }
  const events=run.events.map(e=>({who:e.who,to:e.to,kind:e.kind,t:e.t,
    text:describe(e,code),source:'summary'}));
  const stages=events.filter(e=>e.kind!=='message').map(e=>({t:e.t,label:e.text,detail:agents[e.who]?.role}));
  return {id:run.id,title:run.title+' · '+agents['/root']?.name,start:run.start,end:run.end,
    status:run.status,agents,events,stages,metrics:summarize(run)};
}

export function cardData(s){
  return {status:s.status,phase:s.phase,lead:s.lead,commits:s.commits?.length||0,
    run:s[visual],branch:/^swarm\/[a-f0-9]+$/.test(s.branch)?s.branch:undefined,
    nodes:(s.graph||[]).map(n=>({id:n.id,provider:n.provider,after:n.dependsOn,
      waiting:s.pending?.includes(n.id),count:n.files.length,language:languages(n.files),
      commits:(s.commits||[]).filter(c=>c.id===n.id).map(c=>c.sha.slice(0,8))})),
    checks:(s.checks||[]).map(c=>({sha:c.sha.slice(0,8),passed:c.passed,approved:c.approved,
      suites:c.suites?.map(({kind,passed})=>({kind,passed})),issues:c.issues?.length}))};
}
