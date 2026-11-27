"""Read-only ChatGPT2API image catalogs; never submits generation requests."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import json
import re
import threading
import time

TTL = 300
_lock = threading.RLock()
_cache = {}
_valid = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._:/+\-]{0,79}$')
_image = re.compile(r'^(?:codex-)?(?:gpt|chatgpt)-image(?:[-.]|$)|^dall-e(?:[-.]|$)', re.I)


def clear():
    with _lock:
        _cache.clear()


def recognized(value):
    return isinstance(value, str) and bool(_valid.fullmatch(value) and _image.search(value))


def _key(node):
    return hashlib.sha256(json.dumps([node.get('id'), node.get('baseUrl'), node.get('authKey')]).encode()).hexdigest()


def _read(node, refresh):
    import requests
    key = _key(node)
    with _lock:
        previous = dict(_cache.get(key) or {})
    now = time.time()
    if not refresh and now - previous.get('_attempt', 0) < (TTL if previous.get('status') == 'ok' else 5):
        return previous
    record = {
        'id': str(node.get('id') or ''), 'name': str(node.get('name') or node.get('id') or '')[:80],
        'models': [], 'status': 'error', 'stale': False,
        'checkedAt': datetime.now(timezone.utc).isoformat(), '_attempt': now,
    }
    response = None
    try:
        response = requests.get(
            str(node.get('baseUrl') or '').rstrip('/') + '/models',
            headers={'Authorization': 'Bearer ' + str(node.get('authKey') or '')},
            timeout=(3, 8), allow_redirects=False, stream=True,
        )
        record['httpStatus'] = response.status_code
        if response.status_code != 200:
            raise ValueError('HTTP ' + str(response.status_code))
        chunks, size = [], 0
        started = time.monotonic()
        for chunk in response.iter_content(chunk_size=65536):
            size += len(chunk)
            if size > 2 * 1024 * 1024 or time.monotonic() - started > 10:
                raise ValueError('目录超出大小或耗时限制')
            chunks.append(chunk)
        body = json.loads(b''.join(chunks))
        entries = body.get('data') if isinstance(body, dict) else None
        if not isinstance(entries, list):
            raise ValueError('目录格式应为 data 数组')
        ids = [item.get('id') if isinstance(item, dict) else item for item in entries[:512]]
        record.update(
            models=list(dict.fromkeys(m for m in ids if recognized(m))), status='ok',
            message='目录已读取；列出模型不等于实际出图验证',
            total=len(entries), truncated=len(entries) > 512, _success=now,
        )
    except (requests.RequestException, ValueError, TypeError):
        record.update(
            models=previous.get('models', []), stale=bool(previous.get('models')),
            lastSuccessAt=previous.get('lastSuccessAt') or (previous.get('checkedAt') if previous.get('status') == 'ok' else ''),
            message=('模型目录返回 HTTP ' + str(record['httpStatus'])) if record.get('httpStatus', 200) != 200
            else '模型目录读取失败，请核对连接、鉴权及返回格式；已有选项保留',
        )
    finally:
        if response is not None:
            response.close()
    with _lock:
        if len(_cache) >= 64 and key not in _cache:
            _cache.pop(next(iter(_cache)))
        _cache[key] = record
    return record


def fetch(nodes, refresh=False):
    nodes = list(nodes)[:16]
    if not nodes:
        return {'status': 'disabled', 'models': [], 'nodes': [], 'message': '尚未配置 ChatGPT2API 节点'}
    with ThreadPoolExecutor(max_workers=min(8, len(nodes)), thread_name_prefix='image-models') as executor:
        records = list(executor.map(lambda node: _read(node, refresh), nodes))
    success = sum(r['status'] == 'ok' for r in records)
    models = list(dict.fromkeys(m for r in records for m in r['models']))
    status = 'ok' if success == len(records) else 'partial' if success else 'error'
    message = f'目录读取 {success}/{len(records)} 个节点，识别 {len(models)} 个生图型号。'
    if success < len(records):
        failed = [r for r in records if r['status'] != 'ok']
        message += '部分目录读取失败（' + '、'.join(r['name'] + (f" HTTP {r['httpStatus']}" if r.get('httpStatus') else '') for r in failed[:3]) + '），保留已有选项。'
    return {
        'status': status, 'models': models, 'message': message,
        'nodes': [{k: v for k, v in r.items() if not k.startswith('_')} for r in records],
        'checkedAt': datetime.now(timezone.utc).isoformat(),
    }


def supported_nodes(nodes, model):
    """Require a fresh directory receipt for newly discovered model routing."""
    result = fetch(nodes)
    supported = {n['id'] for n in result['nodes'] if n['status'] == 'ok' and model in n['models']}
    return [n for n in nodes if str(n.get('id')) in supported], result
