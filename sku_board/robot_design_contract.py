"""Additive design contracts: exact copy, apparel categories, SKU and layout.

No model/network calls and no writes. Existing signed pages are not migrated.
"""
from copy import deepcopy
import re

VERSION = 'robot-execution-contract-v1'
PRODUCT_ROLES = {'product', 'detail', 'usage'}
CATEGORIES = {'pants', 'top', 'dress', 'outerwear', 'skirt', 'other'}
COPY_FIELDS = ('subtitle', 'sellingModules')
PAGE_FIELDS = (*COPY_FIELDS, 'variantIds', 'layoutFamily')


def _text(value, limit, label, empty=True):
    if not isinstance(value, str) or len(value) > limit or not empty and not value.strip():
        raise ValueError(label+'的文字类型或长度异常')
    return value.strip()


def clean_copy(raw, kind):
    subtitle = _text(raw.get('subtitle', ''), 180, '副标题')
    modules = raw.get('sellingModules', [])
    if not isinstance(modules, list) or len(modules) > 3:
        raise ValueError('解释型卖点模块请使用至多3项文字对象')
    cleaned = []
    for m in modules:
        if not isinstance(m, dict):
            raise ValueError('卖点模块应包含标题与解释句')
        cleaned.append({'title': _text(m.get('title'), 100, '卖点模块标题', False),
                        'description': _text(m.get('description'), 240, '卖点解释句', False),
                        'icon': _text(m.get('icon', ''), 100, '图标建议')})
    if kind == 'white' and (subtitle or cleaned):
        raise ValueError('纯白底商品页应为无人无文案，副标题和卖点模块也留空')
    return {'subtitle': subtitle, 'sellingModules': cleaned}


def printed_copy(row):
    values = [row.get('headline', ''), row.get('subtitle', ''), *row.get('labels', [])]
    for module in row.get('sellingModules', []):
        values += [module['title'], module['description']]
    return [v for v in values if v]


def category_profile(state):
    analysis = state.get('analysis', {})
    category = analysis.get('productCategory')
    if category not in CATEGORIES:
        # Product analysis only, never a style-reference title or a requested
        # category which contradicts the supplied garment.
        observed = analysis.get('summary', '')
        pairs = [('dress', r'连衣裙|ワンピース'), ('outerwear', r'外套|大衣|夹克|コート'),
                 ('skirt', r'半身裙|スカート'), ('pants', r'裤|スラックス|パンツ'),
                 ('top', r'上衣|短袖|衬衫|针织衫|T恤|トップス')]
        matches = [c for c, pattern in pairs if re.search(pattern, observed, re.I)]
        category = matches[0] if len(matches) == 1 else 'other'
    profiles = {
        'pants': ('裤装', '腰头结构与穿搭层次', '裤脚与鞋履衔接', '日常选裤'),
        'top': ('上衣', '领口肩线与袖口细节', '衣摆与下装搭配', '日常选上衣'),
        'dress': ('连衣裙', '领口腰线与裙摆结构', '裙摆长度与鞋履衔接', '日常选连衣裙'),
        'outerwear': ('外套', '门襟扣具与领口结构', '袖口下摆与叠穿搭配', '日常选外套'),
        'skirt': ('半身裙', '腰头与裙摆剪裁', '裙摆长度与鞋履衔接', '日常选半身裙'),
        'other': ('服饰', '可见关键部位与结构', '衣物边缘与整体搭配', '日常选择服饰'),
    }
    label, structure, styling, concern = profiles[category]
    return {'category': category, 'label': label, 'structureChapter': structure,
            'stylingChapter': styling, 'concern': concern,
            'rule': '品类仅决定观察重点，不证明材质、耐洗、弹力、保暖或塑形功能；仅展示当前原图可见结构。'}


def clean_variants(raw, images):
    if not isinstance(raw, list) or len(raw) > 16:
        raise ValueError('SKU配色对应表请使用至多16项列表')
    roles = {r['index']: r['role'] for r in images}
    seen, result = set(), []
    for item in raw:
        if not isinstance(item, dict):
            raise ValueError('SKU配色应包含名称、原图编号和确认状态')
        key = _text(item.get('id'), 80, 'SKU编号', False)
        if key in seen:
            raise ValueError('SKU编号重复，请合并相同配色的原图')
        seen.add(key)
        indexes = item.get('sourceIndexes', [])
        status = item.get('status', 'pending')
        if status not in {'observed', 'pending'} or not isinstance(indexes, list) or len(indexes) > 16:
            raise ValueError('SKU来源或确认状态异常')
        invalid = [i for i in indexes if type(i) is not int or roles.get(i) not in PRODUCT_ROLES]
        if invalid:
            details = ', '.join(f'Image {i} ({roles.get(i, "unknown")})' for i in invalid)
            raise ValueError(f'SKU {key} 来源冲突：{details}；商品来源应为product/detail/usage，人物身份与风格来源请分别使用对应字段')
        if status == 'observed' and not indexes:
            raise ValueError('已观察SKU应有对应原图；缺少原图的配色保持待确认')
        result.append({'id': key, 'name': _text(item.get('name'), 160, 'SKU颜色名称', False),
                       'status': status, 'sourceIndexes': list(dict.fromkeys(indexes)),
                       'trim': _text(item.get('trim', ''), 300, 'SKU拼色细节')})
    return result


def selected_variants(state, row):
    keys = row.get('variantIds', [])
    if not isinstance(keys, list) or any(not isinstance(k, str) for k in keys) or len(keys) != len(set(keys)):
        raise ValueError('本页SKU编号请使用不重复的文字数组')
    known = {v['id']: v for v in state.get('analysis', {}).get('skuVariants', [])}
    selected = []
    for key in keys:
        if key not in known:
            raise ValueError('本页SKU编号尚无来源对应：'+key)
        if known[key]['status'] != 'observed':
            raise ValueError('本页配色仍待确认，请补充原图或选择已确认SKU：'+key)
        selected.append(deepcopy(known[key]))
    return selected


def garment_sources(state, row):
    variants = selected_variants(state, row)
    if variants:
        return {i for v in variants for i in v['sourceIndexes']}
    return {r['index'] for r in state.get('analysis', {}).get('images', []) if r['role'] in PRODUCT_ROLES}


def identity_anchor(state):
    people = [r['index'] for r in state.get('analysis', {}).get('images', []) if r['role'] == 'person']
    explicit = {r['index'] for r in state.get('references', []) if r['role'] == 'person'}
    return next((i for i in people if i in explicit), people[0] if people else 0)


_DETAIL_FAMILIES = ('matched_compare', 'hero_split', 'locator_macro', 'story_strip',
                    'locator_macro', 'material_closeup', 'multi_detail_grid', 'matched_compare',
                    'story_strip', 'story_strip', 'color_lineup', 'info_board', 'info_board', 'closing_summary')
_LAYOUTS = {
    'single_scene': ('一幅完整活动照片主导，按实际动作和关键衣物位置取景', '默认无副图；只有实际问题需要时才加辅助证据', '利用照片自然留白放置清楚标题与必要解释，不固定图标看板', '本页问题→场景动作与商品→必要解释'),
    'single_detail': ('一处真实部位的大幅近景主导，按原图可见结构取景', '默认无整体小图、分格或第二细节', '短标题与靠近真实部位的必要说明；不固定底部卡片', '标题→真实细节→与本页问题相关的解释'),
    'hero_split': ('主体占约65%，保留完整商品轮廓', '辅助证据占约10%，不遮商品', '标题与解释区约25%，与主体分离', '标题→商品整体→关键解释'),
    'locator_macro': ('真实部位微距占约60%', '整体定位图与一处放大视窗约20%', '短标题与至多3条定位说明约20%', '整体定位→局部细节→结构解释'),
    'matched_compare': ('两幅同尺度对照或使用状态约70%', '相同基准线和克制位置标注约10%', '问题标题与对照说明约20%', '问题→同条件对照→差异说明'),
    'story_strip': ('两至三幅动作/搭配序列约70%', '序号与场景标注约10%', '主标题和短解释约20%', '标题→依次看序列→适用情境'),
    'multi_detail_grid': ('两至三张真实部位细节网格约70%', '细线定位与对应标签约10%', '标题及每格解释约20%', '标题→逐格细节→做工信息'),
    'material_closeup': ('真实衣面或已上传面料特写约70%', '已提供成分标签或整体定位约10%', '材质标题与有依据说明约20%', '可见肌理→来源标签→解释'),
    'color_lineup': ('已观察SKU同尺度同光线陈列约70%', '腰头/拼色差异约10%', '颜色名称与选色说明约20%', '确认颜色数量→逐色对比→核对名称'),
    'info_board': ('商品定位与资料/测量示意约45%', '实际资料或待确认项约20%', '标题、清楚的说明和来源约35%', '标题→资料/测量位置→核对步骤'),
    'closing_summary': ('一幅商品全貌约50%', '已确认细节摘要约20%', '选购核对清单约30%，无按钮式CTA', '商品→已确认信息→待核对项'),
    'editorial_spread': ('主活动照片约60%，采用中景而非固定全身立像', '相关局部或第二动作约20%', '顶部或底部标题和场景解释约20%', '主标题→活动与商品→局部说明'),
    'vertical_detail_strip': ('两至三张纵向部位切片约65%', '整体位置索引约10%', '每幅相邻的短标题和解释约25%', '定位→从上到下部位→解释'),
    'surface_diptych': ('真实商品衣面与自然折叠双画幅约75%', '可读来源标签或定位约5%', '上下标题与对应说明约20%', '标题→两处衣面→来源核对'),
    'outfit_flatlay': ('实际穿着图约55%，商品轮廓完整可见', '辅助搭配平铺约25%，不暗示为售卖附件', '短标题与搭配说明约20%', '上身→搭配关系→说明'),
    'product_only': ('完整单品占主画面，严格纯白背景', '无辅助图、人物或图标', '无文字', '完整商品'),
}


def layout_contract(state, row):
    family = row.get('layoutFamily', '')
    if row.get('kind') == 'white':
        family = 'product_only'
    elif not family:
        offset = row['page'] - int(state.get('mainCount', 0)) - 1
        family = _DETAIL_FAMILIES[offset % len(_DETAIL_FAMILIES)] if offset >= 0 else ('hero_split', 'info_board', 'matched_compare', 'locator_macro')[max(0, row['page'] - 1) % 4]
    if family not in _LAYOUTS:
        raise ValueError('本页版式类型未识别，请选择已列出的layoutFamily')
    primary, support, copy, order = _LAYOUTS[family]
    return {'family': family, 'primaryArea': primary, 'supportArea': support, 'copyArea': copy,
            'readingOrder': order, 'rules': [
                '分区比例是构图指导，不作为产品数据或上图文案。',
                '移动端先看清主标题和主体，解释句保持易读，不缩成角落小字。',
                '留白围绕信息层级，标签不遮人脸、腰头、接缝等本页关键证据。',
                '白底单品规则、已确认商品事实与用户明确修改边界优先。']}


def context(state):
    return {'version': VERSION, 'category': category_profile(state),
            'skuVariants': deepcopy(state.get('analysis', {}).get('skuVariants', [])),
            'identityAnchorOriginalIndex': identity_anchor(state),
            'layoutFamilies': list(_LAYOUTS),
            'copyGuidance': '设计页用主标题抓注意力，副标题补充场景，1–3个卖点模块各含短标题+一句解释；不必每张塞满，白底页全部留空。每句使用配置目标语言，icon是图标建议不是要印的英文。',
            'skuGuidance': '有SKU表时每页用variantIds明确实际颜色；多色陈列只用observed项。单色页只引用该SKU来源，避免其他配色主图污染。待确认颜色不生成。',
            'identityGuidance': '单一模特系列沿用同一个身份来源；同一身份不等于复制姿态。只比较造型一致性，不识别现实人物身份。'}
