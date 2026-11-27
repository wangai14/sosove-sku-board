const assert=require('node:assert/strict');
const ui=require('../static/visual-director.js');
assert.equal(typeof ui.projectAddress,'function');
assert.equal(ui.projectAddress('VR-new','http://127.0.0.1:8793/visual-director?session=VR-old&tab=blueprint#proof'),'/visual-director?session=VR-new&tab=blueprint#proof');
assert.equal(typeof ui.toolFailureCard,'function');
const card=ui.toolFailureCard({events:[{tool:'plan_storyboard',status:'failed',requestId:'r1',error:'原图12配色冲突<script>',failureAdvice:{actions:['只补失败页']}}]});
assert(card.includes('原图12'));assert(card.includes('&lt;script&gt;'));assert(!card.includes('<script>'));
assert(!ui.toolFailureCard({events:[{tool:'analyze_images',status:'failed',requestId:'r1',error:'old'},{tool:'analyze_images',status:'completed',requestId:'r1'}]}).includes('old'));
const restored=ui.toolFailureCard({storyboardProgress:{requestId:'r2',errors:{'4':'原图2与本页SKU冲突'}},events:[
  {tool:'plan_storyboard',status:'failed',requestId:'r2',error:'本工具未完成；此前工具成果已保留，可继续本轮。'},
  {tool:'plan_storyboard',status:'failed',requestId:'r2',error:'本工具未完成；此前工具成果已保留，可继续本轮。'}]});
assert(restored.includes('第4页：原图2与本页SKU冲突'));
assert.equal((restored.match(/<strong>/g)||[]).length,1,'show latest failed attempt once');
assert(ui.visualMechanismStatus({storyboardProgress:{pages:{'1':{visualMechanism:{demonstration:'实物展示',frameStructure:'双联'}}}}}).includes('1/1'));
assert.equal(typeof ui.toolEventView,'function');
const attempts=[{tool:'write_page_prompts',requestId:'same',status:'failed'},{tool:'write_page_prompts',requestId:'same',status:'completed'}];
assert.equal(ui.toolEventView(attempts[0],attempts).status,'completed');
assert(ui.toolEventView(attempts[0],attempts).label.includes('已恢复'));
assert.equal(ui.toolEventView(attempts[0],[attempts[0]]).status,'failed');
const historical={tool:'write_page_prompts',requestId:'old-batch',status:'failed',error:'本轮已保留 2 页；待补页 9：第9页字段 mustPreserve 需要文字数组。'};
const laterSaved={events:[historical],blueprintVersion:2,blueprint:{pages:[{page:9}]},pageErrors:{},pages:[{page:9,blueprintVersion:2,promptHash:'saved'}]};
assert.equal(ui.toolFailureCard(laterSaved),'','saved page repaired in another batch is not an active failure');
assert(ui.toolEventView(historical,laterSaved.events,laterSaved).label.includes('历史'));
for(const changed of [
 {...laterSaved,pageErrors:{'9':'still invalid'}},
 {...laterSaved,pages:[]},
 {...laterSaved,blueprintVersion:3},
 {...laterSaved,blueprint:{pages:[{page:9}],styleStale:true}},
 {...laterSaved,events:[{...historical,error:'HTTP 503 provider unavailable'}]}
])assert(ui.toolFailureCard(changed),'active, stale, missing or provider failures must remain visible');
console.log('Robot failure diagnostics: synchronized address, persistent escaped error and resolved retry suppression passed');
