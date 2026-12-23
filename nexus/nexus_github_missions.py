"""Poll missions/*.json from IoanNatanael/nazera-missions via gh CLI (read-only).

Replies continue to be delivered in the COORDONATOR browser chat as usual.
"""
from __future__ import annotations

import json
import os
import subprocess
import time

from nexus_governance import sha256_text
from nexus_ollama import try_parse_json_missions

DEFAULT_REPO = 'IoanNatanael/nazera-missions'
DEFAULT_DIR = 'missions'
POLL_INTERVAL_S = 15.0


def _gh_api(endpoint: str, *, raw: bool = False, timeout: float = 10.0) -> str:
    cmd = ['gh', 'api', endpoint]
    if raw:
        cmd.extend(['-H', 'Accept: application/vnd.github.raw+json'])
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', timeout=timeout, shell=False, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip() or f'gh api failed ({proc.returncode})')
    return proc.stdout


def _resolve_coordinator_url(ap) -> str:
    desk = getattr(ap, 'desk', None)
    if desk is None:
        bridge = getattr(ap, '_bridge', None)
        desk = getattr(bridge, 'desk', None)
    if desk is None:
        return ''
    url = ''
    try:
        from nexus_orchestrator import _norm_url, _read_team_mapping
        url = _norm_url(_read_team_mapping(desk).get('COORDONATOR') or '')
    except Exception:
        url = ''
    if not url and hasattr(desk, 'mapping'):
        try:
            url = str(desk.mapping().get('COORDONATOR') or '').split('?')[0].split('#')[0].rstrip('/')
        except Exception:
            url = ''
    return url


def _extract_ack_delivery_id(raw_text: str) -> str:
    try:
        obj = json.loads(raw_text)
    except (ValueError, TypeError):
        return ''
    if not isinstance(obj, dict):
        return ''
    ack = obj.get('ack')
    if not isinstance(ack, dict):
        return ''
    rid = str(ack.get('delivery_id') or '').strip()
    return rid if rid.startswith(('REP-', 'SYNC-', 'OPMSG-', 'REVIEW-')) else ''


def poll_github_missions(ap, *, now: float | None = None, fetch_fn=None) -> int:
    """Fetch unseen missions/*.json from the configured GitHub missions repo.

    Returns the number of newly imported missions.
    """
    store = getattr(ap, 'store', None)
    if store is None or not getattr(ap, 'enabled', False):
        return 0
    if store.get_setting('github_missions_enabled', '1') != '1':
        return 0
    repo = str(store.get_setting('github_missions_repo', DEFAULT_REPO) or DEFAULT_REPO).strip()
    if not repo:
        return 0

    if fetch_fn is None and os.environ.get('NEXUS_DISABLE_GITHUB_POLL') == '1':
        return 0
    t = time.monotonic() if now is None else float(now)
    last_t = float(getattr(ap, '_gh_missions_last_poll', 0.0) or 0.0)
    if t - last_t < POLL_INTERVAL_S:
        return 0
    ap._gh_missions_last_poll = t

    getter = fetch_fn if callable(fetch_fn) else _gh_api
    try:
        listing = json.loads(getter(f'repos/{repo}/contents/{DEFAULT_DIR}', raw=False))
    except Exception as exc:
        store.log(None, 'GITHUB_MISSIONS_POLL_ERR', type(exc).__name__)
        return 0
    if not isinstance(listing, list):
        return 0

    coord_url = _resolve_coordinator_url(ap)

    total_added = 0
    any_applied = False
    valid_agents = set(store.dynamic_agents()) if hasattr(store, 'dynamic_agents') else set()

    for entry in sorted(listing, key=lambda x: str((x or {}).get('name') or '')):
        if not isinstance(entry, dict) or entry.get('type') != 'file':
            continue
        name = str(entry.get('name') or '')
        path = str(entry.get('path') or '')
        blob_sha = str(entry.get('sha') or '')
        if not name.endswith('.json') or not path or not blob_sha:
            continue
        seen_key = 'gh_mission_sha:' + path
        if store.get_setting(seen_key) == blob_sha:
            continue
        try:
            raw_text = getter(f'repos/{repo}/contents/{path}', raw=True)
            extracted = try_parse_json_missions(raw_text, valid_agents=valid_agents)
            decision = (extracted or {}).get('decision') if isinstance(extracted, dict) else None
            if not extracted or (decision or {}).get('outcome') == 'UNCERTAIN':
                store.log(None, 'GITHUB_MISSION_INVALID', f'{path}: invalid or uncertain JSON')
                store.set_setting(seen_key, blob_sha)
                continue
            if not coord_url and (decision or {}).get('structured'):
                # Do not silently swallow structured dispositions/directives before COORDONATOR URL is mapped.
                continue
            digest = sha256_text(raw_text)
            ack_rid = _extract_ack_delivery_id(raw_text) if coord_url else ''
            report_reply = None
            pending = getattr(ap, 'pending_report', None)
            if (
                ack_rid
                and isinstance(pending, dict)
                and pending.get('id') == ack_rid
                and not store.get_setting('report_reply:' + ack_rid)
                and not store.get_setting('deferred_report:' + ack_rid)
                and store.get_setting('delivery_intent:' + ack_rid)
                and store.get_setting('delivery_origin:' + ack_rid) == coord_url
            ):
                from nexus_operational_directives import read as _read_dir
                _permit = _read_dir(store, 'delivery_authority:' + ack_rid)
                _cur_rec = _read_dir(store, 'coordinator_last_receipt')
                if (
                    not _permit
                    or (
                        _permit.get('origin') == coord_url
                        and _permit.get('seq') == _cur_rec.get('authority_seq', 0)
                        and _permit.get('hash') == store.get_setting('coordinator_last_hash', '')
                    )
                ):
                    report_reply = ('report_reply:' + ack_rid, digest)

            res = store.add_missions(
                extracted.get('missions') or [],
                source=f"bridge:{extracted.get('source') or 'json_direct'}",
                auto_approve=bool(getattr(ap, 'enabled', False)),
                report_reply=report_reply,
                reply_text=raw_text,
                decision=decision if coord_url else None,
                decision_origin=coord_url,
                decision_digest=digest,
                live_directives=bool(coord_url),
            )
            store.set_setting(seen_key, blob_sha)
            if report_reply and hasattr(ap, 'ack_report'):
                ap.ack_report(ack_rid)
            elif isinstance(pending, dict) and pending.get('id') and hasattr(ap, 'defer_pending_report'):
                pid = pending.get('id')
                if ack_rid and pid == ack_rid:
                    ap.defer_pending_report(ack_rid, 'Autoritate expirată înainte de confirmare; decizie aplicată din GitHub.')
                elif coord_url and (decision or {}).get('structured'):
                    from nexus_operational_directives import read as _read_dir
                    _p_permit = _read_dir(store, 'delivery_authority:' + pid)
                    _p_cur = _read_dir(store, 'coordinator_last_receipt')
                    if _p_permit and (
                        _p_permit.get('seq') != _p_cur.get('authority_seq', 0)
                        or _p_permit.get('hash') != store.get_setting('coordinator_last_hash', '')
                    ):
                        ap.defer_pending_report(pid, 'Autoritate expirată după decizie mai nouă aplicată din GitHub.')
            raw_added = res.get('added') or 0
            added = len(raw_added) if isinstance(raw_added, (list, tuple, set)) else int(raw_added)
            total_added += added
            if added:
                any_applied = True
                store.log(None, 'GITHUB_MISSION_INGEST', f'{path} ({blob_sha[:8]}): +{added}')
                if hasattr(ap, 'reset_empty_nudge'):
                    ap.reset_empty_nudge()
            elif coord_url and (decision or {}).get('structured'):
                any_applied = True
                md = len((decision or {}).get('mission_dispositions') or [])
                rd = len((decision or {}).get('report_dispositions') or [])
                status = (decision or {}).get('status') or ''
                store.log(None, 'GITHUB_DECISION_INGEST', f'{path} ({blob_sha[:8]}): status={status} disp={md}/{rd}' + (f' ack={ack_rid}' if report_reply else ''))
                if hasattr(ap, 'reset_empty_nudge'):
                    ap.reset_empty_nudge()
        except Exception as exc:
            store.log(None, 'GITHUB_MISSION_ERR', f'{path}: {type(exc).__name__}')

    if any_applied and callable(getattr(ap, 'on_change', None)):
        ap.on_change()
    return total_added
