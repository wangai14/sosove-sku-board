"""Buyer-led planning policy, actual-page binding and advisory set review.

No writes, provider calls, page-number layout schedule or rendering gates.
"""
from copy import deepcopy
import hashlib
import json
import re

from . import robot_design_contract as contract, robot_detail_policy as detail
from . import robot_visual_mechanism as mechanism

VERSION = 'buyer-led-creative-v1'
REVIEW_VERSION = 'buyer-led-diversity-review-v2'
GUIDANCE = (
    'Decide in this order: source-backed visible feature -> distinct buyer question -> '
    'visible action/demonstration -> simplest sufficient frame -> scene/light/copy. '
    'There is no assigned layout or room for a page number. Single-scene photography '
    'and one large detail photograph are complete valid designs, not incomplete layouts. '
    'Use two states only when their difference answers the question; reserve comparisons, '
    'locators, insets and icon panels for a genuine evidentiary or reading need. '
    'Do not turn every scene into a standing/sitting diptych or add a miniature full-body inset to every detail. '
    'Unify typography, photographic quality, identity and product, not rooms, poses or background surfaces. '
    'Brand palette governs text, panels and accents; choose each physical environment from its story '
    'unless the human brief explicitly fixes it. Respect such explicit restrictions, including a single location. '
    'Use different buyer questions across main/detail chapters; if source evidence is sparse, '
    'explain independent styling/selection tasks or missing evidence, not invented features, benefits or numbers. '
    'Counts and warnings are advice, not quotas or render gates. No invented product tests.')
BATCH_INSTRUCTION = (
    'Return ONLY the requested pageNumbers as complete creative briefs, not renderer prompts. '
    'This is a chunk of one set: first chunk defines a whole-set narrative and selling-point distribution; '
    'use pinnedDirection unchanged on continuation and consult completedPageMap to avoid duplicate information. '
    'Use completedCreativeReview as non-blocking feedback on background/panel dependence for remaining pages; '
    'do not rewrite completed pages or introduce extra review calls. '
    'Read completedPageMap for actual environment, crop, action, light, textZone and module/icon counts. '
    'Repeated same-side copy and icon modules are not brand consistency. For each remaining page choose '
    'a meaningful difference that supports its question, not a new synonym for the same photograph. '
    'A scene that already demonstrates the benefit may use a headline and short explanation with zero icons. '
    'Do not add inset windows, proof badges or a footer card merely because other pages have them. '
    'Deliberate repetition required by the human or platform is valid; never invent a feature or '
    'override an adopted style to satisfy a diversity warning. '
    'Respect adoptedGlobalStyle when supplied by the human; generated palette and style references are '
    'not a command to repeat rooms. Keep main/detail boundaries and explicit pure-white slots. '
    'Benchmark: a designed Japanese ecommerce detail set. Most detail pages pair photography with design devices '
    '(split comparisons, callout tags with leader lines, locator insets, 2-3 panel sequences, icon rows, color lineups); '
    'hero, mood and closing pages may be one photograph with typography, preferably in a warm real setting '
    '(window-lit interior, cafe, street, office) rather than a plain studio. Keep pages calm: at most 3 callout labels '
    'and 2 modules, generous whitespace. Never invent facts to fill a device. '
    'Use color, measurement, care or selection guidance only when it serves an actual buying question and '
    'the source scope; missing evidence is stated, not invented to fill a slot. '
    'For each requested integer page provide a meaningful title, role, unique goal/buyer question, '
    'scene, mood, effects (or none), lighting, concrete layout and shot, action, evidence, '
    '1-2 source-backed sellingPoints, observed variantIds, the layoutFamily that best demonstrates the question, hasHuman, '
    'target-language exact headline, optional subtitle/modules/labels, composition and visualMechanism. '
    'Only analysis.facts and permitted original sources define product facts. '
    'Unknowns, category diagnosis, reference design and knowledge methods are not product proof. '
    'Do not infer unseen construction or performance from source pictures. '
    'For white slots use a complete product on pure white with no human, text, labels or inset; '
    'other designed images are editorial. Honor explicit user framing/platform constraints.')


def snapshot(state, rhythm_version):
    white={r['page'] for r in state.get('sourceSlots',[]) if r.get('kind')=='white'}
    pages=[]
    for n in range(1,int(state['totalCount'])+1):
        row={'page':n,'section':'main' if n<=state['mainCount'] else 'detail',
             'purpose':'根据本页商品依据与买家问题独立决定；主图与详情避免重复职责'}
        if n in white:
            row.update(kind='white',layoutFamily='product_only',purpose='平台纯白完整单品，无人物、文案或辅助图')
        pages.append(row)
    result={'version':rhythm_version,'mode':VERSION,'mechanismVersion':mechanism.VERSION,'pages':pages,
            'decisionOrder':['商品依据','买家问题','可见演示','构图','场景光照','文案层级'],
            'methodLibrary':contract.context(state)['layoutFamilies'],
            'rules':[GUIDANCE,'方法库是可选工具，不是按页码执行的分配表；白底与人类明确限制优先。']}
    result['fingerprint']=hashlib.sha256(json.dumps(result,ensure_ascii=False,sort_keys=True).encode()).hexdigest()
    return result


def planning_context(state, snap):
    if snap.get('mode')!=VERSION:return {}
    policy=detail.context(state)
    # The old chapter schedule remains available to legacy resumes only.
    policy['detailChapters']=[]
    policy['chapterPolicy']='Choose source-backed buyer questions for actual counts; no fixed per-page chapter or frame allocation.'
    policy['rules']=[GUIDANCE,*[r for r in policy.get('rules',[]) if not any(old in r for old in
        ('不要把所有特效都设为none','尺码、洗护和选购核对安排在收尾'))]]
    policy['executionContract']['copyGuidance']=('克制文案密度，留足留白：每页主标题+一句副标题（副标题放在底部文案带），'
        '卖点模块0–2个，短标签至多3个（每个不超过12字，作为引线标注）。颜色名、标签都用目标语言，不用英文色名。'
        '只印已确认目标语言文案，纯白单品页无文字。')
    slots=[{'page':r['page'],'section':r['section'],'kind':r.get('kind','editorial'),
            'guide':'Pure-white product-only rule' if r.get('kind')=='white' else 'Choose an independent buyer question, not a fixed template'} for r in snap['pages']]
    return {'sourceSlots':slots,'detailDesignPolicy':policy,
            'creativePlanningPolicy':{'mode':VERSION,'instruction':GUIDANCE,'methodLibraryIsOptional':True,
                'reviewVersion':REVIEW_VERSION,'respectExplicitRestrictions':True},
            'seriesStyleReference':deepcopy(state.get('seriesStyleReference',{}))}


def bind(state, row):
    snap=state.get('visualRhythmSnapshot',{})
    if snap.get('mode')!=VERSION or not any(r['page']==row['page'] for r in snap.get('pages',[])):return {}
    family='product_only' if row.get('kind')=='white' else row.get('layoutFamily') or ('single_scene' if row.get('hasHuman') else 'single_detail')
    c=row.get('composition') or {}
    direction={'version':snap['version'],'policyVersion':VERSION,'page':row['page'],'section':row.get('section') or ('main' if row['page']<=state['mainCount'] else 'detail'),
               'purpose':row.get('goal',''),'purposeKind':'buyer-led','layoutFamily':family,
               'proofMethod':'按本页问题选择：'+family,'proof':row.get('evidence',''),
               'environment':row.get('scene',''),'action':row.get('action',''),
               'crop':c.get('crop') or row.get('shot',''),
               'textPlacement':c.get('textZone') or row.get('layout',''),
               'backgroundTreatment':'由本页场景与明确需求决定；品牌色仅约束文字、辅助底板和强调色',
               'informationDensity':'按本页阅读任务决定，不固定图标区或解释卡片数量',
               'annotation':row.get('effects','')}
    direction['visualMechanism']=mechanism.clean(row.get('visualMechanism'),{**row,'layoutFamily':family},direction)
    return direction


def page_memory(rows):
    """Bounded observations of saved choices, not a page-number assignment."""
    result=[]
    for p in sorted(rows,key=lambda p:p['page']):
        c=p.get('composition') or {}
        modules=p.get('sellingModules') or []
        icons=sum(bool(str(m.get('icon','')).strip()) and
                  str(m.get('icon','')).strip().lower() not in {'none','无'} for m in modules)
        scene=p.get('scene','')
        environment=next((name for name,pattern in (
            ('studio',r'摄影棚|影棚|工作室|studio'),
            ('office',r'办公|职场|office'),('cafe',r'咖啡|café|cafe'),
            ('home',r'公寓|客厅|书房|家中|living.room|apartment'),
            ('gallery',r'画廊|美术馆|艺术馆|gallery'),
            ('outdoor',r'室外|户外|街角|街道|步道|outdoor|street'))
            if re.search(pattern,scene,re.I)),'unspecified')
        crop=c.get('crop') or p.get('shot','')
        crop_group=next((name for name,pattern in (
            ('macro',r'微距|超近|macro'),('full',r'全身|全景|头.*鞋|full.body'),
            ('detail',r'特写|腰腹|胸下|胸部以下|膝下|大腿中|close.up'),
            ('medium',r'半身|中景|medium')) if re.search(pattern,crop,re.I)),'unspecified')
        zone=c.get('textZone') or (p.get('visualDesign') or {}).get('textPlacement') or ''
        left=bool(re.search(r'左|\bleft\b',zone,re.I));right=bool(re.search(r'右|\bright\b',zone,re.I))
        side='mixed' if left and right else 'left' if left else 'right' if right else 'center' if re.search(r'居中|中央|cent(?:er|re)',zone,re.I) else 'unspecified'
        result.append({'page':p['page'],'title':p.get('title','')[:100],
            'scene':scene[:180],'environmentGroup':environment,
            'layoutFamily':p.get('layoutFamily',''), 'crop':crop[:160],'cropGroup':crop_group,
            'action':str(p.get('action') or (p.get('visualMechanism') or {}).get('physicalAction',''))[:160],
            'lighting':str(p.get('lighting',''))[:160], 'textZone':zone[:160],'textSide':side,
            'moduleCount':len(modules),'iconCount':icons,'platformException':p.get('kind')=='white'})
    return result


def review(board):
    matrix=page_memory(board.get('pages',[]))
    rows=[p for p in board.get('pages',[]) if p.get('kind')!='white']
    warnings=[]
    if len(rows)>=6:
        neutral=r'(?:浅(?:暖)?灰|灰白|(?:暖)?米灰|素白|浅米(?:白|灰)?|暖白|米白|奶油白|light.gr[ae]y|off.white|beige)'
        surface=r'(?:墙面?|背景|地面|空间|影棚|摄影棚|wall|background|floor|studio)'
        nearby=r'[^，。.;\n]{0,24}'
        # A light garment color alone is not evidence of a light background.
        light=[p['page'] for p in rows if re.search(neutral+nearby+surface+'|'+surface+nearby+neutral,p.get('scene',''),re.I)]
        panels=[p['page'] for p in rows if p.get('layoutFamily') in {'story_strip','matched_compare','locator_macro',
             'editorial_spread','outfit_flatlay','surface_diptych','multi_detail_grid','vertical_detail_strip','info_board'}]
        if len(light)/len(rows)>=.6:
            warnings.append({'code':'background_bias','pages':light,'reason':'多数场景使用浅灰/米白空间。先核对是否为人类明确要求；若只是AI选定色板，建议把品牌色用于文字或底板，让实景按各页任务变化。'})
        singles=[p['page'] for p in rows if p.get('layoutFamily') in {'single_scene','single_detail'}]
        if len(panels)/len(rows)>=.85:
            warnings.append({'code':'panel_dependency','pages':panels,'reason':'几乎所有页面都依赖分栏、序列、定位或信息看板。首屏与氛围页可让一张照片配排版承担演示。'})
        if len(singles)/len(rows)>=.5:
            warnings.append({'code':'single_frame_bias','pages':singles,'reason':'过半页面只是单张照片。详情页建议改用对比分屏、引线标注、定位放大、序列或配色陈列等设计版式，让每页更像设计过的详情页。'})
        eligible=[p for p in matrix if not p['platformException']]
        for axis,code,reason in (
            ('environmentGroup','environment_reuse','同类实景反复出现。先核对用户是否限定地点；后续页可按买家问题选择另一真实环境，而不只是更换墙色或道具。'),
            ('textSide','text_position_bias','文字持续放在同一侧。后续页按主体动作和实际留白选择文字流向，不机械翻转人物，也不遮挡商品证据。')):
            groups={}
            for p in eligible:
                if p[axis] not in {'unspecified','mixed'}:groups.setdefault(p[axis],[]).append(p['page'])
            for pages in groups.values():
                if len(pages)>=4 and len(pages)/len(eligible)>=.65:
                    warnings.append({'code':code,'pages':pages,'reason':reason})
        icons=[p['page'] for p in eligible if p['iconCount']]
        if len(icons)/len(eligible)>=.65:
            warnings.append({'code':'icon_dependency','pages':icons,'reason':'多数页都带图标模块。后续场景或动作已直接解释卖点时，可只保留标题与短解释；细节标注只在需要定位时出现。不是要求删除已确认文案。'})
    return {'version':VERSION,'reviewVersion':REVIEW_VERSION,'blocking':False,'status':'review' if warnings else 'checked',
            'method':'已保存方案的文本线索与信息密度检查，不是成图相似度或质量评分；不暂停策划、生图或自动重写。',
            'warnings':warnings,'pageMatrix':matrix}
