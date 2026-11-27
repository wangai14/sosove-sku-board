"""Default JP25 photographic craft applied at planning AND final image execution."""
import json
import re

VERSION = "jp25-company-content-v12-suite-direction"
PLAN_VERSION = "director-v52-suite-direction"
BRIEF_VERSION = "jp25-page-reference-brief-v23-suite-direction"
DEFAULT_BIBLE = {
    "typography": "One Japanese type pairing for the set: restrained Mincho headline and clean Gothic annotations; two weights, disciplined alignment and optical spacing.",
    "layoutSystem": "Photograph-led ecommerce storytelling: a continuous scene or dominant close-up with readable Japanese copy integrated into natural breathing space. Meaningful comparisons may use panels. Shared palette and type do not require repeated solid copy bars or side columns.",
    "materialTreatment": "Reference-true color, fine physical texture, gentle directional key light and retained local shadow. Control highlights separately on cloth, skin, metal and glass.",
}


def scene_first_instruction():
    return (
        "[SCENE-FIRST COMPOSITION] Explicit user layouts and saved edits take priority over these defaults. "
        "For a hero, start with one continuous photograph filling the canvas: the actual product is the visual anchor, "
        "with an inviting human expression or purposeful presence where appropriate. Preserve environmental depth and "
        "translate the requested photographic style into the actual setting and light. When the user requests natural-light "
        "documentary lifestyle imagery, use a believable lived-in location and daylight, not a seamless studio sweep and "
        "softbox recipe. Product-only catalogue and explicitly requested studio frames may use a studio. "
        "Use quiet real surfaces or naturally uncluttered background for the headline. A background HEX is a palette "
        "anchor, not an instruction to cut off a third of the scene as a flat title column. "
        "Place a confidently readable headline near the product; check the imagined mobile thumbnail, not only the "
        "full-size canvas. Use clear contrast and meaningful hierarchy rather than tiny type stranded in empty space. "
        "Do not default to fixed top/bottom bands, pill-label footers or a portrait plus a narrow evidence sidebar. "
        "For a mechanism or construction page, make the relevant part and action the dominant close-up; a distant "
        "person with a small detail inset wastes the evidence. Show everyday use on its own lifestyle page instead "
        "of shrinking the mechanism to include a desk, face and full outfit in every frame. "
        "Comparisons and diagrams remain available when the assigned benefit needs them; choose them for explanatory "
        "value. A measurement guide must mark the stated physical dimension, never confuse part width with movement range. "
        "Describe one coherent finished frame in plain language before coordinates or camera settings. "
        "In the visualBible share casting, palette, typography and photographic grade, not a fixed photograph percentage, "
        "universal title location or ban on text over photographs. Keep the exact product and source facts unchanged."
    )


def planning_instruction(page_count: int = 25):
    count = max(1, int(page_count or 25))
    main_pages = min(10, count)
    detail_line = (
        f"DETAIL {main_pages + 1}-{count}: spend more of the frame on the exact part, material, mechanism, drape, "
        "styling combination or use evidence of that page. "
        if count > main_pages else ""
    )
    return (
        f"[JP25 EDITORIAL CRAFT {VERSION} — default art direction]\n"
        + scene_first_instruction() + "\n"
        "Explicit user requirements and source/product truth take precedence over these creative defaults. "
        "Design a coordinated Japanese ecommerce campaign with concrete customer situations and observable product benefits. "
        "High quality must be expressed as concrete production choices, not quality adjectives. "
        f"MAIN 1-{main_pages}: make the product and the benefit understandable immediately. Mix an establishing hero, proportion/use evidence, "
        "a meaningful construction close-up and alternate reference-supported views; do not make every main page a standing model beside a title. "
        + detail_line +
        "Use a full-body shot only when full-body evidence is needed. A fabric/stitching claim requires a readable tactile close-up, "
        "a proportion claim requires seeing the real garment proportions, and versatility requires the named styling/use change. "
        "State the precise source feature the viewer should be able to point to. Changing the backdrop or adding a slogan is not proof. "
        "Preserve exact full source meaning; a headline is the reading entry point, not a substitute for the source contract. "
        "LIGHT: one physically plausible shaped key, restrained fill or negative fill, controlled highlights, readable contact shadows, "
        "separation between subject and background, and enough depth of field to inspect the featured product. "
        "Keep real weave, seam relief, drape and metal edge highlights without coarse fake texture, crunchy sharpening or plastic skin. "
        "A grey/white palette means real light-toned surfaces with depth, not a white fog overlay or an erased background. "
        "LAYOUT: choose the space needed for the authored scene, evidence and approved copy. "
        "A pain-point headline, bridge and solution may have distinct visual roles when approved copy supports them. "
        "Use matched panels for meaningful before/after or styling changes; use a single scene or close-up when it proves the point better. "
        "Choose one Japanese type system for the entire suite, at most two families and two weights. "
        "Default headline size about 4.5-6.5% of canvas width, short labels about 2-3%, with a coherent 5-7% safe inset and "
        "natural Japanese phrase breaks. These are defaults, not overrides of an explicit user layout or long mandatory copy. "
        "Choose type scale for the actual hierarchy and mobile legibility, without repeating the same poster on every page. "
        "Keep approved Japanese wording and textPolicy; do not invent labels, names, testimonials or decoration to fill space. "
        f"RHYTHM: coordinate tight/medium/wide evidence scale and composition across all {count} pages. Do not merely mirror the same layout. "
        "Keep the shared palette, casting and tonal response; change framing for a reason supplied by the product or source point. "
        "Integrate a detail crop or matched comparison only when that page needs it and references support it; do not add unrelated collages. "
        "Record the selected typography, layoutSystem and materialTreatment in visualBible; express each page's concrete result in its six photography fields."
    )


def evidence_direction(page):
    from . import jp25_visual_brief
    guide = jp25_visual_brief.page_guidance(page)
    if guide['evidenceKind'] in {'mechanism', 'coverage'}:
        return guide['priority'] + ' ' + guide['focus']
    # Prefer the actual claim's title. Supporting paragraphs can mention shoes
    # or accessories without making the page a styling-variation claim.
    source = str(page.get("focusTitle") or "").strip() or " ".join(str(page.get(k) or "") for k in (
        "focusDescription", "sourcePointVerbatim", "objective", "directorSellingPointEvidence"))
    if re.search(r"ステッチ|縫製|織り|织|肌理|面料|素材|fabric|weave|stitch|texture", source, re.I):
        if page.get('jp25ProductFamily', 'apparel') != 'apparel':
            return "Make the named actual material and finish inspectable at useful scale with directional light appropriate to its surface. Preserve real texture, color and reflections; do not add fabric weave to a non-fabric part."
        return "Make the named weave/seam/material directly inspectable at a useful close scale with gentle raking light; a distant outfit photograph alone cannot prove this point. Keep true fiber scale and actual construction."
    if re.search(r"ポケット|ファスナー|ボタン|口袋|拉链|纽扣|结构|机制|機構|pocket|zip|button|mechanism", source, re.I):
        return "Frame the exact named part and enough surrounding product to locate it; resolve its edges, attachment and scale. Show an opening or internal view only when source references support it."
    if re.search(r"単品|合わせ|着回|着まわ|搭配|拆分|versatil|styling", source, re.I):
        return "Show the actual named styling combination or separate-use variation, keeping the current item unchanged; a new background with the same outfit is not the claimed styling evidence."
    if re.search(r"ハイウエスト|フレア|比例|比率|シルエット|腰|脚|裤|丈|silhouette|proportion|fit", source, re.I):
        if page.get('jp25ProductFamily', 'apparel') != 'apparel':
            return "Show actual product proportions and the source-supported use or fit under matched scale and framing. Preserve physical dimensions; do not introduce body-proportion or garment-waist evidence."
        return "Let the viewer inspect the real silhouette, waist/hem relationship and drape in one coherent camera view; keep body proportions natural and do not simulate a benefit by body warping."
    return "Make the current page's complete source point visible through its specific product feature or credible use moment, with a deliberate crop; scene decoration or a generic slogan alone is insufficient."


def execution_instruction(page):
    shared = str(page.get("jp25ArtDirection") or "").strip()
    if not shared:
        shared = json.dumps(DEFAULT_BIBLE, ensure_ascii=False)
    return (
        f"[JP25 EDITORIAL FINISH {VERSION}]\n"
        "Execute the online page's chosen scene, lens, action and source meaning; this finish layer refines craft, not a second camera recipe. "
        "The user's explicit framing, palette, identity and saved edits take priority. "
        + evidence_direction(page) + " "
        "Use controlled highlights, natural contact shadow, dimensional midtones and physically legible material texture. "
        "Keep the featured construction sharp without oversharpening or plastic smoothing. Preserve environmental depth and true product color. "
        "A light palette is not white haze: never wash away the photographed product or background just to make room for text. "
        "Follow the authored layoutAndCopy hierarchy and panel geometry, with exact legible Japanese copy and consistent type. "
        "The shared type/material system supports this page's narrative; it does not replace its layout or emotional contrast. "
        "Honor text-free pages and every explicitly authored layout. Never print planning labels, source IDs or these instructions. "
        "[SHARED EDITORIAL SYSTEM] " + shared
    )
