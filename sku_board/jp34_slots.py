"""Versioned apparel slot purposes; independent of product facts and model I/O."""
from copy import deepcopy
import json

VERSION = 'apparel-34-slots-v1'
COUNT = 34
MAIN_COUNT = 20

# The screenshot's copy labels denote independent frames, not copied prompts.
_ROWS = (
    ('首图主视觉', 'hero'), ('基础信息展示图', 'info'), ('用户痛点图', 'pain'),
    ('核心卖点图 1', 'benefit'), ('核心卖点图 2', 'benefit'), ('核心卖点图 2（副本）', 'benefit'),
    ('效果对比图', 'comparison'), ('局部结构解析图', 'structure'),
    ('局部结构解析图（副本）', 'structure'), ('局部结构解析图（副本）（副本）', 'structure'),
    ('场景穿搭图 1', 'styling'), ('场景穿搭图 2', 'styling'), ('场景穿搭图 3', 'styling'),
    ('场景穿搭图 3（副本）', 'styling'), ('场景穿搭图 3（副本）', 'styling'),
    ('材质/面料展示图 1', 'material'), ('材质/面料展示图 2', 'material'),
    ('白底图 1', 'white'), ('白底图 2', 'white'), ('白底图 2（副本）', 'white'),
    ('详情首屏主视觉', 'hero'), ('信任背书图', 'trust'), ('颜色合集图', 'colors'),
    ('用户痛点引入图', 'pain'), ('解决方案承接图', 'solution'),
    ('核心卖点深度图', 'depth'), ('核心卖点深度图（副本）', 'depth'),
    ('核心卖点深度图（副本）（副本）', 'depth'), ('细节合集图', 'details'),
    ('面料展示', 'material'), ('季节/搭配图', 'season'),
    ('生活方式场景 1', 'lifestyle'), ('生活方式场景 2', 'lifestyle'), ('生活方式场景 3', 'lifestyle'),
)
SLOTS = tuple({'page': n, 'id': f'apparel34-{n:02}', 'name': name, 'kind': kind,
               'section': 'main' if n <= MAIN_COUNT else 'detail',
               'sectionIndex': n if n <= MAIN_COUNT else n - MAIN_COUNT}
              for n, (name, kind) in enumerate(_ROWS, 1))
_BY_PAGE = {s['page']: s for s in SLOTS}
PURPOSE = {'hero':'hero', 'info':'productInfo', 'pain':'painSolution', 'benefit':'benefitProof',
           'comparison':'comparison', 'structure':'craft', 'styling':'lifestyle', 'material':'craft',
           'white':'productOnly', 'trust':'trust', 'colors':'colorLineup', 'solution':'benefitProof',
           'depth':'benefitProof', 'details':'craft', 'season':'lifestyle', 'lifestyle':'lifestyle'}
_PROOF_KINDS = {'pain', 'benefit', 'comparison', 'solution', 'depth'}
_HUMAN_KINDS = {'hero', 'pain', 'benefit', 'comparison', 'styling', 'solution', 'depth', 'season', 'lifestyle'}
_ROLE = {'hero':'Hook', 'info':'Prove', 'pain':'Enrich', 'benefit':'Prove', 'comparison':'Prove',
         'structure':'Prove', 'styling':'Enrich', 'material':'Prove', 'white':'Prove', 'trust':'Trust',
         'colors':'Enrich', 'solution':'Prove', 'depth':'Prove', 'details':'Prove', 'season':'Enrich', 'lifestyle':'Enrich'}
_GUIDES = {
    'hero': 'A product-led Hook with an immediately readable reason to care: dominant subject, clear Japanese headline and one source-backed proof/explanation. A strong silhouette is valid, but an anonymous portrait plus tiny corner text is not enough. Follow the assigned visual plan.',
    'info': 'A readable product-information overview using only confirmed category, sizes, colors and composition. Unknown specifications stay absent. This is not another benefit poster.',
    'pain': 'A specific source-backed clothing-choice concern with empathetic Japanese copy and a recognizable daily situation. No invented body defect, fake test, or exaggerated before/after.',
    'benefit': 'One assigned, source-backed selling point, proved through the assigned demonstration, observed close-up or construction arrangement. Headline, visible evidence and readable explanation form three information layers. Vary proof method across these slots, not merely pose or color.',
    'comparison': 'One meaningful comparison with matched person, pose, scale, camera and light. Without real comparison originals label the image as a design illustration, not a measured test. Do not distort anatomy or invent results.',
    'structure': 'One clearly observed garment part dominates a tight construction view. Optional short accurate labels; do not add a face or full-body model to fill space. Hidden structure is not invented.',
    'styling': 'Source-appropriate coordinated outfits in Japanese daily-life activities. Follow the assigned single, paired or sequence layout. Preserve the product and identity; vary activity, crop and evidence. Give the scene a useful headline and concise explanation rather than repetitive corner slogans.',
    'material': 'Fabric or garment-surface photography dominates. With no real close-up use a wider garment detail, not invented microscopic weave. Visible drape is not proof of breathability, elasticity or wrinkle resistance. One short title and optional factual label.',
    'white': 'A complete product-only view on pure white, no person, hands, mannequin, hanger, text, icons, prices, badges or inset. Preserve actual garment proportions; never fill the canvas by stretching it. Use only observed angles and documented colors.',
    'trust': 'Use only supplied traceable reviews, ratings, certifications or service terms. If none exist, show neutral confirmed product points without stars, award seals, fabricated quotes, numbers or guarantees.',
    'colors': 'Matched complete products in a documented-color lineup, with accurate Japanese color names only. A size chart is not a color. Do not create unobserved colorways or copy a reference garment.',
    'solution': 'Visually answer the preceding pain slot with the actual product design and a credible use state. One clear solution, not a new list of unrelated benefits; no fabricated measured improvement.',
    'depth': 'Explain one source-backed design through visible construction and its wearing consequence. Use a substantially closer crop or different evidence than its earlier benefit frame. At most three related annotations.',
    'details': 'A consistent, well-aligned collection of two or three independently observed garment details. Each has one short factual label. Main and close-up structures and colors must match.',
    'season': 'Three readable source-appropriate Japanese use/styling scenes in one coordinated matrix. Clothing and footwear follow supplied season and locale; absent season evidence use ordinary neutral contexts, not invented weather-performance claims.',
    'lifestyle': 'A connected Japanese daily-life moment with purposeful natural activity. Follow the assigned immersive, paired-detail or closing-summary layout; keep the garment visible. Do not replace the activity with a generic standing portrait or invented feature-icon grid.',
}
_FRAMES = {
    1:'Product-led editorial hero, subject to the right and restrained copy in left negative space.',
    2:'One complete product locator beside a clean specifications block.',
    3:'One empathetic wardrobe-choice situation with two concise concern modules.',
    4:'Dominant wearing view showing the first assigned design feature.',
    5:'Closer product interaction showing a second observed feature, not the first hero crop.',
    6:'Product-led side or alternate observed detail showing a third distinct evidence angle.',
    7:'Equal matched comparison panels with consistent baseline and restrained labels.',
    8:'Tight crop of the first verified structural feature, one useful locator if needed.',
    9:'A different verified structural part fills the frame, different crop from slot 8.',
    10:'A third observed construction detail or another documented view; no guessed reverse.',
    11:'Workday styling if appropriate: a small purposeful movement in a quiet local interior.',
    12:'Relaxed daily styling: a natural pause near a window, product remains unobstructed.',
    13:'Outdoor local styling: moderate walking step, garment length and silhouette readable.',
    14:'A different practical outfit and activity, choose a closer editorial crop than slot 13.',
    15:'Another distinct product-appropriate styling situation, not a copied standing pose.',
    16:'Garment drape and surface in a broad tactile product-only close-up.',
    17:'A second observed fabric region or seam-level surface view, not microscopic invention.',
    18:'Complete verified front garment laid flat, isolated on pure white.',
    19:'Complete verified back or side garment on pure white; if absent use another observed front view.',
    20:'Another documented color or observed angle on pure white, complete and product-only.',
    21:'Detail-page opening editorial photograph, different crop and reading rhythm from slot 1.',
    22:'One product view with up to three substantiated trust modules; neutral facts if no trust evidence.',
    23:'Matched documented-color product grid, consistent scale and lighting.',
    24:'Recognizable everyday clothing concern introducing the following solution, no fake test.',
    25:'One clear product-based solution to slot 24, visibly locate the responsible design.',
    26:'First benefit deep dive: enlarged observed mechanism with a concise wearing explanation.',
    27:'Second benefit deep dive: a different evidence crop and arrangement from slot 26.',
    28:'Third benefit deep dive: independent source-backed construction explanation.',
    29:'Two or three observed details arranged as a calm photographic collection.',
    30:'Fabric surface and actual drape in a product-only composition, different from slots 16 and 17.',
    31:'A readable three-scene coordinated-use matrix in one image, using source-appropriate contexts and the same documented product.',
    32:'One purposeful indoor daily-life activity with natural product visibility.',
    33:'One different outdoor daily-life activity with a distinct camera distance and action.',
    34:'A calm closing daily-life moment, distinct from the previous two scenes; no invented promotion.',
}


def active(page):
    return page.get('jp34LayoutVersion') == VERSION and page.get('jp34SlotKind') in _GUIDES


def saved_count(value):
    """An explicit complete saved plan keeps its size even in old HTTP clients."""
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except (ValueError, TypeError):
            return None
    if not isinstance(value, list) or not 10 <= len(value) <= COUNT:
        return None
    numbers = [p.get('page') for p in value if isinstance(p, dict)]
    return len(value) if len(numbers) == len(value) and sorted(numbers) == list(range(1, len(value)+1)) else None


def slot(page):
    return _BY_PAGE.get(int(page.get('page') or 0), {}) if active(page) else {}


def instruction(page):
    if not active(page):
        return ''
    from . import jp34_visual_rhythm
    visual = jp34_visual_rhythm.plan(page)
    return ('[APPAREL 34 SLOT — ' + page['jp34SlotKind'] + '] ' +
            _GUIDES[page['jp34SlotKind']] + ' ' + _FRAMES[int(page['page'])] +
            ' Assigned layout: ' + visual['layout'] + '. ' + visual['zones'] +
            ' Assigned source facts and explicit user edits control the product, not the sample garment in another slot. '
            'Copy labels in slot names are editor labels, never printed or permission to duplicate a composition.')


def recipe(number):
    s = _BY_PAGE[number]
    kind = s['kind']
    return {'role':s['name'], 'objective':_GUIDES[kind], 'focusSlot':s['id'],
            'section':s['section'], 'scene':_FRAMES[number],
            'pose':'No human or hand.' if kind not in _HUMAN_KINDS else
                   'One simple product-appropriate action chosen for this slot; obey the user face crop and outfit requirements.',
            'composition':_FRAMES[number], 'evidence':_GUIDES[kind], 'headline':'', 'copyLabels':[],
            'pageArchetype':s['name'], 'displayEffect':_GUIDES[kind],
            'jp34LayoutVersion':VERSION, 'jp34SlotKind':kind,
            'textPolicy':'none' if kind == 'white' else 'minimal',
            'hasHuman':kind in _HUMAN_KINDS}


def bind_sources(pages, points):
    """Bind IDs without changing slot roles, sections, geometry or copy density."""
    result = deepcopy(pages)
    benefits = [(i,p) for i,p in enumerate(points,1) if p.get('sourceType') != 'authority']
    authority = [(i,p) for i,p in enumerate(points,1) if p.get('sourceType') == 'authority']
    # Give real source coverage to dedicated evidence slots before their repeats.
    anchors = [4,5,6,8,9,10,26,27,28,29,16,17,30,11,12,13,14,15,31,32,33,34,1,3,21,24,25,7]
    assigned = {n:benefits[i % len(benefits)] for i,n in enumerate(anchors)} if benefits else {}
    for page in result:
        if not active(page):
            continue
        n = int(page['page'])
        pair = authority[0] if n == 22 and authority else assigned.get(n)
        old = (page.get('sourcePointIndex',0), page.get('sourcePointVerbatim',''))
        if pair:
            i,p = pair
            title = str(p.get('title') or '').strip()
            description = str(p.get('description') or '').strip()
            verbatim = str(p.get('sourceVerbatim') or (title + '\n' + description)).strip()
            page.update(sourcePointIndex=i, sourcePointKind=p.get('kind','main'),
                        sourcePointType=p.get('sourceType','selling_point'), sourcePointVerbatim=verbatim,
                        focusTitle=title, focusDescription=description, focus=title + ('。' + description if description else ''))
        else:
            page.update(sourcePointIndex=0, sourcePointKind='support', sourcePointType='planner_support',
                        sourcePointVerbatim='', focusTitle=page['role'], focusDescription=page['objective'],
                        focus=page['role'] + '。' + page['objective'])
        if old != (page['sourcePointIndex'], page['sourcePointVerbatim']):
            for k in ('modelPrompt','visualEnhancement','jp25PageDirection','localizedSellingPointTitle','directorSellingPointEvidence'):
                page.pop(k,None)
            if page.get('jp25AuthoringStatus'):
                page['jp25AuthoringStatus'] = 'pending'
        if page['jp34SlotKind'] == 'white':
            page.update(hasHuman=False, textPolicy='none', headline='', copyLabels=[])
    return result


def contract_block(page, contract, text_free=False):
    """No second competing copy inventory: approvedCopy owns all printed text."""
    text_free = text_free or page.get('textPolicy') == 'none'
    lines = [instruction(page)]
    if text_free:
        lines.append('This page is text-free: no lettering, headline, label, badge, price or pseudo-glyph.')
    else:
        lines.append('Realize a clear hierarchy with the approved Japanese headline and factual explanation/labels quoted in the authored prompt. No extra slogans or second copy inventory. Match copy placement to the assigned visual plan, not the same tiny corner text on every page.')
    if contract.get('visualEvidence'):
        lines.append('Assigned visible evidence: ' + str(contract['visualEvidence'])[:500])
    if contract.get('promotionAllowed') and not text_free:
        lines.append('Only a supplied approved offer may appear as a price tag, never a button or click instruction.')
    return '\n'.join(lines)


def authoring_instruction():
    return ('[APPAREL 34 PRODUCTION PROFILE] This suite contains 20 carousel frames (1-20) and 14 detail frames (21-34). '
            'The assigned slot names and jp34SlotInstruction own each frame, ahead of generic carousel pacing. '
            'White slots are text-free and human-free. Material and structure slots use observed details, not default full-body poses. '
            'Styling/lifestyle slots follow their assigned single, paired or sequence layout, not a single-scene default. Color slots show documented variants only. '
            'Trust slots use traceable evidence, or neutral product facts without false endorsements. '
            'A hero needs a strong hook, not necessarily a comparison. Proof/pain/solution frames need headline, visible evidence '
            'and a concise factual explanation. Slot 31 is a three-scene matrix. Do not invent two numeric claims or promotions. '
            'Vary layout, crop, evidence and action across neighbors; changing background alone is insufficient. '
            'Cover every supplied selling point in appropriate evidence slots, not in white, color or information frames. '
            'Repeated copy-labelled slots need distinct crops and evidence. Respect textDesign versus productCopy reference roles.')
