const assert=require('node:assert/strict');
const ui=require('../static/visual-director.js');
assert.equal(typeof ui.qualityReviewBlock,'function');
const current={page:1,specHash:'spec',promptHash:'prompt'};
const report={page:1,status:'reviewed',specHash:'spec',promptHash:'prompt',materialId:'AI-owned',
  qualityReport:{overall:'evidence_pending',humanVerificationRequired:true,
    groups:[{id:'product',label:'商品还原',status:'evidence_pending'},{id:'human',label:'人物细节',status:'not_assessed'},
      {id:'copy_layout',label:'文案与排版',status:'no_issue_observed'}],
    checks:[{id:'construction',group:'product',label:'腰头结构',status:'needs_evidence',observation:'<script>缺少正面原图</script>',evidenceImages:[1,2],issueNumbers:[]}],
    expectedCopy:['自然な一着','<img src=x onerror=alert(1)>'],observedText:['自然な一着'],
    evidence:[{originalSourceIndex:4,role:'detail'}],omittedProductSources:[],unrepresentedVariantIds:[]}};
const html=ui.qualityReviewBlock(report,current);
assert.match(html,/商品还原/);assert.match(html,/人物细节/);assert.match(html,/文案与排版/);
assert.match(html,/证据待补/);assert.match(html,/尚未完整检查/);assert.match(html,/原图依据不足/);
assert.match(html,/人工/);assert.match(html,/当前提示词/);assert.match(html,/AI-owned/);
assert.match(html,/自然な一着/);assert.match(html,/原图4/);
assert.doesNotMatch(html,/<script>|<img /);assert.match(html,/&lt;script&gt;/);
assert.doesNotMatch(html,/验收通过|100分|自动修复/);
assert.match(ui.qualityReviewBlock(report,{...current,specHash:'new'}),/历史提示词版本/);
assert.match(ui.qualityReviewBlock({status:'reviewed'},current),/历史检查未记录分项/);
assert.equal(ui.qualityReviewBlock({status:'error'},current),'');
const project={pages:[current],renderReviews:[{...report,summary:'建议核对',issues:[]}]};
assert.match(ui.renderReviewCards(project),/quality-review/);
assert.doesNotMatch(ui.renderReviewCards(project),/本次模型未报告明确问题/);
assert.match(ui.renderReviewCards(project),/未返回带定位框的问题条目/);
console.log('Quality review UI: grouped evidence/status, exact-copy display, escaping and historical boundaries passed');
