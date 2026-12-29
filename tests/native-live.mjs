// Opt-in integration test. Consumes real model quota and creates Git worktrees.
import {spawn} from 'node:child_process';
import {resolve} from 'node:path';
import {DatabaseSync} from 'node:sqlite';
import {existsSync} from 'node:fs';
import {binding} from '../host/native.mjs';
import {providers,load} from '../host/providers.mjs';
const lead=process.argv[2];
const cases={
  deepseek:['format','format_metrics(text: str) -> str 返回五行英文纯文本，顺序 members sessions messages peerMessages pending，每行字段名、冒号、一个空格、十进制值，行间用换行，末尾无换行。'],
  antigravity:['compare','compare_metrics(before: str, after: str) -> dict[str,int] 返回五个字段的有符号增量 after 减 before，允许负差值。命令行从标准输入读两行 JSON，成功时输出一行 JSON。'],
  codex:['merge','merge_metrics(texts: list[str]) -> dict[str,int] 按五个字段分别累加互不重叠批次，空列表无效。命令行从标准输入读每行一个 JSON，成功时输出一行 JSON。']
};
if(!Object.hasOwn(cases,lead)||!process.argv.includes('--live'))throw Error('Specify harness and --live');
const [name,task]=cases[lead];
const paths=['tools/validate_metrics.py','tools/'+name+'_metrics.py','tests/test_'+name+'_metrics.py'];
const cwd=resolve(process.argv[4]||'.');
if(paths.slice(1).some(f=>existsSync(resolve(cwd,f)))||!existsSync(resolve(cwd,paths[0])))
  throw Error('Use a fresh release/v0.4.0 target checkout as the last argument.');
const flags=[lead,'--root',cwd,'--max-members','2','--no-open',...paths.flatMap(f=>['--scope',f])];
const {file}=binding(flags);
const args=[resolve('host/native.mjs'),...flags];
const env={...process.env};
const prompt='请在当前仓库启动 Workstation 蜂群完成实际开发。你是主控。只使用 workstation MCP 的 swarm_explore、swarm_start、swarm_status，不用其他工具，不直接改文件。先探索目录，再用 read 阅读 '+paths[0]+'。用 swarm_start 的 jobs 和 tests 自主分配两家不同厂商，M1 编写实现，M2 依赖 M1 编写独立测试。把以下完整验收要求放入 goal 和任务中。仅新增 '+paths[1]+' 和 '+paths[2]+'，禁止改已有文件。Python 3.10+ 标准库，实现 '+task+'统一复用 from tools.validate_metrics import validate 校验每个 JSON，无效输入抛出 ValueError，命令行失败只输出 INVALID 并退出 1，成功退出 0。支持 python -m tools.'+name+'_metrics，从 stdin 读取。独立 unittest 覆盖功能及无效边界，不调用子进程，不联网。请授权工作台在独立工作树生成、测试、审查和合并到专用分支。启动成功后必须不断调用 swarm_status(waitSeconds=20) 等待 done 或 failed 再回答最终状态及提交，不要重复启动。若工具缺失或不可用，直接说明并停止。';
const runtime=await providers();
const provider=runtime.client(lead);
const signal=AbortSignal.timeout(720000);
const begin=Date.now();
const log=(...xs)=>console.log(lead,...xs);
if(lead==='codex'){
  const cmd=['exec','--ephemeral','--sandbox','read-only','--json',
    '-c','mcp_servers.workstation.tools.swarm_start.approval_mode="approve"',
    '-c','mcp_servers.workstation.command='+JSON.stringify(process.execPath),
    '-c','mcp_servers.workstation.args='+JSON.stringify(args),prompt];
  const child=spawn(provider.command,cmd,{env,cwd,windowsHide:true,signal,stdio:['ignore','pipe','pipe']});
  const {createInterface}=await import('node:readline');
  createInterface({input:child.stdout}).on('line',s=>{
    try{
      const ev=JSON.parse(s);
      if(ev.item?.type==='mcp_tool_call')log(ev.type,ev.item.tool,ev.item.status);
      if(ev.type==='error'||ev.item?.type==='agent_message')log(runtime.scrub(ev.message||ev.item.text,260));
    }catch{}
  });
  child.stderr.on('data',s=>{if(/error|workstation/i.test(s))log(runtime.scrub(String(s),260));});
  await new Promise((ok,fail)=>child.on('exit',ok).on('error',fail));
}else{
  const {runAcp}=await load('acp');
  const model=lead==='deepseek'?'["deepseek-account","deepseek-flash"]':undefined;
  let answer='';
  await runAcp({provider,model,prompt,signal,cwd,workspace:'project',
    mcpServers:[{name:'workstation',command:process.execPath,args,env:
      ['PATH','SystemRoot','USERPROFILE','LOCALAPPDATA','APPDATA','TEMP','TMP','HOME','SWARM_PYTHON']
        .filter(key=>env[key]||process.env[key]).map(name=>({name,value:process.env[name]}))}],
    event:(k,t)=>log(k,t.slice(0,120)),session(){},write:t=>answer+=t,
    approve:async req=>{
      log('request',req.title.slice(0,120));
      return !req.truncated&&/^(?:MCP Tool |mcp__workstation__)swarm_(explore|start|status)$/.test(req.title);
    }
  });
  log(runtime.scrub(answer,360));
}
if(!existsSync(file))throw Error('No run');
const db=new DatabaseSync(file,{readOnly:true});
const row=db.prepare('SELECT data FROM tasks ORDER BY rowid DESC LIMIT 1').get();
db.close();
const s=JSON.parse(row?.data||'null');
log(s?.run.status,s?.target,s?.commits,s?.checks.map(c=>[c.sha,c.test.passed,c.review?.approved]));
if(!s||s.run.start<begin||s.run.status!=='done'||s.plan.team[0].id!==lead)throw Error('No verified new delivery');
