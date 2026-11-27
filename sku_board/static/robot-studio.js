/* Numbered diagnostics and explicit binary-mask edits; no automatic rendering. */
const RobotStudio=(()=>{
  'use strict';
  const API='/api/sku-board/design-robot';
  const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  let session='',chosen='r:1',instruction='',query='',mode='brush',radius=20,maskCanvas=null,overlay=null,context=null,drag=null,activeKey='',history=[];
  const cache=new Map();
  function source(value){const [kind,id]=String(value).split(':');if(kind==='r'&&/^\d+$/.test(id))return {kind:'reference',index:Number(id)};if(kind==='a'&&/^[a-f0-9]{32}$/.test(id))return {kind:'asset',id};throw new Error('请选择当前项目的图片。');}
  function url(project,ref){return `${API}/${ref.kind==='reference'?'reference':'asset'}/${encodeURIComponent(project.sessionId)}/${ref.kind==='reference'?ref.index:ref.id}`;}
  function key(ref){return ref.kind==='reference'?'r:'+ref.index:'a:'+ref.id;}
  function sync(project){if(session!==project.sessionId){session=project.sessionId;chosen='r:1';instruction='';query=project.market+' apparel ecommerce product image design';maskCanvas=null;activeKey='';history=[];cache.clear();}}
  function sourceList(p){return [...p.references.map(r=>({value:'r:'+r.index,label:'参考图 '+r.index})),...(p.assets||[]).map(a=>({value:'a:'+a.id,label:'成品图 · '+a.name}))];}
  function latest(p){return [...(p.diagnoses||[])].reverse().find(d=>key(d.source)===chosen);}
  function render(p,tab){
    sync(p);
    if(tab==='market')return `<article class="artifact-card"><div class="section-kicker">LIVE SOURCES / 市场搜索</div><h2>有来源的参考，不是凭空的背书。</h2><label>公开市场 / 品类关键词<input data-studio-field="query" value="${esc(query)}" maxlength="240" placeholder="例如 Japan women pants ecommerce photography"></label><p class="studio-note">仅发送你填写的公开搜索词。使用公开搜索结果，或环境中配置的 Brave Search；展示标题/摘要与检索时间，不冒充已读原文。</p><button class="primary" data-studio-action="research">搜索并整理设计参考</button></article>`+(p.research||[]).slice().reverse().map(r=>`<article class="artifact-card"><span class="section-kicker">${esc(r.provider||'搜索未就绪')} · ${esc(new Date(r.retrieved*1000).toLocaleString())}</span><h2>${esc(r.query)}</h2><p>${esc(r.summary)}</p><p class="studio-note">${esc(r.scope)}</p>${(r.findings||[]).map(f=>`<div class="scope"><strong>${esc(f.text)}</strong><p>${esc(f.application)}</p><small>依据：${esc(f.sourceIds.join('、'))}</small></div>`).join('')}<ol>${(r.sources||[]).map(s=>`<li><a href="${esc(s.url)}" target="_blank" rel="noopener noreferrer">[${esc(s.id)}] ${esc(s.title)}</a><p>${esc(s.snippet)}</p>${s.publishedAt?`<small>${esc(s.publishedAt)}</small>`:''}</li>`).join('')}</ol></article>`).join('');
    if(tab!=='inspector')return '';
    const d=latest(p),edits=(p.edits||[]).filter(e=>key(e.source)===chosen).slice().reverse();
    return `<article class="artifact-card"><div class="section-kicker">INSPECT & REPAIR / 诊断与选区编辑</div><h2>先找到问题，再只改需要改的地方。</h2><div class="studio-source"><label>当前图片<select data-studio-field="source">${sourceList(p).map(s=>`<option value="${esc(s.value)}" ${s.value===chosen?'selected':''}>${esc(s.label)}</option>`).join('')}</select></label><label class="studio-upload">＋ 上传成品图<input type="file" accept="image/png,image/jpeg,image/webp" data-studio-upload></label><button data-studio-action="diagnose">诊断这张图</button></div><p class="studio-note">编号框是模型的近似定位建议，需人工核对。红色涂层是修改区域；选区外原图像素会在输出前还原。选区内部质量、边缘融合仍需验收。</p><div class="inspection-stage"><img id="studio-source-image" src="${url(p,source(chosen))}" alt="当前待诊断编辑图片"><canvas id="studio-overlay" aria-label="选区画布，拖动绘制"></canvas></div><div class="mask-toolbar"><label>工具<select data-studio-field="mode"><option value="brush" ${mode==='brush'?'selected':''}>画笔圈选</option><option value="rect" ${mode==='rect'?'selected':''}>矩形圈选</option><option value="erase" ${mode==='erase'?'selected':''}>擦除选区</option></select></label><label>画笔宽度<input type="range" min="3" max="100" value="${radius}" data-studio-field="radius"></label><button data-studio-action="undo">撤销</button><button data-studio-action="clear">清空选区</button></div>${d?`<div class="diagnostic-summary"><strong>${esc(d.summary)}</strong><p>${esc(d.note)}</p>${d.issues.map(i=>`<article class="diagnostic-issue"><strong>${i.number} · ${esc(i.title)}</strong><small>${esc(i.severity)} / 模型置信度 ${Math.round(i.confidence*100)}%</small><p>${esc(i.observation)}</p><p>建议：${esc(i.suggestion)}</p><button data-studio-action="select-issue" data-issue="${i.number}">将此框加入修改选区</button></article>`).join('')||'<p>未报告明确的局部问题。</p>'}</div>`:''}<label>仅修改选区内的要求<textarea data-studio-field="instruction" rows="3" maxlength="4000" placeholder="例如：仅把圈选背景换成浅灰色；商品、人物与其他文案保持">${esc(instruction)}</textarea></label><button class="primary" data-studio-action="prepare">保存选区并生成编辑提示词</button></article>`+edits.map(e=>{
      const accepted=p.acceptedEdits?.[e.id]===e.specHash;
      return `<article class="artifact-card"><span class="section-kicker">REGION EDIT / ${accepted?'已采纳':'待确认'}</span><h2>${esc(e.instruction)}</h2><p>选区 ${Math.round(e.selectedPixels/(e.width*e.height)*1000)/10}% · 原图 ${e.width}×${e.height} · 区域外硬保护</p><button data-studio-action="show-mask" data-edit="${e.id}">查看保存的选区</button><details class="prompt-details"><summary>本版实际编辑提示词</summary><pre class="final-prompt">${esc(e.prompt)}</pre><p class="hash">${esc(e.promptHash)}</p></details><div class="page-actions"><button data-studio-action="accept-edit" data-edit="${e.id}">采纳本版选区与提示词</button><button class="primary" data-studio-action="render-edit" data-edit="${e.id}" data-guard-disabled="${!accepted}" ${accepted?'':'disabled'}>按本版选区改图</button></div></article>`;
    }).join('');
  }
  function saveMask(){if(!maskCanvas)return;cache.set(activeKey,maskCanvas.toDataURL('image/png'));while(cache.size>10)cache.delete(cache.keys().next().value);}
  function undoPoint(){if(maskCanvas){history.push(maskCanvas.toDataURL('image/png'));if(history.length>6)history.shift();}}
  function restore(data){return new Promise((resolve,reject)=>{
    const im=new Image();im.onload=()=>{const c=maskCanvas.getContext('2d');c.clearRect(0,0,maskCanvas.width,maskCanvas.height);c.drawImage(im,0,0,maskCanvas.width,maskCanvas.height);
      const pixels=c.getImageData(0,0,maskCanvas.width,maskCanvas.height);for(let i=0;i<pixels.data.length;i+=4){pixels.data[i+3]=pixels.data[i]>127&&pixels.data[i+3]>127?255:0;pixels.data[i]=pixels.data[i+1]=pixels.data[i+2]=255;}c.putImageData(pixels,0,0);saveMask();paint();resolve();};im.onerror=()=>reject(new Error('保存的选区读取失败'));im.src=data;
  });}
  function paint(preview=null){
    if(!overlay||!maskCanvas)return;
    const c=overlay.getContext('2d');c.clearRect(0,0,overlay.width,overlay.height);
    c.drawImage(maskCanvas,0,0,overlay.width,overlay.height);c.globalCompositeOperation='source-in';c.fillStyle='rgba(207,67,49,.38)';c.fillRect(0,0,overlay.width,overlay.height);c.globalCompositeOperation='source-over';
    const d=latest(context.project);
    for(const issue of d?.issues||[]){const [x,y,w,h]=issue.box;c.strokeStyle='#165fbc';c.lineWidth=2;c.strokeRect(x*overlay.width,y*overlay.height,w*overlay.width,h*overlay.height);c.fillStyle='#165fbc';c.fillRect(x*overlay.width,y*overlay.height,22,22);c.fillStyle='white';c.font='14px sans-serif';c.fillText(String(issue.number),x*overlay.width+6,y*overlay.height+16);}
    if(preview){c.strokeStyle='#b64838';c.lineWidth=2;c.strokeRect(preview.x,preview.y,preview.w,preview.h);}
  }
  function point(event){const r=overlay.getBoundingClientRect();return {x:Math.max(0,Math.min(overlay.width,(event.clientX-r.left)*overlay.width/r.width)),y:Math.max(0,Math.min(overlay.height,(event.clientY-r.top)*overlay.height/r.height))};}
  function stroke(from,to){const c=maskCanvas.getContext('2d'),scale=maskCanvas.width/overlay.width;c.globalCompositeOperation=mode==='erase'?'destination-out':'source-over';c.strokeStyle='white';c.lineWidth=radius*scale;c.lineCap='round';c.beginPath();c.moveTo(from.x*scale,from.y*scale);c.lineTo(to.x*scale,to.y*scale);c.stroke();c.globalCompositeOperation='source-over';}
  function mount(ctx){
    context=ctx;const el=document.querySelector('#studio-source-image');overlay=document.querySelector('#studio-overlay');if(!el||!overlay)return;
    const initialize=()=>{
      if(el!==document.querySelector('#studio-source-image')||session!==ctx.project.sessionId)return;
      const next=session+':'+chosen;
      if(activeKey!==next||!maskCanvas){activeKey=next;history=[];maskCanvas=document.createElement('canvas');maskCanvas.width=el.naturalWidth;maskCanvas.height=el.naturalHeight;}
      overlay.width=Math.min(1200,el.naturalWidth);overlay.height=Math.round(el.naturalHeight*overlay.width/el.naturalWidth);
      if(cache.has(next))restore(cache.get(next)).catch(e=>ctx.notice(e.message));else paint();
    };
    el.onload=initialize;if(el.complete&&el.naturalWidth)initialize();
    overlay.onpointerdown=e=>{if(ctx.busy)return;e.preventDefault();undoPoint();drag={start:point(e),last:point(e)};overlay.setPointerCapture?.(e.pointerId);if(mode!=='rect'){stroke(drag.start,{x:drag.start.x+.01,y:drag.start.y+.01});paint();}};
    overlay.onpointermove=e=>{if(!drag)return;const p=point(e);if(mode==='rect')paint({x:drag.start.x,y:drag.start.y,w:p.x-drag.start.x,h:p.y-drag.start.y});else{stroke(drag.last,p);drag.last=p;paint();}};
    overlay.onpointerup=e=>{if(!drag)return;const p=point(e);if(mode==='rect'){const scale=maskCanvas.width/overlay.width,c=maskCanvas.getContext('2d');c.fillStyle='white';c.fillRect(Math.min(drag.start.x,p.x)*scale,Math.min(drag.start.y,p.y)*scale,Math.abs(p.x-drag.start.x)*scale,Math.abs(p.y-drag.start.y)*scale);}drag=null;saveMask();paint();};
    overlay.onpointercancel=()=>{drag=null;saveMask();paint();};
  }
  function field(name,value){if(name==='source'){saveMask();chosen=value;activeKey='';history=[];context.refresh();}else if(name==='instruction')instruction=value;else if(name==='query')query=value;else if(name==='mode')mode=value;else if(name==='radius')radius=Number(value);}
  async function upload(file,ctx){if(!file)return;if(file.size>20*1024*1024)throw new Error('图片请控制在20MB以内。');const f=new FormData();f.append('sessionId',ctx.project.sessionId);f.append('requestId',crypto.randomUUID());f.append('image',file);const r=await ctx.api(API+'/asset',f);chosen='a:'+r.project.assets.at(-1).id;activeKey='';ctx.merge(r.project);}
  async function action(button,ctx){
    context=ctx;const what=button.dataset.studioAction,p=ctx.project;
    if(what==='research'){await ctx.tool('research_market',{query},'搜索并整理这些公开市场关键词：'+query);return;}
    if(what==='diagnose'){await ctx.tool('diagnose_image',{source:source(chosen)},'请诊断当前图片的文字清晰度、人物自然度、版式和商品细节，并给出可核对的定位框。');return;}
    if(what==='undo'){const prior=history.pop();if(prior)await restore(prior);return;}
    if(what==='clear'){if(maskCanvas){undoPoint();maskCanvas.getContext('2d').clearRect(0,0,maskCanvas.width,maskCanvas.height);saveMask();paint();}return;}
    if(what==='select-issue'){
      const issue=latest(p)?.issues.find(i=>i.number===Number(button.dataset.issue));if(!issue||!maskCanvas)throw new Error('标注或图片尚未就绪。');
      undoPoint();const [x,y,w,h]=issue.box,c=maskCanvas.getContext('2d');c.fillStyle='white';c.fillRect(x*maskCanvas.width,y*maskCanvas.height,w*maskCanvas.width,h*maskCanvas.height);instruction=issue.suggestion;saveMask();ctx.refresh();return;
    }
    if(what==='prepare'){
      if(!maskCanvas||!instruction.trim())throw new Error('请先绘制选区并填写修改要求。');
      const r=await ctx.api(API+'/edit-prepare',{sessionId:p.sessionId,requestId:crypto.randomUUID(),source:source(chosen),mask:maskCanvas.toDataURL('image/png'),instruction});ctx.merge(r.project);return;
    }
    const edit=p.edits?.find(e=>e.id===button.dataset.edit);if(!edit)throw new Error('请先保存局部编辑方案。');
    if(what==='show-mask'){await restore(`${API}/asset/${encodeURIComponent(p.sessionId)}/${edit.maskAssetId}`);return;}
    const payload={sessionId:p.sessionId,editId:edit.id,specHash:edit.specHash};
    if(what==='accept-edit'){const r=await ctx.api(API+'/edit-accept',payload);ctx.merge(r.project);return;}
    if(what==='render-edit'){
      if(p.acceptedEdits?.[edit.id]!==edit.specHash)throw new Error('请先采纳本版选区和提示词。');
      if(ctx.hasPendingJobs())throw new Error('已有图片任务待确认，请先同步结果。');
      await ctx.api(API+'/edit-render',{...payload,requestId:crypto.randomUUID()});await ctx.sync();ctx.results();
    }
  }
  function currentSource(project){sync(project);return source(chosen);}
  return {render,mount,field,upload,action,source,url,esc,currentSource};
})();
if(typeof module!=='undefined')module.exports=RobotStudio;
