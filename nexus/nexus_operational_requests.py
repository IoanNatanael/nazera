"""Read-only operational requests from the Coordinator, separate from mandates."""
import json
import re
import time
import unicodedata


def _fold(text):
    return ''.join(c for c in unicodedata.normalize('NFKD', text.lower())
                   if not unicodedata.combining(c))


def executor_availability_request(text):
    """Recognize requests for local executor status, not prompts inside missions."""
    if not isinstance(text, str):
        return False
    value = text.strip()
    if any(c in value for c in ('{', '}', '```')):
        try:
            if value.startswith('```'):
                value = re.sub(r'^\x60{3}(?:json)?\s*|\s*\x60{3}$', '', value, flags=re.I)
            obj = json.loads(value)
        except (ValueError, TypeError):
            return False
        if not isinstance(obj, dict):
            return False
        parts = []
        for key in ('nexus_request', 'reason', 'blocker', 'next_mission'):
            field = obj.get(key)
            if isinstance(field, str):
                parts.append(field)
            elif isinstance(field, dict):
                parts.extend(field.get(k, '') for k in ('required_action', 'objective', 'request')
                             if isinstance(field.get(k), str))
        value = '\n'.join(parts)
    folded = _fold(value)
    target = re.search(r'\b(?:executor\w*|executant\w*|agent\w*|codex|ollama|nemotron|opencode|ornith)\b', folded)
    availability = re.search(r'\b(?:disponibil\w*|eligibil\w*|cota|buget\w*|readiness|availability|available|quota|status|starea)\b', folded)
    request = re.search(r'\b(?:raport\w*|verific\w*|confirm\w*|spune\w*|precizeaz\w*|comunic\w*|indica\w*|transmit\w*|furnizeaz\w*|lista|report|check|confirm|list|tell|which|what)\b', folded)
    return bool(target and availability and (request or '?' in folded or re.search(r'\b(?:ce|care)\s+(?:agent|executor|executant)\w*', folded)))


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

    if backend.primary_provider() != 'ollama' and not backend.local_fallback_allowed():
        ollama = 'rută nepermisă de politica actuală'
    else:
        health = getattr(backend, '_ollama_health', None)
        seconds = age(health[1]) if health else None
        if seconds is None or seconds > 120:
            ollama = 'starea serviciului neconfirmată recent'
        else:
            ollama = ('serviciu accesibil' if health[0] else 'serviciu inaccesibil') + ' (observație %ss)' % seconds
    add('OLLAMA_LOCAL', ollama)
    health = getattr(backend, '_ornith_health', None)
    seconds = age(health[1]) if health else None
    add('ORNITH', ('runtime accesibil' if health[0] else 'runtime inaccesibil') +
        ' (observație %ss; nu echivalează cu executor calificat)' % seconds
        if seconds is not None and seconds <= 120 else 'runtime neconfirmat recent; calificare nedemonstrată aici')

    nemo = getattr(backend, '_nemotron_status_cache', None)
    nemo_age = time.monotonic() - getattr(backend, '_nemotron_status_cache_at', 0)
    if not nemo or not 0 <= nemo_age <= 60:
        add('NEMOTRON', 'stare runtime neconfirmată recent')
    elif nemo.get('authorization_error'):
        add('NEMOTRON', 'blocat de politica de autorizare')
    elif not nemo.get('configured'):
        add('NEMOTRON', 'configurație incompletă')
    elif nemo.get('connected'):
        add('NEMOTRON', 'gateway accesibil conform observației recente; cotă/model neconfirmate aici')
    else:
        add('NEMOTRON', 'configurat; gateway neconfirmat accesibil')
    add('OPENCODE', 'disponibilitate și cotă neconfirmate din acest snapshot')
    lines.append('Nu am pornit executori, nu am consumat inferență și nu am executat teste. '
                 'Disponibilitatea observată nu demonstrează calificarea pentru o sarcină sau model. '
                 'Coordonatorul poate emite mandate compatibile sau cere o verificare explicită.')
    return '\n'.join(lines)
