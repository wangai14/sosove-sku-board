"""Explicit selling-point sections for JP25; sentence punctuation is not a point boundary."""
import re

MAIN = re.compile(r"^(?:主なポイント|主な特徴|メインポイント|主要ポイント|主な売りポイント|主要卖点|核心卖点|主卖点|Main selling points|Key features)\s*[：:]?$", re.I)
POINT_PREFIX = r"(?:売りポイント|販売ポイント|セールスポイント|卖点|Selling point)"
NUMBER = r"(?:[①-⑳]\s*|\d+[.．、)）：:]\s*|\d+\s+)"
NUMBERED_MAIN = re.compile(r"^" + POINT_PREFIX + r"\s*" + NUMBER + r"(.+)$", re.I)
DETAIL = re.compile(r"^(?:サブポイント|その他のポイント|ディテール|補足ポイント|次要卖点|细节卖点|Secondary selling points)\s*[：:]?$", re.I)
STOP = re.compile(r"^(?:图片要求|图像要求|严格注意|严格要求|全局要求|设计要求|视觉要求|输出要求|配色|模特要求|"
                  r"产品名称|商品名|画像(?:の)?(?:要件|条件|仕様)|デザイン(?:の)?(?:要件|条件)|モデル(?:の)?条件|"
                  r"注意事項|サイズ表|权威背书|認証|保証|レビュー|お客様の声|不出现价格|不能出现动画|Global requirements|Image requirements|Product name)", re.I)
ITEM = re.compile(r"^\s*(?:\d+[.．、)）]\s*|[·・•●\-*]\s*)(.+)$")
INLINE_NUMBERED = re.compile(r"(?<![【主次心])" + POINT_PREFIX + r"\s*(?:[①-⑳]|\d+[.．、)）：:]|\d+\s)", re.I)


def normalized_lines(source):
    """Recover explicit section boundaries after frontend whitespace compaction."""
    value = str(source or '').replace('\r', '\n')
    if INLINE_NUMBERED.search(value):
        value = INLINE_NUMBERED.sub(lambda match: '\n' + match.group(0), value)
        value = re.sub(r'(?=[（(]ターゲットの悩み|キャッチコピー|商品特長|LPビジュアル提案)', '\n', value)
        value = re.sub(r'(?=不出现价格|不能出现动画|图片要求|图像要求|全局要求|严格注意|严格要求|画像(?:の)?(?:要件|条件|仕様))', '\n', value)
        value = re.sub(r'(?=Global requirements\s*:|Image requirements\s*:)', '\n', value, flags=re.I)
    return value.splitlines()


def structured_points(source):
    """Return a recognized section's complete records, otherwise defer to the legacy parser."""
    lines = normalized_lines(source)
    if not any(MAIN.fullmatch(line.strip()) or DETAIL.fullmatch(line.strip()) or NUMBERED_MAIN.fullmatch(line.strip()) for line in lines):
        return complete_marketing_blocks(source)
    result, kind, current = [], "", None

    def flush():
        nonlocal current
        if current:
            title, body = current
            description = "\n".join(body).strip()
            result.append({"kind": kind, "title": title, "description": description,
                           "sourceVerbatim": title + ("\n" + description if description else ""),
                           "sourceProvided": True, "sourceType": "selling_point"})
        current = None

    for raw in lines:
        line = raw.strip()
        if not line:
            continue
        numbered = NUMBERED_MAIN.fullmatch(line)
        if numbered:
            flush()
            kind = "main"
            current = (numbered.group(1).strip(), [])
            continue
        if MAIN.fullmatch(line) or DETAIL.fullmatch(line):
            flush()
            kind = "main" if MAIN.fullmatch(line) else "detail"
            continue
        if STOP.match(line):
            flush()
            kind = ""
            continue
        if not kind:
            continue
        item = ITEM.match(line)
        if item:
            flush()
            current = (item.group(1).strip(), [])
        elif current:
            current[1].append(line)
    flush()
    return result


def complete_marketing_blocks(source):
    """Recover distinct, explicitly labelled copy/features/visual blocks without numbering."""
    result=[]
    for block in re.split(r'\n\s*\n',str(source or '').replace('\r','')):
        lines=block.strip().splitlines()
        if len(lines)<2:continue
        title=lines[0].strip()
        if not title or len(title)>200 or STOP.match(title):continue
        body=[]
        for line in lines[1:]:
            if STOP.match(line.strip()):break
            body.append(line)
        description='\n'.join(body).strip()
        # A whole brief or a general instruction mentioning these labels is
        # not a source point. Require exactly one complete three-part block.
        if not all(description.count(label)==1 for label in ('キャッチコピー','商品特長','LPビジュアル提案')):continue
        if any(label in title for label in ('キャッチコピー','商品特長','LPビジュアル提案')):continue
        result.append({'kind':'main','title':title,'description':description,
            'sourceVerbatim':title+'\n'+description,'sourceProvided':True,'sourceType':'selling_point'})
    return result if len(result)>=2 else []
