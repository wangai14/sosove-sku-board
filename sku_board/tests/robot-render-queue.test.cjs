const test=require('node:test'),assert=require('node:assert/strict');
const Q=require('../static/robot-render-queue.js');
const project={sessionId:'VR-fixture',totalCount:3,renderQueueVersion:'v1',pages:[{page:1},{page:2},{page:3}],renderQueues:[]};
function fixture(confirm=true){
  const calls=[],memory=new Map();let lost=false;
  const c=Q.create({api:async(path,payload)=>{calls.push({path,payload});if(path.endsWith('queue-preview'))return {preview:{fingerprint:'a'.repeat(64),submitCount:2,completed:1,reusedCount:1,pages:[{page:1,status:'complete'},{page:2,status:'queued'},{page:3,status:'queued'}],model:'model',quality:'high',size:'1500x2000'}};if(lost){lost=false;throw new Error('network lost');}return {queue:{id:'q1',status:'running'}};},
    confirm:async p=>typeof confirm==='function'?confirm(p):confirm,
    get:k=>memory.get(k),set:(k,v)=>v===null?memory.delete(k):memory.set(k,v),uuid:()=> 'stable-request'});
  return {c,calls,memory,lose:()=>lost=true};
}
test('whole-set previews all page numbers; cancelling never submits',async()=>{
  const f=fixture(false);assert.equal(await f.c.begin(project,null),null);
  assert.equal(f.calls.length,1);assert.deepEqual(f.calls[0].payload.pageNumbers,[1,2,3]);
});
test('single or selected pages use one explicit confirm and frozen budget',async()=>{
  const f=fixture(p=>{assert.equal(p.completed,1);return true;});
  await f.c.begin(project,[2,3]);assert.deepEqual(f.calls[1].payload.pageNumbers,[2,3]);
  assert.equal(f.calls[1].payload.maxSubmissions,2);assert.equal(f.calls[1].payload.requestId,'stable-request');
  assert.equal(f.memory.size,0);
});
test('unknown HTTP outcome retains confirmed token and recovery reuses it without new preview',async()=>{
  const f=fixture();f.lose();await assert.rejects(f.c.begin(project,[2]),/network lost/);
  assert.equal(f.memory.size,1);const first=f.calls[1].payload;
  await f.c.recover(project);assert.deepEqual(f.calls[2].payload,first);
  assert.equal(f.calls.filter(r=>r.path.endsWith('queue-preview')).length,1);
});
test('explicit redo stays single and has distinct mode',async()=>{
  const f=fixture();await f.c.begin(project,[1],'redo');assert.equal(f.calls[0].payload.mode,'redo');
  await assert.rejects(f.c.begin(project,[1,2],'redo'));
});
test('missing prompts are not silently omitted from full-set selection',async()=>{
  const f=fixture(false);await f.c.begin({...project,pages:[{page:1}]},null);
  assert.deepEqual(f.calls[0].payload.pageNumbers,[1,2,3]);
});
test('queue controls are readably escaped and distinguish stop/resume/retry',()=>{
  const html=Q.panel({...project,renderQueues:[{id:'q1',status:'paused',error:'<img src=x>',completed:1,running:0,failed:1,pages:[{page:1,status:'complete'},{page:2,status:'error'},{page:3,status:'queued'}]}]},new Set([2]));
  assert.ok(html.includes('生成整套缺失图片'));assert.ok(html.includes('生成选中页'));
  assert.ok(html.includes('data-queue-action="resume"'));assert.ok(!html.includes('<img src=x>'));assert.ok(html.includes('&lt;img'));
});
test('active queue triggers polling; completed queue does not',()=>{
  assert.equal(Q.active({...project,renderQueues:[{status:'running'}]}),true);
  assert.equal(Q.active({...project,renderQueues:[{status:'complete'}]}),false);
});
test('stop/resume post only the owned queue locator; no direct image endpoint',async()=>{
  const f=fixture();await f.c.control(project,'q1','stop');await f.c.control(project,'q1','resume');
  assert.deepEqual(f.calls.map(c=>c.path.split('/').pop()),['queue-stop','queue-resume']);
  assert.deepEqual(f.calls[0].payload,{sessionId:project.sessionId,queueId:'q1'});
});
test('explicit ambiguous redo binds old job id to preview and confirmed request',async()=>{
  const f=fixture();await f.c.begin(project,[2],'redo',{retryUncertainJobId:'OLD-2'});
  assert.equal(f.calls[0].payload.retryUncertainJobId,'OLD-2');assert.equal(f.calls[1].payload.retryUncertainJobId,'OLD-2');
});
test('new completed run takes precedence over an older paused run',()=>{
  const html=Q.panel({...project,renderQueues:[{id:'old',createdAt:1,status:'paused',error:'OLD_ERROR',pages:[{page:1,status:'needs_attention'}]},{id:'new',createdAt:2,status:'complete',completed:3,pages:[{page:1,status:'complete'},{page:2,status:'complete'},{page:3,status:'complete'}]}]});
  assert.ok(html.includes('已完成 · 3/3'));assert.ok(!html.includes('OLD_ERROR'));
});
test('node recovery wait remains visible and polls without authorizing new jobs',()=>{
  assert.equal(Q.active({...project,renderQueues:[{status:'waiting_service'}]}),true);
  const html=Q.panel({...project,renderQueues:[{id:'wait',status:'waiting_service',pages:[{page:1,status:'queued'}]}]});
  assert.ok(html.includes('等待节点恢复'));assert.ok(html.includes('data-queue-action="stop"'));
});
test('historical uncertain failure is superseded only after its explicit replacement succeeds',()=>{
  const UI=require('../static/visual-director.js');
  const old={jobId:'old',page:7,specHash:'v1'},replacement={jobId:'new',page:7,specHash:'v1',replacesUncertainJobId:'old'};
  assert.equal(UI.renderSuperseded(old,{jobs:[old,replacement]},{new:{status:'running'}}),false);
  assert.equal(UI.renderSuperseded(old,{jobs:[old,replacement]},{new:{status:'success'}}),true);
  assert.equal(UI.renderSuperseded(old,{jobs:[old,{...replacement,specHash:'different'}]},{new:{status:'success'}}),false);
});
test('chosen image model goes into preview and the confirmed start request',async()=>{
  const f=fixture();await f.c.begin(project,[2],'missing',{model:'gpt-image-2.6-sunburst'});
  assert.equal(f.calls[0].payload.model,'gpt-image-2.6-sunburst');assert.equal(f.calls[1].payload.model,'gpt-image-2.6-sunburst');
  const g=fixture();await g.c.begin(project,[2]);assert.equal('model' in g.calls[0].payload,false);
});
test('model picker lists catalog models, keeps panel default first and escapes names',()=>{
  const html=Q.panel(project,new Set(),false,{models:['gpt-image-2.6','<x>'],model:'gpt-image-2.6'});
  assert.ok(html.includes('data-render-model'));assert.ok(html.includes('<option value="">面板默认'));
  assert.ok(html.includes('<option value="gpt-image-2.6" selected>'));assert.ok(!html.includes('<x>'));
  const running=Q.panel({...project,renderQueues:[{id:'q',status:'running',pages:[]}]},new Set(),false,{models:['a']});
  assert.ok(/data-render-model disabled/.test(running));
  assert.ok(Q.panel(project).includes('data-render-model'),'works without options');
});
test('auto-review toggle defaults on and can be shown off',()=>{
  assert.ok(/data-auto-review checked/.test(Q.panel(project)));
  assert.ok(!/data-auto-review checked/.test(Q.panel(project,new Set(),false,{autoReview:false})));
});
