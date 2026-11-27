"""The continuous author's suite map and per-page copy authority."""
from copy import deepcopy
import re

VERSION = 'jp25-suite-direction-v1'
FORMS = {'editorial', 'lifestyle', 'mechanismCloseup', 'comparison',
         'construction', 'materialMacro', 'lineup', 'graphicGuide'}


def visual_form(value, composition=''):
    """Normalize known model vocabulary, not arbitrary invalid enum values.

    The director may use the assigned content purpose as the form. Preserve its
    authored composition: a single-scene pain frame stays single-scene, while
    explicit paired panels remain a comparison. No new creative content here.
    """
    if not isinstance(value, str):
        return None
    token = re.sub(r'[\s_\-]', '', value).casefold()
    canonical = {re.sub(r'[\s_\-]', '', f).casefold():f for f in FORMS}
    if token in canonical:
        return canonical[token]
    if token in {'hero', 'heroimage', 'herovisual'}:
        # A common director name for an editorial opening photograph. Keep its
        # actual composition and copy; the role label alone must not lose a page.
        return 'editorial'
    if token in {'details', 'detail', 'detailgrid', 'detailcollage'}:
        return 'construction'
    if token in {'painsolution', 'painpoint'}:
        paired = re.search(r'before\s*[/&-]?\s*after|left.{0,120}right|upper.{0,140}lower|top.{0,120}bottom|左右|上下|前後|前后',
                           str(composition), re.I | re.S)
        return 'comparison' if paired else 'editorial'
    return None


def prepare(pages, source_headline):
    result = deepcopy(pages)
    anchors = {}
    for page in sorted(result, key=lambda p: p['page']):
        source = page.get('sourcePointIndex', 0)
        if source and page.get('textPolicy') != 'none' and source_headline(page):
            anchors.setdefault(source, page['page'])
    for page in result:
        page['jp25CopyAuthority'] = ('user-exact' if (page.get('userAdjustments') or {}).get('headline') else
            'source-exact' if anchors.get(page.get('sourcePointIndex')) == page['page'] else 'director-derived')
    return result


def normalize(value, numbers, *, allow_partial=False):
    """Validate a suite map. Partial maps are only allowed when topping up.

    The strict default keeps the gate honest: a map that misses a page can never
    make a suite ready. ``allow_partial`` exists so an incomplete reply can be
    merged and completed by a dedicated, smaller follow-up request instead of
    discarding the whole batch.
    """
    if not isinstance(value, list):
        raise ValueError('第一批需要pageDirections整套画面安排数组')
    numbers = set(numbers)
    result = {}
    for item in value:
        if (not isinstance(item, dict) or isinstance(item.get('page'), bool)
                or item.get('page') not in numbers or str(item['page']) in result):
            if allow_partial:
                continue
            raise ValueError('整套画面安排的页码错误或重复')
        form = visual_form(item.get('visualForm'), item.get('composition'))
        if form not in FORMS:
            if allow_partial:
                continue
            raise ValueError(f'第{item["page"]}页visualForm={item.get("visualForm")!r}无效；必须选择 '+', '.join(sorted(FORMS))+ '。closing等叙事职责不能代替画面类型，请按本页实际构图选择')
        if not isinstance(item.get('composition'), str) or not item['composition'].strip() or len(item['composition']) > 900:
            if allow_partial:
                continue
            raise ValueError('整套画面安排需简短具体的composition')
        if not isinstance(item.get('headlineIdea'), str) or len(item['headlineIdea']) > 240:
            if allow_partial:
                continue
            raise ValueError('整套画面安排需headlineIdea，无字页用空串')
        result[str(item['page'])] = {k: item[k].strip() if isinstance(item[k], str) else item[k]
            for k in ('page', 'visualForm', 'composition', 'headlineIdea')}
        result[str(item['page'])]['visualForm'] = form
        from . import jp34_visual_rhythm
        visual_plan = jp34_visual_rhythm.normalize(item.get('visualPlan'))
        if visual_plan:
            result[str(item['page'])]['visualPlan'] = visual_plan
    if {int(n) for n in result} != numbers and not allow_partial:
        raise ValueError('整套画面安排缺页，需覆盖全部输入页码')
    return result


def rejection_details(value, numbers):
    """Explain rejected rows to the next map-only request instead of dropping them silently."""
    wanted = set(numbers)
    if not isinstance(value, list):
        return [{'page':n, 'error':'pageDirections must be an array of map records'} for n in sorted(wanted)]
    issues = []
    returned = set()
    for item in value:
        if not isinstance(item, dict) or isinstance(item.get('page'), bool) or item.get('page') not in wanted:
            continue
        n = item['page']
        returned.add(n)
        try:
            normalize([item],[n])
        except (ValueError, TypeError, AttributeError) as exc:
            issues.append({'page':n, 'error':str(exc)[:600]})
    issues.extend({'page':n,'error':'No map record returned for this requested page'} for n in sorted(wanted-returned))
    return issues


def missing_pages(directions, numbers):
    """Pages still without a usable suite direction, in input order."""
    have = {int(key) for key in (directions or {})}
    return [n for n in numbers if int(n) not in have]


def instruction():
    return (
        'You also own this suite\'s compact art direction map. When a turn asks for the suite map (suiteDirectionOnly), '
        'answer with pageDirections alone — no imagePrompt, no approvedCopy, no pages array — for exactly the requested '
        'page numbers, so the whole map fits in one reply. Keep composition to one or two concrete sentences (under 240 '
        'characters); a long map gets truncated and the whole batch is lost. '
        'Otherwise publish pageDirections for ALL input pages only when the host has not locked a map yet, alongside the requested prompts. '
        'This is your own compact suite art direction, not a separate photographer or reviewer. Later batches execute '
        'this map. Give each page a distinct first visual read and information job. Changing only a location, garment '
        'color or pose is not a new composition. Coordinate crop, dominant evidence, arrangement and lettering rhythm '
        'across adjacent pages and repeated benefits. Do not default every proof to a full-length standing woman plus '
        'a small inset. A material page can be a person-free tactile macro series; a mechanism can fill the frame; '
        'construction can use a source-supported product-only diagram or real detail; a lifestyle page shows an activity; '
        'A construction or mechanism detail must identify the exact evidence and a substantially tighter crop than '
        'an editorial portrait: make that feature occupy the main photograph. A shoulders-to-calves worn portrait '
        'with leader lines is still a near-full-body portrait, not a distinct detail treatment. Specify both crop '
        'boundaries and excluded body/product regions in the map and final prompt; do not show a face, shoes or '
        'whole product merely to fill space in a detail page. Choose a faithful product-only construction view '
        'when a worn detail would hide the evidence. '
        'comparison uses meaningful matched states. Do not force a face or whole body into a frame that does not need it. '
        'Keep product, selected identity, palette and photographic grade coherent while varying the visual form. '
        'Useful source-supported leader lines, mechanism arrows, fabric details and comparison markers are allowed; '
        'do not invent test seals, percentages, certifications or product features to add visual richness. '
        'For repeated benefits, use a distinct page-specific Japanese headline addressing this page\'s job; sourceHeadline '
        'is background copy unless requiredHeadline is nonempty. Avoid a repeated giant header and identical footnote '
        'on every extension. Keep any necessary supplied qualification readable without making it the same layout template. '
        'pageDirections is an array with one object per input page: {"page":1,"visualForm":"editorial|lifestyle|'
        'mechanismCloseup|comparison|construction|materialMacro|lineup|graphicGuide",'
        '"composition":"concise concrete finished-frame arrangement in English",'
        '"headlineIdea":"page-specific natural Japanese, requiredHeadline verbatim when present"}. '
        'For no-text pages headlineIdea is empty. The final imagePrompt must realize your assigned arrangement; '
        'never print map fields or planning labels. Once the map is locked, return pages only and retain its other entries.'
    )
