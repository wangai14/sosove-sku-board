/* Buyer-led design status and explicit separate-draft action. No model/image calls. */
const RobotCreativePlanner=(()=>{
  const VERSION='buyer-led-creative-v1';
  const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  function matrixCard(review){
    const rows=review?.pageMatrix||[];
    if(!rows.length)return '';
    return `<details class="scope"><summary>逐页画面差异表 · ${rows.length} 页</summary><p>来自已保存方案的文字线索，不是成图相似度评分；平台与明确要求优先。检查重复后再决定下一轮是否调整。</p><div class="rhythm-table"><table class="sku-table"><thead><tr><th>页面任务</th><th>实景与光线</th><th>景别与动作</th><th>文字位置</th><th>结构与密度</th></tr></thead><tbody>${rows.map(r=>`<tr><td>第 ${esc(r.page)} 页<br>${esc(r.title)}</td><td>${esc(r.scene)}<p>${esc(r.lighting)}</p></td><td>${esc(r.crop)}<p>${esc(r.action)}</p></td><td>${esc(r.textZone||'未标注')}</td><td>${r.platformException?'平台纯白例外':esc(r.layoutFamily)}<p>模块 ${esc(r.moduleCount??0)} · 图标 ${esc(r.iconCount??0)}</p></td></tr>`).join('')}</tbody></table></div></details>`;
  }
  function render(p){
    const loaded=p.creativePlanningVersion===VERSION,modern=p.blueprint?.creativePlanningVersion===VERSION;
    const warnings=[...(p.creativePlanningReview?.warnings||[]),...(p.visualRhythmReview?.warnings||[])];
    const hasAnalysis=Boolean(p.analysis?.summary);
    const parent=/^VR-[a-f0-9]{24}$/.test(p.creativeDraftOf||'')?p.creativeDraftOf:'';
    const html = `<article class="artifact-card buyer-led-card"><div class="section-kicker">BUYER-LED CREATIVE / 自主创意编排</div><h2>先选买家问题，再选画面。</h2><p>${!loaded?'自主编排后端待加载，请用原启动器重启后刷新。':modern?'当前方案采用自主创意编排；表示新策划方式已保存，不代表成图通过验收。':p.blueprint?.pages?.length?'当前保留旧方案；新版编排尚未应用，现有提示词与图片继续有效。':'下一轮策划将按商品证据与买家问题选择画面，不按页码固定套版。'}</p><p><strong>商品依据 → 买家疑问 → 可见演示 → 构图 → 场景与光照 → 文案层级</strong></p><p>单幅场景照、单处大特写都是完整方案。双联、对比、放大和图标说明仅在本页确有需要时使用；统一人物、商品与字体，不默认统一成浅色房间。</p>${warnings.length?`<details class="scope"><summary>当前整套的重复倾向提醒 · ${warnings.length}项</summary><ul>${warnings.map(w=>`<li>第${esc((w.pages||[]).join('、'))}页：${esc(w.reason)}</li>`).join('')}</ul><p>仅作文本提醒，不暂停策划或生图，不自动重写。</p></details>`:'<p>当前文本检查未发现明显背景或拼图依赖；这不是实际图片质量评分。</p>'}<div class="page-actions"><button data-action="creative-draft" data-guard-disabled="${!loaded||!hasAnalysis}" ${!loaded||!hasAnalysis?'disabled':''}>另存自适应创意草案</button>${parent?`<a href="/visual-director?session=${encodeURIComponent(parent)}">返回原套图项目 ↗</a>`:''}</div><p>另存只复制已保存商品分析与原图，保留旧方案及图片。进入新草案后，再点击「生成自主逐张方案」；核对后再编译提示词。本按钮不调用AI，也不提交生图。</p></article>`;
    return html.replace('<div class="page-actions">',matrixCard(p.creativePlanningReview)+'<div class="page-actions">');
  }
  async function fork(project,ctx){
    const key='creative-draft:'+project.sessionId;
    let query=ctx.get(key);
    if(!query){query={sessionId:project.sessionId,revision:project.revision,requestId:ctx.uuid()};ctx.set(key,query);}
    let result;
    try{result=await ctx.api('/api/sku-board/design-robot/creative-draft',query);}
    catch(error){if(error.status>=400&&error.status<500)ctx.set(key,null);throw error;}
    const child=result.project;
    if(!child||!/^VR-[a-f0-9]{24}$/.test(child.sessionId)||child.creativeDraftOf!==project.sessionId){
      throw new Error('草案返回信息待核对，请同步后重试同一请求。');
    }
    ctx.set(key,null);return child;
  }
  return {render,fork};
})();
if(typeof module!=='undefined')module.exports=RobotCreativePlanner;
