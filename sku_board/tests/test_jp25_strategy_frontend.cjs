const assert=require('node:assert/strict');
const w=require('../static/jp25-workbench.js');
const c={id:'strategy-test',suiteKey:'jp-landing-page-25',suiteCount:34,status:'planned',materials:[],suitePages:[],
  director:{creativeBrief:{visualAnalysis:'Product analysis',visualDetails:[],sellingPoints:[],
    strategy:{version:'jp25-strategy-v1',audience:{profile:'<script>bad</script>',motivation:'Daily use',concerns:['Fit']},
      globalStyle:{aesthetic:'Editorial',colorMood:'Muted',emotionalTone:'Relaxed',casting:'Current person',
        outfit:'Current brief',lighting:'Natural',typography:'Clear hierarchy',informationDensity:'Standard'},
      mainStrategy:{objective:'MAIN',sequence:['Hook','Evidence'],proofMethods:['Detail']},
      detailStrategy:{objective:'DETAIL',sequence:['Doubt','Mechanism'],proofMethods:['Illustration']}}}}};
let text=w.render(c);
for(const label of ['目标用户画像','全局风格','主图销售策略','详情页说服策略','四项设计提案已填写']) assert.ok(text.includes(label));
assert.ok(text.includes('&lt;script&gt;bad&lt;/script&gt;'));
assert.ok(!text.includes('<script>bad</script>'));
assert.ok(text.includes('不是已完成的市场调查'));
c.director.creativeBrief.strategy.globalStyle.casting={malformed:true};
text=w.render(c);
assert.ok(text.includes('前置策略分析 · 待补齐'));
assert.ok(!text.includes('[object Object]'));
delete c.director.creativeBrief.strategy;
text=w.render(c);
assert.ok(text.includes('旧任务与已完成页面保留'));
assert.ok(text.includes('Product analysis'));
console.log('Strategy cards: four blocks, honest completeness, legacy preservation, malformed values and escaping passed.');
