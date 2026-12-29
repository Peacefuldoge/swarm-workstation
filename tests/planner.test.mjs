import test from 'node:test';
import assert from 'node:assert/strict';
import {delivery} from '../host/providers.mjs';
import {graph,bounds,options,schedule} from '../host/planner.mjs';
const bridge=await delivery();
const plan={scope:['src','tests'],team:[{id:'lead'},{id:'p'}],maxMembers:2};
const raw={jobs:[
  {id:'M1',provider:'p',task:'write',files:['src/math.py'],dependsOn:[]},
  {id:'M2',provider:'p',task:'test',files:['tests/test_math.py'],dependsOn:['M1']}
],tests:['tests/test_math.py']};
test('graph validation rejects invalid dependencies, paths, providers and over-budget plans',()=>{
  assert.deepEqual(graph(raw,plan,bridge).tests,raw.tests);
  for(const change of [
    x=>{x.tests=x.jobs[1].files=['tests/not_a_suite.mjs'];},
    x=>x.jobs[0].dependsOn.push('M2'),x=>x.jobs[1].dependsOn.push('M9'),
    x=>x.jobs[0].files.push('tests/test_math.py'),x=>x.jobs[0].files.push('src/../other.py'),
    x=>x.jobs[0].files.push('src/credentials.json'),x=>x.jobs[0].files.push('src2/d.py'),
    x=>x.jobs[0].provider='unlisted'
  ]){
    const candidate=structuredClone(raw);
    change(candidate);
    assert.throws(()=>graph(candidate,plan,bridge));
  }
  assert.throws(()=>graph(raw,{...plan,maxMembers:1},bridge));
  assert.throws(()=>bounds({maxMembers:10}));
  assert.throws(()=>bounds({maxMembers:0}));
});
test('host selection moves model with provider, retains role and respects cap',()=>{
  for(const id of ['deepseek','antigravity','codex']){
    const {plan,pauseAfter}=options(['--apply','examples/validate-metrics.json','--lead',id,'--max-members','2','--plan-only']);
    assert.equal(plan.team[0].id,id);
    assert.match(plan.team.find(s=>s.id==='deepseek').model,/deepseek-account/);
    assert.equal(plan.team[0].role,'主控');
    assert.equal(pauseAfter,'plan');
    assert.equal(bounds(plan).max,2);
  }
});
test('independent slow work cannot block a ready dependent', {timeout:2000},async()=>{
  const slow=Promise.withResolvers();
  const pending={A:'start',B:'start',C:'start'};
  const order=[];
  await schedule({A:{dependsOn:[]},B:{dependsOn:[]},C:{dependsOn:['A']}},pending,async id=>{
    if(id==='B')await slow.promise;
    order.push(id);
    if(id==='C')slow.resolve();
    delete pending[id];
  },new AbortController().signal,()=>{});
  assert.deepEqual(order,['A','C','B']);
});
