const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const path=require('node:path');
const S=require('../static/robot-studio.js');
const p={sessionId:'VR-fixture',market:'JP',references:[{index:1}],assets:[],diagnoses:[],research:[],edits:[],acceptedEdits:{}};
assert.deepEqual(S.source('r:2'),{kind:'reference',index:2});assert.throws(()=>S.source('a:../x'));
assert.match(S.render(p,'inspector'),/studio-overlay/);assert.match(S.render(p,'inspector'),/画笔圈选/);
assert.match(S.render(p,'market'),/公开市场/);
const hostile=structuredClone(p);hostile.research=[{query:'<img src=x>',summary:'<script>x</script>',retrieved:1,sources:[],findings:[]}];
assert.doesNotMatch(S.render(hostile,'market'),/<script>/);
const operations=[];const fakeContext={clearRect(){},drawImage(){},fillRect(...a){operations.push(['fillRect',...a]);},strokeRect(){},fillText(){},beginPath(){},moveTo(){},lineTo(){},stroke(){operations.push(['stroke']);},getImageData(){return {data:new Uint8ClampedArray(4)};},putImageData(){}};
function canvas(){return {width:64,height:48,getContext:()=>fakeContext,toDataURL:()=> 'data:image/png;base64,FIXTURE',getBoundingClientRect:()=>({left:0,top:0,width:64,height:48}),setPointerCapture(){}};}
const overlay=canvas(),img={naturalWidth:64,naturalHeight:48,complete:true};
const doc={querySelector:s=>s==='#studio-source-image'?img:s==='#studio-overlay'?overlay:null,createElement:()=>canvas()};
const sandbox={document:doc,Image:class{set src(v){this.onload();}},crypto:{randomUUID:()=> 'request'},FormData,console,module:{exports:{}}};
vm.createContext(sandbox);vm.runInContext(fs.readFileSync(path.join(__dirname,'../static/robot-studio.js'),'utf8'),sandbox);
const ui=sandbox.module.exports;let current=structuredClone(p),submitted=0,prepared=null;
const ctx={get project(){return current;},busy:false,notice(){},refresh(){},merge:p=>current=p,results(){},sync:async()=>{},hasPendingJobs:()=>false,
  tool:async(action,extra)=>{operations.push([action,extra]);},
  api:async(url,payload)=>{
    if(url.endsWith('edit-prepare')){prepared=payload;current.edits=[{id:'edit1',specHash:'hash1',source:payload.source}];return {project:current};}
    if(url.endsWith('edit-accept')){current.acceptedEdits.edit1='hash1';return {project:current};}
    if(url.endsWith('edit-render')){submitted++;return {ok:true,jobId:'job'};}
    throw Error('unexpected '+url);
  }};
const button=(name,edit='')=>({dataset:{studioAction:name,edit}});
(async()=>{
  ui.render(current,'inspector');ui.mount(ctx);ui.field('mode','rect');ui.field('instruction','只改变选区');
  overlay.onpointerdown({clientX:16,clientY:12,pointerId:1,preventDefault(){}});
  overlay.onpointerup({clientX:32,clientY:24});
  assert.ok(operations.some(o=>o[0]==='fillRect'&&o[1]===16&&o[2]===12&&o[3]===16&&o[4]===12));
  await ui.action(button('prepare'),ctx);assert.equal(prepared.instruction,'只改变选区');assert.equal(submitted,0);
  await assert.rejects(()=>ui.action(button('render-edit','edit1'),ctx));assert.equal(submitted,0);
  await ui.action(button('accept-edit','edit1'),ctx);await ui.action(button('render-edit','edit1'),ctx);assert.equal(submitted,1);
  await ui.action(button('diagnose'),ctx);assert.ok(operations.some(o=>o[0]==='diagnose_image'));
  ui.field('query','Japan fashion');await ui.action(button('research'),ctx);assert.ok(operations.some(o=>o[0]==='research_market'));
  console.log('studio UI: diagnosis, mask rectangle, explicit preparation/adoption/render and cited-search actions passed');
})().catch(e=>{console.error(e);process.exitCode=1;});
