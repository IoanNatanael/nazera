"""Read-only operational requests from the Coordinator, separate from mandates."""
import json
import re
import time
import unicodedata


def _fold(text):
    return ''.join(c for c in unicodedata.normalize('NFKD', text.lower())
                   if not unicodedata.combining(c))


def _request_parts(text):
    """Only top-level operational metadata; never inspect a worker prompt."""
    if not isinstance(text, str):
        return '', set()
    value = text.strip()
    explicit = set()
    if any(c in value for c in ('{', '}', '```')):
        try:
            if value.startswith('```'):
                value = re.sub(r'^\x60{3}(?:json)?\s*|\s*\x60{3}$', '', value, flags=re.I)
            obj = json.loads(value)
        except (ValueError, TypeError):
            return '', set()
        if not isinstance(obj, dict):
            return '', set()
        parts = []
        for key in ('nexus_request', 'reason', 'blocker', 'next_mission'):
            field = obj.get(key)
            if isinstance(field, str):
                parts.append(field)
            elif isinstance(field, dict):
                parts.extend(field.get(k, '') for k in ('required_action', 'objective', 'request', 'question')
                             if isinstance(field.get(k), str))
                if key == 'nexus_request' and isinstance(field.get('type'), str):
                    explicit.add(field['type'])
        value = '\n'.join(parts)
    return _fold(value), explicit


REQUEST_TYPES = frozenset(('executor_status', 'mission_status', 'report_status',
                           'conversation_status', 'progress_status'))


def operational_request_types(text):
    """Return bounded read-only capabilities, not execution instructions."""
    folded, explicit = _request_parts(text)
    types = explicit & REQUEST_TYPES
    ask = bool('?' in folded or re.search(
        r'\b(?:raport\w*|verific\w*|confirm\w*|spune\w*|precizeaz\w*|comunic\w*|indica\w*|transmit\w*|furnizeaz\w*|arata\w*|enumera\w*|explica\w*|lista|report|check|confirm|list|tell|which|what|why|care|cate|cat|de ce)\b', folded))
    if not ask:
        return sorted(types)
    def has(pattern):
        return bool(re.search(pattern, folded))
    if (has(r'\b(?:executor\w*|executant\w*|agent\w*|codex(?:_\d+)?|ollama(?:_local)?|nemotron|opencode|gemini|ornith)\b')
            and has(r'\b(?:disponibil\w*|eligibil\w*|cot[ae]\w*|limite?\w*|buget\w*|readiness|availability|available|quota|status|starea|alternativ\w*)\b')):
        types.add('executor_status')
    if has(r'\b(?:misiun\w*|mandat\w*|sarcin\w*|tasks?|missions?)\b') and has(
            r'\b(?:nerezolvat\w*|restant\w*|lips\w*|blocat\w*|activ\w*|esuat\w*|starea|status|pending|unresolved|failed|ramas\w*|independent\w*)\b'):
        types.add('mission_status')
    if has(r'\b(?:raport\w*|rezultat\w*|reports?|results?|artefact\w*)\b') and has(
            r'\b(?:neconfirmat\w*|netrimis\w*|livrat\w*|primir\w*|ajuns|tardiv\w*|deferred|undelivered|unconfirmed|restant\w*|lips\w*|blocat\w*)\b'):
        types.add('report_status')
    if has(r'\b(?:conversat\w*|chat\w*|file|tab\w*)\b') and has(
            r'\b(?:limita|epuizat\w*|blocat\w*|activ\w*|indisponibil\w*|starea|status|rotation|rotir\w*|offline|limit\w*)\b'):
        types.add('conversation_status')
    if has(r'\b(?:progres\w*|proiect\w*|autopilot|standby|roadmap\w*|activitat\w*)\b') and has(
            r'\b(?:oprit|oprire|blocat\w*|stagn\w*|progres\w*|continua\w*|independent\w*|status|starea|inactiv\w*|stuck|progress|idle|standby)\b'):
        types.add('progress_status')
    return sorted(types)


def executor_availability_request(text):
    """Backward-compatible predicate."""
    return 'executor_status' in operational_request_types(text)


def explicit_executor_request(text):
    """Distinguish a direct request from an ACK or narrative about quotas.

    In a structured reply only nexus_request and a direct blocker instruction
    qualify; reason and next_mission are not requests to NEXUS.
    """
    if not isinstance(text, str):
        return False
    value = text.strip()
    candidates = [value]
    if value.startswith(('{', '\x60\x60\x60')):
        value = re.sub(r'^\x60{3}(?:json)?\s*|\s*\x60{3}
    """Report configured prerequisites and local quota evidence without a probe."""
    import os
    import shutil
    import sqlite3
    lines = []
    try:
        from nexus_opencode import LAB
        consent = store.get_setting('opencode_text_fallback', '0') == '1'
        binary = (LAB / 'opencode').is_file()
        key = bool(os.environ.get('GEMINI_API_KEY', '').strip())
        wsl = bool(shutil.which('wsl.exe'))
        lines.append('OpenCode: text-only; autorizare FREE_ONLY/transfer ' +
                     ('DA' if consent else 'NU') + '; CLI izolat ' +
                     ('detectat' if binary else 'nedetectat') + '; cheie Gemini ' +
                     ('prezentă' if key else 'absentă') + '; WSL ' +
                     ('detectat' if wsl else 'nedetectat') + '.')
        lines.append('Precondiții locale: ' + ('prezente' if all((consent, binary, key, wsl)) else 'incomplete') +
                     '; integritatea CLI, sandboxul, accesul API și calificarea engineering nu sunt confirmate de acest snapshot.')
    except (OSError, ValueError, TypeError, AttributeError, ImportError) as exc:
        lines.append('OpenCode: inventar local UNKNOWN (' + type(exc).__name__ + ').')
    try:
        from aml.provider_budget import default_budget_path, gemini_quota_snapshot
        snapshot = gemini_quota_snapshot(default_budget_path(), now)
        states = {
            'DISABLED': 'dezactivat prin limite',
            'DAILY_LIMIT_OBSERVED': 'limită zilnică semnalată de provider',
            'LOCAL_DAILY_LIMIT': 'limită zilnică locală atinsă',
            'LOCAL_RPM_LIMIT': 'limită locală RPM atinsă',
            'LOCAL_TPM_LIMIT': 'limită locală TPM atinsă',
            'LOCAL_HEADROOM': 'marjă locală, nu disponibilitate API confirmată',
            'UNKNOWN': 'consum local necunoscut',
        }
        lines.append('Cote OpenCode/Gemini — limite configurate și încercări rezervate local, în ordinea fallback:')
        for row in snapshot['models']:
            used = row['used']
            daily = (f"{used}/{row['rpd']} utilizate; {row['remaining']} rămase conform contorului local"
                     if used is not None else f"consum UNKNOWN; plafon local {row['rpd']} RPD")
            minute = (f"{row['calls_60s']}/{row['rpm']} apeluri în 60s; "
                      f"{row['estimated_tokens_60s']}/{row['tpm']} tokeni estimați în 60s"
                      if row['calls_60s'] is not None else f"limite locale {row['rpm']} RPM / {row['tpm']} TPM")
            lines.append(f"- {row['name']} ({row['model']}): {daily}; {minute}; {states[row['state']]}.")
        seconds = max(0, int(snapshot['reset_at'] - now))
        lines.append(f"Reset zilnic: 00:00 America/Los_Angeles; peste {seconds//3600}h {(seconds%3600)//60}min.")
        lines.append('Cota reală a proiectului Google și consumul din alte aplicații: UNKNOWN; nu am efectuat apel API.')
    except (OSError, ValueError, TypeError, KeyError, ImportError, sqlite3.Error) as exc:
        lines.append('Cote OpenCode: date locale indisponibile (' + type(exc).__name__ + '); cotă Google UNKNOWN.')
    return lines


def availability_report(backend, now=None):
    """Use observations already available, not a launch, paid call or qualification probe."""
    now = time.time() if now is None else float(now)
    ap, store = backend.autopilot, backend.store
    with ap._lock:
        quota = dict(ap.quota)
        cooldown = ap.codex_blocked_until
    missions = store.list_missions(include_local_chat=False)
    busy = {m.get('actual_executor') or m['agent'] for m in missions
            if m['state'] in ('DISPATCHED', 'RUNNING', 'VALIDATING', 'UNCERTAIN')}
    lines = ['Răspuns direct NEXUS — disponibilitate executori locali (fără misiune).',
             'Date observate/configurate la ' + time.strftime('%Y-%m-%d %H:%M:%S %z', time.localtime(now)) + '.']
    def age(stamp):
        try:
            delta = now - float(stamp)
            return int(delta) if 0 <= delta < float('inf') else None
        except (ValueError, TypeError, OverflowError):
            return None
    def add(agent, status):
        if agent in busy:
            status += '; ocupat sau încercare nerezolvată'
        lines.append(agent + ': ' + status)

    installed = bool(backend.display_codex_path())
    quota_age = age(quota.get('at'))
    if backend.codex_mode() == 'disabled':
        codex = 'dezactivat prin politică'
    elif not installed:
        codex = 'CLI nedetectat'
    elif cooldown > now:
        codex = 'în pauză de cotă'
    elif quota_age is None or quota_age > 660 or type(quota.get('limited')) is not bool:
        codex = 'CLI detectat; cotă neconfirmată sau veche'
    elif quota['limited']:
        codex = 'ultima observație: cotă epuizată; reconfirmare necesară'
    else:
        codex = 'CLI detectat; ultima cotă neepuizată (observată acum %ss)' % quota_age
    add('CODEX_1', codex)
    add('CODEX_2', codex + '; aceeași cotă Codex locală')
    from nexus_ui.quota_display import quota_rows
    lines.append('Cotă Codex observată: ' + ' | '.join(
        label + ': ' + summary for label, summary, _ in quota_rows(quota, now=now)))

    lines.extend(opencode_status_lines(store, now))
    # Ornith is the logical executor; Ollama is only a possible runtime.
    health = getattr(backend, '_ornith_health', None)
    seconds = age(health[1]) if health else None
    local_health = getattr(backend, '_ollama_health', None)
    local_age = age(local_health[1]) if local_health else None
    if not backend.local_fallback_allowed():
        ornith = 'ultima rezervă dezactivată sau indisponibilă prin politica orară'
    elif seconds is not None and seconds <= 120 and health[0]:
        ornith = 'runtime dedicat accesibil (observație %ss)' % seconds
    elif local_age is not None and local_age <= 120 and local_health[0]:
        ornith = 'serviciu Ollama accesibil; modelul Ornith nu este confirmat încă'
    else:
        ornith = 'runtime Ornith neconfirmat recent sau inaccesibil'
    if 'OLLAMA_LOCAL' in busy:
        ornith += '; runtime local ocupat sau încercare nerezolvată'
    add('ORNITH', ornith + '; ultima rezervă; calificarea pentru mandat nu este demonstrată')
    lines.append('Ordine operațională: Codex → OpenCode → Ornith. Mandatele cu restricții explicite păstrează lista de executori autorizați.')
    lines.append('Nu am pornit executori, nu am consumat inferență și nu am executat teste. '
                 'Disponibilitatea observată nu demonstrează calificarea pentru o sarcină sau model. '
                 'Coordonatorul poate emite mandate compatibile sau cere o verificare explicită.')
    return '\n'.join(lines)


def _label(value):
    value = str(value or '')
    return value if re.fullmatch(r'[A-Za-z0-9_.:-]{1,100}', value) else 'UNKNOWN'


def operational_report(backend, kinds, now=None):
    """Read-only facts for the requested categories, from the existing registry."""
    from nexus_governance import ACTIVE_STATES
    now = time.time() if now is None else float(now)
    kinds = set(kinds) & REQUEST_TYPES
    if kinds == {'executor_status'}:
        return availability_report(backend, now)
    store, ap = backend.store, backend.autopilot
    with ap._lock:
        enabled = ap.enabled
        pending = dict(ap.pending_report or {})
        complete = ap.roadmap_completed
    with store._lock:
        rows = store.list_missions(include_local_chat=False)
        held = [m for m in rows if store.report_held(m) and m['state'] != 'REPORTED']
        try:
            receipt = json.loads(store.get_setting('coordinator_last_receipt', '{}'))
            if not isinstance(receipt, dict):
                receipt = {}
        except (ValueError, TypeError):
            receipt = {}
        rotations = []
        for key, raw in store.db.execute("SELECT key,value FROM settings WHERE key LIKE 'chat_handover:%'").fetchall():
            try:
                record = json.loads(raw)
                if isinstance(record, dict):
                    rotations.append((key.removeprefix('chat_handover:'), record))
            except (TypeError, ValueError):
                continue
        deferred = []
        for key, raw in store.db.execute("SELECT key,value FROM settings WHERE key LIKE 'deferred_report:%'").fetchall():
            rid = key.removeprefix('deferred_report:')
            if store.get_setting('report_reply:' + rid):
                continue
            try:
                record = json.loads(raw)
                if isinstance(record, dict):
                    deferred.append((rid, record))
            except (TypeError, ValueError):
                continue
    ids = {m['id'] for m in rows}
    missing = [mid for mid in receipt.get('pending_missing', []) or [] if isinstance(mid, str) and mid not in ids]
    active = [m for m in rows if m['state'] in ACTIVE_STATES]
    unresolved = [m for m in rows if m['state'] in ('UNCERTAIN', 'FAILED', 'BLOCKED', 'CANCELLED')]
    ready = [m for m in rows if m['state'] == 'RESULT_READY']
    def mission_line(m):
        return ' / '.join(_label(m.get(k)) for k in ('id', 'agent', 'state'))
    def show(lines, name, items):
        lines.append(name + ' (' + str(len(items)) + '):')
        lines.extend('- ' + x for x in items[:40])
        if len(items) > 40:
            lines.append('... încă ' + str(len(items)-40) + '; lista este parțială.')
    lines = ['Răspuns direct NEXUS — situație operațională, fără mandat nou.',
             'Snapshot: ' + time.strftime('%Y-%m-%d %H:%M:%S %z', time.localtime(now))]
    if 'executor_status' in kinds:
        lines.append(availability_report(backend, now))
    if kinds & {'mission_status', 'progress_status'}:
        show(lines, 'Misiuni active', [mission_line(m) for m in active])
        show(lines, 'Incidente locale (nu reprezintă verdictul Coordonatorului)', [mission_line(m) for m in unresolved])
        show(lines, 'ID-uri indicate restante, absente local', [_label(mid) for mid in missing])
    if kinds & {'report_status', 'progress_status'}:
        show(lines, 'Rezultate pregătite local', [mission_line(m) for m in ready])
        show(lines, 'Rezultate cu raport reținut', [mission_line(m) for m in held])
        show(lines, 'Rapoarte amânate fără receipt original', [
            _label(rid) + ' / ' + ', '.join(_label(mid) for mid in r.get('mission_ids', []) or [])
            for rid, r in deferred])
        lines.append('Raport curent: ' + (_label(pending.get('id')) if pending else 'niciunul'))
    if 'conversation_status' in kinds:
        bridge = backend.bridge
        with bridge._trace_lock:
            polls = dict(bridge.tab_polls)
        roles = set(backend.desk.mapping()) | {role for role, _ in rotations}
        rotation_map = dict(rotations)
        status = []
        for role in sorted(roles):
            poll = polls.get(role, {})
            handover = rotation_map.get(role, {})
            try:
                fresh = 0 <= now - float(poll.get('ts', 0)) <= 30
            except (TypeError, ValueError):
                fresh = False
            if handover and not handover.get('done'):
                state = 'limită chat / transfer de identitate nefinalizat'
            elif fresh:
                state = 'poll recent / ' + _label(poll.get('stage'))
            else:
                state = 'fără poll recent / stare necunoscută'
            status.append(_label(role) + ': ' + state)
        show(lines, 'Conversații', status)
    if 'progress_status' in kinds:
        lines.append('Autopilot: ' + ('ON' if enabled else 'OFF') +
                     '; indicator roadmap local: ' + ('COMPLET' if complete else 'nefinalizat'))
        lines.append('Ultima decizie locală: ' + _label(receipt.get('outcome')))
        if pending:
            lines.append('Canalul de raportare este ocupat; nu implică oprirea tuturor workerilor.')
        if active:
            lines.append('Există activități active; eligibilitatea și dependențele se verifică prin fluxul normal.')
        else:
            lines.append('Nu există mandate active locale. Coordonatorul trebuie să confirme închiderea sau să emită activități independente eligibile.')
    lines.append('Nu am executat misiuni, teste, inferență sau modificări. Starea necunoscută nu înseamnă disponibilitate. '
                 'Deciziile și mandatele rămân la Coordonator.')
    return '\n'.join(lines)
, '', value, flags=re.I)
        try:
            obj = json.loads(value)
        except (ValueError, TypeError):
            return False
        if not isinstance(obj, dict):
            return False
        candidates = []
        request = obj.get('nexus_request')
        if isinstance(request, dict):
            if request.get('type') == 'executor_status':
                return True
            candidates.extend(request.get(k) for k in ('required_action', 'objective', 'request', 'question'))
        else:
            candidates.append(request)
        candidates.append(obj.get('blocker'))
    for item in candidates:
        if not isinstance(item, str):
            continue
        direct = re.match(
            r'^(?:nexus\s*(?:[,:\-]\s*|trebuie\s+sa\s+)?)?'
            r'(?:raport\w*|verific\w*|confirm\w*|spune\w*|precizeaz\w*|'
            r'comunic\w*|indica\w*|transmit\w*|furnizeaz\w*|arata\w*|'
            r'enumera\w*|raspunde\w*|lista|ce|care|cat\w*|report|check|'
            r'confirm|list|tell|which|what|how)\b', _fold(item).strip())
        if direct and 'executor_status' in operational_request_types(item):
            return True
    return False


def quota_work_pending(store):
    """A real mission report takes precedence over separate quota dialogue."""
    from nexus_governance import ACTIVE_STATES
    for m in store.list_missions(include_local_chat=False):
        if m['state'] in ACTIVE_STATES:
            return True
        if (m['state'] in ('RESULT_READY', 'FAILED', 'BLOCKED', 'CANCELLED', 'UNCERTAIN')
                and not store.report_held(m)):
            return True
    return False


def compact_quota_summary(store, quota, cooldown, now=None):
    """Small appendix to an existing report. No model or provider calls."""
    now = time.time() if now is None else float(now)
    from nexus_ui.quota_display import quota_rows
    codex = ' | '.join(label + ': ' + summary for label, summary, _ in quota_rows(quota, now=now))
    if cooldown > now:
        codex += ' | pauză de cotă'
    lines = ['Cote executori (snapshot local, fără probe):', '- Codex: ' + codex]
    try:
        from aml.provider_budget import default_budget_path, gemini_quota_snapshot
        snap = gemini_quota_snapshot(default_budget_path(), now)
        values = []
        for row in snap['models']:
            name = row['name'].removeprefix('Gemini ')
            remaining = row['remaining']
            value = ('?/' if remaining is None else str(remaining) + '/') + str(row['rpd'])
            state = row['state']
            suffix = {'DISABLED': ' oprit', 'DAILY_LIMIT_OBSERVED': ' limită provider',
                      'LOCAL_DAILY_LIMIT': ' limită locală', 'LOCAL_RPM_LIMIT': ' RPM blocat',
                      'LOCAL_TPM_LIMIT': ' TPM blocat'}.get(state, '')
            values.append(name + ' ' + value + suffix)
        seconds = max(0, int(snap['reset_at'] - now))
        consent = store.get_setting('opencode_text_fallback', '0') == '1'
        lines.append('- OpenCode: ' + '; '.join(values) +
                     f" RPD rămase local; reset {seconds//3600}h {(seconds%3600)//60}min; " +
                     ('autorizat text-only' if consent else 'neautorizat') + '; cota Google reală UNKNOWN.')
    except Exception as exc:
        # Optional telemetry must never delay or discard mission evidence.
        lines.append('- OpenCode: cotă locală UNKNOWN (' + type(exc).__name__ + ').')
    return '\n'.join(lines)


def opencode_status_lines(store, now):
    """Report configured prerequisites and local quota evidence without a probe."""
    import os
    import shutil
    import sqlite3
    lines = []
    try:
        from nexus_opencode import LAB
        consent = store.get_setting('opencode_text_fallback', '0') == '1'
        binary = (LAB / 'opencode').is_file()
        key = bool(os.environ.get('GEMINI_API_KEY', '').strip())
        wsl = bool(shutil.which('wsl.exe'))
        lines.append('OpenCode: text-only; autorizare FREE_ONLY/transfer ' +
                     ('DA' if consent else 'NU') + '; CLI izolat ' +
                     ('detectat' if binary else 'nedetectat') + '; cheie Gemini ' +
                     ('prezentă' if key else 'absentă') + '; WSL ' +
                     ('detectat' if wsl else 'nedetectat') + '.')
        lines.append('Precondiții locale: ' + ('prezente' if all((consent, binary, key, wsl)) else 'incomplete') +
                     '; integritatea CLI, sandboxul, accesul API și calificarea engineering nu sunt confirmate de acest snapshot.')
    except (OSError, ValueError, TypeError, AttributeError, ImportError) as exc:
        lines.append('OpenCode: inventar local UNKNOWN (' + type(exc).__name__ + ').')
    try:
        from aml.provider_budget import default_budget_path, gemini_quota_snapshot
        snapshot = gemini_quota_snapshot(default_budget_path(), now)
        states = {
            'DISABLED': 'dezactivat prin limite',
            'DAILY_LIMIT_OBSERVED': 'limită zilnică semnalată de provider',
            'LOCAL_DAILY_LIMIT': 'limită zilnică locală atinsă',
            'LOCAL_RPM_LIMIT': 'limită locală RPM atinsă',
            'LOCAL_TPM_LIMIT': 'limită locală TPM atinsă',
            'LOCAL_HEADROOM': 'marjă locală, nu disponibilitate API confirmată',
            'UNKNOWN': 'consum local necunoscut',
        }
        lines.append('Cote OpenCode/Gemini — limite configurate și încercări rezervate local, în ordinea fallback:')
        for row in snapshot['models']:
            used = row['used']
            daily = (f"{used}/{row['rpd']} utilizate; {row['remaining']} rămase conform contorului local"
                     if used is not None else f"consum UNKNOWN; plafon local {row['rpd']} RPD")
            minute = (f"{row['calls_60s']}/{row['rpm']} apeluri în 60s; "
                      f"{row['estimated_tokens_60s']}/{row['tpm']} tokeni estimați în 60s"
                      if row['calls_60s'] is not None else f"limite locale {row['rpm']} RPM / {row['tpm']} TPM")
            lines.append(f"- {row['name']} ({row['model']}): {daily}; {minute}; {states[row['state']]}.")
        seconds = max(0, int(snapshot['reset_at'] - now))
        lines.append(f"Reset zilnic: 00:00 America/Los_Angeles; peste {seconds//3600}h {(seconds%3600)//60}min.")
        lines.append('Cota reală a proiectului Google și consumul din alte aplicații: UNKNOWN; nu am efectuat apel API.')
    except (OSError, ValueError, TypeError, KeyError, ImportError, sqlite3.Error) as exc:
        lines.append('Cote OpenCode: date locale indisponibile (' + type(exc).__name__ + '); cotă Google UNKNOWN.')
    return lines


def availability_report(backend, now=None):
    """Use observations already available, not a launch, paid call or qualification probe."""
    now = time.time() if now is None else float(now)
    ap, store = backend.autopilot, backend.store
    with ap._lock:
        quota = dict(ap.quota)
        cooldown = ap.codex_blocked_until
    missions = store.list_missions(include_local_chat=False)
    busy = {m.get('actual_executor') or m['agent'] for m in missions
            if m['state'] in ('DISPATCHED', 'RUNNING', 'VALIDATING', 'UNCERTAIN')}
    lines = ['Răspuns direct NEXUS — disponibilitate executori locali (fără misiune).',
             'Date observate/configurate la ' + time.strftime('%Y-%m-%d %H:%M:%S %z', time.localtime(now)) + '.']
    def age(stamp):
        try:
            delta = now - float(stamp)
            return int(delta) if 0 <= delta < float('inf') else None
        except (ValueError, TypeError, OverflowError):
            return None
    def add(agent, status):
        if agent in busy:
            status += '; ocupat sau încercare nerezolvată'
        lines.append(agent + ': ' + status)

    installed = bool(backend.display_codex_path())
    quota_age = age(quota.get('at'))
    if backend.codex_mode() == 'disabled':
        codex = 'dezactivat prin politică'
    elif not installed:
        codex = 'CLI nedetectat'
    elif cooldown > now:
        codex = 'în pauză de cotă'
    elif quota_age is None or quota_age > 660 or type(quota.get('limited')) is not bool:
        codex = 'CLI detectat; cotă neconfirmată sau veche'
    elif quota['limited']:
        codex = 'ultima observație: cotă epuizată; reconfirmare necesară'
    else:
        codex = 'CLI detectat; ultima cotă neepuizată (observată acum %ss)' % quota_age
    add('CODEX_1', codex)
    add('CODEX_2', codex + '; aceeași cotă Codex locală')
    from nexus_ui.quota_display import quota_rows
    lines.append('Cotă Codex observată: ' + ' | '.join(
        label + ': ' + summary for label, summary, _ in quota_rows(quota, now=now)))

    lines.extend(opencode_status_lines(store, now))
    # Ornith is the logical executor; Ollama is only a possible runtime.
    health = getattr(backend, '_ornith_health', None)
    seconds = age(health[1]) if health else None
    local_health = getattr(backend, '_ollama_health', None)
    local_age = age(local_health[1]) if local_health else None
    if not backend.local_fallback_allowed():
        ornith = 'ultima rezervă dezactivată sau indisponibilă prin politica orară'
    elif seconds is not None and seconds <= 120 and health[0]:
        ornith = 'runtime dedicat accesibil (observație %ss)' % seconds
    elif local_age is not None and local_age <= 120 and local_health[0]:
        ornith = 'serviciu Ollama accesibil; modelul Ornith nu este confirmat încă'
    else:
        ornith = 'runtime Ornith neconfirmat recent sau inaccesibil'
    if 'OLLAMA_LOCAL' in busy:
        ornith += '; runtime local ocupat sau încercare nerezolvată'
    add('ORNITH', ornith + '; ultima rezervă; calificarea pentru mandat nu este demonstrată')
    lines.append('Ordine operațională: Codex → OpenCode → Ornith. Mandatele cu restricții explicite păstrează lista de executori autorizați.')
    lines.append('Nu am pornit executori, nu am consumat inferență și nu am executat teste. '
                 'Disponibilitatea observată nu demonstrează calificarea pentru o sarcină sau model. '
                 'Coordonatorul poate emite mandate compatibile sau cere o verificare explicită.')
    return '\n'.join(lines)


def _label(value):
    value = str(value or '')
    return value if re.fullmatch(r'[A-Za-z0-9_.:-]{1,100}', value) else 'UNKNOWN'


def operational_report(backend, kinds, now=None):
    """Read-only facts for the requested categories, from the existing registry."""
    from nexus_governance import ACTIVE_STATES
    now = time.time() if now is None else float(now)
    kinds = set(kinds) & REQUEST_TYPES
    if kinds == {'executor_status'}:
        return availability_report(backend, now)
    store, ap = backend.store, backend.autopilot
    with ap._lock:
        enabled = ap.enabled
        pending = dict(ap.pending_report or {})
        complete = ap.roadmap_completed
    with store._lock:
        rows = store.list_missions(include_local_chat=False)
        held = [m for m in rows if store.report_held(m) and m['state'] != 'REPORTED']
        try:
            receipt = json.loads(store.get_setting('coordinator_last_receipt', '{}'))
            if not isinstance(receipt, dict):
                receipt = {}
        except (ValueError, TypeError):
            receipt = {}
        rotations = []
        for key, raw in store.db.execute("SELECT key,value FROM settings WHERE key LIKE 'chat_handover:%'").fetchall():
            try:
                record = json.loads(raw)
                if isinstance(record, dict):
                    rotations.append((key.removeprefix('chat_handover:'), record))
            except (TypeError, ValueError):
                continue
        deferred = []
        for key, raw in store.db.execute("SELECT key,value FROM settings WHERE key LIKE 'deferred_report:%'").fetchall():
            rid = key.removeprefix('deferred_report:')
            if store.get_setting('report_reply:' + rid):
                continue
            try:
                record = json.loads(raw)
                if isinstance(record, dict):
                    deferred.append((rid, record))
            except (TypeError, ValueError):
                continue
    ids = {m['id'] for m in rows}
    missing = [mid for mid in receipt.get('pending_missing', []) or [] if isinstance(mid, str) and mid not in ids]
    active = [m for m in rows if m['state'] in ACTIVE_STATES]
    unresolved = [m for m in rows if m['state'] in ('UNCERTAIN', 'FAILED', 'BLOCKED', 'CANCELLED')]
    ready = [m for m in rows if m['state'] == 'RESULT_READY']
    def mission_line(m):
        return ' / '.join(_label(m.get(k)) for k in ('id', 'agent', 'state'))
    def show(lines, name, items):
        lines.append(name + ' (' + str(len(items)) + '):')
        lines.extend('- ' + x for x in items[:40])
        if len(items) > 40:
            lines.append('... încă ' + str(len(items)-40) + '; lista este parțială.')
    lines = ['Răspuns direct NEXUS — situație operațională, fără mandat nou.',
             'Snapshot: ' + time.strftime('%Y-%m-%d %H:%M:%S %z', time.localtime(now))]
    if 'executor_status' in kinds:
        lines.append(availability_report(backend, now))
    if kinds & {'mission_status', 'progress_status'}:
        show(lines, 'Misiuni active', [mission_line(m) for m in active])
        show(lines, 'Incidente locale (nu reprezintă verdictul Coordonatorului)', [mission_line(m) for m in unresolved])
        show(lines, 'ID-uri indicate restante, absente local', [_label(mid) for mid in missing])
    if kinds & {'report_status', 'progress_status'}:
        show(lines, 'Rezultate pregătite local', [mission_line(m) for m in ready])
        show(lines, 'Rezultate cu raport reținut', [mission_line(m) for m in held])
        show(lines, 'Rapoarte amânate fără receipt original', [
            _label(rid) + ' / ' + ', '.join(_label(mid) for mid in r.get('mission_ids', []) or [])
            for rid, r in deferred])
        lines.append('Raport curent: ' + (_label(pending.get('id')) if pending else 'niciunul'))
    if 'conversation_status' in kinds:
        bridge = backend.bridge
        with bridge._trace_lock:
            polls = dict(bridge.tab_polls)
        roles = set(backend.desk.mapping()) | {role for role, _ in rotations}
        rotation_map = dict(rotations)
        status = []
        for role in sorted(roles):
            poll = polls.get(role, {})
            handover = rotation_map.get(role, {})
            try:
                fresh = 0 <= now - float(poll.get('ts', 0)) <= 30
            except (TypeError, ValueError):
                fresh = False
            if handover and not handover.get('done'):
                state = 'limită chat / transfer de identitate nefinalizat'
            elif fresh:
                state = 'poll recent / ' + _label(poll.get('stage'))
            else:
                state = 'fără poll recent / stare necunoscută'
            status.append(_label(role) + ': ' + state)
        show(lines, 'Conversații', status)
    if 'progress_status' in kinds:
        lines.append('Autopilot: ' + ('ON' if enabled else 'OFF') +
                     '; indicator roadmap local: ' + ('COMPLET' if complete else 'nefinalizat'))
        lines.append('Ultima decizie locală: ' + _label(receipt.get('outcome')))
        if pending:
            lines.append('Canalul de raportare este ocupat; nu implică oprirea tuturor workerilor.')
        if active:
            lines.append('Există activități active; eligibilitatea și dependențele se verifică prin fluxul normal.')
        else:
            lines.append('Nu există mandate active locale. Coordonatorul trebuie să confirme închiderea sau să emită activități independente eligibile.')
    lines.append('Nu am executat misiuni, teste, inferență sau modificări. Starea necunoscută nu înseamnă disponibilitate. '
                 'Deciziile și mandatele rămân la Coordonator.')
    return '\n'.join(lines)
