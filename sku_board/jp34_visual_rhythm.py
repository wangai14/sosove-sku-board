"""Versioned layout contracts, not product facts or rendered-image quality scores."""
import re

VERSION = 'apparel-visual-rhythm-v1'
DIMENSIONS = ('layout', 'crop', 'evidenceMode', 'actionMode', 'copyLayout')

# Layout grammar only. The director supplies the actual product, mechanism,
# situation and literal Japanese copy from the current product's source facts.
# No invented garment parts, performance figures or fixed model identity here.
_ROWS = (
    ('hero-asymmetric', 'full', 'silhouette', 'purposeful-step', 'headline-rail',
     'Main photograph right 65%; headline zone upper left 30%; one short factual proof line below it.'),
    ('information-board', 'complete-product', 'confirmed-specs', 'none', 'side-modules',
     'Complete product left 55%; two or three aligned confirmed-information modules right 40%.'),
    ('story-diptych', 'medium', 'recognizable-concern', 'choice-hesitation', 'top-and-bottom',
     'Two connected story panels; heading above; one concise concern and product-relevant explanation below. Not two solved outfits.'),
    ('demonstration-panel', 'feature-close', 'visible-interaction', 'simple-demonstration', 'anchor-labels',
     'Observed feature fills left 65%; a smaller wearing-context view right 30%; heading and short labels connect to the actual feature.'),
    ('macro-with-locator', 'detail', 'observed-construction', 'none', 'numbered-callouts',
     'One enlarged observed detail takes 70%; one small whole-product locator and two source-backed explanation labels in remaining space.'),
    ('motion-sequence', 'waist-to-hem', 'wearing-change', 'natural-movement', 'footer-explanation',
     'Two equal photographs of one simple supported wearing action; keep construction and color fixed; title above, concise explanation below.'),
    ('matched-comparison', 'matched', 'controlled-states', 'matched-action', 'paired-labels',
     'Equal left/right panels at the same scale and lighting; identical selected person and documented color. Change only the named comparison variable.'),
    ('locator-detail', 'tight-detail', 'feature-location', 'none', 'leader-labels',
     'Dominant observed structural detail on right 70%; small location view left; short labels physically anchored to visible parts.'),
    ('vertical-detail-strip', 'extreme-detail', 'construction-sequence', 'none', 'side-captions',
     'Two or three vertically stacked crops of one observed construction feature; narrow Japanese caption rail; no unrelated full-body portrait.'),
    ('product-explanation', 'product-part', 'structure-to-use', 'simple-demonstration', 'annotated-modules',
     'One product-part view above 60%; two concise photographic explanation modules below. Keep hidden or unobserved construction absent.'),
    ('environmental-story', 'wide', 'use-context', 'arrival-or-departure', 'negative-space-heading',
     'One wide local environment with a purposeful arrival/departure action; product readable; headline in clean environmental negative space.'),
    ('editorial-pair', 'medium', 'outfit-coordination', 'seated-or-reaching', 'top-and-footer',
     'A larger natural activity photograph and one smaller coordinated outfit view; title above, one useful styling explanation below.'),
    ('full-bleed-action', 'full', 'moving-silhouette', 'walking', 'edge-caption',
     'Full-bleed outdoor action photograph with readable product outline; compact title at edge, no inset or repeated boxed specification rail.'),
    ('outfit-flatlay-pair', 'three-quarter', 'styling-relationship', 'practical-activity', 'column-captions',
     'Worn product occupies left 65%; a small supporting outfit/accessory arrangement right; clear separation so accessories are not sold-product claims.'),
    ('horizontal-triptych', 'medium-detail', 'use-sequence', 'connected-activity', 'panel-captions',
     'Three coordinated moments of one practical activity; alternate medium/detail crops; short panel captions explain the same assigned point.'),
    ('tactile-full-frame', 'broad-detail', 'visible-drape', 'gentle-supported-interaction', 'quiet-margin',
     'Observed surface and natural folds dominate; title in a quiet margin, one factual label. No invented microscopic texture or performance icons.'),
    ('surface-diptych', 'seam-detail', 'observed-finish', 'none', 'paired-detail-labels',
     'Two close photographs of documented surface/finish regions; slim central gutter; separate factual labels, not another full product photograph.'),
    ('catalog', 'complete-front', 'documented-view', 'none', 'none', 'Whole product centered on pure white.'),
    ('catalog', 'complete-other-view', 'documented-view', 'none', 'none', 'Whole product on pure white; only an actually documented alternative angle.'),
    ('catalog', 'complete-variant', 'documented-variant', 'none', 'none', 'Whole product on pure white; only a documented color or angle.'),
    ('detail-opener', 'three-quarter', 'wearing-benefit', 'connected-natural-action', 'large-top-heading',
     'A confident detail-page opening photograph below a clear title band; one concise proof line; different balance and crop from slot 1.'),
    ('evidence-board', 'product-and-details', 'traceable-facts', 'none', 'three-modules',
     'Product view left 50%; up to three traceable evidence/service modules right. With no reviews or certification, use confirmed product facts without fake seals.'),
    ('color-grid', 'complete-lineup', 'documented-colors', 'none', 'color-labels',
     'Equal complete products in a documented-color grid; consistent scale and lighting; actual Japanese color names only.'),
    ('pain-story', 'environmental-medium', 'purchase-doubt', 'recognizable-difficulty', 'question-and-evidence',
     'A recognizable clothing-choice difficulty dominates 70%; a small relevant observed product-detail context, with question heading and one concern label.'),
    ('solution-bridge', 'feature-and-worn', 'feature-solves-context', 'credible-solved-action', 'answer-and-callout',
     'Large credible solved use scene left 65%; observed responsible feature close-up right; answer slot 24 using the same concern and person.'),
    ('mechanism-board', 'feature-close', 'observed-mechanism', 'simple-interaction', 'anchored-explanation',
     'Enlarged observed mechanism upper 65%; two concise linked wearing explanations below; arrows only point to real visible parts.'),
    ('evidence-triptych', 'detail-sequence', 'feature-to-outline', 'none', 'three-captions',
     'Three photographs progressing from documented construction to its visible outline; different evidence from slot 26, each caption short and factual.'),
    ('wearing-demonstration', 'medium', 'use-state', 'supported-natural-action', 'headline-and-locator',
     'A real wearing interaction dominates; one small locator explains the observed responsible detail; neither a flat product duplicate nor a generic standing portrait.'),
    ('detail-grid', 'macro-and-detail', 'independent-details', 'none', 'grid-labels',
     'One large observed detail plus two smaller distinct details in an aligned grid; each label points to the correct visible part.'),
    ('drape-sequence', 'product-surface', 'surface-and-fall', 'gentle-drape', 'horizontal-explanation',
     'One broad surface photograph beside a narrower natural-fold view; factual horizontal title/explanation; no guessed weave, stretch or breathability test.'),
    ('three-scene-matrix', 'mixed-scale', 'context-range', 'three-distinct-activities', 'three-scene-labels',
     'Exactly three distinct scenes in this single image: three readable panels showing source-appropriate Japanese use contexts; shared heading and one caption per panel.'),
    ('immersive-lifestyle', 'environmental-wide', 'daily-use', 'indoor-activity', 'environment-caption',
     'A purposeful indoor activity in a wide setting, product remains visible; clear headline and one compact source-backed context line.'),
    ('lifestyle-diptych', 'medium-and-detail', 'action-detail', 'outdoor-activity', 'paired-context-labels',
     'A medium outdoor activity photograph paired with a meaningful observed product detail; two connected views rather than another full-length standing image.'),
    ('closing-editorial', 'three-quarter', 'decision-summary', 'calm-completed-activity', 'summary-band',
     'One calm closing activity photograph above a concise source-backed summary band; approved promotion only if supplied and enabled, never a button.'),
)


def plan(page):
    from . import jp34_slots
    if not jp34_slots.active(page):
        return {}
    row = _ROWS[int(page['page']) - 1]
    return {'version': VERSION, **dict(zip(DIMENSIONS, row[:5])),
            'zones': row[5], 'sceneCount': 3 if int(page['page']) == 31 else 1}


def normalize(value):
    if not isinstance(value, dict) or value.get('version') != VERSION:
        return {}
    if any(not isinstance(value.get(k), str) or not value[k].strip() or len(value[k]) > 600
           for k in (*DIMENSIONS, 'zones')):
        return {}
    return {'version': VERSION, **{k:value[k].strip() for k in (*DIMENSIONS, 'zones')},
            'sceneCount': 3 if value.get('sceneCount') == 3 else 1}


def prompt_block(page, value=None):
    value = normalize(value) if value else plan(page)
    if not value:
        return ''
    if page.get('textPolicy') == 'none' or value['layout'] == 'catalog':
        return ('[PAGE VISUAL BLUEPRINT] Catalog product view. ' + value['zones'] +
                ' No text, people, hands, icons, inset, badge or price. Do not stretch the product.')
    return ('[PAGE VISUAL BLUEPRINT] Layout=' + value['layout'] + '; crop=' + value['crop'] +
            '; evidence=' + value['evidenceMode'] + '; action=' + value['actionMode'] +
            '; copyLayout=' + value['copyLayout'] + '. ' + value['zones'] +
            ' Realize this arrangement, not a generic standing portrait with tiny corner text. '
            'Use only source-supported product facts and the approved literal Japanese copy; zones are never printed. '
            'A heading + visible evidence + readable explanation form the hierarchy, not extra invented claims. '
            'Keep product construction, selected identity and shared color grade fixed, not identical backgrounds. '
            'Explicit user scene/crop/text-free overrides take precedence. Unsupported demonstrations become an '
            'observed construction/use illustration, not a fabricated test. All printed lettering must already '
            'be included in approvedCopy and quoted in the authored prompt.')


def audit(pages, directions):
    """Compare actual map text and declared grammar; this does not inspect pixels."""
    rows, seen, duplicates, weak = [], {}, [], []
    for page in sorted(pages, key=lambda p:p['page']):
        row = (directions or {}).get(str(page['page'])) or {}
        visual = normalize(row.get('visualPlan'))
        if not visual:
            continue
        rows.append((page, visual))
        if visual['layout'] == 'catalog':
            continue
        signature = re.sub(r'[\W_]+', '', str(row.get('composition') or '')).casefold()
        if signature:
            if signature in seen:
                duplicates.append([seen[signature], page['page']])
            else:
                seen[signature] = page['page']
    for (a, x), (b, y) in zip(rows, rows[1:]):
        if b['page'] != a['page'] + 1 or 'catalog' in (x['layout'], y['layout']):
            continue
        if sum(x[k] != y[k] for k in DIMENSIONS) < 2:
            weak.append([a['page'],b['page']])
    return {'version':VERSION, 'status':'needs-revision' if duplicates or weak else 'planned',
            'plannedPages':len(rows), 'duplicateCompositionPairs':duplicates,
            'similarAdjacentPairs':weak, 'requiresImageReview':True}
