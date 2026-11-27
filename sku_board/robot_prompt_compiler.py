"""Single renderer text + explainable text audits; no provider calls or writes.

The complete authoring draft, OCR, recipe and contract stay in project storage.
Only canonical page fields are sent to the renderer, not several competing copies.
"""
from copy import deepcopy
import re
from . import robot_design_contract as design, robot_detail_policy as detail

VERSION = 'robot-prompt-compiler-v6-calm-designed-pages'

# Designed-page vocabulary. Benchmark: Japanese ecommerce detail sets that pair
# photography with typography, callouts, panels and a shared visual system.
_SINGLE_DESIGN = ('One main photograph presented as a designed ecommerce page, not a bare photo. '
    'Add no extra photo panels, insets or comparison frames.')
_PANEL_DESIGN = ('Build a designed infographic page: clean panel gutters and consistent outer margins. '
    'Keep the panel count, inset relationships and distinct actions described in Layout; apply Crop per panel unless an inset has its own bounds.')
_COPY_PLACEMENT = ('Copy placement: Headline as the title block in the Text zone with thin hairline rules; '
    'Subtitle ONLY in a slim footer band across the bottom (about 8% of the height), one centered line between two hairlines, never under the headline; '
    'each Label as a small callout tag with a thin leader line to the garment feature it names; '
    'Modules as compact cards with a thin line icon. Keep generous calm whitespace; the photograph stays dominant.')
_HEX = re.compile(r'#[0-9a-fA-F]{6}\b')


def series_layout_system(style, language):
    """One concrete visual system repeated on every designed page."""
    custom=str(style.get('layoutSystem') or '').strip()
    if custom:return custom
    serif='an elegant Japanese Mincho-style serif' if language in {'Japanese','JP','日文'} else 'an elegant serif suited to '+str(language)
    # A saved colorTone with explicit colors is the single palette authority.
    palette=('use the colorTone colors above for panels, text, rules, tags and icons' if _HEX.search(str(style.get('colorTone') or ''))
        else 'warm off-white / greige panels (about #F5F0EB) or the photo\'s own soft light; charcoal text (about #3E3A36); '
             'one muted accent drawn from the garment for rules, tags and icons')
    return (f'Every designed page shares one system: {palette}. '
        f'Headline in {serif}, generous letter spacing, framed by thin hairline rules; subtitle, modules and labels in a light clean sans-serif. '
        'Callout tags are small rounded rectangles with thin leader lines. Same outer margins (about 5% of width) and the same title treatment on every page.')


def validate_copy(row, prompt):
    """Guard the actual renderer text, not an unused second AI transcript."""
    if not isinstance(prompt,str):
        raise ValueError('实际提交提示词格式异常，文案尚未完整编译')
    if row.get('kind')=='white':
        if design.printed_copy(row) or '[EXACT COPY]' in prompt:
            raise ValueError('实际提交提示词的白底页应无文案')
        return
    if not row.get('headline') or '[EXACT COPY]' not in prompt:
        raise ValueError('实际提交提示词缺少已确认文案区或主标题')
    copy=prompt.split('[EXACT COPY]',1)[1]
    expected=[('headline','Headline: '+row['headline'])]
    if row.get('subtitle'):expected.append(('subtitle','Subtitle: '+row['subtitle']))
    expected.extend(('sellingModules','Module: '+m['title']+' — '+m['description']) for m in row.get('sellingModules',[]))
    expected.extend(('labels','Label: '+label) for label in row.get('labels',[]))
    if any(value not in copy for _,value in expected):
        missing=sorted({field for field,value in expected if value not in copy})
        raise ValueError('实际提交提示词缺少已确认文案字段：'+','.join(missing))

_YEAR = re.compile(r'\b(?:19|20)\d{2}\s*(?:COLLECTION|NEW\s+ARRIVAL|NEW\s+COLLECTION|新作|新款)',re.I)
_PHOTO = re.compile(r'実物撮影|実写撮影|実物写真|真人实拍|实拍图')
_PERCENT = re.compile(r'(\d+(?:\.\d+)?)\s*[%％]')
_TOPICS = {'colors':r'四色|四种颜色|配色陈列|选色|色款|色展示|色概览|カラー|color',
           'material':r'面料|材质|肌理|斜纹|素材|ツイル|fabric',
           'size':r'尺码|测量|规格测量|サイズ|measurement',
           'care':r'洗护|洗濯|care', 'styling':r'穿搭|搭配|着回|styling',
           'waist':r'腰头|腰部|ウエスト|waist', 'sitting':r'坐姿|久坐|seated',
           'footwear':r'鞋履|裤脚|足元|footwear'}


def human_scope(row):
    if row.get('kind')=='white' or not row.get('hasHuman'):return 'none'
    crop=str((row.get('composition') or {}).get('crop') or row.get('shot',''))
    scene=str(row.get('scene',''))
    action=str((row.get('visualMechanism') or {}).get('physicalAction',''))
    if re.search(r'无人(?:物)?|无任何人体|no (?:people|humans)',crop,re.I):return 'none'
    if re.search(r'(?:全身|人像|portrait).{0,12}(?:定位|缩略|小图|视窗|inset)',crop,re.I):return 'person'
    hand_text=re.sub(r'无手部|不露手|no hands?', '', crop+' '+scene+' '+action, flags=re.I)
    hands=bool(re.search(r'手部|指尖|手指|单手|双手|hands?\b|fingers?\b',hand_text,re.I))
    if re.search(r'仅手|手部特写|hands?[- ]only',crop,re.I):return 'hands'
    face_cropped=bool(re.search(r'不露脸|不露面|(?:画面)?无(?:面部|人脸|脸部)|(?:舍去|裁去|裁掉|排除|不含|不包含|不出现)(?:人脸|脸部|头部|头脸)|no face|face out of frame|below (?:the )?(?:neck|chest)|(?:下胸围|胸下|胸[口部]).{0,8}至|腰(?:节|腹|部).{0,12}至(?:大腿|膝|鞋|小腿)',crop,re.I))
    flatlay=bool(re.search(r'平铺|平展|静物|flat[- ]?lay|still life',scene,re.I))
    worn=bool(re.search(r'模特|人物|人像|穿着照片|穿着画面|woman|model\b|portrait',scene,re.I))
    if flatlay and not worn:return 'hands' if hands else 'none'
    if face_cropped:return 'hands' if hands else 'garment'
    return 'person'


def _text_flow(text):
    for direction, words in [('horizontal', '横向|横排|水平|horizontal'), ('vertical', '纵向|竖向|竖排|vertical')]:
        if re.search(r'(?:'+words+r')[^，。；;]{0,8}(?:标题|文案|文字|title|text)|(?:标题|文案|文字|title|text)[^，。；;]{0,8}(?:'+words+r')',text,re.I):
            return direction
    return ''


def _layout_for_composition(row):
    """Reconcile only a recognized text-flow conflict; preserve all panel content."""
    layout=str(row.get('layout') or '')
    flow=_text_flow(str((row.get('composition') or {}).get('textZone','')))
    if flow and _text_flow(layout) and flow!=_text_flow(layout):
        old='纵向|竖向|竖排|vertical' if flow=='horizontal' else '横向|横排|水平|horizontal'
        new='横向' if flow=='horizontal' else '纵向'
        # Only replace directions adjacent to copy, not a vertical photo strip.
        layout=re.sub(r'(?P<prefix>(?:标题|文案|文字|title|text)[^，。；;]{0,8}?)(?:'+old+r')',lambda m:m['prefix']+new,layout,flags=re.I)
        layout=re.sub(r'(?:'+old+r')(?=[^，。；;]{0,8}(?:标题|文案|文字|title|text))',new,layout,flags=re.I)
    return layout


def _authority(state,refs):
    images={r['index']:r for r in state.get('analysis',{}).get('images',[])}
    if [r['index'] for r in refs]!=list(range(1,len(refs)+1)):raise ValueError('编译参考图编号应与实际上传顺序一致')
    for ref in refs:
        source=images.get(ref['sourceIndex'])
        if not source or source['role']!=ref['role']:raise ValueError('编译参考图用途与保存分析不一致')
    return images


def compile_prompt(state,row,refs):
    _authority(state,refs)
    scope=human_scope(row)
    # Remap ORIGINAL citations once. Historical renderer/recipe text is already
    # upload-numbered and must never be fed through the source mapper again.
    original={k:deepcopy(row.get(k)) for k in ('scene','mood','effects','lighting','layout','shot',
        'visualMechanism','composition','mustPreserve','onlyChange','headline','subtitle','labels','sellingModules') if k in row}
    canonical=detail.renderer_contract(original,refs)
    style=(row.get('designContract') or {}).get('globalStyle') or state.get('blueprint',{}).get('globalStyle',{})
    permissions={
        'product':'Garment silhouette, construction and SKU color only.',
        'detail':'Visible local construction/texture only; no inferred hidden layers or performance.',
        'usage':'The worn target garment and drape only; do not inherit the model, top, accessories, printed logos or pose.',
        'person':'Face/hair identity only; not garment, accessories, pose or background authority.',
        'layout':'Layout and typography only; ignore its garment, model, copy and claims.',
        'styleset':'Lighting and visual language only; ignore its garment, model, logos and copy.',
        'scene':'Environment only; not garment, identity or copy authority.'}
    lines=[f'Create one ecommerce {row.get("section","main")} image, page {row["page"]}, canvas {state.get("size","1500x2000")}.',
        'Chinese design descriptions below are visual directions, never on-image text. Follow this one canonical execution brief.',
        '[REFERENCE AUTHORITY]']
    for ref in refs:lines.append(f'Image {ref["index"]}: {permissions.get(ref["role"],"Reference only; no product facts.")}')
    products=[str(r['index']) for r in refs if r['role'] in design.PRODUCT_ROLES]
    lines.append('Garment authority: Image '+', Image '.join(products)+'. Preserve the exact supplied garment and each confirmed SKU; no invented construction or recoloring. If references show only one side, render unseen sides as the same plain, consistent construction without new details.')
    if row.get('layoutFamily') in {'single_scene','single_detail'}:
        lines.append('Reference backgrounds are not scene authority. Use the saved scene below; do not inherit the product photograph room, wall, props or pose.')
    variants=design.selected_variants(state,row)
    mapping={r['sourceIndex']:r['index'] for r in refs}
    for variant in variants:
        sources=[str(mapping[i]) for i in variant['sourceIndexes'] if i in mapping]
        lines.append(f'SKU {variant["id"]}: {variant["name"]}; trim: {variant.get("trim","")}; authority Image '+', Image '.join(sources)+'.')
    if row.get('kind')=='white':
        lines+=['[WHITE PRODUCT OVERRIDE] Pure white background, complete product only, original proportions. No people, hands, text, labels, diagrams, insets or badges.']
        if canonical.get('mustPreserve'):lines.append('Preserve: '+'; '.join(canonical['mustPreserve']))
        return '\n'.join(lines)
    lines.append('[THIS IMAGE]')
    seen=set()
    def add(label,value):
        if isinstance(value,list):value='; '.join(value)
        if not value or str(value) in seen:return
        seen.add(str(value));lines.append(label+': '+str(value))
    effects=canonical.get('effects')
    if isinstance(effects,str) and re.match(r'\s*(?:none|无)\b',effects,re.I):effects=''
    for label,key,value in [('Scene','scene',None),('Mood','mood',None),('Light and surface interaction','lighting',None),('Selling-point-linked effect','effects',effects)]:
        add(label,canonical.get(key) if value is None else value)
    m=canonical.get('visualMechanism') or {}
    if m:lines.append('[VISUAL MECHANISM]')
    # Buyer question and reading path are planning rationale; the renderer
    # only needs what is physically shown and how the page is structured.
    for label,key in [('Physical action','physicalAction'),('Garment response','materialResponse'),('Light interaction','lightInteraction'),
                      ('Visible demonstration','demonstration'),('Frame structure','frameStructure'),('Page exclusions','avoid')]:add(label,m.get(key))
    lines.append('[COMPOSITION]')
    c=canonical.get('composition') or {}
    for label,key in [('Subject placement','subjectPlacement'),('Subject scale','subjectScale'),('Crop','crop'),('Text zone','textZone')]:add(label,c.get(key))
    add('Layout',_layout_for_composition(canonical))
    add('Camera',canonical.get('shot'))
    direction=row.get('visualDesign') or {}
    if not c.get('textZone'):add('Text zone',direction.get('textPlacement') or row.get('layoutContract',{}).get('copyArea'))
    lines.append('Crop defines visible bounds; Text zone defines copy flow. Full-body shots keep head and shoes in frame; no face on a detail crop. Copy never covers key garment evidence.')
    lines.append('[PAGE DESIGN]')
    single=row.get('layoutFamily') in {'single_scene','single_detail'}
    lines.append(_SINGLE_DESIGN if single else _PANEL_DESIGN)
    lines.append(_COPY_PLACEMENT)
    contract=row.get('layoutContract') or {}
    if not single:
        for label,key in [('Primary area','primaryArea'),('Support area','supportArea'),('Copy area','copyArea'),('Reading order','readingOrder')]:
            add(label,contract.get(key))
    lines.append('[ART DIRECTION]')
    for key in ('aesthetic','colorTone','mood'):
        if style.get(key):lines.append(key+': '+str(style[key]))
    lines.append('Series layout system: '+series_layout_system(style,state.get('language','Japanese')))
    lines.append('Palette styles text, panels and graphics; never recolor the garment.')
    if scope=='person' and style.get('person'):lines.append('Series model direction: '+detail.remap_prompt(style['person'],mapping))
    identity=next((r['index'] for r in refs if r['role']=='person'),0)
    if scope=='person':
        lines.append(f'Identity reference: Image {identity}, face/hair only.' if identity else 'No dedicated identity reference supplied: consistent casting is a design goal, not a guaranteed identity match.')
    lines.append('[EXACT COPY]')
    lines.append('Print only the following approved copy. Language: '+state.get('language','Japanese')+'. Japanese kanji, kana and approved numerals are valid; do not add Chinese prose, unlisted English slogans, reference-image captions, clothing logos or button-like CTAs.')
    lines.append('Headline: '+row.get('headline',''))
    if row.get('subtitle'):lines.append('Subtitle: '+row['subtitle'])
    for module in row.get('sellingModules',[]):lines.append('Module: '+module['title']+' — '+module['description']+' (graphic icon only: '+module.get('icon','')+')')
    for label in row.get('labels',[]):lines.append('Label: '+label)
    if c.get('headlineLines'):lines.append('Exact headline line breaks:\n'+'\n'.join(c['headlineLines']))
    if scope=='person':
        lines.append('[HUMAN REALISM] Editorial photograph, not CGI: natural skin texture without waxy smoothing, natural eyes, individual hair strands, relaxed pose, plausible hands with five distinct fingers. Real fabric weight, drape and contact shadows.')
    elif scope=='hands':
        lines.append('[HANDS REALISM] Natural hand skin and nails, five distinct fingers, plausible grip; fabric folds follow the action. Keep the local crop; do not add a face or full body.')
    elif scope=='garment':
        lines.append('[GARMENT ON BODY] Face-cropped worn view with plausible proportions, drape and seam tension. No face, head, portrait inset or extra hands.')
    else:lines.append('[NO HUMAN] No people, faces, hands, arms or human insets.')
    lines.append('[PRESERVATION AND CHANGE SCOPE]')
    add('Must preserve',canonical.get('mustPreserve'))
    add('Only change',canonical.get('onlyChange'))
    lines.append('Print no data beyond the approved copy: no invented sizes, fiber composition, tests, prices, ratings or certifications.')
    return '\n'.join(lines)


def _material_scope(state,row):
    copy=' '.join(design.printed_copy(row));numbers=set(_PERCENT.findall(copy))
    selected=set(row.get('variantIds',[]))
    if not numbers or len(selected)<2 or not re.search(r'cotton|lyocell|polyester|綿|リヨセル|棉|莱赛尔|混率|成分',copy,re.I):return []
    variants=state.get('analysis',{}).get('skuVariants',[])
    sources=[r['index'] for r in state.get('analysis',{}).get('images',[]) if r.get('role') in design.PRODUCT_ROLES
             and numbers<=set(_PERCENT.findall(' '.join(r.get('textInventory',[]))))]
    owners=[v for v in variants if v['id'] in selected and set(v['sourceIndexes'])&set(sources)]
    if not owners or {v['id'] for v in owners}==selected:return []
    if re.search(r'のみ確認|のみ対象|限定|仅.*确认|只.*适用',copy):return []
    return owners


def audit_page(state,row):
    findings=[];copy=' '.join(design.printed_copy(row));requirements=state.get('requirements','')
    def add(code,message,severity='review'):findings.append({'code':code,'severity':severity,'message':message})
    if any(m.group() not in requirements for m in _YEAR.finditer(copy)):add('unsupported_year','年份/上新标签没有在本次需求中确认；建议删除或人工核实。')
    if _PHOTO.search(copy):add('synthetic_photo_claim','合成画面含实物/实拍拍摄宣称；建议去掉该文字。')
    owners=_material_scope(state,row)
    if owners:add('material_scope','成分百分比仅在部分SKU资料中可读；请注明适用颜色，避免泛化到全部颜色：'+','.join(v['id'] for v in owners))
    if human_scope(row)=='person' and not any(r['role']=='person' for r in row.get('referenceRoles',[])):add('identity_missing','没有专用人物身份参考；人物一致性目前依靠文字，不保证同脸。','info')
    if re.search(r'シワになりにく|wrinkle.resist',copy,re.I):add('performance_evidence','不易皱属于性能宣称；成分/面料照片本身不是抗皱实测。')
    if _layout_for_composition(row)!=str(row.get('layout') or ''):
        add('layout_text_flow','布局与文字区的横竖排方向不同；精编按明确文字区统一方向，保留分格、动作与镜头。')
    if human_scope(row)!='person' and row.get('hasHuman'):
        add('scoped_realism','精编按实际入镜范围使用'+{'hands':'手部','garment':'局部上身','none':'无人静物'}[human_scope(row)]+'要求，不附加全脸发型指令。','info')
    return findings


def repair_labels(state,row):
    fixed=deepcopy(row);labels=[];changes=[]
    for label in row.get('labels',[]):
        value=label
        if any(m.group() not in state.get('requirements','') for m in _YEAR.finditer(label)):value=''
        value=_PHOTO.sub('',value).strip(' ・·/／-—')
        if value:labels.append(value)
        if value!=label:changes.append({'field':'labels','before':label,'after':value,'reason':'未确认年份或合成图实拍宣称'})
    owners=_material_scope(state,{**fixed,'labels':labels})
    if len(owners)==1 and state.get('language') in {'Japanese','JP','日文'} and len(labels)<8:
        name=re.split(r'[（(]',owners[0]['name'])[0].strip()
        if re.search(r'[ァ-ヺぁ-ゖ]',name):
            note='※混率は'+name+'のみ確認済み';labels.append(note)
            changes.append({'field':'labels','before':'','after':note,'reason':'成分限定为有可读资料的SKU'})
    fixed['labels']=labels
    return fixed,changes


def _topics(text):return {k for k,p in _TOPICS.items() if re.search(p,text,re.I)}


def review(state):
    pages=state.get('pages',{});pages=list(pages.values()) if isinstance(pages,dict) else pages
    board=state.get('blueprint') or {};outlines=board.get('pages') or list(state.get('storyboardProgress',{}).get('pages',{}).values())
    rows=[]
    for page in sorted(pages,key=lambda p:p['page']):
        try:size=len(compile_prompt(state,page,page.get('referenceRoles',[])))
        except (ValueError,KeyError,TypeError):size=None
        rows.append({'page':page['page'],'title':page.get('title',''),'currentChars':len(page.get('resolvedPrompt','')),
                     'compactChars':size,'compiledVersion':page.get('rendererCompilerVersion','legacy'),
                     'humanScope':human_scope(page),'findings':audit_page(state,page)})
    warnings=[];by={p['page']:p for p in outlines}
    strategy=board.get('globalStyle',{}).get('mainStrategy','')
    for match in re.finditer(r'\bP\s*(\d+)\s*([^;；。\n]+)',strategy,re.I):
        n=int(match[1]);actual=by.get(n)
        if not actual:continue
        expected=_topics(match[2]);actual_topics=_topics(actual.get('title','')+' '+actual.get('goal',''))
        if expected and actual_topics and not expected&actual_topics:
            warnings.append({'code':'strategy_drift','pages':[n],'message':'全局策略与最终页主题不一致：'+match[2].strip()+' → '+actual.get('title','')})
    ordered=sorted(outlines,key=lambda p:p['page'])
    for a,b in zip(ordered,ordered[1:]):
        if 'material' in _topics(a.get('title',''))&_topics(b.get('title','')):
            warnings.append({'code':'adjacent_material','pages':[a['page'],b['page']],'message':'相邻页均为面料主题，请区分纹理、折叠或其他独立买家问题；这是文本提醒，不是成图相似度结论。'})
    return {'version':VERSION,'pages':rows,'warnings':warnings,
            'method':'文本/来源范围审校与确定性编译预览；不调用AI、不改写历史页、不代表成图质量验收。'}
