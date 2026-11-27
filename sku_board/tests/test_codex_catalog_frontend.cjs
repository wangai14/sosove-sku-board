const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const source=fs.readFileSync(require.resolve('../static/app.js'),'utf8');
function fn(name){const start=source.indexOf('function '+name+'(');const end=source.indexOf('\nfunction ',start+1);return source.slice(start,end);}
const ctx=vm.createContext({aiImageSavedPlanError:()=>false});
vm.runInContext(fn('aiImageErrorDiagnosis')+'\n'+fn('aiImageSuiteTransientError'),ctx);
for(const message of [
 '[IMAGE_MODEL_UNAVAILABLE] 当前节点不支持所选模型 codex-gpt-image-2；未提交生图',
 '当前节点不支持或未能确认支持模型 codex-gpt-image-2；未提交生图。请检测节点并确认模型目录。',
 '[IMAGE_MODEL_UNCONFIRMED] codex-gpt-image-2 HTTP timeout']) {
 const d=ctx.aiImageErrorDiagnosis(message);
 assert.ok(d.title.includes('模型'));
 assert.deepEqual(Array.from(d.actions),[]);
 assert.ok(!d.advice.includes('先点重试'));
 assert.equal(ctx.aiImageSuiteTransientError(message),false);
}
console.log('Codex catalog errors: explicit diagnosis, no blind retry and no silent model substitution passed.');
