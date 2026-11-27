const assert=require('node:assert/strict');
const w=require('../static/jp25-workbench.js');
const source='10cm幅の極上ウエストストレッチ。しっかりクビレるのに、締め付け感ゼロ！';
const derived='広いゴムでやさしくフィット';
const p={page:13,title:'原理',sourcePointVerbatim:'キャッチコピー（微調整版） '+source,
  jp25AuthoringVersion:'jp25-continuous-v1',jp25AuthoringStatus:'ready',jp25CopyAuthority:'director-derived',hasHuman:false,
  jp25PageDirection:{page:13,visualForm:'construction',composition:'A dominant product-only waist construction view.',headlineIdea:derived},
  visualEnhancement:{approvedCopy:{headline:derived,labels:[]},imagePrompt:'Create a Japanese image. Headline "'+derived+'".'},
  modelPrompt:'Create a Japanese image. Headline "'+derived+'".'};
assert.equal(w.promptReady(p),true);
const c={id:'variety',suiteKey:'jp-landing-page-25',suitePlanVersion:'director-v52-suite-direction',suitePages:[p],
  director:{creativePassStats:{suiteDirectionVersion:'jp25-suite-direction-v1',directionPages:25}}};
assert.ok(w.exportPrompts(c).includes(derived));
assert.ok(w.render(c).includes(p.jp25PageDirection.composition));
assert.ok(w.render(c).includes('标题围绕本页任务创作'));
p.userAdjustments={headline:'逐字指定の見出し'};
assert.equal(w.promptReady(p),false);
delete p.userAdjustments;delete p.jp25CopyAuthority;
assert.equal(w.promptReady(p),false,'Old source-exact pages keep their original policy');
console.log('Suite map preview, derived copy, explicit literal copy and v51 compatibility passed');
