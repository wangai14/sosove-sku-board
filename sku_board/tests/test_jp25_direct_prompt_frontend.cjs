const assert = require('node:assert/strict');
const w = require('../static/jp25-workbench.js');
const page = {page:4,title:'Detail',jp25SemanticStatus:'pass',modelPrompt:'Create a complete photograph.\n\nProduct consistency: current product.',
  visualEnhancement:{imagePrompt:'Create a complete photograph.',companyPromptLayers:{visualNarrative:'Photograph'}}};
const c = {id:'direct-prompts',suiteKey:'jp-landing-page-25',status:'planned',suitePlanVersion:'director-v52-suite-direction',suitePages:[page]};
assert.equal(w.promptText(c,page),page.modelPrompt);
assert.ok(w.exportPrompts(c).includes('第 4 页'));
assert.ok(w.render(c).includes('复制本页提示词'));
assert.ok(w.render(c).includes('导出已审核提示词 TXT'));
c.jp25Workbench={pages:{4:{scene:'Changed photograph'}}};
assert.equal(w.promptText(c,page),'');
assert.equal(w.exportPrompts(c),'');
page.userAdjustments={scene:'Changed photograph'};
assert.equal(w.promptText(c,page),page.modelPrompt);
page.jp25SemanticStatus='blocked';
assert.equal(w.exportPrompts(c),'');
console.log('JP25 final prompt preview/export and stale-edit boundary: passed');
