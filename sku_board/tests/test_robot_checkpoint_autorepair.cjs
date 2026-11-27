// Actual standalone turn orchestration; fake transport/checkpoints, no paid calls.
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const source=fs.readFileSync(require.resolve('../static/visual-director.js'),'utf8');
function fn(name){
  const match=new RegExp('^  (?:async )?function '+name+'\\(','m').exec(source);
  if(!match)return '';
  const start=match.index,end=source.slice(start+1).search(/^  (?:async )?function /m);
  return source.slice(start,end<0?undefined:start+1+end);
}
async function scenario({action='write_page_prompts',error='逐字文案与提示词不一致，请只重写该页',always=false,stopAfterFailure=false,stale=false}={}){
  const calls=[],notices=[],savedPage={page:1,specHash:'good',resolvedPrompt:'unchanged'};
  let state={sessionId:'VR-fixture',revision:0,pages:[savedPage],events:[],pageErrors:{},storyboardProgress:{}};
  const ctx={API:'/robot',project:structuredClone(state),pending:null,stop:false,crypto:{randomUUID:()=> 'same-request'},
    $:()=>({value:'',scrollHeight:0}),notice:m=>notices.push(m),history:async()=>{},
    rememberPending:q=>ctx.pending=q,merge:p=>ctx.project=p,
    api:async(path,q)=>{
      if(path.endsWith('/session'))return {project:structuredClone(state)};
      assert.equal(path,'/robot/turn','recovery never calls render, analyze, or creates a project');
      calls.push(structuredClone(q));
      if(calls.length===1||always){
        state.events=[{requestId:stale?'different-request':q.requestId,tool:action,status:'failed',error,
          failureAdvice:{codes:['planning']}}];
        if(action==='plan_storyboard')state.storyboardProgress={requestId:q.requestId,pages:{1:savedPage},errors:{2:error}};
        else state.pageErrors={2:error};
        if(stopAfterFailure)ctx.stop=true;
        throw new Error(error);
      }
      state={...state,revision:1,pages:[savedPage,{page:2,specHash:'repaired'}],pageErrors:{},storyboardProgress:{}};
      return {project:structuredClone(state)};
    }};
  vm.createContext(ctx);vm.runInContext(fn('planningRepairPages')+'\n'+fn('turn'),ctx);
  let caught;try{await ctx.turn(action,[1,2],'compile existing plan');}catch(e){caught=e;}
  return {ctx,calls,notices,caught,savedPage};
}
(async()=>{
  const healed=await scenario();
  assert.equal(healed.caught,undefined,'saved validation failures must resume automatically instead of stopping at the first bad page');
  assert.equal(healed.calls.length,2);assert.deepEqual(healed.calls[1],healed.calls[0],'reuse exact request/revision, backend checkpoint skips good siblings');
  assert.deepEqual(healed.ctx.project.pages[0],healed.savedPage);assert.equal(healed.ctx.pending,null);
  const board=await scenario({action:'plan_storyboard',error:'机器人返回字段类型或长度不符合要求'});
  assert.equal(board.caught,undefined);assert.equal(board.calls.length,2);
  const bounded=await scenario({always:true});
  assert(bounded.caught);assert.equal(bounded.calls.length,3,'at most two automatic repairs, no infinite paid loop');
  assert(bounded.ctx.pending,'exhausted checkpoint remains resumable');
  for(const options of [
    {error:'本页卖点依据与选定配色冲突；该原图所属SKU=尚未归属所选配色'},
    {error:'HTTP 400 unknown provider for model'},
    {error:'HTTP 429 rate limit'}, {stale:true}, {stopAfterFailure:true},
    {action:'analyze_images'}, {action:'consult'}
  ]){const r=await scenario(options);assert(r.caught);assert.equal(r.calls.length,1,JSON.stringify(options));}
  assert(healed.notices.some(m=>m.includes('自动')&&m.includes('2')));
  console.log('Checkpoint auto-repair: exact-request resume, preserved sibling, bounded attempts, source/route/stop guards passed');
})().catch(e=>{console.error(e);process.exitCode=1;});
