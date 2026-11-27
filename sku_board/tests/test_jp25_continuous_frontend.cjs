const assert = require('node:assert/strict');
const fs = require('node:fs');
const w = require('../static/jp25-workbench.js');
const app = fs.readFileSync(require.resolve('../static/app.js'),'utf8');
const begin = app.indexOf('function aiImageJp25CompanyPromptStatus(');
const end = app.indexOf('function aiImageCodCompanyPromptStatus(',begin);
const status = new Function('JP25Workbench',app.slice(begin,end)+';return aiImageJp25CompanyPromptStatus;')(w);
const headline = '10cm幅の極上ウエストストレッチ。しっかりクビレるのに、締め付け感ゼロ！';
const p = {page:1,title:'腰部',headline,role:'商品特写',sourcePointVerbatim:'キャッチコピー（微調整版） '+headline+' 商品特長 幅広ゴム。',
  jp25AuthoringVersion:'jp25-continuous-v1',jp25AuthoringStatus:'ready',hasHuman:true,textPolicy:'minimal',
  modelPrompt:'Create a complete photograph. Japanese headline: "'+headline+'".\nFull human finishing.',
  visualEnhancement:{imagePrompt:'Create a complete photograph. Japanese headline: "'+headline+'".',approvedCopy:{headline,labels:[]}}};
const c = {id:'continuous',suiteKey:'jp-landing-page-25',status:'planned',suitePlanVersion:'director-v51-continuous-director',suitePages:[p]};
assert.ok(w.promptReady(p));
assert.equal(status([p],1).ready,true);
assert.ok(w.exportPrompts(c).includes(p.modelPrompt));
assert.ok(w.render(c).includes('没有额外审稿模型重写画面'));
assert.ok(w.render(c).includes('导出完整提示词 TXT'));
assert.ok(w.render(c).includes('复制本页提示词'));
assert.ok(w.render(c).includes('测试本页生图'));
assert.ok(!p.jp25SemanticStatus && !p.visualEnhancement.companyPromptLayers);
c.jp25Workbench = {pages:{1:{scene:'Changed scene'}}};
assert.equal(w.exportPrompts(c),'');
delete c.jp25Workbench;
p.visualEnhancement.imagePrompt='Create an image without the explicit headline.';
assert.equal(status([p],1).ready,false);
assert.equal(w.exportPrompts(c),'');
p.textPolicy='none';p.visualEnhancement.approvedCopy={headline:'',labels:[]};
assert.equal(w.promptReady(p),true);
assert.equal(status([p],1).ready,true);
console.log('Continuous author: readiness, literal copy, export, test and stale edit contracts passed');
