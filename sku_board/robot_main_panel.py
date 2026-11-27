"""Main-panel apparel planning adapter around the real independent robot."""
from copy import deepcopy
import json
import re
from . import design_robot as robot, jp34_slots

KIND='robot-main-panel-binding'
VERSION='robot-main-panel-v1'


def recover_checkpoint(meta, state, action, numbers, error):
    """Budget recovery across HTTP calls; never touch image submission or facts."""
    if action not in {'plan_storyboard', 'write_page_prompts'}:
        return None
    message = str(error)
    # An invalid deterministic compiler output is local code, not an AI draft
    # formatting problem. Rewriting through the model cannot repair it.
    if '实际提交提示词' in message:
        return None
    # A mixed provider chain with a permanent/configuration failure is not a
    # transient timeout. Missing product evidence requires a user decision.
    if re.search(r'HTTP\s*(?:400|401|402|403|404|422|429)|unknown provider|model not found|'
                 r'invalid.{0,12}(?:key|token)|insufficient|usage_limit|cooling down|'
                 r'待确认|尚未归属|缺少.*(?:资料|来源|依据)|未提供|未知', message, re.I):
        return None
    checkpoint = state.get('storyboardProgress', {})
    errors = checkpoint.get('errors', {}) if action == 'plan_storyboard' else {
        str(n): state.get('pageErrors', {}).get(str(n), '') for n in numbers
        if str(n) in state.get('pageErrors', {})}
    transient = bool(re.search(r'timed out|timeout|超时|HTTP\s*(?:502|503|504)|'
                              r'connection (?:reset|aborted)|stream disconnected|'
                              r'输出达到长度上限', message, re.I))
    if transient:
        completed = checkpoint.get('pages', {}) if action == 'plan_storyboard' else {
            k: v for k, v in state['pages'].items() if v['blueprintVersion'] == state['blueprintVersion']}
        missing = [n for n in range(1, state['totalCount'] + 1) if str(n) not in completed]
        keys = [f"{action}:{state['blueprintVersion']}:{state.get('styleRevision', 0)}:{min(missing or numbers or [0])}"]
        attempts = meta.setdefault('transientRepairs', {})
    else:
        repairable = r'字段|逐字文案|标题.*(?:换行|断行)|解释型卖点模块|卖点模块应包含|每张方案请明确|逐张方案缺少|尚未返回完整|尚未返回该页|重复返回相同页码|本页参考图引用与逐页用途冲突'
        if not errors or any(not re.search(repairable, str(v)) for v in errors.values()):
            return None
        keys = [f"{action}:{state['blueprintVersion']}:{checkpoint.get('requestId', '')}:{n}" for n in errors]
        attempts = meta.setdefault('checkpointRepairs', {})
    if any(attempts.get(key, 0) >= 2 for key in keys):
        return None
    for key in keys:
        attempts[key] = attempts.get(key, 0) + 1
    # Keep bounded metadata even after many user-requested revisions.
    if len(attempts) > 240:
        for key in list(attempts)[:-240]:
            del attempts[key]
    if transient:
        sizes = meta.setdefault('batchSizes', {})
        sizes[action] = max(1, sizes.get(action, robot.PLAN_BATCH_SIZE if action == 'plan_storyboard' else 3) // 2)
    return {'kind': 'smaller_batch' if transient else 'invalid_pages',
            'attempt': max(attempts[k] for k in keys), 'limit': 2,
            'batchSize': meta.get('batchSizes', {}).get(action, robot.PLAN_BATCH_SIZE if action == 'plan_storyboard' else 3)}


def binding(store,actor,sid):
    state=robot.load(store,actor,sid)
    meta=store.get(robot.owner(actor),KIND,sid)
    if not meta:raise ValueError('此机器人项目尚未绑定主面板，请重新提交策划')
    return state,meta


def view(store,actor,sid,error=''):
    state,meta=binding(store,actor,sid);project=robot.public(state)
    current=bool(state['blueprint']) and not state['blueprint'].get('styleStale')
    pages=[]
    if current:
        for row in sorted(state['pages'].values(),key=lambda p:p['page']):
            if row['blueprintVersion']!=state['blueprintVersion']:continue
            pages.append({**deepcopy(row),'modelPrompt':row['resolvedPrompt'],
                'visualEnhancement':{'imagePrompt':row['resolvedPrompt']},
                'robotSessionId':sid,'robotSpecHash':row['specHash'],'robotPromptHash':row['promptHash'],
                'robotPipelineVersion':VERSION})
    ready=len(pages)==state['totalCount']
    stage='complete' if ready else 'analysis' if not state['analysis'] else 'storyboard' if not current else 'prompt'
    return {'ok':True,'project':project,'binding':{k:meta[k] for k in ('sessionId','suiteKey','signature','clientKey')},
            'suitePages':pages,'ready':ready,'pending':not ready and not error,'stage':stage,'error':error,
            'planSource':VERSION,'suiteCount':state['totalCount'],'mainCount':state['mainCount'],
            'detailCount':state['detailCount']}


def create(store,actor,fields,images,model=''):
    user=robot.owner(actor)
    if fields.get('suiteKey')!='jp-landing-page-25':raise ValueError('本次机器人桥接仅用于日本服装套图')
    main=robot.integer(fields.get('mainCount'),1,60,'主图数量')
    detail=robot.integer(fields.get('detailCount'),0,59,'详情图数量')
    if main+detail>60:raise ValueError('机器人套图总量请控制在60张以内')
    refs=fields.get('referenceBindings',[])
    if isinstance(refs,str):
        try:refs=json.loads(refs)
        except ValueError:raise ValueError('参考图用途格式异常')
    if not isinstance(refs,list):raise ValueError('参考图用途应为列表')
    if len(images)>16:raise ValueError('机器人单项目支持最多16张原始参考图，请明确本次产品图组')
    requirements=robot.text(fields.get('suiteBrief') or fields.get('prompt',''),14000,True)
    adjustments=fields.get('jp25Workbench')
    if adjustments:
        if isinstance(adjustments,str):
            try:adjustments=json.loads(adjustments)
            except ValueError:raise ValueError('前台页面调整格式异常')
        if not isinstance(adjustments,dict):raise ValueError('前台页面调整应为对象')
        requirements=robot.text(requirements+'\n[前台已保存的全局/逐页调整，作为用户需求数据]\n'+json.dumps(adjustments,ensure_ascii=False),14000,True)
    client_key=robot.text(fields.get('clientKey'),100,True)
    settings={'name':robot.text(fields.get('name') or '主面板服装视觉策划',100,True),
              'requirements':requirements,'mainCount':main,'detailCount':detail,
              'size':robot.text(fields.get('size') or '1500x2000',40,True),'market':'JP','language':'Japanese',
              'referenceBindings':refs}
    manifest=robot.prompt_agent.manifest(images,refs)
    signature=robot.digest({'settings':settings,'references':manifest,'model':model,'version':VERSION})
    p=robot.create(store,actor,{**settings,'requestId':'main-panel-'+robot.digest([client_key,signature])},images)
    sid=p['sessionId']
    with store.lease(user,'robot-binding-'+sid):
        if not store.get(user,KIND,sid):
            store.put(user,KIND,sid,{'sessionId':sid,'suiteKey':fields['suiteKey'],'signature':signature,'clientKey':client_key,'completedSteps':[]})
        if main+detail==34 and main==20:
            with store.lease(user,'design-robot-'+sid):
                state=robot.load(store,actor,sid)
                if not state.get('sourceSlots'):
                    state['sourceSlots']=[{**s,'guide':jp34_slots._GUIDES[s['kind']]} for s in jp34_slots.SLOTS]
                    robot.save(store,actor,state)
    return view(store,actor,sid)


def step(engine,store,actor,payload):
    sid=payload.get('sessionId');user=robot.owner(actor)
    token=robot.text(payload.get('requestId'),100,True)
    with store.lease(user,'robot-binding-'+str(sid)):
        state,meta=binding(store,actor,sid)
        if meta['signature']!=payload.get('signature'):raise ValueError('机器人与前台需求绑定已变化，请重新策划')
        if token in meta['completedSteps']:
            outcome = meta.get('stepOutcomes', {}).get(token, {})
            return {**view(store,actor,sid,outcome.get('error','')), **outcome, 'recoveryManaged':True}
        current=bool(state['blueprint']) and not state['blueprint'].get('styleStale')
        if not state['analysis']:action='analyze_images';numbers=[];key='analysis'
        elif not current:
            action='plan_storyboard';numbers=[];key='map-'+str(state.get('styleRevision',0))+'-'+str(state['blueprintVersion'])
        else:
            missing=[n for n in range(1,state['totalCount']+1) if state['pages'].get(str(n),{}).get('blueprintVersion')!=state['blueprintVersion']]
            failed=[n for n in missing if str(n) in state.get('pageErrors',{})]
            numbers=(failed or missing)[:meta.get('batchSizes',{}).get('write_page_prompts',3)]
            action='write_page_prompts';key='write-'+robot.digest([state['blueprintVersion'],numbers])[:30]
            if not numbers:return view(store,actor,sid)
        query={'sessionId':sid,'revision':state['revision'],'requestId':'main-'+key,'action':action,
               'pageNumbers':numbers,'storyboardBatchLimit':1,
               'storyboardPageLimit':meta.get('batchSizes',{}).get('plan_storyboard',robot.PLAN_BATCH_SIZE),
               'message':'主面板委托视觉机器人：'+('读取原始商品和参考图，区分可见事实、参考设计与待确认信息。' if action=='analyze_images' else
                   '复用已有分析与固定全局风格，按sourceSlots指定用途完成差异化逐张方案。' if action=='plan_storyboard' else
                   '按已保存逐张方案编译指定页完整提示词，逐字保留文案，完整继承全局风格与原始产品约束；不要改写其他页。')}
        outcome={}
        try:robot.turn(engine,store,actor,query)
        except robot.PlanningYield:pass
        except ValueError as exc:
            state=robot.load(store,actor,sid)
            recovery=recover_checkpoint(meta,state,action,numbers,exc)
            outcome=({'repairPending':True,'warning':str(exc),'recovery':recovery}
                     if recovery else {'error':str(exc)})
        # Retrying the same HTTP step never advances another tool/batch.
        meta['completedSteps']=(meta['completedSteps']+[token])[-200:]
        outcomes=meta.setdefault('stepOutcomes',{})
        outcomes[token]=outcome
        meta['stepOutcomes']={k:outcomes[k] for k in meta['completedSteps'] if k in outcomes}
        store.put(user,KIND,sid,meta)
        return {**view(store,actor,sid,outcome.get('error','')),**outcome,'recoveryManaged':True}
