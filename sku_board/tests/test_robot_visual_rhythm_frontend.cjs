const assert=require('node:assert/strict'),fs=require('node:fs');
const ui=require('../static/visual-director.js');
assert.equal(typeof ui.visualRhythmCard,'function');
assert(ui.visualRhythmCard({}).includes('后端待加载'));
const p={visualRhythmVersion:'robot-visual-rhythm-v1',visualMechanismVersion:'robot-visual-mechanism-v1',blueprint:{pages:[{page:1}],visualRhythmVersion:''},
  visualRhythmReview:{warnings:[{pages:[1,21,25],reason:'同场景 <img src=x>'}]},
  visualRhythmProposal:{rules:['用户明确要求优先'],pages:[{page:1,purpose:'首屏',layoutFamily:'hero_split',proofMethod:'轮廓',environment:'街角',crop:'完整',action:'转身',textPlacement:'顶部',backgroundTreatment:'品牌色域',informationDensity:'低',proof:'实物轮廓'}]}};
const text=ui.visualRhythmCard(p);
assert(ui.visualRhythmCard({...p,visualMechanismVersion:undefined}).includes('后端待加载'));
assert(text.includes('历史方案'));assert(text.includes('第1、21、25页'));assert(!text.includes('<img'));assert(text.includes('未采纳'));assert(text.includes('不提交生图'));assert(text.includes('顶部'));
const app=fs.readFileSync(require.resolve('../static/visual-director.js'),'utf8');
assert(app.includes("action==='rhythm-replan'"));
assert(app.includes("turn('plan_storyboard'"));
assert(app.includes('supportingPanels(project,tab)'));
assert(ui.supportingPanels(p,'blueprint').includes('data-action="rhythm-replan"'),'rhythm action remains reachable inside supporting drawer');
assert(app.includes("b.disabled=(value&&!['sync','stop'].includes(b.dataset.action))||b.dataset.guardDisabled==='true'"));
assert(!app.includes("action==='rhythm-replan')await pageAction('render'"));
console.log('Visual rhythm UI: honest applicability, escaped audit, proposal preview and explicit plan-only action passed');
