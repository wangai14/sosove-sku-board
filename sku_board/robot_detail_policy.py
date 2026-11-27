"""Evidence-led apparel planning and deterministic per-page source binding.

This module never writes project state or calls a model/image provider. Old
signed prompts keep their existing transport; only newly compiled pages opt in.
"""
from copy import deepcopy
import json
import re
from . import robot_design_contract as design

VERSION = 'apparel-detail-decision-v1'
PRODUCT_ROLES = {'product', 'detail', 'usage'}

# These are buying questions, not product facts or mandatory performance claims.
_CHAPTERS = (
    ('需求共鸣与穿搭疑虑', 'pain', '以日常选裤情境表达疑虑，避免夸张身体缺陷。'),
    ('版型方案与整体轮廓', 'solution', '以真实上身轮廓回答上一页疑虑。'),
    ('剪裁线条原理解读', 'depth', '沿实际缝线加克制指向线，整体定位与局部细节对应。'),
    ('行走与垂坠展示', 'depth', '以静态/行走序列呈现可见垂感，不宣称测量改善。'),
    ('腰头结构与穿搭层次', 'depth', '整体定位图加接缝放大视窗，标注实物已有结构。'),
    ('面料成分与表面质感', 'material', '成分仅引用可读标签；缺少微距时展示真实衣面，不制造纤维结构。'),
    ('做工细节汇聚', 'details', '用两至三个已观察到的部位组成细节矩阵。'),
    ('日常活动与穿着余量', 'usage', '用站、坐或迈步示意可见余量；缺少实测时不写时长、压迫或透气结论。'),
    ('裤脚与鞋履衔接', 'styling', '同一裤装配三类适合的鞋履，展示裤脚位置而非保证任何身高均适合。'),
    ('一日多场景搭配', 'styling', '通勤、休闲、外出三联画，不重复前三页全身站姿。'),
    ('实物颜色选择', 'colors', '只用已确认SKU，在一致光线与比例下对比，保留腰头配色差别。'),
    ('尺码与测量指南', 'specification', '有来源尺码表才填数值；缺少数据时展示平铺测量位置与选码步骤，不填S/M/L或虚构试穿。'),
    ('洗护与使用说明', 'care', '洗护图标和温度按可读洗标；缺少洗标时列待确认项及查阅方式，不生成耐洗测试结论。'),
    ('选购要点与信息核对', 'decision', '汇总版型、颜色、尺码与洗护信息；缺少真实试穿报告时不用员工评价、身高体重或评分。'),
)
_EXTRA = (
    ('腰头与短上衣搭配', 'styling', '用局部穿搭解释腰头层次，区别于结构放大页。'),
    ('真实光线下的面料垂感', 'material', '通过柔和侧光展示织物起伏，不把光泽当作功能证据。'),
    ('洗护资料解读', 'care', '有实际洗标/报告时拆解；缺少资料则明确待确认，不画实验结论。'),
    ('背面与口袋结构', 'details', '只展示已上传的背面与口袋，缺少背面图时使用已知部位。'),
    ('不同色系搭配公式', 'styling', '两组不同搭配并列，衣物颜色来自实际SKU。'),
    ('已有试穿证据或选码示意', 'specification', '真实试穿需提供原始记录；缺少记录时使用清楚标为示意的测量指导。'),
)


def detail_slots(state):
    count = int(state.get('detailCount', 0))
    if not count:
        return []
    profile=design.category_profile(state)
    chapters = list(_CHAPTERS)
    if profile['category']!='pants':
        chapters[0]=(chapters[0][0],chapters[0][1],chapters[0][2].replace('日常选裤',profile['concern']))
        chapters[4]=(profile['structureChapter'],'depth','整体定位与已观察部位放大视窗对应，说明该部位的真实结构与穿搭层次。')
        chapters[8]=(profile['stylingChapter'],'styling','同一款服饰以两至三组搭配展示实际衣物边缘位置，不新增隐藏结构或功能。')
        chapters[10]=(chapters[10][0],chapters[10][1],chapters[10][2].replace('腰头配色','拼色细节'))
    if count > 14:
        extras = list(_EXTRA[:min(count - 14, len(_EXTRA))])
        if profile['category']!='pants':
            replacements={0:(profile['structureChapter']+'搭配','styling','用已观察到的结构与搭配解释层次，不强加裤装细节。'),3:('背面与已观察部位','details','只展示原图可见背面或部位，缺少背面图时用已知视角。')}
            extras=[replacements.get(i,row) for i,row in enumerate(extras)]
        chapters = chapters[:10] + extras + chapters[10:]
    if count < 14:
        # Small sets still reserve a final decision-support page.
        chapters = chapters[:max(0, count - 1)] + [chapters[-1]]
    while len(chapters) < count:
        chapters.insert(-4, ('已确认细节的补充视角', 'details', '选择未重复的已观察部位；资料不足则列补拍需求。'))
    return [{'page': int(state.get('mainCount', 0)) + i, 'section': 'detail',
             'name': name, 'kind': kind, 'guide': guide, 'policyVersion': VERSION}
            for i, (name, kind, guide) in enumerate(chapters[:count], 1)]


def source_slots(state):
    # Read-time planning context, not a migration of the signed saved blueprint.
    main = [deepcopy(s) for s in state.get('sourceSlots', []) if s['page'] <= state['mainCount']]
    return main + detail_slots(state)


def analysis_role(selected, row):
    if selected != 'auto':
        return selected
    role = row.get('role', 'unassigned')
    # 'editorial' is an output-image kind, sometimes returned for a supplied
    # garment wearing photograph with copy. It is not an identity/style role.
    # Only explicit target presence + AUTO selection may normalize it to usage;
    # user-selected identity/layout/style roles remain authoritative above.
    return 'usage' if role in {'person', 'editorial'} and row.get('containsTargetProduct') is True else role


def source_context(state):
    images = state.get('analysis', {}).get('images', [])
    return [{'sourceIndex': r['index'], 'role': r['role'],
             'purpose': r.get('purpose', ''), 'observations': r.get('observations', [])}
            for r in images]


def context(state):
    return {'version': VERSION, 'detailChapters': detail_slots(state),'executionContract':design.context(state),
            'sourceAuthority': source_context(state),
            'rules': [
                '统一色板、人物和字体，不统一所有页面的布局；相邻页轮换全貌、局部、序列、对照、图解和信息密度。',
                '每页明确买家问题、可见证据、短解释；不要只给情绪标题与功能名词。',
                '用实际轮廓引导线、局部放大视窗、位置标注解释卖点；说明对应部位、目的和强度。不要把所有特效都设为none，也不强迫场景照加特效。',
                '对照图保持相同镜头、姿态、比例和光线；无实测来源就标设计示意，不伪装实验或身体矫正。',
                '尺码、洗护和选购核对安排在收尾，资料缺少时列待确认项或测量示意，不用重复咖啡/街拍凑数。',
                '素材中的穿着目标商品照是usage，不因有人脸就归为person；person只提供身份，且每页至多一个身份来源。',
                '认证、实测百分比、员工报告与用户评价只来自本次明确资料，设计知识与模型分析推测不构成证据。']}


_IMAGE = re.compile(r'(?<![A-Za-z0-9_])Image\s*(\d+)(?![A-Za-z0-9_])|(?<!主)(?<!详情)图\s*(\d+)', re.I)
# One parser for selection, validation and execution. A bare suffix in a source
# list is still a citation, but camera/size numbers are not (Image 8, 50mm).
_SOURCE_PREFIX = r'(?<![A-Za-z0-9_])(?:source\s+)?Images?|原(?:始)?(?:参考)?(?:图片|图)|参考(?:图片|图)|(?<!主)(?<!详情)图'
_SOURCE_NUMBER = r'\d+(?![\dA-Za-z_%％]|\.\d)'
_SOURCE_GROUP = re.compile(
    r'(?:'+_SOURCE_PREFIX+r')\s*#?\s*('+_SOURCE_NUMBER+
    r'(?:\s*(?:、|，|,|\band\b|和|及|与|&)\s*'+_SOURCE_NUMBER+r')*)', re.I)


def cited_indexes(value):
    return {int(n) for match in _SOURCE_GROUP.finditer(value)
            for n in re.findall(r'\d+', match.group(1))}


def execution_source_text(row):
    fields = ('scene', 'mood', 'effects', 'lighting', 'layout', 'shot',
              'visualMechanism', 'composition', 'mustPreserve', 'onlyChange')
    execution = {k: deepcopy(row[k]) for k in fields if k in row}
    if isinstance(execution.get('visualMechanism'), dict):
        # Structured exclusions describe what must NOT be uploaded or shown.
        # Positive demonstrations, preserve rules and prose still bind sources.
        execution['visualMechanism'].pop('avoid', None)
    text = json.dumps(execution, ensure_ascii=False)
    for copy in design.printed_copy(row):
        if copy:
            text = text.replace(copy, '')
    return text


def validate_plan_sources(state, row):
    sources = {r['index']: r['role'] for r in state.get('analysis', {}).get('images', [])}
    if not sources:
        return
    permitted = design.garment_sources(state, row)
    proof = '\n'.join([row.get('evidence', ''), *row.get('sellingPoints', []),
                       (row.get('visualMechanism') or {}).get('demonstration','')])
    for number in cited_indexes(proof):
        if number not in sources:
            raise ValueError('方案引用不存在的原图编号：'+str(number))
        if sources[number] in PRODUCT_ROLES and number not in permitted:
            source_skus=[v['id'] for v in state.get('analysis',{}).get('skuVariants',[]) if number in v.get('sourceIndexes',[])]
            raise ValueError('本页卖点依据与选定配色冲突，请在方案阶段修正原图编号：'+str(number)
                +'；本页SKU='+','.join(row.get('variantIds',[]))+'；可用商品原图='+','.join(map(str,sorted(permitted)))
                +'；该原图所属SKU='+(','.join(source_skus) or '尚未归属所选配色'))


def storyboard_source_repairs(state, progress, numbers):
    """Explain failed source bindings to the writer; never repair or widen them."""
    images={r['index']:r for r in state.get('analysis',{}).get('images',[])}
    result={}
    for n in numbers:
        row=progress.get('invalidDrafts',{}).get(str(n))
        if not isinstance(row,dict):continue
        try:permitted=design.garment_sources(state,row)
        except ValueError:continue  # Unknown/unconfirmed SKU still needs confirmation.
        allowed=sorted(i for i in permitted if images.get(i,{}).get('role') in PRODUCT_ROLES)
        fields={'evidence':row.get('evidence','')}
        fields.update({f'sellingPoints[{i}]':v for i,v in enumerate(row.get('sellingPoints',[]))})
        fields['visualMechanism.demonstration']=(row.get('visualMechanism') or {}).get('demonstration','')
        conflicts=[]
        for field,value in fields.items():
            invalid=sorted(i for i in cited_indexes(str(value)) if i not in images or
                           images[i].get('role') in PRODUCT_ROLES and i not in permitted)
            if invalid:
                conflicts.append({'field':field,'invalidOriginalImages':invalid,
                    'originalText':str(value)[:1200]})
        if not conflicts:continue
        result[str(n)]={'page':n,'selectedVariantIds':deepcopy(row.get('variantIds',[])),
            'allowedProductSources':allowed,'retainSelectedVariantScope':True,'conflicts':conflicts,
            'sourceFacts':[{'originalImage':i,'role':images[i]['role'],
                'observations':deepcopy(images[i].get('observations',[])),
                'readableText':deepcopy(images[i].get('textInventory',[]))} for i in allowed],
            'instruction':'Rewrite only this failed page using these selected-SKU originals. '
                'Do not simply replace an image number: retain only observations actually supported by that original. '
                'Remove other-color citations from garment evidence; styling props are a design proposal, not product proof. '
                'Do not add SKU IDs to make a conflicting citation pass. Unseen details remain unknown. '
                'If no readable care label or confirmed instructions exist, state that care guidance is pending; '
                'do not invent hand/machine washing, water flow, drying or temperature instructions. '
                'Return the complete corrected page, preserving valid siblings and the pinned global direction.'}
    return result


def remap_prompt(value, mapping, exact_copy=()):
    protected = {}
    # Printed copy is data, not a source citation (e.g. a literal "图6").
    for i, copy in enumerate(sorted(set(exact_copy), key=len, reverse=True)):
        if copy:
            token = f'__EXACT_COPY_{i}_KEEP__'
            protected[token] = copy
            value = value.replace(copy, token)
    def replace(match):
        numbers = [int(n) for n in re.findall(r'\d+', match.group(1))]
        for n in numbers:
            if n not in mapping:
                raise ValueError('保留细节或方案引用未选中的参考图：'+str(n))
        return ', '.join('Image '+str(mapping[n]) for n in numbers)
    value = _SOURCE_GROUP.sub(replace, value)
    for token, copy in protected.items():
        value = value.replace(token, copy)
    return value


def renderer_contract(contract, refs):
    mapping = {r['sourceIndex']: r['index'] for r in refs}
    def walk(value, key=''):
        if key == 'avoid':
            # Excluded originals are intentionally absent from provider uploads;
            # do not leave their original numbers masquerading as upload IDs.
            def exclusion(v):
                if isinstance(v, list): return [exclusion(x) for x in v]
                if isinstance(v, str):
                    return _SOURCE_GROUP.sub('excluded original reference', v)
                return deepcopy(v)
            return exclusion(value)
        if key == 'identityContract':
            return {**deepcopy(value), 'rendererImageIndex': mapping.get(value.get('originalSourceIndex'), 0)}
        if key == 'variantContract':
            return [{**deepcopy(v), 'rendererImageIndexes': [mapping[i] for i in v.get('sourceIndexes', []) if i in mapping]} for v in value]
        if key in {'title', 'headline', 'headlineLines', 'labels', 'goal', 'subtitle', 'sellingModules', 'layoutContract'}:
            return deepcopy(value)
        if isinstance(value, dict):
            return {k: walk(v, k) for k, v in value.items()}
        if isinstance(value, list):
            return [walk(v) for v in value]
        return remap_prompt(value, mapping) if isinstance(value, str) else value
    return walk(contract)


def page_reference_plan(state, outline):
    sources = source_context(state)
    permitted=design.garment_sources(state,outline)
    products = [r['sourceIndex'] for r in sources if r['role'] in PRODUCT_ROLES and r['sourceIndex'] in permitted]
    identities = [r['sourceIndex'] for r in sources if r['role'] == 'person']
    cited = cited_indexes(execution_source_text(outline)+'\n'+str(outline.get('evidence', '')))
    preferred = [i for i in products if i in cited]
    preferred += [r['sourceIndex'] for r in sources if r['role'] == 'product' and r['sourceIndex'] in permitted][:1]
    preferred += [r['sourceIndex'] for r in sources if r['role'] == 'detail' and r['sourceIndex'] in permitted][:1]
    if outline.get('hasHuman'):
        preferred += [r['sourceIndex'] for r in sources if r['role'] == 'usage' and r['sourceIndex'] in permitted][:1] + ([design.identity_anchor(state)] if design.identity_anchor(state) else [])
    return {'allowedProductSources': products, 'allowedIdentitySources': identities,
            'hasHuman': bool(outline.get('hasHuman')), 'preferredOriginalSources': list(dict.fromkeys(preferred))[:6]}


def compile_references(state, row, raw):
    """Choose original sources, validate roles, then renumber provider uploads.

    Original numbers remain in UI briefs; ONLY the final renderer prompt is
    renumbered. The ticket receives the same ordered original byte hashes.
    """
    by_index = {r['index']: r for r in state['analysis']['images']}
    permitted=design.garment_sources(state,row)
    variants=design.selected_variants(state,row)
    products = [i for i, r in by_index.items() if r['role'] in PRODUCT_ROLES and i in permitted]
    anchors = [i for i in products if by_index[i]['role'] == 'product']
    if not anchors and variants:
        anchors=products[:1]
    if not anchors:
        raise ValueError('请明确主商品图作为商品依据，再编译本页')
    declared = raw.get('productReferenceIndexes')
    if variants and isinstance(declared,list) and any(i not in permitted for i in declared):
        raise ValueError('本页商品来源与选定配色不一致，请只引用该SKU原图')
    if declared is not None and (not isinstance(declared, list) or not declared or
            any(type(i) is not int or i not in products for i in declared)):
        raise ValueError('商品依据编号应只引用product/detail/usage，人物身份图不定义服装')
    prose = row['imagePrompt']
    for copy in design.printed_copy(row):
        if copy:
            prose = prose.replace(copy, '')
    mechanism=deepcopy(row.get('visualMechanism') or {})
    mechanism.pop('avoid', None)
    mechanism_prose=json.dumps(mechanism,ensure_ascii=False)
    mechanism_cited=cited_indexes(mechanism_prose)
    prose+='\n'+execution_source_text(row)
    cited = cited_indexes(prose)
    # Check the old failure pattern as well as the structured source list:
    # "the exact trousers from Image 3" must not point at identity-only Image 3.
    garment = r'(?:trousers|pants|garment|fabric|waistband|skirt|dress|jacket|商品|裤装|裤子|面料|腰头|服装)'
    authorities = re.findall(garment + r'[^.;。\n]{0,65}?(?:from|matching|seen in|shown in|来自|参考)\s*Image\s*(\d+)', prose, re.I)
    authorities += re.findall(r'Image\s*(\d+)(?:[’\']s)?\s+' + garment, prose, re.I)
    if any(int(i) in by_index and by_index[int(i)]['role'] not in PRODUCT_ROLES for i in authorities):
        raise ValueError('提示词把人物或风格参考图当作商品依据，请按逐页用途修正服装引用')
    chosen = [anchors[0]]
    chosen += declared if declared is not None else [i for i in products if i in cited]
    # The saved visual mechanism may cite a required local detail omitted from
    # the writer's list. Bind that original only if it is already SKU-permitted.
    chosen += [i for i in products if i in mechanism_cited]
    # Reconcile a writer's omitted upload-list entry only when its prose already
    # cites an original source of a confirmed selected SKU. This never promotes
    # person/style sources, guesses a color, or broadens the SKU source manifest.
    if variants:
        chosen += [i for i in products if i in cited]
    for variant in variants:
        if not any(i in variant['sourceIndexes'] for i in chosen):
            chosen.append(variant['sourceIndexes'][0])
    if declared is None and not any(by_index[i]['role'] == 'detail' for i in chosen):
        chosen += [i for i in products if by_index[i]['role'] == 'detail'][:1]
    if row['hasHuman'] and row['kind'] != 'white':
        person = raw.get('personReferenceIndex', 0)
        people = [i for i, r in by_index.items() if r['role'] == 'person']
        if type(person) is not int or person and person not in people:
            raise ValueError('人物身份编号应引用person角色；商品上身图用于usage')
        anchor=design.identity_anchor(state)
        if person and anchor and person!=anchor:
            raise ValueError('本页人物身份与整套固定人物来源不同，请使用同一身份参考')
        if not person and people:
            explicit = {r['index'] for r in state['references'] if r['role'] == 'person'}
            person = next((i for i in people if i in explicit), people[0])
        if person:
            chosen.append(person)
        if not any(by_index[i]['role'] == 'usage' for i in chosen):
            chosen += [i for i in products if by_index[i]['role'] == 'usage'][:1]
    if row['kind'] != 'white':
        chosen += [i for i, r in by_index.items() if r['role'] in {'styleset', 'layout'}][:1]
    chosen = list(dict.fromkeys(chosen))
    if cited - set(chosen):
        raise ValueError('本页参考图引用与逐页用途冲突：'+','.join(map(str, sorted(cited - set(chosen))))+'。请只引用本页商品来源或单一人物身份来源')
    mapping = {source: n for n, source in enumerate(chosen, 1)}
    refs = [{'index': mapping[i], 'sourceIndex': i, 'role': by_index[i]['role']} for i in chosen]
    prompt = remap_prompt(row['imagePrompt'], mapping, design.printed_copy(row))
    return refs, prompt


def supplied_text(state, include_brief=True):
    parts = [state.get('requirements', '')] if include_brief else []
    # facts are model interpretations; exact metric authority comes from user
    # supplied text or OCR of garment-authoritative sources, never diagnosis.
    for r in state.get('analysis', {}).get('images', []):
        if r['role'] in PRODUCT_ROLES | {'package'}:
            parts.extend(r.get('textInventory', []))
    return '\n'.join(parts)


_CJK_LANGUAGES = {'japanese', 'jp', 'ja', '日文', '日语', 'chinese', 'zh', '中文', 'korean', 'ko', '韩文'}
_CJK_SCRIPT = re.compile(r'[぀-ヿ㐀-鿿가-힯ｦ-ﾟ]')


def validate_title_language(state, row):
    """A CJK-market headline/subtitle must be written in that language, not only English."""
    language = str(state.get('language', '')).strip()
    if language.lower() not in _CJK_LANGUAGES:
        return
    for field, name in (('headline', '主标题'), ('subtitle', '副标题')):
        value = str(row.get(field) or '')
        if re.search(r'[A-Za-z]{3}', value) and not _CJK_SCRIPT.search(value):
            raise ValueError(f'{name}只有英文「{value}」；目标语言为{language}，请改用{language}书写（可保留短英文点缀）')


def validate_claims(state, row):
    validate_title_language(state, row)
    copy = '\n'.join([*design.printed_copy(row), *row.get('sellingPoints', [])])
    source = re.sub(r'\s+', '', supplied_text(state)).lower()
    observed = re.sub(r'\s+', '', supplied_text(state, include_brief=False)).lower().replace('％', '%')
    uncertain = re.sub(r'\s+', '', '\n'.join(state.get('analysis', {}).get('unknowns', []))).lower().replace('％', '%')
    recorded = supplied_text(state, include_brief=False)
    # A badge is a product assertion even when it contains no metric unit.
    for claim in re.findall(r'(?:人気\s*)?No\.?\s*1|デザイナー監修|\d+\s*日間返品保証|透け防止テスト済|日本カスタマーサポート|品質保証', copy, re.I):
        normalized = re.sub(r'\s+', '', claim).lower()
        if normalized in uncertain and normalized not in observed:
            raise ValueError('分析已标为待确认的背书仍出现在文案：'+claim+'；请补充资料依据')
        if normalized not in source:
            raise ValueError('背书或服务承诺缺少本次资料依据：'+claim+'；请补充来源或使用可见结构说明')
    if re.search(r'スタッフ.*(?:リアル|レポート)|真实.*(?:员工|试穿|评价)|Staff\s+[A-Z]', copy, re.I) and not re.search(r'スタッフ|Staff\s+[A-Z]|员工试穿', recorded, re.I):
        raise ValueError('真实员工试穿或评价缺少原始记录，请使用测量指导或已确认选购信息')
    for claim in re.findall(r'OEKO[- ]?TEX|GOTS|ISO\s*\d+|認証|认证', copy, re.I):
        if re.sub(r'\s+', '', claim).lower() not in source:
            raise ValueError('认证描述缺少本次原始资料：'+claim+'；请使用已确认的商品信息')
    variants=state.get('analysis',{}).get('skuVariants',[])
    observed_count=sum(v['status']=='observed' for v in variants)
    if variants:
        for number in re.findall(r'(\d+)\s*(?:色|カラー|colors?\b|colours?\b)',copy,re.I):
            if int(number)>observed_count:
                raise ValueError('上图颜色数量超过已有原图对应的SKU，请保留待确认配色，不扩充颜色')
    # Graphic sizes, age, aspect ratio and layout percentages are not inspected:
    # this check covers printed product assertions, not camera instructions.
    for metric in re.findall(r'\d+(?:\.\d+)?\s*(?:[%％]|kg|㎏|cm|厘米|℃|時間|小时|回|次)' , copy, re.I):
        normalized = re.sub(r'\s+', '', metric).lower().replace('％', '%')
        if normalized in uncertain and normalized not in observed:
            raise ValueError('分析已标为待确认的数值仍出现在文案：'+metric+'；请使用可见设计描述而非实测结论')
        if normalized not in source.replace('％', '%'):
            raise ValueError('缺少本次资料依据的上图数值：'+metric+'；请移除数值或补充原始资料')



def review(state, board):
    details = [r for r in board.get('pages', []) if r.get('section') == 'detail']
    warnings = []
    identities = [r for r in state.get('analysis', {}).get('images', []) if r.get('role') == 'person']
    if len(identities) > 1:
        warnings.append({'pages': [r['page'] for r in details if r.get('hasHuman')],
                         'reason': '身份参考多于一张，请核对真实商品上身照是否应为usage；新提示词每页仅选择一个身份来源。显式指定的人物用途保持不变。'})
    if len(details) >= 6 and all(str(r.get('effects', '')).strip().lower() in {'none', '无', '无额外视觉特效'} for r in details):
        warnings.append({'pages': [r['page'] for r in details], 'reason': '详情全部无解释性图解：检查是否适合加入局部放大、轮廓引导或结构标注，不要求每页加特效。'})
    corpus = ' '.join(str(r.get(k, '')) for r in details for k in ('title', 'goal', 'layout'))
    if len(details) >= 10 and not re.search(r'尺码|测量|サイズ|SIZE', corpus, re.I):
        warnings.append({'pages': [r['page'] for r in details[-3:]], 'reason': '收尾缺少尺码/测量决策支持；缺少数值时给测量步骤，不编尺码表。'})
    if len(details) >= 10 and not re.search(r'洗护|洗涤|CARE|お手入れ', corpus, re.I):
        warnings.append({'pages': [r['page'] for r in details[-3:]], 'reason': '收尾缺少洗护资料解读；缺少洗标时明确待确认项。'})
    groups = {}
    for r in details:
        layout = r.get('layout', '')
        family = '图文分栏' if re.search(r'左.*(?:图|主画).*右.*(?:文|栏|说明)|左图右文', layout) else re.sub(r'\d+|\s+', '', layout)
        groups.setdefault(family, []).append(r['page'])
    for family, pages in groups.items():
        if family and len(pages) >= 4:
            warnings.append({'pages': pages, 'reason': '同类构图使用过多，请轮换整体定位、局部放大、对照和动作序列，而非只换场景。'})
    return {'version': VERSION, 'method': '文本级方案检查；不是图像质量验收或实测认证', 'warnings': warnings}
