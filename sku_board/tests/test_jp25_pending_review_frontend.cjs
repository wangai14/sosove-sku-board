const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),assert=require('node:assert/strict');
const source=fs.readFileSync(path.join(__dirname,'../static/app.js'),'utf8');
function fn(name){const start=source.search(new RegExp(`^(?:async )?function ${name}\\(`,'m'));assert.ok(start>=0,name);const next=source.slice(start+1).search(/^(?:async )?function \w+\(/m);return source.slice(start,next<0?undefined:start+1+next);}
const planningStart=source.indexOf('async function generateAiImage');
const callMatch=/await prepareAiImageSuitePlan\(conversation, prompt, effectiveIntent(?:, request)?\);/.exec(source.slice(planningStart));
assert.ok(callMatch,'actual planning call must be found before extracting the catch');
const planningCall=planningStart+callMatch.index;
const catchStart=source.indexOf('} catch (error) {',planningCall);
const catchEnd=source.indexOf('    plannedThisRun = true;',catchStart);
const actualCatch=source.slice(catchStart+'} catch (error) {'.length,catchEnd).replace(/\s*}\s*$/,'');
const ctx=vm.createContext({console,assert});
const hasHelper=source.includes('function aiImagePlanningFailureState(');
vm.runInContext((hasHelper?fn('aiImagePlanningFailureState'):'')+fn('aiImageStatusText')+`
const aiImageModeLabel=()=> '参考图翻新',aiImageSuiteConfig=()=>({label:'日本25图',count:25,unit:'张'}),aiImageCodCountryActive=()=>false;
const c={suiteKey:'jp-landing-page-25',status:'error',suitePages:Array.from({length:25},(_,i)=>({page:i+1})),
  director:{creativePassStats:{semanticReviewVersion:'jp25-source-semantic-v1',semanticReviewedPages:19,semanticBlockedPages:[3,6,17,22,23,24]}}};
const conversation=c,error=new Error('线上七层Prompt当前完成 19/25 页，请再次点击生成继续策划');
const button={disabled:false,textContent:''},original='生成';let aiImageGenerationAbortController={},aiImageGenerationStartedAt=1;
const isAiImageGenerationAborted=()=>false,syncAiImageStateFromConversation=()=>{},renderAiImageSidebar=()=>{},renderAiImageResults=()=>{},showToast=()=>{};
const elements=new Map();const $=id=>{if(!elements.has(id))elements.set(id,{textContent:''});return elements.get(id)};
function originalPlanningCatch(){${actualCatch}}
originalPlanningCatch();assert.equal(c.status,'planned');assert.match($('#ai-image-status').textContent,/待修正/);
const next=aiImagePlanningFailureState(c,error);
assert.equal(next.status,'planned');assert.match(next.message,/待修正/);assert.ok(next.message.includes('19/25'));
c.status=next.status;assert.match(aiImageStatusText({},c),/待修正/);assert.doesNotMatch(aiImageStatusText({},c),/已就绪|失败/);
const transport=aiImagePlanningFailureState(c,new Error('网络连接失败：HTTP 503'));
assert.equal(transport.status,'error');
c.director.creativePassStats={semanticReviewVersion:'old-pass',semanticReviewedPages:25,semanticBlockedPages:[]};
const fresh=aiImagePlanningFailureState(c,new Error('AI 策划尚未完成：线上七层Prompt 23/25 页；卖点与画面检查未通过页，等待修正：7,14'));
assert.equal(fresh.status,'planned');assert.ok(fresh.message.includes('23/25'));
assert.deepEqual(fresh.reviewStats.semanticBlockedPages,[7,14]);
console.log('JP25 semantic pending is reviewable, not a failed image task; transport errors remain errors.');
`,ctx);
