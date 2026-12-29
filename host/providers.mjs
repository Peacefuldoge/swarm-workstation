import { existsSync, readFileSync } from 'node:fs';
import { mkdtemp, rmdir } from 'node:fs/promises';
import { homedir, tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const env = process.env;
const localFile = new URL('../.swarm-local/bridge-path', import.meta.url);
export const bridge = env.SWARM_BRIDGE_HOME || (existsSync(localFile)
  ? readFileSync(localFile, 'utf8').trim() : fileURLToPath(new URL('../../swarm-bridge',import.meta.url)));
export const load = name => import(pathToFileURL(join(bridge, 'src', name + '.js')));
export const delivery=()=>load('delivery');

export function localApi(base) {
  const url = new URL(base);
  if (url.protocol !== 'http:' || url.hostname !== '127.0.0.1' || url.username ||
      url.password || url.search || url.hash) throw Error('只允许本机 http://127.0.0.1 端点');
  return async (route, signal, payload) => {
    const response = await fetch(url.href.replace(/\/$/, '') + route, {
      redirect: 'error', signal,
      ...(payload && { method: 'POST', headers: {'Content-Type':'application/json'},
        body: JSON.stringify(payload) })
    });
    if (!response.ok) throw Error('本机模型服务 HTTP ' + response.status);
    return response.json();
  };
}

export async function providers() {
  const {settings} = await load('config');
  const {resident} = await load('resident');
  const {runAcp} = await load('acp');
  const {scrub} = await load('process');
  const config = settings({file:env.SWARM_BRIDGE_CONFIG});
  const registry = config.providers;
  const desktop=join(homedir(),'AppData/Local/Programs/DeepSeek Harness');
  const packaged=!env.SWARM_DSH_BIN&&process.platform==='win32'&&
    existsSync(join(desktop,'resources/runtime/cli/bin/dsh.cmd'))&&existsSync(join(desktop,'resources/app.asar'));
  const cli = env.SWARM_DSH_BIN || [
    join(desktop,'resources/app/dsh/node_modules/@deepseek-ai/dsh/lib/bin.js'),
    join(homedir(),'Work/deepseek-harness/apps/cli/lib/bin.js')
  ].find(existsSync);
  if (!registry.has('deepseek')) registry.set('deepseek', {
    id:'deepseek', name:'DeepSeek Harness', kind:'acp', available:!!cli && existsSync(cli),
    command:process.execPath, args:[cli,'acp'],
    ...(packaged&&{command:join(desktop,'DeepSeek Harness.exe'),available:existsSync(join(desktop,'DeepSeek Harness.exe')),
      electronNode:true,args:['--expose-internals',join(desktop,'resources/app.asar/dsh/node_modules/@deepseek-ai/dsh-desktop-host/lib/cli.js'),'acp']})
  });
  const api = localApi(env.SWARM_LOCAL_URL || 'http://127.0.0.1:11434/v1');
  const localEfforts = JSON.parse(env.SWARM_LOCAL_EFFORTS || '{}');
  if (registry.has('local')) throw Error('local 已保留给本机模型');
  registry.set('local',{id:'local',name:'本机 · Qwen 等',kind:'local',available:true});
  const choices = new Map();
  const key = (id,model) => JSON.stringify([id,model]);
  const list = [...registry.values()].filter(p=>p.available).map(({id,name})=>({id,name}));

  async function probe(id, requested='') {
    const p = registry.get(id);
    if (!p?.available || typeof requested !== 'string') throw Error('客户端不可用');
    let models, model, efforts = [], source;
    if (p.kind === 'codex') {
      const path = join(env.CODEX_HOME || join(homedir(),'.codex'),'models_cache.json');
      if (!existsSync(path)) throw Error('未找到 Codex 模型缓存，请先启动 Codex 刷新');
      const items = JSON.parse(readFileSync(path,'utf8')).models.filter(m=>m.visibility !== 'hide');
      models = items.map(m=>m.slug);
      model = requested || models[0];
      efforts = items.find(m=>m.slug===model)?.supported_reasoning_levels?.map(x=>x.effort) || [];
      source = 'Codex 本机缓存，未验证额度';
    } else if (p.kind === 'local') {
      const data = await api('/models',AbortSignal.timeout(5000)).catch(e=>{
        if (e.cause?.code==='ECONNREFUSED') throw Error('本机模型服务未启动，请检查 SWARM_LOCAL_URL');
        throw e;
      });
      models = data.data.map(x=>x.id).filter(x=>typeof x==='string' && !/[-:]cloud\b/i.test(x));
      model = requested || models[0];
      if (Object.hasOwn(localEfforts,model)) {
        efforts = localEfforts[model];
        if (!Array.isArray(efforts) || efforts.some(x=>typeof x!=='string'||!/^[\w.:-]{1,80}$/.test(x)))
          throw Error('SWARM_LOCAL_EFFORTS 需要按模型指定档位数组');
      }
      source = efforts.length?'本机模型，档位由用户配置':'本机兼容接口，未声明思考档位';
    } else {
      const cwd = await mkdtemp(join(tmpdir(),'swarm-probe-'));
      try {
        const info = await runAcp({provider:p, cwd, model:requested,
          signal:AbortSignal.timeout(60000), event(){}}, {probe:true});
        ({models,model,efforts=[]} = info);
        source = 'ACP 会话公布';
      } finally { await rmdir(cwd).catch(()=>{}); }
    }
    if (!models?.length || !models.includes(model)) throw Error('客户端没有公布可选模型或该模型已下线');
    choices.set(key(id,model),efforts);
    return {models,model,efforts,source};
  }

  function validate({id,model,effort}) {
    const levels = choices.get(key(id,model));
    if (!levels || typeof effort!=='string' || (effort && !levels.includes(effort)))
      throw Error('请重新检测模型和思考强度');
  }

  function open(spec,onSession,sourceFiles=false) {
    validate(spec);
    const {id,model,effort}=spec;
    if (id!=='local') return resident({provider:registry.get(id),model,effort,onSession,sourceFiles,
      timeoutMs:config.timeoutMs});
    const history=[];
    return {
      async ask(prompt,signal){
        if (!history.length) onSession('local');
        const input={role:'user',content:prompt};
        const data=await api('/chat/completions',AbortSignal.any([signal,AbortSignal.timeout(config.timeoutMs)]),{
          model,stream:false,...(effort && {reasoning_effort:effort}),messages:[...history,input]
        });
        const answer=data.choices?.[0];
        const text=answer?.message?.content;
        if(answer?.finish_reason!=='stop'||typeof text!=='string'||!text.trim()||text.length>64000)
          throw Error('本机模型未完整交付');
        history.push(input,{role:'assistant',content:text});
        return sourceFiles?text:scrub(text,64000);
      },
      async close(){history.length=0;}
    };
  }
  return {list,probe,open,validate,scrub,client:id=>registry.get(id)};
}
