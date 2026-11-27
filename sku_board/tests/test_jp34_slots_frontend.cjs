const fs=require('fs'),path=require('path'),vm=require('vm'),assert=require('node:assert/strict');
const root=path.resolve(__dirname,'..');
const w=require(path.join(root,'static/jp25-workbench.js'));
assert.equal(w.SUITE_COUNT,34);
const kinds=['hero','info','pain','benefit','benefit','benefit','comparison','structure','structure','structure',
  'styling','styling','styling','styling','styling','material','material','white','white','white','hero','trust','colors',
  'pain','solution','depth','depth','depth','details','material','season','lifestyle','lifestyle','lifestyle'];
const pages=kinds.map((kind,i)=>({page:i+1,jp34LayoutVersion:'apparel-34-slots-v1',jp34SlotKind:kind,
  role:`独立版位${i+1}`,section:i<20?'main':'detail',headline:kind==='white'?'':`見出し${i+1}`,
  textPolicy:kind==='white'?'none':'minimal',hasHuman:kind!=='white',
  sourcePointIndex:i%5+1,carouselPlan:{coreSellingPoint:`point${i+1}`,visualEvidence:`evidence${i+1}`,supportingInfo:'説明'}}));
const c={id:'slot-fixture',suiteKey:'jp-landing-page-25',suiteCount:34,suitePages:pages,materials:[],jp25Workbench:{}};
const markup=w.render(c);
assert.deepEqual(w.samples(c),[1,8,18]);
assert.equal((markup.match(/class="jp25-page"/g)||[]).length,34);
assert.equal((markup.match(/<em>轮播/g)||[]).length,20);
assert.equal((markup.match(/<em>详情/g)||[]).length,14);
assert.ok(markup.includes('独立版位34'));
assert.ok(markup.includes('副本版位分别策划'));
const audit=w.carouselReport(c);
assert.ok(audit.checks.find(x=>x[0]==='34版位 · 20轮播＋14详情')[1]);
assert.ok(audit.checks.find(x=>x[0]==='量化数据有据才用')[1]);
assert.ok(audit.checks.find(x=>x[0]==='场景按独立版位安排')[1]);
pages[18].hasHuman=true;
assert.equal(w.carouselReport(c).checks.find(x=>x[0]==='34版位 · 20轮播＋14详情')[1],false);
const app=fs.readFileSync(path.join(root,'static/app.js'),'utf8');
const start=app.indexOf('const AI_IMAGE_SUITE_CONFIGS =');
const end=app.indexOf('\n};',start)+3;
const fstart=app.indexOf('function aiImageSuiteConfig(');
const fend=app.indexOf('\nfunction ',fstart+10);
const ctx=vm.createContext({});
vm.runInContext('const AI_IMAGE_COD_COUNT_OPTIONS=[30,37], AI_IMAGE_COD_DETAIL_COUNT_OPTIONS=[12,22];\n'+app.slice(start,end)+
  '\nconst AI_IMAGE_SUITE_KEY_ALIASES={};\n'+app.slice(fstart,fend)+'\nthis.get=aiImageSuiteConfig;',ctx);
assert.equal(ctx.get({suiteKey:'jp-landing-page-25'}).count,34);
assert.equal(ctx.get({suiteKey:'jp-landing-page-25'}).mainCount,20);
assert.equal(ctx.get({suiteKey:'jp-landing-page-25',suiteCount:25}).count,25);
assert.equal(ctx.get({suiteKey:'jp-landing-page-25',suiteCount:25}).mainCount,10);
console.log('34-slot frontend: 20/14 sections, labels, white policy, new defaults and legacy counts passed.');
