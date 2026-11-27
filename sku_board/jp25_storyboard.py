"""Page purpose and finished-frame plans, without product facts or model I/O."""
from collections.abc import Mapping
import re


FIELDS = ("conversionGoal", "customerQuestion", "visibleProof", "emotion", "readingOrder")
PURPOSES = {
    "productOnly": ("白底单品", "Present the complete actual garment alone on pure white, with no human, lettering or invented angle."),
    "productInfo": ("基础信息", "Organize confirmed product specifications with a clear product locator; omit unknown fields."),
    "trust": ("真实信任", "Show traceable supplied trust evidence or neutral confirmed product facts, without invented reviews or seals."),
    "hero": ("首屏印象", "Establish desire and the exact product with a dominant worn/product view and one core message; reserve detailed proof for later pages."),
    "colorLineup": ("颜色选择", "Help choose among documented colors with matched complete products, identical construction and readable names."),
    "benefitProof": ("卖点证明", "Make the assigned benefit observable through its product-specific mechanism or result, rather than a slogan beside a model."),
    "painSolution": ("痛点与解决", "Show the source-supported difficulty in an ordinary baseline state, then a credible product solution; distinct actions and emotions, unchanged anatomy."),
    "comparison": ("差异对比", "Compare genuinely different source-supported states under matched framing, scale, person and light; do not use a mirror as the improvement."),
    "lifestyle": ("本土使用", "Show a purposeful local use moment and what the product enables there; changing only the backdrop is insufficient."),
    "craft": ("结构与工艺", "Locate and inspect the named real part, material or construction at useful scale, with a product locator when needed."),
    "closing": ("总结选择", "Resolve the assigned final shopper question using documented benefits; no invented review, guarantee or certification."),
}


def purpose(page):
    """Classify the existing content role, never substitute a new source benefit."""
    from . import jp34_slots
    if jp34_slots.active(page):
        kind = jp34_slots.PURPOSE[page['jp34SlotKind']]
        label, job = PURPOSES[kind]
        return {"pageType":kind, "label":label, "job":job}
    slot = str(page.get("focusSlot") or "")
    role = " ".join(str(page.get(k) or "") for k in ("role", "pageArchetype"))
    if slot in {"variants", "sizeColors"}:
        kind = "colorLineup"
    elif re.search(r"痛点\d|单点用户痛点|pain.point", role, re.I):
        kind = "painSolution"
    elif re.search(r"对比|比較|comparison", role, re.I):
        kind = "comparison"
    elif slot == "hero" or re.search(r"首屏|hero", role, re.I):
        kind = "hero"
    elif re.search(r"素材与品质|面料质感|工艺|craft", role, re.I) or slot == "quality":
        kind = "craft"
    elif re.search(r"本土场景|场景证明|办公室场景|休日场景|lifestyle", role, re.I):
        kind = "lifestyle"
    elif slot in {"closing", "comparisonSummary"} or re.search(r'总结|まとめ|closing', role, re.I):
        kind = "closing"
    else:
        kind = "benefitProof"
    label, job = PURPOSES[kind]
    return {"pageType": kind, "label": label, "job": job}


def normalize(value):
    if not isinstance(value, Mapping):
        raise ValueError("storyboard must be an object")
    kind = value.get("pageType")
    if not isinstance(kind, str) or kind not in PURPOSES:
        raise ValueError("storyboard pageType is invalid")
    result = {"pageType": kind}
    for field in FIELDS:
        raw = value.get(field)
        if not isinstance(raw, str) or not raw.strip() or len(raw) > 640:
            raise ValueError(f"storyboard {field} must be a nonempty string up to 640 characters")
        result[field] = raw.strip()
    return result


def presentation_options(page):
    """Creative choices by conversion job; no product-specific shot recipes."""
    return {
        'productOnly': ['complete source-supported product on pure white, no human and no text'],
        'productInfo': ['confirmed specifications alongside a complete product locator'],
        'trust': ['traceable factual trust modules or neutral product details without fabricated endorsement'],
        'hero': ['dominant editorial photograph with one product gesture', 'product-led environmental introduction'],
        'benefitProof': ['close mechanism demonstration with a useful locator',
                         'source-supported usage outcome', 'matched comparison of source-supported states'],
        'painSolution': ['paired baseline difficulty and product solution', 'meaningful before/after interaction'],
        'comparison': ['matched photographic comparison', 'documented structural comparison with clear labels'],
        'lifestyle': ['purposeful local interaction', 'source-supported styling sequence across distinct situations'],
        'craft': ['inspectable macro with product locator', 'documented construction detail with concise annotations'],
        'colorLineup': ['matched product color lineup', 'same-identity color grid with documented names'],
        'closing': ['source-backed quality detail and resolved shopper doubt', 'calm use outcome with concise closing copy'],
    }[purpose(page)['pageType']]


def presentation_instruction():
    return (
        '[PRESENTATION BEFORE PHOTOGRAPHY] Choose a presentation from each page\'s presentationOptions, or an equally '
        'source-faithful alternative, before specifying camera and lighting. Record it in the existing layout and '
        'evidenceTreatment fields; these are choices, not extra output fields or fixed templates. '
        'Use the full source to decide what must be visible. A switching/choice benefit needs its relevant states '
        'shown on the principal proof page when a single state cannot explain it; a derivative lifestyle page may '
        'show one purposeful use. Repeated sources should divide mechanism inspection and actual-use situations '
        'when both are supported. A new backdrop alone is not new evidence. '
        'Useful locators, width guides, detail enlargements or matched panels belong in the plan when they explain '
        'the current source; do not suppress them merely to keep one photograph. They do not authorize extra claims '
        'or print inventory. Preserve explicit user scenes, layout, copy and reference roles over these options. '
        'Dimension guides follow the named physical dimension of the part, not the hand-motion range or apparent result. '
    )


def instruction():
    from . import jp25_visual_brief
    return (
        "[FINISHED FRAME BEFORE PROMPT] Before expanding any seven-layer prompt, author each page's storyboard: "
        "conversionGoal (what the buyer should believe), customerQuestion (the specific doubt), visibleProof "
        "(what can actually be seen), emotion (gaze/expression or product mood), readingOrder (subject, proof and copy sequence). "
        "Write these five planning summaries in concise Chinese for the panel, around 15-45 characters each. "
        "They are planning notes, never on-image copy. Use pagePurpose.pageType for storyboard.pageType; "
        "if a source point does not support a pain story, show its actual physical evidence instead of inventing a problem. "
        "Page purpose takes precedence over broad narrativeStage pacing. Preserve all assigned source meaning and explicit user requests. "
        "Develop scene/action/layout/evidenceTreatment from this storyboard, then expand the same frame into English visualNarrative "
        "and exact Japanese layoutAndCopy. Do not write one plan and generate another. "
        + jp25_visual_brief.instruction() + ' '
        "Reuse the same confirmed product description across the set. Honor the requested palette and background color; "
        "film-style or golden-hour mood never overrides a requested cool color grade or recolors the product. "
        "DENSITY: hero = one dominant image plus headline/subtitle/category only when approved; "
        "benefit/craft = dominant proof plus useful close-up/guide/comparison; "
        "pain/comparison = recognizable baseline, change and result with clear reading order. "
        "Visual richness comes from lighting, real setting, movement and inspectable evidence, not many tiny text blocks. "
        "Do not impose one panel count, icon grid or photograph percentage on all pages. "
        "Do not copy the same proof, headline and action into neighboring pages; repeating a benefit is allowed only "
        "when the new page answers a different shopper question with different visible evidence. "
        "Freeze product, verified numbers, explicit copy and supplied person; leave credible light/background/pose choices open. "
        "Never invent test results, certifications, measurements or reviews to enrich the design."
    )
