const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
global.crypto=require('node:crypto').webcrypto;
const bridge=require('../static/robot-suite-bridge.js');
const app=fs.readFileSync(require.resolve('../static/app.js'),'utf8');
const sid='VR-'+ 'a'.repeat(24),hash='b'.repeat(64),prompt='Create the exact page. Exact copy.';
const page=n=>({page:n,title:'页'+n,scene:'场景'+n,mood:'轻快',effects:'无',sellingPoints:['真实细节'],
  resolvedPrompt:prompt,modelPrompt:prompt,robotSpecHash:hash,robotPromptHash:hash,
  robotSessionId:sid,robotPipelineVersion:bridge.VERSION});
function result(ready=true){return {ok:true,binding:{sessionId:sid,signature:'binding-fixture',clientKey:'ai-fixture'},
  planSource:bridge.VERSION,ready,stage:ready?'complete':'analysis',suiteCount:3,
  project:{sessionId:sid,totalCount:3,mainCount:2,detailCount:1,revision:1,events:[],activeGlobalStyle:{aesthetic:'清爽'}},
  suitePages:ready?[1,2,3].map(page):[]};}
function setup(){const calls=[];let first=true;
  const c={id:'ai-fixture',suiteKey:'jp-landing-page-25',size:'1500x2000',materials:[{suitePage:1,id:'old'}],
    model:'gpt-image-2.5-sunburst',quality:'high',jp25Workbench:{}};
  const ctx={config:{count:3,mainCount:2,detailCount:1,planVersion:'fixture'},effectiveIntent:'用户完整卖点',
    planning:{references:[{name:'p.png',role:'product',file:new Blob(['original-pixels'],{type:'image/png'})}]},roleFor:r=>r.role,
    api:async(path,opts={})=>{const body=opts.body instanceof FormData?opts.body:JSON.parse(opts.body||'{}');calls.push({path,body});
      if(path.endsWith('/suite-create'))return result(!first);
      if(path.endsWith('/suite-step')){first=false;return result();}
      if(path.endsWith('/suite-state'))return result();
      if(path.endsWith('/render'))return {ok:true,pending:true,jobId:'AIJ-fixture',page:body.page,specHash:hash,promptHash:hash};
      if(path.endsWith('/accept'))return {ok:true};
      throw Error('Unexpected API '+path);
    }};return {c,ctx,calls};}
(async()=>{
  const {c,ctx,calls}=setup();await bridge.plan(c,ctx);
  assert(bridge.bound(c));assert.equal(c.robotHistory[0].materials[0].id,'old');assert.equal(c.materials.length,0);
  assert.deepEqual(calls.map(x=>x.path.split('/').pop()),['suite-create','suite-step']);
  assert.equal(await calls[0].body.get('reference0').text(),'original-pixels');
  assert.equal(calls[0].body.get('suiteBrief'),'用户完整卖点');
  assert.equal(c.suitePages[0].modelPrompt,prompt);assert(bridge.status(c.suitePages,3).ready);
  assert(!bridge.status([page(1),page(1),page(3)],3).ready);
  assert(!bridge.status([{...page(1),robotSessionId:'other'},page(2),page(3)],3).ready);
  await bridge.sync(c,ctx);
  const changed={...ctx,effectiveIntent:'新需求'};await assert.rejects(bridge.sync(c,changed),/需求或原图已变化/);
  const renderCtx={...ctx,runToken:'run1',model:c.model,quality:c.quality,nodeId:'node1',operationId:'c'.repeat(32)};
  const submitted=await bridge.submit(c,1,renderCtx);assert.equal(submitted.jobId,'AIJ-fixture');
  await bridge.submit(c,1,renderCtx);assert.equal(calls.filter(x=>x.path.endsWith('/render')).length,1);
  const rq=calls.find(x=>x.path.endsWith('/render')).body;
  assert.equal(rq.specHash,hash);assert.equal(rq.nodeId,'node1');assert.equal(rq.operationId,'c'.repeat(32));
  const output=bridge.decorateResult(c,1,{ok:true,pending:false,materials:[{id:'new',previewUrl:'/private.png'}]});
  assert.equal(output.materials[0].suitePage,1);assert.equal(output.materials[0].modelPrompt,prompt);
  assert.equal(output.materials[0].robotSessionId,sid);
  const staleApi={...ctx,api:async()=>({...result(),suitePages:[{...page(1),robotSpecHash:'c'.repeat(64)},page(2),page(3)]})};
  await assert.rejects(bridge.sync(c,staleApi),/逐张词已变化/);
  await assert.rejects(bridge.submit(c,2,{...renderCtx,editSource:{id:'original'}}),/选区编辑/);
  // Lost HTTP step: the same step ID is retried, never another tool in disguise.
  const lost=setup();let token;const base=lost.ctx.api;
  lost.ctx.api=async(path,opts)=>{if(path.endsWith('/suite-step')&&!token){token=JSON.parse(opts.body).requestId;throw Error('network lost');}return base(path,opts);};
  await assert.rejects(bridge.plan(lost.c,lost.ctx),/network lost/);await bridge.plan(lost.c,lost.ctx);
  assert.equal(lost.calls.find(x=>x.path.endsWith('/suite-step')).body.requestId,token);
  const repairing=setup();let repairSteps=0;const repairApi=repairing.ctx.api;
  repairing.ctx.api=async(path,opts)=>{
    if(path.endsWith('/suite-step')){
      repairSteps++;
      return repairSteps===1?{...result(false),stage:'prompt',suitePages:[page(1),page(3)],repairPending:true,warning:'第2页 mustPreserve 格式待补正'}:result();
    }
    return repairApi(path,opts);
  };
  await bridge.plan(repairing.c,repairing.ctx);assert.equal(repairSteps,2);
  assert(bridge.status(repairing.c.suitePages,3).ready);
  assert(!repairing.calls.some(x=>x.path.endsWith('/render')),'Automatic field repair is text planning only');
  const resumed=setup();await bridge.plan(resumed.c,resumed.ctx);resumed.calls.length=0;
  const resumeCtx={...resumed.ctx,allowStoredReferences:true,planning:{references:[]}};
  await bridge.plan(resumed.c,resumeCtx);
  assert.deepEqual(resumed.calls.map(x=>x.path.split('/').pop()),['suite-state'],'Plan-only continuation reuses server originals after refresh');
  await assert.rejects(bridge.plan(resumed.c,{...resumeCtx,effectiveIntent:'已改需求'}),/原需求已变化/);
  resumed.c.robotBridge.referencesCleared=true;
  await assert.rejects(bridge.plan(resumed.c,resumeCtx),/重新上传/);
  // Lost render response retries same immutable request, not a fresh billable call.
  const lostRender=setup();await bridge.plan(lostRender.c,lostRender.ctx);let renderId;const original=lostRender.ctx.api;
  lostRender.ctx.api=async(path,opts)=>{if(path.endsWith('/render')&&!renderId){renderId=JSON.parse(opts.body).requestId;throw Error('lost render');}return original(path,opts);};
  await assert.rejects(bridge.submit(lostRender.c,1,{...lostRender.ctx,runToken:'r1'}),/lost render/);
  await bridge.submit(lostRender.c,1,{...lostRender.ctx,runToken:'r2'});
  assert.equal(lostRender.calls.find(x=>x.path.endsWith('/render')).body.requestId,renderId);
  bridge.noteError(lostRender.c,1,{code:'ai_image_job_failed',path:'/api/sku-board/ai-image-jobs/AIJ-fixture'});
  await assert.rejects(bridge.submit(lostRender.c,1,{...lostRender.ctx,runToken:'r1'}),/本轮任务已结束/);
  await bridge.submit(lostRender.c,1,{...lostRender.ctx,runToken:'r3'});
  assert.notEqual(lostRender.calls.filter(x=>x.path.endsWith('/render')).at(-1).body.requestId,renderId);
  const diagnosisRealm={aiImageSavedPlanError:()=>true};vm.createContext(diagnosisRealm);
  const diagStart=app.indexOf('function aiImageErrorDiagnosis(');
  vm.runInContext(app.slice(diagStart,app.indexOf('\nfunction aiImageCodHookCanRecover(',diagStart)),diagnosisRealm);
  const diagnosis=diagnosisRealm.aiImageErrorDiagnosis('AI 策划失败：机器人方案：本轮已保留 2 页；待补页 2：机器人列表字段格式异常');
  assert.equal(diagnosis.title,'机器人提示词策划待补全');assert.deepEqual([...diagnosis.actions],['robot-plan']);
  // Existing main function: bridge runs before the legacy planner upload.
  const actual=setup(),realm={console,JSON,FormData,RobotSuiteBridge:bridge,AplusWorkbench:{active:()=>false},
    loadAiImageConfig:async()=>{},aiImageSuiteConfig:()=>actual.ctx.config,aiImageSuitePlanningInputs:()=>actual.ctx.planning,
    robotSuiteContext:()=>actual.ctx,aiImageSuitePlanSignature:()=>'current',syncAiImageStateFromConversation(){},persistAiImageState(){},renderAiImageResults(){}};
  vm.createContext(realm);
  const start=app.indexOf('async function prepareAiImageSuitePlan(');
  vm.runInContext(app.slice(start,app.indexOf('\nasync function aiImageSuiteStyleAnchorFile',start)),realm);
  await realm.prepareAiImageSuitePlan(actual.c,'old template','用户完整卖点');
  assert(bridge.bound(actual.c));assert.equal(actual.c.suitePlanSignature,'current');
  assert(!actual.calls.some(x=>x.path.includes('ai-image-suite-plan')));
  const html=bridge.renderPanel({...c,suitePages:[{...page(1),title:'<script>alert(1)</script>'}]});
  assert(html.includes('?session='+sid));assert(!html.includes('<script>'));assert(html.includes('全局风格'));
  // Actual main renderer: canonical robot submit + normal job poll/merge, no old form builder.
  const image=setup();await bridge.plan(image.c,image.ctx);
  const renderRealm={console,JSON,performance,Date,Map,Set,crypto,RobotSuiteBridge:bridge,
    JP25Workbench:{active:()=>false},aiImageGenerationAbortController:null,
    syncAiImageSavedPlan:()=>bridge.sync(image.c,image.ctx),aiImageSuiteConfig:()=>({...image.ctx.config,unit:'张',label:'机器人套图'}),
    aiImageGenerationProfile:()=>({maxRetries:0,autoRetryCycles:0}),createAiImageSuiteRunId:()=>'run',
    aiImageSuiteUsesGeneratedStyleAnchor:()=>false,updateAiImageSuiteProgress(){},throwIfAiImageGenerationAborted(){},
    aiImageGenerationNodeForPage:()=>({id:'selected-node'}),aiImageGenerationWorkerCount:()=>2,
    api:image.ctx.api,waitForAiImageJob:async()=>({ok:true,pending:false,materials:[{id:'image'}]}),
    buildAiImageSuiteFormData:()=>{throw Error('legacy form used');},
    mergeAiImageSuitePayload:(conv,p)=>{conv.materials.push(...p.materials);return p.materials;},
    aiImageMissingSuitePages:()=>[],aiImageConversationTitle:()=>'套图',syncAiImageStateFromConversation(){},persistAiImageState(){},
    $:()=>({}),renderAiImageSidebar(){},renderAiImageForm(){},renderAiImageResults(){},loadAiImageHealth:async()=>{},showToast(){}};
  vm.createContext(renderRealm);const imageStart=app.indexOf('async function generateAiImageSuitePages(');
  vm.runInContext(app.slice(imageStart,app.indexOf('\nfunction validateAiImageModeInputs(',imageStart)),renderRealm);
  await renderRealm.generateAiImageSuitePages({conversation:image.c,prompt:'old',effectiveIntent:image.ctx.effectiveIntent,targetPages:[1,2,3],button:{},startedAt:performance.now()});
  assert.deepEqual(image.c.materials.map(m=>m.suitePage),[1,2,3]);assert.equal(image.c.status,'done');
  assert.equal(image.calls.filter(x=>x.path.endsWith('/render')).length,3);
  const workbench=require('../static/jp25-workbench.js');
  const versions={suiteKey:'jp-landing-page-25',suiteCount:3,jp25Workbench:{},suitePages:[page(1)],materials:[]};
  const oldMaterial={suitePage:1,jp25Revision:workbench.revision(versions,1)};
  assert(workbench.current(versions,oldMaterial));versions.suitePages[0].robotSpecHash='d'.repeat(64);
  assert(!workbench.current(versions,oldMaterial),'Robot prompt changes invalidate prior images, not just the displayed prompt');
  bridge.noteError(c,2,{code:'ai_image_job_cancelled',path:'/api/sku-board/design-robot/render'});
  console.log('Robot/main-panel planning, immutable render, recovery, actual app integration: passed');
})().catch(e=>{console.error(e);process.exitCode=1});
