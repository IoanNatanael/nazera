import re
from typing import Any


_SECRET_PATTERNS = (
    (re.compile(r'(?i)(bearer\s+)[A-Za-z0-9._\-]{12,}'), r'\1[REDACTED]'),
    (re.compile(r'\bsk-[A-Za-z0-9_\-]{12,}'), '[REDACTED_OPENAI_KEY]'),
    (re.compile(r'\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{12,}'), '[REDACTED_GH_TOKEN]'),
    (re.compile(r'\bAIza[0-9A-Za-z\-_]{16,}'), '[REDACTED_GOOGLE_KEY]'),
    (re.compile(r'(?i)\b((?:set-)?cookie|authorization|x-api-key)\s*:\s*[^\r\n]+'), r'\1: [REDACTED]'),
    (re.compile(r'(?i)(?:\b|_)(password|passwd|api[_-]?key|access[_-]?token|refresh[_-]?token|secret[_-]?key|session[_-]?token)\s*([=:])\s*["\']?[^\s"\';,]{4,}["\']?'), r'\1\2[REDACTED]'),
)


def redact_secrets(text: str) -> str:
    """Redact credentials, tokens, cookies, and API keys before persistence or export."""
    out = str(text or '')
    for pattern, replacement in _SECRET_PATTERNS:
        out = pattern.sub(replacement, out)
    return out


def redact_obj(obj: Any) -> Any:
    if isinstance(obj, str):
        return redact_secrets(obj)
    if isinstance(obj, list):
        return [redact_obj(item) for item in obj]
    if isinstance(obj, dict):
        redacted = {}
        for key, value in obj.items():
            lowered = str(key).lower()
            if any(part in lowered for part in ('password', 'secret', 'cookie', 'api_key', 'token', 'authorization')):
                redacted[key] = '[REDACTED]' if value else value
            else:
                redacted[key] = redact_obj(value)
        return redacted
    return obj
