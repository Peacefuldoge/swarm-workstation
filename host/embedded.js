// The installed MCP App and local webview use the same panel renderer.
(()=>{
  const inline=document.documentElement.hasAttribute('data-mcp');
  let current,project,connected=false,serial=1,lastRequest=0,lastUpdate=0,requestId;
  const send=(method,params,id)=>parent.postMessage({jsonrpc:'2.0',method,params,id},'*');
  let first;
  if(inline){
    first=Promise.withResolvers();
    window.addEventListener('message',ev=>{
      if(ev.source!==parent||ev.data?.jsonrpc!=='2.0')return;
      const msg=ev.data;
      if(msg.id===1&&msg.result){
        connected=true;
        send('ui/notifications/initialized',{});
        return;
      }
      const payload=msg.method==='ui/notifications/tool-result'?msg.params:
        msg.id===requestId?msg.result:null;
      const data=payload?.structuredContent;
      if(!data?.card||!data.project||project&&data.project!==project)return;
      project=data.project;
      current=data.card;
      lastUpdate=Date.now();
      first.resolve();
    });
    send('ui/initialize',{appInfo:{name:'workstation',version:'0.9.0'},appCapabilities:{},protocolVersion:'2026-01-26'},1);
    new ResizeObserver(()=>send('ui/notifications/size-changed',{height:document.body.scrollHeight})).observe(document.body);
  }
  let previous='',frame,paint;
  function afterRender(run,live){
    if(inline)return;
    cancelAnimationFrame(paint);
    if(!live||!frame||run!==current?.run)return;
    const token=frame;
    // Let the browser paint the just-applied DOM. Never acknowledge loading,
    // failed renders, hidden tabs, or the historical cursor as a live view.
    paint=requestAnimationFrame(()=>{paint=requestAnimationFrame(()=>{
      if(token!==frame||document.hidden||!document.getElementById('board').offsetHeight)return;
      frame=null;
      fetch('rendered',{headers:{'X-Swarm-Frame':token},cache:'no-store'}).catch(()=>{});
    });});
  }
  window.workstation={afterRender,async read(signal,manual){
    if(inline){
      if(!current)await Promise.race([first.promise,new Promise((_,reject)=>
        signal.addEventListener('abort',()=>reject(signal.reason),{once:true}))]);
      if(connected&&(manual||Date.now()-lastRequest>=5000)){
        requestId=++serial;
        send('tools/call',{name:'swarm_status',arguments:{project}},requestId);
        lastRequest=Date.now();
      }
      if(Date.now()-lastUpdate>20000)throw Error('状态更新超时');
    }else{
      frame=null;
      const response=await fetch('snapshot',{signal,cache:'no-store'});
      if(!response.ok)throw Error('连接失败');
      current=await response.json();
      frame=response.headers.get('X-Swarm-Frame');
    }
    const run=current.run;
    if(!run?.events?.length)return {runs:[]};
    const valid=k=>/^\/root(?:\/M[1-8])?$/.test(k);
    if(!Object.keys(run.agents).every(valid)||!run.events.every(e=>valid(e.who)&&(!e.to||valid(e.to))))
      throw Error('无效的成员标识');
    const delivery=report(current);
    if(previous!==delivery){
      document.getElementById('deliveryView').innerHTML=delivery;
      previous=delivery;
    }
    return {runs:[run]};
  }};
})();
