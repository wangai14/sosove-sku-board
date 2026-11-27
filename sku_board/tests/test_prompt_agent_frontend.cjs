const assert=require('node:assert/strict');
const agent=require('../static/prompt-agent.js');
const fs=require('node:fs');
const p=n=>({page:n,title:'Independent '+n,slotName:'版位',section:n<=20?'main':'detail',goal:'Purpose',
 scene:'Scene',mood:'Mood',lighting:'Side light',effects:'None',headline:'日文',labels:[],sellingPoints:['Visible'],
 resolvedPrompt:'Create a complete independent frame '+n,specHash:'hash-'+n,promptHash:'prompt-'+n});
const state=()=>({sessionId:'PA-'+'a'.repeat(24),revision:0,pages:[],accepted:{},jobs:[],turns:[],analysis:{},globalStyle:{}});
assert.deepEqual(agent.parsePages('1-3,16，34'),[1,2,3,16,34]);
assert.throws(()=>agent.parsePages('1-99'));assert.throws(()=>agent.parsePages('1,x'));
let c={id:'robot',suiteKey:'jp-landing-page-25',status:'draft',model:'gpt-image-2.5-sunburst',size:'1500x2000',quality:'high',materials:[{id:'old-image'}]};
let s=state(),calls=[],images=0;
const ctx={canStart:()=>true,refresh:()=>{},copy:async value=>calls.push({copy:value}),
 requirements:()=> 'Japanese apparel brief',references:()=>[{file:new File(['image'],'product.png'),name:'product.png'}],bindings:()=>[{index:1,role:'product'}],
 waitJob:async payload=>{images++;return {ok:true,materials:[{id:'new-image',previewUrl:'/api/sku-board/ai-image-output/new'}]};},
 api:async(url,opts)=>{
   calls.push({url,opts});
   if(url.endsWith('/chat')){
     assert.ok(opts.body.get('reference0') instanceof File);
     const numbers=JSON.parse(opts.body.get('pageNumbers'));
     for(const n of numbers){s.pages=s.pages.filter(p=>p.page!==n);s.pages.push(p(n));}
     s.revision++;s.turns.push({role:'assistant',text:'<script>injection</script>',pages:numbers});
     return {ok:true,agent:JSON.parse(JSON.stringify(s))};
   }
   if(url.endsWith('/accept')){const payload=JSON.parse(opts.body);for(const r of payload.pages)s.accepted[r.page]=r.specHash;return {ok:true,agent:JSON.parse(JSON.stringify(s))};}
   if(url.endsWith('/render')){
     assert.equal(opts.body.has('prompt'),false,'renderer must resolve the accepted prompt on the server');
     assert.equal(opts.body.get('specHash'),'hash-1');
     assert.equal(opts.body.get('model'),'gpt-image-2.5-sunburst');
     return {ok:true,pending:true,jobId:'AIJ-ONE'};
   }
   if(url.endsWith('/session'))return {ok:true,agent:JSON.parse(JSON.stringify(s))};
   throw Error(url);
 }};
(async()=>{
 let html=agent.render(c);assert.ok(html.includes('聊天不触发生图'));
 agent.input(c,'targets','1');await agent.action(c,'send',ctx);
 assert.equal(images,0);assert.equal(c.promptAgent.state.pages.length,1);
 html=agent.render(c);assert.ok(html.includes('&lt;script&gt;injection&lt;/script&gt;'));assert.ok(!html.includes('<script>injection</script>'));
 await assert.rejects(agent.action(c,'render',ctx),/先采纳/);assert.equal(images,0);
 await agent.action(c,'accept',ctx);await agent.action(c,'render',ctx);
 assert.equal(images,1);assert.equal(c.materials[0].id,'old-image');
 assert.equal(c.promptAgent.jobs[0].status,'success');
 await agent.action(c,'sync',ctx);assert.equal(images,1,'sync must not resubmit a completed image');
 await agent.action(c,'new-session',ctx);assert.equal(c.promptAgent.jobs[0].materials[0].id,'new-image');
 assert.equal(c.promptAgent.history.length,1,'old session remains accessible');
 const originalApi=ctx.api;
 c={id:'batch',suiteKey:'jp-landing-page-25',status:'draft',materials:[]};s=state();calls=[];
 ctx.api=async(url,opts)=>{const result=await originalApi(url,opts);if(url.endsWith('/chat'))await agent.action(c,'stop-next',ctx);return result;};
 await agent.action(c,'plan-missing',ctx);
 assert.equal(c.promptAgent.state.pages.length,3,'stop saves the current batch and stops future requests');
 assert.equal(calls.filter(r=>r.url?.endsWith('/render')).length,0);
 const app=fs.readFileSync(require.resolve('../static/app.js'),'utf8');
 assert.ok(app.includes('PromptAgent.action(c,promptAgentButton.dataset.promptAgentAction'));
 assert.ok(app.includes("PromptAgent.busy(conversation)"));
 console.log('Prompt robot UI: image-bearing chat, no auto-generation, explicit adoption, exact server prompt, output recovery, history, escaping and stop-next passed.');
})().catch(error=>{console.error(error);process.exitCode=1});
