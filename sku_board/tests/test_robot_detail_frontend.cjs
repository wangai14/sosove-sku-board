const assert=require('node:assert/strict');
const ui=require('../static/visual-director.js');
assert(ui.detailPolicyCard({}).includes('后端待加载'));
assert(ui.detailPolicyCard({detailDesignPolicyVersion:'v1',blueprint:{}}).includes('历史方案保留'));
const card=ui.detailPolicyCard({detailDesignPolicyVersion:'v1',blueprint:{detailDesignPolicyVersion:'v1'},
  detailDesignReview:{warnings:[{pages:[1],reason:'<script>bad</script>'}]}});
assert(card.includes('已按增强策略策划'));assert(!card.includes('<script>'));assert(card.includes('&lt;script&gt;'));
const map=ui.pageSources({referenceMapVersion:'v1',referenceRoles:[{index:2,sourceIndex:6,role:'detail'}]});
assert(map.includes('Image 2 ← 原素材 6'));assert(map.includes('商品细节'));
assert(!ui.pageSources({referenceRoles:[{index:'<script>',role:'<script>'}]}).includes('<script>'));
console.log('Robot detail policy activation, historical preservation, per-page source mapping and escaping: passed');
