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
async function refresh(){
  const {status,result}=await api('status');
  $('status').textContent=({idle:'待命',running:'协作中',done:'已汇总',failed:'执行失败',stop:'已取消'})[status];
  document.querySelector('fieldset').disabled=status==='running';
  $('cancel').hidden=status!=='running';
  $('result').textContent=result;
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
      await refresh();
    }catch(e){fail(e);}
  };
  $('cancel').onclick=()=>api('cancel',{}).then(refresh).catch(fail);
  await refresh();
  setInterval(()=>refresh().catch(fail),1500);
}
init().catch(fail);
