// Offline stdio ACP participant for the integration test.
import {createInterface} from 'node:readline';
const send=msg=>console.log(JSON.stringify({jsonrpc:'2.0',...msg}));
const sessionId='offline';
const option={type:'select',name:'Model',id:'model',category:'model',currentValue:'test',
  options:[{value:'test',name:'Test'}]};
for await (const line of createInterface({input:process.stdin})) {
  const {method,id,params}=JSON.parse(line);
  const ok=result=>send({id,result});
  if(method==='initialize')ok({protocolVersion:1,agentCapabilities:{}});
  else if(method==='session/new'){
    ok({sessionId,configOptions:[option]});
    send({method:'session/update',params:{sessionId,update:{sessionUpdate:'available_commands_update',availableCommands:[]}}});
  } else if(method==='session/prompt'){
    const data=JSON.parse(params.prompt[0].text.split('\n').at(-1));
    const messages=data.received.some(m=>m.from==='M1' && m.text==='verify')?[{to:'M1',text:'verified'}]:[];
    const text=JSON.stringify({report:'B',messages});
    send({method:'session/update',params:{sessionId,update:{sessionUpdate:'agent_message_chunk',content:{type:'text',text}}}});
    ok({stopReason:'end_turn'});
  }
}
