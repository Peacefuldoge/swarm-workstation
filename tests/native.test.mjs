import {test} from 'node:test';
import assert from 'node:assert/strict';
import {spawn,execFileSync} from 'node:child_process';
import {createInterface} from 'node:readline';
import {mkdtemp,realpath,rm,writeFile} from 'node:fs/promises';
import {join} from 'node:path';
import {tmpdir} from 'node:os';
import {binding,controls,repairGitEnv} from '../host/native.mjs';
import {connection,desktopPatch,codexFlags} from '../host/chat.mjs';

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
  const call=(params)=>request('tools/call',{name:'swarm_explore',arguments:params});
  assert.ok((await call({project:tmpdir()})).isError);
  const project=process.cwd();
  const data=JSON.parse((await call({project})).content[0].text);
  assert.deepEqual(data.index,['host/metrics.mjs']);
  assert.ok((await call({project,read:['README.md']})).isError);
  assert.ok((await call({project,root:tmpdir()})).isError);
});

test('goal alone starts a visualized code run without a plan file and survives reconnect',{timeout:90000},async t=>{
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
  const config={...binding(['antigravity','--root',root,'--max-members','1']),file:join(parent,'test.sqlite')};
  const calls=[];
  const rt={list:['antigravity','codex'].map(id=>({id})),scrub:String,validate(){},
    probe:async()=>({model:'test'}),open:()=>({close(){},async ask(prompt){
      const input=JSON.parse(prompt.split('\n').at(-1));
      if(input.sha)return JSON.stringify({sha:input.sha,approved:true,issues:[]});
      if(input.job)return JSON.stringify({files:{'unit.test.mjs':"import test from 'node:test'; test('ok',()=>{});"}});
      if(input.index)return '{"read":["readme.txt"]}';
      assert.equal(input.sources['readme.txt'],'visible');
      return JSON.stringify({jobs:[{id:'M1',provider:'codex',task:'test',dependsOn:[],files:['unit.test.mjs']}],tests:['unit.test.mjs']});
    }})};
  const api=await controls(config,rt,async url=>calls.push(url));
  try{
    await assert.rejects(api.start({goal:'test'}),/explore/);
    await api.explore({});
    await assert.rejects(api.start({goal:'test',maxMembers:2}),/上限/);
    const current=await api.start({goal:'test'});
    assert.equal(current.status,'running');
    assert.ok(!JSON.stringify(current).includes('127.0.0.1'));
    assert.equal(calls.length,1);
    await assert.rejects(api.start({goal:'more'}),/运行/);
    const done=await api.status({waitSeconds:24});
    assert.equal(done.status,'done',done.result);
    const ui=await (await fetch(calls[0]+'status')).json();
    assert.equal(ui.id,done.id);
    assert.deepEqual(ui.graph,done.graph);
    assert.equal(git('rev-parse',done.branch),done.checks[0].sha);
    assert.equal(git('rev-parse','HEAD'),base);
    await api.close();
    const again=await controls(config,rt);
    assert.equal((await again.status({})).id,done.id);
    await assert.rejects(again.resume({id:done.id}),/可续作/);
  }finally{await api.close();}
});
