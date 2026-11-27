const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const app=fs.readFileSync(require.resolve('../static/app.js'),'utf8'),w=require('../static/aplus-workbench.js');
const c={suiteKey:'amazon-jp-aplus-9',aplusWorkbench:w.normalize({pages:Object.fromEntries(Array.from({length:9},(_,i)=>[i+1,{enabled:[1,3,6].includes(i+1)}]))}),
 materials:[{suitePage:1,aplusPlanKey:'old-plan',id:'keep-history'}],director:{aplusPlanKey:'new-plan'}};
c.aplusPlannedSettings=w.settingsKey(c);const calls=[];
const ctx={console,JSON,performance,Date,Map,Set,JP25Workbench:{active:()=>false,samples:()=>{throw Error('A+ must use its own sample selection')}},AplusWorkbench:w,
 aiImageGenerationAbortController:null,
 syncAiImageSavedPlan:async()=>{},aiImageSuiteConfig:()=>({count:9,unit:'图',label:'A+素材'}),
 aiImageGenerationProfile:()=>({maxRetries:0,autoRetryCycles:0}),createAiImageSuiteRunId:()=>'run-fixture',
 aiImageSuiteUsesGeneratedStyleAnchor:()=>false,updateAiImageSuiteProgress(){},throwIfAiImageGenerationAborted(){},
 aiImageGenerationNodeForPage:()=>({}),aiImageGenerationWorkerCount:()=>1,
 buildAiImageSuiteFormData:(_c,_p,_i,page)=>({page}),
 api:async(_url,options)=>{calls.push(options.body.page);return {materials:[{suitePage:options.body.page,aplusPlanKey:'new-plan',id:'new-'+options.body.page}]}},
 waitForAiImageJob:async p=>p,mergeAiImageSuitePayload:(conversation,p)=>{conversation.materials=conversation.materials.filter(m=>!p.materials.some(n=>n.suitePage===m.suitePage)).concat(p.materials);return p.materials},
 aiImageMissingSuitePages:()=>[2,4,5,7,8,9],aiImageConversationTitle:()=>'A+试样',syncAiImageStateFromConversation(){},
 $:()=>({}),renderAiImageSidebar(){},renderAiImageForm(){},renderAiImageResults(){},loadAiImageHealth:async()=>{},showToast(){}};
vm.createContext(ctx);const start=app.indexOf('async function generateAiImageSuitePages(');
vm.runInContext(app.slice(start,app.indexOf('\nfunction validateAiImageModeInputs(',start)),ctx);
(async()=>{
 await ctx.generateAiImageSuitePages({conversation:c,prompt:'PRODUCT',effectiveIntent:'PRODUCT',targetPages:[1,3,6],button:{},startedAt:performance.now(),sampleOnly:true});
 assert.deepEqual(calls,[1,3,6],'An obsolete hero must not prevent the new hero from being submitted');
 assert.equal(c.status,'sampled');assert.match(c.remoteSummary.message,/1、6、3/);
 assert.deepEqual(w.remaining(c),[],'Disabled candidates must not be reported as missing output');
 console.log('A+ representative samples submit obsolete pages again and exclude disabled candidates');
})().catch(e=>{console.error(e);process.exitCode=1});
