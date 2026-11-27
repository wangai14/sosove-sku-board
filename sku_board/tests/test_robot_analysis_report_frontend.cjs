const assert=require('node:assert/strict'),fs=require('node:fs');
const report=require('../static/robot-analysis-report.js');
const missing=report.render({analysisReportVersion:'v1',analysis:{summary:'真实观察'}});
assert(missing.includes('补充分析报告'));assert(missing.includes('尚未生成补充解读'));
assert(missing.includes('保留现有方案和图片'));assert(!missing.includes('分析已完成'));
assert(report.render({}).includes('后端待加载'));
const html=report.render({analysisReportVersion:'v1',designAnalysisReport:{status:'ready',boundary:'仅供设计参考',facts:['可见圆领'],unknowns:['材质未知'],interpretation:{
  briefSummary:'<script>brief</script>',audienceInsights:['搭配需求（假设）'],
  sellingPointInsights:[{point:'圆领',buyerQuestion:'领口搭什么？',basis:'visible',factIndexes:[1],sourceIndexes:[2],scene:'试衣镜前',demonstration:'手轻触领口',copyAngle:'日常搭配'}],
  sceneIdeas:[{scene:'书店',action:'脱下外套',featureInFrame:'领缘',composition:'上身中景',whyDifferent:'有动作'}],
  referenceLessons:[{sourceIndexes:[3],borrow:'留白',avoid:'参考商品'}],conflicts:[{input:'旧卖点',visibleEvidence:'新商品',suggestion:'核对',sourceIndexes:[2]}],
  missingInputs:['尺码'],promptGuidance:{lighting:'侧光'},warnings:['来源待核实']}}});
for(const text of ['买家疑问','领口搭什么？','原图 2','事实 #1','可见圆领','材质未知','脱下外套','参考商品','旧卖点','侧光','&lt;script&gt;'])assert(html.includes(text),text);
assert(!html.includes('<script>'));
const stale=report.render({analysisReportVersion:'v1',designAnalysisReport:{status:'stale',interpretation:{briefSummary:'OLD'}}});
assert(stale.includes('来源或简报已变化'));assert(!stale.includes('OLD'));
const partial=report.render({analysisReportVersion:'v1',designAnalysisReport:{status:'partial',interpretation:{sceneIdeas:'bad',sellingPointInsights:[null],referenceLessons:[null],conflicts:[null]}}});
assert(partial.includes('部分解读待补充'));
const js=fs.readFileSync(require.resolve('../static/visual-director.js'),'utf8');
assert(js.includes('RobotAnalysisReport.render(project)'));
assert(/action==='analyze-brief'[\s\S]{0,500}turn\('analyze_brief'/.test(js));
const action=js.match(/action==='analyze-brief'([\s\S]*?)else if/)[1];
assert(!action.includes('analyze_images'));assert(!action.includes('plan_storyboard'));assert(!action.includes('render'));
const htmlSource=fs.readFileSync(require.resolve('../static/visual-director.html'),'utf8');
assert(htmlSource.indexOf('/static/robot-analysis-report.js')<htmlSource.indexOf('/static/visual-director.js'));
console.log('Analysis report: separated facts/proposals, escaped complete/legacy/stale/partial states, explicit non-destructive action passed');
