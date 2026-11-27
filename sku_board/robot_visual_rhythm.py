"""Purpose-aware visual allocation and explainable text-only repetition review.

Pure functions: no provider calls, project writes, image grading or automatic
repair. Directions guide design, never add facts about the current garment.
"""
from collections import defaultdict
from copy import deepcopy
from difflib import SequenceMatcher
import hashlib
import json
import re
from . import robot_detail_policy as detail, robot_design_contract as design
from . import robot_visual_mechanism as mechanism

VERSION = 'robot-visual-rhythm-v1'
_METHODS = {
    'hero': [('hero_split','轮廓主视觉','完整商品与上身轮廓，不做未经验证的效果对比'),
             ('editorial_spread','专题开篇','三分之二穿搭镜头加顶部标题，区别于第一屏')],
    'info': [('info_board','产品信息看板','整件商品定位与已确认资料分区')],
    'pain': [('story_strip','选购情境双联画','真实衣橱选择问题，不夸张身体缺陷')],
    'solution': [('locator_macro','整体与关键部位联动','用可见结构回应前页疑问，不画虚构内部机制')],
    'benefit': [('locator_macro','整体定位与单处放大','一个真实部位的近景与整体相互定位'),
                ('story_strip','同款动作序列','两个自然动作展示同一可见特征'),
                ('editorial_spread','穿搭与局部证据','一幅中景与一处真实细节连接解释')],
    'comparison': [('matched_compare','同条件对照','相同机位/光线/身体比例；没有对照原片时标设计示意，不宣称实测')],
    'structure': [('locator_macro','结构定位放大','整体定位＋一处已观察结构，不凭空补里层'),
                  ('vertical_detail_strip','纵向结构切片','同一个真实部位的两至三处有序特写'),
                  ('multi_detail_grid','关联细节解释','两至三处已观察部位对应短说明')],
    'depth': [('locator_macro','结构与穿着关系','放大可见结构，解释其视觉关系'),
              ('story_strip','状态变化序列','静止与自然动作并置，不伪装实验'),
              ('editorial_spread','局部与全貌对照','近景与上身关系并列，不重复同一特写')],
    'details': [('multi_detail_grid','细节网格','两至三张真实部位，尺寸、光线与标签对齐'),
                ('vertical_detail_strip','工艺阅读条带','纵向排列独立可见部位，顺序阅读')],
    'material': [('material_closeup','表面质感大画幅','侧光呈现已有衣面；成分仅来自可读资料'),
                 ('surface_diptych','衣面与自然褶皱双联','不同区域的真实表面与自然折叠，不推断功能')],
    'styling': [('editorial_spread','生活专题双画幅','中景活动与搭配细节配对'),
                ('outfit_flatlay','穿搭与配饰平铺','上身图配辅助服饰平铺；配饰不暗示随商品附送'),
                ('story_strip','三场景矩阵','三个不同活动使用情境，不是三张同姿态换色')],
    'season': [('story_strip','季节搭配矩阵','仅按用户提供季节和衣物用途安排')],
    'lifestyle': [('editorial_spread','行动与细节双联','一个实际活动与相关商品部位'),
                  ('story_strip','生活动线序列','到达、停留、离开三段状态，商品持续清楚')],
    'usage': [('story_strip','自然活动序列','自然动作示意可见余量，不宣称时长/透气实测')],
    'colors': [('color_lineup','真实配色陈列','同尺度同光线，仅列当前已确认SKU')],
    'trust': [('info_board','可追溯资料看板','无认证/评价资料时仅列中性已确认信息')],
    'care': [('info_board','洗护资料解读','有洗标才用具体温度/图标，无资料列待确认项')],
    'specification': [('info_board','选码与测量指引','有尺码表才填写数字，无资料用明确标示意的测量位置')],
    'decision': [('closing_summary','选购核对收尾','商品与已确认资料清单，无虚构价格或按钮')],
}
_MAIN = ('hero','info','pain','benefit','structure','styling','comparison','material','styling','colors')
_BACKGROUNDS = ('品牌浅中性底＋深色字；与服装轮廓保留对比',
                '品牌色域内中灰底＋浅色字；服装实物颜色保持准确',
                '低饱和环境实景＋清楚的独立文字区',
                '干净摄影棚分区底＋一处受控强调色')
_TEXT = ('上方横向主标题＋下方解释带','左下标题组＋顶部一行辅助说明',
         '右侧清楚的说明栏＋主体靠左','顶部标题带＋图下对应短说明',
         '左右双画幅底部对应说明','底部横向解释区，主体占上部')
_ENV = ('自然光街道转角，执行一个具体到达动作',
        '日常室内桌边，执行放下物品或取用物品的动作',
        '安静书店或生活店入口，停步看向侧面而非重复直行',
        '建筑外侧台阶平台，自然转身且完整展示商品')
_ACT = ('自然转身，商品轮廓保持清楚','行走到停步的两状态','站到坐的自然过渡，不夸张拉伸',
        '取放随身物品的侧向动作，关键部位不遮挡')
_CROP = ('完整上身轮廓与相关部位','三分之二中景＋独立局部特写','局部近景与整体定位图','正侧两个有依据的视角')


def allocate(state):
    slots={s['page']:s for s in detail.source_slots(state)}
    counts=defaultdict(int);rows=[];main=int(state.get('mainCount',0))
    for n in range(1,int(state.get('totalCount',0))+1):
        slot=slots.get(n,{})
        kind=slot.get('kind') or _MAIN[(n-1)%len(_MAIN)]
        occurrence=counts[kind];counts[kind]+=1
        if kind=='white':
            row={'page':n,'purpose':'平台纯白商品图','layoutFamily':'product_only','proofMethod':'完整商品摄影',
                 'proof':'只展示已观察角度和确认颜色','crop':'完整单品，按实物比例',
                 'action':'无人物或手部','environment':'纯白无影背景','backgroundTreatment':'严格纯白',
                 'textPlacement':'none','informationDensity':'无文字','annotation':'无特效、标注、辅助图'}
        else:
            family,method,proof=_METHODS.get(kind,_METHODS['info'])[occurrence%len(_METHODS.get(kind,_METHODS['info']))]
            if n>main and n==state['totalCount'] and kind=='info':family,method,proof=_METHODS['decision'][0]
            human=kind in {'hero','pain','benefit','solution','styling','season','lifestyle','usage','comparison'}
            row={'page':n,'purpose':slot.get('name') or method,'layoutFamily':family,'proofMethod':method,'proof':proof,
                 'crop':_CROP[(n+occurrence-1)%len(_CROP)] if human else '真实部位近景为主；保留一处整体定位',
                 'action':_ACT[occurrence%len(_ACT)] if human else '静物拍摄；只在说明可见特征所需时出现手部',
                 'environment':_ENV[(n+occurrence-1)%len(_ENV)] if human else '独立静物台或真实商品定位底板，不加无关全身肖像',
                 'backgroundTreatment':_BACKGROUNDS[(n-1)%len(_BACKGROUNDS)],
                 'textPlacement':_TEXT[(n-1)%len(_TEXT)],
                 'informationDensity':('低密度：主标题＋一句解释','中密度：主标题＋至多两组说明','解释型：标题＋2–3处来源明确的标注')[(n-1)%3],
                 'annotation':'仅在定位/对照/细节页用细线或放大视窗指向实际部位；生活照可无，不加装饰粒子'}
            if kind in {'hero','styling','lifestyle','season'}:
                row['informationDensity']='低至中密度：清楚的主标题与场景解释，不塞满卖点卡片'
            if kind=='colors':row.update(environment='同光线静物陈列',action='无人物',crop='完整已确认SKU等比排列')
        row['purposeKind']=kind
        row['visualMechanism']=mechanism.clean(None,{'kind':kind,'layoutFamily':row['layoutFamily']},row)
        if kind=='colors':
            variants=[v for v in state.get('analysis',{}).get('skuVariants',[]) if v.get('status')=='observed']
            worn={r['index'] for r in state.get('analysis',{}).get('images',[]) if r.get('role')=='usage'}
            can_wear=len(variants)>1 and all(worn.intersection(v.get('sourceIndexes',[])) for v in variants)
            row['presentationMode']='worn_lineup' if can_wear else 'product_lineup'
            if can_wear:
                row['visualMechanism']['frameStructure']='已确认各色的完整穿搭并列，共用人物尺度与落脚基准线；每色对应独立名称与搭配解释'
                row['environment']='同光线中性穿搭陈列空间，服装各色按原图保持准确'
        # Evidence pages should not receive a random full-body crop or gesture
        # from the scene-variation cycle. The grammar describes the actual view.
        if kind!='white' and row['layoutFamily'] in {'locator_macro','vertical_detail_strip','multi_detail_grid','material_closeup','surface_diptych','info_board','color_lineup'}:
            row['crop']=row['visualMechanism']['frameStructure']
            row['action']=('同尺度穿搭阵列，每色姿态克制且完整呈现商品' if row.get('presentationMode')=='worn_lineup'
                else '静物或实际部位展示；仅在必要时加入自然手部，不添加无关全身站姿')
        if kind=='usage':row['action']='站到坐或取放物品的自然过渡，关键衣物部位清楚'
        row['version']=VERSION;row['section']='main' if n<=main else 'detail';rows.append(row)
    result={'version':VERSION,'mechanismVersion':mechanism.VERSION,'pages':rows,'rules':[
        '用户明确的风格/场景限制、平台规范、商品事实与白底规则优先；以下差异化方向是设计建议，不新增产品属性。',
        '统一字体、色彩关系、人物身份与商品；背景明暗、动作、画幅分区和文字位置分别安排，不把品牌一致性理解为同一房间。',
        '相邻非白底页至少改变两项：证明方法、景别、动作、文字位置、信息密度；同一买家问题换一种可见证据而非只换颜色。',
        '若当前风格明确只用浅底，就在浅色域内变化光影和版式，不强行用深底；若限制同一地点，则变化动作、镜头与阅读结构。',
        '每页先落实唯一买家问题和来源，再决定图解；不为追求不同编造剖面、测试、隐藏结构、评价或效果数字。',
        '正文里给出具体构图、镜头和场景，与该页visualDesign方向一致；不要只返回一个layoutFamily标签。']}
    result['fingerprint']=hashlib.sha256(json.dumps(result,ensure_ascii=False,sort_keys=True).encode()).hexdigest()
    return result


def context(snapshot,numbers):
    if snapshot.get('version')!=VERSION:return {}
    return {k:deepcopy(v) for k,v in snapshot.items() if k!='pages'} | {'pages':[deepcopy(r) for r in snapshot['pages'] if r['page'] in numbers]}


def bind(state,row):
    snapshot=state.get('visualRhythmSnapshot') or {}
    if snapshot.get('mode')=='buyer-led-creative-v1':
        from . import robot_creative_planning
        return robot_creative_planning.bind(state,row)
    if snapshot.get('version')!=VERSION:return {}
    return next((deepcopy(r) for r in snapshot['pages'] if r['page']==row['page']),{})


def preview(state):
    allocation=allocate(state);total=int(state.get('totalCount',0))
    selected=[]
    # Representative means different visual jobs, not fixed page numbers which
    # can all happen to be lifestyle portraits in a customized source map.
    for family in ('hero_split','locator_macro','material_closeup','story_strip','color_lineup','multi_detail_grid'):
        row=next((r for r in allocation['pages'] if r['layoutFamily']==family),None)
        if row:selected.append(row['page'])
    families={r['layoutFamily'] for r in allocation['pages'] if r['page'] in selected}
    for row in allocation['pages']:
        if len(selected)>=min(6,total):break
        if row['layoutFamily'] not in families and row['layoutFamily']!='product_only':
            selected.append(row['page']);families.add(row['layoutFamily'])
    for row in allocation['pages']:
        if len(selected)>=min(6,total):break
        if row['page'] not in selected and row['layoutFamily']!='product_only':selected.append(row['page'])
    return {**context(allocation,selected),'status':'proposal','note':'下一轮设计分配预览，不是已生成提示词；现有方案和图片保持原样。'}


def _find(text,patterns):
    return next((key for key,pattern in patterns if re.search(pattern,text,re.I)), '')


def review(board):
    warnings=[];groups=defaultdict(list);left=[];editorial=[]
    families=defaultdict(list)
    for row in sorted(board.get('pages',[]),key=lambda r:r['page']):
        if row.get('kind')=='white':continue
        editorial.append(row)
        if row.get('layoutFamily'):families[row['layoutFamily']].append(row['page'])
        scene=row.get('scene','');motion=scene+' '+row.get('action','')
        if row.get('hasHuman'):
            place=_find(scene,[('画廊/展厅',r'艺术空间|艺术画廊|画廊|展厅|gallery|art space|exhibition'),
                               ('咖啡馆',r'咖啡|café|cafe|coffee'),('办公连廊',r'连廊|corridor'),
                               ('街道',r'街头|街道|林荫|street'),('镜前',r'试衣镜|镜前|mirror')])
            action=_find(motion,[('坐姿',r'倚坐|坐于|坐在|坐姿|坐着|seated|sitting'),
                                 ('行走',r'迈步|迈进|步态|步伐|行走|漫步|缓步|信步|walking|stride'),
                                 ('站姿',r'站立|站姿|standing')])
            shot=_find(row.get('shot',''),[('全身',r'全身|全景|远景|full.body|wide'),
                                         ('近景',r'微距|特写|局部|macro|close'),('中景',r'中景|medium')])
            if place and action:groups[(place,action,shot or '未分类景别')].append(row['page'])
        if re.search(r'左侧|左上|left',row.get('layout',''),re.I) and re.search(r'右侧|右方|right',row.get('layout',''),re.I):
            if re.search(r'文|标题|字|copy|headline',row.get('layout',''),re.I):left.append(row['page'])
    for (place,action,shot),nums in groups.items():
        if len(nums)>=2:
            warnings.append({'code':'scene_reuse','pages':nums,'reason':f'多页重复{place}＋{action}＋{shot}。建议保留一页，其余更换证明方式、动作或画幅结构；仅为文本线索，需人工核对。'})
    if len(editorial)>=6 and len(left)/len(editorial)>=.65:
        warnings.append({'code':'layout_bias','pages':left,'reason':'多数设计页反复使用左右分栏＋说明。建议穿插上下、序列、矩阵、整体定位和横向解释带；自动识别仅提示分栏倾向。'})
    for family,nums in families.items():
        if len(editorial)>=6 and len(nums)/len(editorial)>=.6:
            warnings.append({'code':'family_reuse','pages':nums,'reason':'多数设计页使用相同版式类型 '+family+'；若并非用户指定，建议分配其他画幅结构。仅作提醒，不自动重排。'})
    # A new cafe/background or layout label does not create a new proof. Compare
    # complete questions AND demonstrations, not common product nouns alone.
    proof_groups=[]
    for row in editorial:
        m=row.get('visualMechanism') or {}
        question=re.sub(r'[^\w]', '', m.get('buyerQuestion','')).casefold()
        proof=re.sub(r'[^\w]', '', m.get('demonstration','')).casefold()
        if len(question)<6 or len(proof)<12:continue
        group=next((g for g in proof_groups
                    if SequenceMatcher(None,question,g['question'],autojunk=False).ratio()>=.82
                    and SequenceMatcher(None,proof,g['proof'],autojunk=False).ratio()>=.82),None)
        if group:group['pages'].append(row['page'])
        else:proof_groups.append({'question':question,'proof':proof,'pages':[row['page']]})
    for group in proof_groups:
        if len(group['pages'])>1:
            warnings.append({'code':'buyer_proof_reuse','pages':group['pages'],
                'reason':'这些页的买家问题与展示方法文本高度接近，即使背景或版式不同也可能重复。建议保留一页，其余采用独立问题、动作及可见证据；只作文本提醒，不暂停任务，也不自动重写。'})
    for previous,current in zip(editorial,editorial[1:]):
        if current['page']!=previous['page']+1:continue
        def axes(row):
            m=row.get('visualMechanism') or {}
            return [m.get('demonstration',''),m.get('frameStructure',''),row.get('shot',''),
                    row.get('action',''),row.get('composition',{}).get('textZone','')]
        pairs=[(re.sub(r'\s+','',a).casefold(),re.sub(r'\s+','',b).casefold())
               for a,b in zip(axes(previous),axes(current)) if a and b]
        if len(pairs)>=3 and sum(a!=b for a,b in pairs)<2:
            warnings.append({'code':'adjacent_visual_reuse','pages':[previous['page'],current['page']],
                'reason':'相邻页的展示动作、画幅结构、景别或文字区文本过于接近；优先更换卖点展示方式，而非只换背景。仅作文本提醒，不暂停策划或生图。'})
    return {'version':VERSION,'status':'review' if warnings else 'checked','method':'场景/动作/景别关键词组合＋分栏倾向检查；不是图像相似度评分或成图质量验收。','warnings':warnings}
