// Follow an existing native run without taking the scheduler's ownership lock.
import {DatabaseSync} from 'node:sqlite';
import {binding} from './native.mjs';
import {sidePanel,saveDocument} from './card.mjs';
import {progress,visual,cardData} from './progress.mjs';

const config=binding(process.argv.slice(2));
if(config.allowed)throw Error('请用 --root 指定单个仓库');
const db=new DatabaseSync(config.file,{readOnly:true});
const query=db.prepare('SELECT data FROM tasks ORDER BY rowid DESC LIMIT 1');
function latest(){
  const row=query.get();
  if(!row)return {status:'idle'};
  const s=JSON.parse(row.data);
  if(s.kind!=='code'||s.root!==config.root||s.plan.team[0].id!==config.lead)
    throw Error('最近一次任务不是该项目的原生代码任务');
  return {[visual]:progress(s),lead:config.lead,status:s.run.status,phase:s.phase,
    graph:s.run.graph,pending:Object.keys(s.pending||{}),commits:s.commits,branch:s.target,
    checks:s.checks.map(c=>({sha:c.sha,passed:c.test.passed,suites:c.test.suites,
      approved:c.review?.approved,issues:c.review?.issues}))};
}
const first=latest();
if(first.status==='idle')throw Error('未找到本地批次');
if(config.lead==='deepseek'){
  saveDocument(config.file+'.html',first);
  console.log(config.file+'.html');
  db.close();
}else{
  const side=await sidePanel(()=>cardData(latest()));
  console.log(side.url);
  process.once('SIGINT',()=>{side.close();db.close();});
}
