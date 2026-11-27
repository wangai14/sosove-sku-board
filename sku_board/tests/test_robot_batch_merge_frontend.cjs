// Regression: real single-image transport includes suitePages:[], not an
// omitted property. Exercise the ACTUAL main-panel merge, not a merge stub.
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
global.crypto=require('node:crypto').webcrypto;
const bridge=require('../static/robot-suite-bridge.js');
const app=fs.readFileSync(require.resolve('../static/app.js'),'utf8');
function fn(name){const asyncStart=app.indexOf('async function '+name+'(');const start=asyncStart>=0?asyncStart:app.indexOf('function '+name+'(');assert(start>=0);const end=app.slice(start+1).search(/^function |^async function /m);return app.slice(start,end<0?undefined:start+1+end);}
const sid='VR-'+'a'.repeat(24),hash=n=>n.toString(16).padStart(64,'0');
function conversation(){return {id:'ai-batch',suiteKey:'jp-landing-page-25',suiteCount:34,count:34,size:'1500x2000',quality:'high',model:'gpt-image-2.5-sunburst',
  lockLevel:'exact',suiteCountry:'JP',suitePlanVersion:'saved-plan',suiteRunId:'saved-run',materials:[],jp25Workbench:{},
  robotBridge:{version:bridge.VERSION,sessionId:sid,signature:'fixture'},
  suitePages:Array.from({length:34},(_,i)=>({page:i+1,title:'画面'+(i+1),robotPipelineVersion:bridge.VERSION,robotSessionId:sid,
    robotSpecHash:hash(i+1),robotPromptHash:hash(i+1),modelPrompt:'Create page '+(i+1),resolvedPrompt:'Create page '+(i+1)}))};}
function provider(n){return {ok:true,pending:false,jobId:'AIJ-'+n,suitePages:[],suiteKey:'',suiteCount:0,suiteCountry:'KR',suiteRunId:'',suitePlanVersion:'',
  lockLevel:'strict',materials:[{id:'material-'+n,promptSource:'independent-design-robot',promptAgentSessionId:sid,
    promptAgentPage:n,promptAgentSpecHash:hash(n),promptAgentPromptHash:hash(n),previewUrl:'/private-'+n+'.png'}]};}
const cfg={count:34,unit:'张',label:'日本服装34图',planVersion:'saved-plan'};
const realm={console,Map,Set,Date,JSON,RobotSuiteBridge:bridge,aiImageSuiteConfig:()=>cfg,AI_IMAGE_SUITE_CONFIGS:{'jp-landing-page-25':cfg}};
vm.createContext(realm);vm.runInContext(fn('aiImageMaterialsFromPayload')+'\n'+fn('mergeAiImageSuitePayload'),realm);
const api=async(path,opts)=>{const q=JSON.parse(opts.body||'{}');
  if(path.endsWith('/accept'))return {ok:true};
  if(path.endsWith('/render'))return {ok:true,pending:true,jobId:'AIJ-'+q.page,page:q.page,specHash:hash(q.page),promptHash:hash(q.page)};
  throw Error('Unexpected API '+path);};
(async()=>{
  assert(bridge.renderPanel(conversation()).includes('data-jp25-action="remaining"'),
    'The remaining-images button must never use the legacy all/reset action');
  const preserveExpr=app.match(/const preserveJp25 = ([^;]+);/)[1];
  assert(vm.runInNewContext(preserveExpr,{jp25Action:'all',aplusActive:false,RobotSuiteBridge:bridge,conversation:conversation()}),
    'An already bound robot all-action must also preserve completed signed images');
  const c=conversation(),ctx={api,runToken:'batch1'};
  await Promise.all([bridge.submit(c,1,ctx),bridge.submit(c,2,ctx)]);
  realm.mergeAiImageSuitePayload(c,bridge.decorateResult(c,1,provider(1)));
  // Before the fix this throws the user's exact "成图与当前页面版本不一致".
  realm.mergeAiImageSuitePayload(c,bridge.decorateResult(c,2,provider(2)));
  assert.equal(c.suitePages.length,34);assert.equal(c.suiteCountry,'JP');assert.equal(c.lockLevel,'exact');
  assert.equal(c.suiteRunId,'saved-run');assert.equal(c.suitePlanVersion,'saved-plan');
  assert.deepEqual(Array.from(c.materials,m=>m.suitePage),[1,2]);
  // Full suite in out-of-order waves; every saved spec stays intact.
  const before=c.suitePages.map(p=>p.robotSpecHash);
  for(let start=3;start<=34;start+=4){
    const nums=Array.from({length:Math.min(4,35-start)},(_,i)=>start+i);
    await Promise.all(nums.map(n=>bridge.submit(c,n,ctx)));
    for(const n of nums.reverse())realm.mergeAiImageSuitePayload(c,bridge.decorateResult(c,n,provider(n)));
  }
  assert.equal(c.materials.length,34);assert.deepEqual(c.suitePages.map(p=>p.robotSpecHash),before);
  const reloaded=conversation();reloaded.suitePages=[];let paid=0;
  const projectJobs=[1,2,3,4].map(n=>({page:n,requestId:'original-'+n,jobId:'AIJ-'+n,status:'queued',specHash:hash(n),promptHash:hash(n)}));
  const recoveryCtx={api:async(path)=>{
    if(path.endsWith('/suite-state'))return {ok:true,planSource:bridge.VERSION,binding:{sessionId:sid,signature:'fixture'},
      ready:true,stage:'complete',suiteCount:34,suitePages:conversation().suitePages,
      project:{sessionId:sid,totalCount:34,mainCount:20,blueprint:{pages:[]},events:[],jobs:projectJobs}};
    if(path.includes('/ai-image-jobs/'))return provider(Number(path.split('-').pop()));
    paid++;throw Error('Unexpected provider submission');},merge:p=>realm.mergeAiImageSuitePayload(reloaded,p)};
  const summary=await bridge.recover(reloaded,recoveryCtx);
  assert.equal(paid,0);assert.equal(summary.succeeded,4);assert.equal(reloaded.suitePages.length,34);
  assert.equal(reloaded.materials.length,4);assert.equal(reloaded.robotSubmissions[3].requestId,'original-3');
  assert.equal(reloaded.error,'');
  // Refresh must not invalidate signed images merely because front-end input
  // references vanished; actual model/quality edits still invalidate them.
  const w=require('../static/jp25-workbench.js');
  reloaded.materials.forEach(m=>m.jp25Revision=w.revision(reloaded,m.suitePage));
  reloaded.suitePlanSignature='after-browser-reload';
  assert.equal(w.remaining(reloaded).length,30);
  reloaded.quality='medium';assert.equal(w.remaining(reloaded).length,34);
  // Exercise the actual scheduler AND actual merge with the actual JP revision
  // rules. A resumed suite keeps its first 10 and submits exactly pages 11..34.
  const resumedBatch=conversation(),submitted=[];
  for(let n=1;n<=10;n++) {
    resumedBatch.robotSubmissions||={};
    resumedBatch.robotSubmissions[n]={jobId:'AIJ-'+n,specHash:hash(n),terminal:true};
    realm.mergeAiImageSuitePayload(resumedBatch,bridge.decorateResult(resumedBatch,n,provider(n)));
    resumedBatch.materials.find(m=>m.suitePage===n).jp25Revision=w.revision(resumedBatch,n);
  }
  const scheduler={...realm,crypto,performance,JP25Workbench:w,aiImageGenerationAbortController:null,
    syncAiImageSavedPlan:async()=>{},
    aiImageGenerationProfile:()=>({maxRetries:0,autoRetryCycles:0}),createAiImageSuiteRunId:()=>'run',
    aiImageSuiteUsesGeneratedStyleAnchor:()=>false,updateAiImageSuiteProgress(){},throwIfAiImageGenerationAborted(){},
    aiImageGenerationNodeForPage:()=>({id:'fixture'}),aiImageGenerationWorkerCount:()=>4,
    api:async(path,opts)=>{if(path.endsWith('/render'))submitted.push(JSON.parse(opts.body).page);return api(path,opts);},
    waitForAiImageJob:async ticket=>provider(Number(ticket.jobId.split('-').pop())),
    buildAiImageSuiteFormData:()=>{throw Error('Legacy form used');},
    aiImageMissingSuitePages:()=>w.remaining(resumedBatch),aiImageConversationTitle:()=>'suite',
    syncAiImageStateFromConversation(){},persistAiImageState(){},$:()=>({}),renderAiImageSidebar(){},
    renderAiImageForm(){},renderAiImageResults(){},loadAiImageHealth:async()=>{},showToast(){},
    aiImageSavedPlanError:m=>/机器人方案/.test(m),isAiImageGenerationAborted:()=>false,aiImageSuiteTransientError:()=>false};
  vm.createContext(scheduler);
  vm.runInContext(fn('aiImageMaterialsFromPayload')+'\n'+fn('mergeAiImageSuitePayload')+'\n'+fn('generateAiImageSuitePages'),scheduler);
  await scheduler.generateAiImageSuitePages({conversation:resumedBatch,prompt:'fixture',effectiveIntent:'fixture',
    targetPages:w.remaining(resumedBatch),button:{},startedAt:performance.now()});
  assert.deepEqual(submitted.sort((a,b)=>a-b),Array.from({length:24},(_,i)=>i+11));
  assert.equal(resumedBatch.status,'done');assert.equal(w.remaining(resumedBatch).length,0);
  assert.equal(resumedBatch.suitePages.length,34);assert.equal(resumedBatch.materials.length,34);
  // An actual spec change remains blocked; do not "fix" this by disabling it.
  c.suitePages[2].robotSpecHash=hash(999);
  assert.throws(()=>bridge.decorateResult(c,3,provider(3)),/成图与当前页面版本不一致/);
  console.log('Robot 34-page batch with real single-image envelopes and actual main merge: passed');
})().catch(e=>{console.error(e);process.exitCode=1});
