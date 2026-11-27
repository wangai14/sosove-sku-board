const assert = require('node:assert/strict');
const workbench = require('../static/jp25-workbench.js');
const c = {id:'print-contract',suiteKey:'jp-landing-page-25',status:'planned',suitePlanVersion:'director-v45-photographer-brief',
  materials:[],jp25Workbench:{referenceMode:'textDesign'},suitePages:[{page:2,role:'完整配色',headline:'選べるカラー',
    visualEnhancement:{approvedCopy:{headline:'選べるカラー',labels:['ホワイト','ライトブルー','オリーブ','ダークブラウン','ブラック']}}}]};
let output=workbench.render(c);
assert.ok(output.includes('第 2 页上图文案'));
assert.ok(output.includes('ホワイト · ライトブルー · オリーブ · ダークブラウン · ブラック'));
assert.ok(output.includes('策划说明仅用于设计'));
c.jp25Workbench.pages={2:{textFree:true}};
output=workbench.render(c);
assert.ok(output.includes('纯画面，不添加文字'));
console.log('JP25 exclusive print inventory and text-free state: passed');
