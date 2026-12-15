"""Deterministic F12 RC3 continuity supervisor; no model, dispatch or approval."""
import hashlib
import json
import re
import time
import uuid

from aml.stop_control import stop_fenced
from nexus_governance import ACTIVE_STATES, sha256_text
from nexus_ollama import try_parse_json_missions


def remember_blocked_delegation(store, evidence, digest, text, origin):
    """Preserve valid unavailable-executor incidents; never import a mandate."""
    mid = evidence.get('id')
    if not isinstance(mid, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,47}', mid):
        return
    if hashlib.sha256(text.encode('utf-8')).hexdigest() != digest or not origin:
        return
    record = dict(evidence, digest=digest, origin=origin)
    with store._lock, store.db:
        store.db.executemany(
            'INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',
            [('blocked_delegation:' + mid, json.dumps(record, ensure_ascii=False)),
             ('blocked_delegation_source:' + digest, text)])
        store.db.execute('INSERT INTO events(at,mission,event,detail) VALUES(?,?,?,?)',
                         (time.time(), None, 'BLOCKED_EXECUTOR', mid + ': ' + str(evidence.get('reason', ''))))


def blocked_delegations(store, last, by_id):
    """Read durable incidents and the exact legacy M-133 receipt form."""
    blocked = {}
    for key, raw in store.db.execute("SELECT key,value FROM settings WHERE key LIKE 'blocked_delegation:%'").fetchall():
        try:
            record = json.loads(raw)
        except (ValueError, TypeError):
            continue
        if not isinstance(record, dict) or record.get('id') != key.removeprefix('blocked_delegation:'):
            continue
        blocked[record['id']] = record
    # Upgrade existing RC3 installations without requiring resubmission or
    # guessing an executor. The old receipt had only this exact reason string.
    if last.get('outcome') == 'UNCERTAIN':
        reason = str(last.get('reason') or '')
        match = re.fullmatch(r'([A-Za-z0-9][A-Za-z0-9_-]{0,47}) nu are nicio opțiune validă, disponibilă și autorizată pentru domeniul cerut\.', reason)
        if match:
            mid = match[1]
            record = dict(id=mid, group_ids=[mid], reason=reason, legacy=True)
            if mid not in blocked and mid not in by_id:
                store.set_setting('blocked_delegation:' + mid, json.dumps(record, ensure_ascii=False))
                blocked[mid] = record
    # Never resend an old task or claim that a missing execution succeeded.
    return {mid: record for mid, record in blocked.items() if mid not in by_id
            and not ((replacement := store.get_setting('mission_replaced_by:' + mid)) and store.get(replacement))}


def queue_operational_continuity(ap, now=None):
    """Consult Project Control without claiming a result or retrying a worker."""
    now = time.time() if now is None else float(now)
    store = ap.store
    with ap._lock, store._lock:
        if (not ap.enabled or ap.report_load_error or ap.pending_report is not None
                or store.get_setting('auto_sync_coordinator', '1') != '1'):
            return False
        try:
            last = json.loads(store.get_setting('coordinator_last_receipt', '{}'))
            if not isinstance(last, dict):
                last = {}
        except (TypeError, ValueError):
            last = {}
        rows = store.list_missions(include_local_chat=False)
        by_id = {m['id']: m for m in rows}
        missing = {mid for mid in last.get('pending_missing', []) or []
                   if isinstance(mid, str) and mid and mid not in by_id}

        # Conserved replies are evidence, not execution authority. M-126 can
        # disappear from the latest receipt while still present in a late turn.
        conserved = {}
        for key, body in store.db.execute(
                "SELECT key,value FROM settings WHERE key LIKE 'deferred_reply:%'").fetchall():
            rid, sep, digest = key.removeprefix('deferred_reply:').partition(':')
            if (not sep or not rid or not digest
                    or store.get_setting('report_reply:' + rid)
                    or store.saved_reply_exists(rid, dismissed=True)
                    or not store.get_setting('delivery_intent:' + rid)
                    or not store.get_setting('deferred_report:' + rid)):
                continue
            origin = store.get_setting('deferred_reply_origin:' + rid + ':' + digest)
            if (not origin or origin != store.get_setting('delivery_origin:' + rid)
                    or hashlib.sha256(body.encode('utf-8')).hexdigest() != digest):
                continue
            parsed = try_parse_json_missions(body, valid_agents=set(store.dynamic_agents()))
            if not parsed or parsed.get('decision', {}).get('outcome') == 'UNCERTAIN':
                continue
            for item in parsed['missions']:
                if item['id'] not in by_id:
                    conserved[item['id']] = rid
        missing.update(conserved)
        # A registered replacement resolves the missing mandate, not the old
        # result's receipt. Preserve and report held results independently.
        missing = {mid for mid in missing if not (replacement := store.get_setting('mission_replaced_by:' + mid)) or not store.get(replacement)}

        unresolved = {}
        for m in rows:
            # Explicit operator STOP is not a request for a replacement mandate.
            if stop_fenced(store, m):
                continue
            if m['state'] == 'UNCERTAIN':
                unresolved[m['id']] = 'UNCERTAIN: rezultat/execuție neconfirmată'
            elif store.report_held(m) and m['state'] != 'REPORTED':
                unresolved[m['id']] = m['state'] + ': raport neconfirmat'
        for item in last.get('pending_existing', []) or []:
            if not isinstance(item, dict):
                continue
            m = by_id.get(item.get('id'))
            if (m and m['state'] in ('REPORTED', 'FAILED', 'BLOCKED', 'CANCELLED')
                    and not stop_fenced(store, m)):
                replacement = store.get_setting('mission_replaced_by:' + m['id'])
                if not replacement or not store.get(replacement):
                    unresolved.setdefault(m['id'], m['state'] + ': încă indicată restantă')
        active = [m for m in rows if m['state'] in ACTIVE_STATES]
        rejected = blocked_delegations(store, last, by_id)
        # Explicit operator pause and explicit project closure remain authoritative.
        if (str(last.get('status') or '').upper() in ('BLOCKED_REQUIRES_OPERATOR', 'STOP', 'PAUSE')
                or last.get('outcome') == 'ROADMAP_COMPLET'):
            rejected = {}
        # A non-final idle decision warrants a bounded reconciliation even
        # when NEXUS has no local incident: Project Control may still own work.
        # Explicit operator/approval/blocker states remain authoritative.
        status = str(last.get('status') or '').upper()
        idle_continue = (not active and not ap.roadmap_completed and
                         status in ('CONTINUE', 'STANDBY') and
                         last.get('outcome') not in ('MISSIONS_RECEIVED', 'BLOCKED', 'ROADMAP_COMPLET')
                         and not last.get('blocker'))
        uncertain_receipt = (not active and not ap.roadmap_completed and not rejected
                             and last.get('outcome') == 'UNCERTAIN'
                             and status not in ('BLOCKED_REQUIRES_OPERATOR', 'STOP', 'PAUSE'))
        if idle_continue or uncertain_receipt:
            # Give a queued direct read-only question precedence over an idle
            # nudge. An unresolved mission can still trigger consultation.
            for key, raw in store.db.execute("SELECT key,value FROM settings WHERE key LIKE 'operational_request:%'").fetchall():
                try:
                    record = json.loads(raw)
                    recent = 0 <= now - float(record.get('at', 0)) <= 180
                except (TypeError, ValueError, AttributeError):
                    recent = False
                request_id = key.removeprefix('operational_request:')
                reply_id = store.get_setting('dialogue_seen:op:' + request_id)
                if (recent and store.get_setting('nexus_dialog_mode', 'local') in ('local', 'rules')
                        and (not reply_id or not store.get_setting('report_reply:' + reply_id))):
                    idle_continue = False
                    uncertain_receipt = False
                    break
        if not missing and not unresolved and not idle_continue and not rejected and not uncertain_receipt:
            return False

        # A stale completion indication cannot hide unresolved evidence.
        ap.roadmap_completed = False
        fingerprint = sha256_text(json.dumps(
            [sorted(missing), sorted(unresolved.items()), idle_continue,
             str(last.get('reason') or '') if uncertain_receipt else '',
             [(mid, record.get('requested'), record.get('available'), record.get('reason'), record.get('group_ids'))
              for mid, record in sorted(rejected.items())]], ensure_ascii=False))
        try:
            previous = json.loads(store.get_setting('continuity_last_query', '{}'))
            if not isinstance(previous, dict):
                previous = {}
            elapsed = now - float(previous.get('at', 0))
        except (TypeError, ValueError):
            previous, elapsed = {}, float('inf')
        interval = 300 if previous.get('fingerprint') == fingerprint else 60
        if previous and 0 <= elapsed < interval:
            # Controller lock is non-reentrant.
            return True

        lines = ['NEXUS — reconciliere operațională. Nu există autorizare implicită de relansare.']
        for mid in sorted(missing):
            detail = ('; mandat conservat în ' + conserved[mid] if mid in conserved else '')
            lines.append('- ' + mid + ': lipsește din registrul local' + detail)
        for mid, detail in sorted(unresolved.items()):
            lines.append('- ' + mid + ': ' + detail)
        for mid, record in sorted(rejected.items()):
            lines.append('- ' + mid + ': BLOCKED_EXECUTOR / mandat neexecutat; ' + str(record.get('reason') or ''))
            if record.get('legacy'):
                lines.append('  Receipt istoric: lista și cauza individuală a indisponibilității nu sunt conservate în acest receipt.')
            else:
                lines.append('  Executori autorizați prin mandat: ' + ', '.join(record.get('requested') or []))
                lines.append('  Executori eligibili observați la recepție: ' + (', '.join(record.get('available') or []) or 'niciunul'))
                lines.append('  Grup neimportat: ' + ', '.join(record.get('group_ids') or [mid]))
                if record.get('codex_detail'):
                    lines.append('  Diagnostic Codex: ' + str(record['codex_detail']))
            lines.append('  Nicio execuție pornită. Nu substitui executantul, nu relansa mandatul. '
                         'Raportez BLOCKED_EXECUTOR; emite activități independente eligibile sau confirmă dispoziția. '
                         'Reemiterea se face numai dacă există o rută calificată și autorizată, cu ID nou.')
        if uncertain_receipt:
            lines.append('Decizie neprocesată; motiv observat: ' + str(last.get('reason') or 'necunoscut')[:600])
            lines.append('Nicio misiune nu este autorizată de acest răspuns. Corectează decizia sau emite activități independente. '
                         'Nu retrimite automat o sarcină neeligibilă.')
        if idle_continue:
            lines.append('Coordonatorul a indicat continuare/așteptare fără mandate disponibile. '
                         'Există misiuni nerezolvate în registrul tău?')
        if active:
            lines.append('Misiuni active (nu duplica): ' + ', '.join(
                m['id'] + '/' + m['state'] for m in active))
        if rows:
            lines.append('Ultimele misiuni: ' + ', '.join(
                m['id'] + '/' + m['state'] for m in rows[:6]))
        held = store.deferred_report_context()
        if held:
            lines.append('Dovezi conservate (primire neconfirmată):\n' + held)
        lines.append('Pentru fiecare incident: confirmă explicit închiderea dacă nu mai este necesar; '
                     'altfel emite un mandat complet în "missions", cu ID nou unic și supersedes '
                     'către ID-ul anterior, păstrând progresul. Dacă o execuție veche poate fi activă, '
                     'alege activități independente sau verificarea ei înainte de relansare. '
                     'Nu trata acest mesaj ca ACK al raportului anterior. '
                     'Dacă există alte activități eligibile, emite-le acum. '
                     'Nu răspunde numai cu pending_missions. Respectă STOP, aprobările și politicile existente.')
        rid = 'SYNC-' + uuid.uuid4().hex
        report = dict(id=rid, text='\n'.join(lines), mission_ids=[], ts=now)
        marker = json.dumps(dict(at=now, fingerprint=fingerprint, report_id=rid))
        # Persist consultation and cooldown together, including after restart.
        with store.db:
            store.db.executemany(
                'INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',
                [('pending_report_json', json.dumps(report, ensure_ascii=False)),
                 ('continuity_last_query', marker)])
            store.db.execute('INSERT INTO events(at,mission,event,detail) VALUES(?,?,?,?)',
                             (now, None, 'COORD_CONTINUITY_QUERY', rid))
        ap.pending_report = report
        ap.pending_report_ts = now
    ap._set_status('Continuitate: solicit decizia Coordonatorului pentru misiunile nerezolvate.')
    ap.on_change()
    return True


def recover_current_historical(ap, desk):
    """Retry a conserved exact historical turn when later authority confirms it.

    No browser send, no reapproval of existing IDs, no speculative mandate.
    A failure leaves original evidence intact for the continuity consultation.
    """
    from nexus_orchestrator import reconcile_deferred_reply, _norm_url
    store = ap.store
    with ap._lock, store._lock:
        if (not ap.enabled or ap.report_load_error or ap.pending_report is not None
                or store.get_setting('auto_sync_coordinator', '1') != '1'):
            return False
        origin = _norm_url(desk.mapping().get('COORDONATOR'))
        if not origin:
            return False
        # The exact-turn marker is written only by the validated historical
        # ingest path. Never try to promote a watch-only response.
        for key, _ in store.db.execute(
                "SELECT key,value FROM settings WHERE key LIKE 'historical_reply:%' ORDER BY rowid DESC").fetchall():
            rid, sep, digest = key.removeprefix('historical_reply:').partition(':')
            if not sep or store.get_setting('report_reply:' + rid):
                continue
            if store.get_setting('deferred_reply_origin:' + rid + ':' + digest) != origin:
                continue
            try:
                result = reconcile_deferred_reply(store, desk, rid, digest, origin,
                                                  auto_approve=True, historical=True)
            except (ValueError, KeyError, TypeError):
                continue
            store.log(None, 'HISTORICAL_CURRENT_RECOVERED', rid + ': ' +
                      ','.join(result.get('added', [])))
            break
        else:
            return False
    ap.on_change()
    return True
