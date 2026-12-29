// Shared by the live delivery tab and DeepSeek's script-free document viewer.
// Keep this function self-contained so the MCP resource can use it offline.
export function report(card,documentMode=false){
  const {run,nodes,checks}=card;
  const esc=x=>String(x??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;');
  const clock=t=>new Date(t).toLocaleTimeString('zh-CN',{hour12:false});
  const agents=run?.agents||{};
  const m=run?.metrics||{};
  const label=key=>esc(agents[key]?.role||key);
  const badge=(txt,mode='')=>'<strong class="mark '+mode+'">'+esc(txt)+'</strong>';
  const group=(title,html)=>'<section class="sheet"><h2>'+title+'</h2>'+html+'</section>';
  const row=(title,info,tail='')=>'<div class="entry"><div><b>'+title+'</b><p>'+info+'</p></div>'+tail+'</div>';
  const state=({running:'协作中',paused:'已暂停',done:'已合并',failed:'失败',stop:'已取消'})[card.status]||'待命';
  const phase=({plan:'规划',work:'开发',test:'测试',review:'审查',done:'完成'})[card.phase];
  const events=run?.events||[];
  const stats=[['会话',m.sessions],['消息',m.messages],['成员互发',m.peerMessages],['提交',card.commits]];
  let html='<div class="report"><div class="spread"><b>'+esc(card.lead)+' · '+state+'</b><small>'+
    esc(phase)+' · '+(events.length?clock(events.at(-1).t):'')+'</small></div>'+
    '<div class="totals">'+stats.map(([k,v])=>'<div><b>'+esc(v??0)+'</b>'+k+'</div>').join('')+'</div>';
  if(documentMode){
    const lead='<div class="vertex"><strong>主控 · '+esc(card.lead)+'</strong><p>'+esc(agents['/root']?.duty)+'</p></div>';
    const members=nodes.map(n=>'<div class="vertex"><strong>'+label('/root/'+n.id)+' · '+esc(n.provider)+
      '</strong><p>'+esc(agents['/root/'+n.id]?.duty)+'</p></div>').join('');
    html+=group('协作图','<div class="tree">'+lead+(members?'<div class="stem"></div><div class="children">'+members+'</div>':'')+'</div>');
  }
  html+=group('任务依赖与提交',nodes.map(n=>{
    const commits=(n.commits||[]).map(esc).join(' → ');
    const desc=esc(n.provider)+(n.language?' · '+esc(n.language):'')+' · '+esc(n.count)+' 个文件'+(commits?' · '+commits:'');
    return row(esc(n.after.join(' + ')||'主控')+' → '+esc(n.id),desc,
      n.waiting?badge(commits?'返工中':'待交付','wait'):badge('已交付'));
  }).join('')||'<p>等待主控分配任务</p>');
  html+=group('集成与验收', (card.branch?'<p>分支 · '+esc(card.branch)+'</p>':'')+
    (checks.map((c,i)=>{
      const suites=(c.suites||[]).map(s=>esc(s.kind)+(s.passed?' ✓':' ×')).join(' · ');
      const verdict=c.approved===undefined?'待审':c.approved?'审查通过':'退回'+(c.issues?' · '+esc(c.issues)+' 项':'');
      return row('第 '+(i+1)+' 次 · '+esc(c.sha),(c.passed?'测试通过':'测试失败')+(suites?' · '+suites:''),
        badge(verdict,c.approved?'':'wait'));
    }).join('')||'<p>暂无集成记录</p>'));
  if(documentMode){
    const messages=events.filter(e=>e.kind==='message');
    html+=group('消息 · '+messages.length,messages.map(e=>row(label(e.who)+' → '+label(e.to),
      esc(e.text),'<small>'+clock(e.t)+'</small>')).join('')||'<p>暂无消息</p>');
    html+=group('工作流 · '+events.length+' 个事件','<div class="trail">'+events.map(e=>
      row(label(e.who),esc(e.text),'<small>'+clock(e.t)+'</small>')).join('')+'</div>');
  }
  return html+'<p class="hint">'+(documentMode?'只读快照，重新打开文件可查看更新。':'交付明细始终显示最新状态。')+
    '可在对话中说「在浏览器打开完整工作台」查看任务正文、管理批次。</p></div>';
}
