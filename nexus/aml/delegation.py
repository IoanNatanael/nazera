"""Resolve explicit Coordinator choices without creating or running a mission.

The caller supplies a current, authorized availability set for a verified live
Coordinator turn. A rejected delegation always returns an empty group.
"""
import json
import re

from nexus_ollama import WORKER_AGENTS, try_parse_json_missions

_EXECUTORS = frozenset(('CODEX_1', 'CODEX_2', 'NEMOTRON', 'OLLAMA_LOCAL'))


def _uncertain(reason):
    return {'missions': [], 'source': 'json_direct',
            'decision': {'outcome': 'UNCERTAIN', 'structured': True, 'reason': reason}}


def _choose(row, store, available):
    scope = row.get('scope')
    choices = row.get('executors')
    if (scope not in ('LOCAL_AND_GIT', 'REVIEW') or not isinstance(choices, list)
            or not choices or any(not isinstance(c, str) or c not in _EXECUTORS for c in choices)
            or len(set(choices)) != len(choices)):
        return None
    for candidate in choices:
        if candidate not in available or (scope == 'REVIEW' and candidate != 'NEMOTRON'):
            continue
        if candidate.startswith('CODEX_') and store.get_setting('codex_mode', 'primary') not in ('primary', 'secondary'):
            continue
        if candidate == 'NEMOTRON':
            from nexus_orchestrator import nemotron_authorization_error
            if nemotron_authorization_error(store):
                continue
        if (candidate == 'OLLAMA_LOCAL' and store.get_setting('primary_provider') != 'ollama'
                and not store.local_fallback_allowed()):
            continue
        return candidate
    return None


def resolve_delegations(text, *, store, available):
    """Return None for ordinary turns. Accept a single JSON object, optionally fenced."""
    if not isinstance(text, str) or not text.strip():
        return None
    raw = text.strip()
    fence = re.fullmatch(r'\x60{3}(?:json)?\s*(\{.*\})\s*\x60{3}', raw, re.I | re.S)
    if fence:
        raw = fence.group(1)
    duplicate = False

    def unique_fields(pairs):
        nonlocal duplicate
        obj = dict(pairs)
        duplicate |= len(obj) != len(pairs)
        return obj

    try:
        obj = json.loads(raw, object_pairs_hook=unique_fields)
    except (ValueError, RecursionError):
        return None
    rows = obj.get('missions') if isinstance(obj, dict) else None
    if not isinstance(rows, list) or not any(
            isinstance(row, dict) and str(row.get('agent')).strip().upper() == 'NEXUS' for row in rows):
        return None
    if duplicate or any(not isinstance(row, dict) for row in rows):
        return _uncertain('Bloc de delegare ambiguu sau câmp repetat.')
    if not isinstance(available, (set, frozenset)):
        return _uncertain('Disponibilitatea executanților nu este confirmată.')

    # Compare independently of executor and scope, also within a mixed batch.
    known = store.list_missions(include_local_chat=False)
    ids = {m['id'].casefold() for m in known}
    prompts = {' '.join(m['prompt'].split()) for m in known}
    delegated = {}
    for row in rows:
        mid, prompt = row.get('id'), row.get('prompt')
        if (not isinstance(mid, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,47}', mid)
                or not isinstance(prompt, str) or not prompt.strip()):
            return _uncertain('Delegarea necesită ID stabil și instrucțiuni explicite.')
        normalized = ' '.join(prompt.split())
        if mid.casefold() in ids or normalized in prompts:
            return _uncertain(f'{mid} repetă un ID sau o sarcină existentă. Verifică grupul înainte de delegare.')
        ids.add(mid.casefold())
        prompts.add(normalized)
        deps = row.get('depends_on', [])
        if isinstance(deps, str):
            deps = [deps]
        if not isinstance(deps, list) or any(
                not isinstance(d, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_./-]*', d)
                or d.casefold() == mid.casefold() for d in deps):
            return _uncertain(f'{mid} are dependențe ambigue.')
        row['depends_on'] = deps
        if row.get('agent') != 'NEXUS':
            if row.get('agent') not in WORKER_AGENTS or 'executors' in row:
                return _uncertain(f'{mid} nu are un executant explicit valid.')
            continue
        agent = _choose(row, store, available)
        if not agent:
            return _uncertain(f'{mid} nu are nicio opțiune validă, disponibilă și autorizată pentru domeniul cerut.')
        row['agent'] = agent
        delegated[mid] = agent

    # The standard parser is still authoritative for scope, identities, decision
    # flags, models and contradictory completion claims.
    result = try_parse_json_missions(json.dumps(obj, ensure_ascii=False))
    if (not result or len(result['missions']) != len(rows)
            or result['decision']['outcome'] in ('UNCERTAIN', 'BLOCKED', 'RESUME_EXISTING_WORK', 'STANDBY')
            or result['decision']['status'].startswith(('WAIT', 'AWAIT', 'HOLD', 'STOP', 'PAUSE'))):
        return _uncertain('Mandate contradictorii sau incomplete. Nicio delegare pornită.')
    for row, mission in zip(rows, result['missions']):
        if any(mission[k] != row[k].strip() for k in ('id', 'agent', 'scope', 'prompt')):
            return _uncertain('Identitatea sau domeniul s-ar modifica la import.')
        if row['depends_on']:
            mission['depends_on'] = row['depends_on']
        if mission['id'] in delegated:
            mission['delegated_by'] = 'NEXUS'
            choice = f"Delegare NEXUS → {mission['agent']} din " + ', '.join(row['executors'])
            mission['reason'] = (choice + '. ' + mission['reason']).strip()[:300]
    return result
