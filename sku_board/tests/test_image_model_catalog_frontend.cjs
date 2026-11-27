const fs = require('node:fs'), vm = require('node:vm'), assert = require('node:assert/strict');
const source = fs.readFileSync(require.resolve('../static/app.js'), 'utf8');
function fn(name) {
  const re = new RegExp(`^(?:async )?function ${name}\\(`, 'm');
  const start = source.search(re); assert(start >= 0, `missing ${name}`);
  const rest = source.slice(start + 1), end = rest.search(/^(?:async )?function \w+\(/m);
  return source.slice(start, end < 0 ? undefined : start + 1 + end);
}
const select = {value: 'gpt-image-2.5-sunburst', innerHTML: ''}, button = {}, note = {};
const user = {id: 'admin'};
const realm = {
  state: {auth: {user}, aiImages: {}}, Set, console,
  AI_IMAGE_SUPPORTED_MODELS: ['gpt-image-2', 'gpt-image-2.5-sunburst'],
  $: id => id === '#ai-image-model' ? select : id === '#ai-image-model-refresh' ? button : note,
  canUseAiImages: () => true, aiImageModelLabel: x => x, esc: x => String(x).replaceAll('<', '&lt;'),
  aiImageOptions: () => ({aiImage: {models: ['gpt-image-2']}}),
  aiImageActiveConversation: () => ({model: select.value}),
  aiImageDefaultModel: () => 'gpt-image-2',
  showToast() {},
};
vm.createContext(realm);
vm.runInContext(['aiImageModelOptions','renderAiImageModelCatalog','loadAiImageModels'].map(fn).join('\n'), realm);
(async () => {
  let calls = 0, resolve;
  realm.api = () => {calls++; return new Promise(r => resolve = r);};
  const first = realm.loadAiImageModels(false, true);
  assert.equal(button.disabled, true);
  await realm.loadAiImageModels(false, true); assert.equal(calls, 1);
  resolve({catalog: {status: 'partial', models: ['gpt-image-2.6'], message: 'partial', checkedAt: 'now'}});
  await first;
  assert.equal(button.disabled, false); assert.equal(select.value, 'gpt-image-2.5-sunburst');
  assert(select.innerHTML.includes('gpt-image-2.6'));
  assert(realm.aiImageModelOptions({}).includes('gpt-image-2.6'));
  realm.api = async () => {throw new Error('network error');};
  await realm.loadAiImageModels(false, true);
  assert(select.innerHTML.includes('gpt-image-2.6'), 'failed refresh preserves known models');
  assert.equal(realm.state.aiImages.modelCatalog.status, 'error');
  realm.api = () => new Promise(r => resolve = r);
  const pending = realm.loadAiImageModels(true);
  realm.state.auth.user = null;
  resolve({catalog: {status:'ok',models:['gpt-image-other-user']}}); await pending;
  assert(!realm.state.aiImages.modelCatalog.models.includes('gpt-image-other-user'));
  console.log('Upstream model dropdown: selection, deduplication, failures and stale-user responses verified.');
})().catch(error => {console.error(error); process.exitCode = 1;});
