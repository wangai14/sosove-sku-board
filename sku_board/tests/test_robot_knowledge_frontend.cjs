const assert=require('node:assert/strict'),fs=require('node:fs');
const ui=require('../static/robot-knowledge.js');
const p={sessionId:'VR-fixture',revision:2,market:'JP',pages:[{page:1,specHash:'saved1'}],knowledgeWorkflow:{version:ui.VERSION,status:'ready',archives:[],approvals:[]}};
assert(ui.render({...p,knowledgeWorkflow:{}},{role:'admin'}).includes('后端待加载'));
let html=ui.render(p,{role:'admin'});assert(html.includes('只读取已经配置'));assert(html.includes('旧提示词'));assert(html.includes('不调用AI'));
assert.deepEqual(ui.archivePages(p,''),[]);assert.deepEqual(ui.archivePages(p,'1'),[1]);assert.throws(()=>ui.archivePages(p,'2'));assert.throws(()=>ui.archivePages(p,'1,1'));
const report={version:'v1',status:'ready',sources:[{id:'kb',title:'<img src=x onerror=alert(1)>',path:'<script>.md',version:'1',hash:'abc'}],pageSources:[{page:1,sourceIds:['kb']}],fingerprint:'snapshot'};
html=ui.sources(report,'当前固定快照');assert(!html.includes('<img'));assert(!html.includes('<script>'));assert(html.includes('第1页'));assert(html.includes('snapshot'));
const records=new Map();let ids=0,calls=[],merges=[];const ctx={read:k=>records.get(k),write:(k,v)=>records.set(k,v),uuid:()=>String(++ids),api:async(path,q)=>{calls.push([path,q]);return {project:p};},merge:r=>merges.push(r),notice:()=>{}};
const a=ui.requestRecord(p,'archive',{pageNumbers:[1],evaluation:'review'},ctx),b=ui.requestRecord(p,'archive',{pageNumbers:[1],evaluation:'review'},ctx);
assert.deepEqual(a,b);assert.equal(ids,1);
ui.requestRecord({...p,pages:[{page:1,specHash:'new'}]},'archive',{pageNumbers:[1],evaluation:'review'},ctx);assert.equal(ids,2);
(async()=>{
  await assert.rejects(()=>ui.act({...p,knowledgeWorkflow:{}},{role:'admin'},'refresh',ctx));assert.equal(calls.length,0);
  await ui.act(p,{role:'admin'},'refresh',ctx);assert(calls.at(-1)[0].endsWith('/knowledge-refresh'));
  ui.field(p,'archivePages','1');await ui.act(p,{role:'admin'},'archive',ctx);assert.deepEqual(calls.at(-1)[1].pageNumbers,[1]);
  for(const [name,value] of Object.entries({archiveId:'KR-fixture',title:'<title>',body:'Design method.'}))ui.field(p,name,value);
  await assert.rejects(()=>ui.act(p,{role:'admin'},'review',ctx),/勾选/);
  ui.field(p,'humanReviewed',true);await assert.rejects(()=>ui.act(p,{role:'selection'},'review',ctx),/管理员/);
  // Changing method content invalidates an earlier review checkbox.
  ui.field(p,'body','New method.');assert.equal(ui.draft(p).humanReviewed,false);
  p.knowledgeWorkflow.archives=[{id:'KR-fixture',status:'pending',notes:[{path:'<img>.md'}]}];
  ui.field(p,'archiveId','KR-fixture');ui.field(p,'humanReviewed',true);await ui.act(p,{role:'admin'},'review',ctx);
  assert(calls.at(-1)[0].endsWith('/knowledge-review'));assert.equal(calls.at(-1)[1].humanReviewed,true);
  assert(calls.every(([path])=>path.includes('/knowledge-')),'Knowledge actions must never hit AI/image endpoints');
  const source=fs.readFileSync(require.resolve('../static/visual-director.js'),'utf8'),doc=fs.readFileSync(require.resolve('../static/visual-director.html'),'utf8');
  assert(source.includes('RobotKnowledgeUI.act'));assert(source.includes('[data-knowledge-field]'));assert(doc.includes('08 知识库'));assert(doc.indexOf('robot-knowledge.js')<doc.indexOf('src="/static/visual-director.js'));
  console.log('Knowledge UI: honest activation, escaped sources, bounded archive, explicit review and idempotent requests passed');
})().catch(e=>{console.error(e);process.exitCode=1;});
