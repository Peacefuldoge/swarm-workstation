'use strict';
const $=id=>document.getElementById(id);
const rows=[];
async function api(path,data){
  const r=await fetch(path,data?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)}:{});
  const body=await r.json();
  if(!r.ok) throw Error(body.error||'连接失败');
  return body;
}
function add(list,preferred,role){
  const box=document.querySelector('template').content.firstElementChild.cloneNode(true);
  const [client,model,effort]=box.querySelectorAll('select');
  const note=box.querySelector('small'),input=box.querySelector('input');
  box.querySelector('strong').textContent=rows.length?'M'+rows.length:'主控';
  input.value=role;
  input.readOnly=!rows.length;
  for(const p of list)client.add(new Option(p.name,p.id));
  if(list.some(p=>p.id===preferred))client.value=preferred;
  let generation=0,ready=false;
  function clear(){
    generation++;
    ready=false;
    model.replaceChildren(new Option('待检测',''));
    effort.replaceChildren(new Option('默认强度',''));
    model.disabled=effort.disabled=true;
    note.textContent='检测会读取模型列表，ACP 会建立空会话。';
  }
  async function probe(requested=''){
    clear();
    const ticket=generation;
    note.textContent='正在检测…';
    try{
      const info=await api('probe',{id:client.value,model:requested});
      if(ticket!==generation)return;
      model.replaceChildren(...info.models.map(x=>new Option(x,x)));
      model.value=info.model;
      model.disabled=false;
      for(const x of info.efforts)effort.add(new Option(x,x));
      effort.disabled=!info.efforts.length;
      note.textContent=info.source+' · '+info.models.length+' 个模型';
      ready=true;
    }catch(e){ if(ticket===generation) note.textContent=e.message; }
  }
  clear();
  client.onchange=clear;
  model.onchange=()=>probe(model.value);
  box.querySelector('button').onclick=()=>probe();
  $('team').append(box);
  rows.push({box,read(){
    if(!ready)throw Error('请先检测每一行的模型');
    return {id:client.value,model:model.value,effort:effort.value,role:input.value};
  }});
}
let selected='',currentId,version=0;
function dependencyMap(nodes,pending){
  const make=(tag,attrs={})=>{
    const el=document.createElementNS('http://www.w3.org/2000/svg',tag);
    for(const [key,val] of Object.entries(attrs))el.setAttribute(key,val);
    return el;
  };
  const all=new Map(nodes.map(n=>[n.id,n]));
  const depth=id=>1+Math.max(0,...all.get(id).dependsOn.map(depth));
  const tiers=[['主控']];
  for(const n of nodes)(tiers[depth(n.id)]??=[]).push(n.id);
  const width=Math.max(280,Math.max(...tiers.map(row=>row.length))*62);
  const pos=new Map(),svg=make('svg',{viewBox:'0 0 '+width+' '+tiers.length*55,width,height:tiers.length*55,'aria-hidden':true});
  tiers.forEach((row,i)=>row.forEach((id,k)=>pos.set(id,[(k+.5)*width/row.length,25+i*55])));
  for(const node of nodes){
    const [x,y]=pos.get(node.id);
    for(const dep of node.dependsOn.length?node.dependsOn:['主控']){
      const [a,b]=pos.get(dep);
      const bend=y-b>55?Math.min(width-6,Math.max(a,x)+44):a;
      svg.append(make('path',{d:'M'+a+' '+(b+13)+' C'+bend+' '+(b+28)+' '+bend+' '+(y-32)+' '+x+' '+(y-18),stroke:'#71929d',fill:'none'}),
        make('path',{d:'M'+x+' '+(y-12)+'l-4 -7h8z',fill:'#71929d'}));
    }
  }
  for(const [id,[x,y]] of pos){
    const label=make('text',{x,y:y+4,'text-anchor':'middle','font-size':12,fill:'white'});
    label.textContent=id;
    svg.append(make('rect',{x:x-24,y:y-12,width:48,height:24,rx:7,fill:pending.includes(id)?'#926117':'#126559'}),label);
  }
  return svg;
}
const names={idle:'待命',running:'协作中',done:'已汇总',failed:'执行失败',stop:'已取消',paused:'已暂停',archive:'只读快照'};
async function refresh(){
  const ticket=++version;
  const [state,history]=await Promise.all([api('status'+(selected?'?id='+selected:'')),api('history')]);
  if(ticket!==version)return;
  const {status,result,running,id,sessions,readOnly}=state;
  currentId=id;
  $('status').textContent=names[status];
  const options=history.map(t=>new Option(new Date(t.start).toLocaleString()+' · '+names[t.status]+' · '+t.title,t.id));
  if($('history').dataset.version!==JSON.stringify(history)){
    $('history').replaceChildren(new Option('当前批次',''),...options);
    $('history').value=selected;
    $('history').dataset.version=JSON.stringify(history);
  }
  $('connections').textContent=Object.entries(sessions).map(([k,n])=>(k==='lead'?'主控':k)+' · '+n+' 次会话').join('   ');
  document.querySelector('fieldset').disabled=running;
  $('cancel').hidden=status!=='running';
  $('pause').hidden=readOnly||status!=='running';
  $('develop').disabled=running;
  $('checks').hidden=!state.checks.length;
  $('checks').textContent=state.checks.map((c,i)=>'第 '+(i+1)+' 次 · '+c.sha.slice(0,9)+' · 测试'+
    (c.passed?'通过':'失败')+' · '+(c.approved===undefined?'未审结':c.approved?'审查通过':'退回')+
    (c.suites?.map(s=>' · '+s.kind+(s.passed?' ✓':' ×')).join('')||'')).join('\n');
  const dag=$('dependencies');
  dag.hidden=!state.graph?.length;
  const signature=JSON.stringify([id,state.graph,state.pending,state.phase]);
  if(!dag.hidden&&dag.dataset.key!==signature){
    dag.dataset.key=signature;
    const title=document.createElement('strong');
    title.textContent='任务依赖图 · '+state.graph.length+' 名成员';
    dag.replaceChildren(title,dependencyMap(state.graph,state.pending));
    for(const node of state.graph){
      const box=document.createElement('details'),line=document.createElement('summary'),info=document.createElement('p');
      const waiting=state.pending.includes(node.id);
      box.classList.toggle('waiting',waiting);
      line.textContent=(node.dependsOn.join(' + ')||'主控')+' → '+node.id+' · '+node.provider+' · '+(waiting?'待交付':'已交付');
      info.textContent=node.files.join('\n')+'\n'+node.task;
      box.append(line,info);
      dag.append(box);
    }
  }
  $('resume').hidden=readOnly||running||!['paused','failed'].includes(status);
  $('export').hidden=$('privacy').hidden=!id;
  $('result').textContent=result;
}
function view(id){
  selected=id;
  $('history').value=id;
  document.querySelector('iframe').src='panel/'+(id?'?id='+id:'');
  return refresh();
}
const fail=e=>{$('error').textContent=e.message;};
async function init(){
  const list=await api('providers');
  const code=await api('code-plan');
  if(code){
    $('codePlan').hidden=false;
    $('scope').textContent=[code.root,'主控 · '+code.providers[0]+'，成员 '+code.limits.min+'–'+code.limits.max,code.providers.join(' / '),...code.files,code.goal,code.change,
      '使用启动时指定的计划。下方角色配置仅影响文字任务。'].filter(Boolean).join('\n');
    $('develop').onclick=async()=>{
      if(!confirm('允许在列出的范围内探索、发送代码给所选模型、写入独立工作树、运行生成的测试并在审查通过后合并到专用分支吗？'))return;
      try{await api('code',{});await view('');}catch(e){fail(e);}
    };
  }
  const lead=await api('lead')||'deepseek';
  const rest=['deepseek','antigravity','codex'].filter(k=>k!==lead);
  add(list,lead,'分工与汇总');
  add(list,rest[0],'分析');
  add(list,rest[1],'独立复核');
  $('add').onclick=()=>{if(rows.length<5)add(list,'local','补充验证');};
  $('remove').onclick=()=>{if(rows.length>3)rows.pop().box.remove();};
  $('start').onclick=async()=>{
    $('error').textContent='';
    try{
      await api('start',{team:rows.map(r=>r.read()),goal:$('goal').value});
      await view('');
    }catch(e){fail(e);}
  };
  $('history').onchange=()=>view($('history').value).catch(fail);
  $('export').onclick=async()=>{
    try{
      const report=await api('metrics?id='+encodeURIComponent(currentId));
      const url=URL.createObjectURL(new Blob([JSON.stringify(report,null,2)+'\n'],{type:'application/json'}));
      const link=document.createElement('a');
      link.href=url;
      link.download='swarm-metrics.json';
      link.click();
      setTimeout(()=>URL.revokeObjectURL(url),30000);
    }catch(e){fail(e);}
  };
  for(const action of ['cancel','pause','resume'])$(action).onclick=async()=>{
    if(action==='resume'&&!confirm('将用原模型重新建立会话，可能重新提交中断的请求并产生费用。继续吗？'))return;
    try{
      $('error').textContent='';
      $(action).disabled=true;
      await api(action,{id:currentId});
      await view('');
    }catch(e){fail(e);}
    finally{$(action).disabled=false;}
  };
  new EventSource('events').onmessage=()=>refresh().catch(fail);
  await refresh();
  setInterval(()=>refresh().catch(fail),10000);
}
init().catch(fail);
