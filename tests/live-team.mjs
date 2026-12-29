import assert from 'node:assert/strict';
import {randomInt} from 'node:crypto';
import {providers} from '../host/providers.mjs';
import {startTeam} from '../host/team.mjs';
import {store} from '../host/store.mjs';

if(process.argv[2]!=='--live') throw Error('实际调用会消耗额度，请显式使用 --live');
const runtime=await providers();
const file='.swarm-local/live.sqlite';
const database=store(file);
try {
  const team=[];
  for(const [id,role] of [['deepseek','主控'],['antigravity','求和并发给 M2'],['codex','独立核验并回复 M1']]){
    const info=await runtime.probe(id);
    const model=id==='deepseek'?(info.models.find(m=>m.includes('deepseek-flash'))||info.model):info.model;
    const options=model===info.model?info:await runtime.probe(id,model);
    team.push({id,role,model,effort:options.efforts.includes('low')?'low':''});
    console.log(id,model);
  }
  const a=randomInt(20,50),b=randomInt(30,50),sum=a+b;
  const goal='文字通信验收，禁止工具。主控只分工，不要预先计算，必须把下列通信规则明确写进各自分工。M1 首次计算 '+a+'+'+b+'，必须用 messages 给 M2 发 SUM=实际数字。M2 未收到 SUM 时只报告等候并留空 messages。M2 收到 SUM 后独立算两倍，必须用 messages 给 M1 发 DOUBLE=实际数字，且只发一次。M1 收到 DOUBLE 后在 report 写出两项实际数字，此时 messages 为空。两位都不要重复发信。主控最后核对报告，回答这两个数字。';
  let seen=0;
  const batch=startTeam({goal,team},runtime,state=>{
    database.save(state);
    for(const e of state.run.events.slice(seen))console.log(e.seq,e.who,e.kind,e.to,e.text.slice(0,160));
    seen=state.run.events.length;
  });
  const timer=setTimeout(batch.cancel,240000);
  try {await batch.finished;}finally{clearTimeout(timer);}
  const {run}=database.read(batch.run.id);
  console.log(run.status,run.sessions,run.result.slice(0,300));
  assert.equal(run.status,'done');
  assert.deepEqual(run.sessions,{lead:1,M1:1,M2:1});
  for(const [sender,target,mark] of [['M1','M2','SUM='+sum],['M2','M1','DOUBLE='+2*sum]])
    assert.ok(run.events.some(e=>e.who==='/root/'+sender&&e.to==='/root/'+target&&e.ack&&e.text.includes(mark)));
  assert.ok(run.result.includes(String(sum)) && run.result.includes(String(2*sum)));
} finally {database.close();}
