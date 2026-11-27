// Real task creation and persisted restoration: retain purpose, never another task's edits.
const fs = require('node:fs'), vm = require('node:vm'), path = require('node:path'), assert = require('node:assert/strict');
const JP25Workbench = require('../static/jp25-workbench.js');
const source = fs.readFileSync(path.join(__dirname, '../static/app.js'), 'utf8');
function fn(name) {
  const start = source.search(new RegExp(`^function ${name}\\(`, 'm'));
  assert.ok(start >= 0, name);
  const next = source.slice(start + 1).search(/^(?:async )?function \w+\(/m);
  return source.slice(start, next < 0 ? undefined : start + 1 + next);
}
const storage = new Map();
const state = {aiImages:{conversations:[], jp25ReferenceMode:'textDesign'}};
const context = vm.createContext({console, JP25Workbench, state, structuredClone,
  localStorage:{setItem:(k,v)=>storage.set(k,v),getItem:k=>storage.get(k)},
  aiImageOptions:()=>({}),aiImageSkillConfig:()=>({}),aiImageDefaultModel:()=>'fixture',
  aiImageActiveConversation:()=>state.aiImages.conversations.find(c=>c.id===state.aiImages.activeId),
  syncAiImageStateFromConversation:()=>{}, aiImagePersistedConversation:c=>structuredClone(c),
  aiImagePersistedMaterial:m=>m, AI_IMAGE_MODEL_DEFAULTS_VERSION:'fixture',
  AI_IMAGE_STATE_MAX_CONVERSATIONS:50, AI_IMAGE_STATE_STORAGE_KEY:'fixture', AI_IMAGE_STATE_STORAGE_VERSION:1,
  AI_IMAGE_GENERATION_PROFILES:[{key:'standard'}]});
vm.runInContext(['createAiImageConversation','persistAiImageState','restoreAiImageState'].map(fn).join('\n'),context);
const first = context.createAiImageConversation({suiteKey:'jp-landing-page-25'});
assert.equal(first.jp25Workbench.referenceMode,'textDesign');
first.jp25Workbench.productNotes = 'Only this task';
first.jp25Workbench.pages = {12:{headline:'Only this page'}};
context.persistAiImageState();
state.aiImages = {conversations:[]};
assert.equal(context.restoreAiImageState(),true);
const second = context.createAiImageConversation({suiteKey:'jp-landing-page-25'});
assert.equal(second.jp25Workbench.referenceMode,'textDesign');
assert.equal(second.jp25Workbench.productNotes,undefined);
assert.equal(second.jp25Workbench.pages,undefined);
const actualProduct = context.createAiImageConversation({suiteKey:'jp-landing-page-25',jp25Workbench:{referenceMode:'productCopy'}});
assert.equal(actualProduct.jp25Workbench.referenceMode,undefined,'Explicit product-copy choice overrides the remembered purpose');
assert.ok(JP25Workbench.render({...second,suitePages:[],materials:[]}).includes('新任务只记住参考用途'));
console.log('JP25 new-task purpose and restore: passed');
