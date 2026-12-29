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
const names={idle:'待命',running:'协作中',done:'已汇总',failed:'执行失败',stop:'已取消',paused:'已暂停',archive:'只读快照'};
async function refresh(){
  const ticket=++version;
  const [state,history]=await Promise.all([api('status'+(selected?'?id='+selected:'')),api('history')]);
  if(ticket!==version)return;
  const {status,result,running,id,sessions}=state;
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
  $('cancel').hidden=$('pause').hidden=status!=='running';
  $('resume').hidden=running||!['paused','failed'].includes(status);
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
  add(list,'deepseek','分工与汇总');
  add(list,'antigravity','分析');
  add(list,'codex','独立复核');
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
