const assert=require('node:assert/strict');
const ui=require('../static/robot-knowledge.js');
const trace={version:'robot-knowledge-trace-v1',stage:'write_page_prompts',fingerprint:'frozen-snapshot',
  sources:[{id:'KB-test',title:'<script>method</script>',path:'03-method.md',version:'1',hash:'abc'}],
  matches:[{id:'KB-test',reasons:['版位匹配：material']}],slot:'material'};
let html=ui.pageCard({page:1,specHash:'spec1',knowledgeProvenance:trace});
assert(html.includes('版位匹配：material'));assert(html.includes('frozen-snapshot'));
assert(!html.includes('<script>'));assert(html.includes('不是逐条采纳'));
assert(ui.pageCard({page:2}).includes('历史页未记录'));
assert(ui.pageCard({page:3,knowledgeProvenance:{...trace,sources:[],matches:[],skipReason:'text_free'}}).includes('白底'));
const p={sessionId:'VR-trace',market:'JP',pages:[{page:1,title:'面料',specHash:'spec1',promptHash:'prompt1',knowledgeProvenance:trace}],
  renderReviews:[{page:1,status:'reviewed',specHash:'old',promptHash:'old',summary:'STALE'}]};
const original=JSON.stringify(p);
ui.prepareFeedback(p,1,'spec1');
assert.equal(ui.draft(p).archivePages,'1');assert(ui.draft(p).evaluation.includes('保留的方法'));assert(!ui.draft(p).evaluation.includes('STALE'));
assert.equal(JSON.stringify(p),original,'Preparing a review must not mutate artifacts');
ui.field(p,'evaluation','人工已输入内容');ui.prepareFeedback(p,1,'spec1');assert.equal(ui.draft(p).evaluation,'人工已输入内容');
assert.throws(()=>ui.prepareFeedback(p,1,'old'),/版本/);
assert.equal(ui.feedbackButton(p,{page:1,specHash:'old',promptHash:'old'},{status:'success'}),'');
assert(ui.feedbackButton(p,{page:1,specHash:'spec1',promptHash:'prompt1'},{status:'success'}).includes('data-knowledge-feedback'));
console.log('Knowledge loop UI: scoped attribution, honest history, escaped output and version-bound manual feedback passed');
