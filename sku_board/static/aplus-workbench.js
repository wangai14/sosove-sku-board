(function(root,factory){const api=factory();if(typeof module==='object')module.exports=api;else root.AplusWorkbench=api;})(typeof window!=='undefined'?window:this,function(){
  'use strict';
  const version='aplus-workbench-v1',planVersion='amazon-aplus-v9-module-workbench';
  const kinds={hero:'产品横幅',benefit:'单一卖点',construction:'结构细节',material:'材质微距',lifestyle:'生活场景',sku:'颜色与款式',specification:'规格选择',care:'使用维护',close:'产品收尾'};
  const keys=Object.keys(kinds),zones={left:'左侧留白',right:'右侧留白',top:'顶部留白',bottom:'底部留白'};
  const html=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const active=c=>c?.suiteKey==='amazon-jp-aplus-9';
  function normalize(v={}){
    const out={version,referenceMode:v?.referenceMode==='textDesign'?'textDesign':'productCopy',language:v?.language==='en'?'en':'ja',styleNotes:String(v?.styleNotes||'').slice(0,1200),pages:{}};
    keys.forEach((kind,i)=>{const n=String(i+1),r=v?.pages?.[n]||{};out.pages[n]={enabled:r.enabled!==false,kind:kinds[r.kind]?r.kind:kind,textZone:zones[r.textZone]?r.textZone:kind==='sku'?'bottom':'left'};
      if(out.pages[n].kind==='sku'&&['left','right'].includes(out.pages[n].textZone))out.pages[n].textZone='bottom';
      for(const [key,limit] of Object.entries({goal:600,scene:900,headline:160,subtitle:220,labels:720,references:160}))out.pages[n][key]=String(r[key]||'').trim().slice(0,limit);
    });return out;
  }
  const settingsKey=c=>JSON.stringify(normalize(c.aplusWorkbench));
  const enabled=c=>Object.entries(normalize(c.aplusWorkbench).pages).filter(([,r])=>r.enabled).map(([n])=>Number(n));
  function forkSeed(c,conversations=[]){
    const parent=conversations.find(p=>p.id===c.sourcePromptTask);
    const source=parent||c;const page=source.suitePages?.find(p=>Number(p.page)===Number(c.sourcePromptPage))||source.suitePages?.[0]||{};
    const facts=c.productFacts||page.renderProductConstruction||page.aplus?.productDesign||page.productIdentityContract||page.writtenProductIdentity||source.productFacts||'';
    const points=[...new Set((source.suitePages||[]).map(p=>p.sourcePointVerbatim).filter(Boolean))];
    const direct=Boolean(c.verbatimPrompt||c.sourcePromptText||(c.suiteKey&&c.suiteKey!=='amazon-jp-aplus-9'));
    const intent=direct?[facts,...points.map((point,i)=>`売りポイント${i+1}. ${point}`)].filter(Boolean).join('\n\n'):c.userIntent||facts;
    return {title:'新的 Amazon A+ 模块任务',userIntent:intent,prompt:'',compiledIntent:'',productSku:c.productSku||'',productFacts:facts,
      mode:c.referenceImages?.length?'edit':'text',templateKey:'main',suiteKey:'',suiteCount:0,suitePlanVersion:'',
      referenceImages:(source.referenceImages?.some(r=>r.file)?source.referenceImages:c.referenceImages||[]).map(r=>({...r})),model:c.model,size:'970x600',quality:'high',
      aplusSourceTask:c.id,verbatimPrompt:false,promptManuallyEdited:false,
      aplusWorkbench:normalize({referenceMode:(source.jp25Workbench?.referenceMode||c.aplusWorkbench?.referenceMode)==='textDesign'?'textDesign':'productCopy'})};
  }
  function preflight(c){
    const cfg=normalize(c.aplusWorkbench),refs=(c.referenceImages||[]).filter(r=>r.file);
    const product=refs.filter(r=>r.role==='product'),unknown=refs.filter(r=>!r.role||r.role==='auto');
    const problem=!enabled(c).length?'至少启用一个模块':cfg.referenceMode==='productCopy'&&!product.length&&!unknown.length?'真实商品模式缺少商品原图；人物照不能代替商品图':'';
    return {problem,products:product.length,unknown:unknown.length,references:refs.length,textDesign:cfg.referenceMode==='textDesign'};
  }
  function save(c,container){
    const cfg=normalize(c.aplusWorkbench);
    container?.querySelectorAll('[data-aplus-field]').forEach(el=>{const target=el.dataset.aplusPage?cfg.pages[el.dataset.aplusPage]:cfg;if(!target)return;
      target[el.dataset.aplusField]=el.type==='checkbox'?el.checked:el.value;});
    const next=normalize(cfg);if(JSON.stringify(next)!==settingsKey(c))c.suitePlanSignature='';c.aplusWorkbench=next;
    return next;
  }
  const ready=(c,p)=>Boolean(p?.aplus?.enabled&&p.aplus.prompt?.startsWith('Create ')&&c.aplusPlannedSettings===settingsKey(c));
  const current=(c,m)=>Boolean(m?.aplusPlanKey&&m.aplusPlanKey===c.director?.aplusPlanKey&&c.aplusPlannedSettings===settingsKey(c));
  function remaining(c){return enabled(c).filter(n=>!(c.materials||[]).some(m=>Number(m.suitePage)===n&&current(c,m)));}
  function samples(c){const list=enabled(c),cfg=normalize(c.aplusWorkbench),result=[];
    for(const group of [['hero'],['sku'],['construction','material'],keys])for(const n of list){if(group.includes(cfg.pages[n].kind)&&!result.includes(n)){result.push(n);break;}if(result.length===3)break;}
    return result.slice(0,3);
  }
  function promptText(c,p){return ready(c,p)?p.aplus.prompt+'\n\n实际上图文案：\n'+[p.aplus.copy.headline,p.aplus.copy.subtitle,...p.aplus.copy.labels].filter(Boolean).join('\n'):'';}
  function exportPrompts(c){return (c.suitePages||[]).filter(p=>enabled(c).includes(p.page)).map(p=>{const s=promptText(c,p);return s?`模块 ${p.page} · ${p.role}\n\n${s}`:'';}).filter(Boolean).join('\n\n'+'='.repeat(50)+'\n\n');}
  function render(c){if(!active(c))return '';const cfg=normalize(c.aplusWorkbench),busy=['planning','generating'].includes(c.status),disabled=busy?'disabled':'',inputs=preflight(c);
    const input=(field,label,n='',rows=2)=>`<label>${label}<textarea data-aplus-field="${field}" ${n?`data-aplus-page="${n}"`:''} maxlength="${field==='styleNotes'?1200:field==='scene'?900:field==='goal'?600:field==='labels'?720:field==='subtitle'?220:160}" rows="${rows}" ${disabled}>${html((n?cfg.pages[n]:cfg)[field])}</textarea></label>`;
    const options=(items,value)=>Object.entries(items).map(([k,v])=>`<option value="${k}" ${k===value?'selected':''}>${v}</option>`).join('');
    const count=enabled(c).length,done=count-remaining(c).length;
    return `<section class="jp25-workbench aplus-workbench" data-aplus-workbench>
      <div class="jp25-heading"><div><small>AMAZON A+ MODULE WORKBENCH</small><h3>A+ 模块素材工作台</h3></div><span>${done}/${count} 张当前方案成图</span></div>
      <p class="jp25-help">9个可编辑候选位，按商品资料启用所需模块。这里导出970×600横图素材；发布时对应Amazon实际模块选择。旧任务和旧图保留。</p>
      <div class="jp25-actions">${[['plan','只做方案'],['sample','先试 3 张'],['remaining','继续剩余'],['all','生成全部启用模块'],['export','导出提示词']].map(([a,l])=>`<button type="button" class="${a==='sample'?'primary-btn':'ghost-btn'}" data-aplus-action="${a}" ${disabled}>${l}</button>`).join('')}</div>
      <div class="jp25-fields"><label>参考图用途<select data-aplus-field="referenceMode" ${disabled}>${options({productCopy:'真实商品原图 · 保留原款',textDesign:'商品按文字设计 · 参考人物与风格'},cfg.referenceMode)}</select></label>
      <label>上图文案语言<select data-aplus-field="language" ${disabled}>${options({ja:'日文',en:'英语'},cfg.language)}</select></label>${input('styleNotes','整套视觉方向')}</div>
      <p class="jp25-help">${inputs.textDesign?'文字设计模式：商品由本任务文字定义，人物照片仅控制脸型和发型。':`真实商品模式：明确商品图 ${inputs.products} 张，待识别 ${inputs.unknown} 张。`}${inputs.problem?' '+html(inputs.problem):''}</p>
      ${c.director?.aplusPlanKey?`<details><summary>商品资料与待核实信息</summary><div class="jp25-facts"><div><strong>本任务商品</strong><p>${html(c.director.productSummary||'')}</p></div><div><strong>已提供的事实</strong><p>${html((c.director.factAudit?.provided||[]).map(r=>typeof r==='string'?r:r.claim||JSON.stringify(r)).join('；'))}</p></div><div><strong>待核实 · 不直接写成宣传承诺</strong><p>${html((c.director.factAudit?.inferred||[]).map(r=>typeof r==='string'?r:r.claim||JSON.stringify(r)).join('；')||'没有额外推断')}</p></div></div></details>`:''}
      <details ${c.suitePages?.length?'':'open'}><summary>模块选择与逐页方案 · 已启用 ${count}/9</summary><div class="jp25-plan-list">${keys.map((_,i)=>{const n=i+1,r=cfg.pages[n],p=c.suitePages?.find(p=>p.page===n),a=p?.aplus;return `<details class="jp25-page"><summary><b>${String(n).padStart(2,'0')}</b><span><strong>${html(kinds[r.kind])}</strong><small>${r.enabled?'已启用':'未启用'}${a?.enabled?' · 有完整摄影稿':''}</small></span></summary>
        <div class="jp25-fields"><label><input type="checkbox" data-aplus-field="enabled" data-aplus-page="${n}" ${r.enabled?'checked':''} ${disabled}> 启用本页</label><label>本页用途<select data-aplus-field="kind" data-aplus-page="${n}" ${disabled}>${options(kinds,r.kind)}</select></label><label>文字区域<select data-aplus-field="textZone" data-aplus-page="${n}" ${disabled}>${options(r.kind==='sku'?{top:zones.top,bottom:zones.bottom}:zones,r.textZone)}</select></label></div>
        ${p?`<section class="jp25-storyboard"><strong>本页画面安排</strong><p>${html(p.focus)}</p><p>${html(p.composition)}</p><p>${html(p.scene)}</p></section>`:''}
        ${a?.enabled?`<section class="jp25-print-copy"><strong>实际印在图上的文字</strong><p>${html([a.copy.headline,a.copy.subtitle,...a.copy.labels].filter(Boolean).join(' · '))}</p><small>摄影底图不生成文字，真实字体在预留区域排版。</small></section><div class="aplus-sources">${a.references.map(index=>{const ref=c.referenceImages?.[index-1];return `<figure>${ref?.previewDataUrl?`<img src="${html(ref.previewDataUrl)}" alt="原图 ${index}">`:''}<figcaption>原图 ${index} · ${html(ref?.role||'已分配参考')}</figcaption></figure>`;}).join('')||'<p>本页按文字设计，无需人物原图。</p>'}</div>`:''}
        <div class="jp25-fields">${input('goal','本页要讲清什么（留空由导演拟定）',n)}${input('scene','指定场景或取景（留空由导演拟定）',n)}${input('references','指定原图编号，空格分隔；留空由导演分配',n,1)}${input('headline','逐字指定主标题（可选）',n)}${input('subtitle','逐字指定副标题（可选）',n)}${input('labels','逐字指定短标签／SKU名称，每行一条（可选）',n)}</div>
        ${a?.enabled?`<details><summary>完整摄影提示词</summary><pre>${html(promptText(c,p)||'设置已变化，请先重新策划。')}</pre></details>`:''}</details>`;}).join('')}</div></details>
      <div class="jp25-actions"><button type="button" class="ghost-btn" data-aplus-action="save" ${disabled}>保存调整</button></div>
      ${c.director?.aplusPlanKey?`<p class="jp25-help">方案模型：${html(c.director.model)} · 已返回 ${c.suitePages?.filter(p=>p.aplus?.enabled).length||0} 页完整稿。${c.aplusPlannedSettings!==settingsKey(c)?'设置已修改，需要重新策划。':'成图质量以实际试样为准。'}</p>`:''}
      ${c.aplusHistory?.length?`<details><summary>保留的旧方案成图 · ${c.aplusHistory.length} 个版本</summary>${c.aplusHistory.map(h=>`<div class="aplus-sources">${h.materials.map(m=>`<figure><a href="${html(m.previewUrl||m.previewDataUrl||'')}" target="_blank" rel="noopener"><img src="${html(m.previewUrl||m.previewDataUrl||'')}" alt="旧方案模块 ${Number(m.suitePage)||''}"></a><figcaption>旧方案模块 ${Number(m.suitePage)||''}</figcaption></figure>`).join('')}</div>`).join('')}</details>`:''}
    </section>`;
  }
  return {version,planVersion,kinds,normalize,active,settingsKey,enabled,forkSeed,preflight,save,ready,current,remaining,samples,promptText,exportPrompts,render};
});
