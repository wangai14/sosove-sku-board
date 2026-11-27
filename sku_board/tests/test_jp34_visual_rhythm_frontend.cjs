const assert=require('node:assert/strict');
const fs=require('node:fs');
const w=require('../static/jp25-workbench.js');
const version='apparel-visual-rhythm-v1';
const plan=n=>({version,layout:n===18?'catalog':`layout-${n}`,crop:`crop-${n}`,
  evidenceMode:'observed-construction',actionMode:`action-${n}`,copyLayout:n===18?'none':'anchor-labels',
  zones:'<script>not executable</script>',sceneCount:n===31?3:1});
const c={id:'rhythm-test',suiteKey:'jp-landing-page-25',suiteCount:34,status:'planned',
  suitePlanVersion:'fixture',suitePlanSignature:'same',model:'fixture',quality:'high',materials:[],
  suitePages:Array.from({length:34},(_,i)=>({page:i+1,role:`Slot ${i+1}`,section:i<20?'main':'detail',
    jp34LayoutVersion:'apparel-34-slots-v1',jp34SlotKind:i===17?'white':'benefit',
    jp25PageDirection:{page:i+1,composition:`Distinct visual composition ${i+1}`,visualPlan:plan(i+1)}}))};
assert.equal(w.visualRhythmCurrent(c),true);
assert.equal(w.visualRhythmReport(c).plannedPages,34);
assert.equal(w.visualRhythmReport(c).requiresImageReview,true);
assert.equal(w.carouselReport(c).checks.find(x=>x[0]==='第31页三场景矩阵')[1],false);
c.suitePages[30].carouselPlan={sceneMatrix:'office\nweekend walk\nmeeting friends'};
assert.equal(w.carouselReport(c).checks.find(x=>x[0]==='第31页三场景矩阵')[1],true);
const html=w.render(c);
assert.ok(html.includes('整套视觉节奏'));
assert.ok(html.includes('逐页视觉分镜'));
assert.ok(html.includes('证据方式'));
assert.ok(html.includes('&lt;script&gt;not executable&lt;/script&gt;'));
assert.ok(!html.includes('<script>not executable</script>'));
const oldRevision=w.revision(c,4);
c.suitePages[3].jp25PageDirection.visualPlan.layout='new-layout';
assert.notEqual(w.revision(c,4),oldRevision);
c.suitePages[4].jp25PageDirection.composition=c.suitePages[3].jp25PageDirection.composition;
assert.deepEqual(w.visualRhythmReport(c).duplicateCompositionPairs,[[4,5]]);
delete c.suitePages[3].jp25PageDirection.visualPlan;
assert.equal(w.visualRhythmCurrent(c),false);
assert.ok(w.render(c).includes('已有图片保留'));
const app=fs.readFileSync(require.resolve('../static/app.js'),'utf8');
assert.ok(app.includes('JP25Workbench.visualRhythmCurrent?.(conversation) !== false'));
assert.ok(app.includes('jp25Action !== "plan"'));
console.log('Visual rhythm: UI, escaping, duplicate map audit, legacy notice and per-page revisions passed.');
