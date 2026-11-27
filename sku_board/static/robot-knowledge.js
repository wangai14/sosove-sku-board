/* Curated design memory: no model calls, automatic approval or image submission. */
((root)=>{
  'use strict';
  const VERSION='robot-obsidian-review-v1',API='/api/sku-board/design-robot/';
  const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const TYPES={design_rule:'设计规则',category_guide:'品类经验',lesson:'失败 / 修正经验',approved_case:'已验收案例'};
  const CATEGORIES={apparel:'服饰通用',trousers:'裤装',tops:'上装',dress:'连衣裙',jumpsuit:'连体裤',outerwear:'外套',skirt:'半身裙',general:'通用设计'};
  const SLOTS={all:'所有文字设计页',hero:'首屏',info:'基础信息',pain:'痛点',solution:'解决方案',benefit:'核心卖点',comparison:'对照',structure:'结构',details:'细节',depth:'卖点深入',material:'面料',styling:'搭配',season:'季节',lifestyle:'生活场景',colors:'选色',trust:'信任',care:'洗护',specification:'尺码'};
  const drafts=new Map();
  function draft(p){
    if(!drafts.has(p.sessionId))drafts.set(p.sessionId,{archivePages:'',evaluation:'',archiveId:'',type:'design_rule',title:'',body:'',category:'apparel',market:['JP','KR','US','EU','CN'].includes(p.market)?p.market:'general',slot:'all',humanReviewed:false});
    const d=drafts.get(p.sessionId),archives=p.knowledgeWorkflow?.archives||[];
    if(!archives.some(a=>a.id===d.archiveId&&a.status==='pending'))d.archiveId=archives.filter(a=>a.status==='pending').at(-1)?.id||'';
    return d;
  }
  function field(p,name,value){
    if(!Object.hasOwn(draft(p),name))return;
    draft(p)[name]=name==='humanReviewed'?value===true:String(value);
    if(name!=='humanReviewed'&&['title','body','category','market','slot','type','archiveId'].includes(name))draft(p).humanReviewed=false;
  }
  function archivePages(p,value){
    const rows=String(value||'').trim()?String(value).trim().split(/[,，\s]+/).map(Number):[];
    if(rows.length>3||new Set(rows).size!==rows.length||rows.some(n=>!Number.isInteger(n)||!(p.pages||[]).some(row=>row.page===n)))throw new Error('归档请选择至多3个已保存提示词的页码；留空只整理产品与项目概要。');
    return rows;
  }
  function requestRecord(p,kind,payload,ctx){
    const key='knowledge-request:'+p.sessionId+':'+kind;
    const signature=JSON.stringify({payload,revision:p.revision,pages:(payload.pageNumbers||[]).map(n=>p.pages.find(r=>r.page===n)?.specHash)});
    const old=ctx.read(key);if(old?.signature===signature)return old.payload;
    const query={sessionId:p.sessionId,...payload,requestId:ctx.uuid()};ctx.write(key,{signature,payload:query});return query;
  }
  function sources(report,label){
    if(!report?.version)return `<section class="knowledge-sources"><h3>${label}</h3><p>本项目尚无知识快照；历史方案保留。</p></section>`;
    const rows=report.sources||[];
    const state={ready:'专用目录可读',disabled:'未启用',unavailable:'目录暂未就绪'}[report.status]||'状态待核对';
    return `<section class="knowledge-sources"><h3>${label}</h3><p>${state} · 本快照引用 ${rows.length} 条方法 · 扫描 ${Number(report.scannedFiles)||0} 篇 · 待审核 ${Number(report.pendingFiles)||0} 篇${report.truncated?' · 达到扫描上限，请整理归档':''}</p>${rows.length?`<ul>${rows.map(s=>`<li><strong>${esc(s.title)}</strong><small>${esc(s.path)} · V${esc(s.version)} · ${esc(s.hash?.slice(0,12))}</small></li>`).join('')}</ul><details><summary>逐页来源对应</summary>${(report.pageSources||[]).filter(p=>p.sourceIds?.length).map(p=>`<p>第${esc(p.page)}页：${p.sourceIds.map(id=>esc(rows.find(s=>s.id===id)?.title||id)).join(' / ')}</p>`).join('')}</details>`:'<p>本快照没有匹配的方法；使用内置设计规则，不把待审核记录当作依据。</p>'}<p class="hash">快照 ${esc(report.fingerprint||'待建立')}</p></section>`;
  }
  function options(rows,value){return Object.entries(rows).map(([id,name])=>`<option value="${esc(id)}" ${id===value?'selected':''}>${esc(name)}</option>`).join('');}
  function pageCard(page){
    const t=page.knowledgeProvenance;
    if(t?.version!=='robot-knowledge-trace-v1')return '<div class="scope knowledge-page"><strong>本页知识来源</strong><p>历史页未记录逐页知识传入凭据；原提示词保留，下一轮知识不补写到本页。</p></div>';
    const rows=t.sources||[],skip={text_free:'白底 / 无字商品页不载入编辑型设计方法。',no_match:'本页没有匹配的已审核方法，使用内置规则。',disabled:'本轮未启用知识库。',unavailable:'本轮专用目录未就绪。'};
    return `<details class="scope knowledge-page"><summary>本页知识来源 · ${rows.length} 条 · ${t.stage==='plan_storyboard'?'逐张策划':'提示词编写'}上下文</summary><p>以下为实际传入的设计方法，不是逐条采纳或成图质量的证明。当前商品事实仍以素材分析和已确认资料为准。</p>${rows.length?`<ul>${rows.map(s=>`<li><strong>${esc(s.title)}</strong><p>${(t.matches||[]).find(m=>m.id===s.id)?.reasons?.map(esc).join('；')||'历史快照未记录匹配原因'}</p><small>${esc(s.path)} · V${esc(s.version)} · ${esc(s.hash?.slice(0,12))}</small></li>`).join('')}</ul>`:`<p>${skip[t.skipReason]||'本页没有记录到适用方法。'}</p>`}<small class="hash">固定快照 ${esc(t.fingerprint)}</small></details>`;
  }
  function prepareFeedback(p,number,specHash){
    const row=(p.pages||[]).find(r=>r.page===number&&r.specHash===specHash);
    if(!row)throw new Error('本页版本已变化，请同步后再记录复盘。');
    const d=draft(p);
    const pages=archivePages(p,d.archivePages);
    if(!pages.includes(number))pages.push(number);
    if(pages.length>3)throw new Error('当前已有3页待归档，请先在知识库保存或调整选取页码。');
    d.archivePages=pages.join(', ');
    if(!d.evaluation.trim()){
      const review=[...(p.renderReviews||[])].reverse().find(r=>r.status==='reviewed'&&r.page===number&&r.specHash===row.specHash&&r.promptHash===row.promptHash);
      d.evaluation=`第${number}页｜${row.title||''}\n保留的方法：\n需要调整的画面 / 文案：\n商品与SKU核对：\n人物 / 手部 / 材质核对：\n本页与整套的差异：\n适用条件与禁用情境：\n人工验收结论：待填写${review?'\n模型检查摘要（待人工核对）：'+String(review.summary||'').slice(0,500):''}`;
    }
  }
  function feedbackButton(p,job,result){
    const row=(p.pages||[]).find(r=>r.page===job.page&&r.specHash===job.specHash&&r.promptHash===job.promptHash);
    if(!row||result.status!=='success')return '';
    return `<button data-knowledge-feedback="${row.page}" data-feedback-spec="${esc(row.specHash)}">记录这张成图的复盘</button>`;
  }
  function render(p,user={}){
    const w=p.knowledgeWorkflow||{},loaded=w.version===VERSION,d=draft(p),ready=loaded&&w.status==='ready';
    const reviewer=['admin','designer'].includes(user.role),archives=w.archives||[];
    const canArchive=ready&&['admin','designer','ops','selection'].includes(user.role);
    const canReview=ready&&reviewer&&archives.some(a=>a.status==='pending');
    return `<article class="artifact-card knowledge-intro"><div class="section-kicker">CURATED MEMORY / OBSIDIAN</div><h2>${loaded?'设计经验，先归档再审核。':'知识库入口已准备 · 后端待加载'}</h2><p>${loaded?'面板保留产品、方案、图片与任务；Obsidian沉淀可读档案和设计方法。只读取已经配置的“生图策划知识库”，不扫描整座笔记库。':'请保存工作，用原启动器重启面板后刷新。本页没有导出、重新策划或提交生图。'}</p><ol class="knowledge-steps"><li><b>整理草稿</b><span>产品档案 + 项目复盘 + 至多3页提示词</span></li><li><b>人工提炼</b><span>核对成图，另存可复用规则或经验</span></li><li><b>新策划引用</b><span>按市场、品类与版位检索并固定快照</span></li></ol><p>待审核草稿、商品参数与原始图片不进入通用方法检索。当前方案固定使用原快照；刷新知识仅准备下一次主动策划，旧提示词与已生成图片保持原样。</p><button data-knowledge-action="refresh" data-guard-disabled="${!ready}" ${!ready?'disabled':''}>刷新下一轮可用知识</button></article>
      <article class="artifact-card">${sources(p.knowledgeReport,'当前已保存方案的固定快照')}${sources(w.nextPlanReport,'下一次新策划准备的快照')}</article>
      <article class="artifact-card knowledge-export"><div class="section-kicker">01 / PENDING ARCHIVE</div><h2>把本项目整理到待审核区</h2><p>写入 07-待审核。只读取已保存的项目字段，不导出密钥、运行日志或图片文件；每次至多3页，重复请求复用同一份记录，保留人工修改的笔记。</p><label>选取提示词页码（可留空）<input data-knowledge-field="archivePages" value="${esc(d.archivePages)}" placeholder="例如 1, 2, 26" maxlength="30"></label><label>人工观察 / 待核对项<textarea data-knowledge-field="evaluation" rows="3" maxlength="2400" placeholder="例如：保留版式方法，腰头与SKU颜色仍需逐图核对；不要填写凭证。">${esc(d.evaluation)}</textarea></label><button data-knowledge-action="archive" data-guard-disabled="${!canArchive}" ${!canArchive?'disabled':''}>整理为待审核草稿 · 不调用AI</button>${archives.length?`<details open><summary>本项目归档 ${archives.length} 份（最近20份）</summary>${[...archives].reverse().map(a=>`<div class="scope"><b>${esc(a.id)}</b> · ${a.status==='pending'?'待人工审核':'部分写入待继续'} · 页码 ${esc(a.pageNumbers?.join('、')||'仅概要')}<p>${a.hasSuccessfulImage?'归档时已核对到对应成图；质量待人工验收。':'未核对到对应成功成图；不标为优秀案例。'}</p><ul>${(a.notes||[]).map(n=>`<li class="hash">${esc(n.path)}</li>`).join('')}</ul></div>`).join('')}</details>`:''}</article>
      <article class="artifact-card knowledge-review"><div class="section-kicker">02 / HUMAN REVIEW</div><h2>审核后另存为设计方法</h2><p>原始产品档案与提示词仍是待审核草稿。这里只保存你确认过的方法，不复制某款服装的成分、测试数字、评分或认证。优秀案例另需对应成功成图与人工验收。</p>${!reviewer?'<p>管理员或设计账号可提交方法审核；其他可归档账号先记录观察。</p>':''}<div class="knowledge-form"><label class="span-2">来源归档<select data-knowledge-field="archiveId"><option value="">先归档当前项目</option>${archives.filter(a=>a.status==='pending').map(a=>`<option value="${esc(a.id)}" ${a.id===d.archiveId?'selected':''}>${esc(a.id)} · 页 ${esc(a.pageNumbers?.join('、')||'概要')}</option>`).join('')}</select></label><label>方法类型<select data-knowledge-field="type">${options(TYPES,d.type)}</select></label><label>适用市场<select data-knowledge-field="market">${options({JP:'日本',KR:'韩国',US:'美国',EU:'欧洲',CN:'中国',general:'跨市场通用'},d.market)}</select></label><label>适用品类<select data-knowledge-field="category">${options(CATEGORIES,d.category)}</select></label><label>适用版位<select data-knowledge-field="slot">${options(SLOTS,d.slot)}</select></label><label class="span-2">规则标题<input data-knowledge-field="title" maxlength="160" value="${esc(d.title)}" placeholder="例如：结构页采用整体定位 + 单处微距"></label><label class="span-2">可复用方法与边界<textarea data-knowledge-field="body" rows="5" maxlength="4000" placeholder="写明适用情境、版式 / 光线方法、验收要点，以及哪些产品事实应重新核对。">${esc(d.body)}</textarea></label></div><label class="knowledge-confirm"><input type="checkbox" data-knowledge-field="humanReviewed" ${d.humanReviewed?'checked':''}> 我已人工查看来源与成图（如有），确认此处只保存设计方法，商品事实不跨产品复用。</label><button class="primary" data-knowledge-action="review" data-guard-disabled="${!canReview}" ${!canReview?'disabled':''}>确认审核并另存方法</button><p>审核不自动重排或重画；只准备下一次策划的候选知识。</p>${w.approvals?.length?`<h3>本项目审核记录</h3><ul>${w.approvals.map(a=>`<li>${esc(a.title)} · ${esc(TYPES[a.type]||a.type)}<small class="hash">${esc(a.path)}</small></li>`).join('')}</ul>`:''}</article>`;
  }
  async function act(p,user,action,ctx){
    if(p?.knowledgeWorkflow?.version!==VERSION)throw new Error('知识库后端待加载，请保存工作并用原启动器正常重启后刷新。');
    if(p.knowledgeWorkflow.status!=='ready')throw new Error('专用知识目录尚未就绪，请核对本地 Obsidian 设置。');
    const d=draft(p);let query;
    if(action==='refresh')query={sessionId:p.sessionId};
    else if(action==='archive'){
      query=requestRecord(p,'archive',{pageNumbers:archivePages(p,d.archivePages),evaluation:d.evaluation},ctx);
    }else if(action==='review'){
      if(!['admin','designer'].includes(user.role))throw new Error('当前账号可先记录观察，方法审核由管理员或设计确认。');
      if(!d.humanReviewed)throw new Error('请先人工核对，再勾选审核确认。');
      if(!d.archiveId||!d.title.trim()||!d.body.trim())throw new Error('请选择来源归档并填写规则标题和可复用方法。');
      query=requestRecord(p,'review',{archiveId:d.archiveId,type:d.type,title:d.title,body:d.body,market:d.market,category:d.category,slots:[d.slot],humanReviewed:true},ctx);
    }else throw new Error('知识库操作异常');
    const result=await ctx.api(API+'knowledge-'+action,query);
    if(result.archive)d.archiveId=result.archive.id;
    ctx.merge(result.project);
    ctx.notice(action==='archive'?'已整理到待审核区；尚未作为通用设计方法。':action==='review'?'已另存审核方法；原草稿保留，下一次主动策划可引用。':'已准备下一轮知识快照；当前方案与提示词保持不变。');
  }
  const api={VERSION,render,field,draft,archivePages,requestRecord,sources,act,pageCard,prepareFeedback,feedbackButton};
  if(typeof module!=='undefined')module.exports=api;else root.RobotKnowledgeUI=api;
})(globalThis);
