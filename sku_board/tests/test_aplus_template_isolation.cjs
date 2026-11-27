const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const app=fs.readFileSync(require.resolve('../static/app.js'),'utf8');
const workbench=require('../static/aplus-workbench.js');
const old={id:'trial',title:'腰线结构试样',templateKey:'main',suiteKey:'',verbatimPrompt:true,
 userIntent:'Create a 1500x2000 waist crop. Print only this Japanese headline.',prompt:'OLD_RENDER_PROMPT',
 sourcePromptTask:'original',sourcePromptPage:13,referenceImages:[{role:'person',file:{name:'person.jpg'}}],
 materials:[{id:'KEEP-IMAGE'}]};
const before=JSON.parse(JSON.stringify(old));let active=old,created=[];
const template={key:'amazonAplus',suiteKey:'amazon-jp-aplus-9',count:9,size:'970x600',mode:'edit'};
const el={value:'',focus(){},setSelectionRange(){}};
const parent={id:'original',suitePages:[{page:13,renderProductConstruction:'White V-neck jumpsuit.',sourcePointVerbatim:'Five source benefits.'}]};
const ctx={AplusWorkbench:workbench,
 aiImageTemplateOptions:()=>[template],AI_IMAGE_PROMPT_TEMPLATES:[template],ensureAiImageConversation:()=>active,
 aiImageSkillConfig:()=>({}),aiImageProductBySku:()=>null,$:()=>el,
 state:{aiImages:{conversations:[old,parent]}},AI_IMAGE_COMPANY_EFFECT_SUITE_KEYS:new Set(['amazon-jp-aplus-9']),
 createAiImageConversation:seed=>{active={id:'new',...seed};created.push(active);return active},
 aiImagePromptIsStructured:()=>false,aiImageCodCountryActive:()=>false,
 aiImageTemplatePrompt:(_key,_p,_refs,o)=>'COMPILED '+o.userIntent,aiImageConversationTitle:c=>c.title,
 syncAiImageStateFromConversation(){},renderAiImageSidebar(){},renderAiImageForm(){},renderAiImageResults(){}};
vm.createContext(ctx);const start=app.indexOf('function applyAiImageTemplate(');
vm.runInContext(app.slice(start,app.indexOf('\nfunction startAiImageQuickWorkflow',start)),ctx);
ctx.applyAiImageTemplate('amazonAplus');
assert.equal(created.length,1,'Switching a completed direct trial to A+ must fork a new task');
assert.deepEqual(old,before,'The old trial, wording and image must remain unchanged');
assert.ok(!active.userIntent.includes('1500x2000'));
assert.ok(!active.verbatimPrompt);
assert.match(active.userIntent,/売りポイント1\. Five source benefits\./,'Preserve a parseable selling-point boundary across template changes');
console.log('A+ template fork preserves the original trial and removes its execution instructions');
