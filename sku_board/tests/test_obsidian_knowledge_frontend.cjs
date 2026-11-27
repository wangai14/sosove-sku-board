const assert=require('node:assert/strict');
const fs=require('node:fs');
const w=require('../static/jp25-workbench.js');
const c={id:'knowledge-test',title:'裤装',suiteKey:'jp-landing-page-25',suiteCount:34,status:'planned',materials:[],suitePages:[],director:{}};
let view=w.render(c);
assert.ok(view.includes('新方案将按页加载参考笔记'));
assert.ok(view.includes('data-jp25-action="knowledge-plan"'));
c.director.knowledgeReport={version:'obsidian-apparel-v1',status:'ready',fingerprint:'a'.repeat(64),
 sources:[{id:'KB1',title:'<script>bad</script>',path:'03-规则/fabric.md',version:'1',hash:'b'.repeat(64)}],
 pageSources:[{page:16,sourceIds:['KB1']},{page:18,sourceIds:[]}]};
view=w.render(c);
assert.ok(view.includes('&lt;script&gt;bad&lt;/script&gt;'));
assert.ok(!view.includes('<script>bad</script>'));
assert.ok(view.includes('提供给第 16 页'));
assert.ok(view.includes('并非模型遵循或成图通过验收的证明'));
c.suitePages=[{page:16,role:'面料',headline:'日文标题',scene:'Side light',
 jp25AuthoringVersion:'jp25-continuous-v1',jp34LayoutVersion:'apparel-34-slots-v1',
 visualEnhancement:{imagePrompt:'Create a macro.',approvedCopy:{headline:'日文标题',labels:[]}}}];
c.apiKey='NEVER_ARCHIVE';c.messages=['NEVER_ARCHIVE'];
const payload=w.knowledgeArchivePayload(c,'人工评审');
assert.equal(payload.pages[0].page,16);
assert.ok(!JSON.stringify(payload).includes('NEVER_ARCHIVE'));
c.knowledgeArchive={path:'06-项目复盘/<bad>.md'};
view=w.render(c);assert.ok(view.includes('待评审'));assert.ok(view.includes('&lt;bad&gt;'));
c.status='planning';view=w.render(c);
assert.ok(/data-jp25-action="knowledge-archive" disabled/.test(view));
const app=fs.readFileSync(require.resolve('../static/app.js'),'utf8');
assert.ok(app.includes('prepareAiImageSuitePlan(conversation, prompt, effectiveIntent, request)'));
assert.ok(app.includes('knowledgeRefreshId:crypto.randomUUID()'));
assert.ok(app.includes('/api/sku-board/obsidian-knowledge-archive'));
console.log('Knowledge UI: sources, honest status, escaping, allowlisted archive, busy gate and explicit planning refresh passed.');
const vm=require('node:vm');
const start=app.indexOf('async function handleJp25Action(');
const next=app.slice(start+1).search(/^(?:async )?function \w+\(/m);
assert.ok(start>=0&&next>0);
const state={id:'actions',suiteKey:'jp-landing-page-25',suitePages:[{page:16,scene:'Original scene'}],
  materials:[{id:'original-image'}],director:{},status:'planned'};
const calls=[];
const ctx=vm.createContext({console,JSON,Date,crypto:{randomUUID:()=> 'fixture-refresh-id'},
  ensureAiImageConversation:()=>state,JP25Workbench:w,aiImageGenerationAbortController:null,
  generateAiImage:async(event,options)=>{calls.push(options)},
  $:()=>({value:'Human review'}),renderAiImageResults:()=>{},persistAiImageState:()=>{},showToast:()=>{},
  api:async(url,options)=>{calls.push({url,payload:JSON.parse(options.body)});return {archive:{status:'pending',path:'06-项目复盘/test.md'}}}});
vm.runInContext(app.slice(start,start+1+next),ctx);
(async()=>{
 await ctx.handleJp25Action('knowledge-plan');
 assert.equal(calls[0].jp25Action,'plan');
 assert.equal(calls[0].knowledgeRefreshId,'fixture-refresh-id');
 assert.equal(state.materials[0].id,'original-image');
 state.suitePages[0].scene='Changed scene';
 assert.equal(state.knowledgePlanHistory[0].pages[0].scene,'Original scene');
 await ctx.handleJp25Action('knowledge-archive');
 assert.equal(calls[1].url,'/api/sku-board/obsidian-knowledge-archive');
 assert.equal(calls[1].payload.evaluation,'Human review');
 assert.equal(state.knowledgeArchive.status,'pending');
 assert.equal(state.knowledgeArchiving,false);
 console.log('Actual knowledge actions: plan-only request, immutable prior-plan copy, old images retained and pending archive passed.');
})().catch(e=>{console.error(e);process.exitCode=1});
