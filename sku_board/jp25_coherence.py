"""Evidence required to approve one coherent, source-specific finished image."""
from difflib import SequenceMatcher

VERSION = 'jp25-final-request-v2-direct-prompts'
CHECKS = {
    'purpose': 'The task and narrative answer the assigned page question, without mixing another page purpose.',
    'sceneAction': 'The executed scene, action, props, expressions and wardrobe describe one physically coherent finished image.',
    'copyAlignment': 'Every headline/label describes the scene or panel it is assigned to; before/after and styling are distinguished.',
    'targetScope': 'Shared product locks apply only to target-product views; an ordinary baseline can remain different.',
}


def evidence_fields(candidate):
    fields = {
        'purpose': ('companyPromptLayers.taskAnchor', 'companyPromptLayers.visualNarrative'),
        'sceneAction': ('companyPromptLayers.visualNarrative', 'companyPromptLayers.emotionAnchor'),
        'copyAlignment': ('companyPromptLayers.layoutAndCopy', 'companyPromptLayers.visualNarrative'),
        'targetScope': ('companyPromptLayers.hardConstraints', 'companyPromptLayers.visualNarrative'),
    }
    # Keep the original two-field review budget, but always cite the text that
    # will actually run instead of requiring a third redundant quotation.
    return {key: (values[0], 'imagePrompt') for key, values in fields.items()} if candidate.get('imagePrompt') else fields


def validate(value, candidate):
    """Validate the reviewer's evidence, not attempt to parse photographic prose."""
    if not isinstance(value, dict) or set(value) != set(CHECKS):
        raise ValueError('叙事一致性检查缺少 purpose / sceneAction / copyAlignment / targetScope')
    for name, required in evidence_fields(candidate).items():
        record = value[name]
        if not isinstance(record, dict) or record.get('status') not in {'pass', 'conflict'}:
            raise ValueError(f'叙事一致性 {name} 状态无效')
        reason = record.get('reason')
        if not isinstance(reason, str) or not reason.strip() or len(reason) > 400:
            raise ValueError(f'叙事一致性 {name} 缺少具体判断')
        if record['status'] == 'conflict':
            raise ValueError(f'叙事一致性 {name}: {reason}')
        evidence = record.get('evidence')
        if not isinstance(evidence, list) or not 2 <= len(evidence) <= 4:
            raise ValueError(f'叙事一致性 {name} 须引用两个实际字段')
        seen = set()
        for item in evidence:
            if not isinstance(item, dict):
                raise ValueError(f'叙事一致性 {name} 引用无效')
            field, quote = item.get('field'), item.get('quote')
            actual = candidate
            for part in str(field).split('.'):
                actual = actual.get(part) if isinstance(actual, dict) else None
            if (field not in required or not isinstance(actual, str)
                    or not isinstance(quote, str) or not 8 <= len(quote.strip()) <= 600 or quote not in actual):
                hint = ''
                if field in required and isinstance(actual, str) and isinstance(quote, str):
                    match = SequenceMatcher(None, quote, actual, autojunk=False).find_longest_match()
                    if match.size >= 8:
                        hint = '；该字段可逐字引用的原文片段：' + actual[match.b:match.b + min(match.size, 120)]
                raise ValueError(f'叙事一致性 {name} 引用须来自指定实际字段：{", ".join(required)}{hint}')
            seen.add(field)
        if seen != set(required):
            raise ValueError(f'叙事一致性 {name} 没有同时核对指定字段，缺少：{", ".join(sorted(set(required) - seen))}')


def instruction():
    return (
        '[ONE FINISHED IMAGE, FOUR CROSS-CHECKS] Before granting a prompt pass, compare the compiledImagePrompt, '
        'including imagePrompt when present. Cite imagePrompt and the specified seven-layer field in EVERY '
        'coherence check; an accurate internal plan cannot certify a contradictory or incomplete actual prompt. '
        'When repairing a scene, labels or target scope, repair imagePrompt and all affected layers together. '
        'candidate and original source, rather than evaluating isolated sentences. Return coherenceChecks '
        'with all four required checks, status pass|conflict, a concise specific reason, and evidence containing '
        'one exact quote from EACH of the TWO fields listed in coherenceEvidenceFields. '
        'A blanket pass is insufficient. '
        'Keep each evidence quote to the shortest meaningful exact substring (roughly 8-70 characters), '
        'copied as ONE CONTIGUOUS substring. Never join fragments, insert ellipses (… or ...), remove spaces or paraphrase. '
        'and each reason to one short specific sentence. Do not repeat full paragraphs or source text in the checks. '
        'Judge what the actual instructions would show; do not accept a contradictory constraint as evidence of compliance. '
        'A scene in one field cannot be repaired by a disclaimer in another. '
        'First identify the ONE shopper question and what each panel depicts. Compare ALL approvedCopy strings, including '
        'shared footer labels, against those actual states and the current product category. A leftover shared label is '
        'not exempt. A garment noun must identify the current category: a trouser jumpsuit is オールインワン or '
        'ジャンプスーツ, not the dress category ワンピース. '
        'Before/after difficulty-to-solution and office/holiday styling answer different questions; do not mix their labels. '
        'Every person can perform one frozen action in each still panel. Clothing worn, carried or hanging is a different state; '
        'the same jacket cannot be worn and carried in the same panel. Shared target-product locks never force the target '
        'onto an ordinary comparison baseline. Scope a lock to target views explicitly. '
        'The original source, current product and pagePurpose are authoritative. photographyPlan is an earlier creative DRAFT, '
        'not an immutable source: a better source-faithful final composition may change props, framing, jacket state or panel count. '
        'Never force a correct final image to imitate a draft with a missing pain baseline or another page\'s selling point. '
        'Do not block a source-correct final image just because optional draft props, camera or labels differ. '
        'The candidate contains only executed production layers, approved print inventory and optional planning storyboard; '
        'unexecuted legacy fields and old localizedHeadline are deliberately absent and are not extra printed copy. '
        'If the draft storyboard belongs to another benefit, return corrected.storyboard with the same pageType and '
        'five concise Chinese summaries of the final source-correct image. If all checks pass, status may be pass. '
        'Any actual conflict inside the compiled request requires repair or blocked. '
        'For repair, update all affected positive fields, all affected seven layers and approvedCopy/layoutAndCopy together. '
        'Do not keep an old costume, comparison meaning, pose, label or target scope in shotConcept/actionDirection/risks. '
        'Coherence evidence describes the candidate being reviewed, not the proposed correction. '
    )
