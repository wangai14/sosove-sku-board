const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const app=fs.readFileSync(require.resolve('../static/app.js'),'utf8');
function fn(name){
 const start=app.indexOf(`function ${name}(`),asyncStart=app.indexOf(`async function ${name}(`);
 const from=asyncStart>=0?asyncStart:start;
 assert(from>=0,'missing '+name);
 const end=app.slice(from+1).search(/^function |^async function /m);
 return app.slice(from,end<0?undefined:from+1+end);
}
const healthy={id:'good',status:'ok',accountPoolTotal:10,accountPoolReady:3,models:['gpt-image-2.5-sunburst']};
const bad={id:'gateway',status:'error',httpStatus:530,accountPoolTotal:0,accountPoolReady:0,models:[]};
let response={health:{status:'error',message:'Gateway HTTP 530',nodes:[bad],nodeCount:1,configuredNodeCount:2,checkedNodeId:'gateway'}};
const realm={state:{auth:{user:{role:'admin'}},aiImages:{health:{status:'warning',nodes:[healthy,bad],configuredNodeCount:2,dispatchMode:'multi_node_account_pool'}}},
 canUseAiImages:()=>true,renderAiImageHealth(){},adLaunchOptions:()=>({aiImage:{nodes:[healthy,bad]}}),api:async()=>response,showToast(){},console,Map,Set,Date,Number};
vm.createContext(realm);
if(app.includes('function summarizeAiImageNodes('))vm.runInContext(fn('summarizeAiImageNodes'),realm);
vm.runInContext(fn('loadAiImageHealth'),realm);
(async()=>{
 await realm.loadAiImageHealth(true,'gateway');
 const current=realm.state.aiImages.health;
 assert.equal(current.status,'warning','a failed SINGLE probe must not overwrite the healthy POOL status');
 assert.equal(current.healthyNodeCount,1);
 assert.equal(current.nodes.length,2);
 assert.equal(current.accountPoolReady,3);
 assert(current.models.includes('gpt-image-2.5-sunburst'),'retain catalogs from other nodes');
 assert(!current.message.includes('Gateway HTTP 530'),'pool banner is not the last individual error');
 assert.equal(current.nodes.find(n=>n.id==='gateway').httpStatus,530,'failed node detail is retained');
 realm.state.aiImages.health={status:'warning',nodes:[{...healthy,status:'error',accountPoolReady:0},bad]};
 await realm.loadAiImageHealth(true,'gateway');
 assert.equal(realm.state.aiImages.health.status,'error','all confirmed failed nodes remain visibly unavailable');
 response={health:{status:'warning',message:'Connected 2/3',nodes:[healthy,bad,{id:'empty',status:'ok',accountPoolTotal:15,accountPoolReady:0}]}};
 await realm.loadAiImageHealth(true);
 assert.equal(realm.state.aiImages.health.healthyNodeCount,1,'HTTP 200 with empty quota is not a schedulable node');
 assert(realm.state.aiImages.health.message.includes('1/3'));
 realm.state.aiImages.health={nodes:[bad,{id:'empty',status:'ok',accountPoolTotal:15,accountPoolReady:0}]};
 realm.syncAiImageSavedPlan=async()=>{};
 vm.runInContext(fn('generateAiImageSuitePages'),realm);
 await assert.rejects(realm.generateAiImageSuitePages({conversation:{},targetPages:[1,2,3]}),/IMAGE_NODES_UNAVAILABLE/,
   'shared known pool outage must stop the whole suite before page jobs are created');
 console.log('Single-node health merge preserves truthful pool status, models and failed-node details.');
})().catch(e=>{console.error(e);process.exitCode=1;});
