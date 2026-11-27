const fs=require('node:fs'), vm=require('node:vm'), assert=require('node:assert/strict');
const workbench=require('../static/jp25-workbench.js');
const source=fs.readFileSync(require('node:path').join(__dirname,'../static/app.js'),'utf8');
function fn(name){
  const start=source.search(new RegExp(`^function ${name}\\(`,'m'));
  assert.ok(start>=0);
  const next=source.slice(start+1).search(/^(?:async )?function \w+\(/m);
  return source.slice(start,next<0?undefined:start+1+next);
}
const context=vm.createContext({assert,normalizeAiImageReferenceRoles:r=>r,aiImageReferenceRoleKey:r=>r.role,
  AI_IMAGE_JP_GENERATION_REFERENCE_ROLES:new Set(['product','detail','usage','person'])});
vm.runInContext(fn('aiImageSuiteGenerationReferences')+fn('aiImageSuiteReferencesForPage'),context);
const refs=[{name:'grey-trousers.png',role:'product',file:{}},{name:'person.png',role:'person',file:{}},{name:'layout.png',role:'layout',file:{}}];
const c={id:'design-mode',suiteKey:'jp-landing-page-25',referenceImages:refs,jp25Workbench:{referenceMode:'textDesign'}};
assert.deepEqual(workbench.normalize(c.jp25Workbench),{referenceMode:'textDesign'});
assert.equal(context.aiImageSuiteGenerationReferences(c)[0].role,'layout');
assert.deepEqual(Array.from(context.aiImageSuiteReferencesForPage(c,1),r=>r.name),['person.png','grey-trousers.png']);
const noHuman={...c,suitePages:[{hasHuman:false}]};
assert.deepEqual(Array.from(context.aiImageSuiteReferencesForPage(noHuman,1),r=>r.name),['grey-trousers.png']);
assert.equal(context.aiImageSuiteReferencesForPage({...noHuman,referenceImages:[refs[1]]},1).length,0);
const scored={...c,suitePages:[{hasHuman:true,scene:'cafe lifestyle'}],referenceImages:[
  ...refs,{name:'campaign.png',role:'styleSet',file:{}},
  {name:'cafe.png',role:'scene',keywords:'cafe',file:{}}]};
assert.deepEqual(Array.from(context.aiImageSuiteReferencesForPage(scored,1),r=>r.name),['person.png','cafe.png']);
assert.equal(refs[0].role,'product','Reference-only mode must not mutate uploaded role choices');
const noPerson={...c,referenceImages:[refs[0],refs[2]]};
assert.equal(context.aiImageSuiteReferencesForPage(noPerson,1).length,1);
const continuous={...c,suitePages:[{page:1,hasHuman:true,jp25AuthoringVersion:'jp25-continuous-v1'}]};
assert.deepEqual(Array.from(context.aiImageSuiteReferencesForPage(continuous,1),r=>r.name),['person.png']);
continuous.suitePages[0].hasHuman=false;
assert.equal(context.aiImageSuiteReferencesForPage(continuous,1).length,0);
assert.ok(context.aiImageSuiteGenerationReferences({...c,jp25Workbench:{}}).some(r=>r.role==='product'));
const view=workbench.render({...c,suitePages:[],materials:[]});
assert.ok(view.includes('value="textDesign" selected'));
assert.ok(view.includes('商品按文字需求设计'));
console.log('JP25 text-design reference routing and settings: passed');
