"use strict";
const assert = require("node:assert/strict");
const {createController, normalizeForm, contentSignature} = require("../static/cod-prompt-generator.js");
const form = normalizeForm({product:"投屏线", points:["高清直连"], audience:"家庭用户", coreMessage:"连接方便"});
const plan = {status:"ready", positioning:"家庭直连", facts:[], candidates:{
  headlines:[{id:"headlines-1",zh:"高清直连",local:"大画面で楽しむ",needsConfirmation:false}],
  points:[{id:"points-1",zh:"连接方便",local:"手軽につなぐ",needsConfirmation:false}],
  trust:[{id:"trust-1",zh:"证书待核实",local:"認証を確認",needsConfirmation:true}]
}};
const project = (revision=1,status="draft",salesPlan) => ({id:"a".repeat(32),revision,currentRevision:revision,status,form, references:[],outline:[],suitePages:[],hooks:[],masterPrompt:"",...(salesPlan ? {salesPlan} : {})});
const storage = () => { const map = new Map(); return {getItem:key=>map.get(key),setItem:(key,value)=>map.set(key,value)}; };

(async () => {
  const calls = [];
  const request = async (url, options={}) => {
    calls.push([url,options]);
    if (url.endsWith("/upload")) return {project:project()};
    if (url.endsWith("/plan-sales")) return {project:project(2,"sales_ready",plan)};
    if (url.endsWith("/confirm-sales")) return {project:project(3,"sales_confirmed",{...plan,status:"confirmed",selection:options.json.selection})};
    if (url.endsWith("/generate")) return {project:project(4,"planning",{...plan,status:"confirmed",selection:[]})};
    if (url.includes("render-queues")) return {queues:[]};
    throw new Error("unexpected request "+url);
  };
  const app = createController({request,initialForm:form,draftStorage:storage(),schedule:()=>123});
  await app.startWorkflow();
  assert.equal(app.state.project.status,"sales_ready");
  assert.equal(calls.some(([url])=>url.endsWith("/generate")),false,"planning must stop before image prompt generation");
  app.setSalesCandidate("headlines-1",{local:"自分で選んだ見出し"});
  await app.confirmSales();
  assert.equal(app.state.project.salesPlan.selection[0].local,"自分で選んだ見出し");
  assert.equal(calls.some(([url])=>url.endsWith("/generate")),false,"confirmation alone must not spend another model call");
  await app.startWorkflow();
  assert.equal(calls.filter(([url])=>url.endsWith("/generate")).length,1);

  const saved = storage();
  const draftApp = createController({request,initialForm:form,draftStorage:saved});
  draftApp.state.project = project(2,"sales_ready",plan);
  draftApp.setSalesCandidate("points-1",{local:"編集したコピー"});
  const restored = createController({request,initialForm:form,draftStorage:saved});
  restored.state.project = project(2,"sales_ready",plan);
  assert.equal(restored.salesDraft().find(item=>item.id==="points-1").local,"編集したコピー");
  restored.state.project = {...project(2,"sales_ready",plan), id:"b".repeat(32)};
  assert.equal(restored.salesDraft().find(item=>item.id==="points-1").local,"手軽につなぐ","drafts must be scoped to product and revision");
  restored.setSalesCandidate("trust-1",{selected:true});
  const before = calls.length;
  await restored.confirmSales();
  assert.equal(calls.length,before,"unverified selected claim cannot be confirmed without evidence");
  assert.notEqual(contentSignature(form),contentSignature({...form,coreMessage:"新的主张"}));

  let resolvePlan;
  const pending = new Promise(resolve=>{resolvePlan=resolve;});
  const racing = createController({request:async url=>url.endsWith("/upload") ? {project:project()} : pending, initialForm:form});
  const work = racing.planSales();
  await new Promise(resolve=>setImmediate(resolve));
  racing.newProduct();
  resolvePlan({project:project(2,"sales_ready",plan)});
  await work;
  assert.equal(racing.state.project,null,"late sales response cannot repaint another product");
  assert.equal(racing.state.form.coreMessage,"");
  console.log("Sales workflow, confirmation, evidence, draft recovery and request isolation passed.");
})().catch(error=>{console.error(error);process.exitCode=1;});
