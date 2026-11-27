const assert=require('node:assert/strict');
const ui=require('../static/visual-director.js');
assert.equal(typeof ui.promptQualityCard,'function');
const p={rendererCompilerVersion:'v2',promptQualityReview:{pages:[{page:1,title:'首图',currentChars:12000,compactChars:4300,
  compiledVersion:'legacy',humanScope:'person',findings:[{code:'unsupported_year',message:'旧年份<script>'}]}],
  warnings:[{pages:[2,3],message:'相邻面料页'}]},pages:[]};
const html=ui.promptQualityCard(p);
for(const value of ['12000','4300','prompt-recompile','compiler-repair-labels','不提交生图','同一人物','相邻面料页'])assert(html.includes(value),value);
assert(html.includes('&lt;script&gt;'));assert(!html.includes('<script>'));
assert(!html.includes('checked'),'label repair must be an explicit choice, not a hidden rewrite');
assert(ui.promptQualityCard({}).includes('待加载'));
console.log('Prompt quality card: character preview, visible audits, explicit repair and escaping passed');
