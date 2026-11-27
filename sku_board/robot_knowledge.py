"""Curated, owner-scoped Obsidian export/review for the independent robot.

Execution remains in SQLite. Drafts are pending; human-written reusable methods
are separate notes. No AI/image submission, vault-wide scan or scheduled jobs.
"""
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
from . import obsidian_knowledge as kb, robot_design_contract as design, robot_detail_policy as detail

VERSION = 'robot-obsidian-review-v1'
TRACE_VERSION = 'robot-knowledge-trace-v1'
SLOTS = {'all', 'hero', 'info', 'pain', 'solution', 'benefit', 'comparison', 'structure',
         'details', 'depth', 'material', 'styling', 'season', 'lifestyle', 'colors', 'trust', 'care', 'specification'}
CATEGORIES = {'general', 'apparel', 'trousers', 'tops', 'dress', 'jumpsuit', 'outerwear', 'skirt'}
MARKETS = {'JP', 'KR', 'US', 'EU', 'CN', 'general'}
_SECRETS = re.compile(r'(?i)(?:\bBearer\s+\S+|\bsk-[\w-]{16,}|(?:api[_ -]?key|auth[_ -]?key|access[_ -]?token|token|password|secret|密钥|密码)["\']?\s*[=:：]\s*["\']?[^\s"\']{6,}|data:image/[^;]+;base64,|https?://[^/\s]+:[^/@\s]+@)')


def _core():
    from . import design_robot
    return design_robot


def _safe(value):
    raw = json.dumps(value, ensure_ascii=False)
    if kb.SECRET.search(raw) or _SECRETS.search(raw):
        raise ValueError('归档内容含疑似凭证或图片数据，请移除后再归档')
    return value


def _folder():
    root, status = kb._root()
    if status != 'ready':
        raise ValueError('Obsidian专用知识目录尚未连接，请先核对本地设置')
    return root


def _target(root, relative):
    rel = Path(relative)
    if rel.is_absolute() or '..' in rel.parts:
        raise ValueError('笔记路径超出专用知识目录')
    target = root / rel
    if not target.resolve().is_relative_to(root):
        raise ValueError('笔记路径超出专用知识目录')
    for part in [target, *target.parents]:
        if part == root:
            break
        if part.is_symlink() or getattr(part, 'is_junction', lambda: False)():
            raise ValueError('笔记路径包含链接，请保留已有文件后核对')
    return target


def _write(root, relative, body):
    if len(body.encode('utf8')) > kb.MAX_NOTE_BYTES:
        raise ValueError('单篇归档过长，请减少所选页或缩短评审备注')
    _safe(body)
    target = _target(root, relative)
    target.parent.mkdir(parents=True, exist_ok=True)
    _target(root, relative)
    try:
        with target.open('x', encoding='utf8', newline='\n') as f:
            f.write(body)
    except FileExistsError:
        if target.read_text('utf8') != body:
            raise ValueError('已有归档已被修改，已保留用户内容；请使用新的归档请求')


def _document(kind, title, content, state, created):
    # Human-readable notes with a small source snapshot, not a dump of runtime
    # records. Fence length also contains backticks pasted into a prompt.
    data = json.dumps(_safe(content), ensure_ascii=False, indent=2)
    fence = '`' * max(3, 1 + max([len(m.group()) for m in re.finditer(r'`+', data)] or [0]))
    def lines(rows):
        return ''.join('- '+str(s).replace('\n','\n  ')+'\n' for s in (rows or [])) or '- 待补充\n'
    def section(name,value):
        return '\n## '+name+'\n'+str(value or '待补充')+'\n'
    if kind=='product_record':
        body=section('产品观察',content.get('summary'))+section('可见事实（需人工核对）',lines(content.get('facts')))
        body+=section('待确认资料',lines(content.get('unknowns')))
        detail={k:content.get(k) for k in ('productCategory','skuVariants','sources')}
    elif kind=='project_record':
        body=section('项目范围',f"{content['market']} / {content['language']} · 主图 {content['mainCount']} 张 · 详情 {content['detailCount']} 张 · {content['size']}")
        style=content.get('globalStyle') or {}
        labels={'aesthetic':'视觉风格','colorTone':'统一色调','mood':'基调','person':'人物设定','mainStrategy':'主图策略','detailStrategy':'详情策略'}
        body+=section('全局风格','\n'.join('### '+label+'\n'+str(style.get(k) or '待补充')+'\n' for k,label in labels.items()))
        body+=section('整套叙事',content.get('narrative'))+section('人工复盘',content.get('humanEvaluation') or '待人工查看成图后填写；系统未自动评优。')
        body+=section('逐页索引',lines([f"第{p['page']}页 · {p['title']} · {p['role']}" for p in content.get('pages',[])]))
        body+=section('费用边界',content['note'])
        detail={'knowledge':content.get('knowledge',{})}
    else:
        body=''
        for field,label in [('scene','场景'),('mood','氛围'),('effects','特效与卖点'),('lighting','光照'),('layout','构图'),('shot','镜头'),('headline','文案'),('subtitle','副标题')]:
            body+=section(label,content.get(field) or '无 / 待核对')
        modules=content.get('sellingModules') or []
        body+=section('卖点模块',lines([m.get('title','')+'：'+m.get('description','') for m in modules]))
        for field,label in [('sellingPoints','本页卖点'),('mustPreserve','保持不变'),('onlyChange','修改范围')]:body+=section(label,lines(content.get(field)))
        body+=section('人工评价',content.get('humanEvaluation') or '待人工验收')
        provenance=content.get('knowledgeProvenance') or {}
        sources=provenance.get('sources',[])
        body+=section('本页策划知识来源',lines([s['title']+' · '+s['path']+' · V'+s['version'] for s in sources])
            if provenance else '历史页未记录逐页知识传入凭据；保留原提示词，不用新知识补写历史引用。')
        body+=section('来源的含义','方法传入策划上下文，不等于模型逐条采纳或成图通过验收；商品事实不跨产品复用。')
        review=content.get('renderReview') or {}
        body+=section('对应版本的成图检查（模型建议，待人工核对）',review.get('summary') or '尚无匹配本页提示词版本的已完成检查。')
        body+=section('设计师最终提示词（归档副本）',fence+'text\n'+str(content.get('resolvedPrompt') or '待编译')+'\n'+fence)
        detail={k:content.get(k) for k in ('page','role','variantIds','referenceRoles','visualDesign','specHash','promptHash','blueprintVersion','imageEvidence','knowledgeProvenance','renderReview')}
    structured=json.dumps(detail,ensure_ascii=False,indent=2)
    body+=section('来源与校验记录',fence+'json\n'+structured+'\n'+fence)
    return ('---\nstatus: pending\ntype: '+kind+'\nmarket: '+_market(state)+'\ncategory: apparel\nversion: 1\n'
            'source_session: '+state['sessionId']+'\ncreated: '+created+'\n---\n# '+title.replace('\n', ' ')+'\n\n'
            '此页为自动整理草稿，尚未审核；商品事实不作为其他产品的知识。\n'
            '当前商品、图片和任务以面板记录为准。不要把设计示意、待确认参数或模型评价写成实测事实。\n\n'
            '[打开原面板项目](http://127.0.0.1:8793/visual-director?session='+state['sessionId']+')\n\n'
            +body)


def _market(state):
    raw = str(state.get('market', 'JP')).upper()
    return {'JAPAN': 'JP', 'JAPANESE': 'JP', '日本': 'JP', 'KOREA': 'KR'}.get(raw, raw) if raw in MARKETS | {'JAPAN', 'JAPANESE', '日本', 'KOREA'} else 'general'


def _page_scope(state):
    pages = state.get('blueprint', {}).get('pages') or list(state.get('storyboardProgress', {}).get('pages', {}).values())
    by_number = {p['page']: p for p in pages}
    slots = {s['page']: s for s in detail.source_slots(state)}
    output = []
    for number in range(1, state['totalCount'] + 1):
        page = by_number.get(number, {})
        kind = slots.get(number, {}).get('kind')
        if page.get('kind') == 'white':
            kind = 'white'
        if not kind:
            description = ' '.join(str(page.get(k, '')) for k in ('title', 'goal', 'layout'))
            candidates = [('material', r'面料|材质|fabric'), ('structure', r'结构|接缝|纽扣|微距|macro'),
                          ('colors', r'颜色|配色|color'), ('specification', r'尺码|测量|size'),
                          ('care', r'洗护|洗涤|care'), ('styling', r'搭配|场景|styling')]
            kind = next((k for k, pattern in candidates if re.search(pattern, description, re.I)), None)
            kind = kind or {'Hook': 'hero', 'Trust': 'trust', 'Specification': 'specification', 'Prove': 'benefit'}.get(page.get('role'), 'hero' if number == 1 else 'info')
        output.append({'page': number, 'jp34SlotKind': {'usage':'lifestyle','decision':'info'}.get(kind,kind)})
    return output


def retrieve_for_robot(state):
    category = design.category_profile(state)['category']
    category = {'pants':'trousers','top':'tops'}.get(category,category)
    query = {'productSummary': state.get('analysis', {}).get('summary', '')+' '+category,
             'photographyGlobalRequirements': state.get('requirements', ''), 'productVisualDNA': {'category': category}}
    return kb.retrieve(_page_scope(state), query, page_limit=60, market=_market(state), category=category)


def page_provenance(snapshot, number, stage):
    """Server receipt of supplied design context, never a model-use claim.

    Call only after this page's model response has been validated. Store metadata
    with the artifact, so refreshed notes never rewrite historical attribution.
    """
    report = kb.public_report(snapshot)
    if not report: return {}
    row = next((p for p in report['pageSources'] if p['page'] == number), {})
    ids = row.get('sourceIds', [])
    return {'version': TRACE_VERSION, 'stage': stage, 'fingerprint': report['fingerprint'],
            'slot': row.get('slot', ''), 'skipReason': row.get('skipReason', ''),
            'sources': [s for s in report['sources'] if s['id'] in ids],
            'matches': row.get('matches', []),
            'meaning': '这些方法已作为本页策划上下文提供；不是模型逐条采纳或成图质量的证明。商品事实以本项目原图与已确认资料为准。'}


def planning_context(state, numbers):
    context=kb.page_context(state.get('knowledge',{}),numbers)
    # A final white/text-free outline outranks an early, provisional slot match.
    # Filtering only removes sources; it never retrieves new ones during resume.
    outlines=(state.get('blueprint') or {}).get('pages',[])
    white={p['page'] for p in outlines if p.get('kind')=='white' or p.get('textPolicy')=='none'}
    for row in context.get('pageSources',[]):
        if row['page'] in white:
            row.update(sourceIds=[],matches=[],slot='white',skipReason='text_free')
    ids={i for row in context.get('pageSources',[]) for i in row['sourceIds']}
    if context:context['sources']=[s for s in context['sources'] if s['id'] in ids]
    return context


def _archive_report(record):
    result={k: deepcopy(record.get(k)) for k in ('id', 'status', 'created', 'pageNumbers')}
    result['notes']=[{k:n[k] for k in ('path','type','page') if k in n} for n in record.get('notes',[])]
    result['hasSuccessfulImage']=any(e.get('status')=='success' for e in record.get('imageEvidence',[]))
    return result


def public_status(state):
    _root, status = kb._root()
    exports = [_archive_report(r) for r in list(state.get('knowledgeExports',{}).values())[-20:]]
    return {'version': VERSION, 'traceVersion': TRACE_VERSION, 'status': status, 'archives': exports,
            'approvals': [{k: deepcopy(r[k]) for k in ('id', 'status', 'path', 'type', 'title', 'archiveId') if k in r}
                          for r in list(state.get('knowledgeApprovals', {}).values())[-20:]],
            'nextPlanReport': kb.public_report(state.get('nextKnowledge', {})),
            'rule': '只将已审核方法用于新策划；产品档案与待审核草稿不进入通用设计检索。'}


def refresh(store, actor, payload):
    core = _core()
    with store.lease(core.owner(actor), 'design-robot-'+str(payload.get('sessionId'))):
        state = core.load(store, actor, payload.get('sessionId'))
        state['nextKnowledge'] = retrieve_for_robot(state)
        core.save(store, actor, state)
        return core.public(state)


def _image_evidence(engine, state, row, actor):
    result = {'status': 'unverified', 'page': row['page']}
    getter = getattr(engine, 'get_ai_image_job', None)
    if not callable(getter):
        return result
    for record in state.get('renders', {}).values():
        if (record.get('page') != row['page'] or record.get('specHash') != row.get('specHash') or not record.get('jobId')):
            continue
        try:
            saved = getter(record['jobId'], actor)
        except ValueError:
            continue
        if saved.get('pending'):
            if result['status'] != 'success': result['status'] = 'pending'
            continue
        for m in saved.get('materials', []):
            if (m.get('promptAgentSessionId') == state['sessionId'] and m.get('promptAgentPage') == row['page']
                    and m.get('promptAgentSpecHash') == row.get('specHash') and m.get('promptAgentPromptHash') == row.get('promptHash')):
                result = {'status': 'success', 'page': row['page'], 'jobId': record['jobId'], 'materialId': m.get('id', ''),
                          'note': '只核对到本页成功返回，成图质量仍需人工验收；图片仍保存在面板。'}
    return result


def _saved_review(state, row):
    review=next((r for r in reversed(state.get('renderReviews',[])) if r.get('status')=='reviewed'
        and r.get('page')==row['page'] and r.get('specHash')==row.get('specHash')
        and r.get('promptHash')==row.get('promptHash')),None)
    if not review: return {}
    return {'status':'model_suggestions', 'summary':str(review.get('summary') or '')[:900],
            'issues':[{k:str(i.get(k) or '')[:300] for k in ('category','title','observation','suggestion')}
                      for i in review.get('issues',[])[:3] if isinstance(i,dict)],
            'specHash':row['specHash'],'promptHash':row['promptHash']}


def archive_project(engine, store, actor, payload):
    core = _core()
    if actor.get('role') not in {'admin', 'ops', 'selection', 'designer'}:
        raise PermissionError('当前账号没有知识归档权限')
    request = core.text(payload.get('requestId'), 100, True)
    numbers = payload.get('pageNumbers', [])
    if not isinstance(numbers, list) or len(numbers) > 3 or any(type(n) is not int for n in numbers) or len(numbers) != len(set(numbers)):
        raise ValueError('每次归档至多3个不同页码；留空时只归档产品和项目概要')
    evaluation = core.text(payload.get('evaluation', ''), 2400)
    root = _folder()
    signature = core.digest({'pages': numbers, 'evaluation': evaluation})
    with store.lease(core.owner(actor), 'design-robot-'+str(payload.get('sessionId'))):
        state = core.load(store, actor, payload.get('sessionId'))
        if any(not 1 <= n <= state['totalCount'] or str(n) not in state['pages'] for n in numbers):
            raise ValueError('所选页提示词尚未保存，请先编译后归档')
        exports = state.setdefault('knowledgeExports', {})
        record = exports.get(request)
        if record and record['signature'] != signature:
            raise ValueError('同一归档请求的内容已变化，请使用新的归档请求')
        if not record:
            if len(exports) >= 40:
                raise ValueError('本项目已有40次归档，请保留现有记录后新建项目')
            created = datetime.now(timezone.utc).isoformat(timespec='seconds')
            identifier = 'KR-'+core.digest([core.owner(actor), state['sessionId'], request])[:20]
            folder = '07-待审核/'+identifier
            analysis = state.get('analysis', {})
            dossier = {k: deepcopy(analysis.get(k)) for k in ('summary', 'facts', 'unknowns', 'productCategory', 'skuVariants')}
            dossier['sources'] = [{'index': r['index'], 'role': r['role']} for r in analysis.get('images', [])]
            notes = [{'path': folder+'/产品档案.md', 'type': 'product_record',
                      'body': _document('product_record', state['name']+' · 产品档案待核对', dossier, state, created)}]
            board = state.get('blueprint', {})
            overview = {'name': state['name'], 'market': state['market'], 'language': state['language'],
                        'mainCount': state['mainCount'], 'detailCount': state['detailCount'], 'size': state['size'],
                        'globalStyle': deepcopy(board.get('globalStyle', {})), 'narrative': board.get('narrative', ''),
                        'pages': [{'page': p['page'], 'title': p['title'], 'role': p.get('role', '')} for p in board.get('pages', [])],
                        'humanEvaluation': evaluation, 'knowledge': kb.public_report(state.get('knowledge', {})),
                        'note': '生成次数和质量评价不等于账单金额；没有价格资料时不推算费用。'}
            notes.append({'path': folder+'/项目复盘.md', 'type': 'project_record',
                          'body': _document('project_record', state['name']+' · 项目复盘草稿', overview, state, created)})
            evidence = []
            for n in numbers:
                row = state['pages'][str(n)]
                selected = {k: deepcopy(row.get(k)) for k in ('page', 'title', 'role', 'scene', 'mood', 'effects', 'lighting', 'layout', 'shot',
                            'headline', 'subtitle', 'labels', 'sellingModules', 'sellingPoints', 'variantIds', 'referenceRoles', 'mustPreserve',
                            'onlyChange', 'visualDesign', 'resolvedPrompt', 'specHash', 'promptHash', 'blueprintVersion', 'knowledgeProvenance')}
                selected['renderReview']=_saved_review(state,row)
                image = _image_evidence(engine, state, row, actor)
                evidence.append(image); selected['imageEvidence'] = image
                selected['humanEvaluation'] = evaluation
                notes.append({'path': folder+f'/第{n:02}页提示词.md', 'type': 'prompt_draft', 'page': n,
                              'body': _document('prompt_draft', f'第{n}页 · '+row['title'], selected, state, created)})
            for note in notes:
                _safe(note['body'])
                if len(note['body'].encode('utf8')) > kb.MAX_NOTE_BYTES:
                    raise ValueError('所选提示词归档过长，请缩短说明后重试')
            record = {'id': identifier, 'signature': signature, 'status': 'writing', 'created': created,
                      'pageNumbers': numbers, 'notes': notes, 'imageEvidence': evidence}
            exports[request] = record
            core.save(store, actor, state)
        for note in record['notes']:
            _write(root, note['path'], note['body'])
        record['status'] = 'pending'
        core.save(store, actor, state)
        return _archive_report(record)


def approve_method(engine, store, actor, payload):
    core = _core()
    if actor.get('role') not in {'admin', 'designer'}:
        raise PermissionError('只有管理员或设计可确认可复用方法')
    if payload.get('humanReviewed') is not True:
        raise ValueError('请先人工核对来源与成图，再勾选审核确认')
    request = core.text(payload.get('requestId'), 100, True)
    kind = payload.get('type')
    title = core.text(payload.get('title'), 160, True)
    body = core.text(payload.get('body'), 4000, True)
    category, market, slots = payload.get('category'), payload.get('market'), payload.get('slots')
    if (not isinstance(kind,str) or kind not in kb.TYPES or not isinstance(category,str) or category not in CATEGORIES
            or not isinstance(market,str) or market not in MARKETS):
        raise ValueError('请选择有效的方法类型、品类和市场')
    if not isinstance(slots, list) or not slots or len(slots) > 12 or any(not isinstance(s,str) or s not in SLOTS for s in slots):
        raise ValueError('请明确方法适用的版位')
    _safe({'title': title, 'body': body})
    root = _folder()
    with store.lease(core.owner(actor), 'design-robot-'+str(payload.get('sessionId'))):
        state = core.load(store, actor, payload.get('sessionId'))
        archive = next((r for r in state.get('knowledgeExports', {}).values() if r['id'] == payload.get('archiveId') and r['status'] == 'pending'), None)
        if not archive:
            raise ValueError('请先归档本项目的待审核草稿，再选择来源归档')
        if kind == 'approved_case' and not any(e.get('status') == 'success' for e in archive.get('imageEvidence', [])):
            raise ValueError('优秀案例需要本次归档中存在对应成功成图，并由人工验收；当前可整理规则或经验')
        signature = core.digest({'archive': archive['id'], 'type': kind, 'title': title, 'body': body,
                                 'category': category, 'market': market, 'slots': slots})
        reviews = state.setdefault('knowledgeApprovals', {})
        previous = reviews.get(request)
        if previous and previous['signature'] != signature:
            raise ValueError('同一审核请求内容已变化，请重新提交新的审核请求')
        if len(reviews) >= 60 and not previous:
            raise ValueError('本项目已保存60条审核方法，请保留现有记录后新建项目')
        identifier = 'KM-'+core.digest([state['sessionId'], request])[:20]
        folder = {'approved_case': '04-优秀案例', 'lesson': '05-失败复盘', 'design_rule': '03-逐页设计规则', 'category_guide': '02-品类经验'}[kind]
        relative = previous['path'] if previous else folder+'/'+identifier+'.md'
        note = ('---\nstatus: approved\ntype: '+kind+'\nmarket: '+market+'\ncategory: '+category+'\nslots: '+','.join(slots)
                +'\nversion: 1\nsource_archive: '+archive['id']+'\nsource_session: '+state['sessionId']+'\nfacts_policy: methods_only\n---\n# '
                +title.replace('\n', ' ')+'\n\n'+body+'\n\n## 使用边界\n只复用设计方法，不复用本商品参数、认证、评分或其他款的结构。'
                '\n\n## 来源\n'+''.join('- [['+n['path']+']]\n' for n in archive['notes'])+'\n')
        _write(root, relative, note)
        result = {'id': identifier, 'status': 'approved', 'path': relative, 'type': kind, 'title': title, 'archiveId': archive['id']}
        reviews[request] = {**result, 'signature': signature}
        # A review prepares future retrieval; it does not recompile signed pages.
        state['nextKnowledge'] = retrieve_for_robot(state)
        core.save(store, actor, state)
        return result
