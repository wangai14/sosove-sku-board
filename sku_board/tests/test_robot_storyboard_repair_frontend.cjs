const assert=require('node:assert/strict');global.crypto=require('node:crypto').webcrypto;
const bridge=require('../static/robot-suite-bridge.js'),sid='VR-'+'d'.repeat(24),hash='a'.repeat(64);
const rows=[1,2,3].map(page=>({page,robotSessionId:sid,robotPipelineVersion:bridge.VERSION,robotSpecHash:hash,robotPromptHash:hash,modelPrompt:'saved',resolvedPrompt:'saved'}));
async function trial(error,always=false){
  const requests=[];let step=0;
  const c={id:'c',suiteKey:'jp-landing-page-25',size:'1500x2000',materials:[],suitePages:[]};
  const ctx={planning:{references:[{role:'auto',file:new Blob(['product'])}]},roleFor:r=>r.role,effectiveIntent:'same',config:{count:3,mainCount:3,detailCount:0},
    api:async(url,opts)=>{
      const base={planSource:bridge.VERSION,binding:{sessionId:sid,signature:'bound',clientKey:'c'},suiteCount:3,ready:false,stage:'storyboard',error:'',suitePages:[],project:{sessionId:sid,totalCount:3,blueprintVersion:0,events:[]}};
      if(url.endsWith('/suite-create'))return base;
      assert(url.endsWith('/suite-step'),'no render/reanalysis endpoint');
      requests.push(JSON.parse(opts.body));step++;
      if(step===1||always)return {...base,error,project:{...base.project,
        storyboardProgress:{requestId:'main-map-0-0',pages:{1:{page:1,scene:'preserved'}},errors:{2:error}},
        events:[{requestId:'main-map-0-0',tool:'plan_storyboard',status:'failed',failureAdvice:{codes:['planning']}}]}};
      return {...base,ready:true,stage:'complete',suitePages:rows,project:{...base.project,blueprint:{pages:[{page:1,scene:'preserved'}]}}};
    }};
  let caught;try{await bridge.plan(c,ctx);}catch(e){caught=e;}
  return {c,requests,caught};
}
(async()=>{
 const message='本页卖点依据与选定配色冲突；本页SKU=black；可用商品原图=3,4,15；该原图所属SKU=charcoal_gray。';
 const r=await trial(message);assert.equal(r.caught,undefined,'main panel should resume persisted storyboard validation failures');
 assert.equal(r.requests.length,2);assert.equal(r.requests[0].requestId,r.requests[1].requestId,'same unfinished step checkpoint');
 const shape=await trial('解释型卖点模块请使用至多3项文字对象');
 assert.equal(shape.caught,undefined,'copy-module schema errors are repairable, not missing product facts');
 const b=await trial(message,true);assert(b.caught);assert.equal(b.requests.length,3,'max two automatic repairs per failed page');
 assert.equal(b.c.robotProject.storyboardProgress.pages[1].scene,'preserved');
 for(const e of ['本页卖点依据与选定配色冲突；该原图所属SKU=尚未归属所选配色','HTTP 429','SKU只能引用本商品的product/detail/usage原图，不引用人物或风格图']){
  const x=await trial(e);assert(x.caught);assert.equal(x.requests.length,1,e);
 }
 console.log('Main storyboard repair: saved step resumed, capped per page, unknown source/upstream guards preserved');
})().catch(e=>{console.error(e);process.exitCode=1;});
