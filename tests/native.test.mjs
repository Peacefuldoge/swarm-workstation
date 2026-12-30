import {test} from 'node:test';
import assert from 'node:assert/strict';
import {spawn,execFileSync} from 'node:child_process';
import {createInterface} from 'node:readline';
import {mkdtemp,realpath,rm,writeFile,mkdir,symlink} from 'node:fs/promises';
import {pathToFileURL} from 'node:url';
import {join} from 'node:path';
import {tmpdir} from 'node:os';
import {binding,controls,panelAction,repairGitEnv,projectRoot,router} from '../host/native.mjs';
import {connection,desktopPatch,codexFlags} from '../host/chat.mjs';
import {cardData,visual,progress} from '../host/progress.mjs';
import {documentCard} from '../host/card.mjs';
import {manage} from '../host/refresh.mjs';
import {cp,appendFile} from 'node:fs/promises';
import {bridge} from '../host/providers.mjs';

test('registered stdio loads changed UI assets without dropping the MCP connection',{timeout:30000},async t=>{
  const dir=await mkdtemp(join(tmpdir(),'swarm-generation-'));
  t.after(()=>rm(dir,{recursive:true,force:true,maxRetries:3}));
  await cp('host',join(dir,'host'),{recursive:true});
  await cp('native-swarm/assets/panel',join(dir,'native-swarm/assets/panel'),{recursive:true});
  const child=spawn(process.execPath,[join(dir,'host/native.mjs'),'codex','--registered',
    '--allow-dir',process.cwd(),'--scope','host/metrics.mjs'],{
    windowsHide:true,env:{...process.env,SWARM_BRIDGE_HOME:bridge}});
  t.after(()=>child.kill());
  const lines=createInterface({input:child.stdout})[Symbol.asyncIterator]();
  let n=0;
  async function call(method,params){
    child.stdin.write(JSON.stringify({id:++n,jsonrpc:'2.0',method,params})+'\n');
    const reply=JSON.parse((await lines.next()).value);
    assert.ok(reply.result&&!reply.result.isError,JSON.stringify(reply).slice(0,300));
    return reply.result;
  }
  await call('initialize',{protocolVersion:'2025-06-18',capabilities:{},clientInfo:{name:'test',version:'1'}});
  child.stdin.write('{"jsonrpc":"2.0","method":"notifications/initialized"}\n');
  const read=async()=> (await call('resources/read',{uri:'ui://workstation/progress.html'})).contents[0].text;
  assert.ok(!(await read()).includes('generation-marker'));
  await appendFile(join(dir,'host/report.css'),'\n/* generation-marker */');
  await call('tools/call',{name:'swarm_explore',arguments:{project:process.cwd()}});
  assert.ok((await read()).includes('generation-marker'));
});

test('generation swap waits for idle, keeps the MCP transport and closes the old router once',async()=>{
  let version=1,running=true;
  const closed=[];
  const make=n=>({active:()=>running,invoke:()=>n,close:()=>closed.push(n),cardPage:'page'+n});
  const api=manage(make(1),()=>version,make);
  version=2;
  assert.equal(await api.invoke('explore'),1);
  running=false;
  assert.equal(await api.invoke('status'),1);
  assert.deepEqual(await Promise.all([api.invoke('explore'),api.invoke('explore')]),[2,2]);
  assert.equal(api.cardPage,'page2');
  assert.deepEqual(closed,[1]);
  await api.close();
  assert.deepEqual(closed,[1,2]);
});

test('side panel picks up an update after the active scheduler finishes',async t=>{
  let version=1,running=true;
  const session=id=>({active:async()=>running,invoke:async()=>id,close:async()=>{}});
  const api=manage(session(version),()=>version,async id=>session(id));
  t.after(()=>api.close());
  version++;
  assert.equal(await api.invoke('panel',{view:'side'}),1);
  running=false;
  assert.equal(await api.invoke('panel',{view:'side'}),2);
});

test('native timeline keeps handoffs and review outcomes without publishing project data',()=>{
  const graph=[{id:'M1',provider:'codex',files:['private.py'],task:'private task',dependsOn:[]}];
  const run={id:'abc',title:'代码交付',status:'done',start:1,end:4,graph,
    agents:{'/root':{name:'deepseek'},'/root/M1':{name:'codex',duty:'private duties'}},
    sessions:{lead:1,M1:1},events:[
      {who:'/root',to:'/root/M1',kind:'message',text:'swarm/123 · private task',t:1},
      {who:'/root/M1',to:'/root',kind:'message',text:'交付 0123456789',t:2},
      {who:'/root',kind:'failed',text:'private log',t:3}
    ]};
  const data=progress({run,kind:'code',tests:['private.py'],
    models:{lead:{model:'["private account","flash"]'},M1:{model:'<script>bad</script>'}}});
  const summary={status:'done',lead:'deepseek',graph,commits:[{id:'M1',sha:'0123456789'}],
    checks:[{sha:'abcdef12',passed:true,approved:false,issues:[{reason:'private reason'}]}],[visual]:data};
  assert.ok(!JSON.stringify({...summary}).includes('events'));
  const card=cardData({...summary});
  assert.equal(card.run.metrics.messages,2);
  assert.equal(card.run.agents['/root/M1'].role,'M1 · 测试');
  assert.doesNotMatch(JSON.stringify(card),/private/);
  const html=documentCard(card);
  assert.doesNotMatch(html,/<script|private/i);
  assert.match(html,/退回 · 1 项/);
  assert.match(html,/提交交付 · 01234567/);
});

test('native client binding, desktop patch and Git environment preserve user settings',()=>{
  const config=binding(['deepseek','--scope','src','--scope','tests','--max-members','2']);
  assert.equal(config.max,2);
  assert.deepEqual(config.scope,['src','tests']);
  assert.throws(()=>binding(['other']));
  assert.throws(()=>binding(['codex','--max-members','9']));
  const conn=connection(config);
  assert.ok(codexFlags(conn).includes('mcp_servers.workstation.args='+JSON.stringify(conn.args)));
  const original='- id: custom\n  config: {}\n';
  const text=desktopPatch(original,conn);
  assert.ok(text.startsWith(original));
  assert.equal(desktopPatch(text,conn),text);
  assert.equal(desktopPatch('[]',conn).includes('\n[]\n'),false);
  assert.throws(()=>desktopPatch('{"not":"standard"}',conn));
  const env={GIT_CONFIG_COUNT:'3',GIT_CONFIG_VALUE_0:'lost',GIT_CONFIG_KEY_1:'test.name',GIT_CONFIG_VALUE_1:'ok',GIT_CONFIG_KEY_2:'lost'};
  repairGitEnv(env);
  assert.deepEqual(env,{GIT_CONFIG_COUNT:'1',GIT_CONFIG_KEY_0:'test.name',GIT_CONFIG_VALUE_0:'ok'});
});

test('registered MCP wire pins repository and scope and refuses a second root',{timeout:30000},async t=>{
  const {command,args}=connection(binding(['codex','--scope','host/metrics.mjs','--no-open']));
  const proc=spawn(command,[...args,'--registered'],{windowsHide:true});
  t.after(()=>proc.kill());
  const replies=createInterface({input:proc.stdout})[Symbol.asyncIterator]();
  let id=0;
  async function request(method,params){
    proc.stdin.write(JSON.stringify({id:++id,jsonrpc:'2.0',method,params})+'\n');
    const msg=JSON.parse((await replies.next()).value);
    assert.equal(msg.id,id);
    assert.ok(msg.result,JSON.stringify(msg.error));
    return msg.result;
  }
  await request('initialize',{protocolVersion:'2025-06-18',capabilities:{},clientInfo:{name:'offline',version:'1'}});
  proc.stdin.write('{"jsonrpc":"2.0","method":"notifications/initialized"}\n');
  const {tools}=await request('tools/list',{});
  assert.equal(tools.length,5);
  const uri=tools.find(t=>t.name==='swarm_panel')._meta.ui.resourceUri;
  for(const name of ['swarm_start','swarm_resume']){
    assert.equal(tools.find(t=>t.name===name)._meta?.ui,undefined);
  }
  assert.deepEqual(tools.find(t=>t.name==='swarm_panel').inputSchema.properties.view.enum,['inline','side']);
  const {contents}=await request('resources/read',{uri});
  assert.equal(contents[0].mimeType,'text/html;profile=mcp-app');
  assert.match(contents[0].text,/ui\/initialize/);
  const call=(params)=>request('tools/call',{name:'swarm_explore',arguments:params});
  assert.ok((await call({project:tmpdir()})).isError);
  const project=process.cwd();
  const data=JSON.parse((await call({project})).content[0].text);
  assert.deepEqual(data.index,['host/metrics.mjs']);
  assert.ok((await call({project,read:['README.md']})).isError);
  assert.ok((await call({project,root:tmpdir()})).isError);
});

for(const registered of [false,true])
test((registered?'registered auto-panel: ':'')+'goal alone starts a visualized code run without a plan file and survives reconnect',{timeout:90000},async t=>{
  const parent=await realpath(await mkdtemp(join(tmpdir(),'native-swarm-')));
  t.after(()=>rm(parent,{recursive:true,force:true}));
  const root=join(parent,'repo');
  const git=(...args)=>execFileSync('git',['-C',root,...args],{encoding:'utf8'}).trim();
  execFileSync('git',['init','-q',root]);
  git('config','user.name','Test');
  git('config','user.email','test@example.invalid');
  await writeFile(join(root,'readme.txt'),'visible');
  git('add','readme.txt');
  git('-c','commit.gpgSign=false','commit','-qm','base');
  const base=git('rev-parse','HEAD');
  const config={...binding(['antigravity','--root',root,'--max-members','1',...(registered?['--registered']:[])]),file:join(parent,'test.sqlite')};
  const rt={list:['antigravity','codex'].map(id=>({id})),scrub:String,validate(){},
    probe:async()=>({model:'test'}),open:()=>({close(){},async ask(prompt){
      const input=JSON.parse(prompt.split('\n').at(-1));
      if(input.sha)return JSON.stringify({sha:input.sha,approved:true,issues:[]});
      if(input.job)return JSON.stringify({files:{'unit.test.mjs':"import test from 'node:test'; test('ok',()=>{});"}});
      if(input.index)return '{"read":["readme.txt"]}';
      assert.equal(input.sources['readme.txt'],'visible');
      return JSON.stringify({jobs:[{id:'M1',provider:'codex',task:'test',dependsOn:[],files:['unit.test.mjs']}],tests:['unit.test.mjs']});
    }})};
  const api=await controls(config,rt);
  try{
    await assert.rejects(api.start({goal:'test'}),/explore/);
    await api.explore({});
    await assert.rejects(api.start({goal:'test',maxMembers:2}),/上限/);
    const current=await api.start({goal:'test'});
    assert.equal(current.status,'running');
    assert.equal(current.autoOpen,'native');
    assert.equal(current.documentPath,undefined);
    assert.match(current.panelAction,/native browser/);
    await assert.rejects(api.panel({view:'browser'}),/仅支持原生/);
    {
      const events=await fetch(current.sideUrl+'events',{signal:AbortSignal.timeout(20000)});
      const reader=events.body.getReader();
      const first=await (await fetch(current.sideUrl+'snapshot')).json();
      assert.equal(first.run.id,current.id);
      assert.equal(first.status,'running');
      let stream='';
      while(!stream.includes('data: update')){
        const chunk=await reader.read();
        if(chunk.done)break;
        stream+=new TextDecoder().decode(chunk.value);
      }
      assert.match(stream,/data: update/);
      await reader.cancel();
    }
    await assert.rejects(api.start({goal:'more'}),/运行/);
    const done=await api.status({waitSeconds:24});
    assert.equal(done.status,'done',done.result);
    assert.equal((await (await fetch(current.sideUrl+'snapshot')).json()).status,'done');
    // A new session can start a run while the old one is still displaying its result.
    const viewer=await controls({...config,quiet:true},rt);
    try{
      const panel=await viewer.panel({view:'side'});
      assert.equal(panel.id,done.id);
      assert.equal((await viewer.status({})).id,done.id);
      const html=await (await fetch(panel.sideUrl)).text();
      assert.deepEqual([...html.matchAll(/<button [^>]*data-tab="(\w+)"/g)].map(m=>m[1]),
        ['map','messages','flow','delivery']);
      assert.equal((await (await fetch(panel.sideUrl+'snapshot')).json()).status,'done');
      await viewer.explore({});
      const next=await viewer.start({goal:'second'});
      assert.equal(next.autoOpen,'disabled');
      assert.equal(next.sideUrl,undefined);
      assert.notEqual(next.id,current.id);
      assert.equal((await api.status({})).id,current.id);
      assert.equal((await (await fetch(current.sideUrl+'snapshot')).json()).run.id,current.id);
      assert.equal((await viewer.status({waitSeconds:24})).status,'done');
    }finally{await viewer.close();}
    const {sideUrl}=await api.panel({view:'side'});
    const snap=await (await fetch(sideUrl+'snapshot')).json();
    assert.equal(snap.status,'done');
    assert.equal(snap.nodes[0].provider,'codex');
    assert.ok(!JSON.stringify(snap).includes('unit.test.mjs'));
    assert.equal((await fetch(sideUrl+'resume',{method:'POST'})).status,404);
    assert.equal(git('rev-parse',done.branch),done.checks[0].sha);
    assert.equal(git('rev-parse','HEAD'),base);
    await api.close();
    const again=await controls(config,rt);
    assert.notEqual((await again.status({})).id,done.id);
    await assert.rejects(again.resume({id:done.id}),/可续作/);
  }finally{await api.close();}
});

test('one registration switches conversation roots and rejects ambiguous and escaped paths',{timeout:30000},async t=>{
  const base=await realpath(await mkdtemp(join(tmpdir(),'chat-roots-')));
  t.after(()=>rm(base,{recursive:true,force:true}));
  const dev=join(base,'dev'),a=join(dev,'first project'),b=join(dev,'second');
  for(const [root,file] of [[a,'a.py'],[b,'b.py']]){
    const git=(...args)=>execFileSync('git',['-C',root,...args],{encoding:'utf8'});
    await mkdir(join(root,'src'),{recursive:true});
    git('init','-q');
    await writeFile(join(root,file),'# data');
    git('add',file);
    git('-c','user.name=Fixture','-c','user.email=fixture@example.invalid','-c','commit.gpgSign=false','commit','-qm','baseline');
  }
  const rootA=pathToFileURL(a).href,rootB=pathToFileURL(b).href;
  const config=binding(['deepseek','--registered','--allow-dir',dev]);
  // Switch projects in a single live stdio connection without a project argument.
  const {command,args}=connection(config);
  const proc=spawn(command,[...args,'--registered'],{windowsHide:true});
  t.after(()=>proc.kill());
  const replies=createInterface({input:proc.stdout})[Symbol.asyncIterator]();
  const send=msg=>proc.stdin.write(JSON.stringify({jsonrpc:'2.0',...msg})+'\n');
  const receive=async()=>JSON.parse((await replies.next()).value);
  send({id:1,method:'initialize',params:{protocolVersion:'2025-06-18',
    capabilities:{roots:{listChanged:true}},clientInfo:{name:'offline',version:'1'}}});
  assert.ok((await receive()).result);
  send({method:'notifications/initialized'});
  for(const [id,uri,file] of [[2,rootA,'a.py'],[3,rootB,'b.py']]){
    send({id,method:'tools/call',params:{name:'swarm_explore',arguments:{}}});
    const query=await receive();
    assert.equal(query.method,'roots/list');
    send({id:query.id,result:{roots:[{uri}]}});
    const reply=await receive();
    assert.equal(reply.id,id);
    assert.deepEqual(JSON.parse(reply.result.content[0].text).index,[file]);
  }
  const rt=await router(config,{list:[],scrub:String});
  t.after(()=>rt.close());
  const call=(args,roots)=>rt.invoke('explore',args,roots);
  assert.deepEqual((await call({},[rootA])).index,['a.py']);
  assert.deepEqual((await call({},[rootB])).index,['b.py']);
  assert.equal((await call({project:join(a,'src')},[])).project,a);
  assert.equal((await call({project:b},[rootA,rootB])).project,b);
  await assert.rejects(call({},[rootA,rootB]));
  await assert.rejects(call({},[]));
  await assert.rejects(call({project:a},[rootB]));
  await assert.rejects(call({project:base},[]));
  await assert.rejects(call({project:'../other'},[]));
  await mkdir(join(base,'dev-other'));
  await symlink(join(base,'dev-other'),join(dev,'escape'),'junction');
  assert.throws(()=>projectRoot([dev],join(dev,'escape')),/授权/);
  if(process.platform==='win32'){
    assert.equal(projectRoot([dev],a[0].toLowerCase()+a.slice(1)),a);
  }
});

test('native opening uses the harness only',()=>{
  assert.match(panelAction('deepseek'),/sidebar plugin/);
  assert.match(panelAction('codex'),/placement right/);
  assert.match(panelAction('antigravity'),/built-in browser/);
  assert.ok(!connection(binding(['deepseek','--registered'])).args.includes('--no-open'));
});
