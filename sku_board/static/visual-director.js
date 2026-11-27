/* Independent workspace: no legacy conversation object or fixed apparel slots. */
(() => {
  'use strict';
  const API='/api/sku-board/design-robot';
  const ROLES={auto:'AI判断用途',product:'主商品图',detail:'商品细节',person:'人物身份',layout:'版式参考',styleset:'风格参考',scene:'环境参考',usage:'商品使用图',package:'包装'};
  const TOOLS={route_dialogue:'理解本轮需求',analyze_images:'逐图分析与版式拆解',analyze_brief:'补充图片与卖点分析报告',load_design_rules:'读取本地设计知识',plan_global_style:'拟定全局视觉方向草案',plan_storyboard:'策划全局风格与分镜',write_page_prompts:'创作独立逐页提示词',consult:'解释分析与设计决策',diagnose_image:'成品图问题定位与诊断',research_market:'检索市场来源并整理证据',review_pages:'按保存方案检查已有成图'};
  const STYLE={aesthetic:'视觉风格',colorTone:'统一色调',mood:'情绪基调',person:'人物设定',mainStrategy:'主图策略',detailStrategy:'详情叙事'};
  const esc=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  function projectAddress(id,href){
    const url=new URL(href);url.searchParams.set('session',id);
    return url.pathname+url.search+url.hash;
  }
  function savedValidationPages(p,e){
    if(!p||e.status!=='failed'||e.tool!=='write_page_prompts'||!p.blueprint?.pages?.length||p.blueprint.styleStale)return false;
    // Only a page-validation checkpoint can be superseded by artifacts saved
    // in another batch. A network/provider failure is not proof of recovery.
    const error=String(e.error||'');
    if(/HTTP\s*\d{3}|timeout|timed out|unknown provider/i.test(error))return false;
    const match=error.match(/待补页\s+([\d,，、\s]+)[：:]/);
    if(!match)return false;
    const numbers=match[1].trim().split(/[,，、\s]+/).map(Number);
    return numbers.length>0&&numbers.every(n=>Number.isInteger(n)&&n>0&&!p.pageErrors?.[String(n)]&&
      (p.pages||[]).some(page=>page.page===n&&page.blueprintVersion===p.blueprintVersion&&page.promptHash));
  }
  function toolFailureCard(p){
    const events=p.events||[];
    const failed=events.filter((e,i)=>e.status==='failed'&&!savedValidationPages(p,e)&&!events.slice(i+1).some(later=>later.tool===e.tool&&later.requestId===e.requestId&&['failed','completed'].includes(later.status))).slice(-3);
    if(!failed.length)return '';
    const reason=e=>{
      const progress=p.storyboardProgress;
      if(e.tool==='plan_storyboard'&&progress?.requestId===e.requestId&&Object.keys(progress.errors||{}).length){
        return Object.entries(progress.errors).map(([n,error])=>`第${n}页：${error}`).join('；');
      }
      return e.error||'旧记录未保存具体错误。';
    };
    return `<article class="artifact-card scope"><h3>上次未完成的具体原因</h3>${failed.map(e=>`<p><strong>${esc(TOOLS[e.tool]||e.tool)}</strong>：${esc(reason(e))}</p>${(e.failureAdvice?.actions||[]).map(a=>`<p>${esc(a)}</p>`).join('')}`).join('')}<small>继续原任务会复用已完成阶段；无需反复新建项目。分析、方案、提示词和生图是不同阶段。</small></article>`;
  }
  function toolEventView(event,events,project){
    const index=events.indexOf(event);
    const recovered=event.requestId&&index>=0&&events.slice(index+1).some(later=>later.tool===event.tool&&later.requestId===event.requestId&&later.status==='completed');
    if(event.status==='completed')return {status:'completed',label:'✓ 已完成'};
    if(recovered)return {status:'completed',label:'✓ 已恢复（历史重试）'};
    if(savedValidationPages(project,event))return {status:'completed',label:'✓ 对应页已补齐（历史记录）'};
    return {status:event.status,label:event.status==='running'?'处理中…':'待继续'};
  }
  function toolJournal(p){
    const events=p.events||[];
    return toolFailureCard(p)+events.slice(-7).map(e=>{
      const view=toolEventView(e,events,p);
      return `<div class="tool-event ${esc(view.status)}"><span>${esc(TOOLS[e.tool]||e.tool)}${e.progress?` · ${Number(e.progress.done)}/${Number(e.progress.total)}`:''}</span><span>${esc(view.label)}</span></div>`;
    }).join('');
  }
  function pagesInput(value,total=60){
    if(!String(value).trim())return [];
    const rows=String(value).trim().split(/[,，\s]+/).map(Number);
    if(rows.length>3||new Set(rows).size!==rows.length||rows.some(n=>!Number.isInteger(n)||n<1||n>total))throw new Error('每轮请选择1–3个不同页码，且在当前项目范围内。');
    return rows;
  }
  function missingPages(p){return (p?.blueprint?.pages||[]).filter(row=>p.blueprint.styleStale||!(p.pages||[]).some(page=>page.page===row.page&&page.blueprintVersion===p.blueprintVersion)).map(row=>row.page);}
  function safeImage(value){
    const s=String(value||'');
    if(/^data:image\/(png|jpeg|webp);base64,[a-z0-9+/=\r\n]+$/i.test(s))return s;
    if(/^\/(?!\/)/.test(s))return s;
    try{const u=new URL(s);return ['https:','http:'].includes(u.protocol)&&!u.username&&!u.password?u.href:'';}catch(_e){return '';}
  }
  function renderSuperseded(job,p,results){return Boolean((p.jobs||[]).some(next=>next.replacesUncertainJobId===job.jobId&&next.page===job.page&&next.specHash===job.specHash&&(results[next.jobId]?.status==='success'||next.status==='success')));}
  function fresh(project,page){return Boolean(project?.blueprint?.pages?.length&&!project.blueprint.styleStale&&page&&page.blueprintVersion===project.blueprintVersion);}
  function activeStyle(p){return p.activeGlobalStyle||p.storyboardProgress?.header?.globalStyle||p.blueprint?.globalStyle||{};}
  function styleCard(p){
    const style=activeStyle(p);
    if(!Object.keys(style).length)return '<article class="artifact-card"><h2>全局风格尚未设定</h2><p>先定义整套的审美、色调、人物与叙事，再安排每张画面。</p></article>';
    return `<article class="artifact-card global-style-card"><div class="section-kicker">GLOBAL ART DIRECTION / 全局风格 · V${p.styleRevision||0}</div><h2>统一整套视觉，而不是重复同一个场景。</h2><p>${esc(p.globalStyleSource||'分批策划中已保存的方向')} · 主图 ${p.mainCount} 张 / 详情 ${p.detailCount} 张</p><dl class="creative-fields">${Object.entries(STYLE).map(([k,label])=>`<div><dt>${label}</dt><dd>${esc(style[k]||'待补充')}</dd></div>`).join('')}</dl><p>每张保留全局方向，同时轮换景别、动作、场景、布局和证据。人物/色调设定不定义商品结构，商品以原图为准。</p></article>`;
  }
  function detailPolicyCard(p){
    const loaded=Boolean(p.detailDesignPolicyVersion),applied=p.blueprint?.detailDesignPolicyVersion===p.detailDesignPolicyVersion&&loaded;
    const warnings=p.detailDesignReview?.warnings||[];
    return `<article class="artifact-card"><div class="section-kicker">DETAIL DESIGN / 详情设计增强</div><h2>${loaded?'购买决策叙事 · 逐页素材绑定':'增强规则已准备 · 后端待加载'}</h2><p>${loaded?(applied?'当前方案已按增强策略策划。':'增强后端已加载；当前历史方案保留，主动重新策划后应用新策略。'):'请保存工作，用原启动器重启面板后刷新；已有方案、提示词和成图保留。'}</p><p>参考图分工 → 痛点与结构图解 → 材质与使用依据 → 选色 / 尺码 / 洗护。新提示词按页选图，身份参考至多一张；纯细节页不带人物身份图。</p>${warnings.length?`<details><summary>当前方案待核对 ${warnings.length} 项（不阻断已有任务）</summary><ul>${warnings.map(w=>`<li>第${esc((w.pages||[]).join('、'))}页：${esc(w.reason)}</li>`).join('')}</ul></details>`:''}<small>本卡为文本级检查，不代表图像质量或实测验收；不会自动重新策划或提交生图。</small></article>`;
  }
  function knowledgePage(p){
    return typeof RobotKnowledgeUI!=='undefined'&&RobotKnowledgeUI.pageCard?RobotKnowledgeUI.pageCard(p):'';
  }
  function pageSources(p){
    const rows=p.referenceRoles||[];
    if(!rows.length)return '';
    return `<div class="scope"><strong>本页参考图与用途 ${p.referenceMapVersion?'· 按页选图':'· 历史绑定'}</strong><ul>${rows.map(r=>`<li>生图 Image ${esc(r.index)} ← 原素材 ${esc(r.sourceIndex||r.index)} · ${esc(ROLES[r.role]||r.role)}</li>`).join('')}</ul><small>商品/细节/上身图提供服装依据；人物身份图只约束面孔。原素材编号在提交时映射到本页生图编号。</small></div>`;
  }
  function executionCard(p){
    const loaded=Boolean(p.executionContractVersion),variants=p.analysis?.skuVariants||[];
    return `<article class="artifact-card execution-card"><div class="section-kicker">EXECUTION CONTRACT / 执行与验收</div><h2>${loaded?'文案层级 · 配色来源 · 版式分区':'执行增强已准备 · 后端待加载'}</h2><p>${loaded?'新方案可保存副标题、解释型卖点模块、SKU来源与布局分区。旧签名提示词继续保留，主动重新策划后应用。':'请等待当前生图完成，保存工作，再用原启动器重启后刷新。本次没有重跑整套。'}</p><p>图片品类：${esc(p.analysis?.productCategory||'待分析')} · 人物以整套固定参考为准 · 质检是建议，不自动重画。</p>${variants.length?`<div class="sku-table-wrap"><table class="sku-table"><caption>配色与原图对应（模型观察，需人工核对）</caption><thead><tr><th scope="col">颜色 / 编号</th><th scope="col">状态</th><th scope="col">原图及拼色</th></tr></thead><tbody>${variants.map(v=>`<tr><td>${esc(v.name)}<small>${esc(v.id)}</small></td><td>${v.status==='observed'?'已观察':'待确认 · 暂不用于生成'}</td><td>原图 ${esc((v.sourceIndexes||[]).join('、')||'待补充')}<br>${esc(v.trim||'拼色细节待核对')}</td></tr>`).join('')}</tbody></table></div>`:'<p>当前没有结构化SKU对应表；重新读图后可核对每种颜色与拼色，避免不同配色的参考混用。</p>'}</article>`;
  }
  function richCopyBlock(p){
    return `<div class="copy-block rich-copy"><strong>${esc(p.headline||'无上图文案')}</strong>${p.subtitle?`<p class="copy-subtitle">${esc(p.subtitle)}</p>`:''}<p>${esc((p.labels||[]).join(' / '))}</p>${(p.sellingModules||[]).map(m=>`<div class="selling-module"><b>${esc(m.title)}</b><p>${esc(m.description)}</p>${m.icon?`<small>图标建议（非上图文字）：${esc(m.icon)}</small>`:''}</div>`).join('')}</div>`;
  }
  function executionBinding(p){
    const layout=p.layoutContract,variants=p.variantContract||[],identity=p.identityContract;
    if(!layout&&!variants.length&&!identity)return '';
    return `<details class="scope"><summary>本页执行约束 · 版式 / 配色 / 人物</summary>${layout?`<p><strong>${esc(layout.family)}</strong> · ${esc(layout.readingOrder)}</p><p>主体：${esc(layout.primaryArea||'')}<br>辅助：${esc(layout.supportArea||'')}<br>文案：${esc(layout.copyArea||'')}</p>`:''}${variants.map(v=>`<p>配色：${esc(v.name)} · ${esc(v.trim||'')} · 原图 ${esc((v.sourceIndexes||[]).join('、'))}</p>`).join('')}${identity?.originalSourceIndex?`<p>固定人物身份来源：原素材 ${esc(identity.originalSourceIndex)}；不以此图定义服装。</p>`:''}</details>`;
  }
  function visualMechanismStatus(p){
    const checkpoint=Object.values(p.storyboardProgress?.pages||{});
    const pages=(p.blueprint?.pages?.length?p.blueprint.pages:checkpoint.length?checkpoint:(p.pages||[])).filter(r=>r.kind!=='white');
    const count=pages.filter(r=>r.visualMechanism?.demonstration&&r.visualMechanism?.frameStructure).length;
    return `<p>当前保存设计页 ${count}/${pages.length} 页已单列核心视觉机制（纯白单品页除外）。历史页不自动改写；预览建议不代表已应用到提示词或图片。</p>`;
  }
  function visualMechanismBlock(p){
    if(p.kind==='white')return '<p>核心视觉机制：纯白完整单品优先，无人物、文案或辅助切片。</p>';
    const m=p.visualMechanism;
    if(!m||!m.demonstration)return '<p class="model-note">本页尚未单列核心视觉机制；历史方案与图片保持原样。</p>';
    const fields=[['买家问题',m.buyerQuestion],['展示动作 / 视觉证据',m.demonstration],['画幅结构',m.frameStructure],['阅读路径',m.readingPath],['本页避开',(m.avoid||[]).join('；')]];
    return `<div class="scope visual-mechanism"><strong>核心视觉机制 · 用画面讲清本页卖点</strong><dl class="creative-fields">${fields.filter(([,v])=>v).map(([k,v])=>`<div><dt>${k}</dt><dd>${esc(v)}</dd></div>`).join('')}</dl><small>设计方法不等于产品实测；不作为上图文案。</small></div>`;
  }
  function visualRhythmCard(p){
    if(p.creativePlanningVersion)return `<article class="artifact-card"><h3>版式库仅作候选参考</h3><p>新版自主编排入口位于「03 逐张创意方案」。当前保留的历史方案不自动迁移；先另存草案，再按买家问题选择单幅、局部或必要的多画幅，不再按页码套固定布局。</p></article>`;
    const version='robot-visual-rhythm-v1',loaded=p.visualRhythmVersion===version&&p.visualMechanismVersion==='robot-visual-mechanism-v1';
    const applied=p.blueprint?.visualMechanismVersion==='robot-visual-mechanism-v1',rows=p.visualRhythmProposal?.pages||[];
    const warnings=p.visualRhythmReview?.warnings||[];
    return `<article class="artifact-card rhythm-card"><div class="section-kicker">VISUAL RHYTHM / 整套画面节奏</div><h2>${!loaded?'差异化编排已准备 · 后端待加载':applied?'本轮已保存逐页视觉分配':'当前是历史方案 · 新编排尚未采纳'}</h2><p>${!loaded?'保存工作，用原启动器重启后刷新；原有方案、提示词与图片保留。':applied?'新编排已写入逐页方案；这表示策划约束已保存，不代表成图通过验收。':'以下为下一轮编排建议；查看不会重写当前提示词、改变采纳状态或提交图片。'}</p>${visualMechanismStatus(p)}<p>统一人物、商品和字体；分别安排证明方法、画幅结构、动作、景别、文字位置、背景明暗与信息密度。用户明确限制与平台白底规范始终优先。</p>${warnings.length?`<div class="scope"><strong>当前方案的文本级重复线索</strong><ul>${warnings.map(w=>`<li>第${esc(w.pages.join('、'))}页：${esc(w.reason)}</li>`).join('')}</ul></div>`:loaded?'<p>当前关键词检查未发现明显同类场景组合重复；它不是图像相似度或成图质量验收。</p>':''}${rows.length?`<details class="rhythm-preview"><summary>6张代表页编排预览 · 未采纳的新建议（实际至多6页）</summary><div class="rhythm-table"><table class="sku-table"><thead><tr><th>页码 / 任务</th><th>证明与画幅</th><th>活动 / 镜头</th><th>文字与明暗节奏</th></tr></thead><tbody>${rows.map(r=>`<tr><td>第${esc(r.page)}页<br>${esc(r.purpose)}</td><td>${esc(r.proofMethod)}<small>${esc(r.layoutFamily)}</small><p>${esc(r.proof)}</p><p>${esc(r.visualMechanism?.demonstration||'')}</p><small>${esc(r.visualMechanism?.frameStructure||'')}</small></td><td>${esc(r.environment)}<p>${esc(r.action)}</p><small>${esc(r.crop)}</small></td><td>${esc(r.textPlacement)}<p>${esc(r.backgroundTreatment)}</p><small>${esc(r.informationDensity)}</small></td></tr>`).join('')}</tbody></table></div></details>`:''}<p>下一步先重排方案，核对通过后再编译提示词、采纳并生图。相似提醒不阻断整套，也不自动重新调用AI。</p><button data-action="rhythm-replan" data-guard-disabled="${!loaded}" ${!loaded?'disabled':''}>按差异化策略重新策划整套 · 不提交生图</button><small>主动点击会调用AI导演重排整套；旧版方案保留最近3版作对照，旧提示词与图片继续保留。请先完成或同步上一轮策划。</small></article>`;
  }
  function qualityReviewBlock(report,current){
    if(report.status!=='reviewed')return '';
    const q=report.qualityReport;
    if(!q?.checks)return '<p class="model-note quality-review-legacy">历史检查未记录分项结果；保留原报告，仍需人工核对。</p>';
    const labels={needs_attention:'需重点核对',evidence_pending:'证据待补',not_assessed:'尚未完整检查',
      not_applicable:'本页不适用',no_issue_observed:'未观察到明确问题',issue_found:'发现疑点',
      not_visible:'画面未看清',needs_evidence:'原图依据不足'};
    const badge=value=>`<span class="quality-badge" data-quality-status="${Object.hasOwn(labels,value)?value:'not_assessed'}">${esc(labels[value]||labels.not_assessed)}</span>`;
    const groups=Array.isArray(q.groups)?q.groups:[],checks=Array.isArray(q.checks)?q.checks:[];
    const same=Boolean(current&&report.specHash&&report.promptHash&&current.specHash===report.specHash&&current.promptHash===report.promptHash);
    const copy=Array.isArray(q.expectedCopy)?q.expectedCopy:[],observed=Array.isArray(q.observedText)?q.observedText:[];
    const evidence=Array.isArray(q.evidence)?q.evidence:[];
    return `<section class="quality-review" aria-label="分层成图核对报告">
      <div class="quality-heading"><h4>商品与成图分层核对</h4>${badge(q.overall)}</div>
      <p class="quality-version">${same?'与当前提示词版本一致；仅针对所列图片。':'历史提示词版本检查；不替代当前页面核对。'} 图片：${esc(report.materialId||'未记录')}</p>
      <p>模型检查建议，待人工确认。证据不足与未看清单独列出；未观察到问题不等于保证正确。</p>
      <div class="quality-groups">${groups.map(g=>`<div><strong>${esc(g.label)}</strong>${badge(g.status)}</div>`).join('')}</div>
      <details><summary>逐项检查与证据 · ${checks.length} 项</summary><ol class="quality-checks">${checks.map(c=>`<li><div class="quality-check-heading"><strong>${esc(c.label)}</strong>${badge(c.status)}</div><p>${esc(c.observation)}</p>${c.evidenceImages?.length?`<small>本次检查附件：${c.evidenceImages.map(n=>`图${esc(n)}`).join('、')}（非上传原图编号）</small>`:''}${c.issueNumbers?.length?`<small>对应下方问题：${c.issueNumbers.map(n=>esc(n)).join('、')}</small>`:''}</li>`).join('')}</ol></details>
      <details><summary>应有文案与模型抄录 · 人工对照</summary><div class="quality-copy"><div><strong>方案要求</strong>${copy.length?`<ul>${copy.map(v=>`<li>${esc(v)}</li>`).join('')}</ul>`:'<p>本页未要求上图文案，请核对意外新增文字。</p>'}</div><div><strong>模型可辨认文字</strong>${observed.length?`<ul>${observed.map(v=>`<li>${esc(v)}</li>`).join('')}</ul>`:'<p>本轮未返回可辨认文字抄录；请查看原图核对。</p>'}</div></div><small>模型抄录可能有误，换行差异单独核对，不作为自动改字依据。</small></details>
      <p>商品对照来源：${evidence.map(r=>`原图${esc(r.originalSourceIndex)} · ${esc(ROLES[r.role]||r.role)}`).join('；')||'尚未记录'}</p>
      ${q.omittedProductSources?.length?`<p>本轮未附带的其他商品来源：${q.omittedProductSources.map(n=>`原图${esc(n)}`).join('、')}；本报告不宣称覆盖所有原图细节。</p>`:''}
      ${q.unrepresentedVariantIds?.length?`<p>这些SKU尚缺本轮对照图片：${q.unrepresentedVariantIds.map(v=>esc(v)).join('、')}</p>`:''}
      ${report.sizeMatchesRequest===false?`<p class="quality-size-warning">返回尺寸 ${(report.actualSize||[]).map(v=>esc(v)).join('×')} 与请求 ${esc(report.expectedSize)} 不一致，请核对节点输出规格。</p>`:''}
    </section>`;
  }
  function renderReviewCards(p){
    const reports=p.renderReviews||[];
    if(!reports.length)return '';
    return `<section class="review-reports"><h2>逐页成图检查</h2><p>检查已保存图片与对应提示词，不触发生图。坐标、文字和差异需人工核对。</p>${[...reports].reverse().map((r,rev)=>`<article class="artifact-card review-card"><div class="page-head"><h3>第${esc(r.page)}页 · ${r.status==='reviewed'?'已检查':r.status==='pending'?'图片仍在生成':'待处理'}</h3><span class="role-chip">${esc(r.issues?.length||0)} 项建议</span></div><p>${esc(r.summary)}</p>${qualityReviewBlock(r,(p.pages||[]).find(row=>row.page===r.page))}${(r.issues||[]).map(i=>`<div class="scope"><strong>${esc(i.title)} · ${esc(i.category)} / ${esc(i.severity)}</strong><p>${esc(i.observation)}</p><p>位置 x/y/w/h：${(i.box||[]).map(v=>esc(Math.round(v*100))+'%').join(' / ')}</p><p>建议：${esc(i.suggestion)}</p></div>`).join('')}${r.status==='reviewed'&&!r.issues?.length?(r.qualityReport?'<p>本轮未返回带定位框的问题条目，请结合分项状态和原图人工核对。</p>':'<p>本次模型未报告明确问题；仍请核对实物与文字。</p>'):''}<small>${esc(r.note||'未修改原图或提示词。')}</small>${r.issues?.length?`<p><button data-review-copy="${reports.length-1-rev}">复制本页局部修改建议</button></p>`:''}</article>`).join('')}</section>`;
  }
  function imageName(p,mainCount){return p.page<=mainCount?`主图${p.page}`:`详情图${p.page-mainCount}`;}
  function promptRecipeCard(p){
    const loaded=Boolean(p.promptRecipeVersion),pages=p.pages||[],count=pages.filter(r=>r.promptRecipe?.version===p.promptRecipeVersion&&loaded).length;
    return `<article class="artifact-card"><div class="section-kicker">PROMPT RECIPE / 逐图提示词配方</div><h2>${loaded?'参考图分工 · 构图边界 · 独立真实感':'提示词配方已准备 · 后端待加载'}</h2><p>${loaded?`当前保存的提示词中 ${count}/${pages.length} 页带有新版配方。历史提示词保留原文和签名，不会自动改写或提交生图。`:'保存工作，用原启动器重启后刷新；历史提示词和图片保留。'}</p><p>先在逐张方案核对主体位置、画面占比、裁切、文字区和标题断行，再编译所选页。新版实际提示词逐张展开商品/人物/风格参考边界、文字白名单与人物真实感；缺少身份参考时不承诺同一模特。</p><small>新编译会形成待采纳的新版本，既有图片保留。配方是执行约束，不代表生成效果已验收；来源观察与用户声称也不是独立测试结果。</small></article>`;
  }
  function promptQualityCard(p){
    if(!p.rendererCompilerVersion)return '<article class="artifact-card"><h2>提示词精编与审校 · 后端待加载</h2><p>已有方案和图片保留；加载新版后台后可查看不改写原文的预览。</p></article>';
    const review=p.promptQualityReview||{},rows=review.pages||[];
    const current=rows.reduce((n,r)=>n+r.currentChars,0),preview=rows.reduce((n,r)=>n+(r.compactChars??r.currentChars),0);
    const issues=rows.flatMap(r=>(r.findings||[]).map(f=>({pages:[r.page],message:f.message}))).concat(review.warnings||[]);
    const missing=rows.filter(r=>(r.findings||[]).some(f=>f.code==='identity_missing')).length;
    const changes=(p.pages||[]).flatMap(r=>(r.compilationChanges||[]).map(c=>({page:r.page,...c})));
    return `<article class="artifact-card"><div class="section-kicker">PROMPT QUALITY / 单一执行文本 · 事实审校</div><h2>减少重复，不删掉画面任务。</h2><p>${rows.length} 页：当前合计 ${current} 字符，精编预览 ${preview} 字符。完整原稿、OCR、设计契约留在后台；精编只发送规范方案和必要规则，不把参考图广告文字再拼进提示词。</p><p>同一人物：${missing?`${missing} 页没有专用身份参考，文字设定不保证同脸；请提供独立人物身份图，不把商品穿搭图自动提升为人脸锚点。`:'按每页已声明的身份来源和裁切分工执行；纯手部图不加载全脸发型描述。'}</p>${issues.length?`<details><summary>逐页与整套对账：${issues.length} 项提示（不自动改写历史页）</summary><ul>${issues.map(x=>`<li>第${esc((x.pages||[]).join('、'))}页：${esc(x.message)}</li>`).join('')}</ul></details>`:'<p>当前文本规则未报告明确问题；仍需人工核对实物与成图。</p>'}<p>重编译使用已保存方案，不调用AI，不提交生图；旧版归档，受影响页需要重新采纳。主标题、副标题和卖点模块保留。</p><label><input id="compiler-repair-labels" type="checkbox"> 同时清理未确认年份/实拍标签，并为跨SKU成分添加已确认颜色范围提示（逐项记录）</label><p><button data-action="prompt-recompile" ${!rows.length?'disabled data-guard-disabled="true"':''}>重编译全部已完成页 · 不提交生图</button></p>${changes.length?`<details><summary>本版标签修正 ${changes.length} 项</summary><ul>${changes.map(c=>`<li>第${esc(c.page)}页：${esc(c.before||'（新增）')} → ${esc(c.after||'（删除）')}；${esc(c.reason)}</li>`).join('')}</ul></details>`:''}<small>这是文本与来源范围审校，不是图片质量评分。旧版提示词不会因查看此卡而改变。</small></article>`;
  }
  // Supporting instructions stay accessible without preceding every artifact
  // with several screens of repeated documentation. This is presentation only.
  function supportingPanels(p,currentTab){
    if(['inspector','market','knowledge'].includes(currentTab))return '';
    const promptTab=['blueprint','pages'].includes(currentTab);
    const review=p.promptQualityReview||{};
    const count=promptTab?(review.pages||[]).reduce((n,r)=>n+(r.findings||[]).length,0)+(review.warnings||[]).length:0;
    return `<details class="context-drawer"><summary><span><strong>设计规则与提示词审校</strong><small>参考图分工 · 配色来源 · ${promptTab?'提示词精编':'执行约束'}</small></span><span class="drawer-count">${count?`${count} 项待核对`:'展开查看'}</span></summary><div class="context-drawer-body">${detailPolicyCard(p)+executionCard(p)+(promptTab?promptRecipeCard(p)+promptQualityCard(p):'')+(currentTab==='blueprint'?visualRhythmCard(p):'')}</div></details>`;
  }
  function compositionBlock(p){
    const c=p.composition;
    if(p.kind==='white')return '<p>构图优先级：纯白底完整单品，无人物、文字或辅助小图。</p>';
    if(!c||!Object.values(c).some(v=>Array.isArray(v)?v.length:v))return '<p class="model-note">历史方案未单列构图字段；沿用原有布局与镜头，不自动修改。</p>';
    const fields=[['主体位置',c.subjectPlacement],['画面占比',c.subjectScale],['取景边界',c.crop],['文案区域',c.textZone],['标题断行',(c.headlineLines||[]).join('\n')]];
    return `<div class="scope"><strong>逐图构图边界 · 不是商品参数</strong><dl class="creative-fields">${fields.filter(([,v])=>v).map(([k,v])=>`<div><dt>${k}</dt><dd style="white-space:pre-line">${esc(v)}</dd></div>`).join('')}</dl></div>`;
  }
  function creativeBrief(p,mainCount,isSelected=false){
    const fields=[['场景',p.scene],['氛围',p.mood],['特效',p.effects],['文案',p.headline||'无上图文案（纯白底商品图）'],
      ['副标题',p.subtitle||'无'],['卖点模块',(p.sellingModules||[]).map(m=>m.title+'：'+m.description).join('\n')||'无'],['配色编号',(p.variantIds||[]).join(' / ')||'待核对'],['版式分区',p.layoutContract?.family||p.layoutFamily||'历史方案'],['辅助文案',(p.labels||[]).join(' / ')||'无'],['卖点',(p.sellingPoints||[]).join(' / ')],
      ['构图 / 镜头',`${p.layout||''} / ${p.shot||''}`],['光照',p.lighting],['动作',p.action],['依据',p.evidence]];
    return `<article class="artifact-card creative-brief"><div class="section-kicker">OUTPUT DESIGN / 生成画面方案 · 总页码 ${p.page}</div><div class="page-head"><h2>${esc(imageName(p,mainCount))}｜${esc(p.title)}</h2><span class="role-chip">${esc(p.role)}</span></div><p class="creative-goal">本图任务：${esc(p.goal)}</p><dl class="creative-fields">${fields.map(([label,value])=>`<div><dt>${label}</dt><dd>${esc(value||'待补充')}</dd></div>`).join('')}</dl>${visualMechanismBlock(p)}${compositionBlock(p)}${knowledgePage(p)}<label><input type="checkbox" data-page-select="${p.page}" aria-label="选择第${p.page}页" ${isSelected?'checked':''}> 选择本方案编译提示词</label></article>`;
  }
  if(typeof module!=='undefined')module.exports={renderSuperseded,esc,pagesInput,missingPages,safeImage,fresh,imageName,creativeBrief,activeStyle,styleCard,detailPolicyCard,pageSources,executionCard,richCopyBlock,executionBinding,renderReviewCards,visualRhythmCard,promptRecipeCard,promptQualityCard,supportingPanels,compositionBlock,visualMechanismBlock,visualMechanismStatus,projectAddress,toolFailureCard,toolEventView,qualityReviewBlock};
  if(typeof document==='undefined')return;
  const $=selector=>document.querySelector(selector);
  let user=null,project=null,projects=[],files=[],previews=[],roles=[],tab='analysis',busy=false,stop=false,pending=null,selected=new Set(),jobResults={},polling=false;
  let renderModels=[],renderModel='',autoReview=true,handledQueues=null;
  const styleEdits=new Map();
  const key=suffix=>'design-robot:'+user.username+':'+suffix;
  function storageGet(k){try{return JSON.parse(localStorage.getItem(k)||'null');}catch(_e){return null;}}
  function store(k,v){try{v===null?localStorage.removeItem(k):localStorage.setItem(k,JSON.stringify(v));}catch(_e){notice('浏览器存储不可用，项目成果仍保存于服务器。');}}
  function notice(message){$('#notice').textContent=message;$('#notice').hidden=!message;}
  async function api(path,payload,method='POST'){
    const opts={method,credentials:'same-origin'};
    if(payload instanceof FormData)opts.body=payload;
    else if(method!=='GET'){opts.headers={'Content-Type':'application/json'};opts.body=JSON.stringify(payload||{});}
    const response=await fetch(path,opts);
    let result;try{result=await response.json();}catch(_e){throw new Error('服务返回格式异常，请检查面板服务版本。');}
    if(!response.ok||result.ok===false){const e=new Error(result.error||'请求尚未完成');e.code=result.errorCode;e.status=response.status;throw e;}
    return result;
  }
  const queueController=typeof RobotRenderQueue!=='undefined'?RobotRenderQueue.create({api,confirm:RobotRenderQueue.dialog,
    get:k=>storageGet(key(k)),set:(k,v)=>store(key(k),v),uuid:()=>crypto.randomUUID()}):null;
  async function queueAction(action,id,numbers=null){
    if(!project||!queueController||!project.renderQueueVersion)throw new Error('整套生图接口待加载，请重启面板后刷新');
    if(['whole','selected','single','redo'].includes(action)&&styleEdits.has(project.sessionId))throw new Error('全局风格有未保存编辑，请先保存或还原，再确认生图');
    if(action==='redo-uncertain'){const result=await queueController.begin(project,numbers,'redo',{retryUncertainJobId:id,model:renderModel});if(result){tab='results';await sync();}return;}
    const result=['whole','selected','single','redo'].includes(action)?await queueController.begin(project,action==='whole'?null:action==='selected'?[...selected]:numbers,action==='redo'?'redo':'missing',{model:renderModel}):
      action==='recover'?await queueController.recover(project):await queueController.control(project,id,action);
    if(result){tab='results';await sync();notice(action==='stop'?'后续提交已停止安排；已发送任务继续保存结果。':'后台队列已同步，已有图片保留。刷新或关闭网页不影响已确认的队列。');}
  }
  function rememberPending(value){pending=value;if(project)store(key('pending:'+project.sessionId),value);}
  function merge(value){
    if(project?.sessionId===value.sessionId&&!value.renderQueueVersion&&project.renderQueueVersion){value.renderQueueVersion=project.renderQueueVersion;value.renderQueues=project.renderQueues;}
    project=value;store(key('active'),value.sessionId);
    if(typeof window!=='undefined'&&window.history?.replaceState&&window.location?.href){
      window.history.replaceState(null,'',projectAddress(value.sessionId,window.location.href));
    }
    if(pending&&pending.sessionId===value.sessionId&&value.revision>pending.revision)rememberPending(null);
    render();
    if(!value.creativePlanVersion)notice('逐张创意方案的新后端待加载。请保存工作，用原启动器重启一次后刷新；当前项目和分析保留。');
  }
  async function history(){projects=(await api(API+'/history')).projects;renderHistory();}
  function renderHistory(){
    $('#history').innerHTML=projects.map(p=>`<button class="project-item ${p.sessionId===project?.sessionId?'active':''}" data-project="${esc(p.sessionId)}"><strong>${esc(p.name)}</strong><small>${p.plannedCount}/${p.totalCount} 页提示词 · ${esc(new Date(p.updated*1000).toLocaleDateString())}</small></button>`).join('')||'<p class="model-note">暂无项目，先创建一份设计简报。</p>';
  }
  function setBusy(value){
    busy=value;document.querySelectorAll('[data-action]').forEach(b=>{b.disabled=(value&&!['sync','stop'].includes(b.dataset.action))||b.dataset.guardDisabled==='true';});
    document.querySelectorAll('[data-project],[data-role],#files,[data-page-select],[data-page-action],[data-queue-action],[data-studio-action],[data-studio-field],[data-studio-upload],[data-global-style],[data-knowledge-action],[data-knowledge-field],[data-knowledge-feedback]').forEach(b=>b.disabled=value||b.dataset.guardDisabled==='true');
    $('#project-status').textContent=value?'工具执行中':project?`${project.blueprint?.pages?.length||project.blueprintPendingCount||0}/${project.totalCount} 方案 · ${project.pages.length} 提示词`:'新项目';
    $('[data-action="stop"]').hidden=!value||!project;
  }
  function list(items,cls=''){return `<ul class="${cls}">${(items||[]).map(v=>`<li>${esc(v)}</li>`).join('')}</ul>`;}
  function empty(message){return `<div class="empty">${esc(message)}</div>`;}
  function renderAnalysis(){
    const report=typeof RobotAnalysisReport!=='undefined'?RobotAnalysisReport.render(project):'';
    const a=project.analysis;if(!a?.summary)return report+empty('机器人还未读取图片。点击“分析图片”，先把商品事实、参考设计和未知信息拆开。');
    return report+`<article class="artifact-card"><div class="section-kicker">OBSERVE / 上传素材的观察报告</div><h2>产品观察与品类诊断</h2><p>这里分析的是输入素材，不是准备生成的主图方案。下一步先看「02 全局风格」，再看「03 逐张创意方案」。</p><button data-action="storyboard">用已有分析生成完整逐张方案 →</button><p>${esc(a.summary)}</p><div class="detail-grid"><div><strong>图中可见的事实</strong>${list(a.facts,'fact')}</div><div><strong>待确认 / 非实测结论</strong>${list(a.unknowns,'unknown')}</div></div><h3>买家疑虑与缺失模块</h3><p>${esc(a.categoryDiagnosis)}</p></article>`+(a.images||[]).map(img=>`<article class="artifact-card"><span class="section-kicker">输入素材 ${img.index} / ${esc(ROLES[img.role]||'待确认用途')}</span><h2>${esc(img.purpose)}</h2>${list(img.observations)}<div class="detail-grid"><div><strong>信息模块与占位</strong>${list((img.modules||[]).map(m=>`${m.name} · ${m.position} · ${m.area}`))}</div><div><strong>逐字可读文字</strong>${img.textInventory?.length?list(img.textInventory):'<p>未识别到可确认的文字</p>'}</div></div><h3>视觉层级</h3><p>${esc(img.hierarchy)}</p><h3>视觉 DNA</h3><p>${esc(img.visualDNA)}</p></article>`).join('');
  }
  function renderStyle(){
    const draft=styleEdits.get(project.sessionId)||project.globalStyleDraft?.globalStyle||activeStyle(project);
    const hints={aesthetic:'例如：日系Fudge/Cluel杂志风，自然采光、Cleanfit审美',colorTone:'背景、文字、强调色分别说明；服装原色仍以商品图为准',mood:'例如：松弛、干练、自信；避免每页同一种情绪强度',person:'成年人年龄段、发型、妆容、肤质、上衣鞋履及身份一致性',mainStrategy:'首屏轮廓 → 关键结构 → 通勤/周末场景 → 有依据的材质 → 疑虑解答 → 选色',detailStrategy:'按疑虑逐项深入；细节图、图解、穿搭和信息页轮换，缺证据处待确认'};
    return `${!project.globalStyleToolsVersion?'<div class="scope">已保存的全局风格可直接查看；AI草案与保存采纳的新后端待加载，请用原启动器重启后刷新。</div>':''}`+styleCard(project)+`<article class="artifact-card global-style-editor"><div class="section-kicker">DRAFT → ADOPT / 草案与采纳分开</div><h2>设定或调整全局风格</h2><p>AI草案不会自动覆盖当前方向。编辑后点击保存采纳；实际改变风格会使旧方案及提示词进入待重排状态，素材和分析保留。</p><div class="style-editor-grid">${Object.entries(STYLE).map(([k,label])=>`<label>${label}<textarea data-global-style="${k}" rows="3" maxlength="1800" placeholder="${esc(hints[k])}">${esc(draft[k]||'')}</textarea></label>`).join('')}</div><div class="page-actions"><button data-action="style-draft">AI 拟定全局风格草案</button><button class="primary" data-action="style-save">保存并采纳全局风格</button><button data-action="style-copy">复制当前全局风格</button><button data-action="style-reset">还原未保存的编辑</button></div>${project.globalStyleDraft?.created?'<p class="unknown">已有AI草案待确认；上方只读卡片才是当前固定方向。</p>':''}<p>改变风格后，在「逐张创意方案」按新方向重排。只是查看全局风格，不会重做已经完成的页面。</p></article>`;
  }
  function renderBlueprint(){
    return (typeof RobotCreativePlanner!=='undefined'?RobotCreativePlanner.render(project):'')+renderBlueprintBody();
  }
  function renderBlueprintBody(){
    const progress=project.storyboardProgress;
    if(progress?.pages)return styleCard(project)+`${progress.styleStale?'<div class="scope error-copy">全局风格已变化。以下是保留的旧方向草案，重新策划后启用新版本。</div>':''}`+`<article class="artifact-card"><h2>逐张方案已保存 ${Object.keys(progress.pages).length}/${project.totalCount} 页</h2><p>本轮尚未完成；已完成记录保留。继续上轮只补缺项页，完成后统一启用新版本。</p><button data-action="retry">继续上轮策划</button>${list(Object.entries(progress.errors||{}).map(([n,e])=>`第${n}页：${e}`))}</article>`+Object.values(progress.pages).sort((a,b)=>a.page-b.page).map(p=>creativeBrief(p,project.mainCount,selected.has(p.page))).join('');
    const b=project.blueprint;if(!b?.pages?.length)return styleCard(project)+`<div class="empty"><h2>下一步：为每张生成图安排独立任务</h2><p>不是继续描述原图，而是设计主图几号、场景、氛围、特效、文案、卖点和镜头光照。</p><button class="primary" data-action="storyboard">生成自主逐张方案</button></div>`;
    const review=b.diversityReview;
    if(b.schemaVersion===2)return `${b.styleStale?'<div class="scope error-copy">全局风格已变化，以下方案保留供对照。请按新方向重排后再编译。</div>':''}<article class="artifact-card"><div class="section-kicker">DIRECTION / 全局风格 · V${project.blueprintVersion}</div><h2>先看清每张画面，再编译生图提示词。</h2><dl class="style-grid">${Object.entries(STYLE).map(([k,label])=>`<div><dt>${label}</dt><dd>${esc(b.globalStyle[k])}</dd></div>`).join('')}</dl><h3>整套叙事</h3><p>${esc(b.narrative)}</p><button data-action="fill">按这些方案编译缺失提示词 →</button></article><article class="artifact-card"><h2>卖点 → 场景 → 视觉证据</h2>${(b.sellingPointExpansion||[]).map(r=>`<div class="scope"><strong>${esc(r.point)}</strong><p>${esc(r.scene)}</p><p>呈现方式：${esc(r.visualProof)}</p><p>分配：第 ${esc(r.pages.join('、'))} 页</p></div>`).join('')}<h3>整套差异化核对</h3><p>${esc(review?.method||'待检查')}</p>${list((review?.warnings||[]).map(w=>`第${w.pages.join('、')}页：${w.reason}`))}${!review?.warnings?.length?'<p>未检出完全相同的布局＋镜头＋动作组合；仍需人工审阅实际效果。</p>':''}</article>`+b.pages.map(p=>creativeBrief(p,project.mainCount,selected.has(p.page))).join('');
    return `<article class="artifact-card"><h2>这是旧版简略分镜</h2><p>已有记录保留。生成新版逐张方案后，再编译对应提示词；更新方向会让旧提示词进入待重写状态。</p><button data-action="storyboard">补全场景、氛围、特效、文案与卖点</button></article><article class="artifact-card"><div class="section-kicker">DIRECTION / 全局风格 · V${project.blueprintVersion}</div><h2>统一的是设计语言，不是同一张构图。</h2><dl class="style-grid">${Object.entries(STYLE).map(([k,label])=>`<div><dt>${label}</dt><dd>${esc(b.globalStyle[k])}</dd></div>`).join('')}</dl><h3>整套叙事</h3><p>${esc(b.narrative)}</p></article><article class="artifact-card"><h2>卖点 → 场景 → 视觉证据</h2>${(b.sellingPointExpansion||[]).map(r=>`<div class="scope"><strong>${esc(r.point)}</strong><p>${esc(r.scene)}</p><p>呈现方式：${esc(r.visualProof)}</p><p>分配：第 ${esc(r.pages.join('、'))} 页</p></div>`).join('')}</article><div class="outline-list">${b.pages.map(p=>`<article class="outline-row"><span class="outline-number">${String(p.page).padStart(2,'0')}</span><div class="outline-body"><strong>${esc(p.title)}</strong><span class="role-chip">${p.section==='main'?'主图':'详情'} · ${esc(p.role)}</span><p>任务：${esc(p.goal)}</p><p>构图：${esc(p.layout)} / ${esc(p.shot)}</p><p>动作：${esc(p.action)}</p><p>依据：${esc(p.evidence)}</p></div><label><input type="checkbox" data-page-select="${p.page}" aria-label="选择第${p.page}页" ${selected.has(p.page)?'checked':''}></label></article>`).join('')}</div>`;
  }
  function renderPages(){
    const rows=project.pages||[];
    return `<div class="canvas-toolbar"><p>${rows.length}/${project.totalCount} 页 · 已确认 ${Object.keys(project.accepted||{}).length} 页</p><button data-action="fill">补齐缺失 / 已过期提示词</button></div>`+(rows.length?rows.map(p=>{
      const current=fresh(project,p),accepted=project.accepted?.[p.page]===p.specHash&&current;
      const activeJob=project.jobs?.some(j=>j.page===p.page&&(!j.jobId||!['success','error','cancelled'].includes(jobResults[j.jobId]?.status)));
      const directQueue=Boolean(project.renderQueueVersion&&queueController),completed=project.jobs?.some(j=>j.page===p.page&&j.specHash===p.specHash&&jobResults[j.jobId]?.status==='success');
      const renderDisabled=directQueue?(!current||Boolean(activeJob)):(!accepted||Boolean(activeJob));
      return `<article class="artifact-card" id="page-${p.page}"><div class="page-head"><label><input type="checkbox" data-page-select="${p.page}" aria-label="选择第${p.page}页" ${selected.has(p.page)?'checked':''}></label><h2>${String(p.page).padStart(2,'0')} · ${esc(p.title)}</h2><span class="status-tag">${!current?'方向已更新，待重写':accepted?'已采纳':'待确认'}</span></div><p><small>${esc(p.role)} / ${esc(p.goal)}</small></p><div class="detail-grid">${[['scene','场景故事'],['mood','氛围'],['effects','特效与卖点关系'],['lighting','场景光照'],['layout','布局'],['shot','镜头与景别']].map(([k,name])=>`<div><strong>${name}</strong><p>${esc(p[k])}</p></div>`).join('')}</div>${richCopyBlock(p)}${visualMechanismBlock(p)}${compositionBlock(p)}${executionBinding(p)}<strong>本页卖点</strong>${list(p.sellingPoints)}<div class="scope"><strong>MUST PRESERVE / 保持</strong>${list(p.mustPreserve)}<strong>ONLY CHANGE / 修改范围</strong>${list(p.onlyChange)}</div>${pageSources(p)}${knowledgePage(p)}<details class="prompt-details"><summary>设计师最终提示词 · 实际提交全文</summary><pre class="final-prompt">${esc(p.resolvedPrompt)}</pre><p class="hash">SHA-256 ${esc(p.promptHash)}</p><button data-page-action="copy" data-page="${p.page}">复制实际提示词</button></details><div class="page-actions"><button data-page-action="revise" data-page="${p.page}">对话修改本页</button><button data-page-action="accept" data-page="${p.page}" data-guard-disabled="${!current}" ${!current?'disabled':''}>${accepted?'重新确认本版':'采纳本页提示词'}</button><button class="primary" data-page-action="render" data-page="${p.page}" data-guard-disabled="${renderDisabled}" ${renderDisabled?'disabled':''}>${activeJob?'已有任务待同步':directQueue?'确认并生成本页':'按本页提示词生图'}</button>${directQueue&&completed?`<button data-page-action="redo" data-page="${p.page}" ${renderDisabled?'disabled data-guard-disabled="true"':''}>重做本页 · 保留原图</button>`:''}</div></article>`;
    }).join(''):empty('先规划整套画面，再选页写出“场景、氛围、特效、文案、卖点”和完整独立提示词。'));
  }
  function renderResults(){
    if(!project.jobs?.length)return renderReviewCards(project)+empty('尚未提交图片生成。机器人对话不触发生图；可在上方确认整套，或在逐张提示词中确认单页生成。');
    const superseded=project.jobs.filter(j=>renderSuperseded(j,project,jobResults));
    const historyBlock=superseded.length?`<details class="scope"><summary>历史失败记录 · ${superseded.length} 页已由后续重做成功替代</summary>${superseded.map(j=>`<p>第${Number(j.page)}页 · 历史提交 ${esc(j.jobId)}；原错误保留供核对计费，不计入本轮失败。${esc(jobResults[j.jobId]?.error||'')}</p>`).join('')}</details>`:'';
    return historyBlock+`<div class="canvas-toolbar"><p>按本页SKU原图与已保存方案检查成图。主动点击会调用读图AI，可能产生分析费用；仅出报告，不提交生图或自动修图。</p><button data-action="review-samples">检查代表3张</button><button data-action="review-selected">检查所选页（至多3张）</button></div>`+renderReviewCards(project)+`<div class="result-grid">${project.jobs.filter(j=>!renderSuperseded(j,project,jobResults)).sort((a,b)=>(Number(a.page)||0)-(Number(b.page)||0)).map(j=>{
      const result=jobResults[j.jobId]||{};
      const uncertain=(project.renderQueues||[]).some(q=>(q.pages||[]).some(r=>r.jobId===j.jobId&&r.status==='needs_attention'))&&!project.jobs.some(r=>r.replacesUncertainJobId===j.jobId);
      const materials=Array.isArray(result.materials)?result.materials:[];
      const urls=materials.map((m,i)=>safeImage(m.previewUrl||m.previewDataUrl||result.previewDataUrls?.[i]||''));
      if(!urls.length&&Array.isArray(result.previewDataUrls))urls.push(...result.previewDataUrls.map(safeImage));
      return `<article class="result-card">${urls.filter(Boolean).map(src=>`<a href="${esc(src)}" target="_blank" rel="noopener"><img src="${esc(src)}" alt="${j.kind==='region-edit'?'局部改图':'第'+j.page+'页'}生成结果"></a>`).join('')}<strong>${j.kind==='region-edit'?'局部改图':'第'+j.page+'页'} · ${esc(result.status||j.status)}</strong><p class="${result.error?'error-copy':''}">${esc(result.error||result.message||(!j.jobId?'提交结果待核实，请同步，不重复生成。':'正在查询任务状态'))}</p><p class="hash">${esc(j.jobId||j.requestId)}<br>提示词 ${esc(j.promptHash?.slice(0,20))}…</p>${uncertain?`<button data-queue-action="redo-uncertain" data-queue-id="${esc(j.jobId)}" data-page="${Number(j.page)}">明确重做第${Number(j.page)}页 · 可能重复计费</button>`:''}${typeof RobotKnowledgeUI!=='undefined'&&RobotKnowledgeUI.feedbackButton?RobotKnowledgeUI.feedbackButton(project,j,result):''}</article>`;
    }).join('')}</div>`;
  }
  function studioContext(){return {get project(){return project;},get busy(){return busy;},api,merge,notice,sync,
    refresh:renderContent,results:()=>{tab='results';renderContent();},
    hasPendingJobs:()=>project.jobs?.some(j=>!j.jobId||!['success','error','cancelled'].includes(jobResults[j.jobId]?.status)),
    tool:(action,extra,message)=>turn(action,[],message,false,extra)};}
  function renderContent(){
    if(!project)return;
    const errors=Object.entries(project.pageErrors||{});
    const warning=errors.length?`<div class="scope error-copy">待补页 ${esc(errors.map(([n])=>n).join('、'))}。其他已完成页面已保留。点击“继续上轮”仅补待完成页。${errors.map(([n,error])=>`<p>第${esc(n)}页：${esc(error)}</p>`).join('')}</div>`:'';
    const rules=tab==='analysis'&&project.rules?.rules?.length?`<article class="artifact-card"><div class="section-kicker">DESIGN KNOWLEDGE / 实际载入的规则</div><h2>设计方法，不是产品事实。</h2><p>${esc(project.rules.source)}</p>${list(project.rules.rules)}</article>`:'';
    const studioTab=['inspector','market'].includes(tab),knowledgeTab=tab==='knowledge';
    const workflow=studioTab?'':`<section class="workflow-banner"><div><strong>素材观察 → 全局风格 → 逐张创意方案 → 最终提示词 → 确认后生图</strong><p>${project.analysis?.summary?'素材已分析，可直接复用；已有完整方案也会复用，只补缺失提示词。':'先读取产品和参考素材。'} 方案 ${project.blueprint?.pages?.length||project.blueprintPendingCount||0}/${project.totalCount} · 提示词 ${project.pages.length}/${project.totalCount}</p><small>断点恢复：字段、文案和已明确来源的引用错误最多自动修复2次；资料待确认或服务故障会保留进度并提示，不自动重发生图。</small></div><button class="primary" data-action="plan-prompts">一键策划并编译提示词</button></section>`;
    $('#content').innerHTML=(knowledgeTab?'':workflow)+warning+(['pages','results'].includes(tab)&&queueController?RobotRenderQueue.panel(project,selected,Boolean(queueController.pending(project)),{models:renderModels,model:renderModel,autoReview}):'')+supportingPanels(project,tab)+(knowledgeTab?(typeof RobotKnowledgeUI!=='undefined'?RobotKnowledgeUI.render(project,user):empty('知识库组件待加载，请刷新页面。')):studioTab&&typeof RobotStudio!=='undefined'?RobotStudio.render(project,tab):({analysis:renderAnalysis,style:renderStyle,blueprint:renderBlueprint,pages:renderPages,results:renderResults}[tab])())+rules;
    if(tab==='inspector'&&typeof RobotStudio!=='undefined')RobotStudio.mount(studioContext());
    document.querySelectorAll('[data-tab]').forEach(b=>{
      const active=b.dataset.tab===tab;b.classList.toggle('active',active);
      if(active)b.setAttribute('aria-current','page');else b.removeAttribute('aria-current');
    });
    if(busy)setBusy(true);
  }
  function render(){
    $('#setup').hidden=Boolean(project);$('#workspace').hidden=!project;
    $('#project-title').textContent=project?.name||'让每一张图，都说对一件事。';
    $('#reference-count').textContent=project?`${project.references.length} 张 · ${project.market} / ${project.language}`:'';
    $('#saved-brief').textContent=project?.requirements||'';
    $('#saved-references').innerHTML=(project?.references||[]).map(r=>`<div class="reference-thumb"><img src="${API}/reference/${encodeURIComponent(project.sessionId)}/${r.index}" alt="参考图${r.index}"><span>图${r.index} · ${esc(ROLES[r.role]||'待确认')}</span></div>`).join('');
    $('#tools').innerHTML=toolJournal(project||{});
    if(project){$('#messages').innerHTML=(project.turns||[]).map(m=>`<article class="${m.role==='user'?'user-message':'assistant-message'}"><span class="message-author">${m.role==='user'?'YOU':'VISUAL DIRECTOR'}</span><p>${esc(m.text)}</p></article>`).join('')||'<article class="assistant-message"><p>已保存设计简报和参考图。可以直接对我说需求，或先点击“分析图片”。</p></article>';}
    renderHistory();renderContent();setBusy(busy);
  }
  async function sync(){
    if(!project){await history();return;}
    const result=await api(API+'/session',{sessionId:project.sessionId});merge(result.project);
    await syncJobs();
    maybeAutoReview();
  }
  // Render batches that finished. Batches already finished when the project
  // opened are never auto-checked, so reopening a project costs nothing.
  function finishedQueues(){
    return (project?.renderQueues||[]).filter(q=>!['queued','running','stopping','waiting_service'].includes(q.status)
      &&!(q.pages||[]).some(r=>['queued','submitting','running'].includes(r.status)));
  }
  function seedHandledQueues(){handledQueues={session:project?.sessionId,ids:new Set(finishedQueues().map(q=>q.id))};}
  async function maybeAutoReview(){
    if(!project)return;
    if(!handledQueues||handledQueues.session!==project.sessionId){seedHandledQueues();return;}
    if(busy)return;  // retried on the next sync
    const fresh=finishedQueues().filter(q=>!handledQueues.ids.has(q.id));
    if(!fresh.length)return;
    fresh.forEach(q=>handledQueues.ids.add(q.id));
    if(!autoReview||!project.renderReviewVersion)return;
    const pages=[...new Set(fresh.flatMap(q=>(q.pages||[]).filter(r=>r.status==='complete'&&!r.reused).map(r=>Number(r.page))))].sort((a,b)=>a-b);
    if(!pages.length)return;
    setBusy(true);
    try{
      for(let i=0;i<pages.length;i+=3){
        tab='results';
        await turn('review_pages',pages.slice(i,i+3),'出图完成后自动检查：只核对这些新成图的商品配色/SKU、逐字文案、人脸与手部和版式；给局部建议，不生图或修改原图。');
      }
      notice('已自动检查新成图：第 '+pages.join('、')+' 页，结果见本页检查报告；有问题的页可单独重做。');
    }catch(e){notice('自动检查未完成：'+e.message+'。成图已保留，可手动点“检查所选页”。');}
    finally{setBusy(false);renderContent();}
  }
  async function openProject(id){
    if(busy)throw new Error('当前工具尚在执行，完成后可切换项目。');
    notice('');selected=new Set();jobResults={};
    const result=await api(API+'/session',{sessionId:id});pending=storageGet(key('pending:'+id));merge(result.project);seedHandledQueues();await syncJobs();
  }
  async function syncJobs(){
    for(const job of project?.jobs||[]){
      if(job.status==='success'&&job.resultSnapshot){jobResults[job.jobId]=job.resultSnapshot;continue;}
      if(!job.jobId||['success','error','cancelled'].includes(jobResults[job.jobId]?.status))continue;
      try{const result=await api('/api/sku-board/ai-image-jobs/'+encodeURIComponent(job.jobId),null,'GET');jobResults[job.jobId]=result;}
      catch(e){jobResults[job.jobId]={status:e.code==='ai_image_job_failed'?'error':'unknown',error:e.message};}
    }
    renderContent();
  }
  function planningRepairPages(saved,query){
    // Only a persisted failure of THIS request proves it is safe to resume.
    // Unknown network outcomes/running jobs must be synced, never resubmitted.
    if(saved.sessionId!==query.sessionId||saved.revision!==query.revision)return [];
    const event=[...(saved.events||[])].reverse().find(e=>e.requestId===query.requestId);
    if(!event||event.status!=='failed'||!['plan_storyboard','write_page_prompts'].includes(event.tool))return [];
    if(event.failureAdvice?.codes?.some(code=>code!=='planning'))return [];
    const checkpoint=saved.storyboardProgress;
    const errors=event.tool==='plan_storyboard'?(checkpoint?.requestId===query.requestId?checkpoint.errors:{}):saved.pageErrors;
    const entries=Object.entries(errors||{}).filter(([n])=>!query.pageNumbers?.length||query.pageNumbers.includes(Number(n)));
    if(!entries.length)return [];
    const repairable=message=>{
      const s=String(message||'');
      // Missing product authority is a human decision, not a formatting issue.
      if(/尚未归属|待确认|未提供|未知|unknown provider|HTTP\s*(?:400|401|402|403|429|5\d\d)|timeout|timed out/i.test(s))return false;
      return /逐字文案与提示词不一致|字段.*(?:类型|长度|需要|最多|缺少)|(?:类型|长度).*字段|逐页提示词格式异常|尚未返回|重复返回相同页码|本页参考图引用与逐页用途冲突|本页商品来源与选定配色不一致|本页卖点依据与选定配色冲突/.test(s);
    };
    return entries.every(([,error])=>repairable(error))?entries.map(([n])=>Number(n)):[];
  }
  async function turn(action,numbers,message,retry=false,extra={}){
    if(!project)throw new Error('请先创建项目并上传图片。');
    if(pending&&!retry)throw new Error('上一轮结果待确认。请先同步，或点击“继续上轮”。');
    const query=retry?pending:{...extra,sessionId:project.sessionId,revision:project.revision,requestId:crypto.randomUUID(),action,pageNumbers:numbers,message};
    if(!query)throw new Error('没有待继续的对话请求。');
    rememberPending(query);
    let repairs=0;
    while(true){
      try{
        const result=await api(API+'/turn',query);merge(result.project);rememberPending(null);break;
      }catch(error){
        let saved;
        try{saved=(await api(API+'/session',{sessionId:query.sessionId})).project;merge(saved);}catch(_syncError){throw error;}
        const failedPages=planningRepairPages(saved,query);
        if(stop||!failedPages.length||repairs>=2){
          if(repairs>=2&&failedPages.length)error.message+=' 自动修复已达2次，已保存的页面保留；请核对具体原因后继续。';
          throw error;
        }
        repairs++;
        notice(`第${failedPages.join('、')}页校验待补，正在自动修复 ${repairs}/2；正确页面已保存，不提交生图。`);
        // The server uses the original request's progress to skip good siblings.
        // Do not change revision, user intent, selected pages or requestId.
        rememberPending(query);
      }
    }
    if(repairs)notice('已自动补齐本轮校验缺项；原有正确页面和图片保留，本次未自动提交生图。');
    $('#message').value='';$('#messages').scrollTop=$('#messages').scrollHeight;await history();
  }
  function selection(){return pagesInput($('#page-numbers').value,project?.totalCount||60);}
  async function createProject(){
    if(!files.length)throw new Error('请先上传产品或参考图片。');
    const form=new FormData();
    const fields={requestId:$('#setup').dataset.requestId||crypto.randomUUID(),name:$('#name').value,
      requirements:$('#requirements').value,market:$('#market').value,language:$('#language').value,
      mainCount:$('#main-count').value,detailCount:$('#detail-count').value,size:$('#size').value,
      referenceBindings:roles.map((role,i)=>({index:i+1,role}))};
    $('#setup').dataset.requestId=fields.requestId;
    Object.entries(fields).forEach(([k,v])=>form.append(k,typeof v==='object'?JSON.stringify(v):v));
    files.forEach((file,i)=>form.append('reference'+i,file));
    const result=await api(API+'/create',form);pending=null;merge(result.project);await history();
    await turn('analyze_images',[],'请先逐张分析上传图片，分清真实商品、参考版式、可见文字和待确认信息。');
  }
  async function pageAction(action,number){
    const page=project.pages.find(p=>p.page===number);if(!page)throw new Error('请先写出本页方案。');
    if(action==='copy'){await navigator.clipboard.writeText(page.resolvedPrompt);notice('已复制本页实际提交提示词。');return;}
    if(action==='revise'){$('#page-numbers').value=String(number);$('#message').value=`只修改第${number}页：`;$('#message').focus();return;}
    if(action==='accept'){
      const result=await api(API+'/accept',{sessionId:project.sessionId,page:number,specHash:page.specHash});merge(result.project);return;
    }
    if(action==='redo'){await queueAction('redo',null,[number]);return;}
    if(action==='render'){
      if(queueController&&project.renderQueueVersion){await queueAction('single',null,[number]);return;}
      if(project.accepted[number]!==page.specHash||!fresh(project,page))throw new Error('请先采纳本页当前版本。');
      if((project.jobs||[]).some(j=>!j.jobId||!['success','error','cancelled'].includes(jobResults[j.jobId]?.status)))throw new Error('已有生成任务待确认，请同步完成后再提交下一张。');
      const query={sessionId:project.sessionId,page:number,specHash:page.specHash,requestId:crypto.randomUUID()};
      store(key('render:'+project.sessionId),query);
      await api(API+'/render',query);store(key('render:'+project.sessionId),null);tab='results';await sync();
    }
  }
  async function act(action){
    if(!user){notice('请先在主面板登录，返回此页刷新后创建项目。');return;}
    if(action==='sync'){await sync();return;}
    if(action==='stop'){stop=true;notice('后续页已停止安排；当前工具仍会完成并保存。');return;}
    if(busy)return;
    if(action==='new'){
      project=null;pending=null;selected=new Set();$('#setup').dataset.requestId='';$('#tools').innerHTML='';
      $('#messages').innerHTML='<article class="assistant-message"><p>新对话从你的产品图片开始。请填写简报，上传素材并指定用途。</p></article>';render();return;
    }
    notice('');stop=false;setBusy(true);
    try{
      if(project&&!project.creativePlanVersion&&['storyboard','plan-prompts','write','fill'].includes(action))throw new Error('逐张创意方案后端待加载。请先用原启动器重启并刷新，原有分析保留；本次未提交策划任务。');
      if(project&&styleEdits.has(project.sessionId)&&['storyboard','rhythm-replan','plan-prompts','write','fill','prompt-recompile'].includes(action))throw new Error('全局风格还有未保存的编辑。请先保存采纳或还原编辑，再策划提示词。');
      if(action==='create')await createProject();
      else if(['style-draft','style-save','style-copy','style-reset'].includes(action)){
        tab='style';
        if(action==='style-reset'){styleEdits.delete(project.sessionId);renderContent();notice('已还原编辑区到保存的草案或当前方向。');}
        else if(action==='style-copy'){
          const style=activeStyle(project);if(!Object.keys(style).length)throw new Error('请先拟定并保存全局风格。');
          await navigator.clipboard.writeText('【全局风格】\n'+Object.entries(STYLE).map(([k,label])=>label+'：'+(style[k]||'')).join('\n'));notice('已复制当前固定的全局风格。');
        }else{
          if(!project.globalStyleToolsVersion)throw new Error('全局风格的新后端待加载。请保存工作并用原启动器重启，再刷新此页。');
          if(action==='style-draft'){
            if(pending)throw new Error('当前还有分批策划待续写。先点“继续上轮”完成，或直接编辑并保存全局风格以重新规划。');
            if(styleEdits.has(project.sessionId))throw new Error('当前有未保存的风格编辑。请先保存采纳或点击“还原未保存的编辑”，再拟定新草案。');
            await turn('plan_global_style',[],$('#message').value||'根据当前产品和已保存分析，拟定完整全局风格草案：明确视觉审美、背景/文字/强调色、情绪、稳定人物身份与主图/详情叙事。共享风格但每张场景、动作、构图不同。');
          }else{
            const globalStyle=Object.fromEntries(Object.keys(STYLE).map(k=>[k,$('[data-global-style="'+k+'"]').value]));
            const result=await api(API+'/style-save',{sessionId:project.sessionId,revision:project.revision,requestId:crypto.randomUUID(),globalStyle});
            styleEdits.delete(project.sessionId);merge(result.project);notice('全局风格已采纳。风格变化时，请按新方向重排旧方案；原商品分析保留。');
          }
        }
      }
      else if(action==='review-samples'||action==='review-selected'){
        if(!project?.renderReviewVersion)throw new Error('成图检查后端待加载，请保存工作并正常重启面板后刷新。');
        const numbers=action==='review-selected'?selection():[];
        if(action==='review-selected'&&!numbers.length)throw new Error('请先选择1–3个已生成页码。');
        tab='results';await turn('review_pages',numbers,'只检查本项目已保存成图与对应方案，核对人脸造型、手部、商品/SKU、逐字文案和版式；给局部建议，不生图或修改原图。');
      }
      else if(action==='prompt-recompile'){
        if(!project.rendererCompilerVersion)throw new Error('精编后台待加载，请先正常加载新版服务。');
        if(pending)throw new Error('当前对话尚未结束，请先同步或继续上轮，再重编译保存方案。');
        const repairLabels=Boolean($('#compiler-repair-labels')?.checked);
        const result=await api(API+'/prompt-recompile',{sessionId:project.sessionId,revision:project.revision,
          requestId:crypto.randomUUID(),pageNumbers:project.pages.map(p=>p.page),repairLabels});
        merge(result.project);tab='pages';renderContent();await history();
        notice('已重编译保存方案，旧版已归档；请核对文案审校和标签变更后重新采纳。本次未调用AI或提交生图。');
      }
      else if(action==='retry'){tab=pending?.action==='plan_storyboard'?'blueprint':tab;await turn(null,null,null,true);}
      else if(action==='analyze-brief'){tab='analysis';await turn('analyze_brief',[],$('#message').value||'补充分析上传图片与卖点：分开说明可见事实、输入主张、买家疑问、来源依据、具体演示场景、参考借鉴边界及待确认信息。只保存补充报告，保留当前方案、提示词与图片。');}
      else if(action==='analyze'){tab='analysis';await turn('analyze_images',[],$('#message').value||'请重新逐张分析图片，核对商品事实、逐字文字与视觉层级。');}
      else if(action==='rhythm-replan'){
        if(!project?.visualRhythmVersion)throw new Error('差异化编排后端待加载，请保存工作并用原启动器重启后刷新。');
        tab='blueprint';await turn('plan_storyboard',[],'复用本项目已保存商品分析和已采纳全局风格，按visualRhythm逐页视觉分配重新策划整套。共享人物、字体和品牌色彩关系，不重复房间、站姿、左文右人和角落小字；结构页用整体定位＋局部放大，动作页用序列，穿搭页用活动与搭配关系，保持商品原色和事实。落实每页场景、氛围、特效、文案、卖点与构图光照，用户明确限制和白底规范优先。本轮只策划方案，不编译或提交生图。');
      }
      else if(action==='creative-draft'){
        if(!project?.creativePlanningVersion||typeof RobotCreativePlanner==='undefined')throw new Error('自主编排后端待加载，请重启后刷新。');
        if(pending)throw new Error('上一轮结果待确认，请先同步或继续上轮，再另存草案。');
        const child=await RobotCreativePlanner.fork(project,{api,get:k=>storageGet(key(k)),set:(k,v)=>store(key(k),v),uuid:()=>crypto.randomUUID()});
        selected=new Set();jobResults={};pending=null;tab='blueprint';merge(child);await sync();await history();
        notice('已打开独立创意草案，原套图保持原样。点击生成自主逐张方案后再策划；当前未调用AI或提交图片。');
      }
      else if(action==='storyboard'){tab='blueprint';await turn('plan_storyboard',[],$('#message').value||'请复用已有商品分析，从每页独立买家问题与可见演示开始，选择最合适的画面，再安排场景、动作、光照、构图与文案。首图、氛围页与收尾页可用一张照片配排版，优先暖光实景（窗光室内、咖啡馆、街道）；详情页多用设计版式（对比分屏、引线标注、定位放大、动作序列、配色陈列），像设计过的日系详情页，而不是一组照片。版面克制留白：标注至多3个、卖点卡至多2个，副标题放底部文案带，色名用目标语言。不编造数据。保持商品事实、人物真实感与人类明确要求，完成整套自主创意方案，不提交生图。');}
      else if(action==='write'){tab='pages';await turn('write_page_prompts',selection().length?selection():[1],$('#message').value||'为选定页面写出具体的独立设计方案和完整生图提示词。');}
      else if(action==='fill'||action==='plan-prompts'){
        if(!project)throw new Error('请先创建项目。');tab='pages';
        if(pending){
          if(pending.sessionId!==project.sessionId||!['analyze_images','plan_storyboard','write_page_prompts'].includes(pending.action))throw new Error('请先点击继续上轮完成当前对话，再继续一键策划。');
          notice('继续已保存的上轮策划；复用原请求编号与已完成阶段，不新建重复任务。');
          await turn(null,null,null,true);
        }
        if(!project.blueprint?.pages?.length||project.blueprint.styleStale||(action==='plan-prompts'&&project.blueprint.schemaVersion!==2)){tab='blueprint';await turn('plan_storyboard',[],$('#message').value||'复用已有素材分析，为每张输出图策划完整场景、氛围、特效、逐字文案、卖点与镜头光照，整套差异化。');}
        if(stop){notice('逐张方案已保存，后续提示词编译已停止。');return;}tab='pages';
        let remaining=missingPages(project);
        while(remaining.length&&!stop){await turn('write_page_prompts',remaining.slice(0,3),'逐字保留已保存逐张方案的场景、氛围、特效、文案与卖点，编译这些页的最终生图提示词；不修改其他已完成页面。');remaining=missingPages(project);}
        if(!remaining.length)notice('本项目逐页提示词已补齐。请核对后确认单页或整套生图。');
      }else if(action==='send'){
        const extra=typeof RobotStudio!=='undefined'&&project?{source:RobotStudio.currentSource(project)}:{};
        await turn('auto',selection(),$('#message').value.trim()||'请说明当前分析结果，以及下一步值得优化的地方。',false,extra);
      }
    }catch(e){notice(e.message);try{await sync();}catch(_err){}}
    finally{setBusy(false);}
  }
  document.addEventListener('click',async event=>{
    const reviewButton=event.target.closest('[data-review-copy]');
    if(reviewButton){
      const r=project?.renderReviews?.[Number(reviewButton.dataset.reviewCopy)];
      if(r){try{await navigator.clipboard.writeText('第'+r.page+'页局部修改建议（保留未涉及内容）：\n'+(r.issues||[]).map(i=>i.title+'：'+i.suggestion).join('\n'));notice('已复制建议；请先核对问题，再在诊断与改图中选择需要修改的区域。');}catch(e){notice(e.message);}}
      return;
    }
    const studioButton=event.target.closest('[data-studio-action]');
    if(studioButton&&typeof RobotStudio!=='undefined'&&!busy){
      notice('');setBusy(true);try{await RobotStudio.action(studioButton,studioContext());}catch(e){notice(e.message);try{await sync();}catch(_err){}}finally{setBusy(false);}return;
    }
    const feedback=event.target.closest('[data-knowledge-feedback]');
    if(feedback){
      if(busy||feedback.disabled||typeof RobotKnowledgeUI==='undefined')return;
      try{RobotKnowledgeUI.prepareFeedback(project,Number(feedback.dataset.knowledgeFeedback),feedback.dataset.feedbackSpec);
        tab='knowledge';renderContent();notice('已准备本页复盘草稿。请填写人工观察，再点击整理到待审核区；此操作尚未保存或提交生图。');
      }catch(e){notice(e.message);}return;
    }
    const knowledgeButton=event.target.closest('[data-knowledge-action]');
    if(knowledgeButton){
      if(busy||knowledgeButton.disabled||typeof RobotKnowledgeUI==='undefined')return;
      notice('');setBusy(true);
      try{await RobotKnowledgeUI.act(project,user,knowledgeButton.dataset.knowledgeAction,{api,merge,notice,
        read:s=>storageGet(key(s)),write:(s,v)=>store(key(s),v),uuid:()=>crypto.randomUUID()});}
      catch(e){notice(e.message);try{await sync();}catch(_err){}}
      finally{setBusy(false);}return;
    }
    const projectButton=event.target.closest('[data-project]');
    if(projectButton){try{await openProject(projectButton.dataset.project);}catch(e){notice(e.message);}return;}
    const queueButton=event.target.closest('[data-queue-action]');
    if(queueButton&&!busy&&!queueButton.disabled){setBusy(true);try{await queueAction(queueButton.dataset.queueAction,queueButton.dataset.queueId,queueButton.dataset.page?[Number(queueButton.dataset.page)]:null);}catch(e){notice(e.message);try{await sync();}catch(_err){}}finally{setBusy(false);renderContent();}return;}
    const view=event.target.closest('[data-tab]');if(view){tab=view.dataset.tab;renderContent();return;}
    const button=event.target.closest('[data-action]');if(button){await act(button.dataset.action);return;}
    const pageButton=event.target.closest('[data-page-action]');
    if(pageButton&&!busy){setBusy(true);try{await pageAction(pageButton.dataset.pageAction,Number(pageButton.dataset.page));}catch(e){notice(e.message);try{await sync();}catch(_err){}}finally{setBusy(false);renderContent();}}
  });
  function knowledgeField(event){
    if(!project||!event.target.matches('[data-knowledge-field]')||typeof RobotKnowledgeUI==='undefined')return;
    const input=event.target;
    RobotKnowledgeUI.field(project,input.dataset.knowledgeField,input.type==='checkbox'?input.checked:input.value);
    const check=$('[data-knowledge-field="humanReviewed"]');if(check)check.checked=RobotKnowledgeUI.draft(project).humanReviewed;
  }
  // A result image whose file is gone (cleaned by the old retention policy) says so
  // plainly instead of showing a broken icon next to a "success" record.
  document.addEventListener('error',event=>{
    const img=event.target;
    if(!(img instanceof HTMLImageElement)||!img.closest('.result-card'))return;
    const note=document.createElement('p');note.className='error-copy expired-image';
    note.textContent='图片文件已不存在（旧版保留期到期被自动清理），记录仍保留；需要的话请对这一页重做。';
    (img.closest('a')||img).replaceWith(note);
  },true);
  document.addEventListener('change',event=>{
    knowledgeField(event);
    if(event.target.matches('[data-studio-field]')&&typeof RobotStudio!=='undefined')RobotStudio.field(event.target.dataset.studioField,event.target.value);
    if(event.target.matches('[data-studio-upload]')&&typeof RobotStudio!=='undefined'&&!busy){
      const file=event.target.files[0];setBusy(true);RobotStudio.upload(file,studioContext()).catch(e=>notice(e.message)).finally(()=>setBusy(false));
    }
    if(event.target.matches('[data-global-style]')){const draft=styleEdits.get(project.sessionId)||{...(project.globalStyleDraft?.globalStyle||activeStyle(project))};draft[event.target.dataset.globalStyle]=event.target.value;styleEdits.set(project.sessionId,draft);}
    if(event.target.matches('[data-role]'))roles[Number(event.target.dataset.role)]=event.target.value;
    if(event.target.matches('[data-render-model]')){renderModel=event.target.value;if(user)store(key('render-model'),renderModel||null);}
    if(event.target.matches('[data-auto-review]')){autoReview=event.target.checked;if(user)store(key('auto-review'),autoReview);}
    if(event.target.matches('[data-page-select]')){
      const n=Number(event.target.dataset.pageSelect);event.target.checked?selected.add(n):selected.delete(n);
      $('#page-numbers').value=[...selected].join(', ');
      if(['pages','results'].includes(tab))renderContent();
    }
  });
  document.addEventListener('input',event=>{knowledgeField(event);if(event.target.matches('[data-global-style]')&&project){const draft=styleEdits.get(project.sessionId)||{...(project.globalStyleDraft?.globalStyle||activeStyle(project))};draft[event.target.dataset.globalStyle]=event.target.value;styleEdits.set(project.sessionId,draft);}if(event.target.matches('[data-studio-field]')&&typeof RobotStudio!=='undefined')RobotStudio.field(event.target.dataset.studioField,event.target.value);});
  $('#files').addEventListener('change',()=>{
    const incoming=[...$('#files').files];
    if(incoming.length>16||incoming.some(f=>f.size>20*1024*1024||!['image/png','image/jpeg','image/webp'].includes(f.type))){notice('请选择1–16张PNG/JPG/WEBP，每张20MB以内。');return;}
    previews.forEach(url=>URL.revokeObjectURL(url));files=incoming;roles=files.map(()=> 'auto');previews=files.map(file=>URL.createObjectURL(file));
    $('#setup').dataset.requestId='';
    $('#upload-preview').innerHTML=files.map((file,i)=>`<div class="reference-thumb"><img src="${previews[i]}" alt="图${i+1}"><span>图${i+1} · ${esc(file.name)}</span><select data-role="${i}" aria-label="图${i+1}用途">${Object.entries(ROLES).map(([k,v])=>`<option value="${k}">${v}</option>`).join('')}</select></div>`).join('');
  });
  $('#message').addEventListener('keydown',event=>{if(event.key==='Enter'&&(event.ctrlKey||event.metaKey)){event.preventDefault();act('send');}});
  async function init(){
    try{
      const auth=await api('/api/sku-board/session',null,'GET');user=auth.user;
      if(!user){notice('请先在主面板登录，再返回刷新机器人工作台。');return;}
      $('#identity').textContent=(user.name||user.username)+' / '+user.role;
      await history();const requested=new URLSearchParams(location.search).get('session');
      const active=requested||storageGet(key('active'));
      if(requested&&!/^VR-[a-f0-9]{24}$/.test(requested))throw new Error('项目编号格式异常');
      if(active)await openProject(active);
      try{await api(API+'/capabilities');}catch(e){if(e.status===404)notice('诊断、选区编辑与实时搜索的新接口待加载。请保存当前工作，用原启动器重启一次服务后刷新。');}
      try{const result=await api('/api/sku-board/ai-director-settings',null,'GET');const d=result.director||result.aiDirector||result.settings||{};$('#model-note').textContent=`导演模型：${d.model||'面板已配置模型'} · ${d.visionEnabled===false?'图片发送未开启':'读图由配置节点执行'}。独立机器人，非固定34页模板。`;}catch(_e){}
      // Same upstream image-model catalog as the main panel; listing never submits a job.
      renderModel=storageGet(key('render-model'))||'';autoReview=storageGet(key('auto-review'))!==false;
      try{const result=await api('/api/sku-board/ai-image-models',null,'GET');renderModels=Array.isArray(result.catalog?.models)?result.catalog.models:[];if(project)renderContent();}catch(_e){}
    }catch(e){notice(e.status===404?'机器人接口尚未加载。请用原启动器重启面板服务后刷新本页。':e.message);}
  }
  setInterval(async()=>{
    if(!project||polling)return;
    const active=busy||(queueController&&RobotRenderQueue.active(project))||(project.events||[]).some(e=>e.status==='running')||(project.jobs||[]).some(j=>j.jobId&&!['success','error','cancelled'].includes(jobResults[j.jobId]?.status));
    if(!active)return;polling=true;
    try{await sync();}catch(_e){}finally{polling=false;}
  },5000);
  init();
})();
