import test from 'node:test';
import assert from 'node:assert/strict';
import {createServer} from 'node:http';
import {fileURLToPath} from 'node:url';
import {mkdtemp,writeFile,unlink,rmdir} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {localApi,providers} from '../host/providers.mjs';
import {startTeam} from '../host/team.mjs';
import {serve} from '../host/server.mjs';

const plan={goal:'检查',team:['deepseek','local','codex','antigravity'].map(id=>({id,role:id}))};
const runtime={validate(){},scrub:String};
const decode=prompt=>JSON.parse(prompt.split('\n').at(-1));
test('peer replies bypass the coordinator and third parties, with a hard round limit',async()=>{
  const calls=[];
  const batch=startTeam(plan,{...runtime,async turn(spec,prompt){
    const data=decode(prompt);
    calls.push([spec.id,data]);
    if(data.members)return '{"M1":"A","M2":"B","M3":"C"}';
    if(data.reports)return 'final';
    if(data.job==='C')return '{"report":"ok","messages":[]}';
    const to=data.job==='A'?'M2':'M1';
    return JSON.stringify({report:'ok',messages:data.peers.length?[{from:'lead',to,text:'peer-only'}]:[]});
  }});
  await batch.finished;
  assert.equal(batch.run.status,'done');
  assert.equal(calls.length,9);
  assert.ok(calls.filter(([id])=>['deepseek','antigravity'].includes(id))
    .every(call=>!JSON.stringify(call).includes('peer-only')));
  const events=batch.run.events.filter(e=>e.text==='peer-only');
  assert.equal(events.length,4);
  assert.deepEqual([events[0].who,events[0].to],['/root/M2','/root/M1']);
  assert.equal(calls.find(([id,d])=>id==='codex' && d.previous)[1].received[0].from,'M1');
});
test('invalid recipients and malformed replies stop synthesis',async()=>{
  for(const value of ['not json','{"report":"ok","messages":[{"to":"unknown","text":"x"}]}']){
    const b=startTeam(plan,{...runtime,async turn(_,p){
      return decode(p).members?'{"M1":"A","M2":"B","M3":"C"}':value;
    }});
    await b.finished;
    assert.equal(b.run.status,'failed');
    assert.ok(!b.run.events.some(e=>e.text==='x'));
  }
});
test('cancellation aborts the active provider',async()=>{
  const b=startTeam(plan,{...runtime,turn:(_,p,signal)=>new Promise((_,fail)=>{
    signal.addEventListener('abort',()=>fail(Error('aborted')));
  })});
  b.cancel();
  await b.finished;
  assert.equal(b.run.status,'stop');
});
test('only loopback, private path and same-origin JSON can start teams',async t=>{
  assert.throws(()=>localApi('http://example.com/v1'));
  const host=await serve({...runtime,list:[]});
  t.after(host.close);
  assert.equal((await fetch(new URL('/',host.url))).status,403);
  const r=await fetch(host.url+'start',{method:'POST',headers:{Origin:'https://example.com','Content-Type':'application/json'},body:'{}'});
  assert.equal(r.status,403);
});
test('Bridge engine, bidirectional local HTTP and ACP relay and panel snapshot',async t=>{
  const fake=createServer(async(req,res)=>{
    if(req.url==='/v1/models')return res.end('{"data":[{"id":"qwen-test"}]}');
    assert.equal(req.url,'/v1/chat/completions');
    let body='';
    for await(const part of req)body+=part;
    const data=decode(JSON.parse(body).messages[0].content);
    const content=data.members?'{"M1":"A","M2":"B","M3":"C"}':data.reports?'summary':
      JSON.stringify({report:'checked',messages:data.job==='A'&&!data.previous?[{to:'M2',text:'verify'}]:[]});
    res.end(JSON.stringify({choices:[{message:{content},finish_reason:'stop'}]}));
  });
  await new Promise(ok=>fake.listen(0,'127.0.0.1',ok));
  t.after(()=>fake.close());
  const old=process.env.SWARM_LOCAL_URL;
  const folder=await mkdtemp(join(tmpdir(),'host-test-'));
  const file=join(folder,'config.json');
  await writeFile(file,JSON.stringify({agents:{peer:{name:'Offline ACP',command:process.execPath,
    args:[fileURLToPath(new URL('./host-peer.mjs',import.meta.url))]}}}));
  const previous=process.env.SWARM_BRIDGE_CONFIG;
  process.env.SWARM_BRIDGE_CONFIG=file;
  t.after(async()=>{
    if(previous)process.env.SWARM_BRIDGE_CONFIG=previous;else delete process.env.SWARM_BRIDGE_CONFIG;
    await unlink(file);
    await rmdir(folder);
  });
  process.env.SWARM_LOCAL_URL='http://127.0.0.1:'+fake.address().port+'/v1';
  t.after(()=>{if(old)process.env.SWARM_LOCAL_URL=old;else delete process.env.SWARM_LOCAL_URL;});
  const services=await providers();
  const host=await serve(services);
  t.after(host.close);
  const post=async(route,data)=>{
    const res=await fetch(host.url+route,{method:'POST',headers:{Origin:new URL(host.url).origin,
      'Content-Type':'application/json'},body:JSON.stringify(data)});
    return res.json();
  };
  const info=await post('probe',{id:'local'});
  assert.equal(info.model,'qwen-test');
  assert.throws(()=>services.validate({id:'local',model:info.model,effort:'high'}));
  const team=plan.team.map(x=>({...x,id:'local',model:info.model,effort:''}));
  const peer=await post('probe',{id:'peer'});
  assert.equal(peer.model,'test');
  team[2]={...team[2],id:'peer',model:peer.model};
  const started=await post('start',{goal:'test',team});
  assert.ok(started.id,JSON.stringify(started));
  let status;
  for(let i=0;i<120;i++){
    status=await (await fetch(host.url+'status')).json();
    if(status.status!=='running')break;
    await new Promise(ok=>setTimeout(ok,100));
  }
  assert.equal(status.result,'summary');
  const state=await (await fetch(host.url+'panel/state',{headers:{'X-Swarm-View':'1'}})).json();
  assert.equal(state.runs[0].id,started.id);
  assert.ok(state.runs[0].events.some(e=>e.text==='verify' && e.to==='/root/M2'));
  assert.ok(state.runs[0].events.some(e=>e.text==='verified' && e.to==='/root/M1'));
});
