// Follow an existing native run without taking the scheduler's ownership lock.
import {DatabaseSync} from 'node:sqlite';
import {existsSync} from 'node:fs';
import {binding,openLocal} from './native.mjs';
import {sidePanel,saveDocument} from './card.mjs';
import {progress,visual,cardData} from './progress.mjs';

const watch=process.argv.includes('--watch');
const config=binding(process.argv.slice(2).filter(a=>a!=='--watch'));
if(config.allowed)throw Error('请用 --root 指定单个仓库');
let db,query;
function connect(){
  if(!existsSync(config.file))return;
  db??=new DatabaseSync(config.file,{readOnly:true});
  query??=db.prepare('SELECT data FROM tasks ORDER BY rowid DESC LIMIT 1');
}
function latest(){
  connect();
  const row=query?.get();
  if(!row)return {status:'idle'};
  const s=JSON.parse(row.data);
  if(s.kind!=='code'||s.root!==config.root||s.plan.team[0].id!==config.lead)
    throw Error('最近一次任务不是该项目的原生代码任务');
  return {id:s.run.id,sequence:s.run.sequence,[visual]:progress(s),lead:config.lead,status:s.run.status,phase:s.phase,
    graph:s.run.graph,pending:Object.keys(s.pending||{}),commits:s.commits,branch:s.target,
    checks:s.checks.map(c=>({sha:c.sha,passed:c.test.passed,suites:c.test.suites,
      approved:c.review?.approved,issues:c.review?.issues}))};
}
const first=latest();
if(!watch&&first.status==='idle')throw Error('未找到本地批次');
if(!watch&&config.lead==='deepseek'){
  saveDocument(config.file+'.html',first);
  console.log(config.file+'.html');
  db.close();
}else{
  let last='',running='',tick;
  const side=await sidePanel(()=>cardData(latest()));
  console.log(side.url);
  function update(){
    const s=latest();
    const key=[s.id,s.sequence,s.status,s.phase].join('/');
    if(last===key||s.status==='idle')return;
    last=key;
    if(s.status==='running'){
      if(running!==s.id&&!config.quiet){
        running=s.id;
        openLocal(side.url).catch(()=>{running='';console.error('请手动打开上方只读地址');});
      }
    }else running='';
    side.notify();
    console.log(new Date().toISOString(),s.status,s.phase,s.sequence,s.commits.length);
    if(config.lead==='deepseek')saveDocument(config.file+'.html',s);
  }
  if(watch){
    update();
    tick=setInterval(()=>{try{update();}catch{last='';}},500);
  }
  function close(){clearInterval(tick);side.close();db?.close();}
  process.once('SIGINT',close);
  process.once('SIGTERM',close);
}
