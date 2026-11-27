"""Additive design interpretation; observations remain the only product authority.

No model calls, migrations, rendering gates or plan edits in this module.
"""
from copy import deepcopy
import hashlib
import json

VERSION = 'robot-analysis-report-v1'
SCHEMA = {
    'briefSummary':'Chinese interpretation of the supplied brief, separate from observed product facts',
    'audienceInsights':['buyer needs and audience hypotheses; label inference, do not invent demographics'],
    'sellingPointInsights':[{'point':'supplied point or visible feature','buyerQuestion':'specific buying doubt',
        'factIndexes':['1-based indexes into saved analysis.facts'],'sourceIndexes':['original product/detail/usage image numbers'],
        'basis':'visible/user/proposal/unverified; visible links a feature, never proves performance',
        'scene':'who/where/physical action','demonstration':'what the camera visibly shows, not a generic feature repeat',
        'copyAngle':'target-language copy direction; no invented numbers, tests or guarantees'}],
    'sceneIdeas':[{'scene':'specific setting','action':'concrete action','featureInFrame':'visible garment evidence',
        'composition':'framing and main/supporting relationship','whyDifferent':'new information vs other proposals'}],
    'referenceLessons':[{'sourceIndexes':['original image numbers'],'borrow':'hierarchy/layout/light worth learning',
        'avoid':'reference garments, identity, logos and unsupported claims not transferred'}],
    'conflicts':[{'input':'brief fragment that conflicts with imagery or lacks evidence',
        'visibleEvidence':'saved observation supporting the concern, or explicitly missing evidence',
        'suggestion':'clarification or bounded design suggestion; do not rewrite product facts','sourceIndexes':['original image numbers']}],
    'promptGuidance':{'mainVisual':'primary visual focus','sceneAction':'selling-point action and garment response',
        'typography':'readable headline/supporting hierarchy','lighting':'source direction and surface interaction',
        'consistency':'product/person/reference boundaries; style unity not identical scenes'},
    'missingInputs':['missing product evidence, size/color/material info or unclear buyer requirements']}
GUIDANCE = ('Design interpretation is advisory, not a new source of product facts. '
            'Keep observed details, user claims, audience hypotheses and unknowns separate. '
            'Link existing fact/image numbers; a photograph does not verify performance or numeric gains. '
            'Explain one buyer question through a concrete action and visible garment response. '
            'Keep only relevant reference lessons. Do not make ON/OFF copy mean one unchanged scene. '
            'Do not infer multiple colorways, elastic construction, tests or promises from a style example. '
            'These suggestions guide future authoring only; saved accepted pages remain authoritative.')


def fingerprint(state):
    a=state.get('analysis') or {}
    data={'brief':state.get('requirements',''),'market':state.get('market'),'language':state.get('language'),
          'analysis':{k:a.get(k) for k in ('summary','facts','unknowns','images','productCategory','skuVariants')},
          'references':[{k:r.get(k) for k in ('index','role','hash')} for r in state.get('references',[])]}
    return hashlib.sha256(json.dumps(data,ensure_ascii=False,sort_keys=True).encode()).hexdigest()


def clean(raw,state):
    warnings=[]
    if not isinstance(raw,dict):raw={};warnings.append('补充解读格式不完整；原始分析与方案保留。')
    images={r['index']:r for r in state.get('analysis',{}).get('images',[]) if isinstance(r,dict) and type(r.get('index')) is int}
    facts=state.get('analysis',{}).get('facts',[])
    def text(value,limit=900):return value.strip()[:limit] if isinstance(value,str) else ''
    def rows(key,limit=12):
        value=raw.get(key,[])
        if isinstance(value,dict):warnings.append(key+'已按单条解读保留。');value=[value]
        if not isinstance(value,list):warnings.append(key+'未返回有效列表。');return []
        return [v for v in value[:limit] if isinstance(v,dict)]
    def strings(key,limit=12):
        value=raw.get(key,[])
        if isinstance(value,str):value=[value]
        return [text(v) for v in value[:limit] if text(v)] if isinstance(value,list) else []
    def sources(value,product=False):
        if not isinstance(value,list):warnings.append('部分来源编号尚未明确。');return []
        return list(dict.fromkeys(n for n in value if type(n) is int and n in images and
            (not product or images[n].get('role') in {'product','detail','usage'})))[:16]
    result={'version':VERSION,'sourceFingerprint':fingerprint(state),'briefSummary':text(raw.get('briefSummary'),1800),
            'audienceInsights':strings('audienceInsights',6),'sellingPointInsights':[],
            'sceneIdeas':[],'referenceLessons':[],'conflicts':[], 'missingInputs':strings('missingInputs')}
    for row in rows('sellingPointInsights'):
        if not text(row.get('point')):continue
        indexes=row.get('factIndexes',[])
        indexes=list(dict.fromkeys(i for i in indexes if type(i) is int and 1<=i<=len(facts))) if isinstance(indexes,list) else []
        refs=sources(row.get('sourceIndexes',[]),True)
        basis=row.get('basis') if isinstance(row.get('basis'),str) and row['basis'] in {'visible','user','proposal','unverified'} else 'unverified'
        if basis=='visible' and (not indexes or not refs):basis='unverified'
        result['sellingPointInsights'].append({**{k:text(row.get(k)) for k in ('point','buyerQuestion','scene','demonstration','copyAngle')},
            'factIndexes':indexes,'sourceIndexes':refs,'basis':basis,'status':'design_proposal'})
    for row in rows('sceneIdeas',8):
        cleaned={k:text(row.get(k)) for k in ('scene','action','featureInFrame','composition','whyDifferent')}
        if any(cleaned.values()):result['sceneIdeas'].append(cleaned)
    for row in rows('referenceLessons',8):
        cleaned={k:text(row.get(k)) for k in ('borrow','avoid')}
        if any(cleaned.values()):result['referenceLessons'].append({**cleaned,'sourceIndexes':sources(row.get('sourceIndexes',[])),'designOnly':True})
    for row in rows('conflicts'):
        cleaned={k:text(row.get(k)) for k in ('input','visibleEvidence','suggestion')}
        if any(cleaned.values()):result['conflicts'].append({**cleaned,'sourceIndexes':sources(row.get('sourceIndexes',[]),True)})
    guidance=raw.get('promptGuidance')
    result['promptGuidance']={k:text(guidance.get(k)) for k in SCHEMA['promptGuidance']} if isinstance(guidance,dict) else {}
    if not any(result[k] for k in ('briefSummary','sellingPointInsights','sceneIdeas','referenceLessons','conflicts','audienceInsights')):
        warnings.append('尚无完整补充解读，可继续读取原图；既有方案保持有效。')
    result['warnings']=list(dict.fromkeys(warnings))[:8]
    return result


def public(state):
    analysis=state.get('analysis') or {}
    candidates=[r for r in (state.get('designAnalysisReport'),analysis.get('designBrief')) if isinstance(r,dict) and r]
    source=fingerprint(state)
    report=next((r for r in candidates if r.get('version')==VERSION and r.get('sourceFingerprint')==source),candidates[0] if candidates else {})
    current=report.get('version')==VERSION and report.get('sourceFingerprint')==source
    populated=any(report.get(k) for k in ('briefSummary','sellingPointInsights','sceneIdeas','referenceLessons','conflicts','audienceInsights'))
    status=('ready' if populated else 'partial') if current else ('stale' if report else 'missing')
    return {'version':VERSION,'status':status,'facts':deepcopy(analysis.get('facts',[])),
            'unknowns':deepcopy(analysis.get('unknowns',[])),
            'interpretation':deepcopy(report) if current else {},
            'boundary':'下方为AI设计解读与建议，不新增商品事实；关联原图不等于性能实测。旧方案和图片保持有效。'}


def context(state):
    report=public(state)
    if report['status'] not in {'ready','partial'}:return {}
    result=report['interpretation']
    return {'boundary':GUIDANCE,**{k:deepcopy(result.get(k)) for k in SCHEMA}}
