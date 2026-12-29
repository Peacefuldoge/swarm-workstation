import {DatabaseSync} from 'node:sqlite';
import {mkdirSync} from 'node:fs';
import {dirname} from 'node:path';

// Only one scheduler may recover work. Bridge processes can still append
// public projections to a separate table without taking the scheduler lock.
export function store(file=':memory:'){
  if(file!==':memory:') mkdirSync(dirname(file),{recursive:true,mode:0o700});
  const owner=new DatabaseSync(file===':memory:'?file:file+'.owner.sqlite');
  let db;
  function close(){db?.close();owner.close();}
  try {
    owner.exec('PRAGMA locking_mode=EXCLUSIVE; BEGIN EXCLUSIVE');
    db=new DatabaseSync(file);
    db.exec('PRAGMA busy_timeout=2500; PRAGMA synchronous=FULL; '+
      'CREATE TABLE IF NOT EXISTS tasks(id TEXT PRIMARY KEY, data TEXT NOT NULL); '+
      'CREATE TABLE IF NOT EXISTS bridge_runs(id TEXT PRIMARY KEY, data TEXT NOT NULL)');
    const put=db.prepare('INSERT INTO tasks VALUES(?,?) ON CONFLICT(id) DO UPDATE SET data=excluded.data');
    const get=db.prepare('SELECT data FROM tasks WHERE id=?');
    const external=db.prepare('SELECT data FROM bridge_runs WHERE id=?');
    const list=db.prepare("SELECT id,json_extract(data,'$.run.start') AS start,json_extract(data,'$.run.status') AS status,substr(json_extract(data,'$.goal'),1,48) AS title FROM tasks "+
      "UNION ALL SELECT 'bridge-'||id,json_extract(data,'$.start'),'archive','Bridge · '||json_extract(data,'$.title') FROM bridge_runs ORDER BY start DESC");
    const save=state=>put.run(state.run.id,JSON.stringify(state));
    function read(id){
      if(typeof id!=='string')return null;
      if(!id.startsWith('bridge-'))return JSON.parse(get.get(id)?.data??'null');
      const run=JSON.parse(external.get(id.slice(7))?.data??'null');
      if(!run)return null;
      return {archive:true,run:{...run,id,result:'Bridge 只读快照 · '+run.title+' · '+run.status}};
    }
    for(const {id,status} of list.all()){
      if(status!=='running')continue;
      const state=read(id);
      if(state.kind==='code'){
        Object.assign(state.run,{kind:'code',status:state.schema===4?'paused':'failed',end:Date.now(),
          result:state.schema===4?'代码任务中断，可从最近检查点继续 · '+id:'旧版任务仅可回放'});
        save(state);
        continue;
      }
      Object.assign(state.run,{status:'paused',end:Date.now(),result:'上次运行中断，继续时可能重发未确认的请求。'});
      save(state);
    }
    return {save,read,list:()=>list.all(),close};
  } catch(e){close();throw e;}
}
