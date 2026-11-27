"""Shared written garment and per-page source boundaries; no model or UI state."""
from copy import deepcopy
import re
from . import jp25_source, jp25_storyboard


def global_text(brief):
    """Remove complete Japanese selling-point sections, retaining intro and global tail."""
    source = str(brief or '')
    if not jp25_source.structured_points(source):
        return source
    result, in_point = [], False
    for raw in jp25_source.normalized_lines(source):
        line = raw.strip()
        if jp25_source.NUMBERED_MAIN.fullmatch(line) or jp25_source.MAIN.fullmatch(line) or jp25_source.DETAIL.fullmatch(line):
            in_point = True
            continue
        if jp25_source.STOP.match(line):
            in_point = False
        if not in_point:
            result.append(raw)
    return '\n'.join(result).strip()


def written_identity(brief, notes=''):
    """One text-derived construction description, without other benefits' proof/copy."""
    source = str(brief or '')
    globals_ = global_text(source)
    intro = re.split(r'(?:売りポイント|販売ポイント|セールスポイント|主なポイント|主な特徴|【\s*(?:主卖点|核心卖点|卖点)|5\s*大主卖点)', globals_, maxsplit=1)[0]
    identity = intro.strip()[:1100]
    if re.search(r'连体裤|連体パンツ|jumpsuit', source, re.I):
        parts = ['One-piece jumpsuit with joined bodice and wide-leg trousers' if re.search(r'ワイド|阔腿|wide.?leg', source, re.I) else 'One-piece jumpsuit with joined bodice and trousers']
        if re.search(r'白色为主|白色V领|white V-neck jumpsuit', source, re.I) and re.search(r'V领|Vネック|V-neck', source, re.I):
            parts.insert(0, 'White V-neck jumpsuit as the written primary variant')
        if re.search(r'V领|Vネック|V-neck', source, re.I):
            parts.append('V-neckline')
        if re.search(r'ハイウエスト|高腰|high.?waist', source, re.I):
            parts.append('high waist seam')
        if re.search(r'フレンチスリーブ|法式袖|French.?sleeve', source, re.I):
            parts.append('diagonally cut French cap sleeves covering the upper-arm edge; retain these sleeves in every target-product view')
        if re.search(r'ゴム|elastic', source, re.I):
            parts.append('wide elastic waistband, identical construction across all target-product views')
        if re.search(r'透け防止|防透|opaque lining', source, re.I):
            parts.append('integrated opacity lining compatible with the jumpsuit trouser legs; lining terminology never changes the target into a skirt')
        identity += '\n[Shared written construction] ' + '; '.join(parts) + '. Preserve the target category in close-ups and comparisons, too.'
    if notes:
        identity += '\n[User-approved construction adjustments] ' + str(notes).strip()
    return identity.strip()


def design_analysis(pages, analysis, brief=''):
    """Reference-only clothing must not survive as observed target-product DNA."""
    if not any(p.get('jp25ReferenceMode') == 'textDesign' for p in pages):
        return analysis
    result = deepcopy(analysis)
    from . import jp25_product
    profile = analysis.get('_jp25ProductProfile')
    identity = jp25_product.contract(profile) if profile else next((p.get('writtenProductIdentity') for p in pages if p.get('writtenProductIdentity')), '') or written_identity(brief or analysis.get('photographyGlobalRequirements', ''))
    result['productSummary'] = identity or 'Use the written target product; uploads establish person/style only.'
    result['productVisualDNA'] = {'authority': 'written target', 'construction': result['productSummary']}
    result['referenceAnalysis'] = {'useAs': 'person and photographic style only; uploaded clothing is not target-product evidence'}
    result['referenceBreakdown'] = [
        {**r, 'useAs': 'person' if r.get('useAs') == 'person' else 'layout',
         'exclude': 'all uploaded garment structure, color, labels and selling points'}
        for r in result.get('referenceBreakdown', []) if isinstance(r, dict)
    ]
    return result


def page_instruction(page):
    from . import jp34_slots
    if jp34_slots.active(page):
        return jp34_slots.instruction(page)
    job = jp25_storyboard.purpose(page)
    density = (
        'For this HERO use one dominant photograph and the approved headline/short labels only. '
        'No comparison inset, proof collage or explanatory paragraph. The complete source remains meaning guidance; '
        'its detailed visual suggestions belong to the later proof pages. '
        if job['pageType'] == 'hero' else
        'For this color-lineup only show the documented colors, identical product construction, approved title and color names. '
        'No benefit comparison, proportion arrow, body-cover claim, proof inset or explanatory paragraph. '
        if job['pageType'] == 'colorLineup' else ''
    )
    return (
        '[PAGE PURPOSE AND CONTENT BOUNDARY — layout priority] ' + job['job'] + ' ' + density +
        'Only this page\'s complete source point supplies the customer difficulty, benefit, numbers, comparison and visible proof. '
        'The shared product description locks construction and colors; it is not a checklist of additional claims to print or illustrate. '
        'Do not add another page\'s benefits, labels, props or story. '
        'A pain page must show its own recognizable baseline difficulty and a source-supported solution using the same target product. '
        'The baseline may be a different ordinary unbranded same-category product when the source supports that difference; '
        'target construction locks apply to solution/target-product views, not to the ordinary baseline. '
        'Compare the product-specific baseline and outcome under matched camera, scale and operating conditions. '
        + ('For garment-proportion comparisons use the same camera height, focal length, person scale, floor baseline and head-to-foot framing. '
           'Mark the same anatomical waist boundary on both subjects; never compare shoulder-to-floor with waist-to-floor arrows or stretch anatomy to obtain a ratio. '
           if page.get('jp25ProductFamily', 'apparel') == 'apparel' else '') +
        'A supplied visual proportion or apparent-height claim is not permission to invent a measured physical gain. '
        'Hero and color-lineup pages keep their product/choice purpose; detailed evidence belongs to its assigned later page.'
    )
