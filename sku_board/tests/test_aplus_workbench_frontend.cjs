const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const w=require('../static/aplus-workbench.js');
const cfg=w.normalize({pages:{'2':{enabled:false},'3':{kind:'material'},'4':{enabled:false},'5':{enabled:false},'7':{enabled:false},'8':{enabled:false},'9':{enabled:false}}});
const c={id:'aplus',suiteKey:'amazon-jp-aplus-9',aplusWorkbench:cfg,director:{aplusPlanKey:'plan-a'},referenceImages:[{role:'person',file:{}}]};
assert.match(w.preflight(c).problem,/商品原图/);
c.aplusWorkbench.referenceMode='textDesign';assert.equal(w.preflight(c).problem,'');
assert.deepEqual(w.enabled(c),[1,3,6]);assert.deepEqual(w.samples(c),[1,6,3]);
c.suitePages=[{page:1,role:'产品横幅',aplus:{enabled:true,prompt:'Create a real product photograph.',copy:{headline:'選ぶ',subtitle:'毎日に',labels:['白']},references:[]}}];
c.aplusPlannedSettings=w.settingsKey(c);assert.equal(w.ready(c,c.suitePages[0]),true);
assert.ok(w.exportPrompts(c).includes('毎日に'));
assert.ok(w.render(c).includes('实际印在图上的文字'));
c.materials=[{suitePage:1,aplusPlanKey:'plan-a'},{suitePage:3,aplusPlanKey:'old'}];
assert.deepEqual(w.remaining(c),[3,6]);
c.aplusWorkbench.pages['1'].scene='A new kitchen scene';assert.equal(w.ready(c,c.suitePages[0]),false);
assert.equal(w.exportPrompts(c),'');assert.deepEqual(w.remaining(c),[1,3,6]);
c.aplusWorkbench.styleNotes='<img src=x onerror=bad()>';assert.ok(!w.render(c).includes('<img src=x'));
const saved=JSON.parse(JSON.stringify(c));assert.equal(w.settingsKey(saved),w.settingsKey(c));
const app=fs.readFileSync(require.resolve('../static/app.js'),'utf8');
for(const name of ['aiImageSuiteUsesGeneratedStyleAnchor','validateAiImageModeInputs']){
 const start=app.indexOf('function '+name+'('),end=app.indexOf('\nfunction ',start+1);
 const ctx={AplusWorkbench:w,aiImageSuiteConfig:()=>({label:'A+模块'}),aiImageReferenceRoleKey:r=>r.role};
 vm.createContext(ctx);vm.runInContext(app.slice(start,end),ctx);
 if(name==='aiImageSuiteUsesGeneratedStyleAnchor')assert.equal(ctx[name](c),false);
 else{c.mode='edit';ctx[name](c);c.aplusWorkbench.referenceMode='productCopy';assert.throws(()=>ctx[name](c),/商品原图/);}
}
console.log('A+ mode, selectable modules, samples, stale plans, export, escaping and source validation passed');
