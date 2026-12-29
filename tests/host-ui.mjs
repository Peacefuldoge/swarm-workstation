// Run with the Bridge dev dependencies installed. No model calls.
import {createRequire} from 'node:module';
import {join} from 'node:path';
import {readFile} from 'node:fs/promises';
import {strict as assert} from 'node:assert';
import {serve} from '../host/server.mjs';
import {cardPage,documentCard,sidePanel} from '../host/card.mjs';
import {progress,visual,cardData} from '../host/progress.mjs';
const {chromium}=createRequire(join(process.env.SWARM_BRIDGE_HOME,'package.json'))('playwright-core');
const errors=[];
const host=await serve({
  list:['deepseek','antigravity','codex','local'].map(id=>({id,name:id})),
  probe:async(id,model)=>({models:['one','two'],model:model||'one',efforts:model==='two'?['high']:['low'],source:id}),
  scrub:String,validate(){},
  async turn(spec,prompt){
    const body=JSON.parse(prompt.split('\n').at(-1));
    if(body.members)return '{"M1":"分析","M2":"验证"}';
    if(body.reports)return '已同步';
    if(body.job==='分析')return '{"report":"结论","messages":[{"to":"M2","text":"请核算"}]}';
    return '{"report":"已验证","messages":[]}';
  }
});
let browser,codeHost;
try {
  browser=await chromium.launch({headless:true,executablePath:process.env.CHROMIUM_EXECUTABLE});
  const page=await browser.newPage({viewport:{width:1360,height:930}});
  page.setDefaultTimeout(8000);
  page.on('pageerror',e=>errors.push(e.message));
  await page.goto(host.url);
  await page.fill('#goal','对照验证');
  for(const button of await page.locator('#team button').all())await button.click();
  await page.locator('[aria-label="模型"]').first().selectOption('two');
  await page.locator('[aria-label="思考强度"]').first().selectOption('high');
  await page.click('#start');
  await page.getByText('已同步',{exact:true}).waitFor();
  const panel=page.frameLocator('iframe');
  await panel.locator('.edge.peer').first().click();
  await panel.getByText('请核算',{exact:false}).first().waitFor();
  await panel.getByText('已处理',{exact:true}).first().waitFor();
  await panel.locator('[data-tab="flow"]').click();
  assert.equal(await panel.locator('.bar').count(),3);
  await page.selectOption('#history',{index:1});
  await panel.locator('.edge.peer').first().waitFor();
  assert.match(await page.locator('#history').inputValue(),/^[a-f0-9-]{36}$/);
  const download=page.waitForEvent('download');
  await page.click('#export');
  const report=await download;
  assert.equal(report.suggestedFilename(),'swarm-metrics.json');
  assert.deepEqual(JSON.parse(await readFile(await report.path(),'utf8')),
    {members:2,sessions:0,messages:5,peerMessages:1,pending:0});
  assert.deepEqual(errors,[]);
  console.log('Model change, peer message and timeline verified');
  const file='tests/probe.test.mjs';
  const team=['antigravity','codex','deepseek'].map(id=>({id,name:id}));
  codeHost=await serve({
    list:team,scrub:String,probe:async()=>({model:'one'}),validate(){},
    open:()=>({close(){},async ask(prompt){
      const context=JSON.parse(prompt.split('\n').at(-1));
      if(context.index)return JSON.stringify({read:['host/metrics.mjs']});
      assert.ok(context.sources['host/metrics.mjs']);
      return JSON.stringify({jobs:[
        {id:'M1',provider:'codex',task:'write',files:['host/metrics.mjs'],dependsOn:[]},
        {id:'M2',provider:'deepseek',task:'test',files:[file],dependsOn:['M1']}
      ],tests:[file]});
    }})
  },':memory:',{plan:{goal:'check UI',scope:['host/metrics.mjs',file],team,maxMembers:2},
    root:process.cwd(),pauseAfter:'plan'});
  await page.goto(codeHost.url);
  page.once('dialog',dialog=>dialog.accept());
  await page.click('#develop');
  await page.locator('#dependencies svg').waitFor();
  await page.locator('#resume').waitFor();
  assert.equal(await page.locator('#status').innerText(),'已暂停');
  assert.equal(await page.locator('#team select').first().inputValue(),'antigravity');
  assert.match(await page.locator('#dependencies').innerText(),/M1 → M2 · deepseek/);
  assert.deepEqual(errors,[]);
  console.log('Code lead, dependency graph and resume control verified');
  const saved=codeHost.snapshot();
  const {run}=saved;
  run.events.push({t:Date.now(),who:'/root/M1',to:'/root/M2',kind:'message',text:'依赖交付 abcdef12'});
  const card=cardData({lead:'antigravity',status:'running',phase:'work',commits:[],
    graph:run.graph,pending:['M1','M2'],checks:[],[visual]:progress(saved)});
  assert.doesNotMatch(JSON.stringify(card),/probe.test.mjs|metrics.mjs|check UI/);
  const side=await sidePanel(()=>card);
  const view=await browser.newPage({viewport:{width:360,height:840}});
  view.setDefaultTimeout(8000);
  view.on('pageerror',e=>errors.push(e.message));
  try{
    await view.goto(side.url);
    await view.locator('.edge.peer').first().click();
    await view.locator('#messages').getByText('依赖交接 · abcdef12').first().waitFor();
    await view.locator('[data-tab="flow"]').click();
    await view.locator('#stages .phase-step').first().waitFor();
    await view.click('#prev');
    await view.getByText('历史回放').waitFor();
    await view.click('#latest');
    await view.locator('[data-tab="delivery"]').click();
    assert.equal(await view.getByText('待交付').count(),2);
    for(const node of card.nodes)node.waiting=false;
    Object.assign(card,{status:'done',commits:2,checks:[{sha:'12345678',passed:true,approved:true}]});
    await view.getByText('审查通过').waitFor();
    assert.ok(await view.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    await view.goto('about:blank');
    await view.setContent(documentCard(card));
    await view.getByText('已交付').first().waitFor();
    assert.equal(await view.locator('.vertex').count(),3);
    assert.equal(await view.locator('.trail .entry').count(),run.events.length);
    assert.equal(await view.locator('script').count(),0);
    await view.setContent('<iframe title="card"></iframe>');
    await view.evaluate(({html,card})=>{
      window.addEventListener('message',event=>{
        if(event.data.method!=='ui/initialize')return;
        event.source.postMessage({jsonrpc:'2.0',id:1,result:{}},'*');
        event.source.postMessage({jsonrpc:'2.0',method:'ui/notifications/tool-result',
          params:{structuredContent:{card,project:'demo'}}},'*');
      });
      document.querySelector('iframe').srcdoc=html;
    },{html:cardPage,card});
    await view.frameLocator('iframe').locator('.edge.peer').first().waitFor();
    await view.frameLocator('iframe').locator('[data-tab="delivery"]').click();
    await view.frameLocator('iframe').getByText('审查通过').waitFor();
    assert.deepEqual(errors,[]);
    console.log('Read-only side panel refresh, HTML preview and embedded card verified');
  }finally{side.close();}
} finally {await browser?.close();await host.close();await codeHost?.close();}
