/* Original image panel -> independent visual robot -> immutable render ticket.
 * Planning has no image side effects. A user generation action adopts each spec.
 */
const RobotSuiteBridge = (() => {
  const API='/api/sku-board/design-robot', VERSION='robot-main-panel-v1';
  const queues=new WeakMap();
  const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const uuid=()=>crypto.randomUUID();
  const shouldUse=c=>c?.suiteKey==='jp-landing-page-25';
  const bound=c=>shouldUse(c)&&c.robotBridge?.version===VERSION&&/^VR-[a-f0-9]{24}$/.test(c.robotBridge.sessionId);
  const manualBrief=(c,ctx)=>c.promptManuallyEdited||c.verbatimPrompt?String(ctx.planning.prompt||''):'';
  function referenceRole(ctx,reference,index){
    // Positional upload defaults and a previous AI guess are not a user's
    // instruction to treat a worn product as identity/layout-only authority.
    // Keep manual (and legacy provenance-unknown) choices intact.
    if(['default','ai-director'].includes(reference.roleSource))return 'auto';
    const role=ctx.roleFor(reference,index);
    return role==='styleSet'?'styleset':role;
  }
  const post=(ctx,path,body)=>ctx.api(API+path,{method:'POST',body:JSON.stringify(body),signal:ctx.signal});
  const fail=message=>new Error('机器人方案：'+message);
  function storyboardRepair(c,result){
    if(result.recoveryManaged)return false;
    const p=result.project,checkpoint=p?.storyboardProgress;
    const event=[...(p?.events||[])].reverse().find(e=>e.requestId===checkpoint?.requestId);
    if(!checkpoint?.requestId||!event||event.tool!=='plan_storyboard'||event.status!=='failed')return false;
    if(event.failureAdvice?.codes?.some(code=>code!=='planning'))return false;
    const errors=Object.entries(checkpoint.errors||{});
    if(!errors.length||errors.some(([,value])=>{
      const s=String(value||'');
      return /尚未归属|待确认|未提供|未知|HTTP\s*(?:400|401|402|403|429|5\d\d)|unknown provider|timeout|timed out/i.test(s)
        ||!/本页卖点依据与选定配色冲突|字段.*(?:类型|长度|需要|最多|缺少)|解释型卖点模块请使用至多3项文字对象|卖点模块应包含标题与解释句|每张方案请明确1–2个有依据的卖点|逐张方案缺少人物声明|逐张方案缺少逐字上图文案|尚未返回完整|重复返回相同页码/.test(s);
    }))return false;
    const attempts=c.robotBridge.storyboardRepairs||{};
    const keys=errors.map(([n])=>`${checkpoint.requestId}:${n}`);
    if(keys.some(k=>(attempts[k]||0)>=2))return false;
    keys.forEach(k=>attempts[k]=(attempts[k]||0)+1);
    c.robotBridge.storyboardRepairs=attempts;return true;
  }
  function status(pages,count){
    const sid=pages[0]?.robotSessionId;
    const valid=new Set(pages.filter(p=>p.robotPipelineVersion===VERSION&&p.robotSessionId===sid
      &&/^[a-f0-9]{64}$/.test(p.robotSpecHash)&&/^[a-f0-9]{64}$/.test(p.robotPromptHash)
      &&p.modelPrompt&&p.modelPrompt===p.resolvedPrompt).map(p=>Number(p.page)));
    const missing=Array.from({length:count},(_,i)=>i+1).filter(n=>!valid.has(n));
    return {ready:pages.length===count&&!missing.length,readyCount:count-missing.length,missingPages:missing,promptSource:VERSION};
  }
  async function fingerprint(c,ctx){
    const refs=ctx.planning.references;
    if(!refs.length&&ctx.allowStoredReferences&&bound(c)&&!c.robotBridge.referencesCleared){
      let saved;try{saved=JSON.parse(c.robotBridge.sourceFingerprint);}catch(_e){}
      const inputs={version:VERSION,intent:ctx.effectiveIntent,manualPrompt:manualBrief(c,ctx),size:c.size,
        main:ctx.config.mainCount,detail:ctx.config.detailCount,workbench:c.jp25Workbench||{}};
      if(!saved?.hashes?.length||Object.entries(inputs).some(([k,v])=>JSON.stringify(saved[k]??(k==='manualPrompt'?'':null))!==JSON.stringify(v)))
        throw fail('原需求已变化，请重新上传参考图后策划');
      return c.robotBridge.sourceFingerprint;
    }
    if(!refs.length||refs.some(r=>!r.file))throw fail('请重新上传本次原始参考图，再继续策划或生图');
    if(refs.length>16)throw fail('本次请明确1–16张参考图，保留每张的用途');
    const hashes=await Promise.all(refs.map(async(r,i)=>({name:r.name||r.file.name||'',role:referenceRole(ctx,r,i),
      hash:Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',await r.file.arrayBuffer())),v=>v.toString(16).padStart(2,'0')).join('')})));
    return JSON.stringify({version:VERSION,intent:ctx.effectiveIntent,manualPrompt:manualBrief(c,ctx),size:c.size,main:ctx.config.mainCount,
      detail:ctx.config.detailCount,workbench:c.jp25Workbench||{},hashes});
  }
  function apply(c,result,ctx){
    if(!result.binding||result.planSource!==VERSION)throw fail('接口版本尚未加载，请用原启动器重启面板并刷新');
    if(bound(c)&&c.robotBridge.sessionId!==result.binding.sessionId)throw fail('项目编号与前台绑定不一致');
    c.robotBridge={...(c.robotBridge||{}),...result.binding,version:VERSION};
    c.robotProject=result.project;c.suitePages=result.suitePages;
    c.count=result.suiteCount;c.suiteCount=result.suiteCount;
    const p=result.project, stage=result.stage;
    const mapped=p.blueprint?.pages?.length||p.blueprintPendingCount||0;
    c.director={source:VERSION,status:result.error?'warning':result.ready?'ok':'running',stage:result.ready?'complete':stage,
      companyPromptReady:result.ready,companyPromptPages:result.suitePages.length,
      warning:result.warning||'',
      message:`视觉机器人 · ${result.repairPending?(result.recovery?.kind==='smaller_batch'?`自动缩至每批${result.recovery.batchSize}页继续（${result.recovery.attempt}/${result.recovery.limit}）`:'自动补正失败页'):stage==='analysis'?'读取原图':stage==='storyboard'?'策划分镜':stage==='prompt'?'编译逐张词':'提示词就绪'} · 分镜 ${mapped}/${p.totalCount} · 提示词 ${result.suitePages.length}/${p.totalCount}`};
    ctx.onState?.(result);
  }
  async function plan(c,ctx){
    const source=await fingerprint(c,ctx),form=new FormData();
    const brief=ctx.effectiveIntent||ctx.planning.prompt;
    const extra=manualBrief(c,ctx);
    const fields={suiteKey:c.suiteKey,clientKey:c.id,name:'主面板服装视觉策划',suiteBrief:brief+(extra&&extra!==brief?'\n[用户手动编辑的补充设计要求]\n'+extra:''),
      size:c.size,mainCount:ctx.config.mainCount,detailCount:ctx.config.detailCount,jp25Workbench:c.jp25Workbench||{},
      referenceBindings:ctx.planning.references.map((r,i)=>({index:i+1,role:referenceRole(ctx,r,i)}))};
    for(const [k,v] of Object.entries(fields))form.append(k,typeof v==='object'?JSON.stringify(v):String(v));
    ctx.planning.references.forEach((r,i)=>form.append('reference'+i,r.file,r.name||r.file.name||`reference-${i+1}.png`));
    let result=ctx.allowStoredReferences&&!ctx.planning.references.length&&bound(c)
      ? await post(ctx,'/suite-state',{sessionId:c.robotBridge.sessionId})
      : await ctx.api(API+'/suite-create',{method:'POST',body:form,signal:ctx.signal});
    if(!result.binding)throw fail('机器人桥接接口待加载，请重启服务后刷新');
    const changed=c.robotBridge?.sessionId!==result.binding.sessionId;
    if(changed){
      if(c.materials?.length){c.robotHistory||=[];c.robotHistory.push({sessionId:c.robotBridge?.sessionId||'legacy',
        materials:c.materials,pages:c.suitePages,savedAt:new Date().toISOString()});}
      c.materials=[];c.previewDataUrls=[];c.robotBridge=null;c.robotSubmissions={};
      c.remoteSummary={};c.review={};c.suiteRunId='';
    }
    // A saved checkpoint accepted by the server supersedes the prior failure;
    // otherwise the UI keeps a red SKU banner throughout a successful resume.
    c.status='planning';c.error='';
    apply(c,result,ctx);c.robotBridge.sourceFingerprint=source;c.robotBridge.referencesCleared=false;ctx.persist?.();
    for(let i=0;!result.ready&&i<90;i++){
      if(ctx.signal?.aborted)throw new DOMException('已取消','AbortError');
      // Persist BEFORE transmission. A lost response resumes the same bounded step.
      c.robotBridge.pendingStep ||= uuid();ctx.persist?.();
      result=await post(ctx,'/suite-step',{sessionId:c.robotBridge.sessionId,signature:c.robotBridge.signature,requestId:c.robotBridge.pendingStep});
      if(result.error&&storyboardRepair(c,result)){
        result={...result,warning:result.error,error:'',repairPending:true};
        apply(c,result,ctx);ctx.persist?.();
        // A failed step is not in completedSteps: retry the SAME token so the
        // backend continues only its invalid/missing pages, never its good map.
        continue;
      }
      apply(c,result,ctx);
      if(result.error){c.robotBridge.pendingStep='';ctx.persist?.();throw fail(result.error);}
      c.robotBridge.pendingStep='';ctx.persist?.();
    }
    if(!result.ready||!status(c.suitePages,ctx.config.count).ready)throw fail('当前成果已保存，点击继续策划补齐缺失页');
    c.robotBridge.sourceFingerprint=source;c.status='planned';c.error='';ctx.persist?.();
    return c.suitePages;
  }
  async function sync(c,ctx){
    if(!bound(c))throw fail('请先通过视觉机器人生成本次逐张提示词');
    if(await fingerprint(c,ctx)!==c.robotBridge.sourceFingerprint)throw fail('需求或原图已变化，请先重新策划');
    const result=await post(ctx,'/suite-state',{sessionId:c.robotBridge.sessionId});
    if(result.binding?.signature!==c.robotBridge.signature||!result.ready||!status(result.suitePages,ctx.config.count).ready
      ||result.suitePages.some(p=>!c.suitePages.some(old=>old.page===p.page&&old.robotSpecHash===p.robotSpecHash)))
      throw fail('全局风格或逐张词已变化，请点击只做方案同步当前版本');
    apply(c,result,ctx);ctx.persist?.();return result;
  }
  function serialize(c,fn){const next=(queues.get(c)||Promise.resolve()).catch(()=>{}).then(fn);queues.set(c,next);return next;}
  async function submit(c,number,ctx){return serialize(c,async()=>{
    if(ctx.signal?.aborted)throw new DOMException('已取消','AbortError');
    if(ctx.editSource)throw fail('局部改图请打开同项目机器人工作台，使用选区编辑，原图将保留');
    let page=c.suitePages.find(p=>p.page===number);if(!page)throw fail('本页提示词尚未齐全');
    c.robotSubmissions||={};let record=c.robotSubmissions[number];
    // A known job is always polled first; network failures never start another charge.
    if(record?.jobId&&!record.terminal)return {ok:true,pending:true,jobId:record.jobId};
    const sameRun=record?.runToken===ctx.runToken;
    if(record?.terminal&&sameRun){if(record.result)return record.result;throw new Error('本轮任务已结束，请查看错误后手动重试');}
    if(ctx.instruction&&(!record?.requestId||record.terminal)&&(!sameRun||!record?.revised)){
      const oldPending=record?.revisionQuery;
      const current=await post(ctx,'/suite-state',{sessionId:c.robotBridge.sessionId});
      const query=oldPending||{sessionId:c.robotBridge.sessionId,revision:current.project.revision,requestId:uuid(),
        action:'write_page_prompts',pageNumbers:[number],message:`只修改第${number}页：${ctx.instruction}。保留其余页面与全局风格。`};
      record={runToken:ctx.runToken,revisionQuery:query};c.robotSubmissions[number]=record;ctx.persist?.();
      await post(ctx,'/turn',query);
      const updated=await post(ctx,'/suite-state',{sessionId:c.robotBridge.sessionId});apply(c,updated,ctx);
      page=c.suitePages.find(p=>p.page===number);record.revised=true;delete record.revisionQuery;ctx.persist?.();
    }
    if(record&&!record.terminal&&record.specHash&&record.specHash!==page.robotSpecHash)throw fail('上次提交待核实，请先同步任务');
    // Reuse requestId even after a transport failure, including a new explicit click.
    if(!record?.requestId||record.terminal)record={runToken:ctx.runToken,requestId:uuid(),specHash:page.robotSpecHash,revised:record?.revised};
    c.robotSubmissions[number]=record;ctx.persist?.();
    const query={sessionId:c.robotBridge.sessionId,page:number,specHash:record.specHash};
    await post(ctx,'/accept',query);
    const result=await post(ctx,'/render',{...query,requestId:record.requestId,model:ctx.model,quality:ctx.quality,
      nodeId:ctx.nodeId,operationId:ctx.operationId});
    if(!result.jobId||result.page!==number||result.specHash!==record.specHash||result.promptHash!==page.robotPromptHash)
      throw fail('生成任务与本页提示词校验不一致，请先同步');
    record.jobId=result.jobId;ctx.persist?.();return result;
  });}
  function decorateResult(c,number,payload){
    const record=c.robotSubmissions?.[number],page=c.suitePages.find(p=>p.page===number);
    if(!record?.jobId||record.specHash!==page?.robotSpecHash)throw fail('成图与当前页面版本不一致');
    const rows=payload.materials?.length?payload.materials:[payload.material].filter(Boolean);
    if(!payload.pending){record.terminal=true;record.result=payload;}
    return {...payload,materials:rows.map(m=>({...m,suitePage:number,suiteTitle:page.title,modelPrompt:page.modelPrompt,
      robotSessionId:c.robotBridge.sessionId,robotSpecHash:page.robotSpecHash,robotPromptHash:page.robotPromptHash}))};
  }
  function noteError(c,number,error){
    const record=c.robotSubmissions?.[number];
    if(record&&error.code==='ai_image_job_cancelled'
      &&(error.path===API+'/render'||error.path===`/api/sku-board/ai-image-jobs/${record.jobId}`))record.terminal=true;
    if(record?.jobId&&error.code==='ai_image_job_failed'
      &&error.path===`/api/sku-board/ai-image-jobs/${record.jobId}`)record.terminal=true;
  }
  async function recover(c,ctx){
    if(!bound(c))throw fail('请先绑定机器人项目');
    const saved=await post(ctx,'/suite-state',{sessionId:c.robotBridge.sessionId});
    if(saved.binding?.signature!==c.robotBridge.signature)throw fail('项目绑定已变化，请同步当前需求');
    apply(c,saved,ctx);c.robotSubmissions||={};
    const pending=[],errors=[],records=(saved.project.jobs||[]).filter(j=>c.suitePages.some(p=>p.page===j.page&&p.robotSpecHash===j.specHash));
    // Read only. Rehydrate authoritative per-page jobs after refresh or an old
    // client-side merge error, never ask the image provider to render again.
    for(const job of records){
      const previous=c.robotSubmissions[job.page]||{};
      const record={...previous,...job,terminal:false};c.robotSubmissions[job.page]=record;
      if(!job.jobId){pending.push({page:job.page,status:'uncertain'});continue;}
      try{
        const payload=await ctx.api(`/api/sku-board/ai-image-jobs/${encodeURIComponent(job.jobId)}`,{signal:ctx.signal});
        if(payload.pending){pending.push({page:job.page,jobId:job.jobId,status:payload.status||'running'});continue;}
        const rows=payload.materials?.length?payload.materials:[payload.material].filter(Boolean);
        if(!rows.length){pending.push({page:job.page,jobId:job.jobId,status:'awaiting-result'});continue;}
        if(rows.some(m=>m.promptAgentSessionId!==c.robotBridge.sessionId||Number(m.promptAgentPage)!==job.page
          ||m.promptAgentSpecHash!==job.specHash||m.promptAgentPromptHash!==job.promptHash))
          throw fail('保存的图片来源与机器人页面不一致，请保留原记录核对');
        const output=decorateResult(c,job.page,payload);
        const materials=ctx.merge(output);
        materials.forEach(m=>ctx.markMaterial?.(m));
      }catch(error){
        noteError(c,job.page,error);
        errors.push({page:job.page,message:error.message});
      }
    }
    const count=ctx.currentCount?ctx.currentCount():new Set((c.materials||[]).filter(m=>c.suitePages.some(p=>p.page===m.suitePage&&p.robotSpecHash===m.robotSpecHash)).map(m=>m.suitePage)).size;
    const total=saved.suiteCount;
    c.remoteSummary={succeeded:count,running:pending.length,failed:errors.length,partial:count<total,pending,errors,
      message:`机器人任务已同步 ${count}/${total} 张；处理中 ${pending.length}，失败 ${errors.length}`};
    c.status=count===total?'done':count||pending.length?'partial':saved.ready?'planned':'error';
    c.error=errors.length?errors.map(e=>`第${e.page}页：${e.message}`).join('；'):'';
    c.restoreNotice='已从机器人项目同步原始参考图、方案和已有图片；继续生成只提交缺失页。';
    ctx.persist?.();ctx.onRecovered?.();return c.remoteSummary;
  }
  function renderPanel(c){
    if(!bound(c))return shouldUse(c)?'<section class="ai-image-alert" style="display:block;border-color:#b5d8d0;background:#f3faf7;color:#175f54" data-robot-suite><h3 style="color:inherit">提示词流程升级：视觉机器人 → 原前台生图</h3><p>现有任务与旧图继续保留。下一次点击「只做方案」或生成新套图时，改由独立视觉机器人读原图、确定全局风格、编写逐张方案和实际提示词；原前台继续显示成图与补图。</p><p>机器人策划失败会保留已完成内容，不会自动切回旧提示词。后台新接口需通过原启动器重启后加载。</p></section>':'';
    const p=c.robotProject||{},s=p.activeGlobalStyle||p.blueprint?.globalStyle||p.storyboardProgress?.header?.globalStyle||{};
    const labels={aesthetic:'视觉风格',colorTone:'色调',mood:'基调',person:'人物设定',mainStrategy:'主图策略',detailStrategy:'详情策略'};
    const rows=(p.blueprint?.pages||Object.values(p.storyboardProgress?.pages||{})).map(row=>(c.suitePages||[]).find(page=>page.page===row.page)||row);
    if(!rows.length)rows.push(...(c.suitePages||[]));
    const disabled=['planning','generating'].includes(c.status)?'disabled':'';
    const tools={analyze_images:'读图分析',load_design_rules:'设计知识',plan_storyboard:'整套分镜',write_page_prompts:'逐张提示词'};
    return `<section class="ai-image-alert" style="display:block;border-color:#b5d8d0;background:#f3faf7;color:#175f54" data-robot-suite><h3 style="color:inherit">视觉机器人 → 原前台生图</h3><p>${esc(c.director?.message)}</p>
      <p>原图、方案、提示词与生图任务绑定同一项目。点击生成即采纳本页当前提示词；前台不再用旧策划器重写。</p>
      <p><a target="_blank" rel="noopener" href="/visual-director?session=${encodeURIComponent(c.robotBridge.sessionId)}">打开同项目机器人 · 分析 / 调整风格 / 修改逐张方案</a></p>
      <div class="jp25-actions"><button type="button" class="ghost-btn" data-jp25-action="plan" ${disabled}>只做方案 / 继续策划</button><button type="button" class="ghost-btn" data-jp25-action="sample" ${disabled}>试三张</button><button type="button" class="ghost-btn" data-jp25-action="remaining" ${disabled}>生成剩余图片</button><button type="button" class="ghost-btn" data-ai-error-action="recover-suite" ${disabled}>同步已有图片（不重新生图）</button></div>
      <details><summary>素材分析</summary><p>${esc(p.analysis?.summary||'待分析')}</p><p>可见事实：${esc((p.analysis?.facts||[]).join(' / '))}</p><p>待确认：${esc((p.analysis?.unknowns||[]).join(' / '))}</p></details>
      <details><summary>全局风格</summary>${Object.entries(labels).map(([k,v])=>`<p><strong>${v}：</strong>${esc(s[k]||'待策划')}</p>`).join('')}</details>
      <details><summary>真实机器人调用记录</summary>${(p.events||[]).map(e=>`<p>${esc(tools[e.tool]||e.tool)} · ${esc(e.status)}</p>`).join('')}</details>
      ${rows.map(row=>`<details><summary>${row.page<=p.mainCount?'主图'+row.page:'详情图'+(row.page-p.mainCount)} · ${esc(row.title)}</summary>${[['场景',row.scene],['氛围',row.mood],['特效',row.effects],['文案',row.headline],['副标题',row.subtitle||'无'],['解释型卖点',(row.sellingModules||[]).map(m=>m.title+'：'+m.description).join(' / ')||'无'],['配色编号',(row.variantIds||[]).join(' / ')||'历史方案'],['版式',row.layoutContract?.family||row.layoutFamily||row.layout||'待编译'],['卖点',(row.sellingPoints||[]).join(' / ')]].map(([k,v])=>`<p><strong>${k}：</strong>${esc(v)}</p>`).join('')}<details><summary>${row.modelPrompt?'实际提交提示词':'提示词待编译'} · ${esc(row.robotPromptHash?.slice(0,12))}</summary><pre style="white-space:pre-wrap">${esc(row.modelPrompt)}</pre></details></details>`).join('')}
      ${(c.robotHistory||[]).length?`<details><summary>保留的历史方案与成图（不计入当前进度）</summary>${c.robotHistory.map(h=>`<p>${esc(h.savedAt)} · ${h.materials.length}张</p>${h.materials.map(m=>{const u=String(m.previewUrl||m.previewDataUrl||'');return /^(https?:\/\/|\/(?!\/)|data:image\/(png|jpeg|webp);base64,)/i.test(u)?`<img style="max-width:100px" loading="lazy" src="${esc(u)}" alt="历史成图">`:'';}).join('')}`).join('')}</details>`:''}
      </section>`;
  }
  return {VERSION,shouldUse,bound,status,fingerprint,plan,sync,submit,decorateResult,noteError,recover,renderPanel};
})();
if(typeof module!=='undefined')module.exports=RobotSuiteBridge;
