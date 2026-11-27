const assert = require('node:assert/strict');
const workbench = require('../static/jp25-workbench.js');
const conversation = {id:'general-bag', suiteKey:'jp-landing-page-25', materials:[],
  suitePlanVersion:'director-v52-suite-direction',
  suitePages:[{page:12,role:'商品痛点1',productIdentityContract:'Black bag with a top zipper <script>bad</script>',
    headline:'鍵が見つからない朝に'}],
  director:{creativePassStats:{semanticReviewVersion:'jp25-source-semantic-v4-coherence',semanticReviewedPages:24,
    semanticBlockedPages:[12], semanticFailures:{12:['没有展示找不到钥匙的困难 <img src=x>']},
    productUnknowns:['Dimensions unspecified <script>bad</script>']}}};
const output = workbench.render(conversation);
assert.ok(output.includes('卖点与画面检查：24/25 页通过'));
assert.ok(output.includes('未通过页：12'));
assert.ok(output.includes('当前商品的全套特征'));
assert.ok(output.includes('未确认的商品特征'));
assert.ok(output.includes('没有展示找不到钥匙的困难 &lt;img src=x&gt;'));
assert.ok(!output.includes('<script>bad</script>'));
assert.ok(!output.includes('当前仍是旧版方案'));
const oldPlan = structuredClone(conversation);
oldPlan.suitePlanVersion = 'director-v46-direct-prompts';
assert.ok(workbench.render(oldPlan).includes('当前仍是旧版方案'));
assert.equal(oldPlan.suitePages.length, 1);
const legacy = structuredClone(conversation);
legacy.director.creativePassStats.semanticReviewVersion='jp25-source-semantic-v3-print-evidence';
const legacyOutput=workbench.render(legacy);
assert.ok(legacyOutput.includes('旧版检查结果待更新'));
assert.ok(!legacyOutput.includes('24/25 页通过'));
const next = workbench.newTaskSettings(undefined,'textDesign');
assert.deepEqual(next,{referenceMode:'textDesign'});
console.log('JP25 semantic review UI: passed');
