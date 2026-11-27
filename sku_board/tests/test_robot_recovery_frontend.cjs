const assert = require('node:assert/strict');
global.crypto = require('node:crypto').webcrypto;
const bridge = require('../static/robot-suite-bridge.js');
const sid = 'VR-'+'c'.repeat(24), hash = 'a'.repeat(64);
const rows = [1,2,3].map(page => ({page,robotSessionId:sid,robotPipelineVersion:bridge.VERSION,
  robotSpecHash:hash,robotPromptHash:hash,modelPrompt:'saved',resolvedPrompt:'saved'}));
async function run(terminal=false) {
  const requests=[], states=[];
  const c={suiteKey:'jp-landing-page-25',size:'1500x2000',materials:[],suitePages:[]};
  const ctx={planning:{references:[{role:'product',file:new Blob(['fixture'])}]},
    roleFor:r=>r.role,effectiveIntent:'same',config:{count:3,mainCount:3,detailCount:0},
    onState:()=>states.push(c.director.message),
    api:async(url,options)=>{
      const base={planSource:bridge.VERSION,binding:{sessionId:sid,signature:'bound',clientKey:'c'},
        suiteCount:3,ready:false,stage:'storyboard',error:'',suitePages:[],
        project:{sessionId:sid,totalCount:3,events:[],storyboardProgress:{requestId:'map',errors:{2:'字段类型异常'}}}};
      if(url.endsWith('/suite-create'))return base;
      assert(url.endsWith('/suite-step'),'planning recovery never calls render');
      requests.push(JSON.parse(options.body));
      if(terminal)return {...base,recoveryManaged:true,error:'字段类型异常',project:{...base.project,
        events:[{requestId:'map',tool:'plan_storyboard',status:'failed',failureAdvice:{codes:['planning']}}]}};
      if(requests.length===1)return {...base,recoveryManaged:true,repairPending:true,warning:'timed out',
        recovery:{kind:'smaller_batch',attempt:1,limit:2,batchSize:2}};
      return {...base,ready:true,stage:'complete',suitePages:rows};
    }};
  let error;try{await bridge.plan(c,ctx);}catch(e){error=e;}
  return {requests,states,error,c};
}
(async()=>{
  const a=await run();assert.equal(a.error,undefined);assert.equal(a.c.status,'planned');
  assert.equal(a.requests.length,2);assert.notEqual(a.requests[0].requestId,a.requests[1].requestId);
  assert(a.states.some(s=>s.includes('每批2页')),'show durable shrink recovery rather than a red stop');
  const b=await run(true);assert(b.error);assert.equal(b.requests.length,1,
    'browser must not add another two retries after the server recovery budget is exhausted');
  console.log('Main-panel automatic recovery continues, reports reduced batches, honors server retry cap.');
})().catch(e=>{console.error(e);process.exitCode=1;});
