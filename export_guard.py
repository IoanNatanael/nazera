"""Fail-closed output boundary for exact known credentials.

No semantic PII detection or archive decompression. Preserve the byte identity
of approved artifacts by refusing export instead of silently rewriting them.
"""
import base64
import json
import os
from restricted_policy import OFFLINE_DEMO
from urllib.parse import quote

_SESSION_SECRETS=set()
_REHEARSAL=None

def register_secret(value):
    if not isinstance(value,str) or not value:raise ValueError('Invalid secret')
    _SESSION_SECRETS.add(value)

def known_secrets():
    import sys
    fixture=sys.modules.get("project_file_import_rehearsal_fixture")
    if _REHEARSAL is not None or (fixture is not None and fixture._ATTEMPTED):
        if _REHEARSAL is None:raise PermissionError("Rehearsal HOLD")
        plan,owned,boundary=_REHEARSAL
        if (not fixture.bootstrap_current(plan,owned) or getattr(checked_text,'__self__',None) is not boundary
                or getattr(checked_text,'__func__',None) is not type(boundary).checked_text):
            raise PermissionError("Rehearsal HOLD")
        return set(_SESSION_SECRETS)|{"SENSITIVE_FIXTURE_SENTINEL","SYNTHETIC_KNOWN_SECRET"}
    import gemini_api as g
    import external_providers as xp
    values=[g.KEY,*xp.SESSION.values(),*_SESSION_SECRETS]
    # Gemini restore reports an unreadable DPAPI record as a warning. A
    # scanner must not interpret that warning as absence of credentials.
    if OFFLINE_DEMO:
        # Refuse even empty stores or dangling links. Never open a registry.
        from storage_paths import user_data_root
        for name in ('gemini.json','providers'):
            try:(user_data_root()/name).lstat()
            except FileNotFoundError:continue
            raise PermissionError('Unexpected offline credential store')
    else:
        import credentials
        stored=credentials.load()
        if stored is not None:values.append(stored[0])
    values.extend(os.environ.get(k,'') for k in (
        'GEMINI_API_KEY','GOOGLE_API_KEY','GROQ_API_KEY','NVIDIA_API_KEY','NVIDIA_NIM_API_KEY',
        'OPENROUTER_API_KEY','COHERE_API_KEY','CLOUDFLARE_API_TOKEN',
        'OPENAI_API_KEY','ANTHROPIC_API_KEY','HF_TOKEN','GITHUB_TOKEN'))
    if not OFFLINE_DEMO:
        with xp.db() as c:
            for provider in xp.PROVIDERS:
                values.append(xp.secret(provider,xp.read(c,provider)))
    return {x for x in values if isinstance(x,str) and x}

def patterns(values):
    result=set()
    for value in values:
        if not isinstance(value,str) or not value:continue
        encoded=value.encode('utf-8')
        result.update((encoded,json.dumps(value,ensure_ascii=True)[1:-1].encode(),
                       quote(value,safe='').encode(),base64.b64encode(encoded),
                       base64.urlsafe_b64encode(encoded),base64.b64encode(encoded).rstrip(b'='),
                       base64.urlsafe_b64encode(encoded).rstrip(b'='),value.encode('utf-16-le'),
                       value.encode('utf-16-be')))
    return sorted((x for x in result if x),key=len,reverse=True)

def contains_secret(raw,values):
    if not isinstance(raw,bytes):raise TypeError('Expected output bytes')
    return any(pattern in raw for pattern in patterns(values))

def permitted(raw,extra=()):
    try:return not contains_secret(raw,known_secrets()|set(extra))
    except Exception:return False

def checked_text(text):
    if not isinstance(text,str) or not permitted(text.encode('utf-8')):
        raise PermissionError('Export blocked: known credential or registry unavailable')
    return text

def checked_record(value):
    encoded=json.dumps(value,ensure_ascii=False,allow_nan=False)
    checked_text(encoded)
    return encoded

def checked_bytes(raw):
    if not permitted(raw):raise PermissionError('Output blocked: known credential or registry unavailable')
    return raw

def diagnostic(text):
    """Sanitize diagnostic text, never emit original content on registry failure."""
    try:
        values=known_secrets()
        raw=str(text).encode('utf-8',errors='replace')
        for pattern in patterns(values):
            raw=raw.replace(pattern,b'[REDACTED]')
        if contains_secret(raw,values):return '[diagnostic withheld]'
        return raw.decode('utf-8',errors='replace')
    except Exception:return '[diagnostic withheld]'

def downloadable(name,raw,extra=()):
    """Opaque/compound formats are withheld until a content-aware scanner exists."""
    from pathlib import Path
    if Path(name).suffix.lower() not in ('.txt','.md','.csv','.json'):
        return False
    try:raw.decode('utf-8',errors='strict')
    except (UnicodeError,AttributeError):return False
    return permitted(raw,extra) and permitted(name.encode('utf-8'),extra)


def software_fixture_downloadable(capture,name,raw,*,current):
    """Two exact reviewed .py attachments in an explicitly bound fixture only.

    The generic downloadable() policy remains unchanged; no path, caller
    extension or arbitrary executable is accepted.
    """
    from project_mission_software_http import export_scope
    extra=export_scope(capture,name,raw,current)
    if extra is None:return False
    try:
        raw.decode('utf-8',errors='strict')
        if name in ('validator.py','test_validator.py'):
            return permitted(raw,extra=extra) and permitted(name.encode('utf-8'),extra=extra)
        return name in ('README.md','verification.json') and downloadable(name,raw,extra=extra)
    except (UnicodeError,AttributeError,TypeError,ValueError):return False


def _arm_operator_rehearsal(plan,owned,boundary):
    global _REHEARSAL,checked_text
    import project_file_import_rehearsal_fixture as fixture
    from project_memory_scope import FixtureExportBoundary
    if (_REHEARSAL is not None or type(boundary) is not FixtureExportBoundary
            or not fixture.bootstrap_current(plan,owned) or boundary is not owned.boundary):
        raise PermissionError("Rehearsal HOLD")
    _REHEARSAL=(plan,owned,boundary)
    checked_text=boundary.checked_text
