"""Explicit, conversation-scoped user memory. Never learns facts from model output."""
from __future__ import annotations

import re
import unicodedata

MAX_RECORDS = 32
MAX_VALUE = 1000


def normalize(text):
    return ''.join(c for c in unicodedata.normalize('NFKD', text.casefold()) if not unicodedata.combining(c))


def memory_key(text):
    k = ' '.join(normalize(text).split())
    if not 1 <= len(k) <= 64 or not re.fullmatch(r'[a-z0-9][a-z0-9 _.-]*', k):
        raise ValueError('Cheie de memorie invalidă (1–64 caractere, litere/cifre/spațiu/._-).')
    return k


def command_kind(prompt):
    token = str(prompt).strip().split(maxsplit=1)
    if token and token[0].casefold() in ('/memorie', '/uita', '/uită'):
        return token[0].casefold()
    return None


def handle_memory_command(store, mid, prompt):
    kind = command_kind(prompt)
    if kind is None:
        return None
    rest = str(prompt).strip()[len(kind):].strip()
    try:
        if kind == '/memorie':
            if not rest:
                rows = store.list_local_memory(mid)
                answer = 'Memoria activă a conversației:\n' + ('\n'.join(f'- {r["key"]}: {r["value"]}' for r in rows) if rows else '(goală)')
            elif '=' not in rest:
                key = memory_key(rest)
                entry = next((r for r in store.list_local_memory(mid) if r['key'] == key), None)
                answer = f'Memorie explicită: {key} = {entry["value"]}' if entry else f'Intrarea {key} nu există în memoria activă.'
            else:
                key, _, value = rest.partition('=')
                if not value.strip() or len(value.strip()) > MAX_VALUE:
                    raise ValueError('Folosește /memorie cheie = valoare (maximum 1000 caractere).')
                key = memory_key(key)
                store.set_local_memory(mid, key, value.strip())
                answer = f'Memorie actualizată: {key}. Valabilă numai în această conversație; nu acordă permisiuni.'
        else:
            key = memory_key(rest)
            removed = store.delete_local_memory(mid, key)
            answer = (f'Intrarea {key} a fost eliminată din memoria activă.' if removed else f'Intrarea {key} nu există în memoria activă.') + ' Istoricul original al conversației nu este șters.'
        return {'ok': True, 'response': answer, 'quality_route': 'memory_command', 'review_status': 'deterministic'}
    except ValueError as exc:
        return {'ok': False, 'response': '', 'error': str(exc), 'quality_route': 'memory_command'}


def select_memory(rows, request, *, limit=4, budget=1800):
    """Only exact key phrases or meaningful key tokens; no unrelated retrieval."""
    q = normalize(str(request))
    qterms = set(re.findall(r'[a-z0-9]+', q))
    candidates = []
    for r in rows:
        key = r['key']
        tokens = set(re.findall(r'[a-z0-9]+', key))
        exact = bool(re.search(r'(?<![a-z0-9])' + re.escape(key) + r'(?![a-z0-9])', q))
        common = {t for t in tokens & qterms if len(t) >= 4}
        if not exact and not (len(common) >= 2 or any(len(t) >= 8 for t in common)):
            continue
        candidates.append((int(exact), len(common), key, r['value']))
    selected = []
    for _, _, key, value in sorted(candidates, reverse=True):
        size = len((key + value).encode('utf-8')) + 64
        if size <= budget:
            selected.append({'key': key, 'value': value, 'source': 'explicit_user_memory'})
            budget -= size
        if len(selected) >= limit:
            break
    return selected


def without_memory_commands(history, *, keep_activity=False):
    # Keep command history in the DB for transparency, but never replay commands or
    # their responses (including /memorie list) to the model after deletion.
    clean = []
    suppress = False
    for row in history:
        role = row.get('role')
        if role == 'user':
            suppress = command_kind(row.get('content', '')) is not None
            if not suppress:
                clean.append(row)
        elif not suppress and (role == 'assistant' or keep_activity):
            clean.append(row)
    return clean
