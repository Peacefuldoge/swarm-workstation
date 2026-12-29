import {registerHooks} from 'node:module';
import {createHash} from 'node:crypto';
import {readFileSync,readdirSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
import {join} from 'node:path';

const base=new URL('./',import.meta.url);
const panel=new URL('../native-swarm/assets/panel/',base);
export function revision(dirs){
  const hash=createHash('sha256');
  for(const dir of dirs){
    for(const file of readdirSync(dir).sort()){
      if(/\.(m?js|css|html)$/.test(file))hash.update(file).update(readFileSync(new URL(file,dir)));
    }
  }
  return hash.digest('hex');
}

// Keep stdio and its negotiated MCP session alive. Reload the host and local
// provider implementations as one generation, leaving npm dependencies alone.
export function refreshable(initial,bridge,config){
  const src=pathToFileURL(join(bridge,'src')+'/');
  const dirs=[base,panel,src];
  const hooks=registerHooks({resolve(specifier,ctx,next){
    const result=next(specifier,ctx);
    if(!ctx.parentURL?.includes('?generation=')||!dirs.some(d=>result.url.startsWith(d.href)))return result;
    const url=new URL(result.url);
    url.search=new URL(ctx.parentURL).search;
    return {...result,url:url.href};
  }});
  return manage(initial,()=>revision(dirs),async version=>{
    const fresh=await import('./native.mjs?generation='+version);
    return fresh.makeRouter(config);
  },()=>hooks.deregister());
}

export function manage(initial,fingerprint,load,dispose=()=>{}){
  let current=initial,version=fingerprint(),inFlight=0,refresh;
  return {
    registered:initial.registered,dynamic:initial.dynamic,
    get cardPage(){return current.cardPage;},
    cardData:s=>current.cardData(s),
    error:e=>current.error(e),
    async invoke(name,input,roots){
      // A completed run can be reopened directly without explore or resume.
      const reopenSide=name==='panel'&&input?.view==='side';
      if(!refresh&&!inFlight&&(name==='explore'||name==='resume'||reopenSide)){
        const next=fingerprint();
        if(next!==version){
          refresh=(async()=>{
            if(await current.active())return;
            const replacement=await load(next);
            await current.close();
            current=replacement;
            version=next;
          })().finally(()=>{refresh=null;});
        }
      }
      if(refresh)await refresh;
      inFlight++;
      try{return await current.invoke(name,input,roots);}
      finally{inFlight--;}
    },
    async close(){try{await refresh;}finally{dispose();await current.close();}}
  };
}
