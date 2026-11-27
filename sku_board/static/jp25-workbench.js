/* JP25-only planning controls. Pure helpers also run in the offline contract tests. */
const JP25Workbench = (() => {
  const active = (c) => c?.suiteKey === "jp-landing-page-25";
  const globalFields = { productNotes: 2000, identityNotes: 1200, styleNotes: 1600,
    productName: 200, promotionCopy: 600, promotionSource: 600 };
  const pageFields = { headline: 160, subtitle: 200, scene: 700, goal: 700, role: 32,
    coreSellingPoint: 240, painPoint: 360, solvedState: 360, visualEvidence: 600,
    quantifiedData: 320, supportingInfo: 360, sellingPointModules: 700, dataProvenance: 24, trustElement: 320, effectType: 80,
    effectTarget: 120, physicalAnchor: 240, effectIntensity: 24, comparisonType: 32,
    beforeState: 360, afterState: 360, evidenceAnchor: 360, sceneMatrix: 700,
    productTruthMode: 32, promotionBadge: 200 };
  const roles = ["Hook", "Prove", "Enrich", "Trust", "Promotion"];
  const roleLabels = {Hook:"Hook · 首屏钩子", Prove:"Prove · 卖点证明", Enrich:"Enrich · 场景丰富", Trust:"Trust · 信任收束", Promotion:"Promotion · 促销展示"};
  const SUITE_COUNT = 34;
  const MAX_PAGE_COUNT = 34;
  const suiteCount = (c) => {
    const saved = c?.suitePages?.length ? Math.max(25, c.suitePages.length) : SUITE_COUNT;
    const raw = Number(c?.suiteCount || c?.count || saved);
    return Number.isFinite(raw) ? Math.min(MAX_PAGE_COUNT, Math.max(1, Math.round(raw))) : SUITE_COUNT;
  };
  const promotionPagesFor = (c) => {
    const count = suiteCount(c);
    return [count - 1, count].filter(n => n >= 1);
  };
  const slotProfile = (c) => c?.suitePages?.length
    ? c.suitePages.every(p => p.jp34LayoutVersion === "apparel-34-slots-v1")
    : suiteCount(c) === 34;
  const pageDefaults = {1:"Hook",2:"Prove",3:"Prove",4:"Enrich",5:"Prove",6:"Prove",7:"Enrich",8:"Prove",9:"Prove",10:"Trust",11:"Prove",12:"Prove",13:"Enrich",14:"Enrich",15:"Enrich",16:"Trust",17:"Prove",18:"Prove",19:"Prove",20:"Enrich",21:"Enrich",22:"Enrich",23:"Enrich",24:"Trust",25:"Trust",26:"Prove",27:"Prove",28:"Prove",29:"Enrich",30:"Prove",31:"Enrich",32:"Enrich",33:"Enrich",34:"Enrich"};
  const pageNames = {1:"套图主视觉",2:"基础信息展示图",3:"用户痛点图",4:"核心卖点图 1",5:"核心卖点图 2",6:"核心卖点图 3",7:"效果对比图",8:"局部结构解析图 1",9:"局部结构解析图 2",10:"局部结构解析图 3",11:"场景穿搭图 1",12:"场景穿搭图 2",13:"场景穿搭图 3",14:"场景穿搭图 4",15:"场景穿搭图 5",16:"材质/面料展示图 1",17:"材质/面料展示图 2",18:"白底图 1",19:"白底图 2",20:"白底图 3",21:"详情首屏主视觉",22:"信任背书图",23:"颜色合集图",24:"用户痛点引入图",25:"解决方案承接图",26:"核心卖点深度图 1",27:"核心卖点深度图 2",28:"核心卖点深度图 3",29:"细节合集图",30:"面料展示",31:"季节/搭配图",32:"生活方式场景 1",33:"生活方式场景 2",34:"生活方式场景 3"};
  const apparel34Names = {...pageNames,1:"首图主视觉",6:"核心卖点图 2（副本）",
    8:"局部结构解析图",9:"局部结构解析图（副本）",10:"局部结构解析图（副本）（副本）",
    14:"场景穿搭图 3（副本）",15:"场景穿搭图 3（副本）",20:"白底图 2（副本）",
    26:"核心卖点深度图",27:"核心卖点深度图（副本）",28:"核心卖点深度图（副本）（副本）"};
  const storyboardLabels = {hero:"首屏印象", colorLineup:"颜色选择", benefitProof:"卖点证明",
    painSolution:"痛点与解决", comparison:"差异对比", lifestyle:"本土使用", craft:"结构与工艺", closing:"总结选择",
    productOnly:"白底单品", productInfo:"基础信息", trust:"真实信任"};
  const drafts = new Map();
  const reports = new Map();
  const html = (v) => String(v ?? "").replace(/[&<>"']/g, s => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[s]));
  const readable = (v) => Array.isArray(v) ? v.map(readable).filter(Boolean).join("；")
    : v && typeof v === "object" ? readable(v.claim || v.description || v.summary || Object.values(v)) : String(v || "");
  function normalize(value = {}) {
    const out = {};
    if (value.referenceMode && !["productCopy", "textDesign"].includes(value.referenceMode)) throw new Error("参考用途无效");
    if (value.referenceMode === "textDesign") out.referenceMode = "textDesign";
    if ("promotionEnabled" in value) {
      if (typeof value.promotionEnabled !== "boolean") throw new Error("促销开关无效");
      out.promotionEnabled = value.promotionEnabled;
    }
    for (const [key, max] of Object.entries(globalFields)) {
      const text = String(value[key] || "").trim();
      if (text.length > max) throw new Error(`锁定说明过长，最多 ${max} 字符`);
      if (text) out[key] = text;
    }
    for (let page = 1; page <= MAX_PAGE_COUNT; page++) {
      const raw = value.pages?.[page] || {}, item = {};
      for (const [key, max] of Object.entries(pageFields)) {
        const text = String(raw[key] || "").trim();
        if (text.length > max) throw new Error(`第 ${page} 页调整过长，最多 ${max} 字符`);
        if (text) item[key] = text;
      }
      if (typeof raw.promotionAllowed === "boolean") item.promotionAllowed = raw.promotionAllowed;
      if (typeof raw.productNameVisible === "boolean") item.productNameVisible = raw.productNameVisible;
      if (raw.textFree === true) item.textFree = true;
      if (Object.keys(item).length) (out.pages ||= {})[page] = item;
    }
    return out;
  }
  function pageContract(c, page) {
    const n = Number(page?.page || page || 0), raw = c?.jp25Workbench?.pages?.[n] || {};
    const plan = page?.carouselPlan || page?.carouselContract || {};
    const promotionOn = Boolean(c?.jp25Workbench?.promotionEnabled) && promotionPagesFor(c).includes(n);
    return {role: plan.role || raw.role || pageDefaults[n] || "Enrich",
      coreSellingPoint: plan.coreSellingPoint || raw.coreSellingPoint || "", painPoint: plan.painPoint || raw.painPoint || "",
      subtitle: plan.subtitle || raw.subtitle || "", sellingPointModules: plan.sellingPointModules || raw.sellingPointModules || "",
      promotionBadge: plan.promotionBadge || raw.promotionBadge || "",
      solvedState: plan.solvedState || raw.solvedState || "", visualEvidence: plan.visualEvidence || raw.visualEvidence || "",
      supportingInfo: plan.supportingInfo || raw.supportingInfo || "",
      quantifiedData: plan.quantifiedData || raw.quantifiedData || "", dataProvenance: plan.dataProvenance || raw.dataProvenance || "",
      trustElement: plan.trustElement || raw.trustElement || "", effectType: plan.effectType || raw.effectType || "",
      effectTarget: plan.effectTarget || raw.effectTarget || "", physicalAnchor: plan.physicalAnchor || raw.physicalAnchor || "",
      effectIntensity: plan.effectIntensity || raw.effectIntensity || "", comparisonType: plan.comparisonType || raw.comparisonType || "",
      beforeState: plan.beforeState || raw.beforeState || "", afterState: plan.afterState || raw.afterState || "",
      evidenceAnchor: plan.evidenceAnchor || raw.evidenceAnchor || "", sceneMatrix: plan.sceneMatrix || raw.sceneMatrix || "",
      productTruthMode: plan.productTruthMode || raw.productTruthMode || ([1,2,3,5,6,10,21,23,24].includes(n) ? "product" : "creative"),
      productNameVisible: (typeof raw.productNameVisible === "boolean" ? raw.productNameVisible : plan.productNameVisible === true),
      promotionAllowed: (typeof raw.promotionAllowed === "boolean" ? raw.promotionAllowed && promotionOn : Boolean(plan.promotionAllowed && promotionOn))};
  }
  function carouselReport(c) {
    // The whole suite is one carousel; audit every page of the requested size.
    const pages = (c?.suitePages || []).filter(p => Number(p.page) >= 1 && Number(p.page) <= suiteCount(c));
    const contracts = pages.map(p => pageContract(c,p));
    const allContracts = (c?.suitePages || []).map(p => pageContract(c,p));
    const first = contracts[0] || {}, approved = contracts.filter(p => p.quantifiedData && ["user","visible"].includes(p.dataProvenance)).length;
    const unsupported = contracts.filter(p => p.quantifiedData && ["unsupported","inferred"].includes(p.dataProvenance)).length;
    const matrix = contracts.some(p => String(p.sceneMatrix || "").split(/[\n|；;]+/).filter(Boolean).length >= 3);
    const comparison = contracts.some(p => ["beforeAfter","comparison","Before/After"].includes(p.comparisonType) && p.beforeState && p.afterState);
    const promotion = !c?.jp25Workbench?.promotionEnabled || (c.jp25Workbench.promotionCopy && c.jp25Workbench.promotionSource
      && contracts.some((p,index)=>promotionPagesFor(c).includes(Number(pages[index].page)) && p.promotionAllowed));
    const missingLayers = pages.filter((page,index)=>page.textPolicy !== "none"
      && !((page.headline || page.visualEnhancement?.approvedCopy?.headline) && (contracts[index].supportingInfo || contracts[index].sellingPointModules)))
      .map(page=>Number(page.page));
    const unboundEffects = allContracts.filter(p=>p.effectType && !(p.effectTarget && p.physicalAnchor));
    const pointKey = (v) => String(v || "").replace(/[\s\u3000・、。,.!?！？/／+＋&＆\-—~〜「」『』（）()\[\]]+/g, "").toLowerCase();
    const stackedPoint = (v) => String(v || "").split(/[・、,，+＋&＆/／|｜；;]+/).filter(x=>x.trim().length >= 2).length >= 2;
    const seenPoints = new Map(), seenTitles = new Map();
    const duplicatePages = [], multiPointPages = [], missingPointPages = [];
    pages.forEach((page, index) => {
      if (page.textPolicy === "none") return;
      const n = Number(page.page), point = String(contracts[index].coreSellingPoint || "").trim();
      if (!point) missingPointPages.push(n); else if (stackedPoint(point)) multiPointPages.push(n);
      if (point) {
        const signature = pointKey(point) + "|" + pointKey(contracts[index].visualEvidence);
        if (seenPoints.has(signature)) duplicatePages.push([seenPoints.get(signature), n]);
        else seenPoints.set(signature, n);
      }
      const title = pointKey(page.title || page.focusTitle || page.headline);
      if (title) {
        if (seenTitles.has(title)) duplicatePages.push([seenTitles.get(title), n]);
        else seenTitles.set(title, n);
      }
    });
    const productNames = contracts.filter(p=>p.productNameVisible === true).length;
    const checks = [
      ["Hook", first.role === "Hook" && first.visualEvidence && (first.painPoint || first.comparisonType)],
      ["Before/After", comparison], ["三场景矩阵", matrix], ["量化数据 ≥2", approved >= 2 && unsupported === 0],
      ["全页三层信息", missingLayers.length === 0], ["特效绑定", unboundEffects.length === 0],
      ["一页一点", missingPointPages.length === 0 && multiPointPages.length === 0],
      ["无重复页", duplicatePages.length === 0],
      ["商品名 ≥3", productNames >= 3], ["卖点/来源", new Set((c?.suitePages||[]).map(p=>p.sourcePointIndex).filter(n=>Number.isInteger(n) && n > 0)).size >= 5],
      ["促销资料", Boolean(promotion)], ["商品参考路由", contracts.some(p=>p.productTruthMode === "product")],
    ];
    if (slotProfile(c)) {
      const proofKinds = new Set(["pain", "benefit", "comparison", "solution", "depth"]);
      const proofMissing = missingLayers.filter(n => proofKinds.has(pages.find(p=>Number(p.page)===n)?.jp34SlotKind));
      const set = (name, label, pass) => { const i = checks.findIndex(x=>x[0]===name); if(i>=0) checks[i]=[label,Boolean(pass)]; };
      set("Hook", "首图主视觉", first.visualEvidence);
      set("Before/After", "第7版位效果对照", contracts[6]?.visualEvidence);
      set("三场景矩阵", "场景按独立版位安排", true);
      if(pages.some(p=>p.jp25PageDirection?.visualPlan?.version===VISUAL_RHYTHM_VERSION)) {
        const row=contracts[pages.findIndex(p=>Number(p.page)===31)] || {};
        const scenes=new Set(String(row.sceneMatrix||"").split(/[\n|；;]+/).map(s=>s.trim().toLowerCase()).filter(Boolean));
        set("场景按独立版位安排", "第31页三场景矩阵", scenes.size>=3);
      }
      set("量化数据 ≥2", "量化数据有据才用", unsupported === 0);
      set("全页三层信息", "卖点页文案层级", proofMissing.length === 0);
      set("商品名 ≥3", "商品名按版位选用", true);
      set("一页一点", "卖点页一页一点", pages.every((p,i)=>!proofKinds.has(p.jp34SlotKind) || (contracts[i].coreSellingPoint && !multiPointPages.includes(Number(p.page)))));
      checks.push(["34版位 · 20轮播＋14详情", pages.length===34 && pages.every((p,i)=>
        p.section===(i<20?"main":"detail") && (p.jp34SlotKind!=="white" || (p.textPolicy==="none" && p.hasHuman===false)))]);
    }
    return {checks, ready: checks.every(x=>x[1]), approved, unsupported, productNames, missingLayers, unboundEffects: unboundEffects.length,
      missingPointPages, multiPointPages, duplicatePages};
  }
  function normalizeCarouselReport(report) {
    const checks = Array.isArray(report?.checks)
      ? report.checks
      : report?.checks && typeof report.checks === "object"
        ? Object.entries(report.checks).map(([key, item]) => [
            item?.label || key,
            Boolean(item?.pass),
          ])
        : [];
    return { ...(report || {}), checks };
  }
  const globals = (c) => Object.fromEntries(Object.entries(normalize(c.jp25Workbench)).filter(([k]) => k !== "pages"));
  const newTaskSettings = (explicit, previousMode) => explicit !== undefined ? normalize(explicit)
    : normalize(previousMode === "textDesign" ? {referenceMode:"textDesign"} : {});
  function fingerprint(value) {
    const text = JSON.stringify(value);
    let a = 2166136261, b = 3339675911;
    for (let i = 0; i < text.length; i++) {
      a = Math.imul(a ^ text.charCodeAt(i), 16777619);
      b = Math.imul(b ^ text.charCodeAt(i), 2246822519);
    }
    return [a, b].map(n => (n >>> 0).toString(16).padStart(8, "0")).join("");
  }
  const revision = (c, page) => {
    const edit = normalize(c.jp25Workbench).pages?.[page] || {};
    const values = [c.suitePlanSignature, c.suitePlanVersion, c.jp25PlanEpoch || "",
      c.model, c.quality, globals(c), edit];
      const robotSpec = (c.suitePages || []).find(p=>Number(p.page)===Number(page))?.robotSpecHash;
      if (robotSpec) {
        // Browser reference lists disappear after reload; server-bound specs do
        // not. Image identity follows the signed page, not a transient UI string.
        values[0]=c.robotBridge?.sessionId||c.suitePlanSignature;
        values.push(robotSpec);
      }
    if (edit.headline || edit.textFree) values.push("jp25-copy-edits-v2");
    const visualPlan = (c.suitePages || []).find(p=>Number(p.page)===Number(page))?.jp25PageDirection?.visualPlan;
    if (visualPlan?.version) values.push(visualPlan);
    return fingerprint(values);
  };
  const current = (c, m) => Boolean(m?.jp25Revision && m.jp25Revision === revision(c, Number(m.suitePage)));
  const remaining = (c) => Array.from({ length: suiteCount(c) }, (_, i) => i + 1)
    .filter(n => !(c.materials || []).some(m => Number(m.suitePage) === n && current(c, m)));
  function samples(c) {
    const pages = (c.suitePages || []).filter(p => Number(p.page) >= 1 && Number(p.page) <= suiteCount(c));
    if (slotProfile(c)) return [1,8,18].filter(n=>pages.some(p=>Number(p.page)===n));
    const text = p => readable([p.role, p.title, p.focusSlot, p.focus, p.objective, p.scene, p.shotType, p.visualEnhancement?.shotConcept]);
    const chosen = [];
    const pick = (match) => {
      const p = pages.find(p => !chosen.includes(Number(p.page)) && match(p)) || pages.find(p => !chosen.includes(Number(p.page)));
      if (p) chosen.push(Number(p.page));
    };
    const structured = pages.some(p => p.carouselPlan || p.carouselContract || c.jp25Workbench?.pages?.[p.page]?.role);
    // Sample the three most informative contracts first once a new plan has
    // authored them. Legacy plans keep their historical sample order.
    if (structured) {
      pick(p => pageContract(c, p).role === "Hook");
      pick(p => Boolean(pageContract(c, p).comparisonType) || /before.after|对比|比較/i.test(text(p)));
      pick(p => String(pageContract(c, p).sceneMatrix || "").split(/[\n|；;]+/).filter(Boolean).length >= 3
        || Boolean(pageContract(c, p).visualEvidence) && /macro|close.up|detail|特写|细节|細部|接写/i.test(text(p)));
    }
    pick(p => /full.body|全身|全体|head.to.toe/i.test(text(p)));
    pick(p => /macro|close.up|detail|特写|细节|細部|接写/i.test(text(p)));
    pick(p => !c.jp25Workbench?.pages?.[p.page]?.textFree && p.textPolicy !== "none"
      && Boolean(c.jp25Workbench?.pages?.[p.page]?.headline || p.headline || p.localizedSellingPointTitle));
    return chosen.slice(0, 3);
  }
  function adoptLegacy(c) {
    // Establish the current baseline once, before edits. Do not adopt unsigned images after an edit.
    if (c.jp25BaselineAdopted || Object.keys(normalize(c.jp25Workbench)).length) return;
    for (const m of c.materials || []) if (!m.jp25Revision) m.jp25Revision = revision(c, Number(m.suitePage));
    c.jp25BaselineAdopted = true;
  }
  function readDraft(c, root) {
    const value = structuredClone(drafts.get(c.id) || c.jp25Workbench || {});
    for (const input of root.querySelectorAll("[data-jp25-field]")) {
      const page = input.dataset.jp25Page;
      const target = page ? ((value.pages ||= {})[page] ||= {}) : value;
      target[input.dataset.jp25Field] = input.type === "checkbox" ? input.checked : input.value;
    }
    const normalized = normalize(value);
    drafts.set(c.id, normalized);
    return normalized;
  }
  function save(c, root) {
    adoptLegacy(c);
    const value = root ? readDraft(c, root) : drafts.get(c.id) || c.jp25Workbench || {};
    const changed = JSON.stringify(normalize(value)) !== JSON.stringify(normalize(c.jp25Workbench));
    c.jp25Workbench = normalize(value);
    drafts.delete(c.id);
    if (changed) c.jp25Report = null;
    return changed;
  }
  function deduplicate(rows) {
    const byHash = new Map();
    for (const r of rows) {
      if (!r.pixelHash) continue;
      const previous = byHash.get(r.pixelHash);
      if (previous) {
        const issue = `与第 ${previous.page} 页像素完全相同`;
        if (!r.issues.includes(issue)) r.issues.push(issue);
        r.visualStatus = r.visualStatus === "pass" ? "needs_review" : r.visualStatus;
      } else byHash.set(r.pixelHash, r);
    }
    return rows;
  }
  function reportKey(c) {
    return fingerprint((c.materials || []).map(m => [m.id, m.suitePage, m.jp25Revision, revision(c, Number(m.suitePage))]));
  }
  function promptText(c, page) {
    const edit = (drafts.get(c.id) || normalize(c.jp25Workbench)).pages?.[page.page] || {};
    const applied = page.userAdjustments || {};
    const changed = [...new Set([...Object.keys(edit), ...Object.keys(applied)])]
      .some(key => (edit[key] || false) !== (applied[key] || false));
    if (changed || !promptReady(page)) return "";
    return String(page.modelPrompt || "");
  }
  function promptReady(page) {
    const v = page?.visualEnhancement || {};
    if (page?.jp25AuthoringVersion !== "jp25-continuous-v1") return page?.jp25SemanticStatus === "pass" && !!v.imagePrompt;
    const copy = v.approvedCopy, prompt = String(v.imagePrompt || "");
    if (page.jp25AuthoringStatus !== "ready" || !prompt.startsWith("Create ") || !copy
      || typeof copy.headline !== "string" || !Array.isArray(copy.labels) || typeof page.hasHuman !== "boolean") return false;
    if (prompt.length > 10000 || copy.headline.length > 240 || copy.labels.length > 6
      || copy.labels.some(s=>typeof s !== "string" || !s.trim() || s.length > 200)
      || /ターゲットの悩み|LPビジュアル提案|キャッチコピー[：:]|商品特長[：:]|目标人群|策划说明/.test(prompt)) return false;
    if (page.textPolicy === "none") return !copy.headline && !copy.labels.length;
    const source = String(page.sourcePointVerbatim || "").match(/キャッチコピー(?:[（(][^\n）)]*[）)])?\s*[:：]?\s*(.+?)(?=\n|商品特長|LPビジュアル提案|$)/);
    const exact = page.userAdjustments?.headline || (page.jp25CopyAuthority === "director-derived" ? "" : source?.[1]?.trim());
    const compact = s => s.replace(/\s+/g, "");
    const lettering = [...prompt.matchAll(/"([^"]+)"|“([^”]+)”|「([^」]+)」/g)].map(m=>m[1] ?? m[2] ?? m[3]).join("");
    return !!copy.headline && (!exact || copy.headline === exact) && [copy.headline,...copy.labels].every(s=>typeof s === "string" && !!s && (compact(prompt).includes(compact(s)) || compact(lettering).includes(compact(s))));
  }
  const VISUAL_RHYTHM_VERSION = "apparel-visual-rhythm-v1";
  function strategyView(brief) {
    const strategy=brief?.strategy || {};
    const groups=[
      ["audience","目标用户画像",[["profile","目标人群"],["motivation","购买动机"],["concerns","购买疑虑"]]],
      ["globalStyle","全局风格",[["aesthetic","视觉审美"],["colorMood","色调"],["emotionalTone","情绪基调"],["casting","人物设定"],["outfit","穿搭设定"],["lighting","光线"],["typography","文字层级"],["informationDensity","信息密度"]]],
      ["mainStrategy","主图销售策略",[["objective","销售任务"],["sequence","浏览顺序"],["proofMethods","证明方式"]]],
      ["detailStrategy","详情页说服策略",[["objective","说服任务"],["sequence","展开顺序"],["proofMethods","证明方式"]]],
    ];
    const read=v=>typeof v==="string"?v.trim():Array.isArray(v)?v.filter(s=>typeof s==="string"&&s.trim()).join(" → "):"";
    const sectionKey=key=>["objective","sequence","proofMethods"].map(k=>read(strategy[key]?.[k])).join("|");
    const complete=groups.every(([key,,fields])=>fields.every(([field])=>read(strategy[key]?.[field])))
      && sectionKey("mainStrategy")!==sectionKey("detailStrategy");
    return `<section class="jp25-strategy" aria-label="前置策略分析"><strong>前置策略分析 · ${complete ? "四项设计提案已填写" : "待补齐"}</strong><p class="jp25-help">这是基于当前资料的用户假设与设计提案，不是已完成的市场调查或产品实测；当前用户要求、商品事实和选定人物参考优先。${complete ? "" : "旧任务与已完成页面保留；点击「只做方案」可更新前置策略。"}</p><div class="jp25-facts">${groups.map(([key,title,fields])=>`<div><strong>${title}</strong>${fields.map(([field,label])=>`<p><b>${label}：</b>${html(read(strategy[key]?.[field])||"待补齐")}</p>`).join("")}</div>`).join("")}</div></section>`;
  }
  function visualRhythmCurrent(c) {
    return !slotProfile(c) || (c.suitePages || []).every(p=>p.jp25PageDirection?.visualPlan?.version === VISUAL_RHYTHM_VERSION);
  }
  function visualRhythmReport(c) {
    const pages = [...(c.suitePages || [])].sort((a,b)=>Number(a.page)-Number(b.page));
    const pairs = [], duplicates = [], seen = new Map();
    const dimensions = ["layout","crop","evidenceMode","actionMode","copyLayout"];
    const planned = pages.filter(p=>p.jp25PageDirection?.visualPlan?.version===VISUAL_RHYTHM_VERSION);
    for (let i=0;i<planned.length;i++) {
      const p=planned[i], v=p.jp25PageDirection.visualPlan;
      if(v.layout!=="catalog") {
        const signature=String(p.jp25PageDirection.composition||"").toLowerCase().replace(/[\s\p{P}\p{S}_]+/gu,"");
        if(signature) { if(seen.has(signature)) duplicates.push([seen.get(signature),Number(p.page)]); else seen.set(signature,Number(p.page)); }
      }
      const a=planned[i-1], prev=a?.jp25PageDirection.visualPlan;
      if(prev && Number(p.page)===Number(a.page)+1 && v.layout!=="catalog" && prev.layout!=="catalog"
          && dimensions.filter(k=>v[k]!==prev[k]).length<2) pairs.push([Number(a.page),Number(p.page)]);
    }
    return {plannedPages:planned.length, similarAdjacentPairs:pairs, duplicateCompositionPairs:duplicates, requiresImageReview:true};
  }
  function exportPrompts(c) {
    return (c.suitePages || []).map(page => {
      const prompt = promptText(c, page);
      return prompt ? `第 ${page.page} 页 · ${page.title || page.role || page.headline || ""}\n\n${prompt}` : "";
    }).filter(Boolean).join("\n\n" + "=".repeat(64) + "\n\n");
  }
  function trialSeed(c, page, references) {
    const original = page && promptText(c, page);
    if (!original) throw new Error("本页提示词待审核或有未应用修改，请先继续策划");
    let prompt = original;
    if (references.length) {
      const localIndexes = new Map();
      references.forEach((reference, index) => {
        const sourceIndex = (c.referenceImages || []).findIndex(item => item === reference || (item.file && item.file === reference.file)) + 1;
        if (sourceIndex) localIndexes.set(sourceIndex, index + 1);
      });
      // One replacement pass prevents a renumbered Image 1 being mapped again.
      prompt = prompt.replace(/\b((?:reference\s+)?image\s+)(\d+)\b/gi,
        (match, prefix, number) => localIndexes.has(Number(number)) ? prefix + localIndexes.get(Number(number)) : match);
      const roles = new Set(['product','detail','usage','person','scene','layout','styleset','package']);
      const mapped = references.map((reference,index) => {
        const role = String(reference.role || '').toLowerCase();
        return `Image ${index + 1}=${roles.has(role) ? role : 'layout'}`;
      }).join('; ');
      const textDesign = (page.jp25ReferenceMode || c.jp25Workbench?.referenceMode) === 'textDesign';
      prompt += '\n\n[REFERENCE MAP] ' + mapped + '. ' + (textDesign
        ? 'The written design controls the target product; uploaded garments are not product facts. '
        : 'Product/detail/usage originals control the exact target product and operation. ') +
        'Person references control identity only. Style/layout/scene references guide craft only; exclude their garments, text, logos and unassigned identities. Follow this page\'s authored scene.';
    }
    return {
      title: `第 ${page.page} 页提示词生图测试`,
      userIntent: prompt, prompt, compiledIntent: prompt,
      promptManuallyEdited: true, verbatimPrompt: true,
      sourcePromptText: original, referenceContextAdded: references.length > 0,
      sourcePromptAuthoringVersion: page.jp25AuthoringVersion || "",
      sourcePromptPage: Number(page.page), sourcePromptTask: c.id,
      count: 1, suiteKey: "", suiteCount: 0, suiteRunId: "", templateKey: "main",
      mode: references.length ? "edit" : "text", referenceImages: references,
      model: c.model, size: c.size, quality: c.quality, lockLevel: c.lockLevel,
    };
  }
  function knowledgeReport(c) {
    return c?.director?.knowledgeReport || c?.suitePages?.[0]?.jp25KnowledgeReport || {};
  }
  function knowledgeView(c, busy) {
    if (!slotProfile(c)) return "";
    const report=knowledgeReport(c), sources=Array.isArray(report.sources)?report.sources:[];
    const rows=Array.isArray(report.pageSources)?report.pageSources:[];
    const status=report.status==="ready" ? `本次策划提供 ${sources.length} 条参考笔记`
      : report.status==="disabled" ? "专用知识库未启用" : report.status==="unavailable" ? "知识目录暂未连接 · 沿用原策划流程"
      : (c.suitePages||[]).length ? "旧方案未记录知识来源 · 原方案与图片保留" : "新方案将按页加载参考笔记";
    const disabled=busy||c.knowledgeArchiving?"disabled":"";
    return `<details class="jp25-knowledge" open><summary>Obsidian 策划知识库 · ${html(status)}</summary>
      <p class="jp25-help">只检索「生图策划知识库」内已评审的设计笔记；按页匹配，不读取整个库。以下是提供给导演的参考，并非模型遵循或成图通过验收的证明。商品事实、用户要求和白底无字规则优先。</p>
      ${sources.length?`<ul class="jp25-knowledge-sources">${sources.map(s=>`<li><strong>${html(s.title)}</strong><span>v${html(s.version)} · ${html(String(s.hash||"").slice(0,12))}</span><code>${html(s.path)}</code><small>提供给第 ${rows.filter(r=>Array.isArray(r.sourceIds)&&r.sourceIds.includes(s.id)).map(r=>Number(r.page)).filter(n=>n>=1&&n<=34).join("、")} 页</small></li>`).join("")}</ul>`:"<p class=\"jp25-help\">暂无本次可用的笔记来源；按当前商品资料正常策划，不补造知识引用。</p>"}
      ${report.fingerprint?`<small>知识快照 ${html(report.fingerprint.slice(0,12))} · 继续缺页沿用此快照${report.truncated?" · 已达到扫描上限":""}</small>`:""}
      <label class="jp25-knowledge-evaluation">人工复盘备注<textarea data-jp25-knowledge-evaluation rows="2" maxlength="2400" placeholder="例如：面料微距清楚，但场景重复；只归档，不自动认定为优秀案例" ${disabled}>${html(c.knowledgeEvaluation||"")}</textarea></label>
      <div class="jp25-actions"><button type="button" class="ghost-btn" data-jp25-action="knowledge-plan" ${disabled}>更新知识并重做方案 · 保留旧图</button><button type="button" class="ghost-btn" data-jp25-action="knowledge-archive" ${disabled||!(c.suitePages||[]).length?"disabled":""}>${c.knowledgeArchiving?"正在归档…":"归档策划与复盘到 Obsidian"}</button></div>
      <p class="jp25-help">重做方案会调用导演；继续缺页不重新读库。归档只写入待评审记录，不复制图片、凭证或对话历史，也不自动进入经验库。</p>
      ${c.knowledgeArchive?.path?`<p role="status">已归档 · 待评审：<code>${html(c.knowledgeArchive.path)}</code></p>`:""}
    </details>`;
  }
  function knowledgeArchivePayload(c, evaluation="") {
    const brief=c?.director?.creativeBrief || c?.suitePages?.[0]?.jp25CreativeBrief || {};
    return {suiteKey:c.suiteKey, title:String(c.title||c.intent||"服装套图策划复盘").slice(0,160),
      evaluation:String(evaluation).slice(0,2400), analysis:{visualAnalysis:brief.visualAnalysis||"",
        narrative:brief.narrative||"",typeRules:brief.typeRules||""}, knowledge:knowledgeReport(c),
      pages:(c.suitePages||[]).slice(0,34).map(p=>({page:Number(p.page),title:p.role||p.focusTitle||"",
        headline:p.headline||"",scene:p.jp25PageDirection?.composition||p.scene||"",prompt:promptText(c,p)||""}))};
  }
  function render(c) {
    if (!active(c)) return "";
    adoptLegacy(c);
    const config = drafts.get(c.id) || normalize(c.jp25Workbench);
    const busy = ["planning", "generating"].includes(c.status) || reports.has(c.id);
    const disabled = busy ? "disabled" : "";
    const pages = c.suitePages || [], selected = samples(c), missing = remaining(c);
    const audit = c.director?.factAudit || {};
    const review = c.director?.creativePassStats || {};
    const continuous = pages.some(p=>p.jp25AuthoringVersion === "jp25-continuous-v1");
    const dna = c.director?.productVisualDNA || pages[0]?.companyCreativeLogic?.productVisualDNA;
    const input = (key, label, placeholder, page = "") => `<label>${label}<textarea data-jp25-field="${key}" ${page ? `data-jp25-page="${page}"` : ""} maxlength="${(page ? pageFields : globalFields)[key]}" rows="2" placeholder="${html(placeholder)}" ${disabled}>${html((page ? config.pages?.[page] : config)?.[key] || "")}</textarea></label>`;
    const fact = (label, value, fallback) => `<div><strong>${label}</strong><p>${html(readable(value) || fallback)}</p></div>`;
    const report = c.jp25Report;
    const staleReport = report && report.key !== reportKey(c);
    const carousel = normalizeCarouselReport(
      c.director?.carouselContract || carouselReport({...c, jp25Workbench: config}),
    );
    const promptPreview = (page, edit) => {
      if (page.visualEnhancement?.imagePrompt) return promptText(c, page) || "当前提示词待审核或有未应用的修改，请先继续策划。";
      const layers = {...page.visualEnhancement?.companyPromptLayers};
      if (edit.headline) {
        const old = [...new Set([page.headline, page.localizedSellingPointTitle,
          page.visualEnhancement?.localizedHeadline].filter(Boolean))].sort((a,b) => b.length - a.length);
        for (const [key, raw] of Object.entries(layers)) {
          let value = String(raw);
          for (const headline of old) value = value.split(headline).join(edit.headline);
          layers[key] = value;
        }
      }
      if (edit.scene && Object.keys(layers).length) {
        layers.visualNarrative = edit.scene;
        layers.emotionAnchor = "Use the distinct source-supported emotions described in the user-directed scene.";
        layers.hardConstraints = "Freeze the written product, assigned person, complete current source and approved Japanese copy. The user-directed scene owns photography and panel geometry.";
        if (edit.goal) layers.taskAnchor = edit.goal;
        const headline = edit.headline || page.headline || page.localizedSellingPointTitle || "";
        const labels = (page.copyLabels || []).join(" / ");
        layers.layoutAndCopy = "Follow the panel arrangement and reading order in the user-directed scene. "
          + (headline ? `Use the approved Japanese headline exactly: 「${headline}」. ` : "")
          + (labels ? `Approved short labels only: ${labels}. ` : "")
          + "No previous panel geometry, extra claim or decorative module overrides that scene.";
      }
      if (edit.textFree || (!edit.headline && page.textPolicy === "none")) {
        layers.layoutAndCopy = "Preserve the authored scene and panel geometry. No visible text, lettering, labels or pseudo-glyphs.";
      }
      return Object.entries(layers).map(([key,value]) => `${key}: ${value}`).join("\n\n");
    };
    return `<section class="jp25-workbench" data-jp25-workbench aria-label="日本服装套图方案工作台">
      ${typeof PromptAgent !== 'undefined' && (typeof RobotSuiteBridge === 'undefined' || !RobotSuiteBridge.shouldUse(c) || PromptAgent.busy(c)) ? PromptAgent.render(c) : ''}
      ${knowledgeView(c,busy)}
      <header><div><span class="jp25-eyebrow">JAPAN · ${suiteCount(c)} IMAGES</span><h3>先定方案，再看样图</h3><p>${slotProfile(c) ? "20张轮播＋14张详情 · 按34个独立版位生成；副本版位分别策划，不复制画面" : "当前商品特征 → 逐页场景与证据 → 提示词 → 卖点与画面检查 → 试样"}</p></div><span class="jp25-count">${pages.length}/${suiteCount(c)} 页方案</span></header>
      ${slotProfile(c) ? `<details class="jp25-slot-outline" open><summary>34版位顺序 · 01—20轮播 / 21—34详情</summary><ol>${Object.entries(apparel34Names).map(([n,name])=>`<li><b>${String(n).padStart(2,"0")}</b><span>${html(pages.find(p=>Number(p.page)===Number(n))?.role || name)}</span><small>${Number(n)<=20?"轮播":"详情"}</small></li>`).join("")}</ol></details>` : ""}
      ${pages.length && c.suitePlanVersion !== "director-v52-suite-direction" ? `<p class="jp25-help">当前仍是旧版方案。点击「只做方案」或「先试 3 张」将按新的提示词方法重新策划；旧成图会保留。</p>` : ""}
      ${continuous ? `<p class="jp25-help" role="status">同一导演连续创作：${Number(review.formatCheckedPages) || pages.filter(promptReady).length}/${suiteCount(c)} 页已完成。已检查页码、来源对应和实际文案；没有额外审稿模型重写画面，成图效果请核对试样。</p>` : ""}
      ${review.suiteDirectionVersion ? `<p class="jp25-help">整套画面已安排 ${Number(review.directionPages) || 0}/${suiteCount(c)} 页。展开单页可看具体构图；延伸页按自己的任务写标题，商品与人物继续保持统一。</p>` : ""}
      ${review.semanticReviewVersion && review.semanticReviewVersion !== "jp25-source-semantic-v4-coherence" ? `<p class="jp25-help" role="status">旧版检查结果待更新。继续做方案会核对单页目的、场景动作、文案对应和商品锁定范围；原有方案与成图保留。</p>` : review.semanticReviewVersion ? `<p class="jp25-help" role="status">卖点与画面检查：${Number(review.semanticReviewedPages) || 0}/${suiteCount(c)} 页通过${review.semanticBlockedPages?.length ? `；未通过页：${html(review.semanticBlockedPages.join("、"))}。继续做方案会修正这些页面，通过后再生成。` : "。检查会核对来源证据、单页目的、场景动作、文案对应和商品锁定范围；成图效果需看试样。"}</p>` : ""}
      <div class="jp25-actions">
        <button type="button" class="ghost-btn" data-jp25-action="plan" ${disabled}>只做方案（生成提示词）</button>
        <button type="button" class="ghost-btn" data-jp25-action="export-prompts" ${exportPrompts(c) ? "" : "disabled"}>${continuous ? "导出完整提示词 TXT" : "导出已审核提示词 TXT"}</button>
        <button type="button" class="primary-btn" data-jp25-action="sample" ${disabled}>先试 3 张</button>
        <button type="button" class="ghost-btn" data-jp25-action="remaining" ${disabled}>继续剩余图片</button>
        <button type="button" class="ghost-btn" data-jp25-action="all" ${disabled}>生成整套 ${suiteCount(c)} 图</button>
      </div>
      <p class="jp25-help">只做方案会调用导演模型，生成可复制的完整提示词，无需连接生图服务。导出仅包含${continuous ? "格式完整" : "当前已审核"}且没有待应用修改的页面。${slotProfile(c) ? "先试第1、8、18版位，分别检查首图、结构特写和无字白底。" : "试样按全身展示、细节、带字卖点优先选 3 页。"}${c.materials?.length ? `当前 ${suiteCount(c) - missing.length}/${suiteCount(c)} 张与已保存方案一致。` : ""}</p>
      <details class="jp25-locks" ${pages.length ? "" : "open"}><summary>商品、人物与视觉锁定 <small>全局调整会重新策划整套</small></summary>
        <label class="jp25-reference-mode">这些参考图用来做什么？<select data-jp25-field="referenceMode" ${disabled}><option value="productCopy" ${config.referenceMode !== "textDesign" ? "selected" : ""}>真实商品原图 · 保留原款外观</option><option value="textDesign" ${config.referenceMode === "textDesign" ? "selected" : ""}>参考版式和人物 · 商品按文字需求设计</option></select></label>
        <p class="jp25-help">每个任务从当前资料提取自己的商品结构与颜色。文字设计模式中，上传图只供版式和人物参考。新任务只记住参考用途，商品说明、逐页修改和检查结果只保留在本任务。切换用途后须重新做方案；原有成图保留。</p>
        ${pages[0]?.productIdentityContract ? `<div class="jp25-facts">${fact("当前商品的全套特征", pages[0].productIdentityContract, "")}${fact("未确认的商品特征", review.productUnknowns, "没有额外未确认项")}</div>` : pages[0]?.writtenProductIdentity ? `<div class="jp25-facts">${fact("全套共用的文字商品设计", pages[0].writtenProductIdentity, "")}</div>` : ""}
        ${pages[0]?.renderProductConstruction ? `<div class="jp25-facts">${fact("整套共用的可见商品结构", pages[0].renderProductConstruction, "")}${fact("共用人物外观 · 仅在入镜时保持", pages[0].renderPersonIdentity, "沿用指定人物参考；未观察的外观不补写")}</div><p class="jp25-help">商品结构随提示词一起发送，只约束画面内可见的商品部位。每页颜色、局部裁切和普通对比款仍按该页方案；设计选择不作为已验证的商品事实。</p>` : ""}
        <div class="jp25-facts">${fact("用户提供的事实", audit.provided, "待从商品资料整理")}${fact(config.referenceMode === "textDesign" ? "参考图识别 · 只供人物与视觉参考" : "AI 从原图识别 · 请核对", audit.visible || dna, "待上传原图并策划")}${fact("推断 / 待核实 · 不直接写入文案", [audit.inferred, audit.blocked], "没有依据的数字、评价与承诺不补写")}</div>
        ${dna ? `<details><summary>查看商品外观识别</summary><p class="jp25-help">${html(readable(dna))}</p></details>` : ""}
        <div class="jp25-fields">${input("productName", "商品名", "填写要印在至少 3 张主图上的准确商品名")}${input("productNotes", "商品锁定补充", "填写已确认的结构、颜色、材质；未知信息留空")}${input("identityNotes", "人物锁定补充", "沿用哪张人物原图；保持脸型、发型等特征")}${input("styleNotes", "整套视觉与日文风格", "色板、光线、留白、字体氛围和日文语气")}</div>
        <div class="jp25-promotion"><label class="jp25-checkbox"><input type="checkbox" data-jp25-field="promotionEnabled" ${config.promotionEnabled ? "checked" : ""} ${disabled}>启用促销页</label><span>默认关闭；没有真实促销资料时不生成价格、折扣或购买引导。</span>${config.promotionEnabled ? `<div class="jp25-fields">${input("promotionCopy", "促销展示文案", "例如：期間限定 10%OFF（只写已确认内容）")}${input("promotionSource", "促销资料来源", "例如：活动配置、运营确认单或后台活动编号")}</div>` : ""}</div>
      </details>
      ${slotProfile(c) ? (()=>{ const r=visualRhythmReport(c); const pairs=[...r.duplicateCompositionPairs,...r.similarAdjacentPairs]; return `<section class="jp25-storyboard" aria-label="整套视觉节奏"><strong>整套视觉节奏 · 已编排 ${r.plannedPages}/34 页</strong><p>${visualRhythmCurrent(c) ? "分屏、演示、结构图解、细节与三场景矩阵交替安排；白底图保持无字。" : "当前为旧版提示词。点击「只做方案」可更新视觉分镜，已有图片保留。"}</p><small>${pairs.length ? html("需要复核的相似页面："+pairs.map(p=>p.join(" / ")).join("；")) : "未发现完全重复的已编排画面说明；这不代表成图已通过视觉检查。"}</small></section>`; })() : ""}
      ${pages.length ? `<details class="jp25-overview" ${c.materials?.length ? "" : "open"}><summary>${suiteCount(c)} 页方案总览 <small>展开单页编辑日文、用途与场景</small></summary><div class="jp25-plan-list">${pages.map(p => {
        const n = Number(p.page), edit = config.pages?.[n] || {}, material = (c.materials || []).find(m => Number(m.suitePage) === n);
        const board = p.visualEnhancement?.storyboard;
        const contract = pageContract({...c, jp25Workbench: config}, p);
        const direction = p.jp25PageDirection;
        const failures = review.semanticFailures?.[n] || [];
        const copy = edit.textFree || (!edit.headline && p.textPolicy === "none") ? "纯画面 · 不加文字" : edit.headline || p.headline || p.localizedSellingPointTitle || "按原方案文案";
        return `<details class="jp25-page" id="jp25-slot-${n}"><summary><b>${String(n).padStart(2, "0")}</b><span><strong>${html(p.jp34LayoutVersion ? p.role : pageNames[n] || p.title || p.focus || `第 ${n} 页`)}</strong><small>${html(copy)}</small></span><em>${(p.section || (n <= 10 ? "main" : "detail")) === "main" ? "轮播" : "详情"}${selected.includes(n) ? " · 试样" : ""}${material ? current(c, material) ? " · 已生成" : " · 待更新" : ""}</em></summary>
          ${failures.length ? `<p class="jp25-help">画面待修正：${html(failures.join("；"))}</p>` : ""}
          ${p.visualEnhancement?.approvedCopy ? `<section class="jp25-print-copy" aria-label="第 ${n} 页上图文案"><strong>实际印在图片上的文字</strong><p>${edit.textFree || p.textPolicy === "none" ? "纯画面，不添加文字" : html([edit.headline || p.visualEnhancement.approvedCopy.headline, ...(p.visualEnhancement.approvedCopy.labels || [])].filter(Boolean).join(" · "))}</p><small>策划说明仅用于设计；图片只允许使用这里的标题和短标签。</small></section>` : ""}
          ${direction ? `<section class="jp25-storyboard"><strong>本页画面安排</strong><p>${html(direction.composition)}</p><small>${p.jp25CopyAuthority === "user-exact" ? "标题沿用你逐字指定的文案" : p.jp25CopyAuthority === "source-exact" ? "本页承接原始卖点标题" : "标题围绕本页任务创作，原始卖点仍完整保留"}</small>${direction.visualPlan?.version===VISUAL_RHYTHM_VERSION ? `<div class="jp25-visual-plan"><strong>逐页视觉分镜</strong><p>版式：${html(direction.visualPlan.layout)} · 景别：${html(direction.visualPlan.crop)}</p><p>证据方式：${html(direction.visualPlan.evidenceMode)} · 动作：${html(direction.visualPlan.actionMode)}</p><p>文案排布：${html(direction.visualPlan.copyLayout)}</p><p>${html(direction.visualPlan.zones)}</p><small>以上为生成约束，非图片验收结果；用户明确指定的场景与无字要求优先。</small></div>` : ""}</section>` : ""}
          ${board ? `<section class="jp25-storyboard" aria-label="第 ${n} 页成品画面策划"><div class="jp25-storyboard-heading"><strong>成品画面策划</strong><span>${html(storyboardLabels[board.pageType] || "卖点证明")}</span></div><dl>${[
            ["这页要说服买家", edit.goal || board.conversionGoal], ["买家疑问", board.customerQuestion],
            ["可见证据", board.visibleProof], ["情绪变化", board.emotion], ["阅读顺序", board.readingOrder]
          ].map(([label,value]) => `<div><dt>${label}</dt><dd>${html(value)}</dd></div>`).join("")}</dl>${edit.goal || edit.scene ? `<p class="jp25-help">用途或场景已调整，请核对证据、动作与提示词是否仍然一致。</p>` : ""}</section>` : `<p class="jp25-help">${p.jp25AuthoringVersion === "jp25-continuous-v1" ? html(p.scene || "画面说明见完整提示词。") : "本页还没有成品画面策划。重新只做方案后可查看买家疑问、可见证据与阅读顺序。"}</p>`}
          <p class="jp25-help">用途：${html(edit.goal || board?.conversionGoal || p.objective || p.focus || p.role || "见原方案")}<br>场景：${html(edit.scene || p.visualEnhancement?.companyPromptLayers?.visualNarrative || p.scene || p.visualEnhancement?.shotConcept || "见原方案")}<br>人物 / 产品动作：${html(p.visualEnhancement?.companyPromptLayers?.visualNarrative ? "见上方最终画面描述" : p.visualEnhancement?.actionDirection || p.pose || "见原方案")}</p>
          ${p.visualEnhancement?.companyPromptLayers || p.visualEnhancement?.imagePrompt ? `<details class="jp25-prompt-preview"><summary>查看导演生成的提示词${p.visualEnhancement?.imagePrompt ? " · 可直接复制生图" : " · 旧版分析"}</summary><p class="jp25-help">${p.visualEnhancement?.imagePrompt ? "完整画面描述和商品约束已合并。另一个工具使用时，请按本页人物、商品、风格用途附图；参考图顺序由实际上传决定。" : "这里是旧版七层分析。重新只做方案，可获得完整生图提示词。"}</p><textarea readonly rows="12" aria-label="第 ${n} 页导演提示词">${html(promptPreview(p, edit))}</textarea>${promptText(c,p) ? `<button type="button" class="ghost-btn" data-jp25-action="copy-prompt" data-jp25-page="${n}">复制本页提示词</button><button type="button" class="ghost-btn" data-jp25-action="test-prompt" data-jp25-page="${n}" ${disabled}>测试本页生图</button>` : ""}</details>` : ""}
          <div class="jp25-fields">${input("headline", "日文标题覆盖", p.headline || "留空沿用原方案", n)}${input("goal", "本页表达什么", p.objective || p.focus || "留空沿用原方案", n)}${input("scene", "本页场景 / 镜头调整", p.scene || "留空沿用原方案", n)}</div>
          <details class="jp25-carousel-contract"><summary>轮播转化约束 · ${html(roleLabels[contract.role] || contract.role)}</summary>
            <div class="jp25-contract-grid">
              <label>叙事角色<select data-jp25-field="role" data-jp25-page="${n}" ${disabled}>${roles.map(role=>`<option value="${role}" ${contract.role===role?"selected":""}>${html(roleLabels[role])}</option>`).join("")}</select></label>
              <label>商品事实路由<select data-jp25-field="productTruthMode" data-jp25-page="${n}" ${disabled}><option value="product" ${contract.productTruthMode==="product"?"selected":""}>商品结构页 · 附商品原图</option><option value="creative" ${contract.productTruthMode!=="product"?"selected":""}>创意场景页 · 人物/风格参考</option></select></label>
              ${["coreSellingPoint","subtitle","sellingPointModules","painPoint","solvedState","visualEvidence","supportingInfo","quantifiedData","dataProvenance","trustElement","effectType","effectTarget","physicalAnchor","effectIntensity","comparisonType","beforeState","afterState","evidenceAnchor","sceneMatrix","promotionBadge"].map(key=>input(key, {coreSellingPoint:"单一核心卖点",subtitle:"副标题（补充主标题）",sellingPointModules:"卖点模块 · 标题 | 一句话 | 图标类型（每行一条，最多 3 条）",painPoint:"用户痛点",solvedState:"解决后状态",visualEvidence:"画面必须证明什么",supportingInfo:"第三信息层 · 辅助说明",quantifiedData:"量化数据（无依据留空）",dataProvenance:"数据来源 user / visible / unsupported",trustElement:"信任信息（无依据留空）",effectType:"视觉特效类型",effectTarget:"特效服务的卖点",physicalAnchor:"产品物理锚点",effectIntensity:"特效强度 subtle / moderate / strong",comparisonType:"对比类型 beforeAfter / comparison",beforeState:"Before 状态",afterState:"After 状态",evidenceAnchor:"对比证据锚点",sceneMatrix:"三场景矩阵（每行一个场景）",promotionBadge:"促销标签文字（价格/折扣，纯展示）"}[key] || key, "仅填写已确认信息；未知留空", n)).join("")}
              <label class="jp25-checkbox"><input type="checkbox" data-jp25-field="productNameVisible" data-jp25-page="${n}" ${contract.productNameVisible ? "checked" : ""} ${disabled}>本页明确展示商品名</label>
              ${config.promotionEnabled && promotionPagesFor(c).includes(n) ? `<label class="jp25-checkbox"><input type="checkbox" data-jp25-field="promotionAllowed" data-jp25-page="${n}" ${contract.promotionAllowed ? "checked" : ""} ${disabled}>本页允许展示促销标签</label>` : ""}
            </div>
            <p class="jp25-help">${suiteCount(c)} 页共用一套轮播规范：每页一个核心卖点、一套多层文案（主标题 / 副标题 / 卖点模块 / 辅助信息）、一个绑定产品部位的特效。量化数据必须标注来源，禁止补写测试、评分、认证或折扣；促销只放在最后 1–2 张，且只能是价格标签或徽章。</p>
          </details>
          <label class="jp25-checkbox"><input type="checkbox" data-jp25-field="textFree" data-jp25-page="${n}" ${edit.textFree ? "checked" : ""} ${disabled}>本页使用纯画面，不添加文字</label></details>`;
      }).join("")}</div></details>` : `<div class="jp25-empty">上传商品参考图、填写需求后，可先做方案，也可直接试样或生成整套。</div>`}
      ${(() => {
        const brief = c?.director?.creativeBrief;
        if (!brief) return "";
        const report = c?.director?.creativeBriefReport || {};
        const checks = report.checks ? Object.values(report.checks) : [];
        const cell = (v) => `<td style="padding:6px 8px;border-top:1px solid var(--color-border-tertiary);vertical-align:top">${html(v)}</td>`;
        const rows = (brief.sellingPoints || []).map(r => `<tr>${cell(r.source)}${cell(r.scene)}${cell(r.metaphor)}${cell((r.pages || []).join(", ") || "未分配")}${cell(r.role || "")}</tr>`).join("");
        const palette = ["primary", "secondary", "accent"].map(k => brief.palette?.[k] ? `${k} ${brief.palette[k]}` : "").filter(Boolean).join(" · ");
        return `<details class="jp25-brief" open><summary>策划依据 · 视觉分析 / 卖点扩展 / 叙事规划</summary>
          ${strategyView(brief)}
          <p>${html(brief.visualAnalysis || "")}</p>
          <ul>${(brief.visualDetails || []).map(d => `<li>${html(d)}</li>`).join("")}</ul>
          <table style="width:100%;border-collapse:collapse;font-size:12px"><thead><tr>${["原始卖点", "场景化表达", "视觉隐喻", "分配图片", "角色"].map(h => `<th style="text-align:left;padding:6px 8px;font-weight:500">${h}</th>`).join("")}</tr></thead><tbody>${rows}</tbody></table>
          ${brief.narrative ? `<p>${html(brief.narrative)}</p>` : ""}
          ${palette ? `<p>统一色板：${html(palette)}</p>` : ""}
          ${checks.length ? `<div class="jp25-audit-grid">${checks.map(i => `<span class="${i.pass ? "pass" : "pending"}"><b>${i.pass ? "✓" : "!"}</b>${html(i.label)}</span>`).join("")}</div>` : ""}
        </details>`;
      })()}
      <section class="jp25-carousel-audit" aria-label="轮播契约验收"><div><strong>轮播模板验收</strong><small>只检查策划字段，不代替成图复核</small></div><div class="jp25-audit-grid">${(carousel.checks || []).map(item=>`<span class="${item[1] ? "pass" : "pending"}"><b>${item[1] ? "✓" : "!"}</b>${html(item[0])}</span>`).join("")}</div><p class="jp25-help">${carousel.ready ? "结构化策划已满足全部门槛，可进入试样。" : "还有门槛待补齐；重新只做方案会让导演按这些字段补齐，不会凭空添加促销或数据。"}</p></section>
      <div class="jp25-save"><button type="button" class="ghost-btn" data-jp25-action="save" ${disabled}>保存调整</button><small data-jp25-dirty>${drafts.has(c.id) ? "有未保存调整" : "逐页调整只影响对应页；留空表示沿用原方案。生成前会自动保存。"}</small></div>
      <details class="jp25-report" ${report || reports.has(c.id) ? "open" : ""}><summary>独立成图检查 <small>只出报告，不自动重绘</small></summary>
        <p class="jp25-help">尺寸与完全重复检查无需模型；视觉检查会调用导演模型，核对原图、日文与卖点，仅供人工复核。</p>
        <div class="jp25-actions"><button type="button" class="ghost-btn" data-jp25-action="size-report" ${busy || !c.materials?.length ? "disabled" : ""}>检查尺寸与重复</button><button type="button" class="ghost-btn" data-jp25-action="visual-report" ${busy || !c.materials?.length ? "disabled" : ""}>加做视觉检查</button>${reports.has(c.id) ? `<button type="button" class="ghost-btn" data-jp25-action="cancel-report">停止检查</button>` : ""}${report ? `<button type="button" class="ghost-btn" data-jp25-action="export-report">导出报告</button>` : ""}</div>
        ${reports.has(c.id) ? `<p role="status">正在检查 ${report?.results?.length || 0}/${c.materials?.length || 0} 张…</p>` : ""}
        ${report ? `<p class="jp25-help">${html(report.checkedAt || "")}${staleReport ? " · 方案或成图已变化，请重新检查" : ""}</p>${report.warning ? `<p role="status">${html(report.warning)}</p>` : ""}<div class="jp25-report-rows">${(report.results || []).map(r => `<div><b>第 ${r.page} 页</b><span>${r.width ? `${r.width}×${r.height}` : "尺寸未确认"} · ${r.visualStatus === "pass" ? "视觉未发现问题" : r.visualStatus === "needs_review" ? "需要复核" : "视觉未检查"}</span><p>${html(r.issues?.join("；") || "尺寸检查未发现问题")}</p>${r.observedCopy ? `<small>识别文字：${html(r.observedCopy)}</small>` : ""}</div>`).join("")}</div>` : ""}
      </details>
    </section>`;
  }
  return { active, normalize, newTaskSettings, globals, revision, current, remaining, samples, adoptLegacy, readDraft, save, deduplicate, reportKey, promptText, promptReady, exportPrompts, trialSeed, render, reports, pageContract, carouselReport, normalizeCarouselReport, visualRhythmCurrent, visualRhythmReport, knowledgeReport, knowledgeArchivePayload, SUITE_COUNT, MAX_PAGE_COUNT, suiteCount, promotionPagesFor, pageNames, pageDefaults };
})();
if (typeof module !== "undefined") module.exports = JP25Workbench;
