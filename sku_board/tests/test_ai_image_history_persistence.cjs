const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const app=fs.readFileSync(require.resolve('../static/app.js'),'utf8');
let saved;
const conversations=Array.from({length:16},(_,i)=>({id:`ai-${i}`,materials:[{id:`image-${i}`}]}));
const ctx={state:{aiImages:{conversations,activeId:'ai-15'}},AI_IMAGE_STATE_MAX_CONVERSATIONS:12,
 AI_IMAGE_STATE_STORAGE_KEY:'tasks',AI_IMAGE_STATE_STORAGE_VERSION:1,
 aiImagePersistedConversation:x=>x,aiImageActiveConversation:()=>conversations[15],console,
 localStorage:{setItem:(key,value)=>{saved=JSON.parse(value)}}};
vm.createContext(ctx);const start=app.indexOf('function persistAiImageState(');
vm.runInContext(app.slice(start,app.indexOf('\nfunction restoreAiImageState',start)),ctx);
ctx.persistAiImageState();assert.equal(saved.conversations.length,16,'Saving a new A+ task must not discard older tasks');
assert.equal(saved.conversations.at(-1).materials[0].id,'image-15');
console.log('All historical tasks and images survive persistence beyond twelve tasks');
