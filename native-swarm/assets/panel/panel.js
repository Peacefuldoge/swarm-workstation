(()=>{
  'use strict';
  const $=id=>document.getElementById(id);
  const ROOT='/root';
  const federated=document.documentElement.hasAttribute('data-federated');
  const embedded=document.documentElement.hasAttribute('data-embedded') && window.workstation;
  const glyphs={
    graph:'M5 10h14M12 5v5M5 10v5M19 10v5M12 10v5 M9 2h6v4H9z M2 15h6v6H2z M16 15h6v6h-6z M10 15h4v6h-4z',
    more:'M5 12h.1m6.9 0h.1m6.9 0h.1 M6 12a1 1 0 1 1-2 0 1 1 0 1 1 2 0m7 0a1 1 0 1 1-2 0 1 1 0 1 1 2 0m7 0a1 1 0 1 1-2 0 1 1 0 1 1 2 0',
    chat:'M21 14a4 4 0 0 1-4 4H9l-6 4V7a4 4 0 0 1 4-4h10a4 4 0 0 1 4 4zM8 9h8m-8 4h5',
    flow:'M4 4h8v4H4zM12 10h8v4h-8zM6 16h8v4H6z M2 2v20',
    signal:'M4 5a10 10 0 0 0 0 14 M20 5a10 10 0 0 1 0 14 M8 8a5.7 5.7 0 0 0 0 8m8-8a5.7 5.7 0 0 1 0 8 M14 12a2 2 0 1 1-4 0 2 2 0 1 1 4 0',
    refresh:'M20 11a8 8 0 0 0-14-5L3 9m0-5v5h5 M4 13a8 8 0 0 0 14 5l3-3m0 5v-5h-5',
    play:'M7 4l12 8-12 8Z',pause:'M8 5v14 M16 5v14',prev:'M17 5l-9 7 9 7z M5 5v14',next:'M7 5l9 7-9 7z M19 5v14',
    left:'M14 6l-6 6 6 6',right:'M9 6l6 6-6 6',chevron:'M6 9l6 6 6-6',
    arrow:'M4 12h16m-5-5 5 5-5 5',both:'M3 8h17m-4-4 4 4-4 4 M21 16H4m4-4-4 4 4 4',
    stack:'M12 3 2 8l10 5 10-5zM2 12l10 5 10-5 M2 16l10 5 10-5',
    search:'M18 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0ZM16 16l5 5',
    lead:'M12 3l8 4.5v9L12 21l-8-4.5v-9z M4 7.5l8 4.5 8-4.5M12 12v9',
    code:'M7 7l-5 5 5 5m10-10 5 5-5 5M14 4l-4 16',
    test:'M8 3h8M10 3v7L4 19q-1 2 2 2h12q3 0 2-2l-6-9V3 M8 14h8',
    verify:'M12 2l8 3v6c0 5-4 9-8 11-4-2-8-6-8-11V5z M8 11l3 3 5-5',
    person:'M16 8a4 4 0 1 1-8 0 4 4 0 1 1 8 0M4 21v-2a6 6 0 0 1 6-5h4a6 6 0 0 1 6 5v2',
    cross:'M6 6l12 12M6 18 18 6',clock:'M22 12A10 10 0 1 1 2 12a10 10 0 1 1 20 0ZM12 6v6l4 2',
    check:'M4 12l5 5L20 6',inactive:'M2 2l20 20 M5 10a7 7 0 0 0 9 9M19 14A7 7 0 0 0 10 5',
  };
  const icon=(key,size=16)=>`<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="${key==='play'?'currentColor':'none'}" stroke="currentColor" stroke-width="${key==='pause'?3:1.8}" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${glyphs[key]||glyphs.person}"/></svg>`;
  const esc=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const pad=num=>String(num).padStart(2,'0');
  const hh=t=>{const d=new Date(t);return [d.getHours(),d.getMinutes(),d.getSeconds()].map(pad).join(':')};
  const date=t=>{const d=new Date(t);return `${pad(d.getMonth()+1)}/${pad(d.getDate())}`};
  const elapsed=ms=>{const sec=Math.max(0,Math.round(ms/1000));return sec<60?`${sec} 秒`:sec<3600?`${Math.floor(sec/60)} 分 ${pad(sec%60)} 秒`:`${Math.floor(sec/3600)} 时 ${Math.floor(sec/60)%60} 分`};
  const names={ready:'未开始',running:'运行中',done:'已完成',failed:'失败',paused:'已暂停',stop:'已中止',unknown:'未确认',blocked:'阻塞中'};
  const kindName={start:'开始任务',resume:'唤回',done:'交付',message:'消息',progress:'进度',stop:'中止',failed:'失败',end:'本轮结束'};
  const stateBadge=key=>`<span class="state ${esc(key)}">${names[key]||'未确认'}</span>`;
  const direct=e=>e.kind==='message'&&e.who!==ROOT&&e.to!==ROOT;
  const state={data:null,run:null,tab:'map',follow:true,cursor:null,selected:'',route:'all',who:'',pair:null,q:'',msgLimit:24,logLimit:14};
  let snap=null,timer=null,etag='',loading=false,stopped=false,heartbeat=null,net='pending',lastReceived=0;
  let elements={};
  for(const el of document.querySelectorAll('[data-icon]'))el.innerHTML=icon(el.dataset.icon);
  const name=key=>elements[key]?.role||key.split('/').pop();
  const label=(k)=>esc(name(k));
  const nickname=k=>elements[k]?.name||k.split('/').pop();
  function config(key){
    if(key===ROOT)return ['lead','blue'];
    const role=name(key);
    if(/验收|审查|复核|审核/.test(role))return ['verify','purp'];
    if(/测试|验证|核查/.test(role))return ['test','amber'];
    if(/实现|开发|工程/.test(role))return ['code','green'];
    if(/研究|调查/.test(role))return ['search','purp'];
    return ['person',['blue','purp','green','amber'][Math.max(0,Object.keys(elements).indexOf(key))%4]];
  }
  const tint=key=>`--tone:var(--${config(key)[1]})`;
  const avatar=(key,size='')=>`<span class="avatar ${size}" style="${tint(key)}">${icon(config(key)[0],size==='mini'?14:size==='big'?22:17)}</span>`;
  function tag(what,cls=''){return `<span class="origin ${cls}">${esc(what)}</span>`}
  const noResults=(title,info='')=>`<div class="empty">${icon('graph',27)}<strong>${esc(title)}</strong>${esc(info)}</div>`;
  function scheduleText(){
    if(stopped)return '已停止';
    if(net==='error')return '连接中断';
    if(net==='pending')return '连接中';
    return '已连接';
  }
  function announce(str){$('announce').textContent=str}
  function showNet(n){
    net=n;
    $('net').textContent=scheduleText();
    $('connection').dataset.net=n;
    $('checked').textContent=lastReceived?`最近刷新 ${hh(lastReceived)}`:'未收到数据';
    const warn=$('alert');
    let issue='';
    if(stopped)issue='视窗服务已停止。保留最后一次数据，可以继续回看。';
    else if(n==='error')issue='暂时无法连接，正在重试。当前数据可能已过期。';
    else if(state.data?.missing||state.data?.skipped)issue=`有 ${state.data.missing} 份成员记录未就绪，${state.data.skipped} 条记录未能读取。仅显示已确认事件。`;
    warn.hidden=!issue;warn.textContent=issue;
    $('refresh').disabled=stopped;
  }
  function allSteps(){
    const run=state.run;
    const steps=run.events.slice();
    // The workstation already persists the coordinator's terminal event.
    // Only the standalone transcript reader needs a synthetic end marker.
    if(run.end&&!embedded)steps.push({t:Math.max(run.end,steps.at(-1).t),kind:'end',who:ROOT,to:'',text:''});
    return steps;
  }
  function snapshot(){
    const run=state.run,steps=allSteps(),last=steps.length-1;
    const idx=state.cursor===null?last:Math.min(last,state.cursor);
    const moment=steps[idx].t,events=steps.slice(0,idx+1);
    const status=Object.fromEntries(Object.keys(elements).map(k=>[k,k===ROOT?'running':'ready']));
    for(const e of events){
      if(e.kind==='start'||e.kind==='resume')status[e.who]='running';
      else if(['done','failed','stop'].includes(e.kind))status[e.who]=e.kind;
      else if(e.kind==='progress'&&e.text.startsWith('【阻塞】'))status[e.who]='blocked';
      else if(e.kind==='progress'&&e.text.startsWith('【恢复】'))status[e.who]='running';
    }
    if(run.end&&idx===last){
      status[ROOT]=run.status;
      for(const k of Object.keys(status))if(k!==ROOT&&['running','blocked'].includes(status[k]))status[k]='unknown';
    }
    const phase=run.stages.filter(s=>s.t<=moment).at(-1);
    const messages=events.filter(e=>e.kind==='message');
    return {steps,idx,last,events,messages,phase,status,moment,atEnd:state.cursor===null};
  }
  function frame(){
    const {run,tab}=state;
    const {status,idx,last,moment,atEnd,messages,phase}=snap;
    const children=Object.keys(elements).filter(k=>k!==ROOT);
    const working=children.filter(k=>status[k]==='running').length;
    const done=children.filter(k=>status[k]==='done').length;
    $('count').textContent=`${children.length+1} 名成员 · ${working?working+' 名子成员执行中':'子成员完成 '+done+'/'+children.length}`;
    $('status').innerHTML=stateBadge(status[ROOT]);
    $('duration').textContent=elapsed((atEnd&&!run.end&&net==='ok'?Math.max(moment,Date.now()):moment)-run.start);
    $('mode').textContent=!atEnd?'历史回放':run.end?'历史批次':net==='ok'?'跟踪中':'上次记录';
    $('msgCount').textContent=messages.length;
    for(const b of $('tabs').querySelectorAll('button')){
      $(b.dataset.tab+'View').hidden=b.dataset.tab!==tab;
      b.setAttribute('aria-pressed',b.dataset.tab===tab);
    }
    $('scrubber').max=last;$('scrubber').value=idx;
    $('scrubber').style.setProperty('--pct',`${last?100*idx/last:100}%`);
    $('scrubber').setAttribute('aria-valuetext',`${hh(moment)}，第 ${idx+1} 个事件，共 ${last+1} 个`);
    $('phase').textContent=phase?.label||kindName[snap.steps[idx].kind]||'协作中';
    $('now').textContent=`${hh(moment)} · ${idx+1} / ${last+1}`;
    $('prev').disabled=idx===0;$('next').disabled=idx>=last;$('latest').disabled=atEnd;
    $('play').innerHTML=icon(timer?'pause':'play',15);$('play').disabled=last<1;
    $('play').setAttribute('aria-label',timer?'暂停回放':idx>=last?'从头回放':'继续回放');
    $('follow').setAttribute('aria-pressed',state.follow);
    $('footnote').textContent=stopped?'本地快照 · 视窗服务已停止':net==='error'?'上次连接的记录 · 暂未同步':
      !atEnd?'回放期间固定在所选事件，点“最新”返回当前批次末尾。':
      state.data.waiting&&run.end?'本轮尚无新子任务，当前显示历史协作。':
      run.end&&embedded?'本批次已结束 · 可回放事件和查看交付结果':
      run.end?'本批次已结束 · '+(state.follow?'新协作开始后自动切换':'手动选择批次'):'每 2 秒检查本机记录 · 可见性受事件落盘时间影响';
  }

  function linkCounts(){
    const groups=new Map();
    for(const k of Object.keys(elements))if(k!==ROOT)groups.set(`${ROOT}~${k}`,{a:ROOT,b:k,lead:true,n:0,out:0,back:0});
    for(const e of snap.messages){
      const [a,b]=[e.who,e.to].sort();
      const k=`${a}~${b}`;
      const pair=groups.get(k)||{a,b,lead:a===ROOT,n:0,out:0,back:0};
      pair.n++;
      pair[e.who===a?'out':'back']++;
      pair.latest=e.who;groups.set(k,pair);
    }
    return [...groups.values()];
  }
  function nodeMarkup(k,style=''){
    const meta=elements[k],key=esc(k),sel=k===state.selected;
    return `<button class="node${sel?' selected':''}${snap.status[k]==='ready'?' dim':''}" aria-pressed="${sel}" data-member="${key}" style="${tint(k)};${style}" title="${esc(meta.role+' · '+nickname(k)+' · '+(meta.duty||'尚未公开职责'))}">
      <span class="node-top">${avatar(k)}<span class="node-name">${label(k)}</span></span>
      <span class="node-bottom"><small>${esc(nickname(k))}</small>${stateBadge(snap.status[k])}</span>
    </button>`;
  }
  function linkButton(pair,style='',verbose=false){
    const {a,b,n,out,back,lead}=pair;
    if(n===0)return '';
    const description=`${name(a)} → ${name(b)} ${out} 条，反向 ${back} 条`;
    const active=!state.selected||[a,b].includes(state.selected);
    const dir=out&&back?icon('both',13):out?icon('arrow',13):`<span style="transform:rotate(180deg)">${icon('arrow',13)}</span>`;
    return `<button class="edge${lead?'':' peer'}${active?' active':''}" data-link="${esc(a+'~'+b)}" style="${style}" aria-label="${esc(description)}，查看双方消息" title="${esc(description)}">${verbose?`<span>${label(a)}</span>`:''}${dir}${verbose?`<span>${label(b)}</span>`:''}${n}</button>`;
  }
  function draw(){
    const graph=$('graph'),w=graph.clientWidth;
    if(!w||!snap||state.tab!=='map')return;
    const keys=Object.keys(elements),links=linkCounts(),kids=keys.slice(1);
    const peers=links.filter(e=>!e.lead).sort((a,b)=>b.n-a.n);
    const total=peers.reduce((a,b)=>a+b.n,0);
    $('peerCount').textContent=`${total} 条直接通信`;
    if(keys.length>4||peers.length>1||w<270){
      graph.style.height='auto';
      graph.innerHTML=`<div class="grid-nodes">${keys.map(k=>nodeMarkup(k)).join('')}</div><div class="grid-links">${links.map(pair=>linkButton(pair,'',true)).join('')}</div>`;
      return;
    }
    const compact=w<360;
    const side=compact?10:Math.min(36,Math.round(w*.052));
    const cardW=Math.max(98,Math.min(176,Math.floor((w-side*2-(compact?54:65))/2)));
    const cx=side+cardW/2,rx=w-cx;
    const h=Math.min(393,Math.max(262,Math.round(223+w*.205)));
    const cy=h<300?65:77,by=h-cy;
    const coords={[ROOT]:[cx,cy]};
    if(kids.length===1){
      coords[ROOT]=[w/2,cy];coords[kids[0]]=[w/2,by];
    }else if(kids.length===2){
      coords[ROOT]=[w/2,cy];coords[kids[0]]=[cx,by];coords[kids[1]]=[rx,by];
    }else{
      const low=peers.length?[peers[0].a,peers[0].b]:kids.slice(1);
      coords[kids.find(k=>!low.includes(k))]=[rx,cy];coords[low[0]]=[cx,by];coords[low[1]]=[rx,by];
    }
    let wires='',buttons='';
    for(const edge of links){
      const {a,b,lead,n}=edge;
      const [x1,y1]=coords[a],[x2,y2]=coords[b];
      const lit=!state.selected||[a,b].includes(state.selected);
      const col=lead?'var(--connector)':'var(--green)';
      const stroke=!lit?'var(--line)':col;
      const midX=(x1+x2)/2,midY=(y1+y2)/2;
      const isCurrent=!snap.atEnd&&snap.steps[snap.idx].kind==='message'&&[a,b].includes(snap.steps[snap.idx].who)&&[a,b].includes(snap.steps[snap.idx].to);
      const strength=isCurrent?2.8:lead?1.55:2;
      const path=kids.length===2&&lead?`M${x1} ${y1} C${x1} ${midY+3}, ${x2} ${midY-3}, ${x2} ${y2}`:`M${x1} ${y1} L${x2} ${y2}`;
      wires+=`<path d="${path}" fill="none" stroke="${stroke}" stroke-width="${strength}" stroke-linecap="round" ${!lead?'stroke-dasharray="5 4"':!n?'stroke-dasharray="2 5"':''}/>`;
      if(isCurrent&&!matchMedia('(prefers-reduced-motion: reduce)').matches){
        wires+=`<circle r="4.5" fill="${lead?'var(--blue)':'var(--green)'}"><animateMotion dur="1.15s" repeatCount="indefinite" path="${path}" ${snap.steps[snap.idx].who===b?'keyPoints="1;0" keyTimes="0;1" calcMode="linear"':''}/></circle>`;
      }
      buttons+=linkButton(edge,`left:${midX}px;top:${midY}px`);
    }
    graph.style.height=h+'px';
    graph.innerHTML=`<svg id="wires" viewBox="0 0 ${w} ${h}" aria-hidden="true">${wires}</svg>${keys.map(k=>nodeMarkup(k,`left:${coords[k][0]}px;top:${coords[k][1]}px;width:${cardW}px`)).join('')}${buttons}`;
  }
  const isMember=(e,key)=>e.who===key||e.to===key;
  function eventText(e){
    if(e.published>snap.moment)e={...e,source:'metadata',text:''};
    const origin=e.messageId?tag(e.ack&&e.ack<=snap.moment?'已处理':'待确认','summary'):
      e.source==='handoff'?tag('成员摘要','summary'):e.source==='summary'?tag('协作摘要','summary'):e.source==='visible'?tag('公开节选'):'';
    const info=e.text||({message:'仅有收发记录，正文不可见。',start:'已接收分工，开始执行。',resume:'已唤回，继续执行任务。',done:'任务已结束，暂无公开交付文字。',stop:'此任务已中止。',failed:'任务执行失败。'}[e.kind]||'');
    if(info.length>98){
      return `<details class="event-text"><summary>${origin}<span class="preview">${esc(info.slice(0,86))}…</span><span class="reduce">收起</span></summary>${esc(info)}</details>`;
    }
    return `<div class="event-text">${origin}${esc(info)}</div>`;
  }
  function eventCard(e,showJump=true){
    const msg=e.kind==='message';
    const to=msg?`${icon('arrow',14)}<strong>${label(e.to)}</strong>`:'';
    const time=showJump?`<button class="jump" data-jump="${snap.steps.indexOf(e)}" aria-label="定位到 ${hh(e.t)} 的事件">${icon('clock',12)}${hh(e.t)}</button>`:`<time>${hh(e.t)}</time>`;
    return `<article class="event-block">
      <div class="event-head">${avatar(e.who,'mini')}<strong>${label(e.who)}</strong>${to}
        ${msg?(direct(e)?tag('直达','direct'):''):`<span class="mark">${kindName[e.kind]||''}</span>`}${time}
      </div>${eventText(e)}</article>`;
  }
  function inspector(){
    const box=$('inspector'),k=state.selected;
    const list=snap.events.filter(e=>e.kind!=='end'&&(!k||isMember(e,k)));
    const latest=list.slice(-3).reverse();
    if(!k){
      const last=snap.events.at(-1);
      const caption=(!snap.atEnd&&last?.kind!=='end')?'此刻动态':'最近动态';
      box.innerHTML=`<div class="sectionhead"><h2>${caption}</h2><button class="action-link" data-action="all">${icon('chat',14)}全部消息 ${icon('right',13)}</button></div>
        <div>${latest.map(e=>eventCard(e,false)).join('')}</div>`;
      return;
    }
    const a=elements[k],sent=list.filter(e=>e.kind==='message'&&e.who===k).length;
    const received=list.filter(e=>e.kind==='message'&&e.to===k).length;
    const work=list.filter(e=>e.kind==='start'||e.kind==='resume');
    const lastActivity=[...list].reverse().find(e=>e.who===k&&e.kind!=='message'&&e.text);
    const scope=work.at(-1)?.text;
    box.innerHTML=`<div class="role-head">${avatar(k,'big')}<div><h2>${label(k)} ${stateBadge(snap.status[k])}</h2><div class="dimtext">${esc(nickname(k))} · ${esc(k)}</div></div>
      <button class="icon-btn" data-action="clear" aria-label="关闭成员详情">${icon('cross')}</button></div>
      <p class="duty">${esc(a.duty||'职责尚未公开，等待成员交接。')}</p>
      ${scope&&work.length>1?`<p class="detail">${tag('本次职责')}${esc(scope)}</p>`:''}
      <div class="action-row"><button class="action-link" data-action="memberChat">${icon('chat',14)}发出 ${sent} · 收到 ${received}</button><button class="action-link" data-action="memberFlow">${icon('flow',14)}执行轨迹</button></div>
      ${lastActivity?eventCard(lastActivity,false):''}
      ${latest.filter(e=>e!==lastActivity).slice(0,2).map(e=>eventCard(e,false)).join('')}`;
  }
  function messages(){
    const selected=state.who,pair=state.pair,q=state.q.toLowerCase().trim();
    const list=snap.messages.filter(e=>{
      if(selected&&!isMember(e,selected))return false;
      if(pair&&!pair.every(k=>isMember(e,k)))return false;
      if(state.route==='peer'&&!direct(e)||state.route==='lead'&&direct(e))return false;
      return !q||[name(e.who),name(e.to),nickname(e.who),nickname(e.to),e.published>snap.moment?'':e.text,hh(e.t)].join(' ').toLowerCase().includes(q);
    }).reverse();
    for(const b of $('routes').children)b.setAttribute('aria-pressed',state.route===b.dataset.route);
    const filters='<option value="">全部成员</option>'+Object.keys(elements).map(k=>`<option value="${esc(k)}">${label(k)} · ${esc(nickname(k))}</option>`).join('');
    if($('whoFilter').innerHTML!==filters)$('whoFilter').innerHTML=filters;
    $('whoFilter').value=selected;$('search').value=state.q;
    $('pair').innerHTML=pair?`<button data-action="clearPair" aria-label="取消双向通信筛选">${label(pair[0])} ${icon('both',14)} ${label(pair[1])}${icon('cross',14)}</button>`:'';
    $('matches').textContent=`${list.length} 条`;
    $('messages').innerHTML=list.length?`<div class="msg-list">${list.slice(0,state.msgLimit).map(e=>eventCard(e)).join('')}
      ${list.length>state.msgLimit?`<button class="load-more" data-action="moreMsg">展开更早的 ${list.length-state.msgLimit} 条消息</button>`:''}</div>`:
      noResults('暂无匹配消息',snap.atEnd?'可更改成员或消息类型。':'当前回放时点之前没有匹配消息。');
  }

  function intervals(key){
    const ranges=[];let open=null;
    for(const [i,e] of state.run.events.entries()){
      if(e.who!==key)continue;
      if(e.kind==='start'||e.kind==='resume')open={i,from:e.t};
      else if(open&&['done','stop','failed'].includes(e.kind)){
        ranges.push({...open,to:e.t});open=null;
      }
    }
    if(open)ranges.push({...open,to:null});
    return ranges;
  }
  function workflow(){
    const r=state.run;
    const start=r.events[0].t;
    const stop=Math.max(start+1000,r.events.at(-1).t,r.end?r.events.at(-1).t:Math.min(Date.now(),r.events.at(-1).t+3600000));
    const pct=t=>Math.min(100,Math.max(0,(t-start)*100/(stop-start)));
    const keys=Object.keys(elements).slice(1);
    const total=keys.reduce((s,k)=>s+intervals(k).length,0);
    const tracks=keys.map(k=>{
      const bars=intervals(k).map(seg=>{
        const left=Math.min(99,pct(seg.from)),width=Math.min(100-left,Math.max(.8,pct(seg.to||stop)-left));
        const text=`${name(k)} · ${hh(seg.from)} – ${seg.to?hh(seg.to):r.end?'未确认':'执行中'}`;
        return `<button class="bar${seg.from>snap.moment?' dim-bar':''}" style="left:${left}%;width:${width}%" title="${esc(text)}" aria-label="${esc(text)}" data-seek="${seg.i}"></button>`;
      }).join('');
      return `<div class="trackline" style="${tint(k)}"><button class="trackname" title="${esc(name(k))}" data-track="${esc(k)}"><b></b><span>${label(k)}</span></button>
        <div class="track">${bars}${!snap.atEnd?`<i class="needle" style="left:${pct(snap.moment)}%"></i>`:''}</div></div>`;
    }).join('');
    $('timeline').innerHTML=`<div class="sectionhead"><h2>成员执行区间</h2><small>${keys.length} 名子成员 · ${total} 次执行</small></div>
      ${tracks}<div class="axes"><span>${hh(start)}</span><span>${hh(stop)}</span></div>`;
    $('stages').innerHTML=`<div class="stages-box"><div class="sectionhead"><h2>阶段与交接</h2><small>${r.stages.length} 个阶段</small></div>`+r.stages.map((phase,i)=>{
      const index=snap.steps.findIndex(e=>e.t>=phase.t);
      const current=phase===snap.phase,past=phase.t<snap.moment;
      const showDetail=snap.atEnd||(r.stages[i+1]&&snap.moment>=r.stages[i+1].t);
      return `<button class="phase-step ${current?'current':past?'past':''}" data-seek="${index===-1?snap.last:index}">
        <span class="bead"></span><span><strong>${esc(phase.label)}</strong>${phase.detail&&showDetail?`<small>${esc(phase.detail)}</small>`:''}</span><time>${hh(phase.t)}</time></button>`;
    }).join('')+'</div>';
    const k=state.selected;
    const trail=snap.events.filter(e=>e.kind!=='end'&&(!k||isMember(e,k))).reverse();
    $('log').innerHTML=`<div class="log-box"><div class="sectionhead"><h2>${k?label(k)+' · ':''}执行记录</h2>${k?'<button class="action-link" data-action="resetLog">全部成员</button>':`<small>${trail.length} 条</small>`}</div>
      <div>${trail.slice(0,state.logLimit).map(e=>eventCard(e)).join('')||'<div class="detail">此刻尚无执行记录。</div>'}</div>
      ${trail.length>state.logLimit?`<button class="load-more" data-action="moreLog">展开更早的 ${trail.length-state.logLimit} 条记录</button>`:''}</div>`;
  }
  function render(){
    if(!state.run)return;
    elements=state.run.agents;
    if(!elements[state.selected])state.selected='';
    snap=snapshot();frame();
    if(state.tab==='map'){draw();inspector()}
    if(state.tab==='messages')messages();
    if(state.tab==='flow')workflow();
    if(embedded)embedded.afterRender(state.run,snap.atEnd);
  }
  function resetMessages(){
    state.q='';state.who='';state.pair=null;state.route='all';state.msgLimit=24;
  }
  function switchTab(tab){
    state.tab=tab;
    if(tab==='flow')state.logLimit=14;
    render();
  }
  function stopPlaying(){if(timer)clearInterval(timer);timer=null}
  function play(){
    if(timer){stopPlaying();frame();return}
    if(snap.idx===snap.last)state.cursor=0;
    timer=setInterval(()=>{
      if(snap.idx+1>=snap.last){
        state.cursor=null;stopPlaying();announce('已播放至最新事件');
      }else state.cursor=snap.idx+1;
      render();
    },1150);
    render();
  }
  function seek(i,announceTime=true){
    stopPlaying();
    state.cursor=i===null?null:Math.max(0,Math.min(snap.last,+i));
    render();
    if(announceTime)announce(`${hh(snap.moment)} ${$('phase').textContent}`);
  }
  function choose(run,clear){
    if(clear){
      stopPlaying();resetMessages();state.cursor=null;state.selected='';state.logLimit=14;
    }
    state.run=run;
    $('runPicker').value=run.id;
    render();
  }
  function applyData(input){
    state.data=input;
    if(!input.runs?.length){
      $('loading').hidden=false;$('board').hidden=true;
      $('loading').innerHTML=`${icon('signal',30)}<strong>等待本对话启动蜂群</strong><span>识别到子智能体后，将在这里显示分工和通信。</span>`;
      stopPlaying();state.run=null;snap=null;return;
    }
    $('loading').hidden=true;$('board').hidden=false;
    const picks=input.runs.slice().reverse();
    const opts=picks.map(r=>`<option value="${esc(r.id)}">${esc(r.title)} · ${date(r.start)} ${hh(r.events[0].t).slice(0,5)}</option>`).join('');
    if($('runPicker').innerHTML!==opts)$('runPicker').innerHTML=opts;
    const same=input.runs.find(r=>r.id===state.run?.id);
    const run=(state.follow&&state.cursor===null)?picks[0]:same||picks[0];
    const change=run.id!==state.run?.id;
    if(!change&&state.cursor!==null&&snap){
      const prev=snap.steps[snap.idx];
      const pos=run.events.findIndex(e=>e.t===prev.t&&e.kind===prev.kind&&e.who===prev.who&&e.to===prev.to);
      if(pos>=0)state.cursor=pos;
    }
    if(change)announce('已载入 '+run.title);
    choose(run,change);
  }
  let pendingPush=false;
  const side=embedded&&!document.documentElement.hasAttribute('data-mcp');
  if((federated&&!location.search)||side){
    try{
      const events=new EventSource(side?'events':'../events');
      const sync=()=>{if(loading)pendingPush=true;else pull();};
      events.onmessage=sync;
      // Catch changes made while the stream was disconnected.
      events.onopen=()=>{if(lastReceived)sync();};
    }catch{/* Embedded webviews without EventSource still poll snapshots. */}
  }
  async function pull(manual=false){
    if(loading||stopped)return;
    loading=true;
    const abort=new AbortController(),expiry=setTimeout(()=>abort.abort(),6500);
    if(manual)$('refresh').classList.add('pending');
    try{
      const headers={'X-Swarm-View':'1'};
      if(etag&&!manual)headers['If-None-Match']=etag;
      if(embedded){
        const data=await embedded.read(abort.signal,manual);
        lastReceived=Date.now();showNet('ok');
        applyData(data);
        return;
      }
      const res=await fetch('state'+(federated?location.search:''),{headers,cache:'no-store',signal:abort.signal});
      if(res.status!==304&&!res.ok)throw new Error('Unavailable');
      if(stopped)return;
      if(res.status!==304){
        const data=await res.json();
        if(stopped)return;
        lastReceived=Date.now();showNet('ok');applyData(data);
        etag=res.headers.get('ETag')||'';
      }else{
        lastReceived=Date.now();
        if(snap&&state.run&&!state.run.end)frame();
      }
      showNet('ok');
      if(snap)frame();
      if(manual)announce('同步完成');
    }catch(_){
      if(stopped)return;
      showNet('error');
      if(!state.data)$('loading').innerHTML=`${icon('inactive',25)}<strong>尚未连接到本机会话</strong><span>若服务已退出，请让 Codex 重新打开蜂群视窗。</span>`;
      if(snap)frame();
    }finally{
      clearTimeout(expiry);loading=false;$('refresh').classList.remove('pending');
      if(pendingPush){pendingPush=false;queueMicrotask(()=>pull());}
    }
  }
  function about(show){
    $('about').hidden=!show;
    $('connection').setAttribute('aria-expanded',show);$('settings').setAttribute('aria-expanded',show);
  }
  $('refresh').onclick=()=>pull(true);
  $('connection').onclick=$('settings').onclick=()=>about($('about').hidden);
  $('closeAbout').onclick=()=>about(false);
  $('shutdown').onclick=()=>$('confirm').showModal();
  $('cancel').onclick=()=>$('confirm').close();
  $('stop').onclick=async()=>{
    $('confirm').close();
    try{
      const result=await fetch('stop',{method:'POST',headers:{'X-Swarm-View':'1'}});
      if(!result.ok)throw new Error();
      stopped=true;clearInterval(heartbeat);stopPlaying();about(false);showNet('paused');
      $('shutdown').disabled=true;
      if(snap)frame();
    }catch(_){showNet('error')}
  };
  $('runPicker').onchange=e=>{
    state.follow=false;
    choose(state.data.runs.find(r=>r.id===e.target.value),true);
  };
  $('follow').onclick=()=>{
    state.follow=!state.follow;
    if(state.follow)choose(state.data.runs.at(-1),true);
    else frame();
    announce(state.follow?'跟随最新协作':'已固定此批次');
  };
  $('prev').onclick=()=>seek(snap.idx-1);
  $('next').onclick=()=>seek(snap.idx+1>=snap.last?null:snap.idx+1);
  $('latest').onclick=()=>{
    if(state.follow&&state.data.runs.at(-1).id!==state.run.id)choose(state.data.runs.at(-1),true);
    else seek(null);
  };
  $('play').onclick=play;
  $('scrubber').oninput=e=>seek(Number(e.target.value)>=snap.last?null:Number(e.target.value),false);
  $('whoFilter').onchange=e=>{state.pair=null;state.who=e.target.value;state.msgLimit=24;messages()};
  $('search').oninput=e=>{state.q=e.target.value;state.msgLimit=24;messages()};
  $('board').addEventListener('click',event=>{
    const el=event.target.closest('button');
    if(!el||!snap)return;
    const d=el.dataset;
    if(d.tab){
      if(d.tab==='flow'&&state.tab!=='flow')state.selected='';
      switchTab(d.tab);
    }else if(d.member){
      state.selected=state.selected===d.member?'':d.member;
      inspector();draw();
      $('graph').querySelectorAll('[data-member]').forEach(b=>{if(b.dataset.member===d.member)b.focus({preventScroll:true})});
      announce(state.selected?name(state.selected)+'，'+(elements[state.selected].duty||names[snap.status[state.selected]]):'所有成员');
    }else if(d.link){
      resetMessages();state.pair=d.link.split('~');switchTab('messages');
    }else if(d.route){
      state.pair=null;state.route=d.route;state.msgLimit=24;messages();
    }else if(d.jump!==undefined){
      const event=snap.steps[+d.jump];
      state.selected=event.who;state.tab='map';seek(+d.jump);
      $('tabs').scrollIntoView({block:'nearest'});
    }else if(d.seek!==undefined){
      seek(+d.seek>=snap.last?null:+d.seek);
    }else if(d.track){
      state.selected=d.track===state.selected?'':d.track;state.logLimit=14;workflow();
    }else if(d.action){
      switch(d.action){
        case 'all':resetMessages();switchTab('messages');break;
        case 'clear':state.selected='';draw();inspector();break;
        case 'memberChat':resetMessages();state.who=state.selected;switchTab('messages');break;
        case 'memberFlow':switchTab('flow');break;
        case 'clearPair':state.pair=null;messages();break;
        case 'moreMsg':state.msgLimit+=32;messages();break;
        case 'moreLog':state.logLimit+=24;workflow();break;
        case 'resetLog':state.selected='';workflow();break;
      }
    }
  });
  let width=0;
  new ResizeObserver(()=>{
    if($('graph').clientWidth===width)return;
    width=$('graph').clientWidth;
    if(snap&&state.tab==='map')draw();
  }).observe($('graph'));
  document.addEventListener('visibilitychange',()=>{if(document.hidden){stopPlaying();if(snap)frame()}else pull()});
  showNet('pending');
  pull();
  heartbeat=setInterval(()=>{if(!document.hidden||(side&&state.run?.status==='running')||Date.now()-lastReceived>45000)pull()},2000);
})();
