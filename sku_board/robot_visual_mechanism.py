"""Saved proof-led art direction. Pure data, no model calls or migrations."""
from copy import deepcopy

VERSION = 'robot-visual-mechanism-v1'
SCHEMA = {
    'buyerQuestion': 'Chinese: the ONE buyer question this page answers',
    'demonstration': 'Chinese: observable garment feature + physical demonstration or source-backed comparison; not a generic mood or performance claim',
    'frameStructure': 'Chinese: concrete number/scale/relationship of frames, not just a layout name; follow saved layoutFamily',
    'readingPath': 'Chinese: title -> specific visual evidence -> explanation; vary hierarchy by page',
    'physicalAction': 'Optional Chinese: one concrete action (walk to stop, sit, turn, hold); no generic elegant standing on every page',
    'materialResponse': 'Optional Chinese: visible fold, contact, seam tension or hem response CAUSED by that action; not an inferred performance test',
    'lightInteraction': 'Optional Chinese: physical light direction and the shadow/highlight revealing the relevant surface or shape',
    'avoid': ['Chinese: up to 4 page-specific composition exclusions; not extra product facts or printed copy']}

# Structure is a visual method, never evidence of a garment's composition or
# performance. Product details are supplied by the analysis and chosen sources.
_GRAMMAR = {
    'single_scene': ('用一次具体活动中的衣物状态回答本页问题，不依靠前后对比证明效果',
                     '单幅场景照片主导；商品清楚，文字在自然留白，不默认增加副图或图标栏',
                     '本页问题→动作与衣物响应→必要短解释', '不要自动补站坐双联、局部小窗或底部图标卡片'),
    'single_detail': ('用一个原图可见部位的大特写展示真实结构或表面，不模拟内部结构或性能实验',
                      '一幅清楚局部近景主导；说明贴近该部位，不默认增加全身定位图',
                      '标题→关键部位→来源明确的短说明', '不要为填版式添加无关全身人像或重复细节网格'),
    'hero_split': ('用完整穿着或商品轮廓建立识别，只强调一个已观察设计重点',
                   '一幅主视觉主导；主标题明显大于解释，商品关键轮廓无遮挡',
                   '大标题→商品轮廓→一处关键解释', '不要多处等大细节抢走首屏主体'),
    'locator_macro': ('同件商品的整体位置与一个实际可见部位对应，以定位线连接',
                      '整体定位小图＋一幅占主画面的局部近景，线条止于真实部位',
                      '整体位置→主局部→结构短说明', '不要用无关全身站姿代替局部证据'),
    'vertical_detail_strip': ('将同件商品两至三处可见工艺按实际位置依次展示',
                             '一侧完整商品定位；另一侧纵向两至三张有边界的结构切片',
                             '整体→自上而下切片→相邻短标签', '不要只重复同一部位的轻微放大'),
    'multi_detail_grid': ('同件商品两至三处可见细节同光线呈现，每格回答一个局部问题',
                         '等距细节网格；每格一处部位、一条短说明，保留整体索引',
                         '标题→逐格细节→整体索引', '不要让所有格子成为相同机位的全身照'),
    'material_closeup': ('用真实衣面侧光、自然折叠与已有纹理特写展示表面，不模拟实验',
                        '大幅衣面或自然铺陈为主；一处纹理小窗与可读来源标签为辅',
                        '衣面质感→纹理特写→有来源说明', '不要生成纤维剖面、测试章或回弹实测'),
    'surface_diptych': ('同件商品的平整衣面与自然折叠并置，用光影说明可见纹理',
                       '两幅同权重衣面近景并置，分别保留表面纹理和折叠阴影',
                       '标题→平整衣面→折叠阴影→来源说明', '不要把两幅图标成未经实测的前后效果'),
    'matched_compare': ('同机位、光线、比例呈现有依据的两种状态；缺少原片时明确为设计示意',
                        '两幅同尺度对照共享基准线；只标可见差异，说明区与证据分离',
                        '问题标题→两个状态→对应差异', '不要改变人物身形、腿长或产品比例来制造效果'),
    'story_strip': ('用两个至三个明确不同的动作或搭配状态展示同件商品',
                    '两至三幅有阅读顺序的画面，共享商品尺度；各格保留动作发生的部位',
                    '短标题→第一状态→后续状态→共同解释', '不要把同一站姿换背景当作动作序列'),
    'editorial_spread': ('以具体活动中的商品状态为主，配一处与活动有关的真实局部',
                        '一幅主活动中景＋一幅相关细节，顶部或底部标题带与照片分离',
                        '场景标题→活动照片→相关细节→短解释', '不要重复空房间内正面站立加角落小字'),
    'outfit_flatlay': ('穿着照片与搭配平铺互相对应，辅助服饰明确非随商品附送',
                      '主穿着画面＋独立搭配平铺区，不让配饰覆盖本商品关键部位',
                      '整体穿搭→配饰关系→搭配说明', '不要把配饰标为商品套餐或赠品'),
    'color_lineup': ('仅将已确认SKU在同光线、同尺度下排列；有各色穿着依据时可用完整穿搭阵列',
                     '同一基准线的配色阵列；每色对应名称与可见拼色，单品或穿搭模式整页统一',
                     '选色标题→逐色主体→对应名称与拼色', '不要只展示单一颜色或扩充尚未确认的SKU'),
    'info_board': ('实际商品与有来源资料对应；缺少参数时展示核对位置与待确认项',
                   '商品定位区与资料解释区分开，标题和资料层级清楚，不伪装证书',
                   '资料标题→商品位置→实际资料→核对步骤', '不要生成评分、认证、服务保证或虚构尺码'),
    'closing_summary': ('用商品全貌与已确认信息帮助选购核对，不新增优惠或保证',
                        '一幅商品全貌＋少量已确认信息清单，收尾留白而非按钮',
                        '商品→已确认信息→需核对项', '不要加入点击按钮或无来源促销')}


def clean(raw, row, direction=None):
    """Optional for legacy plans; seed only when a new allocation was supplied."""
    if row.get('kind') == 'white':
        return {}
    if raw is None or raw == '':
        raw = {}
    if not isinstance(raw, dict):
        raise ValueError('核心视觉机制visualMechanism请使用对象')
    direction = direction or {}
    defaults = {}
    family = row.get('layoutFamily') or direction.get('layoutFamily')
    if direction and family in _GRAMMAR:
        demonstration, structure, path, avoid = _GRAMMAR[family]
        if direction.get('purposeKind') == 'usage':
            demonstration = '以站到坐或取放物品的自然动作展示可见衣物余量与褶皱，不宣称舒适时长或透气实测'
        defaults = dict(buyerQuestion=row.get('goal') or direction.get('purpose', ''),
                        demonstration=demonstration, frameStructure=structure,
                        readingPath=path, avoid=[avoid])
    if not raw and not defaults:
        return {}
    result = {}
    for key in ('buyerQuestion', 'demonstration', 'frameStructure', 'readingPath'):
        value = raw.get(key) or defaults.get(key, '')
        if not isinstance(value, str) or len(value) > 900:
            raise ValueError('核心视觉机制文字类型或长度异常：'+key)
        result[key] = value.strip()
    avoid = raw.get('avoid', defaults.get('avoid', []))
    if isinstance(avoid, str):
        avoid = [avoid] if avoid.strip() else []
    if not isinstance(avoid, list) or len(avoid) > 4 or any(not isinstance(v, str) or len(v) > 300 for v in avoid):
        raise ValueError('构图排除项请使用至多4条短句')
    result['avoid'] = [v.strip() for v in avoid if v.strip()]
    for key in ('physicalAction','materialResponse','lightInteraction'):
        if key not in raw:continue
        value=raw[key]
        if not isinstance(value,str) or len(value)>900:raise ValueError('物理导演字段类型或长度异常：'+key)
        if value.strip():result[key]=value.strip()
    return deepcopy(result)
