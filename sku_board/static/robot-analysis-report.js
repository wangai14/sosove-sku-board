/* Supplementary interpretation only. Loading this view performs no model calls. */
const RobotAnalysisReport=(()=>{
  const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const rows=v=>Array.isArray(v)?v.filter(x=>x&&typeof x==='object'&&!Array.isArray(x)):[];
  const strings=v=>Array.isArray(v)?v.filter(x=>typeof x==='string'&&x):[];
  const list=v=>strings(v).length?`<ul>${strings(v).map(t=>`<li>${esc(t)}</li>`).join('')}</ul>`:'<p class="unknown">待补充</p>';
  const fields=pairs=>`<dl class="analysis-report-fields">${pairs.filter(([,v])=>typeof v==='string'&&v).map(([k,v])=>`<div><dt>${esc(k)}</dt><dd>${esc(v)}</dd></div>`).join('')}</dl>`;
  const sources=v=>Array.isArray(v)?v.filter(n=>Number.isInteger(n)&&n>0).map(n=>'原图 '+n).join(' · '):'';
  const facts=v=>Array.isArray(v)?v.filter(n=>Number.isInteger(n)&&n>0).map(n=>'事实 #'+n).join(' · '):'';
  function render(project){
    const report=project.designAnalysisReport||{};
    const status=report.status||'missing';
    const labels={ready:'补充设计解读',partial:'部分解读待补充',stale:'来源或简报已变化',missing:'尚未生成补充解读'};
    const fresh=['ready','partial'].includes(status);
    const data=fresh&&report.interpretation&&typeof report.interpretation==='object'?report.interpretation:{};
    const loaded=Boolean(project.analysisReportVersion);
    const head=`<article class="artifact-card analysis-report"><div class="section-kicker">IMAGE + BRIEF / 图片与卖点的设计解读</div><h2>${labels[status]||labels.missing}</h2><p>${esc(report.boundary||'图片事实与AI设计建议分开呈现。补充分析保留现有方案和图片，新建议供下一轮策划参考。')}</p><div class="page-actions"><button data-action="analyze-brief" ${loaded?'':'disabled'}>补充分析报告</button><span>${loaded?'仅调用分析模型；保留现有方案和图片，不提交生图。':'后端待加载，请用原启动器重启后刷新。'}</span></div>`;
    if(!fresh)return head+`<p class="unknown">${status==='stale'?'旧报告暂不作为新策划上下文；已有方案和图片继续保留。':'下方仍可查看已有素材观察。点击补充分析报告后，再展示卖点、买家疑问及视觉建议。'}</p></article>`;
    const points=rows(data.sellingPointInsights),scenes=rows(data.sceneIdeas),lessons=rows(data.referenceLessons),conflicts=rows(data.conflicts);
    const basis={visible:'关联可见特征，非性能实测',user:'输入卖点，仍按现有证据范围使用',proposal:'设计提议',unverified:'依据待确认'};
    return head+fields([['简报理解',data.briefSummary]])+
      `<div class="detail-grid"><div><h3>原始可见事实</h3>${list(report.facts)}</div><div><h3>原始待确认信息</h3>${list(report.unknowns)}</div></div><h3>买家需求 / 设计假设</h3>${list(data.audienceInsights)}</article>`+
      (points.length?`<article class="artifact-card analysis-report"><h2>卖点如何变成画面</h2><p>每项均为设计解读；索引关联原始观察，不替代实测。</p>${points.map(p=>`<section class="analysis-report-item"><h3>${esc(p.point)}</h3><p class="unknown">${esc(basis[p.basis]||basis.unverified)} · ${esc([facts(p.factIndexes),sources(p.sourceIndexes)].filter(Boolean).join(' · '))}</p>${fields([['买家疑问',p.buyerQuestion],['具体场景',p.scene],['画面演示',p.demonstration],['文案方向',p.copyAngle]])}</section>`).join('')}</article>`:'')+
      (scenes.length?`<article class="artifact-card analysis-report"><h2>可选场景与构图建议</h2><p>这是后续创作备选，不会自动替换已保存逐页方案。</p>${scenes.map(p=>`<section class="analysis-report-item">${fields([['场景',p.scene],['动作',p.action],['商品入镜依据',p.featureInFrame],['构图关系',p.composition],['新增信息',p.whyDifferent]])}</section>`).join('')}</article>`:'')+
      (lessons.length?`<article class="artifact-card analysis-report"><h2>参考图借鉴边界</h2>${lessons.map(p=>`<section class="analysis-report-item"><p>${esc(sources(p.sourceIndexes))}</p>${fields([['借鉴',p.borrow],['排除',p.avoid]])}</section>`).join('')}</article>`:'')+
      (conflicts.length?`<article class="artifact-card analysis-report"><h2>输入冲突与核实建议</h2>${conflicts.map(p=>`<section class="analysis-report-item"><p>${esc(sources(p.sourceIndexes))}</p>${fields([['输入信息',p.input],['可见依据 / 证据缺口',p.visibleEvidence],['建议',p.suggestion]])}</section>`).join('')}</article>`:'')+
      `<article class="artifact-card analysis-report"><h2>下一轮提示词建议</h2>${fields(Object.entries({mainVisual:'主体焦点',sceneAction:'动作与商品响应',typography:'文案层级',lighting:'光照',consistency:'一致性边界'}).map(([k,label])=>[label,(data.promptGuidance||{})[k]]))}<h3>待补资料</h3>${list(data.missingInputs)}${strings(data.warnings).length?`<h3>报告提示</h3>${list(data.warnings)}`:''}</article>`;
  }
  return {render};
})();
if(typeof module!=='undefined')module.exports=RobotAnalysisReport;
