import { existsSync, readFileSync } from 'node:fs';
import { mkdtemp, rmdir } from 'node:fs/promises';
import { homedir, tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

const env = process.env;
const localFile = new URL('../.swarm-local/bridge-path', import.meta.url);
const bridge = env.SWARM_BRIDGE_HOME || (existsSync(localFile)
  ? readFileSync(localFile, 'utf8').trim() : resolve('../swarm-bridge'));
const load = name => import(pathToFileURL(join(bridge, 'src', name + '.js')));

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
  const {Engine, dispatch} = await load('engine');
  const {runAcp} = await load('acp');
  const {scrub} = await load('process');
  const config = settings({file:env.SWARM_BRIDGE_CONFIG});
  const registry = config.providers;
  const cli = env.SWARM_DSH_BIN || [
    join(homedir(),'AppData/Local/Programs/DeepSeek Harness/resources/app/dsh/node_modules/@deepseek-ai/dsh/lib/bin.js'),
    join(homedir(),'Work/deepseek-harness/apps/cli/lib/bin.js')
  ].find(existsSync);
  if (!registry.has('deepseek')) registry.set('deepseek', {
    id:'deepseek', name:'DeepSeek Harness', kind:'acp', available:!!cli && existsSync(cli),
    command:process.execPath, args:[cli,'acp']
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

  // Each turn goes through Bridge's existing isolation, timeout and cancellation paths.
  async function turn(spec,prompt,signal) {
    validate(spec);
    const {id,model,effort} = spec;
    const engine = new Engine(config, async ctx=>{
      ctx.approve = async()=>false;
      if (id==='local') {
        const data = await api('/chat/completions',ctx.signal,{
          model,stream:false,...(effort && {reasoning_effort:effort}),
          messages:[{role:'user',content:ctx.prompt}]
        });
        const answer = data.choices?.[0];
        if (answer?.finish_reason !== 'stop' || typeof answer.message?.content !== 'string')
          throw Error('本机模型未完整交付');
        ctx.write(answer.message.content);
        return;
      }
      if (effort && ctx.effort!==effort) throw Error('请升级 Bridge 后再选择思考强度');
      await dispatch(ctx);
    });
    const cancel = ()=>void engine.stop();
    signal.throwIfAborted();
    signal.addEventListener('abort',cancel,{once:true});
    try {
      const task = await engine.start({provider:id,model,effort:effort||undefined,prompt,title:'协作回合',workspace:'scratch'});
      await engine.wait(task,config.timeoutMs+5000,signal);
      signal.throwIfAborted();
      const row = engine.get(task);
      if (row.status!=='succeeded' || row.truncated || !row.output.trim())
        throw Error(row.error || '回合未完整交付');
      return scrub(row.output,64000);
    } finally {
      signal.removeEventListener('abort',cancel);
      await engine.stop();
      for (const t of engine.tasks.values()) if (t.cwd && t.workspace==='scratch')
        await rmdir(t.cwd).catch(()=>{});
    }
  }
  return {list,probe,turn,validate,scrub};
}
