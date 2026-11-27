"""Compact creative strategy; hypotheses and design choices are not product facts."""
VERSION = 'jp25-strategy-v1'
_TEXT = {
    'audience': ('profile', 'motivation'),
    'globalStyle': ('aesthetic', 'colorMood', 'emotionalTone', 'casting', 'outfit', 'lighting',
                    'typography', 'informationDensity'),
    'mainStrategy': ('objective',),
    'detailStrategy': ('objective',),
}
_LISTS = {'audience': ('concerns',), 'globalStyle': (),
          'mainStrategy': ('sequence', 'proofMethods'), 'detailStrategy': ('sequence', 'proofMethods')}


def _text(value, limit=300):
    return value.strip()[:limit] if isinstance(value, str) else ''


def normalize(value):
    if not isinstance(value, dict):
        return {}
    result = {}
    for name, fields in _TEXT.items():
        source = value.get(name)
        if not isinstance(source, dict):
            continue
        block = {k:_text(source.get(k)) for k in fields if _text(source.get(k))}
        for key in _LISTS[name]:
            if isinstance(source.get(key), list):
                items = list(dict.fromkeys(_text(v,180) for v in source[key] if _text(v,180)))[:6]
                if items:
                    block[key] = items
        if block:
            result[name] = block
    return {'version':VERSION, **result} if result else {}


def report(value):
    value = normalize(value)
    missing = []
    for name, fields in _TEXT.items():
        block = value.get(name) or {}
        if any(not block.get(k) for k in (*fields, *_LISTS[name])):
            missing.append(name)
    duplicate = bool(value.get('mainStrategy')) and value.get('mainStrategy') == value.get('detailStrategy')
    if duplicate:
        missing = list(dict.fromkeys([*missing,'mainStrategy','detailStrategy']))
    return {'version':VERSION, 'complete':not missing, 'missingBlocks':missing,
            'status':'complete' if not missing else 'partial' if value else 'legacy',
            'isMeasuredResearch':False, 'duplicateSectionStrategies':duplicate}


def schema():
    return {name:{**{k:'short product-specific design guidance, <=300 characters' for k in fields},
                  **{k:['short source-appropriate item, max 6 items'] for k in _LISTS[name]}}
            for name,fields in _TEXT.items()}


def prompt_block(value, section, *, text_free=False):
    value = normalize(value)
    if not value or text_free:
        return ''
    audience = value.get('audience') or {}
    style = value.get('globalStyle') or {}
    chosen = 'detailStrategy' if section == 'detail' else 'mainStrategy'
    route = value.get(chosen) or {}
    lines = ['[SECTION STRATEGY — ' + ('detail' if chosen == 'detailStrategy' else 'main') + '] '
             'Production guidance only, never printed. This is a design proposal, not measured research. '
             'Current user instructions, selected reference identity, documented product facts and approvedCopy take precedence.']
    if audience:
        lines.append('Strategy audience: ' + _text(audience.get('profile'),100) +
                     '; buying motivation: ' + _text(audience.get('motivation'),100) +
                     '; doubts: ' + ' / '.join(_text(v,60) for v in audience.get('concerns',[])[:3]) + '.')
    if style:
        lines.append('Shared visual style: ' + '; '.join(k+'='+_text(style[k],65) for k in _TEXT['globalStyle'] if style.get(k)) + '.')
    if route:
        lines.append('Section objective: ' + _text(route.get('objective'),130) +
                     '; section progression: ' + ' -> '.join(_text(v,55) for v in route.get('sequence',[])[:5]) +
                     '; evidence methods: ' + ' / '.join(_text(v,60) for v in route.get('proofMethods',[])[:3]) + '.')
    lines.append('Realize this page\'s assigned job inside that progression; do not repeat the entire strategy or invent '
                 'test results, customer quotes, credentials, features or numbers to satisfy it.')
    return '\n'.join(lines)
