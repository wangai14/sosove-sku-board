"""User-triggered, result-bound visual review. Never submits image generation."""
from copy import deepcopy
from io import BytesIO
import hashlib
import math
import re
import time
from PIL import Image, ImageOps
from . import robot_design_contract as design
from . import robot_quality_review as quality

VERSION = 'robot-render-review-v2'
CATEGORIES = {'text', 'face', 'hands', 'anatomy', 'product', 'sku', 'layout', 'identity', 'other'}


class PendingResult(ValueError):
    pass


def representative_pages(state):
    pages = state.get('blueprint', {}).get('pages', [])
    available = {r.get('page') for r in state.get('renders', {}).values() if r.get('jobId')}
    candidates = [p for p in pages if p['page'] in available]
    selected = []
    def pick(predicate):
        p = next((p for p in candidates if p['page'] not in selected and predicate(p)), None)
        if p:
            selected.append(p['page'])
    pick(lambda p: p.get('hasHuman') is True)
    pick(lambda p: not p.get('hasHuman') and bool(re.search(r'特写|细节|微距|面料|结构|macro|detail', str(p), re.I)))
    pick(lambda p: bool(re.search(r'尺码|洗护|测量|参数|信息|care|size', str(p), re.I)))
    while len(selected) < min(3, len(candidates)):
        pick(lambda _p: True)
    return selected


def owned_result(engine, actor, state, page):
    records = [r for r in state.get('renders', {}).values() if r.get('page') == page['page']
               and r.get('specHash') == page['specHash'] and r.get('promptHash') == page['promptHash']
               and r.get('jobId') and r.get('kind') != 'region-edit']
    if not records:
        raise ValueError('本页尚无当前提示词版本对应的成图，旧图保留；本次不提交生图')
    finished, pending = [], False
    for record in records:
        try:
            result = engine.get_ai_image_job(record['jobId'], actor)
        except ValueError:
            # An expired earlier attempt must not hide a newer readable result.
            # Permission failures disclose no data and do not trigger a render.
            continue
        if result.get('pending'):
            pending = True
            continue
        if result.get('ok') is False or result.get('cancelled'):
            continue
        for material in result.get('materials', []):
            if (material.get('promptAgentSessionId') != state['sessionId']
                    or material.get('promptAgentPage') != page['page']
                    or material.get('promptAgentSpecHash') != page['specHash']
                    or material.get('promptAgentPromptHash') != page['promptHash']):
                raise ValueError('已保存图片的项目、页码或提示词哈希不匹配，请保留原记录核对')
            finished.append((result.get('updatedAt', ''), record, material))
    if not finished:
        if pending:
            raise PendingResult('本页仍在生图，完成后再检查；本次没有重新提交')
        raise ValueError('本页暂无可读取的成功结果；请先同步任务')
    _date, record, material = max(finished, key=lambda item: item[0])
    # The id comes only from an owner-checked, session/spec/hash-checked job.
    data, mime = engine.read_ai_image_output(material['id'])
    return record, material, (material['id']+'.png', data, mime)


def clean_issues(raw):
    if not isinstance(raw, list) or len(raw) > 16:
        raise ValueError('成图检查条目格式异常')
    result = []
    for n, item in enumerate(raw, 1):
        if not isinstance(item, dict):
            raise ValueError('成图检查应包含问题、位置和建议')
        box = item.get('box')
        if (not isinstance(box, list) or len(box) != 4
                or any(type(v) not in (int, float) or not math.isfinite(v) for v in box)
                or min(box) < 0 or max(box) > 1 or box[2] <= 0 or box[3] <= 0
                or box[0] + box[2] > 1.001 or box[1] + box[3] > 1.001):
            raise ValueError('成图检查坐标超出范围，请只检查该页')
        result.append({'number': n, 'category': item.get('category') if item.get('category') in CATEGORIES else 'other',
                       'severity': item.get('severity') if item.get('severity') in {'low', 'medium', 'high'} else 'medium',
                       'box': [round(v, 5) for v in box],
                       **{k: design._text(item.get(k), 1200, '检查'+k, False) for k in ('title', 'observation', 'suggestion')}})
    return result


def inspect(engine, store, actor, state, payload):
    from . import design_robot as core
    numbers = payload.get('pageNumbers') or representative_pages(state)
    if not numbers:
        raise ValueError('请先有本项目成图，再选择至多3页检查')
    if len(numbers) > 3 or len(numbers) != len(set(numbers)) or any(type(n) is not int for n in numbers):
        raise ValueError('每轮检查至多3个不同页码')
    reports = state.setdefault('renderReviews', [])
    baseline = None
    # A single selected human page can still be compared to the earliest
    # readable human result from this same current series. Never compare
    # arbitrary external faces or an old prompt version.
    humans = sorted((p for p in state.get('pages', {}).values() if p.get('hasHuman')
                     and p.get('blueprintVersion') == state.get('blueprintVersion')), key=lambda p: p['page'])
    for human in humans[:3]:
        try:
            _record, _material, baseline = owned_result(engine, actor, state, human)
            break
        except (ValueError, OSError, KeyError):
            continue
    completed = cached = errors = 0
    for number in numbers:
        row = state.get('pages', {}).get(str(number))
        report = {'page': number, 'version': VERSION, 'created': time.time(), 'status': 'error', 'issues': []}
        try:
            if (not row or state.get('blueprint', {}).get('styleStale')
                    or row['blueprintVersion'] != state['blueprintVersion']):
                raise ValueError('本页提示词已过期或尚未完成，请先核对当前方案；旧成图保留')
            record, material, output = owned_result(engine, actor, state, row)
            result_hash = hashlib.sha256(output[1]).hexdigest()
            with Image.open(BytesIO(output[1])) as im:
                if im.width * im.height > 16_000_000 or max(im.size) > 8000:
                    raise ValueError('待检查图片像素过大，请在诊断入口选择适合的图片')
                size = list(ImageOps.exif_transpose(im).size)
            contract=quality.build(state,row)
            source_indexes=[r['originalSourceIndex'] for r in contract['productSources']]
            identity=contract['identitySourceIndex']
            if identity:
                source_indexes.append(identity)
            source_indexes = list(dict.fromkeys(source_indexes))
            originals = [core.reference(store, actor, state['sessionId'], n) for n in source_indexes]
            comparison = baseline if baseline and baseline[0] != output[0] and row.get('hasHuman') else None
            review_key = core.digest({'version': VERSION, 'specHash': row['specHash'], 'resultHash': result_hash,
                                     'qualityContract':core.digest(contract),'expectedSize':state['size'],
                                     'savedContract':core.digest(row.get('designContract',{})),
                                     'sources': [hashlib.sha256(i[1]).hexdigest() for i in originals],
                                     'baselineHash': hashlib.sha256(comparison[1]).hexdigest() if comparison else ''})
            previous = next((r for r in reversed(reports) if r.get('reviewKey') == review_key and r.get('status') == 'reviewed'), None)
            if previous:
                cached += 1
                if row.get('hasHuman') and baseline is None:
                    baseline = output
                continue
            attached = [output, *originals]
            roles = [{'image': 1, 'purpose': 'ONLY target finished output; issue boxes refer to this image'}]
            by_source={r['index']:r for r in state['analysis']['images']}
            roles += [{'image': i + 2, 'role':by_source[n]['role'],
                       'purpose':'identity only; outfit is not garment evidence' if n==identity else 'selected-SKU original garment evidence', 'originalSourceIndex': n}
                      for i, n in enumerate(source_indexes)]
            if comparison:
                attached.append(comparison)
                roles.append({'image': len(attached),'role':'series_identity', 'purpose': 'same-session finished human baseline; compare styling/face consistency only, no real-person identification'})
            result = core.invoke(engine, store, actor, state, 'review_pages', {
                'pageNumbers': [number], 'referenceRoles': roles, 'finishedImageRoles': roles, 'savedPageContract': row.get('designContract', row),
                'productConsistencyContract':contract,
                'exactPrintedCopy': design.printed_copy(row), 'expectedSize': state['size'], 'actualSize': size,
                'instruction': 'Attached image numbers follow finishedImageRoles, not the project original source numbering. Inspect ONLY Image 1 against the saved contract and attached evidence. Check exact target-language copy, '
                    'readability/hierarchy, face/hair/hands plausibility and series styling consistency, garment seams/buttons/shape, '
                    'selected SKU/trim, and layout execution. Quote only legible text; mark uncertainty. Do not identify real people, '
                    'infer garment function, or invent defects to fill a quota. No observed issue means issues:[]. '
                    'Use productConsistencyContract to return each applicable qualityChecks item independently. '
                    'Use only selected-SKU product evidence for garment comparisons; identity/baseline clothes are not product authority. '
                    'No_issue_observed means inspected and nothing definite seen, NOT certified approval. '
                    'Use not_visible for cropped/occluded body parts and needs_evidence for unseen original garment detail; '
                    'do not invent a front view from a back-view-only source, exact seam counts or hidden pockets. '
                    'Compare exactPrintedCopy without treating line wraps as missing copy; transcribe only legible text into observedText. '
                    'Checks cite ATTACHED image numbers and issues cite 1-based issueNumbers. Do not emit scores or human approval. '
                    'Boxes are approximate normalized [x,y,w,h] in Image 1. Suggest ONLY local changes; never generate or edit an image.'},
                {'summary': 'Chinese visible findings and uncertainty, not a certified pass score', 'issues': [{
                    'category': 'text/face/hands/anatomy/product/sku/layout/identity/other', 'severity': 'low/medium/high',
                    'box': ['normalized x,y,width,height in Image 1'], 'title': 'short Chinese issue',
                    'observation': 'visible evidence, not guessed hidden detail', 'suggestion': 'local repair scope; preserve unaffected content'}],**quality.MODEL_SCHEMA},
                True, vision_images=attached)
            issues=clean_issues(result.get('issues'))
            quality_report=quality.assess(result,contract,issues,{r['image']:r.get('role','target') for r in roles})
            report.update(status='reviewed', jobId=record['jobId'], materialId=material['id'], specHash=row['specHash'],
                          promptHash=row['promptHash'], resultHash=result_hash, reviewKey=review_key, actualSize=size,
                          summary=design._text(result.get('summary'), 3500, '检查总结', False), issues=issues,
                          qualityReport=quality_report,evidenceRoles=deepcopy(roles),
                          expectedSize=state['size'],sizeMatchesRequest=state['size']==f'{size[0]}x{size[1]}',
                          note='模型视觉检查建议；坐标、日文和商品差异仍需人工核对。本检查未提交生图或修改原图。')
            completed += 1
            if row.get('hasHuman') and baseline is None:
                baseline = output
        except PendingResult as exc:
            report.update(status='pending', summary=str(exc))
            errors += 1
        except (ValueError, OSError, KeyError) as exc:
            report.update(status='error', summary=str(exc))
            errors += 1
        reports.append(report)
        state['renderReviews'] = reports[-40:]
        core.save(store, actor, state)
    return f'成图检查已保存：本轮{completed}页，复用已有检查{cached}页，待处理{errors}页。未提交生图；在生成结果页查看逐页建议。'
