const assert = require('node:assert/strict');
const wb = require('../static/jp25-workbench.js');
const conversation = {id:'storyboard',suiteKey:'jp-landing-page-25',materials:[],
  suitePlanVersion:'director-v45-photographer-brief',suitePages:[{page:12,role:'痛点1',
    headline:'こんなお悩み、ありませんか？',visualEnhancement:{
      actionDirection:'Ordinary clothing: inspect waist; target product: relaxed smile.',
      storyboard:{pageType:'painSolution',conversionGoal:'让买家看到变化',customerQuestion:'穿衣为什么不利落？',
        visibleProof:'普通衣服 → 本品高腰线 <script>alert(1)</script>',emotion:'担忧 → 从容',
        readingOrder:'标题 → 普通衣服 → 本品 → 结构解释'}}}]};
const before=structuredClone(conversation.suitePages);
let output=wb.render(conversation);
for(const phrase of ['成品画面策划','这页要说服买家','买家疑问','可见证据','情绪变化','阅读顺序','人物 / 产品动作','痛点与解决']) {
  assert.ok(output.includes(phrase), `Missing ${phrase}`);
}
assert.ok(output.includes('普通衣服 → 本品高腰线 &lt;script&gt;alert(1)&lt;/script&gt;'));
assert.ok(!output.includes('<script>alert(1)</script>'));
conversation.jp25Workbench={pages:{12:{scene:'东京家中穿衣场景'}}};
output=wb.render(conversation);
assert.ok(output.includes('用途或场景已调整'));
assert.deepEqual(conversation.suitePages,before);
console.log('JP25 storyboard panel: passed');
