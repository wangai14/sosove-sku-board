"""Pure, source-bound visual-review contracts. No IO, model calls or approvals."""
from copy import deepcopy

from . import robot_design_contract as design, robot_detail_policy as detail

VERSION='robot-product-quality-v1'
GROUPS=(('product','商品还原'),('human','人物细节'),('copy_layout','文案与排版'))
CHECKS=(
    ('sku','配色与SKU','product','对照所选SKU的实际颜色及拼色；光照差异与换色分开说明。'),
    ('silhouette','整体版型与长度','product','核对实际可见轮廓、衣物长度与比例；无尺码依据时只描述视觉差异。'),
    ('construction','领口、腰头与扣袋结构','product','只核对本商品原图可见的领口、腰头、扣具、口袋及接缝；背面图不证明正面结构。'),
    ('pattern','格纹、印花与位置','product','核对已观察到的纹样、方向和位置；纯色或未展示的部位不凭空补纹样。'),
    ('fabric','面料外观与垂坠','product','仅比较可见肌理、光泽、衣褶与垂坠；图片不证明纤维成分、弹力、耐洗或其他功能。'),
    ('face','人脸、头发与造型','human','检查可见面部与头发自然程度及已指定造型；不识别真实身份，不把小脸或遮挡当缺陷。'),
    ('hands','手部与手指','human','核对可见手指、手腕与接触动作；遮挡或出画标记未看清，不猜测手指数。'),
    ('anatomy','身体比例与姿态','human','检查可见肢体连接、比例、姿势与商品接触是否合理，不推断隐藏身体。'),
    ('text_accuracy','逐字文案','copy_layout','对照expectedCopy核对目标语言、漏字、错字及意外新增文字；只抄录看得清的字，不把解释文字当上图要求。'),
    ('readability','字体与可读性','copy_layout','核对主次层级、字号、对比和拥挤遮挡；无文案的纯白商品页不要求添加文字。'),
    ('layout','构图与展示完整性','copy_layout','对照保存方案核对主体裁切、留白、展示方式及多余元素；不强制所有页面使用同一布局。'),
)
STATUSES={'issue_found','no_issue_observed','not_visible','needs_evidence','not_assessed','not_applicable'}
MODEL_SCHEMA={'qualityChecks':[{'id':'one of '+','.join(r[0] for r in CHECKS),
    'status':'issue_found/no_issue_observed/not_visible/needs_evidence/not_assessed/not_applicable',
    'observation':'Chinese visible evidence or explicit uncertainty; no invented defects',
    'evidenceImages':['attached image numbers actually used, NOT original source IDs'],
    'issueNumbers':['1-based numbers of related entries in issues, or []']}],
    'observedText':['only clearly legible text from Image 1; uncertain text stays uncertain']}


def build(state,row):
    images={r['index']:r for r in state.get('analysis',{}).get('images',[])}
    permitted=design.garment_sources(state,row)
    variants=design.selected_variants(state,row)
    declared=[]
    for r in row.get('referenceRoles',[]):
        if r.get('role') not in design.PRODUCT_ROLES:continue
        i=r.get('sourceIndex',r.get('index'))
        if type(i)is not int or i not in permitted or images.get(i,{}).get('role') not in design.PRODUCT_ROLES:
            raise ValueError('成图检查商品来源与本页SKU或原图用途冲突，请保留当前图片并核对来源')
        declared.append(i)
    pool=list(dict.fromkeys(declared)) or sorted(i for i in permitted if images.get(i,{}).get('role') in design.PRODUCT_ROLES)
    if not pool:raise ValueError('本页缺少已确认商品原图，成图检查需要先核对商品来源')
    cited=detail.cited_indexes(detail.execution_source_text(row)+'\n'+str(row.get('evidence','')))
    chosen=[]
    def add(i):
        if i in pool and i not in chosen and len(chosen)<4:chosen.append(i)
    for v in variants:
        matches=[i for i in pool if i in v['sourceIndexes']]
        if matches:add(next((i for i in matches if i in cited),matches[0]))
    for i in pool:
        if i in cited:add(i)
    for role in ('detail','product','usage'):
        for i in pool:
            if images[i]['role']==role:
                add(i);break
    for i in pool:add(i)
    uncovered=[v['id'] for v in variants if not set(v['sourceIndexes'])&set(chosen)]
    sources=[{'originalSourceIndex':i,'role':images[i]['role'],
        'observations':deepcopy(images[i].get('observations',[])[:8]),
        'readableText':deepcopy(images[i].get('textInventory',[])[:8])} for i in chosen]
    expected=design.printed_copy(row)
    return {'version':VERSION,'selectedVariants':deepcopy(variants),'productSources':sources,
        'omittedProductSources':[i for i in pool if i not in chosen],'unrepresentedVariantIds':uncovered,
        'identitySourceIndex':design.identity_anchor(state) if row.get('hasHuman') else 0,
        'expectedCopy':expected,'checks':[{'id':k,'label':label,'group':group,'criterion':rule,
            'applicable':bool(row.get('hasHuman')) if group=='human' else bool(expected) if k=='readability' else True}
            for k,label,group,rule in CHECKS],
        'boundary':'Original source numbers identify saved uploads, not attached image order. Only productSources define the garment. Identity/style images never prove garment details. Unseen structure and properties stay unverified.'}


def assess(raw,contract,issues,attached_images):
    checks=raw.get('qualityChecks')
    if checks is None:checks=[]  # Historical response: explicitly unassessed.
    if not isinstance(checks,list) or len(checks)>len(CHECKS):raise ValueError('分层成图检查应为有限的检查条目数组')
    known={r['id']:r for r in contract['checks']};seen={};issue_ids={r['number'] for r in issues}
    for r in checks:
        if not isinstance(r,dict) or not isinstance(r.get('id'),str) or r['id'] not in known or r['id'] in seen:
            raise ValueError('分层成图检查存在未知或重复检查项')
        if not isinstance(r.get('status'),str) or r['status'] not in STATUSES:raise ValueError('分层成图检查状态异常')
        evidence=r.get('evidenceImages',[]);links=r.get('issueNumbers',[])
        for values,allowed in ((evidence,attached_images),(links,issue_ids)):
            if not isinstance(values,list) or len(values)>16 or any(type(n)is not int or n not in allowed for n in values):
                raise ValueError('分层检查的图片或问题编号超出本页证据范围')
        status=r['status']
        if not known[r['id']]['applicable']:status='not_applicable'
        elif links:status='issue_found'
        elif status=='not_applicable':status='needs_evidence'
        if status=='no_issue_observed' and not evidence:status='not_assessed'
        if status=='no_issue_observed' and 1 not in evidence:status='not_assessed'
        if (status=='no_issue_observed' and known[r['id']]['group']=='product'
                and isinstance(attached_images,dict)
                and not any(attached_images[i] in design.PRODUCT_ROLES for i in evidence)):
            status='needs_evidence'
        seen[r['id']]={**deepcopy(known[r['id']]),'status':status,
            'observation':design._text(r.get('observation'),1200,'分层检查依据',False),
            'evidenceImages':list(dict.fromkeys(evidence)),'issueNumbers':list(dict.fromkeys(links))}
    output=[seen.get(r['id']) or {**deepcopy(r),'status':'not_assessed' if r['applicable'] else 'not_applicable',
        'observation':'本轮未提供该项检查依据，待人工核对。' if r['applicable'] else '本页方案未要求此项；意外新增元素仍需核对。',
        'evidenceImages':[],'issueNumbers':[]} for r in contract['checks']]
    def status(rows,has_issue=False):
        states={r['status'] for r in rows}
        if has_issue or 'issue_found' in states:return 'needs_attention'
        if states=={'not_applicable'}:return 'not_applicable'
        if 'not_assessed' in states:return 'not_assessed'
        if states&{'not_visible','needs_evidence'}:return 'evidence_pending'
        return 'no_issue_observed'
    categories={'product':{'product','sku'},'human':{'face','hands','identity','anatomy'},'copy_layout':{'text','layout'}}
    groups=[{'id':k,'label':label,'status':status([r for r in output if r['group']==k],
        any(i['category'] in categories[k] for i in issues))} for k,label in GROUPS]
    if contract.get('unrepresentedVariantIds') and groups[0]['status']=='no_issue_observed':
        groups[0]['status']='evidence_pending'
    overall=status(output,bool(issues))
    if contract.get('unrepresentedVariantIds') and overall=='no_issue_observed':overall='evidence_pending'
    observed=raw.get('observedText',[])
    if not isinstance(observed,list) or len(observed)>40 or any(not isinstance(v,str) or len(v)>800 for v in observed):
        raise ValueError('成图文字抄录格式异常，请仅保留可辨认的文字')
    return {'version':VERSION,'overall':overall,'groups':groups,'checks':output,
        'humanVerificationRequired':True,'expectedCopy':deepcopy(contract['expectedCopy']),
        'observedText':deepcopy(observed),'evidence':deepcopy(contract['productSources']),
        'omittedProductSources':deepcopy(contract['omittedProductSources']),
        'unrepresentedVariantIds':deepcopy(contract['unrepresentedVariantIds']),
        'note':'这是模型视觉检查记录，不是实物鉴定、性能测试或人工验收。无明确问题不等于保证正确；文字抄录可能有误。'}
