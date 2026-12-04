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

def contains_secret(raw,values):
    if not isinstance(raw,bytes):raise TypeError('Expected output bytes')
    for value in values:
        if not value:continue
        encoded=value.encode('utf-8')
        for pattern in {encoded,json.dumps(value,ensure_ascii=True)[1:-1].encode(),
                        quote(value,safe='').encode(),base64.b64encode(encoded)}:
            if pattern and pattern in raw:return True
    return False

def permitted(raw,extra=()):
    try:return not contains_secret(raw,known_secrets()|set(extra))
    except Exception:return False
