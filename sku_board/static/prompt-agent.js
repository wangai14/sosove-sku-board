/* Apparel prompt robot. Chat/proposals and explicit image submission stay separate. */
const PromptAgent = (() => {
  const runtime=new Map();
  const esc=v=>String(v??'').replace(/[&<>"']/g,s=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[s]));
  const active=c=>c?.suiteKey==='jp-landing-page-25';
  const data=c=>(c.promptAgent ||= {draft:'请分析当前产品图，给出全局风格，再策划所选图片。每张写清场景、氛围、光线、特效、日文文案和完整生图提示词。',targets:'1-3',selected:[],jobs:[]});
  const busy=c=>Boolean(runtime.get(c?.id));
  function parsePages(value) {
    const out=new Set();
    for(const part of String(value||'').replace(/，/g,',').split(',')) {
      if(!part.trim())continue;
      const match=part.trim().match(/^(\d+)(?:\s*-\s*(\d+))?$/);
      if(!match)throw new Error('页码示例：1-3,16；范围为1–34');
      const first=Number(match[1]),last=Number(match[2]||first);
      if(first<1||last>34||last<first)throw new Error('页码范围为1–34');
      for(let n=first;n<=last;n++)out.add(n);
    }
    return [...out].sort((a,b)=>a-b);
  }
  function merge(c,state) {
    const d=data(c),jobs=new Map((d.jobs||[]).map(j=>[j.jobId,j]));
    for(const j of state.jobs||[])jobs.set(j.jobId,{...j,...jobs.get(j.jobId)});
    d.state=state;d.jobs=[...jobs.values()];
    d.selected=(d.selected||[]).filter(n=>(state.pages||[]).some(p=>p.page===n));
  }
  function archivePayload(c) {
    const s=data(c).state||{};
    return {suiteKey:c.suiteKey,title:`机器人策划 · ${c.title||'服装套图'}`.slice(0,160),
      evaluation:data(c).evaluation||'',analysis:{visualAnalysis:s.analysis?.productSummary||'',
        narrative:s.globalStyle?.mainStrategy||'',typeRules:s.globalStyle?.aesthetic||''},knowledge:s.knowledgeReport,
      pages:(s.pages||[]).map(p=>({page:p.page,title:p.title,headline:p.headline,
        scene:[p.scene,p.mood,p.lighting,p.effects].join('\n'),prompt:p.resolvedPrompt}))};
  }
  function safeImage(value) {
    const s=String(value||'');
    return /^(?:https:\/\/|http:\/\/(?:127\.0\.0\.1|localhost)(?::\d+)?\/|\/(?!\/)|data:image\/(?:png|jpeg|webp);base64,)/i.test(s)?s:'';
  }
  function render(c) {
    if(!active(c))return '';
    const d=data(c),s=d.state||{},r=runtime.get(c.id),locked=Boolean(r)||['planning','generating'].includes(c.status);
    const disabled=locked?'disabled':'',pages=s.pages||[],selected=new Set(d.selected||[]);
    const accepted=pages.filter(p=>s.accepted?.[p.page]===p.specHash).length;
    const readySelected=pages.filter(p=>selected.has(p.page)&&s.accepted?.[p.page]===p.specHash);
    const pending=(d.jobs||[]).filter(j=>!['success','error','cancelled'].includes(j.status));
    const styleLabels={aesthetic:'视觉风格',colorTone:'色调',mood:'基调',person:'人物设定',mainStrategy:'主图策略',detailStrategy:'详情策略'};
    return `<section class="prompt-agent" aria-label="图片分析与提示词机器人">
      <header class="pa-heading"><div><span class="pa-eyebrow">VISUAL DIRECTOR · CHAT</span><h3>图片分析与提示词机器人</h3><p>看图分析 → 全局风格 → 独立页面提案 → 采纳提示词 → 逐张生图</p></div><span>${pages.length}/34 页策划 · ${accepted} 页已采纳</span></header>
      <p class="pa-note">复用上方上传的参考图与已配置 AI 导演。角色以参考图用途为准；分析和文案是待核对提案，不等于产品实测。聊天不触发生图。</p>
      <p class="pa-note">机器人方案请使用本区的「按已采纳提示词生成所选页」。下方原有方案不会被自动替换，旧任务与图片仍保留。</p>
      <div class="pa-columns"><div class="pa-conversation"><div class="pa-transcript" aria-label="导演对话记录">${(s.turns||[]).length?(s.turns||[]).map(t=>`<article class="pa-message ${t.role==='user'?'pa-user':'pa-assistant'}"><strong>${t.role==='user'?'你':'视觉导演'}</strong><p>${esc(t.text)}</p>${t.pages?.length?`<small>本轮范围：${t.pages.map(Number).join('、')}</small>`:''}</article>`).join(''):'<div class="pa-empty">上传产品图后，可先问「请分析这些图片」，或指定第1–3页策划。后续输入修改意见，并在页码框指定要修改的页面。</div>'}</div>
      <label>对导演说<textarea data-prompt-agent-field="draft" maxlength="6000" rows="4" ${disabled}>${esc(d.draft||'')}</textarea></label>
      <label>目标页码 <input data-prompt-agent-field="targets" value="${esc(d.targets||'1-3')}" placeholder="1-3,16" ${disabled}></label>
      <div class="pa-actions"><button type="button" data-prompt-agent-action="consult" ${disabled}>仅分析 / 咨询</button><button type="button" data-prompt-agent-action="send" ${disabled}>策划 / 修改所选页</button><button type="button" data-prompt-agent-action="plan-missing" ${disabled}>策划缺失页</button></div>
      <p class="pa-note">每轮最多3页，完成一轮即保存；策划全部缺失页会分轮调用导演，不提交图片。</p>
      ${d.pendingChat?`<p class="pa-warning">上一轮回复待确认；可同步记录或继续同一请求，避免重复策划。</p><button type="button" data-prompt-agent-action="retry-chat" ${disabled}>继续上次请求</button>`:''}
      <div class="pa-actions"><button type="button" data-prompt-agent-action="sync" ${disabled}>同步对话与生图任务</button><button type="button" data-prompt-agent-action="new-session" ${disabled}>新建机器人会话</button></div>
      ${d.history?.length?`<label>历史机器人会话<select data-prompt-agent-field="historySession" ${disabled}><option value="">选择历史会话</option>${d.history.map(id=>`<option value="${esc(id)}" ${d.historySession===id?'selected':''}>${esc(id)}</option>`).join('')}</select></label><button type="button" data-prompt-agent-action="restore-session" ${disabled}>打开历史会话</button>`:''}
      </div><div class="pa-brief"><h4>产品分析</h4><p>${esc(s.analysis?.productSummary||'等待图片导演分析')}</p><ul>${(s.analysis?.visualDetails||[]).map(t=>`<li>${esc(t)}</li>`).join('')}</ul>${s.analysis?.unknowns?.length?`<details><summary>待确认资料</summary><ul>${s.analysis.unknowns.map(t=>`<li>${esc(t)}</li>`).join('')}</ul></details>`:''}${s.analysis?.referenceAnalysis?.length?`<details><summary>逐图用途 · 采纳前请核对</summary><ul>${s.analysis.referenceAnalysis.map(r=>`<li>图${Number(r.index)}：${esc(r.role)} · ${r.source==='selected'?'上传时选定':'AI提案，待你核对'}</li>`).join('')}</ul></details>`:''}<h4>全局风格</h4><dl>${Object.entries(styleLabels).map(([k,label])=>`<div><dt>${label}</dt><dd>${esc(s.globalStyle?.[k]||'待策划')}</dd></div>`).join('')}</dl><p class="pa-note">Obsidian：本会话已提供 ${s.knowledgeReport?.sources?.length||0} 条参考；${esc((s.knowledgeReport?.fingerprint||'未记录快照').slice(0,12))}。${s.styleChanged?'本轮更新了全局风格；其他页仍保留各自原提示词，需逐页复核一致性。':''}</p></div></div>
      ${r?`<p class="pa-progress" role="status">${esc(r.message||'正在处理…')}</p><button type="button" data-prompt-agent-action="stop-next">停止后续提交</button>`:''}
      ${d.error?`<p class="pa-warning" role="alert">${esc(d.error)}</p>`:''}
      <div class="pa-toolbar"><strong>逐页提案 · ${pages.length} 页</strong><div class="pa-actions"><button type="button" data-prompt-agent-action="select-all" ${disabled||!pages.length?'disabled':''}>全选已策划页</button><button type="button" data-prompt-agent-action="accept" ${disabled||!selected.size?'disabled':''}>采纳所选提示词</button><button type="button" data-prompt-agent-action="render" ${disabled||!readySelected.length||readySelected.length!==selected.size?'disabled':''}>按已采纳提示词生成所选页</button></div></div>
      <p class="pa-note">生图使用任务当前模型 ${esc(c.model||'待选')} · ${esc(c.size||'1500x2000')}。先采纳再提交；每页一张，不在聊天中隐式生成。停止后续提交不撤销已经提交的图片。</p>
      <div class="pa-pages">${pages.map(p=>`<details class="pa-page" ${selected.has(p.page)?'open':''}><summary><input type="checkbox" aria-label="选择第${p.page}页" data-prompt-agent-select="${p.page}" ${selected.has(p.page)?'checked':''} ${disabled}><span>第${p.page}页 · ${esc(p.title)}</span><small>${s.accepted?.[p.page]===p.specHash?'已采纳':'待采纳'}</small></summary><p class="pa-slot">${esc(p.slotName)} · ${p.section==='main'?'轮播':'详情'}</p><dl>${[['任务',p.goal],['场景',p.scene],['氛围',p.mood],['光线',p.lighting],['特效',p.effects],['文案',p.headline||'无'],['辅助文案',(p.labels||[]).join(' / ')],['卖点',(p.sellingPoints||[]).join(' / ')]].map(([k,v])=>`<div><dt>${k}</dt><dd>${esc(v)}</dd></div>`).join('')}</dl><label>实际提交生图的完整提示词<textarea readonly rows="8" aria-label="第${p.page}页完整生图提示词">${esc(p.resolvedPrompt)}</textarea></label><small>版本 ${esc(p.specHash.slice(0,12))} · Prompt ${esc(p.promptHash.slice(0,12))}</small><button type="button" data-prompt-agent-action="copy" data-prompt-agent-page="${p.page}">复制本页提示词</button></details>`).join('')}</div>
      ${(d.jobs||[]).length?`<div class="pa-outputs"><h4>机器人生图记录 · ${pending.length} 张待同步</h4>${d.jobs.map(j=>`<article><strong>第${Number(j.page)}页 · ${esc(j.status||'待同步')}</strong><small>${esc(j.jobId||'提交待确认')} · ${esc((j.specHash||'').slice(0,12))}</small>${(j.materials||[]).map(m=>safeImage(m.previewUrl)?`<img src="${esc(safeImage(m.previewUrl))}" loading="lazy" alt="第${Number(j.page)}页机器人生成结果">`:'').join('')}${j.error?`<p>${esc(j.error)}</p>`:''}</article>`).join('')}</div>`:''}
      ${pages.length?`<label>人工复盘<textarea data-prompt-agent-field="evaluation" rows="2" maxlength="2400" ${disabled}>${esc(d.evaluation||'')}</textarea></label><button type="button" data-prompt-agent-action="archive" ${disabled}>归档机器人方案到 Obsidian · 待评审</button>`:''}
      ${d.archive?.path?`<p role="status">待评审归档：${esc(d.archive.path)}</p>`:''}
    </section>`;
  }
  function input(c,field,value) {
    if(['draft','targets','evaluation','historySession'].includes(field))data(c)[field]=String(value).slice(0,field==='targets'?120:field==='evaluation'?2400:field==='historySession'?80:6000);
  }
  function select(c,page,checked) {
    const selected=new Set(data(c).selected||[]);checked?selected.add(page):selected.delete(page);data(c).selected=[...selected];
  }
  function form(c,ctx,fields) {
    const refs=ctx.references(c);
    if(!refs.length||refs.length>16)throw new Error('请在上方附上当前任务的1–16张参考图；刷新后请重新上传原图');
    const f=new FormData();
    for(const [k,v] of Object.entries(fields))if(v!==undefined)f.append(k,typeof v==='object'?JSON.stringify(v):String(v));
    f.append('referenceBindings',JSON.stringify(ctx.bindings(refs)));
    refs.forEach((r,i)=>f.append(`reference${i}`,r.file,r.name||r.file.name));
    return f;
  }
  async function sync(c,ctx,poll=true) {
    const d=data(c),id=d.state?.sessionId,requestId=d.pendingChat?.requestId;
    if(!id&&!requestId)return;
    const result=await ctx.api('/api/sku-board/prompt-agent/session',{method:'POST',body:JSON.stringify({sessionId:id,requestId})});
    merge(c,result.agent);
    if(d.pendingChat&&result.agent.revision>d.pendingChat.revision)delete d.pendingChat;
    ctx.refresh();
    if(poll)for(const job of (d.jobs||[]).filter(j=>j.jobId&&!['success','error','cancelled'].includes(j.status)))await pollJob(c,ctx,job);
  }
  async function pollJob(c,ctx,job) {
    try {
      const result=await ctx.waitJob({pending:true,jobId:job.jobId},{onPending:message=>{
        const r=runtime.get(c.id);if(r)r.message=`第${job.page}页：${message}`;ctx.refresh();}});
      job.status='success';job.error='';
      job.materials=(result.materials||[]).map((m,i)=>({...m,previewUrl:m.previewUrl||m.previewDataUrl||result.previewDataUrls?.[i]||''}));
    } catch(error) {
      job.status=error.code==='ai_image_job_failed'?'error':'unknown';job.error=error.message;throw error;
    } finally {ctx.refresh();}
  }
  async function turn(c,ctx,pages,retry=false) {
    const d=data(c);
    if(d.pendingChat&&!retry)throw new Error('上一轮回复待确认，请先同步记录或继续上次请求');
    const request=retry?d.pendingChat:{requestId:crypto.randomUUID(),sessionId:d.state?.sessionId,
      revision:d.state?.revision||0,message:d.draft||'请按当前资料策划这些页。',pageNumbers:pages,
      requirements:ctx.requirements(c)};
    d.pendingChat=request;ctx.refresh();
    const response=await ctx.api('/api/sku-board/prompt-agent/chat',{method:'POST',body:form(c,ctx,request)});
    merge(c,response.agent);delete d.pendingChat;
    d.selected=[...pages];ctx.refresh();
  }
  async function action(c,kind,ctx,page=0) {
    if(!active(c))return;
    const d=data(c);
    if(kind==='stop-next'){const r=runtime.get(c.id);if(r){r.stop=true;r.message='已停止后续提交；当前请求仍在处理并保留结果';ctx.refresh();}return;}
    if(kind==='copy'){const p=d.state?.pages?.find(p=>p.page===page);if(p)await ctx.copy(p.resolvedPrompt);return;}
    if(busy(c)||!ctx.canStart(c))throw new Error('请先等待当前策划或生图任务结束');
    if(kind==='select-all'){d.selected=(d.state?.pages||[]).map(p=>p.page);ctx.refresh();return;}
    if(kind==='new-session'){
      d.history=[...(d.history||[]),d.state?.sessionId].filter(Boolean).slice(-10);
      delete d.state;delete d.pendingChat;d.selected=[];d.error='';ctx.refresh();return;
    }
    const r={message:'正在处理…',stop:false};runtime.set(c.id,r);d.error='';ctx.refresh();
    try {
      if(['consult','send','retry-chat','plan-missing'].includes(kind)) {
        if(kind==='retry-chat'){if(d.pendingChat)await turn(c,ctx,d.pendingChat.pageNumbers,true);return;}
        let targets=kind==='consult'?[]:kind==='plan-missing'?Array.from({length:34},(_,i)=>i+1).filter(n=>!d.state?.pages?.some(p=>p.page===n)):parsePages(d.targets);
        if(kind==='send'&&(!targets.length||targets.length>3))throw new Error('本轮请选择1–3页；整套请点「策划缺失页」');
        if(kind==='plan-missing'&&!targets.length){r.message='34页提案已齐全；修改时指定目标页码';return;}
        const batches=kind==='consult'?[[]]:Array.from({length:Math.ceil(targets.length/3)},(_,i)=>targets.slice(i*3,i*3+3));
        for(const batch of batches){if(r.stop)break;r.message=batch.length?`导演正在策划第${batch.join('、')}页`:'导演正在分析图片并回复';ctx.refresh();await turn(c,ctx,batch);}
      } else if(kind==='sync')await sync(c,ctx);
      else if(kind==='restore-session'){
        if(!d.history?.includes(d.historySession))throw new Error('请选择保存的历史会话');
        const result=await ctx.api('/api/sku-board/prompt-agent/session',{method:'POST',body:JSON.stringify({sessionId:d.historySession})});
        if(d.state?.sessionId)d.history=[...new Set([...d.history,d.state.sessionId])].slice(-10);
        merge(c,result.agent);delete d.pendingChat;d.selected=[];
      }
      else if(kind==='accept') {
        const pages=(d.state?.pages||[]).filter(p=>d.selected?.includes(p.page)).map(p=>({page:p.page,specHash:p.specHash}));
        const result=await ctx.api('/api/sku-board/prompt-agent/accept',{method:'POST',body:JSON.stringify({sessionId:d.state?.sessionId,pages})});merge(c,result.agent);
      } else if(kind==='render') {
        const pages=(d.state?.pages||[]).filter(p=>d.selected?.includes(p.page));
        if(!pages.length||pages.some(p=>d.state.accepted?.[p.page]!==p.specHash))throw new Error('先采纳所有所选页的当前提示词');
        if((d.jobs||[]).some(j=>!['success','error','cancelled'].includes(j.status)))throw new Error('有结果待同步，请先同步已有任务，避免重复提交');
        for(const p of pages) {
          if(r.stop)break;
          r.message=`正在按已采纳提示词生成第${p.page}页`;ctx.refresh();
          const fields={sessionId:d.state.sessionId,page:p.page,specHash:p.specHash,requestId:crypto.randomUUID(),
            model:c.model,size:c.size,quality:c.quality};
          const result=await ctx.api('/api/sku-board/prompt-agent/render',{method:'POST',body:form(c,ctx,fields)});
          const job={page:p.page,specHash:p.specHash,promptHash:p.promptHash,jobId:result.jobId,status:'queued'};
          d.jobs.push(job);ctx.refresh();await pollJob(c,ctx,job);
        }
      } else if(kind==='archive') {
        const result=await ctx.api('/api/sku-board/obsidian-knowledge-archive',{method:'POST',body:JSON.stringify(archivePayload(c))});d.archive=result.archive;
      }
    } catch(error) {
      d.error=error.message;
      // Fetch only a saved checkpoint after a lost chat response, never resubmit.
      if(d.pendingChat){
        try{await sync(c,ctx,false);}catch(_error){}
        if(error.status===400)delete d.pendingChat;
      }
      throw error;
    } finally {runtime.delete(c.id);ctx.refresh();}
  }
  return {active,busy,render,parsePages,input,select,action,merge,archivePayload};
})();
if(typeof module!=='undefined')module.exports=PromptAgent;
