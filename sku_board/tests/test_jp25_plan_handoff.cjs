const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const source=fs.readFileSync(require('node:path').join(__dirname,'../static/app.js'),'utf8');
function fn(name){const start=source.search(new RegExp(`^(?:async )?function ${name}\\(`,'m'));assert.ok(start>=0,name);const next=source.slice(start+1).search(/^(?:async )?function \w+\(/m);return source.slice(start,next<0?undefined:start+1+next);}
const ctx=vm.createContext({console,JSON,assert,JP25Workbench:{globals:c=>c.jp25Workbench||{}},
 aiImageActiveConversation:()=>({}),aiImageDefaultModel:()=> 'gpt-image-2',aiImageSavedPlanError:()=>false,
 aiImageProviderLabel:()=> 'ChatGPT2API',aiImageModelProvider:()=> 'chatgpt2api',aiImageTemplateConfig:()=>({}),
 state:{aiImages:{director:{model:'fixture'}}},aiImageSuiteCount:()=>25,aiImageDirectorMode:()=> 'company',
 aiImageReferenceRoleKey:r=>r.role||'auto',aiImagePromptIsStructured:p=>p.startsWith('[Auto]'),
 aiImageProductBySku:()=>({}),aiImageTemplatePrompt:(key,product,refs,opts)=>'[Auto] '+opts.userIntent+' '+opts.referenceRoles.map(r=>r.role).join(',')});
vm.runInContext((source.includes('function aiImageSuitePlanningInputs(')?[fn('aiImageSuitePlanningInputs')]:[])
 .concat(fn('aiImageSuitePlanSignature'),fn('aiImageErrorDiagnosis')).join('\n'),ctx);
vm.runInContext(`
assert.equal(aiImageErrorDiagnosis('The image generation tool encountered an error. Please try again.').title,'上游生图工具执行失败');
const c={suiteKey:'jp-landing-page-25',size:'1500x2000',userIntent:'White jumpsuit',
 jp25Workbench:{referenceMode:'textDesign'},referenceImages:[{name:'one.jpg',role:'auto',roleSource:'auto',size:10}]};
const before=aiImageSuitePlanSignature(c,'[Auto] White jumpsuit auto',c.userIntent);
// The director resolves an automatic reference, and the UI recompiles its reference instructions.
c.referenceImages[0].role='person';c.referenceImages[0].roleSource='ai-director';
c.prompt='[Auto] White jumpsuit person';
assert.equal(aiImageSuitePlanSignature(c,c.prompt,c.userIntent),before,'AI classification must not invalidate the plan it just produced');
const request=aiImageSuitePlanningInputs(c,c.prompt,c.userIntent);
assert.equal(request.prompt,'[Auto] White jumpsuit auto');
assert.equal(request.references[0].role,'auto');
assert.equal(c.referenceImages[0].role,'person','Keep actual render routing intact');
c.referenceImages[0].roleSource='manual';
assert.notEqual(aiImageSuitePlanSignature(c,c.prompt,c.userIntent),before,'Explicit manual purpose changes must invalidate the plan');
c.suiteKey='cod-country-detail-12';
assert.equal(aiImageSuitePlanningInputs(c,c.prompt,c.userIntent).prompt,c.prompt);
`,ctx);
console.log('JP25 automatic reference classification keeps planning identity stable; manual changes still invalidate.');
