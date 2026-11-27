const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path');
const ui=require('../static/visual-director.js');
const html=fs.readFileSync(path.join(__dirname,'../static/visual-director.html'),'utf8');
assert.match(html,/<body class="visual-workspace">/);
assert.match(html,/visual-director-workspace\.css\?v=/);
assert(html.indexOf('visual-director-workspace.css')>html.indexOf('robot-studio.css'),'page override loads last');
assert.match(html,/href="#design-canvas"/);assert.match(html,/id="design-canvas"/);
assert.equal(typeof ui.supportingPanels,'function');
const p={pages:[],analysis:{images:[],skuVariants:[]},blueprint:{pages:[]},rendererCompilerVersion:'v2',
 promptQualityReview:{pages:[{page:1,currentChars:100,compactChars:90,findings:[{message:'check <script>'}]}],warnings:[]}};
const before=JSON.stringify(p),drawer=ui.supportingPanels(p,'pages');
assert.match(drawer,/^<details class="context-drawer">/);
assert(!/^<details[^>]*\sopen(?:[\s>])/.test(drawer),'supporting panels collapsed, not main artifact');
for(const s of ['设计规则与提示词审校','配色来源','prompt-recompile','compiler-repair-labels','1 项待核对'])assert(drawer.includes(s),s);
assert(drawer.includes('&lt;script&gt;'));assert(!drawer.includes('<script>'));
assert.equal(ui.supportingPanels(p,'inspector'),'');assert.equal(ui.supportingPanels(p,'market'),'');assert.equal(ui.supportingPanels(p,'knowledge'),'');
assert.equal(before,JSON.stringify(p),'presentation never mutates signed project');
const css=fs.readFileSync(path.join(__dirname,'../static/visual-director-workspace.css'),'utf8');
for(const s of ['.visual-workspace',':focus-visible','prefers-reduced-motion','@media','--vd-body-size: 16px','--vd-prompt-size: 15px'])assert(css.includes(s),s);
function luminance(hex){const rgb=hex.replace('#','').match(/../g).map(c=>parseInt(c,16)/255).map(v=>v<=.04045?v/12.92:((v+.055)/1.055)**2.4);return .2126*rgb[0]+.7152*rgb[1]+.0722*rgb[2];}
function ratio(a,b){const x=[luminance(a),luminance(b)].sort((a,b)=>b-a);return (x[0]+.05)/(x[1]+.05);}
for(const [fg,bg] of [['#172b28','#ffffff'],['#53645f','#ffffff'],['#53645f','#f3f5f3'],['#ffffff','#0f6155']])assert(ratio(fg,bg)>=4.5,fg+' on '+bg);
console.log('Readable workspace: scoped CSS, collapsed supporting controls, escaping, immutable project and AA text tokens passed');
