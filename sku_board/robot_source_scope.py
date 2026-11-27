"""Versioned page-SKU selection and local source aliases for NEW planning.

Pure helpers only. No writes, model calls, source promotion or image submission.
Original source permissions remain checked by the normal plan/prompt cleaners.
"""
from copy import deepcopy

from . import robot_design_contract as design, robot_detail_policy as detail
from . import robot_creative_planning as creative

VERSION='robot-page-source-scope-v1'
SCHEMA={'pages':[{'page':'integer original output page number',
                  'variantIds':['one or more observed SKU IDs; multiple only for an intended color lineup']} ]}
SELECTION_INSTRUCTION=(
    'Choose only the observed SKU scope for EVERY requested output page. Return page and variantIds only; '
    'do not write scenes, garment details or source citations yet. Honor the human product/variant scope. '
    'Repeating one primary SKU is valid; do not force color rotation or a color lineup. '
    'Multiple SKU IDs are appropriate only when this page deliberately compares confirmed colorways. '
    'Never choose an unconfirmed/unknown SKU or add an unassigned source. This selection is saved before '
    'detailed writing; page counts do not assign layouts, scenes, poses or camera crops.')


def observed(state):
    return [v for v in state.get('analysis',{}).get('skuVariants',[]) if v.get('status')=='observed']


def select(state, raw=None):
    variants=observed(state)
    if not variants:raise ValueError('逐页商品来源尚待确认，请先确认SKU与商品原图对应关系')
    count=int(state['totalCount'])
    if raw is None:
        return {str(n):[variants[0]['id']] for n in range(1,count+1)} if len(variants)==1 else None
    rows=raw.get('pages') if isinstance(raw,dict) else None
    if not isinstance(rows,list) or len(rows)!=count:raise ValueError('逐页SKU选择尚未齐全，已有商品分析保留')
    known={v['id'] for v in variants};result={}
    for row in rows:
        n=row.get('page') if isinstance(row,dict) else None
        ids=row.get('variantIds') if isinstance(row,dict) else None
        if type(n)is not int or not 1<=n<=count or str(n) in result:
            raise ValueError('逐页SKU选择包含重复或未请求的页码')
        if not isinstance(ids,list) or not ids or any(not isinstance(v,str) or v not in known for v in ids) or len(set(ids))!=len(ids):
            raise ValueError('逐页SKU选择只接受已观察并确认的配色编号')
        # This reuses existing role/confirmed-variant validation, not a second map.
        design.garment_sources(state,{'variantIds':ids})
        result[str(n)]=sorted(ids)
    return result


def batch(progress, numbers):
    chosen=progress['sourceSelections'][str(numbers[0])]
    return [n for n in numbers if progress['sourceSelections'][str(n)]==chosen]


def writing_context(state, progress, numbers, context):
    """Return a SKU-filtered LOCAL-number context and private local->original map."""
    ids=progress['sourceSelections'][str(numbers[0])]
    if any(progress['sourceSelections'][str(n)]!=ids for n in numbers):
        raise ValueError('本批页面的SKU范围不同，请分别策划')
    products=design.garment_sources(state,{'variantIds':ids})
    images=state['analysis']['images']
    product_indexes=sorted(r['index'] for r in images if r['index'] in products and r['role'] in detail.PRODUCT_ROLES)
    if not product_indexes:raise ValueError('选定SKU缺少可用的商品原图')
    identity=design.identity_anchor(state)
    auxiliary=([identity] if identity else [])+[r['index'] for r in images if r['role'] in {'styleset','layout','scene'}]
    indexes=list(dict.fromkeys(product_indexes+auxiliary))
    mapping={i:n for n,i in enumerate(indexes,1)}
    inverse={v:k for k,v in mapping.items()}
    local=deepcopy(state)
    selected=[deepcopy(v) for v in observed(state) if v['id'] in ids]
    for v in selected:v['sourceIndexes']=[mapping[i] for i in v['sourceIndexes']]
    def local_text(value):
        try:return detail.remap_prompt(value,mapping)
        except ValueError:return ''  # A cross-SKU comparison is not local evidence.
    for v in selected:v['trim']=local_text(v.get('trim',''))
    local_images=[]
    for r in images:
        if r['index'] not in mapping:continue
        item=deepcopy(r);item['index']=mapping[r['index']]
        item['purpose']=local_text(str(r.get('purpose','')))
        item['observations']=[v for value in r.get('observations',[]) if (v:=local_text(value))]
        local_images.append(item)
    product_facts=[f"Image {r['index']}: {value}" for r in local_images if r['role'] in detail.PRODUCT_ROLES for value in r.get('observations',[])]
    local['analysis']={'summary':'当前批次只依据已选SKU：'+','.join(v['name'] for v in selected),
        'productCategory':state['analysis'].get('productCategory','other'),
        'facts':product_facts,'unknowns':['未在本批商品观察或可读标签中出现的结构、成分、尺码与洗护方式均待确认。'],
        'categoryDiagnosis':'本批只使用所选SKU可见依据；设计方法与参考图不构成商品事实。',
        'images':local_images,'skuVariants':selected}
    local['references']=[{**deepcopy(r),'index':mapping[r['index']]} for r in state.get('references',[]) if r['index'] in mapping]
    result=deepcopy(context)
    result.update(analysis=local['analysis'],referenceRoles=detail.source_context(local),
        detailDesignPolicy=detail.context(local),priorTurns=[],blueprint={},designBriefInsights={},
        previousInvalidDrafts=[],sourceRepairPlans={},previousValidationErrors={})
    result.update(creative.planning_context(local,state.get('visualRhythmSnapshot',{})))
    result['sourceBindingGuide']={'skuSources':[{'variantId':v['id'],'name':v['name'],
        'allowedLocalImages':v['sourceIndexes']} for v in selected],
        'rule':'Image numbers in this writing context are LOCAL aliases, not global upload indexes. Use only these selected-SKU local images as garment authority. Identity/design references never define clothes.'}
    result['sourceScope']={'version':VERSION,'selectedVariantIds':deepcopy(ids),'numbering':'LOCAL_IMAGE_ALIASES',
        'rule':'Return the saved variantIds unchanged. Backend will restore original upload numbers; never infer global image IDs from earlier pages. Human brief image numbers are global references, not permission to use an absent product source.'}
    # A prior page's other color is useful for rhythm, not garment authority.
    result['completedPageMap']=[{k:deepcopy(p.get(k)) for k in ('page','role','layoutFamily','cropGroup','textSide','moduleCount','iconCount') if k in p}
                                for p in context.get('completedPageMap',[])]
    result['pageIndex']=[{k:deepcopy(p[k]) for k in ('page','section','role') if k in p} for p in context.get('pageIndex',[])]
    result['recentDiagnosis']=[]  # Whole-project diagnoses may concern another SKU.
    for field in ('adoptedGlobalStyle','seriesStyleReference'):
        if isinstance(result.get(field),dict):result[field]={k:local_text(v) if isinstance(v,str) else deepcopy(v) for k,v in result[field].items()}
    # Error text may contain ORIGINAL image numbers. Keep field-level advice,
    # without presenting those numbers as newly available local authorities.
    result['previousValidationErrors']={str(n):detail._SOURCE_GROUP.sub('source reference',progress.get('errors',{}).get(str(n),''))
                                        for n in numbers if str(n) in progress.get('errors',{})}
    if result.get('pinnedDirection'):
        result['pinnedDirection']={k:deepcopy(v) for k,v in result['pinnedDirection'].items() if k in {'globalStyle','narrative','schemaVersion'}}
        # Shared style still has ORIGINAL numbering until decoded on the server.
        result['pinnedDirection']['globalStyle']={k:local_text(v) for k,v in result['pinnedDirection'].get('globalStyle',{}).items()}
    result['instruction']=result.get('instruction','')+' '+result['sourceScope']['rule']+' Do not invent missing front views, construction, measurements or washing/drying instructions from general apparel knowledge.'
    return result,inverse


def decode(raw, mapping, variant_ids, first_header):
    """Restore only the aliases explicitly visible to this writer, not guessed IDs."""
    if not isinstance(raw,dict):raise ValueError('局部素材策划结果格式异常')
    def walk(value,key=''):
        if key in {'headline','headlineLines','subtitle','labels','sellingModules','title'}:
            return deepcopy(value)  # Exact printed text/page title is data.
        if key=='avoid':
            def exclusions(v):
                if isinstance(v,list):return [exclusions(x) for x in v]
                return detail._SOURCE_GROUP.sub('excluded reference',v) if isinstance(v,str) else deepcopy(v)
            return exclusions(value)
        if isinstance(value,dict):return {k:walk(v,k) for k,v in value.items()}
        if isinstance(value,list):return [walk(v) for v in value]
        return detail.remap_prompt(value,mapping) if isinstance(value,str) else value
    result={k:deepcopy(v) for k,v in raw.items() if k=='pages' or first_header}
    if first_header:result={k:walk(v,k) for k,v in result.items() if k!='pages'}|{'pages':raw.get('pages')}
    rows=raw.get('pages')
    if not isinstance(rows,list):raise ValueError('局部素材策划结果缺少页面数组')
    result['pages']=[]
    for row in rows:
        if not isinstance(row,dict):result['pages'].append(row);continue
        supplied=row.get('variantIds')
        # A writer may echo only part of a saved multi-color selection (e.g. just the
        # primary SKU on a lineup page). The saved selection is restored below, so a
        # subset never widens sources; any color outside the selection still fails.
        if supplied and (not isinstance(supplied,list) or any(not isinstance(v,str) for v in supplied)
                         or len(set(supplied))!=len(supplied) or not set(supplied)<=set(variant_ids)):
            raise ValueError('本页SKU与已保存的逐页选择不同，请保留已选配色，不扩大商品来源')
        value=walk(row);value['variantIds']=deepcopy(variant_ids);result['pages'].append(value)
    return result
