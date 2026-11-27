const assert=require('node:assert/strict'),fs=require('node:fs');
const ui=require('../static/robot-creative-planner.js');
const p={sessionId:'VR-'+('b'.repeat(24)),revision:8,analysis:{summary:'真实商品分析'},
  creativePlanningVersion:'buyer-led-creative-v1',blueprint:{pages:[{page:1}]},
  creativePlanningReview:{warnings:[{pages:[1,3],reason:'重复浅灰<script>'}]}};
const html=ui.render(p);
for(const value of ['先选买家问题','另存自适应创意草案','旧方案','不提交生图','&lt;script&gt;'])assert(html.includes(value),value);
assert(!html.includes('<script>'));assert(!html.includes('已完成自适应策划'));
assert(ui.render({}).includes('后端待加载'));
const ready=ui.render({...p,blueprint:{creativePlanningVersion:p.creativePlanningVersion,pages:[{}]}});
assert(ready.includes('当前方案采用自主创意编排'));
const matrix=ui.render({...p,creativePlanningReview:{warnings:[],pageMatrix:[
  {page:1,title:'腰线<script>',scene:'室外步道',lighting:'侧光',crop:'全身',action:'迈步',
   layoutFamily:'single_scene',textZone:'右上',moduleCount:0,iconCount:0,platformException:false},
  {page:2,title:'纯白单品',platformException:true,moduleCount:0,iconCount:0}]}});
for(const value of ['逐页画面差异表','腰线&lt;script&gt;','室外步道','迈步','右上','模块 0','图标 0','平台纯白例外'])assert(matrix.includes(value),value);
assert(!matrix.includes('腰线<script>'));assert(!matrix.includes('onclick='));
const js=fs.readFileSync(require.resolve('../static/visual-director.js'),'utf8');
assert(js.includes('RobotCreativePlanner.render(project)'));
const action=js.match(/action==='creative-draft'([\s\S]*?)else if/)[1];
assert(action.includes('RobotCreativePlanner.fork'));assert(!action.includes('turn('));assert(!action.includes('render('));assert(!action.includes('accept'));
const page=fs.readFileSync(require.resolve('../static/visual-director.html'),'utf8');
assert(page.indexOf('/static/robot-creative-planner.js')<page.indexOf('/static/visual-director.js'));
(async()=>{
  const storage=new Map(),calls=[];let fail=true;
  const ctx={get:k=>storage.get(k),set:(k,v)=>v===null?storage.delete(k):storage.set(k,v),uuid:()=> 'same-request',
    api:async(path,body)=>{calls.push({path,body});if(fail)throw new Error('network');return {ok:true,project:{sessionId:'VR-'+('c'.repeat(24)),creativeDraftOf:p.sessionId}};}};
  await assert.rejects(ui.fork(p,ctx));fail=false;
  const child=await ui.fork(p,ctx);
  assert.equal(child.creativeDraftOf,p.sessionId);assert.equal(calls[0].body.requestId,calls[1].body.requestId);
  assert.equal(calls[1].path,'/api/sku-board/design-robot/creative-draft');assert.equal(storage.size,0);
  assert(calls.every(c=>!/(render|accept|turn)$/.test(c.path)));
  console.log('Buyer-led creative UI: honest old/new mode, safe separate draft, escaping, no model/image calls and idempotent retries passed');
})().catch(e=>{console.error(e);process.exit(1)});
