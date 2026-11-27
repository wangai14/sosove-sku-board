// Exercise the standalone page's actual event handlers and network orchestration.
// Fake DOM/I/O only; no live model, credentials, uploads or paid generation.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const vm=require('node:vm');
const {File}=require('node:buffer');
const crypto=require('node:crypto');
const elements=new Map(),listeners={},storage=new Map(),requests=[];
class Element{
  constructor(){this.value='';this.textContent='';this.innerHTML='';this.hidden=false;this.disabled=false;this.dataset={};this.files=[];this.handlers={};}
  addEventListener(name,fn){this.handlers[name]=fn;}
  focus(){}
}
function element(selector){if(!elements.has(selector))elements.set(selector,new Element());return elements.get(selector);}
const document={querySelector:element,querySelectorAll:()=>[],addEventListener:(name,fn)=>listeners[name]=fn};
element('#main-count').value='2';element('#detail-count').value='1';element('#market').value='JP';
element('#language').value='Japanese';element('#size').value='1500x2000';element('#name').value='独立机器人测试';
let saved=null,jobCount=0,loseResponse=false,failOnePlan=false;
function proposal(n){return {page:n,title:'设计'+n,section:'main',role:'Hook',goal:'真实结构',kind:'editorial',
  scene:'窗边展示当前产品',mood:'从容',effects:'无',lighting:'自然侧光',layout:'左右分区',shot:'中景',
  headline:'自然な一着',labels:['日常'],sellingPoints:['已观察结构'],mustPreserve:['商品外形'],onlyChange:['场景'],
  resolvedPrompt:'Create independent page '+n+' with exact garment and Japanese copy.',promptHash:'hash'+n,specHash:'spec'+n,blueprintVersion:1};}
function summary(){return saved?[{sessionId:saved.sessionId,name:saved.name,totalCount:3,plannedCount:saved.pages.length,updated:1}]:[];}
function response(payload,status=200){return {ok:status<400,status,json:async()=>structuredClone(payload)};}
async function fetch(url,opts){
  const body=opts.body instanceof FormData?opts.body:opts.body?JSON.parse(opts.body):{};
  requests.push({url,body,method:opts.method});
  if(url==='/api/sku-board/session')return response({ok:true,user:{username:'alice',role:'admin'}});
  if(url.endsWith('/ai-director-settings'))return response({ok:true,director:{model:'fixture',visionEnabled:true}});
  if(url.endsWith('/history'))return response({ok:true,projects:summary()});
  if(url.endsWith('/capabilities'))return response({ok:true,features:['diagnosis','region-edit','live-search']});
  if(url.endsWith('/create')){
    assert.equal(body.get('mainCount'),'2');assert.equal(body.get('reference0').name,'fixture.png');
    saved={sessionId:'VR-fixture',version:'v1',revision:0,name:'独立机器人测试',requirements:'fixture',market:'JP',language:'Japanese',
      creativePlanVersion:2,globalStyleToolsVersion:1,references:[{index:1,role:'product'}],totalCount:3,mainCount:2,detailCount:1,analysis:{},blueprint:{},blueprintVersion:0,
      turns:[],events:[],pages:[],accepted:{},jobs:[]};
    return response({ok:true,project:saved});
  }
  if(url.endsWith('/session'))return response({ok:true,project:saved});
  if(url.endsWith('/turn')){
    assert.equal(body.revision,saved.revision);
    if(failOnePlan&&body.action==='plan_storyboard'){failOnePlan=false;return response({ok:false,error:'fixture SKU配色冲突：原图2'},400);}
    saved.revision++;
    if(body.action==='analyze_images')saved.analysis={summary:'绿色圆领服装',facts:['绿色','圆领','短袖'],unknowns:['成分'],categoryDiagnosis:'需展示穿搭与细节',images:[]};
    if(body.action==='plan_global_style'){saved.globalStyleDraft={globalStyle:{aesthetic:'AI日杂草案',colorTone:'奶油白',mood:'从容',person:'成年女性',mainStrategy:'轮廓到选色',detailStrategy:'深入疑虑'},created:1};}
    if(body.action==='plan_storyboard'){saved.blueprint={schemaVersion:2,globalStyle:{},sellingPointExpansion:[],narrative:'轮廓到细节',pages:[1,2,3].map(proposal)};saved.blueprintVersion=1;}
    if(body.action==='write_page_prompts'){
      if(!saved.blueprint?.pages?.length)saved.blueprint={pages:[{page:1},{page:2},{page:3}]};saved.blueprintVersion=1;
      for(const n of body.pageNumbers){saved.pages=saved.pages.filter(p=>p.page!==n);saved.pages.push(proposal(n));}
    }
    if(body.action==='auto'){
      assert.deepEqual(body.pageNumbers,[2]);saved.pages.find(p=>p.page===2).scene='只修改第2页';
      saved.pages.find(p=>p.page===2).specHash='updated2';delete saved.accepted['2'];
    }
    saved.turns.push({role:'user',text:body.message},{role:'assistant',text:'已完成该步骤'});
    if(loseResponse){loseResponse=false;throw new Error('Response lost after server saved');}
    return response({ok:true,project:saved});
  }
  if(url.endsWith('/style-save')){saved.activeGlobalStyle=body.globalStyle;saved.styleRevision=1;saved.revision++;saved.blueprint.styleStale=true;saved.accepted={};return response({ok:true,project:saved});}
  if(url.endsWith('/accept')){saved.accepted[body.page]=body.specHash;return response({ok:true,project:saved});}
  if(url.endsWith('/render')){
    jobCount++;saved.jobs.push({page:body.page,specHash:body.specHash,promptHash:'hash',jobId:'AIJ-TEST',status:'queued'});
    return response({ok:true,jobId:'AIJ-TEST',pending:true});
  }
  if(url.includes('/ai-image-jobs/'))return response({ok:true,status:'success',pending:false,materials:[{previewUrl:'/fixture-output.png'}]});
  throw new Error('Unexpected route '+url);
}
const context={document,fetch,FormData,URL:Object.assign(class URLForTest extends URL{}, {createObjectURL:()=> 'blob:fixture',revokeObjectURL:()=>{}}),
  localStorage:{getItem:k=>storage.get(k)||null,setItem:(k,v)=>storage.set(k,v),removeItem:k=>storage.delete(k)},
  crypto,navigator:{clipboard:{writeText:async value=>context.copied=value}},setInterval:()=>{},console,module:{exports:{}},structuredClone};
const activeLocation={href:'http://127.0.0.1:8793/visual-director?tab=blueprint',search:'?tab=blueprint'};
context.location=activeLocation;
context.window={location:activeLocation,history:{replaceState:(_a,_b,url)=>{const next=new URL(url,activeLocation.href);activeLocation.href=next.href;activeLocation.search=next.search;}}};
vm.createContext(context);
vm.runInContext(fs.readFileSync(path.join(__dirname,'../static/robot-studio.js'),'utf8'),context);
vm.runInContext(fs.readFileSync(path.join(__dirname,'../static/visual-director.js'),'utf8'),context);
async function settle(){for(let n=0;n<8;n++)await new Promise(resolve=>setImmediate(resolve));}
async function clickAction(action){const button=new Element();button.dataset.action=action;await listeners.click({target:{closest:selector=>selector==='[data-action]'?button:null}});}
async function clickPage(action,n){const button=new Element();button.dataset={pageAction:action,page:String(n)};await listeners.click({target:{closest:selector=>selector==='[data-page-action]'?button:null}});}
(async()=>{
  await settle();
  const input=element('#files');input.files=[new File(['fixture'],'fixture.png',{type:'image/png'})];input.handlers.change();
  await clickAction('create');
  assert.equal(saved.revision,1);assert.match(element('#content').innerHTML,/绿色圆领服装/);
  assert.equal(new URL(activeLocation.href).searchParams.get('session'),saved.sessionId,'address follows created or selected project without a reload');
  assert.equal(new URL(activeLocation.href).searchParams.get('tab'),'blueprint');
  assert.equal(requests.filter(r=>r.url.endsWith('/turn')).length,1);
  assert.equal(jobCount,0,'analysis must never submit an image');
  element('#page-numbers').value='1,2';await clickAction('write');
  const page1=structuredClone(saved.pages.find(p=>p.page===1));
  await clickPage('render',1);assert.equal(jobCount,0,'unaccepted page rejected in actual UI handler');
  await clickPage('accept',1);await clickPage('copy',1);assert.equal(context.copied,page1.resolvedPrompt);
  await clickPage('render',1);assert.equal(jobCount,1);
  assert.match(element('#content').innerHTML,/fixture-output.png/);
  element('#message').value='只修改第2页';element('#page-numbers').value='2';loseResponse=true;
  const before=requests.filter(r=>r.url.endsWith('/turn')).length;
  await clickAction('send');
  assert.equal(saved.pages.find(p=>p.page===1).resolvedPrompt,page1.resolvedPrompt);
  assert.equal(saved.pages.find(p=>p.page===2).scene,'只修改第2页');
  assert.equal(requests.filter(r=>r.url.endsWith('/turn')).length,before+1,'lost response should sync, not resubmit');
  assert.equal(storage.has('design-robot:alice:pending:VR-fixture'),false,'completed revision clears pending request');
  await clickAction('fill');
  assert.equal(saved.pages.length,3,'fill requests only missing pages');
  const last=requests.filter(r=>r.url.endsWith('/turn')).at(-1);assert.deepEqual(last.body.pageNumbers,[3]);
  const view=new Element();view.dataset.tab='inspector';
  await listeners.click({target:{closest:selector=>selector==='[data-tab]'?view:null}});
  assert.match(element('#content').innerHTML,/studio-overlay/);
  view.dataset.tab='market';await listeners.click({target:{closest:selector=>selector==='[data-tab]'?view:null}});
  assert.match(element('#content').innerHTML,/公开市场/);
  const search=new Element();search.dataset.studioAction='research';
  await listeners.click({target:{closest:selector=>selector==='[data-studio-action]'?search:null}});
  assert.equal(requests.filter(r=>r.url.endsWith('/turn')).at(-1).body.action,'research_market');
  delete saved.creativePlanVersion;await clickAction('sync');
  const blocked=requests.filter(r=>r.url.endsWith('/turn')).length;
  await clickAction('plan-prompts');
  assert.equal(requests.filter(r=>r.url.endsWith('/turn')).length,blocked,'old process must not run a new workflow silently');
  saved.creativePlanVersion=2;saved.blueprint={};saved.pages=[];saved.accepted={};await clickAction('sync');
  const start=requests.length,priorJobs=jobCount;
  await clickAction('plan-prompts');
  const chain=requests.slice(start).filter(r=>r.url.endsWith('/turn'));
  assert.deepEqual(chain.map(r=>r.body.action),['plan_storyboard','write_page_prompts']);
  assert.equal(saved.pages.length,3);assert.equal(jobCount,priorJobs,'one-click creative pipeline never submits images');
  view.dataset.tab='blueprint';await listeners.click({target:{closest:selector=>selector==='[data-tab]'?view:null}});
  for(const label of ['主图1','详情图1','场景','氛围','特效','文案','卖点','光照'])assert.ok(element('#content').innerHTML.includes(label),label);
  view.dataset.tab='style';await listeners.click({target:{closest:selector=>selector==='[data-tab]'?view:null}});
  assert.match(element('#content').innerHTML,/全局风格/);assert.match(element('#content').innerHTML,/data-global-style/);
  const style={aesthetic:'日杂风',colorTone:'奶油白与灰色',mood:'轻盈',person:'同一成年模特',mainStrategy:'轮廓到选色',detailStrategy:'疑虑深入'};
  for(const [k,v] of Object.entries(style))element('[data-global-style="'+k+'"]').value=v;
  const originalPages=structuredClone(saved.pages);const previousJobs=jobCount;
  await clickAction('style-save');
  assert.deepEqual(saved.activeGlobalStyle,style);assert.deepEqual(saved.pages,originalPages);assert.equal(jobCount,previousJobs);
  assert.equal(saved.blueprint.styleStale,true);
  await clickAction('style-copy');assert.ok(context.copied.startsWith('【全局风格】'));
  await clickAction('style-draft');assert.equal(saved.globalStyleDraft.globalStyle.aesthetic,'AI日杂草案');assert.deepEqual(saved.activeGlobalStyle,style);
  const edit={dataset:{globalStyle:'mood'},value:'未保存的输入',matches:selector=>selector==='[data-global-style]'};
  listeners.input({target:edit});await clickAction('sync');assert.match(element('#content').innerHTML,/未保存的输入/);
  await clickAction('style-reset');
  saved.storyboardProgress={header:{globalStyle:style},pages:{'1':proposal(1)},errors:{'2':'待补页'}};saved.blueprint={};await clickAction('sync');
  view.dataset.tab='blueprint';await listeners.click({target:{closest:selector=>selector==='[data-tab]'?view:null}});
  assert.match(element('#content').innerHTML,/全局风格/);assert.match(element('#content').innerHTML,/逐张方案已保存 1/);
  saved.blueprint={};saved.pages=[];saved.storyboardProgress={};await clickAction('sync');
  failOnePlan=true;await clickAction('plan-prompts');
  const failedPlanRequest=requests.filter(r=>r.url.endsWith('/turn')).at(-1).body;
  assert(storage.has('design-robot:alice:pending:VR-fixture'));
  const imagesBeforeResume=jobCount;
  await clickAction('plan-prompts');
  assert.equal(saved.pages.length,3,'one-click resumes the pending planning request before completing the remaining pipeline');
  const retryRequests=requests.filter(r=>r.url.endsWith('/turn')&&r.body.requestId===failedPlanRequest.requestId);
  assert.equal(retryRequests.length,2,'resume reuses the same id rather than creating a competing operation');
  assert.equal(jobCount,imagesBeforeResume,'planning recovery never renders');
  console.log('robot workflows: global-style draft/adopt/copy/dirty preservation, partial header visibility and no-render pipeline passed');
})().catch(error=>{console.error(error);process.exitCode=1;});
