// Regression: legacy positional defaults must not become explicit robot locks.
const assert=require('node:assert/strict');
global.crypto=require('node:crypto').webcrypto;
const bridge=require('../static/robot-suite-bridge.js');
const sid='VR-'+'e'.repeat(24),hash='a'.repeat(64);
const pages=[1,2,3].map(page=>({page,robotSessionId:sid,robotPipelineVersion:bridge.VERSION,
  robotSpecHash:hash,robotPromptHash:hash,modelPrompt:'exact prompt',resolvedPrompt:'exact prompt'}));
(async()=>{
  const refs=[
    {role:'product',roleSource:'default'}, {role:'detail',roleSource:'default'},
    {role:'scene',roleSource:'default'}, {role:'person',roleSource:'default'},
    {role:'layout',roleSource:'default'}, {role:'person',roleSource:'ai-director'},
    {role:'person',roleSource:'manual'}, {role:'styleSet',roleSource:'manual'},
    {role:'usage',roleSource:'manual'}, {role:'product'}
  ].map((r,i)=>({...r,name:'input'+i+'.png',file:new Blob(['pixels'+i],{type:'image/png'})}));
  let sent;const observed=[];
  const c={id:'existing',suiteKey:'jp-landing-page-25',size:'1500x2000',materials:[],suitePages:[],status:'failed',error:'old SKU validation failure'};
  const ctx={planning:{references:refs},roleFor:r=>r.role,effectiveIntent:'same garment',config:{count:3,mainCount:2,detailCount:1},
    onState:()=>observed.push({error:c.error,status:c.status}),
    api:async(url,opts)=>{assert(url.endsWith('/suite-create'));sent=JSON.parse(opts.body.get('referenceBindings'));
      return {ok:true,ready:true,binding:{sessionId:sid,signature:'signature',clientKey:c.id},planSource:bridge.VERSION,
        suiteCount:3,suitePages:pages,project:{totalCount:3,blueprint:{pages:[]},events:[]}};}};
  await bridge.plan(c,ctx);
  assert.deepEqual(sent.map(r=>r.role),['auto','auto','auto','auto','auto','auto','person','styleset','usage','product']);
  assert.deepEqual(JSON.parse(c.robotBridge.sourceFingerprint).hashes.map(r=>r.role),sent.map(r=>r.role),
    'fingerprint and uploaded role contract must use the same normalized meanings');
  assert(observed.every(s=>s.error===''&&s.status==='planning'),'new planning progress must replace the old failure banner immediately');
  assert.equal(refs[3].role,'person','do not mutate user-upload records or explicit selection provenance');
  console.log('Legacy default roles -> auto; explicit identity/style/product locks preserved; fingerprint aligned');
})().catch(e=>{console.error(e);process.exitCode=1;});
