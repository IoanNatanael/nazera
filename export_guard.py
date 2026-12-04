"""Fail-closed output boundary for exact known credentials.

No semantic PII detection or archive decompression. Preserve the byte identity
of approved artifacts by refusing export instead of silently rewriting them.
"""
import base64
import json
import os
from urllib.parse import quote

def known_secrets():
    import gemini_api as g
    import external_providers as xp
    values=[g.KEY,*xp.SESSION.values()]
    values.extend(os.environ.get(k,'') for k in (
        'GEMINI_API_KEY','GOOGLE_API_KEY','GROQ_API_KEY','NVIDIA_API_KEY',
        'OPENROUTER_API_KEY','COHERE_API_KEY','CLOUDFLARE_API_TOKEN',
        'OPENAI_API_KEY','ANTHROPIC_API_KEY','HF_TOKEN','GITHUB_TOKEN'))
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
                       base64.urlsafe_b64encode(encoded),value.encode('utf-16-le'),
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
