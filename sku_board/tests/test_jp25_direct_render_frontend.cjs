const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const w = require('../static/jp25-workbench.js');
const app = fs.readFileSync(require.resolve('../static/app.js'),'utf8');
const page={page:7,jp25SemanticStatus:'pass',modelPrompt:'Create a Japanese e-commerce comparison image. Keep the exact product.',
  visualEnhancement:{imagePrompt:'Create a Japanese e-commerce comparison image.'}};
const source={id:'source',suiteKey:'jp-landing-page-25',suitePages:[page],model:'codex-gpt-image-2',size:'1500x2000',quality:'high'};
const refs=[{name:'person.jpg',role:'person',file:{fixture:true}}];
const seed=w.trialSeed(source,page,refs);
assert.ok(seed.prompt.startsWith(page.modelPrompt+'\n\n[REFERENCE MAP]'));
assert.equal(seed.sourcePromptText,page.modelPrompt);
assert.equal(seed.userIntent,seed.prompt,'Display titles must never become product-analysis input');
assert.equal(seed.compiledIntent,seed.prompt);
assert.equal(seed.verbatimPrompt,true);
assert.equal(seed.count,1);
assert.equal(seed.suiteKey,'');
assert.deepEqual(seed.referenceImages,refs);
assert.equal(seed.sourcePromptPage,7);
assert.equal(seed.sourcePromptTask,'source');
assert.ok(!seed.userIntent.includes('提示词生图测试'));
source.jp25Workbench={pages:{7:{scene:'Changed scene'}}};
assert.throws(()=>w.trialSeed(source,page,refs),/审核|策划|修改/);
assert.ok(app.includes('!verbatimPrompt && ('),'Verbatim trials must skip template compilation');
assert.ok(app.includes('verbatimPrompt ? "" : aiImageSuiteKeyFromIntent'),'A single-page prompt cannot auto-start a suite');
assert.ok(app.includes('formData.append("useDirector", !verbatimPrompt &&'), 'Approved edits must skip a second director rewrite');
assert.ok(app.includes('useDirector: Boolean(!verbatimPrompt &&'), 'Approved text-only prompts must skip a second director rewrite');
const start=app.indexOf('function aiImageSuiteReferencesForPage(');
const end=app.indexOf('\nfunction ',start+1);
const context={aiImageSuiteGenerationReferences:c=>c.referenceImages,aiImageReferenceRoleKey:r=>r.role};
vm.createContext(context);vm.runInContext(app.slice(start,end),context);
const sparse={suiteKey:'jp-landing-page-25',jp25Workbench:{referenceMode:'textDesign'},suitePages:[{page:7,hasHuman:false}],referenceImages:refs};
assert.equal(context.aiImageSuiteReferencesForPage(sparse,7).length,0,'Product-only sparse pages must not inherit a person');
console.log('JP25 single-image trial preserves actual prompt, references and source intent: passed');

(async () => {
  source.jp25Workbench = {};
  let created, submissions = 0;
  const handlerContext = {
    JP25Workbench: w, ensureAiImageConversation: () => source,
    aiImageGenerationAbortController: null,
    $: () => ({querySelectorAll: () => []}),
    aiImageSuiteReferencesForPage: () => refs,
    createAiImageConversation: seed => { created = seed; },
    persistAiImageState: () => {}, renderAiImageForm: () => {},
    renderAiImageSidebar: () => {}, renderAiImageResults: () => {},
    generateAiImage: async () => { submissions++; },
  };
  vm.createContext(handlerContext);
  const handlerStart = app.indexOf('async function handleJp25Action(');
  vm.runInContext(app.slice(handlerStart, app.indexOf('\nasync function generateAiImage(', handlerStart)), handlerContext);
  await handlerContext.handleJp25Action('test-prompt', 7);
  assert.equal(submissions, 1);
  assert.equal(created.prompt, seed.prompt);
  assert.equal(created.suiteKey, '');

  const cancelled = {activeOperationId:'old',cancelRequested:true,remoteSummary:{cancelled:true}};
  const transport = {
    aiImageGenerationAbortController:{}, aiImageActiveConversation:() => cancelled,
    crypto:require('node:crypto').webcrypto, FormData, $:() => null,
    persistAiImageState:() => {}, fetch:async () => ({text:async () => '{"ok":true}'}),
  };
  vm.createContext(transport);
  const apiStart = app.indexOf('async function api(');
  vm.runInContext(app.slice(apiStart, app.indexOf('\nasync function patchItem(', apiStart)), transport);
  await transport.api('/api/sku-board/ad-launch-ai-image', {method:'POST',body:'{}'});
  assert.equal(cancelled.cancelRequested, false, 'A new operation must clear an old cancellation');
  assert.equal(cancelled.remoteSummary.cancelled, false);
  cancelled.cancelRequested = true;
  cancelled.remoteSummary.cancelled = true;
  await transport.api('/api/sku-board/ad-launch-ai-image', {method:'POST',body:'{}'});
  assert.equal(cancelled.cancelRequested, true, 'The same operation must preserve its current cancellation');
  assert.equal(cancelled.remoteSummary.cancelled, true);
  console.log('JP25 test-button submission and operation-scoped cancellation: passed');
})().catch(error => { console.error(error); process.exitCode = 1; });
