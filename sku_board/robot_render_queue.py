"""Confirmed, owner-scoped image batches over the robot's signed render path.

The browser only previews/confirms. Durable page tokens, not polling or an AI
tool, authorize submissions. An uncertain paid submission is never retried.
"""
from copy import deepcopy
from contextlib import contextmanager
import hashlib
import json
import threading
import time
import uuid

from . import design_robot as robot
from .visual_agents.store import Busy
from .visual_agents.failures import safe_message

KIND = 'robot-render-queue'
VERSION = 'robot-render-queue-v1'
ACTIVE = {'queued', 'running', 'stopping', 'waiting_service'}
INFLIGHT = {'submitting', 'running'}
_RUNS = set()
_LOCK = threading.Lock()


@contextmanager
def _control_lease(store, user, key):
    # Stop waits across a local enqueue, never across upstream image generation.
    deadline = time.monotonic() + 10
    while True:
        lease = store.lease(user, key)
        try:
            lease.__enter__(); break
        except Busy:
            if time.monotonic() >= deadline:
                raise
            time.sleep(.05)
    try:
        yield
    finally:
        lease.__exit__(None, None, None)


def _rows(store, user, sid):
    with store.db() as db:
        rows = db.execute('SELECT value FROM artifacts WHERE owner=? AND kind=? ORDER BY updated DESC', (user, KIND)).fetchall()
    return [q for row in rows if (q := json.loads(row[0])).get('sessionId') == sid]


def public(q):
    result = {k: deepcopy(v) for k, v in q.items() if not k.startswith('_')}
    result['completed'] = sum(p['status'] == 'complete' for p in q['pages'])
    result['failed'] = sum(p['status'] == 'error' for p in q['pages'])
    result['running'] = sum(p['status'] in INFLIGHT for p in q['pages'])
    return result


def list_queues(store, actor, sid):
    robot.load(store, actor, sid)
    return [public(q) for q in _rows(store, robot.owner(actor), sid)[:8]]


def _save(store, q):
    q['updatedAt'] = time.time()
    store.put(q['_owner'], KIND, q['id'], q)


def _load(store, actor, payload):
    robot.load(store, actor, payload.get('sessionId'))
    q = store.get(robot.owner(actor), KIND, str(payload.get('queueId', '')))
    if not q or q['sessionId'] != payload.get('sessionId'):
        raise ValueError('未找到本账号的整套生图队列')
    return q


def _job(engine, actor, jid, record=None):
    result = robot.render_result(engine, actor, record) if record is not None else engine.get_ai_image_job(jid, actor)
    if result.get('outcomeUncertain'):
        return 'needs_attention', safe_message(result.get('error') or '上游提交结果待核实，不自动重发')
    if result.get('pending') or result.get('status') in {'queued', 'running', 'pending'}:
        return 'running', ''
    if result.get('status') in {'success', 'completed'}:
        return 'complete', ''
    if result.get('status') in {'error', 'failed', 'cancelled'} or result.get('ok') is False:
        return 'error', safe_message(result.get('error') or result.get('message') or result.get('status'))
    return 'needs_attention', '任务状态待核实，请同步；不会重复提交'


def _existing(engine, state, actor, page, mode):
    for record in sorted(state.get('renders', {}).values(),key=lambda r:float(r.get('createdAt') or 0),reverse=True):
        if record.get('page') != page['page'] or record.get('specHash') != page['specHash'] or record.get('promptHash') != page['promptHash']:
            continue
        jid = record.get('jobId')
        if not jid and record.get('ticketId'):
            jid = engine.find_design_robot_image_job(record['ticketId'], actor)
        if jid:
            record['jobId'] = jid
            try:
                status, error = _job(engine, actor, jid, record)
            except (ValueError, KeyError):
                return {'jobId': jid, 'status': 'needs_attention', 'error': '历史任务记录已过期或待核实，请检查已有结果；不自动重复付费提交', 'reused': True}
            if status == 'complete' and mode == 'redo':
                break
            if status != 'error':
                return {'jobId': jid, 'status': status, 'error': error, 'reused': True}
        elif record.get('status') != 'cancelled':
            return {'jobId': '', 'status': 'needs_attention', 'error': '上次提交结果待核实，已暂停以避免重复计费', 'reused': True}
    return {'jobId': '', 'status': 'queued', 'reused': False}


def _preview_locked(engine, store, actor, payload):
    state = robot.load(store, actor, payload.get('sessionId'))
    prior_renders = deepcopy(state.get('renders', {}))
    numbers = payload.get('pageNumbers')
    if not isinstance(numbers, list) or not numbers or len(numbers) > 60 or any(type(n) is not int for n in numbers) or len(set(numbers)) != len(numbers):
        raise ValueError('请选择 1–60 个不同的页码')
    mode = payload.get('mode', 'missing')
    if mode not in {'missing', 'redo'} or (mode == 'redo' and len(numbers) != 1):
        raise ValueError('重做仅支持明确选定的单页；整套默认保留已有图片')
    retry_job = robot.text(payload.get('retryUncertainJobId'),100) if payload.get('retryUncertainJobId') else ''
    if retry_job and mode != 'redo':
        raise ValueError('待核实请求只接受逐页明确重做确认')
    model = robot.text(payload.get('model') or engine.chatgpt2api_default_image_model(), 80, True)
    quality = payload.get('quality') or 'high'
    if quality not in {'high', 'medium', 'low', 'auto'}:
        raise ValueError('生图质量设置无效')
    pages = []
    for n in sorted(numbers):
        page = state.get('pages', {}).get(str(n))
        if not page:
            raise ValueError(f'第 {n} 页提示词尚未齐全，请先补齐策划')
        robot.current_page(state, {'page': n, 'specHash': page['specHash']})
        pages.append({'page': n, 'title': page.get('title', ''), 'specHash': page['specHash'],
                      'promptHash': page['promptHash'], 'blueprintVersion': page['blueprintVersion'],
                      **_existing(engine, state, actor, page, mode)})
        row = pages[-1]
        if retry_job:
            if row['status'] != 'needs_attention' or row.get('jobId') != retry_job:
                raise ValueError('待核实的旧任务已变化，请重新同步并确认')
            row.update(status='queued', reused=False, replacesUncertainJobId=retry_job,
                       warning='旧请求是否计费尚未确认；本次是明确的新付费重做，旧记录保留')
    identity = {'sessionId': state['sessionId'], 'mode': mode, 'model': model, 'quality': quality, 'size': state['size'],
                'pages': [{k: p[k] for k in ('page', 'specHash', 'promptHash', 'blueprintVersion')} for p in pages]}
    if retry_job:
        identity['retryUncertainJobId'] = retry_job
    fingerprint = hashlib.sha256(json.dumps(identity, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    if prior_renders != state.get('renders', {}):
        robot.save(store, actor, state)
    return {**identity, 'pages': pages, 'fingerprint': fingerprint, 'submitCount': sum(p['status'] == 'queued' for p in pages),
            'reusedCount': sum(p['reused'] for p in pages), 'completed': sum(p['status'] == 'complete' for p in pages)}


def _preview(engine, store, actor, payload):
    with store.lease(robot.owner(actor), 'design-robot-' + str(payload.get('sessionId'))):
        return _preview_locked(engine, store, actor, payload)


def preview(engine, store, actor, payload):
    return {'ok': True, 'preview': _preview(engine, store, actor, payload)}


def start(engine, store, actor, payload):
    user = robot.owner(actor)
    request_id = robot.text(payload.get('requestId'), 100, True)
    sid = payload.get('sessionId')
    with store.lease(user, 'robot-render-start-' + str(sid)):
        p = _preview(engine, store, actor, payload)
        if p['fingerprint'] != payload.get('fingerprint'):
            raise ValueError('方案或设置已更新，请重新预览后确认')
        for q in _rows(store, user, sid):
            if q['requestId'] == request_id:
                if q['fingerprint'] != p['fingerprint']:
                    raise ValueError('确认编号已用于另一版方案，请重新预览')
                kick(engine, store, actor, q['id'])
                return {'ok': True, 'queue': public(q), 'reused': True}
            if q['status'] in ACTIVE or any(row['status'] in INFLIGHT for row in q['pages']):
                if q['fingerprint'] != p['fingerprint']:
                    raise ValueError('本项目已有队列执行中，请先停止后续提交')
                return {'ok': True, 'queue': public(q), 'reused': True}
        budget = payload.get('maxSubmissions')
        if type(budget) is not int or not 0 <= budget <= 60 or p['submitCount'] > budget:
            raise ValueError('新增提交数量超过本次确认，请重新预览')
        if any(row['status'] == 'needs_attention' for row in p['pages']):
            raise ValueError('已有任务的提交状态待核实，请先同步任务后再确认')
        q = {**p, 'id': uuid.uuid4().hex, 'requestId': request_id, '_owner': user,
             'maxSubmissions': budget, 'submitted': 0, 'createdAt': time.time(), 'status': 'queued', 'error': ''}
        for row in q['pages']:
            row['requestId'] = 'batch-' + q['id'] + '-' + str(row['page'])
        _save(store, q)
    kick(engine, store, actor, q['id'])
    return {'ok': True, 'queue': public(q)}


def status(store, actor, payload):
    return {'ok': True, 'queue': public(_load(store, actor, payload))}


def refresh(engine, store, actor, payload):
    q = _load(store, actor, payload)
    return tick(engine, store, actor, q['id'], allow_submit=False)


def stop(store, actor, payload):
    q = _load(store, actor, payload)
    with _control_lease(store, robot.owner(actor), 'robot-render-queue-' + q['id']):
        q = _load(store, actor, payload)
        if q['status'] in ACTIVE:
            q['status'] = 'stopping' if any(p['status'] in INFLIGHT for p in q['pages']) else 'stopped'
            _save(store, q)
    return {'ok': True, 'queue': public(q)}


def _snapshot_current(store, actor, q, row):
    state = robot.load(store, actor, q['sessionId'])
    page = robot.current_page(state, row)
    if page['promptHash'] != row['promptHash'] or state['size'] != q['size']:
        raise ValueError('本页提示词或尺寸已变化；请重新预览确认，旧图片保留')


def resume(engine, store, actor, payload):
    q = _load(store, actor, payload)
    with store.lease(robot.owner(actor), 'robot-render-start-' + q['sessionId']), store.lease(robot.owner(actor), 'robot-render-queue-' + q['id']):
        q = _load(store, actor, payload)
        if q['status'] not in {'paused', 'stopped'}:
            return {'ok': True, 'queue': public(q)}
        if any(p['status'] == 'needs_attention' for p in q['pages']):
            raise ValueError('提交结果仍待核实，请先同步；不会自动重复付费提交')
        if any(other['id'] != q['id'] and (other['status'] in ACTIVE or any(row['status'] in INFLIGHT for row in other['pages']))
               for other in _rows(store, robot.owner(actor), q['sessionId'])):
            raise ValueError('本项目另有队列执行中，请先停止并等待在途任务完成，再恢复旧队列')
        for row in q['pages']:
            if row['status'] == 'queued':
                _snapshot_current(store, actor, q, row)
        q.update(status='queued', error=''); _save(store, q)
    kick(engine, store, actor, q['id'])
    return {'ok': True, 'queue': public(q)}


def _shared(error):
    s = error.lower()
    return any(t in s for t in ('image_nodes_unavailable', 'no_available_account', 'no live nodes', 'http 401', 'http 402',
                               'http 403', 'http 429', 'unknown provider', 'quota', 'insufficient', '余额', '额度'))


def _reconcile(engine, store, actor, q, row):
    record = robot.load(store, actor, q['sessionId']).get('renders', {}).get(row['requestId'], {})
    jid = row.get('jobId') or record.get('jobId')
    if not jid and record.get('ticketId'):
        jid = engine.find_design_robot_image_job(record['ticketId'], actor)
    if jid:
        row['jobId'] = jid
        with store.lease(robot.owner(actor), 'design-robot-' + q['sessionId']):
            state = robot.load(store, actor, q['sessionId'])
            saved = state.get('renders', {}).get(row['requestId'])
            if saved is not None:
                saved['jobId'] = jid
            row['status'], row['error'] = _job(engine, actor, jid, saved)
            if saved is not None and saved.get('status') == 'success':
                robot.save(store, actor, state)
    elif record:
        row.update(status='needs_attention', error='生图提交结果待核实；已保留提交编号，不重复计费')
    elif row['status'] == 'submitting':
        # The core persists its ticket BEFORE calling the image backend.
        row['status'] = 'queued'
    if row['status'] == 'needs_attention' or (row['status'] == 'error' and _shared(row.get('error', ''))):
        q.update(status='paused', error=row.get('error', '任务状态待核实'))


def tick(engine, store, actor, queue_id, *, allow_submit=True):
    user = robot.owner(actor)
    with store.lease(user, 'robot-render-queue-' + queue_id):
        q = store.get(user, KIND, queue_id)
        if not q:
            raise ValueError('未找到队列')
        try:
            actor = engine.design_robot_queue_actor(user)
            if robot.owner(actor) != user:
                raise ValueError('队列账号校验异常')
            for row in q['pages']:
                if row['status'] in INFLIGHT | {'needs_attention'}:
                    _reconcile(engine, store, actor, q, row)
            if allow_submit and q['status'] in {'queued', 'running', 'waiting_service'}:
                readiness = getattr(engine,'design_robot_queue_readiness',None)
                ready = readiness(actor,q['model']) if callable(readiness) and any(p['status']=='queued' for p in q['pages']) else {'ready':True}
                if not ready.get('ready'):
                    since=q.setdefault('serviceWaitSince',time.time())
                    q.update(status='waiting_service' if time.time()-since<180 else 'paused',
                             error=safe_message(ready.get('message') or '等待生图节点恢复；尚未提交的页面不消耗次数'))
                    _save(store,q);return {'ok':True,'queue':public(q)}
                q.pop('serviceWaitSince',None)
                if q['status']=='waiting_service':q.update(status='queued',error='')
                slots = max(0, 2 - sum(p['status'] in INFLIGHT for p in q['pages']))
                for row in q['pages']:
                    if slots == 0 or q['status'] == 'paused':
                        break
                    if row['status'] != 'queued':
                        continue
                    _snapshot_current(store, actor, q, row)
                    if q['submitted'] >= q['maxSubmissions']:
                        raise ValueError('本次确认额度已用完，请重新预览缺失页')
                    row['status'] = 'submitting'; q['status'] = 'running'
                    _save(store, q)
                    args = {'sessionId': q['sessionId'], 'page': row['page'], 'specHash': row['specHash'],
                            'requestId': row['requestId'], 'model': q['model'], 'quality': q['quality'], 'reuseCompleted': q['mode'] == 'missing'}
                    if row.get('replacesUncertainJobId'):
                        args['confirmedUncertainJobId']=row['replacesUncertainJobId']
                    robot.accept(store, actor, args)
                    try:
                        result = robot.render(engine, store, actor, args)
                        if result.get('cancelled'):
                            row.update(status='error', error='任务已取消')
                        else:
                            row.update(jobId=result.get('jobId', ''), status='running', reused=bool(result.get('reused')))
                        q['submitted'] += 0 if result.get('reused') else 1
                    except Exception:
                        # Only reconcile the saved token/ticket. Never blind retry.
                        q['submitted'] += 1
                        _reconcile(engine, store, actor, q, row)
                        if row['status'] == 'queued':
                            raise
                    slots -= 1; _save(store, q)
            live = any(p['status'] in INFLIGHT for p in q['pages'])
            waiting = any(p['status'] == 'queued' for p in q['pages'])
            if q['status'] == 'stopping' and not live:
                q['status'] = 'stopped'
            elif q['status'] in {'queued', 'running', 'paused'} and not live and not waiting and not any(p['status'] == 'needs_attention' for p in q['pages']):
                q['status'] = 'partial' if any(p['status'] == 'error' for p in q['pages']) else 'complete'
        except Exception as exc:
            q.update(status='paused', error=safe_message(exc))
        _save(store, q)
        return {'ok': True, 'queue': public(q)}


def kick(engine, store, actor, queue_id):
    key = (str(store.path), robot.owner(actor), queue_id)
    with _LOCK:
        if key in _RUNS:
            return
        _RUNS.add(key)
    def work():
        failed = False
        try:
            while True:
                try:
                    q = tick(engine, store, actor, queue_id)['queue']
                except Busy:
                    time.sleep(1); continue
                if q['status'] not in ACTIVE and not q['running']:
                    break
                time.sleep(2)
        except Exception:
            failed = True
        finally:
            with _LOCK:
                _RUNS.discard(key)
            q = store.get(key[1], KIND, queue_id)
            if not failed and q and q['status'] in ACTIVE:
                kick(engine, store, actor, queue_id)
    threading.Thread(target=work, name='robot-render-' + queue_id[:8], daemon=True).start()


def resume_on_startup(engine, store):
    with store.db() as db:
        rows = db.execute('SELECT owner,key,value FROM artifacts WHERE kind=?', (KIND,)).fetchall()
    count = 0
    for user, key, raw in rows:
        q = json.loads(raw)
        if q['status'] not in ACTIVE:
            continue
        # Called only after this server has exclusively bound its listen port.
        # The former process is gone; its queue/core leases cannot be live work.
        with store.db() as db:
            db.execute('DELETE FROM leases WHERE owner=? AND key IN (?,?,?)',
                       (user, 'robot-render-queue-' + key, 'robot-render-start-' + q['sessionId'], 'design-robot-' + q['sessionId']))
        try:
            actor = engine.design_robot_queue_actor(user)
            kick(engine, store, actor, key); count += 1
        except Exception as exc:
            q.update(status='paused', error=safe_message(exc)); _save(store, q)
    return {'resumed': count}
