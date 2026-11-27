const assert = require('node:assert/strict');
const workbench = require('../static/jp25-workbench.js');
const conversation = {id:'story-preview',suiteKey:'jp-landing-page-25',materials:[],
  suitePlanVersion:'director-v52-suite-direction',suitePages:[{page:7,headline:'もう迷わない。',
    visualEnhancement:{companyPromptLayers:{taskAnchor:'Create a Japanese pain-point image',
      visualNarrative:'Left: rushed at 7:45 AM. Right: confident at 7:55 AM. <script>alert(1)</script>',
      layoutAndCopy:'Bridge: "もう迷わない。"'}}}]};
const output = workbench.render(conversation);
assert.ok(output.includes('查看导演生成的提示词'));
assert.ok(output.includes('7:45 AM') && output.includes('7:55 AM'));
assert.ok(output.includes('&lt;script&gt;alert(1)&lt;/script&gt;'));
assert.ok(!output.includes('<script>alert(1)</script>'));
assert.ok(!output.includes('当前仍是旧版方案'));
assert.ok(workbench.render({...conversation,suitePlanVersion:'director-v35-editorial-craft-source-complete'}).includes('当前仍是旧版方案'));
const edited = structuredClone(conversation);
edited.suitePages[0].visualEnhancement.companyPromptLayers.layoutAndCopy = 'Headline: "もう迷わない。" at top.';
edited.jp25Workbench = {pages:{7:{headline:'朝がもっと楽に。'}}};
let preview = workbench.render(edited).match(/aria-label="第 7 页导演提示词">([^]*?)<\/textarea>/)[1];
assert.ok(preview.includes('朝がもっと楽に。'));
assert.ok(!preview.includes('もう迷わない。'));
edited.jp25Workbench.pages[7].textFree = true;
preview = workbench.render(edited).match(/aria-label="第 7 页导演提示词">([^]*?)<\/textarea>/)[1];
assert.ok(!preview.includes('Headline:'));
assert.ok(preview.includes('No visible text'));
assert.ok(preview.includes('7:45 AM') && preview.includes('7:55 AM'));
edited.jp25Workbench.pages[7].textFree = false;
edited.jp25Workbench.pages[7].scene = 'Left: worried about proportions. Right: confident in the same target garment. <script>unsafe</script>';
edited.jp25Workbench.pages[7].goal = 'Show this source difficulty and its solution';
preview = workbench.render(edited).match(/aria-label="第 7 页导演提示词">([^]*?)<\/textarea>/)[1];
assert.ok(preview.includes('Left: worried about proportions'));
assert.ok(preview.includes('Show this source difficulty and its solution'));
assert.ok(!preview.includes('7:45 AM') && !preview.includes('7:55 AM'));
assert.ok(preview.includes('&lt;script&gt;unsafe&lt;/script&gt;'));
assert.ok(!preview.includes('<script>unsafe</script>'));
console.log('JP25 story preview: passed');
