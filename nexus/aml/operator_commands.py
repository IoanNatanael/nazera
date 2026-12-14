"""Recognize a small explicit desktop command grammar; never infer authority from prose."""
import re
import unicodedata


_COORD_ASK_RE = re.compile(
    r'^(?:poti\s+)?(?:sa\s+)?'
    r'(?:intreaba|verifica|notifica|trimite(?:\s+mesaj)?(?:\s+catre|\s+la)?|ask|ping|nudge)'
    r'\s+(?:catre\s+|la\s+)?(?:coordonator(?:ul)?|coordinator)'
    r'(?:\s+sa\s+(?:il\s+)?intrebi)?[.?!]?$'
)

_SWITCH_EXEC_RE = re.compile(
    r'^(?:schimba|treci|seteaza|muta)\s+(?:executantul\s+)?(?:pe|la)\s+(codex|ollama)(?:\s+local)?[.!]?$'
)

_INTERVENE_RE = re.compile(
    r'^(?:intervine|schimba|redirectioneaza)\s+(?:la\s+|pe\s+)?([a-z0-9][a-z0-9_-]{0,63})\s*:\s*(.+)$',
    re.DOTALL,
)

_COORD_MSG_RE = re.compile(
    r'^(?:spune|zi|trimite|transmite)\s+(?:catre\s+|la\s+)?(?:coordonator(?:ului|ul)?|coordinator)\s*:\s*(.+)$',
    re.DOTALL,
)


def parse_command(text):
    if not isinstance(text, str) or not text.strip():
        return None
    raw = text.strip()
    norm_full = ''.join(c for c in unicodedata.normalize('NFD', raw.lower()) if unicodedata.category(c) != 'Mn')

    # Explicit colon-delimited directives (allow longer payload up to 1200 chars)
    if len(raw) <= 1200:
        m_iv = _INTERVENE_RE.fullmatch(norm_full)
        if m_iv:
            mid = m_iv.group(1)
            payload = raw.split(':', 1)[1].strip()
            if payload:
                return 'INTERVENE', f'{mid}|{payload}'
        m_cm = _COORD_MSG_RE.fullmatch(norm_full)
        if m_cm:
            payload = raw.split(':', 1)[1].strip()
            if payload:
                return 'MESSAGE_COORDINATOR', payload

    if len(raw) > 160:
        return None
    norm = re.sub(r'\s+', ' ', norm_full).strip()
    if re.fullmatch(r"(?:stare auto[- ]?reparare|status self[- ]?heal|stare sistem|diagnostic infrastructura)[.?!]?", norm):
        return "SELF_HEAL_STATUS", ""
    if _COORD_ASK_RE.fullmatch(norm):
        return 'ASK_COORDINATOR', ''
    m_sw = _SWITCH_EXEC_RE.fullmatch(norm)
    if m_sw:
        return 'SWITCH_EXECUTOR', m_sw.group(1)
    match = re.fullmatch(r'(stop|opreste|pauza|pune in pauza|reia|elibereaza|escaladeaza|inspecteaza|verifica)(?:\s+doar)?(?:\s+misiunea)?\s+([a-z0-9][a-z0-9_-]{0,63})[.!]?', norm)
    if not match:
        return None
    command, mid = match.groups()
    action = {'stop':'STOP','opreste':'STOP','pauza':'HOLD','pune in pauza':'HOLD','reia':'RELEASE','elibereaza':'RELEASE','escaladeaza':'ESCALATE','inspecteaza':'INSPECT','verifica':'INSPECT'}[command]
    return action, mid
