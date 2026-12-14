"""Bounded local operational journal. Never interpreted as executable instructions."""
from __future__ import annotations
import json
import math
import time

KEY = 'brain_session_v1'
MAX_TURNS = 48
MAX_MESSAGE_CHARS = 12000


def load_turns(store):
    try:
        data = json.loads(store.get_setting(KEY, '[]'))
    except (ValueError, TypeError):
        return []
    if not isinstance(data, list):
        return []
    return [dict(t) for t in data[-MAX_TURNS:] if isinstance(t, dict)
            and t.get('role') in ('operator', 'aml', 'system')
            and isinstance(t.get('text'), str) and len(t['text']) <= MAX_MESSAGE_CHARS
            and isinstance(t.get('target'), str) and len(t['target']) <= 64
            and type(t.get('at')) in (int, float) and math.isfinite(t['at']) and 0 <= t['at'] <= 4102444800]


def append_turn(store, role, text, target=''):
    if role not in ('operator', 'aml', 'system'):
        raise ValueError('Rol Brain invalid')
    if len(str(text)) > MAX_MESSAGE_CHARS:
        raise ValueError(f'Mesajul depășește {MAX_MESSAGE_CHARS} caractere.')
    turn = {'role': role, 'text': str(text), 'target': str(target)[:64], 'at': time.time()}
    with store._lock:
        turns = load_turns(store)
        turns.append(turn)
        store.set_setting(KEY, json.dumps(turns[-MAX_TURNS:], ensure_ascii=False))
    return turn


def local_decision(recommendation, fresh):
    """Apply only local presentation choices; never mutate missions or permissions."""
    choice = recommendation.get('choice')
    target = recommendation.get('target', '')
    if type(recommendation.get('observed_at')) not in (int, float) or not 0 <= time.time()-recommendation['observed_at'] <= 120:
        return {'kind':'STALE', 'target':'', 'message':'Observația AML a expirat; solicită o verificare nouă.'}
    if target and target not in {m['id'] for m in fresh.get('missions', [])}:
        return {'kind':'STALE', 'target':'', 'message':'Ținta nu mai apare în observațiile actuale.'}
    if choice == 'INSPECT' and target:
        return {'kind':'FOCUS', 'target':target, 'message':'Inspectorul local poate afișa dovezile actuale.'}
    if choice == 'REVIEW_WITH_OPERATOR':
        return {'kind':'REVIEW', 'target':target, 'message':'Verificare de către operator necesară; fără acțiune externă.'}
    if choice in ('OBSERVE', 'WAIT'):
        return {'kind':choice, 'target':target, 'message':'Monitorizarea deterministă continuă fără schimbarea execuțiilor.'}
    return {'kind':'REJECT', 'target':'', 'message':'Decizie nepermisă; nicio acțiune.'}
