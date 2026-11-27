"""Short, source-bound visual choices; no new model response fields or gates."""
import re

CLUE_FIELDS = ('subject', 'style', 'shot', 'setting', 'lighting')


def shared_subjects(analysis):
    """One primary observed person and the existing canonical product, no guesses."""
    profile = analysis.get('_jp25ProductProfile') or {}
    product = {k: profile[k] for k in ('category', 'identity', 'features', 'designChoices') if k in profile}
    if not product:
        product = {'identity': analysis.get('productSummary', '')}
    people = [r for r in analysis.get('referenceBreakdown', [])
              if isinstance(r, dict) and r.get('role') == 'person']
    primary = min(people, key=lambda r: int(r.get('index') or 999)) if people else {}
    bible = (analysis.get('_jp25PhotographyPlan') or {}).get('visualBible') or {}
    return {'product': product, 'person': {
        'referenceIndex': primary.get('index'),
        'observedAppearance': primary.get('personIdentity', ''),
        'policy': 'Keep the selected face and hair when visible. Other reference people cannot replace this identity. Unknown appearance stays unknown; do not widen a detail crop just to show a face.'},
        'casting': bible.get('casting', ''),
        **({'construction': bible['construction']} if bible.get('construction') else {})}


def subject_instruction():
    return (
        '[SHARED SUBJECT IDENTITY] Reuse the same canonical product and selected person across every page. '
        'Write optional visualBible.casting from sharedSubjects.person.observedAppearance only, in concise English: '
        'visible face/hair shape, hair length/color/style and grooming, without copying clothing, pose or background. '
        'If appearance observations are absent, omit casting and follow the selected person original; never invent a haircut. '
        'When authoring imagePrompt and narrative, carry the shared casting consistently whenever face/hair is visible. '
        'Keep the intended close crop on hand/product details. Explicit user identity requirements take priority.'
        '\n[SHARED PRODUCT CONSTRUCTION] Write optional visualBible.construction once as a short English description '
        'of the current product\'s distinctive visible shape and connected parts, using sharedSubjects.product. '
        'Reuse confirmed features and already audited designChoices only; do not make another design decision here. '
        'In textDesign the written target and its neutral design choices control; in productCopy assigned product originals control. '
        'Keep it to two or three useful clauses, without colors, variants, hidden parts, unprovided dimensions, performance, '
        'service claims or lettering. A neutral design choice remains an appearance choice, never a verified feature or claim. '
        'When no distinctive construction is known, omit it. Later pages reuse this exact construction, describing only the '
        'parts visible in their intended crop. Preserve each page\'s documented color/SKU and ordinary comparison baseline; '
        'do not widen a close-up or make the ordinary baseline wear the target product.'
    )


def evidence_kind(page):
    from . import jp25_storyboard
    purpose = jp25_storyboard.purpose(page)['pageType']
    if purpose in {'hero', 'colorLineup', 'painSolution', 'comparison', 'lifestyle', 'closing', 'productOnly', 'productInfo', 'trust'}:
        return purpose
    source = ' '.join(str(page.get(k) or '') for k in ('focusTitle', 'focusDescription', 'sourcePointVerbatim'))
    source += ' ' + str((page.get('sourceIntent') or {}).get('mechanism') or '')
    if not source.strip():
        source = str(page.get('focus') or '')
    # Mechanisms must win before broad waist/fit vocabulary.
    if re.search(r'伸縮|ストレッチ|ゴム|弾力|弹力|松紧|防滑|握柄|持ち手|開閉|取り外|elastic|stretch|grip|detachable|opening|closure', source, re.I):
        return 'mechanism'
    if re.search(r'二の腕|袖口|カバー範囲|coverage|sleeve', source, re.I):
        return 'coverage'
    if re.search(r'面料|素材|縫製|織り|肌理|fabric|weave|stitch|texture', source, re.I):
        return 'material'
    if re.search(r'シルエット|ハイウエスト|脚長|比例|腰|silhouette|proportion', source, re.I):
        return 'proportion'
    return 'proof'


def page_guidance(page):
    kind = evidence_kind(page)
    priority, focus = {
        'productOnly': ('Show the complete verified garment alone on pure white.', 'No human, lettering, badges, inset or invented angle.'),
        'productInfo': ('Organize confirmed product information clearly.', 'Product locator plus factual specifications; unknown values absent.'),
        'trust': ('Use traceable supplied evidence or neutral product facts.', 'No invented ratings, customer quotes, certifications or guarantees.'),
        'hero': ('Introduce the exact product with one inviting visual anchor and readable core message.',
                 'Show the product shape at useful scale; natural gesture and depth, without a proof collage.'),
        'colorLineup': ('Make the documented color choices easy to compare.',
                        'Matched construction, scale and neutral light; readable approved color names.'),
        'mechanism': ('Make the source-named mechanism and its contact points a dominant close-up.',
                      'Keep the operating part and relevant hands sharp together; face/full outfit and decorative props are optional, not a reason to shrink proof into an inset.'),
        'coverage': ('Make the boundary between the named covering part and covered region directly inspectable.',
                     'Choose a relaxed source-compatible angle/action that preserves coverage; surrounding context locates the part, not a competing portrait.'),
        'material': ('Make the named actual surface or construction the visual anchor.',
                     'Use a useful close scale and directional light; keep evidence sharp, with only enough surrounding product to locate it.'),
        'proportion': ('Make the actual silhouette and relevant proportion visible in a coherent view.',
                       'Keep reference-supported shape and natural anatomy; a matched baseline only when this page needs comparison.'),
        'painSolution': ('Make the source-supported difficulty visible before the product changes the outcome.',
                         'Give each state one physically possible frozen action and one gaze target. Source styling suggestions can supply the solution, but must not replace the shopper difficulty with two already-solved outfits. Match storyboard and layout to the final states.'),
        'comparison': ('Make the source-supported difference visible under meaningful matched conditions.',
                       'Specify who wears/holds what on each side; same identity and natural anatomy, no mirrored substitute for a difference.'),
        'lifestyle': ('Make the named everyday activity and product interaction believable.',
                      'Use purposeful contact and gaze in a legible local setting; keep the relevant product visible rather than forcing a mechanism macro.'),
        'closing': ('Resolve the assigned final shopper doubt using documented product evidence.',
                    'One clear product/use outcome with restrained approved copy; no invented trust seals.'),
        'proof': ('Make this page\'s source-supported feature or result the visual anchor.',
                  'Choose the crop and action that reveal it directly; avoid unrelated props and a tiny proof inset beside a generic model.'),
    }[kind]
    return {'evidenceKind': kind, 'priority': priority, 'focus': focus,
            'authority': 'Creative default only; explicit user scene/framing and source/product/reference roles take priority.'}


def instruction():
    return (
        '[FIVE-S VISUAL DECISIONS] Use the existing six photography fields; do not return another schema or print these labels. '
        'TASK: decide the first visual read and the one observable proof. SUBJECT/action: state the relevant contact points, '
        'hand occupancy, one gaze target and foreground/background relationship; each person performs one possible frozen action, '
        'not a sequence of then/after actions or more occupied hands than they have. '
        'STYLE: keep shared casting, palette and type while choosing a page-specific expression. Describe natural even skin '
        'and hair only when visible; do not invent body measurements or obsess over pores. SHOT/camera: name the evidence focus '
        'and the depth range that must stay sharp; optional foreground/background may soften without blurring product proof. '
        'SETTING/scene: retain necessary use cues, omit competing decoration; incidental readable signs require approved copy too. '
        'LIGHTING: say how the actual source and direction reveal the named surface, edge or mechanism, not just a Kelvin number. '
        'REFERENCE CONSTRAINTS: separate visible facts, borrowable craft and excluded content. Reference roles and explicit user '
        'requirements govern transfer; unknown details stay unknown. Integrate only relevant decisions into one finished prompt, '
        'without duplicating every product fact, numeric camera setting or negative rule.'
    )


def reference_instruction():
    return (
        '[OPTIONAL FIVE-S REFERENCE OBSERVATIONS] For actually visible references you may add compact visualClues '
        '(subject/style/shot/setting/lighting), each about 8-15 English words. Omit unknown clues; never invent unseen details. '
        'Describe observable pose/contact, framing/depth, necessary environment and how light reveals surfaces. '
        'These are craft observations, not new product facts or copied claims. Existing role/useAs/exclude fields govern '
        'what may transfer; in textDesign reference garments do not define the target product. '
        'Only for a person-role reference, optionally return personIdentity: a concise English observation of visible '
        'face/hair shape, hair length/color/style and grooming. Exclude clothing, pose, background and unobservable identity claims.'
    )
