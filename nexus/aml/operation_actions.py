"""Local-only operational controls. Model requests never authorize external actions."""
from __future__ import annotations
import hashlib
import json
import math
import re
import time

HOLD_PREFIX = 'brain_hold_v1:'
REVIEW_PREFIX = 'brain_review_v1:'
NOTICE_PREFIX = 'brain_notice_v1:'
NOTICE_QUEUED_PREFIX = 'brain_notice_queued_v1:'
ISSUE_STATES = frozenset(('UNCERTAIN', 'FAILED', 'BLOCKED'))
HOLDABLE = frozenset(('APPROVED', 'PENDING_APPROVAL', 'QUEUED'))


def _version(row):
    return [row['created'], row['updated'], row['attempt_id'], row['state'], row['agent']]


def _read(store, key):
    try:
        return json.loads(store.get_setting(key, 'null'))
    except (TypeError, ValueError):
        return None


def mission_retired(store, mid):
    """IDs are never reused after explicit administrative closure or deletion."""
    with store._lock:
        return bool(store.db.execute(
            "SELECT 1 FROM settings WHERE lower(key) IN (lower(?),lower(?),lower(?)) LIMIT 1",
            ('coordinator_disposition:'+mid, 'mission_replaced_by:'+mid, 'mission_deleted:'+mid)).fetchone()
            or store.db.execute(
            "SELECT 1 FROM events WHERE lower(mission)=lower(?) AND event='DELETED' LIMIT 1", (mid,)).fetchone())


def withdrawn_uncertain_authorized(store, row):
    """Only a live, provenance-bound Coordinator disposition may retire UNCERTAIN.

    Archive is a visibility change. It never asserts completion, deletes the
    attempt or grants permission to replace/replay it.
    """
    if (not row or row.get('state') != 'UNCERTAIN'
            or row.get('source') in ('ui:local_chat', 'chat_ui')):
        return False
    record = _read(store, 'coordinator_disposition:' + row['id'])
    if (not isinstance(record, dict) or record.get('id') != row['id']
            or record.get('status') not in ('WITHDRAWN', 'CLOSED')
            or not isinstance(record.get('reason'), str) or not record['reason'].strip()
            or not isinstance(record.get('origin'), str) or not record['origin'].strip()
            or not isinstance(record.get('digest'), str)
            or not re.fullmatch(r'[0-9a-f]{64}', record['digest'])
            or type(record.get('at')) not in (int, float)
            or not math.isfinite(record['at']) or record['at'] <= 0):
        return False
    # The event, record and source receipt are produced in one authorized
    # Coordinator import transaction. A bare setting/tombstone cannot confer
    # archival authority; verify its original receipt bytes without AI.
    receipt = _read(store, 'coordinator_decision:' + record['digest'])
    if (not isinstance(receipt, dict) or receipt.get('origin') != record['origin']
            or not isinstance(receipt.get('text'), str)
            or hashlib.sha256(receipt['text'].encode('utf-8')).hexdigest() != record['digest']):
        return False
    with store._lock:
        event = store.db.execute(
            "SELECT 1 FROM events WHERE mission=? AND event=? AND detail=? LIMIT 1",
            (row['id'], 'COORD_MISSION_' + record['status'], record['reason']),
        ).fetchone()
    return bool(event and mission_retired(store, row['id']))


def visible_operational_issue(store, row):
    """Retired issues remain evidence, never automatic alerts or reports."""
    return not row.get('archived') and not mission_retired(store, row['id'])


def coordinator_execution_paused(store):
    """Persisted Coordinator admission gate; desktop STOP remains independent."""
    receipt=_read(store,'coordinator_last_receipt')
    return isinstance(receipt,dict) and receipt.get('control_status',receipt.get('status')) in ('STOP','PAUSE')


def is_held(store, row):
    """Only a matching mission incarnation can carry an operator hold."""
    return _read(store, HOLD_PREFIX + row['id']) == row['created']


def review_requested(store, row):
    return _read(store, REVIEW_PREFIX + row['id']) == _version(row)


def _write(store, key, value):
    store.db.execute('INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',
                     (key, json.dumps(value, ensure_ascii=False)))


def _event(store, mid, event, detail):
    store.db.execute('INSERT INTO events(at,mission,event,detail) VALUES(?,?,?,?)',
                     (time.time(), mid, event, detail))


def operator_hold(store, mid, expected_created, hold):
    """Desktop operator only; does not stop or change an in-flight execution."""
    if type(hold) is not bool:
        return False
    with store._lock, store.db:
        row = store.get(mid)
        if (not row or row['created'] != expected_created or row['state'] not in HOLDABLE or
                row['source'] in ('ui:local_chat', 'chat_ui')):
            return False
        if is_held(store, row) == hold:
            return True
        if hold:
            _write(store, HOLD_PREFIX + mid, row['created'])
        else:
            store.db.execute('DELETE FROM settings WHERE key=?', (HOLD_PREFIX + mid,))
        _event(store, mid, 'OPERATOR_HOLD' if hold else 'OPERATOR_RELEASE_HOLD',
               'Control local al cozii; fără schimbarea stării misiunii sau confirmarea execuției.')
        return True


def apply_local_action(store, recommendation, original, fresh):
    """Apply bounded local actions against an exact, current observed revision.

    No browser calls, prompts, retries, approvals, cancellation or report ACK.
    """
    from aml.brain_session import local_decision
    choice = recommendation.get('choice')
    mid = recommendation.get('target', '')
    if choice not in ('RECHECK', 'FLAG_REVIEW', 'ESCALATE_REVIEW'):
        return local_decision(recommendation, fresh)
    def result(kind, msg):
        return {'kind': kind, 'target': mid, 'message': msg}
    ts = recommendation.get('observed_at')
    if (type(ts) not in (int, float) or ts != original.get('observed_at') or
            not 0 <= time.time()-ts <= 120):
        return result('STALE', 'Observația a expirat; nicio modificare.')
    before = next((m for m in original.get('missions', []) if m['id'] == mid), None)
    after = next((m for m in fresh.get('missions', []) if m['id'] == mid), None)
    if not mid or not before or not after or not before.get('revision') or before['revision'] != after.get('revision'):
        return result('STALE', 'Ținta sau versiunea misiunii s-a schimbat; nicio modificare.')
    with store._lock, store.db:
        row = store.get(mid)
        if not row or _version(row) != after['revision'] or row['source'] in ('ui:local_chat', 'chat_ui'):
            return result('STALE', 'Starea persistentă nu mai corespunde observației.')
        if choice == 'RECHECK':
            sig = after.get('tab_signals') or {}
            age = after.get('tab_age_s')
            msg = 'Reverificat local: '+row['state']+'. '
            if age is None or age >= 25:
                msg += 'Semnale browser absente sau vechi; finalizarea nu este confirmată.'
            elif sig.get('generating') or sig.get('reasoning') or sig.get('dialog') or sig.get('busy'):
                msg += 'Există semnale active; nu solicit nicio acțiune externă.'
            else:
                msg += 'Semnale observate: '+(', '.join(f'{k}={v}' for k,v in sorted(sig.items())) or 'neatribuite')+'. Nu sunt dovadă de finalizare.'
            return result('RECHECKED', msg)
        if row['state'] not in ISSUE_STATES:
            return result('REJECT', 'Doar o stare incertă, blocată sau eșuată poate intra în lista de verificare.')
        if not review_requested(store, row):
            _write(store, REVIEW_PREFIX + mid, _version(row))
            _event(store, mid, 'AML_REVIEW_REQUESTED', 'Cerere locală de verificare a versiunii curente; rezultat și livrare neconfirmate.')
        return result('REVIEW_QUEUED', 'Cerere de verificare înregistrată pentru '+mid+'. Dacă raportul este eligibil, NEXUS îl prioritizează prin canalul existent. Un raport deja conservat necesită confirmare separată de operator.')


def operator_escalate(store, mid, revision):
    """Explicit desktop request; do not unlock or acknowledge a held report."""
    with store._lock, store.db:
        row = store.get(mid)
        if (not row or _version(row) != revision or row['state'] not in ISSUE_STATES or
                row['source'] in ('ui:local_chat','chat_ui')):
            return False
        if not review_requested(store, row):
            _write(store, REVIEW_PREFIX+mid, revision)
            _event(store, mid, 'OPERATOR_REVIEW_REQUESTED', 'Operator: verificare de către Coordonator solicitată.')
        if store.report_held(row) and _read(store, NOTICE_QUEUED_PREFIX+mid) != revision and _read(store, NOTICE_PREFIX+mid) != revision:
            _write(store, NOTICE_PREFIX+mid, revision)
            _event(store, mid, 'OPERATOR_REVIEW_NOTICE', 'Notificare distinctă autorizată; raportul anterior rămâne neconfirmat.')
        return True


def pending_review_notice(store, row):
    return (row['state'] in ISSUE_STATES and store.report_held(row) and
            _read(store, NOTICE_PREFIX+row['id']) == _version(row) and
            _read(store, NOTICE_QUEUED_PREFIX+row['id']) != _version(row))
