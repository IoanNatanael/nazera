"""Pure-Python helpers for unified Operational Center, Actionable Diagnostics & Simplified Settings."""

from __future__ import annotations

import hashlib
import json
import re
import time
import unicodedata
from typing import Any

from nexus_redaction import redact_secrets

EXECUTOR_PRESETS: tuple[tuple[str, str, str, str], ...] = (
    # (preset_key, display_label, primary_provider, codex_mode)
    ("codex", "Codex CLI — Principal (recomandat pentru autonomie)", "codex", "primary"),
    ("ollama", "Ollama Local — Principal (Codex secundar)", "ollama", "secondary"),
    ("ollama_only", "Doar Ollama Local (Codex dezactivat)", "ollama", "disabled"),
)

SANDBOX_OPTIONS: tuple[tuple[str, str], ...] = (
    ("full-pc", "Acces complet PC (full-pc — toate folderele + comenzi shell)"),
    ("workspace-write", "Doar folderul proiectului (workspace-write — scriere izolată)"),
    ("read-only", "Doar citire proiect (read-only — fără modificări)"),
    ("danger-full-access", "Acces complet fără restricții (danger-full-access)"),
)


def resolve_executor_preset(primary_provider: str, codex_mode: str) -> str:
    """Map legacy split settings (primary_provider + codex_mode) to one unambiguous preset."""
    pp = str(primary_provider or "").strip().lower()
    cm = str(codex_mode or "").strip().lower()
    if cm == "disabled":
        return "ollama_only"
    if pp == "codex" or cm == "primary":
        return "codex"
    return "ollama"


def apply_executor_preset(preset_key: str) -> tuple[str, str]:
    """Return synchronized (primary_provider, codex_mode) for the chosen single preset."""
    key = str(preset_key or "").strip().lower()
    for p_key, _lbl, pp, cm in EXECUTOR_PRESETS:
        if p_key == key:
            return pp, cm
    return "ollama", "secondary"


def sandbox_label_for(code: str) -> str:
    c = str(code or "workspace-write").strip()
    for k, lbl in SANDBOX_OPTIONS:
        if k == c:
            return lbl
    return c


def deferred_reply_provenance(response, digest, report_origin, reply_origin, mapped_url):
    """Local provenance only. A matching mapping is not proof of receipt."""
    def norm(value):
        return value.split('?')[0].split('#')[0].rstrip('/') if isinstance(value, str) else ''
    original, saved, current = map(norm, (report_origin, reply_origin, mapped_url))
    intact = isinstance(response, str) and bool(response) and hashlib.sha256(response.encode('utf-8')).hexdigest() == digest
    if not intact:
        state, detail = 'INVALID_HASH', 'Textul conservat nu corespunde hash-ului.'
    elif not original:
        state, detail = 'NO_REPORT_ORIGIN', 'Originea raportului nu este înregistrată.'
    elif not current or original != current:
        state, detail = 'MAPPING_CHANGED', 'Conversația asociată acum diferă de originea raportului.'
    elif saved and saved != original:
        state, detail = 'ORIGIN_CONFLICT', 'Originea răspunsului diferă de cea a raportului.'
    elif not saved:
        state, detail = 'MANUAL_REVIEW', 'Originea răspunsului lipsește; verificarea explicită a turei este necesară.'
    else:
        state, detail = 'CONSISTENT', 'Origini locale concordante; verifică tura înainte de confirmare.'
    return {'provenance_state': state, 'provenance_detail': detail,
            'report_origin': original, 'reply_origin': saved, 'mapped_url': current,
            'can_review': state in ('MANUAL_REVIEW', 'CONSISTENT'),
            'conversation_url': current if state in ('MANUAL_REVIEW', 'CONSISTENT') else ''}


def dismiss_deferred_reply(store: Any, report_id: str, response_hash: str) -> bool:
    """Safely archive a deferred reply so it no longer triggers alerts, without faking ACK or deleting audit data."""
    rid = str(report_id or "").strip()
    digest = str(response_hash or "").strip()
    if not rid or not digest:
        return False
    src_key = f"deferred_reply:{rid}:{digest}"
    dst_key = f"dismissed_deferred_reply:{rid}:{digest}"
    with store._lock, store.db:
        store.db.execute("BEGIN IMMEDIATE")
        row = store.db.execute("SELECT value FROM settings WHERE key=?", (src_key,)).fetchone()
        if not row or store.get_setting('report_reply:' + rid) is not None:
            return False
        raw_val = row["value"] if isinstance(row, dict) or hasattr(row, "keys") else row[0]
        if not isinstance(raw_val, str) or hashlib.sha256(raw_val.encode('utf-8')).hexdigest() != digest:
            return False
        archived = store.db.execute("SELECT value FROM settings WHERE key=?", (dst_key,)).fetchone()
        if archived is not None and archived[0] != raw_val:
            return False  # Preserve both copies if the archive conflicts.
        if archived is None:
            store.db.execute("INSERT INTO settings(key,value) VALUES(?,?)", (dst_key, raw_val))
        store.db.execute("DELETE FROM settings WHERE key=?", (src_key,))
        store.db.execute(
            "INSERT INTO events(at,mission,event,detail) VALUES(?,?,?,?)",
            (time.time(), None, "DEFERRED_REPLY_DISMISSED", f"{rid}: răspuns tardiv ignorat de operator (păstrat în arhiva internă)."),
        )
    return True


def _archived_review_identity(report_id: str, digest: str) -> bool:
    return (isinstance(report_id, str) and bool(report_id.strip())
            and ':' not in report_id and isinstance(digest, str)
            and len(digest) == 64 and all(c in '0123456789abcdef' for c in digest))


def _archived_review_available(store, report_id, digest, text):
    if not _archived_review_identity(report_id, digest) or not isinstance(text, str) or not text:
        return False
    if hashlib.sha256(text.encode('utf-8')).hexdigest() != digest:
        return False
    if store.get_setting('report_reply:' + report_id) is not None:
        return False
    try:
        report = json.loads(store.get_setting('deferred_report:' + report_id) or '')
    except (ValueError, TypeError):
        return False
    return (isinstance(report, dict) and report.get('id') == report_id
            and isinstance(report.get('mission_ids'), list) and bool(report['mission_ids'])
            and all(isinstance(mid, str) and mid for mid in report['mission_ids']))


def archived_replies_for_review(store):
    """List only local archived evidence eligible to reopen for manual review.

    Never remove the archive marker: existing automatic reconciliation guards
    must continue to recognize the earlier dismissal.
    """
    prefix = 'dismissed_deferred_reply:'
    with store._lock:
        rows = store.db.execute(
            'SELECT key,value FROM settings WHERE substr(key,1,?)=? ORDER BY key',
            (len(prefix), prefix)).fetchall()
        result = []
        for row in rows:
            parts = row['key'][len(prefix):].rsplit(':', 1)
            if len(parts) != 2:
                continue
            rid, digest = parts
            if not _archived_review_available(store, rid, digest, row['value']):
                continue
            if store.get_setting(f'deferred_reply:{rid}:{digest}') is not None:
                continue
            result.append({'report_id': rid, 'response_hash': digest})
        return result


def reopen_archived_reply(store, report_id: str, response_hash: str) -> bool:
    """Copy intact archived evidence back to manual review; no ACK or dispatch."""
    if not _archived_review_identity(report_id, response_hash):
        return False
    src = f'dismissed_deferred_reply:{report_id}:{response_hash}'
    dst = f'deferred_reply:{report_id}:{response_hash}'
    with store._lock, store.db:
        store.db.execute('BEGIN IMMEDIATE')
        text = store.get_setting(src)
        if not _archived_review_available(store, report_id, response_hash, text):
            return False
        if store.get_setting(dst) is not None:
            return False
        store.db.execute('INSERT INTO settings(key,value) VALUES(?,?)', (dst, text))
        store.db.execute('INSERT INTO events(at,mission,event,detail) VALUES(?,?,?,?)',
                         (time.time(), None, 'DEFERRED_REPLY_REOPENED',
                          f'{report_id}: revenire la verificare manuală; arhiva originală păstrată.'))
    return True


def archived_review_request(text: str):
    """Explicit local restore only, with an exact report identifier."""
    if not isinstance(text, str) or len(text) > 220 or "\n" in text or "\r" in text:
        return None
    # Preserve the report identifier exactly as recorded; only normalize the verb.
    match = re.fullmatch(r"(?:redeschide|recupereaz[ăa]) r[ăa]spunsul arhivat (?:pentru )?(REP-[A-Za-z0-9][A-Za-z0-9_-]{0,80})(?: ([a-f0-9]{64}))?[.!?]?", text.strip(), re.IGNORECASE)
    if not match:
        return None
    return match[1], match[2]


def restore_local_review(store, report_id: str, digest=None):
    """Restore a uniquely identified archived response for local manual review.

    This is not receipt reconciliation: no mission, send, hold or ACK changes.
    Readback distinguishes a committed restore from an already present copy.
    """
    with store._lock:
        if store.get_setting('report_reply:' + report_id) is not None:
            return {'ok': False, 'text': 'Raportul are deja o confirmare în registru; nu am redeschis răspunsul.'}
        prefix = 'dismissed_deferred_reply:' + report_id + ':'
        rows = store.db.execute('SELECT key,value FROM settings WHERE substr(key,1,?)=? ORDER BY key',
                                (len(prefix), prefix)).fetchall()
        selected = [(r['key'][len(prefix):], r['value']) for r in rows
                    if digest is None or r['key'][len(prefix):] == digest]
        if not selected:
            return {'ok': False, 'text': 'Nu există o dovadă arhivată pentru identificatorul cerut.'}
        if len(selected) != 1:
            return {'ok': False, 'text': 'Există mai multe dovezi arhivate. Indică hash-ul exact: ' + ', '.join(
                d for d, _ in selected if _archived_review_identity(report_id, d))}
        d, text = selected[0]
        if not _archived_review_available(store, report_id, d, text):
            return {'ok': False, 'text': 'Integritatea sau contextul dovezii nu poate fi confirmat. Nicio modificare.'}
        dest = f'deferred_reply:{report_id}:{d}'
        existing = store.get_setting(dest)
        if existing is not None:
            if existing == text:
                return {'ok': True, 'changed': False, 'text': 'Dovada este deja disponibilă pentru verificare locală. Nu am duplicat-o.'}
            return {'ok': False, 'text': 'Copia activă diferă de arhivă; am păstrat ambele dovezi.'}
        if not reopen_archived_reply(store, report_id, d):
            return {'ok': False, 'text': 'Redeschiderea nu a fost efectuată; verifică starea locală.'}
        verified = (store.get_setting(dest) == text and store.get_setting(prefix + d) == text
                    and store.get_setting('report_reply:' + report_id) is None)
        return {'ok': verified, 'changed': True,
                'text': ('Răspuns readus la verificare locală; copia și arhiva confirmate. Nicio livrare confirmată.'
                         if verified else 'Redeschidere efectuată, dar verificarea ulterioară nu a putut fi confirmată.')}


def summarize_deferred_reply(item: dict[str, Any]) -> dict[str, Any]:
    """Extract readable summary from a conserved late reply so the user sees what it contains immediately."""
    raw = str(item.get("response") or "").strip()
    report_id = str(item.get("report_id") or "")
    mission_ids = list(item.get("mission_ids") or [])
    conv_url = str(item.get("conversation_url") or "")

    parsed_missions: list[str] = []
    status_str = ""
    reason_str = ""
    parse_note = "Text liber (nu conține bloc JSON de mandate)."

    candidate = raw
    if "```" in raw:
        parts = raw.split("```")
        for chunk in parts[1::2]:
            clean = chunk.strip()
            if clean.lower().startswith("json"):
                clean = clean[4:].strip()
            if clean.startswith("{") and clean.endswith("}"):
                candidate = clean
                break
    try:
        obj = json.loads(candidate)
        if isinstance(obj, dict):
            status_str = str(obj.get("status") or "")
            reason_str = str(obj.get("reason") or "")
            m_list = obj.get("missions")
            if isinstance(m_list, list):
                for m in m_list:
                    if isinstance(m, dict):
                        mid = str(m.get("id") or "?")
                        ag = str(m.get("agent") or "?")
                        parsed_missions.append(f"{mid} → {ag}")
                parse_note = (
                    f"JSON valid · propune {len(parsed_missions)} misiune(i): {', '.join(parsed_missions)}"
                    if parsed_missions
                    else f"JSON valid · 0 misiuni noi{f' ({status_str})' if status_str else ''}."
                )
    except (ValueError, TypeError):
        pass

    return {
        "report_id": report_id,
        "response_hash": str(item.get("response_hash") or ""),
        "mission_ids": mission_ids,
        "conversation_url": conv_url,
        "parse_note": parse_note,
        "status": status_str,
        "reason": redact_secrets(reason_str)[:300],
        "proposed_missions": parsed_missions,
        "response_redacted": redact_secrets(raw),
    }


def _short_ts(ts: Any) -> str:
    try:
        val = float(ts)
        if val <= 0:
            return "—"
        return time.strftime("%H:%M:%S", time.localtime(val))
    except (TypeError, ValueError):
        return "—"


def mission_inspection_request(text: str):
    """Explicit, single-target local inspection; never interpret an execution directive."""
    if not isinstance(text, str) or len(text) > 160 or "\n" in text or "\r" in text:
        return None
    norm = ''.join(c for c in unicodedata.normalize('NFD', text.casefold())
                   if unicodedata.category(c) != 'Mn').strip()
    norm = re.sub(r'[ \t]+', ' ', norm)
    target = r'(?P<mid>(?:m|nx)-[a-z0-9][a-z0-9_-]{0,59})'
    for mode, pattern in (
        ('copy', r'copiaza (?:diagnosticul|diagnostic) (?:misiunii )?'),
        ('inspect', r'(?:(?:inspecteaza|verifica)(?: misiunea)? |arata(?:-mi)? (?:diagnosticul|starea) (?:misiunii )?)'),
        ('inspect', r'(?:de ce s-a blocat|de ce a esuat|ce eroare are|care este starea) (?:misiunii )?'),
    ):
        match = re.fullmatch(pattern + target + r'[.?!]?', norm)
        if match:
            return mode, match['mid'].upper()
    return None


def inspect_mission_locally(backend: Any, mission_id: str) -> dict[str, Any]:
    """Read the existing store under its reentrant lock, irrespective of UI filters."""
    with backend.store._lock:
        bundle = build_mission_diagnostic_bundle(backend, mission_id)
    return bundle


def build_mission_diagnostic_bundle(backend: Any, mission_id: str) -> dict[str, Any]:
    """Build a complete, self-explanatory diagnostic package for a mission (never 'eroare · verifică')."""
    mid = str(mission_id or "").strip()
    store = backend.store
    m = store.get(mid) if mid else None
    if not m:
        return {
            "ok": False,
            "mission_id": mid,
            "state": "",
            "headline": "Misiune negăsită în baza de date.",
            "cause": "",
            "last_tool": "",
            "recent_events": [],
            "text": "Misiune inexistentă.",
            "is_issue": False,
        }

    st = str(m.get("state") or "")
    req_ag = str(m.get("requested_agent") or m.get("agent") or "")
    act_ag = str(m.get("actual_executor") or "neconfirmat") if m.get("attempt_id") else "neconfirmat"
    err = redact_secrets(str(m.get("error") or "").strip())

    last_tool = ""
    last_thought = ""
    evidence_warnings = []
    try:
        chat = store.get_chat(mid, limit=40)
        for c in reversed(chat):
            r = str(c.get("role") or "")
            content = redact_secrets(str(c.get("content") or "").strip())
            if not last_tool and r == "tool":
                last_tool = content[:180]
            elif not last_tool and r == "progress":
                try:
                    p_obj = json.loads(content)
                    if isinstance(p_obj, dict) and p_obj.get("last_tool"):
                        last_tool = f"pas {p_obj.get('step', '?')} · {p_obj.get('last_tool')} (ok={p_obj.get('last_tool_ok')})"
                except (ValueError, TypeError):
                    pass
            if not last_thought and r in ("err", "diagnostic"):
                last_thought = content[:240]
            if last_tool and last_thought:
                break
    except Exception:
        evidence_warnings.append("Istoricul instrumentelor nu a putut fi citit.")

    mission_events: list[str] = []
    try:
        for ev in store.list_events(limit=120):
            if str(ev.get("mission") or ev.get("mission_id") or "") == mid:
                ev_t = _short_ts(ev.get("at"))
                ev_k = str(ev.get("event") or ev.get("kind") or "")
                ev_d = redact_secrets(str(ev.get("detail") or "").strip())[:240]
                mission_events.append(f"[{ev_t}] {ev_k}: {ev_d}")
                if len(mission_events) >= 10:
                    break
    except Exception:
        evidence_warnings.append("Istoricul evenimentelor nu a putut fi citit.")

    if err:
        cause = err
    elif last_thought:
        cause = "Mesaj istoric (nu confirmă cauza încercării curente): " + last_thought
    elif st in ("BLOCKED", "FAILED", "UNCERTAIN"):
        cause = f"Misiunea este în starea {st} fără mesaj explicit de eroare; vezi evenimentele de mai jos."
    else:
        cause = "Nicio eroare explicită observată în datele consultate; aceasta nu confirmă succesul."

    headline = cause.splitlines()[0][:140] if cause else f"Stare: {st}"

    lines = [
        f"=== DIAGNOSTIC MISIUNE {mid} ===",
        f"Stare: {st} | Solicitat: {req_ag} | Executant efectiv: {act_ag}",
        f"Model / Reasoning: {m.get('model') or 'default'} / {m.get('reasoning') or 'default'} | Încercări: {m.get('attempts') or 0}",
    ]
    if m.get("attempt_id"):
        lines.append(f"Attempt ID: {m.get('attempt_id')}")
        lines.append("Executantul indicat este cel înregistrat; nu dovedește o execuție efectivă.")
    if m.get("reallocation_reason") or m.get("fallback_reason"):
        lines.append(f"Motiv realocare: {redact_secrets(str(m.get('reallocation_reason') or m.get('fallback_reason')))}")
    lines.append("")
    lines.append("Cauză / Eroare observată:")
    lines.append(cause)
    if last_tool:
        lines.append("")
        lines.append(f"Ultimul pas / instrument observat în istoric: {last_tool}")
        lines.append("Istoricul poate include alte încercări; nu confirmă rezultatul încercării curente.")
    if mission_events:
        lines.append("")
        lines.append("Evenimentele misiunii din ultimele 120 de evenimente globale (maximum 10):")
        lines.extend(f"  • {e}" for e in mission_events)
    if evidence_warnings:
        lines.extend(["", *evidence_warnings])
    lines.extend(["", "Diagnostic local; nu confirmă livrarea și nu modifică starea misiunii."])

    return {
        "ok": True,
        "mission_id": mid,
        "state": st,
        "agent": act_ag if act_ag != "neconfirmat" else req_ag,
        "headline": headline,
        "cause": cause,
        "last_tool": last_tool,
        "recent_events": mission_events,
        "text": redact_secrets("\n".join(lines)),
        "evidence_warnings": evidence_warnings,
        "is_issue": st in ("UNCERTAIN", "BLOCKED", "FAILED"),
    }


def format_error_explanation_prompt(bundle: dict[str, Any]) -> str:
    """Create a focused diagnostic prompt to send to Brain Direct when user clicks 'Explică eroarea'."""
    mid = bundle.get("mission_id") or "?"
    st = bundle.get("state") or "?"
    cause = str(bundle.get("cause") or "")[:600]
    ev_lines = "\n".join((bundle.get("recent_events") or [])[:5])
    return (
        f"Explică pe scurt de ce s-a blocat / a eșuat misiunea {mid} (stare {st}) și ce ar trebui să fac acum:\n"
        f"Eroare: {cause}\n"
        + (f"Evenimente recente:\n{ev_lines}" if ev_lines else "")
    ).strip()


def plan_protected_settings(current_pair, original_pair, preset_key, executor_dirty,
                            current_sandbox, original_sandbox, selected_sandbox, sandbox_dirty,
                            widget_values, initial_values, stored_values, original_stored):
    """Plan only explicit edits. Return None if settings changed since the edit began."""
    changed = {k: v for k, v in widget_values.items() if v != initial_values.get(k)}
    if ((executor_dirty and current_pair != original_pair)
            or (sandbox_dirty and current_sandbox != original_sandbox)
            or any(stored_values.get(k) != original_stored.get(k) for k in changed)):
        return None
    if executor_dirty:
        if preset_key not in {k for k, *_ in EXECUTOR_PRESETS}:
            return None
        pp, cm = apply_executor_preset(preset_key)
        changed.update(primary_provider=pp, codex_mode=cm)
    if sandbox_dirty:
        if selected_sandbox not in {k for k, _ in SANDBOX_OPTIONS}:
            return None
        changed['codex_sandbox'] = selected_sandbox
    if changed.get('codex_workspace') == '':
        changed.pop('codex_workspace')
    return changed
