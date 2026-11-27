/* Human-confirmed image execution. Polling never authorizes a new paid job. */
(function(root,factory){const api=factory();if(typeof module!=='undefined')module.exports=api;else root.RobotRenderQueue=api;})(typeof globalThis!=='undefined'?globalThis:this,function(){
  'use strict';
  const API='/api/sku-board/design-robot/';
  const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const names={queued:'待提交',submitting:'正在提交',running:'生成中',waiting_service:'等待节点恢复',stopping:'停止后续提交中',stopped:'已停止后续提交',paused:'已暂停',complete:'已完成',partial:'部分完成',error:'失败',needs_attention:'提交结果待核实'};
  const active=p=>(p?.renderQueues||[]).some(q=>['queued','running','stopping','waiting_service'].includes(q.status)||q.running>0);
  function create({api,confirm,get,set,uuid}){
    const key=p=>'render-queue-confirm:'+p.sessionId;
    async function submit(p,args){
      // Keep the exact token on a lost response; recovery is an idempotent POST.
      set(key(p),args);
      const result=await api(API+'queue-start',args);
      set(key(p),null);return result;
    }
    return {
      pending:p=>get(key(p)),
      async begin(p,numbers=null,mode='missing',extra={}){
        if(!p?.sessionId)throw new Error('请先打开已保存的机器人项目');
        const pageNumbers=numbers===null?Array.from({length:p.totalCount},(_,i)=>i+1):[...new Set(numbers)].sort((a,b)=>a-b);
        if(!pageNumbers.length)throw new Error('请先勾选要生成的页面');
        if(mode==='redo'&&pageNumbers.length!==1)throw new Error('重做请明确选择单页');
        const query={sessionId:p.sessionId,pageNumbers,mode};
        // Chosen image model is part of the preview fingerprint and the confirmed request.
        if(extra.model)query.model=String(extra.model).slice(0,80);
        if(extra.retryUncertainJobId){if(mode!=='redo')throw new Error('待核实任务请逐页明确重做');query.retryUncertainJobId=extra.retryUncertainJobId;}
        const preview=(await api(API+'queue-preview',query)).preview;
        if(!await confirm({...preview,mode}))return null;
        const previous=get(key(p));
        const args=previous?.fingerprint===preview.fingerprint?previous:{...query,fingerprint:preview.fingerprint,maxSubmissions:preview.submitCount,requestId:uuid()};
        return submit(p,args);
      },
      async recover(p){const args=get(key(p));if(!args)throw new Error('没有待核实的确认请求');return submit(p,args);},
      async control(p,id,action){
        if(!['stop','resume','status'].includes(action))throw new Error('队列动作异常');
        return api(API+'queue-'+action,{sessionId:p.sessionId,queueId:id});
      }
    };
  }
  function modelPicker(opts,running){
    const models=[...new Set((opts.models||[]).filter(m=>typeof m==='string'&&m.trim()).map(m=>m.trim()))];
    const current=String(opts.model||'');
    if(current&&!models.includes(current))models.unshift(current);
    const options=[`<option value=""${current?'':' selected'}>面板默认${opts.defaultModel?'（'+esc(opts.defaultModel)+'）':''}</option>`,
      ...models.map(m=>`<option value="${esc(m)}"${m===current?' selected':''}>${esc(m)}</option>`)].join('');
    return `<label class="render-model">出图模型 <select data-render-model ${running?'disabled':''}>${options}</select></label>`+
      `<label class="render-auto-review"><input type="checkbox" data-auto-review ${opts.autoReview===false?'':'checked'}> 出图完成后自动检查新图（核对配色、文案、人脸手部；调用读图AI，会产生少量分析费用）</label>`;
  }
  function panel(p,selected=new Set(),hasPending=false,opts={}){
    if(!p?.renderQueueVersion)return '';
    const queues=[...(p.renderQueues||[])].sort((a,b)=>(b.createdAt||0)-(a.createdAt||0));
    const q=queues.find(q=>['queued','running','stopping','waiting_service'].includes(q.status))||queues[0];
    const running=active(p),rows=q?.pages||[],total=rows.length;
    const queue=q?`<div class="render-queue-progress" aria-live="polite"><div class="render-queue-heading"><strong>${esc(names[q.status]||q.status)} · ${q.completed||0}/${total}</strong><span>生成中 ${q.running||0} · 待提交 ${rows.filter(r=>r.status==='queued').length} · 失败 ${q.failed||0}</span></div><progress max="${total||1}" value="${q.completed||0}" aria-label="本轮已完成图片"></progress>${q.error?`<p class="error-copy">${esc(q.error)}</p>`:''}<div class="page-actions">${running?`<button data-queue-action="stop" data-queue-id="${esc(q.id)}">停止后续提交</button>`:['paused','stopped'].includes(q.status)&&rows.some(r=>r.status==='queued')&&!rows.some(r=>r.status==='needs_attention')?`<button data-queue-action="resume" data-queue-id="${esc(q.id)}">继续剩余队列</button>`:''}<button data-queue-action="status" data-queue-id="${esc(q.id)}">同步队列状态</button></div><details><summary>逐页进度与复用记录</summary><ol class="render-queue-pages">${rows.map(r=>`<li>第 ${Number(r.page)} 页 · ${esc(names[r.status]||r.status)}${r.reused?' · 复用已有任务':''}${r.error?`<span class="error-copy">${esc(r.error)}</span>`:''}</li>`).join('')}</ol></details></div>`:'';
    return `<section class="artifact-card render-queue-toolbar"><div class="section-kicker">RENDER / 在机器人中直接出图</div><h2>单张确认，或整套补齐。</h2><p>使用已保存的逐页提示词和对应原图；保留已有成功图片。确认后由后台持续执行，刷新或关闭网页不影响队列。</p>${modelPicker(opts,running)}<div class="page-actions"><button class="primary" data-queue-action="whole" ${running?'disabled data-guard-disabled="true"':''}>生成整套缺失图片</button><button data-queue-action="selected" ${running||!selected.size?'disabled data-guard-disabled="true"':''}>生成选中页${selected.size?' · '+selected.size:''}</button>${hasPending?'<button data-queue-action="recover">核实上次确认结果</button>':''}</div><small>最多 2 张并发。失败页不自动重发；再次补齐需重新确认。停止只影响尚未提交的页面，进行中的任务可能继续消耗额度。</small>${queue}</section>`;
  }
  function dialog(preview){
    return new Promise(resolve=>{
      const element=document.createElement('dialog');element.className='robot-render-confirm';
      element.setAttribute('aria-labelledby','render-confirm-title');
      const pages=preview.pages||[];
      element.innerHTML=`<form method="dialog"><p class="section-kicker">CONFIRM / 本次生图确认</p><h2 id="render-confirm-title">${preview.mode==='redo'?'重做这一页，原图片保留':'按保存的提示词生成图片'}</h2><p>本轮共 ${pages.length} 页，最多新增提交 <strong>${preview.submitCount} 张</strong>；已有完成 ${preview.completed||0} 页，复用已有任务 ${preview.reusedCount||0} 页。</p><dl class="render-confirm-settings"><div><dt>图片模型</dt><dd>${esc(preview.model)}</dd></div><div><dt>质量</dt><dd>${esc(preview.quality)}</dd></div><div><dt>请求尺寸</dt><dd>${esc(preview.size)}</dd></div></dl><p>实际返回尺寸以图片服务为准。新增提交将使用现有生图额度；这次只执行当前保存版本，不重新分析或改写提示词。</p><details open><summary>本次页面清单</summary><ol class="render-queue-pages">${pages.map(p=>`<li>第 ${Number(p.page)} 页 · ${esc(p.title)} <span>${p.status==='queued'?'新增提交':esc(names[p.status]||p.status)+' / 复用'}</span>${p.warning?`<strong class="error-copy">${esc(p.warning)}</strong>`:''}</li>`).join('')}</ol></details><p class="scope">停止后续队列不会撤回已发送的生图请求。请先确认商品、文案和引用原图。</p><div class="page-actions"><button value="cancel" autofocus>暂不生成</button><button class="primary" value="confirm">${preview.submitCount?'确认并开始生成':'确认并同步已有任务'}</button></div></form>`;
      // Resolve from the clicked button too: a hidden/background window may never
      // deliver the dialog 'close' event, which used to leave the page stuck as busy.
      let settled=false;
      const finish=confirmed=>{if(settled)return;settled=true;element.remove();resolve(confirmed);};
      element.querySelector('form').addEventListener('submit',e=>{const v=e.submitter?.value;if(v==='confirm'||v==='cancel'){e.preventDefault();if(element.open)element.close(v);finish(v==='confirm');}});
      element.addEventListener('close',()=>finish(element.returnValue==='confirm'),{once:true});
      document.body.appendChild(element);element.showModal();
    });
  }
  return {create,panel,dialog,active};
});
