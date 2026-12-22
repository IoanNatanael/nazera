"""NX-224: Compact advisory pre-decision brief for the GPT Coordinator.

Strictly advisory-only:
- Reads verified state from ResourceRegistry and config/executor_capabilities.json.
- Reads sanitized synthetic snapshots from nexus_semantic_memory (MemoryReader, read-only).
- Optionally queries Gemini Decision 2 when explicitly enabled; fails closed to
  deterministic capability-based advice and never grants execution authority.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import time
import urllib.request as web

from nexus_provider_transport import Direct
from nexus_redaction import redact_secrets

CAPABILITIES_PATH = Path(__file__).resolve().parent / 'config' / 'executor_capabilities.json'
DECISION2_ENDPOINT = 'https://generativelanguage.googleapis.com/v1beta/models/gemini-decision-2:generateContent'


def load_capabilities(path: Path | None = None) -> dict:
    target = Path(path) if path is not None else CAPABILITIES_PATH
    if not target.is_file():
        return {}
    try:
        data = json.loads(target.read_text(encoding='utf-8'))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def summarize_resources(registry) -> list[dict]:
    """Return compact, verified resource rows without inventing quota percentages."""
    if registry is None:
        return []
    rows = []
    snap = None
    if hasattr(registry, 'snapshot'):
        try:
            snap = registry.snapshot()
        except Exception:
            snap = None
    if isinstance(snap, dict):
        for name in ('CODEX_1', 'CODEX_2', 'OPENCODE', 'ANTIGRAVITY', 'ORNITH'):
            entry = snap.get(name)
            if not isinstance(entry, dict):
                continue
            status = str(entry.get('status') or entry.get('state') or 'UNKNOWN').upper()
            pct = entry.get('remaining_pct')
            rows.append({
                'executor': name,
                'status': status,
                'remaining_pct': int(pct) if isinstance(pct, (int, float)) else None,
            })
        if rows:
            return rows

    if hasattr(registry, 'codex_profile'):
        for ex in ('CODEX_1', 'CODEX_2'):
            try:
                prof = registry.codex_profile(ex)
            except Exception:
                continue
            if not prof.get('configured'):
                rows.append({'executor': ex, 'status': 'UNCONFIGURED', 'remaining_pct': None})
            elif not prof.get('identity_verified'):
                rows.append({'executor': ex, 'status': 'UNVERIFIED', 'remaining_pct': None})
            else:
                rows.append({'executor': ex, 'status': 'READY', 'remaining_pct': None})
    return rows


def query_relevant_memory(
    memory_dir: str | Path | None,
    query_text: str,
    *,
    approved_digest: str | None = None,
    scope: str = 'nexus',
    as_of: str | None = None,
    max_items: int = 2,
) -> list[dict]:
    """Query nexus_semantic_memory.MemoryReader read-only. Never mutates storage or grants authority."""
    if not memory_dir or not query_text or not approved_digest:
        return []
    if not isinstance(memory_dir, (str, Path)):
        return []
    path = Path(memory_dir)
    if not path.is_dir():
        return []
    stamp = as_of or time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
    try:
        from nexus_semantic_memory import MemoryReader, SyntheticEmbedding
        reader = MemoryReader(path, approved_digest=str(approved_digest).strip())
        res = reader.search(
            query_text,
            scope=scope,
            as_of=stamp,
            mode='hybrid',
            limit=max(1, int(max_items)),
            backend=SyntheticEmbedding(),
        )
        hits = res.get('hits', []) if isinstance(res, dict) else []
    except Exception:
        return []
    out = []
    for item in hits[:max_items]:
        if not isinstance(item, dict):
            continue
        rec = item.get('record') if isinstance(item.get('record'), dict) else item
        text = redact_secrets(str(rec.get('text') or rec.get('claim') or '')).strip()
        if not text:
            continue
        out.append({
            'id': str(rec.get('id') or ''),
            'text': text[:180],
            'advisory_only': True,
        })
    return out


class GeminiDecision2Adapter:
    """Advisory-only mission classifier / executor recommender."""

    def __init__(self, *, enabled: bool = False, timeout_s: float = 4.0, transport=None):
        self.enabled = bool(enabled)
        self.timeout_s = float(timeout_s)
        self.transport = transport

    def advise(self, summary: str, resources: list[dict], capabilities: dict | None = None,
               *, requires_git: bool = True) -> dict:
        caps = capabilities if capabilities is not None else load_capabilities()
        fallback = self._deterministic_advice(resources, caps, requires_git=requires_git)
        if not self.enabled:
            return fallback
        api_key = os.environ.get('GEMINI_API_KEY', '').strip()
        if not api_key and self.transport is None:
            return fallback
        clean_summary = redact_secrets(str(summary or '')).strip()[:500]
        if not clean_summary:
            return fallback
        payload = {
            'contents': [{
                'role': 'user',
                'parts': [{
                    'text': (
                        'Classify complexity (low/medium/high) and recommend one executor from '
                        f'{sorted(caps.keys()) or ["CODEX_1", "OPENCODE", "ANTIGRAVITY", "ORNITH"]} '
                        'as strict JSON {"complexity": "...", "recommended_executor": "...", "reason": "..."}. '
                        f'Task summary: {clean_summary}'
                    )
                }]
            }],
            'generationConfig': {'temperature': 0.0, 'maxOutputTokens': 128},
        }
        try:
            raw = self.transport(payload) if self.transport is not None else self._post_json(api_key, payload)
            parsed = self._parse_response(raw, caps, fallback)
            parsed['advisory_only'] = True
            return parsed
        except Exception:
            return fallback

    def _post_json(self, api_key: str, payload: dict) -> dict:
        body = json.dumps(payload, ensure_ascii=False).encode('utf-8')
        req = web.Request(
            DECISION2_ENDPOINT,
            data=body,
            headers={'Content-Type': 'application/json', 'x-goog-api-key': api_key},
        )
        with web.build_opener(web.ProxyHandler({}), Direct()).open(req, timeout=self.timeout_s) as res:
            return json.loads(res.read(65536).decode('utf-8', errors='replace'))

    @staticmethod
    def _parse_response(raw: dict, caps: dict, fallback: dict) -> dict:
        if not isinstance(raw, dict):
            return fallback
        text = ''
        cands = raw.get('candidates')
        if isinstance(cands, list) and cands:
            parts = ((cands[0] or {}).get('content') or {}).get('parts') or []
            if parts and isinstance(parts[0], dict):
                text = str(parts[0].get('text') or '')
        if not text and isinstance(raw.get('complexity'), str):
            data = raw
        else:
            start, end = text.find('{'), text.rfind('}')
            if start < 0 or end <= start:
                return fallback
            data = json.loads(text[start:end + 1])
        complexity = str(data.get('complexity') or fallback['complexity']).lower()
        if complexity not in ('low', 'medium', 'high'):
            complexity = fallback['complexity']
        rec = str(data.get('recommended_executor') or fallback['recommended_executor']).upper()
        if caps and rec not in caps:
            rec = fallback['recommended_executor']
        reason = redact_secrets(str(data.get('reason') or fallback['reason']))[:140]
        return {
            'complexity': complexity,
            'recommended_executor': rec,
            'reason': reason,
            'source': 'decision_2',
            'advisory_only': True,
        }

    @staticmethod
    def _deterministic_advice(resources: list[dict], caps: dict, *, requires_git: bool = True) -> dict:
        ready = {r['executor'] for r in resources if r.get('status') in ('READY', 'OK', 'AVAILABLE')}
        order = ('CODEX_1', 'CODEX_2', 'OPENCODE', 'ANTIGRAVITY', 'ORNITH')
        chosen = 'CODEX_1'
        for name in order:
            spec = caps.get(name, {})
            if requires_git and caps and not spec.get('supports_git', name in ('CODEX_1', 'CODEX_2', 'OPENCODE')):
                continue
            if not ready or name in ready:
                chosen = name
                break
        return {
            'complexity': 'medium',
            'recommended_executor': chosen,
            'reason': 'Deterministic capability & readiness fallback (advisory only).',
            'source': 'capability_fallback',
            'advisory_only': True,
        }


def build_coordinator_predecision_brief(ap, *, topic: str = '', max_chars: int = 600) -> str:
    """Build compact pre-decision brief for SYNC messages. Never raises or mutates state."""
    registry = getattr(ap, 'resource_registry', None)
    store = getattr(ap, 'store', None)
    if registry is None:
        return ''
    resources = summarize_resources(registry)
    if not resources:
        return ''

    res_parts = []
    for r in resources:
        if r.get('remaining_pct') is not None:
            res_parts.append(f"{r['executor']}:{r['remaining_pct']}%")
        else:
            res_parts.append(f"{r['executor']}:{r['status']}")

    lines = ['[NEXUS Advisory Brief · non-authoritative]', 'Resurse: ' + ', '.join(res_parts)]

    getter = getattr(store, 'get_setting', None)
    def _setting(key: str, default: str = '') -> str:
        if not callable(getter):
            return default
        try:
            val = getter(key, default)
            return str(val) if val is not None else default
        except Exception:
            return default

    mem_dir = _setting('semantic_memory_dir', '')
    mem_digest = _setting('semantic_memory_digest', '')
    mem_hits = query_relevant_memory(mem_dir, topic or 'continuity', approved_digest=mem_digest)
    if mem_hits:
        lines.append('Memorie: ' + '; '.join(f"{h['id']}: {h['text']}" for h in mem_hits))

    enabled = (
        _setting('decision2_advisory', '0') == '1'
        or os.environ.get('NEXUS_DECISION2_ADVISORY') == '1'
    )
    adv = GeminiDecision2Adapter(enabled=enabled).advise(topic or 'continuity', resources)
    lines.append(
        f"Recomandare ({adv['source']}): complexitate={adv['complexity']}, "
        f"executor={adv['recommended_executor']}."
    )
    brief = '\n'.join(lines)
    return brief[:max_chars]
