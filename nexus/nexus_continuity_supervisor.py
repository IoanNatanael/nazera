"""Deterministic F12 RC3 continuity supervisor; no model, dispatch or approval."""
import hashlib
import json
import re
import time
import uuid

from aml.stop_control import stop_fenced
from aml.operation_actions import mission_retired, is_held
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


def apply_dispositions(store, decision, digest, origin, now):
    """Called inside the live Coordinator import transaction, never by recovery.

    Administrative closure is NOT a result, proof of receipt or stop signal.
    An already-running attempt stays observable; no new attempt may be claimed.
    """
    for item in decision.get('mission_dispositions', []):
        mid = item['id']
        record = dict(item, digest=digest, origin=origin, at=now)
        key = 'coordinator_disposition:' + mid
        if mission_retired(store,mid):
            continue
        row = store.get(mid)
        if row and row['source'] in ('ui:local_chat','chat_ui'):
            raise ValueError('Dispoziția nu poate modifica o sesiune locală.')
        if item['status'] == 'ACCEPTED':
            if not row or row['state'] not in ('RESULT_READY', 'REPORTED', 'ACCEPTED', 'COMPLETED', 'DELIVERED'):
                raise ValueError('Dispoziția ACCEPTED necesită un rezultat existent; nu poate accepta o misiune incertă sau nefinalizată.')
        store.db.execute('INSERT INTO settings(key,value) VALUES(?,?)',
                         (key,json.dumps(record,ensure_ascii=False)))
        if row and row['state'] in (
                'APPROVED','PENDING_APPROVAL','QUEUED'):
            store.db.execute("UPDATE missions SET state='CANCELLED',error=?,updated=? WHERE id=?",
                             ('Dispoziție administrativă Coordonator: '+item['status'],now,mid))
        store.db.execute('INSERT INTO events(at,mission,event,detail) VALUES(?,?,?,?)',
                         (now,mid,'COORD_MISSION_'+item['status'],item['reason']))
    for item in decision.get('report_dispositions', []):
        rid = item['id']
        raw = store.get_setting('deferred_report:'+rid)
        if not raw or store.get_setting('delivery_origin:'+rid) not in ('', None, origin):
            continue
        key = 'coordinator_report_archive:'+rid
        if store.get_setting(key):
            continue
        store.db.execute('INSERT INTO settings(key,value) VALUES(?,?)',
                         (key,json.dumps(dict(item,digest=digest,origin=origin,at=now),ensure_ascii=False)))
        store.db.execute('INSERT INTO events(at,mission,event,detail) VALUES(?,?,?,?)',
                         (now,None,'COORD_REPORT_ARCHIVED',rid+': '+item['reason']))


def report_archived(store, rid):
    return bool(store.get_setting('coordinator_report_archive:'+rid))


def blocked_delegations(store, last, by_id):
    """Only still-relevant rejected mandates, never a resurrected old ID."""
    result = {}
    pending = set(last.get('pending_missing') or [])
    current = last.get('blocked_executor') or {}
    if isinstance(current,dict) and current.get('id'):
        pending.add(current['id'])
    reason = str(last.get('reason') or '')
    legacy = re.fullmatch(r'([A-Za-z0-9][A-Za-z0-9_-]{0,47}) nu are nicio opțiune validă, disponibilă și autorizată pentru domeniul cerut\.', reason)
    if last.get('outcome') == 'UNCERTAIN' and legacy:
        pending.add(legacy[1])
        record=dict(id=legacy[1],reason=reason,legacy=True)
        result[legacy[1]]=record
        # The old receipt is evidence only. Preserve it before a newer
        # Coordinator turn overwrites the receipt; never invent provenance.
        if not store.get_setting('blocked_delegation:'+legacy[1]) and not mission_retired(store,legacy[1]):
            store.set_setting('blocked_delegation:'+legacy[1],json.dumps(record,ensure_ascii=False))
    for mid in pending:
        try:
            record = json.loads(store.get_setting('blocked_delegation:'+mid,'{}'))
        except (ValueError,TypeError):
            continue
        if isinstance(record,dict) and record.get('id') == mid:
            result[mid] = record
    # A rejected delegation remains actionable across newer Coordinator turns.
    for key, raw in store.db.execute("SELECT key,value FROM settings WHERE key LIKE 'blocked_delegation:%'").fetchall():
        try:
            record=json.loads(raw)
        except (ValueError,TypeError):
            continue
        mid=key.removeprefix('blocked_delegation:')
        if isinstance(record,dict) and record.get('id')==mid:
            result[mid]=record
    return {mid:r for mid,r in result.items() if mid not in by_id and not mission_retired(store,mid)}


def conserved_missing_mandates(store, by_id):
    """Report exact conserved evidence of absent mandates; never import it."""
    groups={}
    for key,text in store.db.execute("SELECT key,value FROM settings WHERE key LIKE 'deferred_reply:%'").fetchall():
        rid,sep,digest=key.removeprefix('deferred_reply:').partition(':')
        if (not sep or report_archived(store,rid) or store.get_setting('report_reply:'+rid)
                or not store.get_setting('deferred_report:'+rid) or not store.get_setting('delivery_intent:'+rid)
                or store.saved_reply_exists(rid,dismissed=True)):
            continue
        origin=store.get_setting('delivery_origin:'+rid)
        if (not origin or store.get_setting('deferred_reply_origin:'+rid+':'+digest)!=origin
                or hashlib.sha256(text.encode('utf-8')).hexdigest()!=digest):
            continue
        parsed=try_parse_json_missions(text,valid_agents=set(store.dynamic_agents()))
        if not parsed or parsed.get('decision',{}).get('outcome')=='UNCERTAIN':
            continue
        ids=[m['id'] for m in parsed['missions'] if m['id'] not in by_id and not mission_retired(store,m['id'])]
        if ids:
            groups.setdefault(rid,set()).update(ids)
    return {rid:sorted(ids) for rid,ids in groups.items()}


def explicit_standby(store):
    from nexus_operational_directives import read
    last=read(store,'coordinator_last_receipt')
    return (last.get('control_status')=='STANDBY' or
            last.get('status')=='STANDBY' or last.get('outcome')=='STANDBY')


def consultation_due(previous, fingerprint, now):
    """One consultation for a stable situation. Retry once only after a genuinely
    changed situation; the same answered/no-progress consultation is not work.
    A transport failure is handled by the delivery supervisor, not a new message.
    """
    if previous.get('fingerprint') == fingerprint:
        return False
    try:
        return not previous or now - float(previous.get('at',0)) >= 60
    except (ValueError,TypeError):
        return True


RETRY_BACKOFF_SECONDS = (30, 60, 120, 300, 600)
_AMBIGUOUS_DEFER_MARKERS = (
    'DELIVERY_SUPERSEDED',
    'RECOVERY_PENDING',
    'Dovezi insuficiente',
    'Limită la Coordonator',
    'Rezultate modificate',
    'Decizie independentă',
    'Decizie contradictorie',
)


def _unsent_proof_blockers(store, rid, rep):
    """Return a reason string if delivery may have occurred or provenance is ambiguous."""
    if report_archived(store, rid):
        return 'ARCHIVED'
    if store.get_setting('report_reply:' + rid) or store.get_setting('confirmed_report:' + rid):
        return 'ALREADY_CONFIRMED'
    if (store.get_setting('delivery_intent:' + rid)
            or store.get_setting('delivery_observed:' + rid)
            or store.get_setting('delivery_origin:' + rid)
            or store.get_setting('delivery_protocol:' + rid)):
        return 'DELIVERY_EVIDENCE_EXISTS'
    if store.saved_reply_exists(rid, dismissed=False) or store.saved_reply_exists(rid, dismissed=True):
        return 'SAVED_REPLY_EXISTS'
    hist_prefix = 'historical_reply:' + rid + ':'
    if store.db.execute(
            'SELECT 1 FROM settings WHERE substr(key,1,?)=? LIMIT 1',
            (len(hist_prefix), hist_prefix)).fetchone():
        return 'HISTORICAL_REPLY_EXISTS'
    if isinstance(rep, dict):
        if rep.get('recovery_only'):
            return 'RECOVERY_ONLY'
        reason = str(rep.get('deferred_reason') or '')
        if any(marker in reason for marker in _AMBIGUOUS_DEFER_MARKERS):
            return 'AMBIGUOUS_DEFER_REASON'
    return ''


def _read_retry_state(raw, deferred_at=0.0):
    """Decode delivery_retry setting with backwards compatibility for legacy markers."""
    import math
    if raw is None or raw == '':
        return {'count': 0, 'last_at': 0.0, 'next_at': 0.0, 'ceiling': False, 'last_channel': {}}
    try:
        parsed = json.loads(raw)
    except (ValueError, TypeError):
        return None
    if isinstance(parsed, (int, float)) and not isinstance(parsed, bool):
        val = float(parsed)
        if not math.isfinite(val) or val < 0:
            return None
        last_at = val if val >= 1_000_000 else float(deferred_at or 0.0)
        return {
            'count': 1,
            'last_at': last_at,
            'next_at': last_at + RETRY_BACKOFF_SECONDS[1],
            'ceiling': False,
            'last_channel': {},
            'legacy': True,
        }
    if not isinstance(parsed, dict):
        return None
    count = parsed.get('count', 0)
    last_at = parsed.get('last_at', 0.0)
    if (isinstance(count, bool) or not isinstance(count, int) or count < 0
            or isinstance(last_at, bool) or not isinstance(last_at, (int, float)) or not math.isfinite(float(last_at))):
        return None
    next_at = parsed.get('next_at')
    if next_at is not None and (isinstance(next_at, bool) or not isinstance(next_at, (int, float)) or not math.isfinite(float(next_at))):
        return None
    ch = parsed.get('last_channel')
    return {
        'count': count,
        'last_at': float(last_at),
        'next_at': float(next_at) if next_at is not None else None,
        'ceiling': bool(parsed.get('ceiling', False)),
        'reason': str(parsed.get('reason') or ''),
        'last_channel': dict(ch) if isinstance(ch, dict) else {},
    }


def _coordinator_channel(ap, now):
    custom = getattr(ap, '_coordinator_channel', None)
    if callable(custom):
        custom = custom(now)
    if isinstance(custom, dict):
        return {
            'available': bool(custom.get('available')),
            'stage': str(custom.get('stage') or ('IDLE' if custom.get('available') else 'BUSY')),
            'url': str(custom.get('url') or ''),
            'poll_ts': float(custom.get('poll_ts') or now),
            'available_since': float(custom.get('available_since') or (now if custom.get('available') else 0.0)),
        }
    bridge = getattr(ap, '_bridge', None)
    if not bridge:
        return {'available': False, 'stage': 'UNKNOWN', 'url': '', 'poll_ts': 0.0, 'available_since': 0.0}
    with bridge._trace_lock:
        ch = dict(getattr(bridge, '_coord_channel', {}) or {})
    poll_ts = float(ch.get('poll_ts') or 0.0)
    fresh = bool(poll_ts > 0 and (abs(time.time() - poll_ts) <= 60 or abs(now - poll_ts) <= 60))
    available = bool(ch.get('available')) and fresh
    return {
        'available': available,
        'stage': str(ch.get('stage') or 'OFFLINE') if fresh else 'OFFLINE',
        'url': str(ch.get('url') or ''),
        'poll_ts': poll_ts,
        'available_since': float(ch.get('available_since') or 0.0) if available else 0.0,
    }


def _unsent_retry_decision(store, ap, rid, rep, retry_state, chan, now):
    """Evaluate progressive retry eligibility for a cleanly unsent report."""
    if retry_state is None:
        return False, None, 'CORRUPT_RETRY_MARKER'
    count = retry_state['count']
    try:
        defer_at = float(rep.get('deferred_at') or 0.0)
    except (TypeError, ValueError):
        return False, None, 'INVALID_DEFER_TIME'
    if (rid.startswith('OPMSG-')
            and str(rep.get('deferred_reason') or '').startswith('DIRECTIVE_QUIET')
            and count == 0):
        return True, now, 'DIRECTIVE_QUIET_LIFTED'
    if count < len(RETRY_BACKOFF_SECONDS):
        delay = RETRY_BACKOFF_SECONDS[count]
        base_at = defer_at if count == 0 else max(defer_at, float(retry_state.get('last_at') or 0.0))
        due_at = base_at + delay
        if now >= due_at:
            return True, due_at, ''
        return False, due_at, f'BACKOFF_{delay}s'
    base_at = max(defer_at, float(retry_state.get('last_at') or 0.0))
    prev_ch = retry_state.get('last_channel') or {}
    avail_since = float(chan.get('available_since') or 0.0)
    changed = bool(chan.get('available')) and (
        not prev_ch.get('available')
        or bool(chan.get('url') and prev_ch.get('url') != chan.get('url'))
        or avail_since > float(retry_state.get('last_at') or 0.0)
    )
    if changed and (now - base_at >= 30):
        return True, now, 'CHANNEL_RECOVERED'
    return False, None, 'CEILING'


def restore_unsent_report(store,report,old,marker_key,marker_value):
    """Move a conserved, positively unclicked intent back to the existing slot.
    Keep the old exact evidence, but remove the deferred admission fence so
    the normal live reply path can receive the same ID after restart.
    Caller holds the store/controller locks.
    """
    rid=report['id']
    _proof_fn = globals().get('_unsent_proof_blockers')
    _retired_fn = globals().get('mission_retired')
    _held_fn = getattr(store, 'held_report_current', None)
    with store.db:
        store.db.execute('BEGIN IMMEDIATE')
        _blocked = (
            _proof_fn(store, rid, old)
            if _proof_fn is not None
            else bool(report_archived(store, rid) or store.get_setting('report_reply:' + rid) or store.get_setting('delivery_intent:' + rid))
        )
        if (store.get_setting('pending_report_json')
                or _blocked
                or not store.get_setting('deferred_report:'+rid)):
            return False
        try:
            if json.loads(store.get_setting('deferred_report:'+rid))!=old:
                return False
        except (ValueError,TypeError):
            return False
        if report.get('id')!=old.get('id') or report.get('text')!=old.get('text') or report.get('result_versions')!=old.get('result_versions'):
            return False
        if any((_retired_fn(store,mid) if _retired_fn else False) or not store.get(mid) or store.get(mid).get('archived')
               for mid in report.get('mission_ids') or []):
            return False
        if report.get('mission_ids') and callable(_held_fn) and not _held_fn(old, followup=True):
            return False
        store.db.execute('INSERT OR IGNORE INTO settings(key,value) VALUES(?,?)',
                         ('retry_source:'+rid,json.dumps(old,ensure_ascii=False)))
        store.db.execute('DELETE FROM settings WHERE key=?',('deferred_report:'+rid,))
        store.db.executemany('INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',
            [('pending_report_json',json.dumps(report,ensure_ascii=False)),(marker_key,marker_value)])
    return True


def _format_waiting_retry_status(waiting_retries, now):
    rid, due_at, count, _, def_reason = waiting_retries[0]
    if due_at is not None:
        rem = max(0, int(round(due_at - now)))
        return (
            f'Raport netrimis {rid}: încercarea #{count + 1}/{len(RETRY_BACKOFF_SECONDS)} peste {rem}s'
            + (f' ({def_reason[:80]})' if def_reason else ''))
    return (
        f'Raport netrimis {rid}: plafon retry ({count}/{len(RETRY_BACKOFF_SECONDS)}); '
        f'aștept eliberarea canalului Coordonator.')


def queue_operational_continuity(ap, now=None, *, operator_requested=False):
    """Single automatic owner of continuation and reconciliation consultations."""
    now = time.time() if now is None else float(now)
    store = ap.store
    queued_status = ''
    wait_status = ''
    with ap._lock, store._lock:
        if (not ap.enabled or ap.report_load_error or ap.pending_report is not None
                or (not operator_requested and store.get_setting('auto_sync_coordinator','1') != '1')):
            return False
        def read(key):
            try:
                value=json.loads(store.get_setting(key,'{}'))
                return value if isinstance(value,dict) else {}
            except (TypeError,ValueError):
                return {}
        last=read('coordinator_last_receipt')
        status=str(last.get('status') or '').upper()
        if (last.get('roadmap_complete',last.get('outcome')=='ROADMAP_COMPLET')
                or last.get('control_status',status) in ('STOP','PAUSE')
                or status in ('BLOCKED_REQUIRES_OPERATOR','OPERATOR_REQUIRED')):
            return False
        rows=store.list_missions(include_local_chat=False)
        by_id={m['id']:m for m in rows}
        def eligible(mid):
            return not mission_retired(store,mid) and not store.get_setting('mission_replaced_by:'+mid)
        missing=sorted(mid for mid in set(last.get('pending_missing') or [])
                       if isinstance(mid,str) and mid not in by_id and eligible(mid))
        conserved=conserved_missing_mandates(store,by_id)
        missing=sorted(set(missing)|{mid for ids in conserved.values() for mid in ids})
        rejected=blocked_delegations(store,last,by_id)
        active=[m for m in rows if m['state'] in ('DISPATCHED','RUNNING','VALIDATING')
                or (m['state'] in ('APPROVED','QUEUED') and eligible(m['id']) and not is_held(store,m))]
        from nexus_operational_directives import outbound_allowed, clarification_ids
        chan = _coordinator_channel(ap, now)
        # Current version, not all historic deferred records, determines an incident.
        held={}
        unsent=[]
        waiting_retries=[]
        for key, raw in store.db.execute("SELECT key,value FROM settings WHERE key LIKE 'deferred_report:%' ORDER BY rowid").fetchall():
            rid=key.removeprefix('deferred_report:')
            if not rid.startswith(('REP-','OPMSG-')):
                continue
            try:
                rep=json.loads(raw)
            except (TypeError,ValueError):
                continue
            if not isinstance(rep,dict) or rep.get('id')!=rid:
                continue
            if rid.startswith('REP-'):
                if report_archived(store,rid) or store.get_setting('report_reply:'+rid) or store.saved_reply_exists(rid,dismissed=True):
                    continue
                if not store.held_report_current(rep,followup=True):
                    continue
                mids=[mid for mid in rep['mission_ids'] if mid in by_id and eligible(mid) and not stop_fenced(store,by_id[mid])]
                if not mids:
                    continue
                held[rid]=mids
            if not outbound_allowed(store, rep):
                continue
            if _unsent_proof_blockers(store, rid, rep):
                continue
            rstate = _read_retry_state(store.get_setting('delivery_retry:'+rid), deferred_at=rep.get('deferred_at') or 0.0)
            due, due_at, reason_code = _unsent_retry_decision(store, ap, rid, rep, rstate, chan, now)
            if due:
                unsent.append((0 if rid.startswith('OPMSG-') else 1, rid, rep, rstate, reason_code))
            elif rstate is not None:
                count = rstate['count']
                if count >= len(RETRY_BACKOFF_SECONDS):
                    prev_ch = rstate.get('last_channel') or {}
                    need_save = not rstate.get('ceiling') or (prev_ch.get('available') and not chan.get('available'))
                    if need_save:
                        marker_obj = {
                            'count': count,
                            'last_at': rstate.get('last_at') or now,
                            'next_at': None,
                            'delay_s': None,
                            'ceiling': True,
                            'reason': str(rep.get('deferred_reason') or '')[:240],
                            'last_deferred_at': rep.get('deferred_at'),
                            'last_channel': chan,
                        }
                        store.set_setting('delivery_retry:'+rid, json.dumps(marker_obj, ensure_ascii=False))
                        if not rstate.get('ceiling'):
                            store.log(None, 'REPORT_RETRY_CEILING',
                                      f'{rid}: plafon retry atins ({count}/{len(RETRY_BACKOFF_SECONDS)}); aștept eliberarea canalului Coordonator.')
                waiting_retries.append((rid, due_at, count, reason_code, str(rep.get('deferred_reason') or '')))
        unresolved={m['id']:m['state'] for m in rows if m['state']=='UNCERTAIN'
                    and eligible(m['id']) and not stop_fenced(store,m)}
        for item in last.get('pending_existing') or []:
            if not isinstance(item,dict):
                continue
            m=by_id.get(item.get('id'))
            if (m and eligible(m['id']) and not stop_fenced(store,m)
                    and m['state'] in ('REPORTED','FAILED','BLOCKED','CANCELLED','UNCERTAIN')):
                unresolved[m['id']]=m['state']
        unresolved_deferred={}
        for key, _val in store.db.execute("SELECT key,value FROM settings WHERE key LIKE 'deferred_reply:%' ORDER BY rowid").fetchall():
            rest = key.removeprefix('deferred_reply:')
            if ':' not in rest:
                continue
            rid, _digest = rest.rsplit(':', 1)
            if not rid.startswith('REP-') or report_archived(store, rid) or store.get_setting('report_reply:' + rid) or store.saved_reply_exists(rid, dismissed=True):
                continue
            raw_rep = store.get_setting('deferred_report:' + rid)
            try:
                rep_obj = json.loads(raw_rep) if raw_rep else None
            except (TypeError, ValueError):
                rep_obj = None
            if not isinstance(rep_obj, dict) or rep_obj.get('id') != rid or not store.held_report_current(rep_obj, followup=True):
                continue
            mids = [mid for mid in (rep_obj.get('mission_ids') or []) if mid in by_id and eligible(mid) and not stop_fenced(store, by_id[mid])]
            if not mids:
                continue
            unresolved_deferred[rid] = sorted(set(mids))
        # A specific blocked artifact is actionable only after verified change.
        # Existing checker reads evidence; it never creates execution authority.
        resolved=ap._verified_resolved_artifact_blocker(last) if last.get('outcome')=='BLOCKED' else None
        blocker=last.get('blocker')
        if blocker and not resolved and not (missing or rejected or unresolved or held):
            return False
        # Avoid occupying the report slot for an ordinary consultation when
        # a genuine result can be delivered instead.
        ready=[m for m in rows if m['state'] in ('RESULT_READY','FAILED','BLOCKED','CANCELLED','UNCERTAIN')
               and not store.report_held(m) and not mission_retired(store,m['id'])]
        if ready:
            return False
        if unsent:
            # Progressive retry of the exact original revision under its original ID,
            # strictly when proven unsent and backed by live channel availability after ceiling.
            _, rid, old, rstate, trigger = min(unsent, key=lambda item: (item[0], item[1]))
            new_count = rstate['count'] + 1
            next_delay = RETRY_BACKOFF_SECONDS[new_count] if new_count < len(RETRY_BACKOFF_SECONDS) else None
            next_at = (now + next_delay) if next_delay is not None else None
            marker_obj = {
                'count': new_count,
                'last_at': now,
                'next_at': next_at,
                'delay_s': next_delay,
                'ceiling': False,
                'reason': str(old.get('deferred_reason') or '')[:240],
                'last_deferred_at': old.get('deferred_at'),
                'last_channel': chan,
            }
            report = dict(old, ts=now)
            report.pop('deferred_at', None)
            report.pop('deferred_reason', None)
            if not restore_unsent_report(store, report, old, 'delivery_retry:' + rid, json.dumps(marker_obj, ensure_ascii=False)):
                return False
            detail = (
                f"{rid} · recuperare canal disponibil (#{new_count})"
                if trigger == 'CHANNEL_RECOVERED'
                else f"{rid} · încercare #{new_count}/{len(RETRY_BACKOFF_SECONDS)}"
                     + (f" (următorul backoff {next_delay}s)" if next_delay else " (plafon)")
                     + (f" · motiv: {old.get('deferred_reason','')[:120]}" if old.get('deferred_reason') else '')
            )
            store.log(None, 'REPORT_RETRY_UNSENT', detail)
            ap.pending_report = report
            ap.pending_report_ts = now
            queued_status = f'Reiau {rid} ({detail})'
        else:
            has_active_backoff = any(cnt >= 1 for _, _, cnt, _, _ in waiting_retries)
            if has_active_backoff or not outbound_allowed(store) or (not operator_requested and explicit_standby(store)):
                if waiting_retries:
                    wait_status = _format_waiting_retry_status(waiting_retries, now)
                else:
                    return False
            else:
                clarifications=clarification_ids(store)
                idle=not active
                if not (missing or rejected or unresolved or held or resolved or idle or clarifications or unresolved_deferred):
                    if waiting_retries:
                        wait_status = _format_waiting_retry_status(waiting_retries, now)
                    else:
                        return False
                else:
                    # Work progress is the generation, not a changing reply hash, timestamps
                    # in prose or the number of SYNC/DLG messages.
                    progress=[(m['id'],m['state'],m['attempt_id'],m['updated']) for m in rows
                              if not mission_retired(store,m['id'])]
                    artifact=(resolved['artifact']['artifact_id'],resolved['artifact']['sha256']) if resolved else None
                    fingerprint=sha256_text(json.dumps([sorted(progress),missing,sorted(rejected),
                        sorted(unresolved.items()),sorted(held.items()),sorted(conserved.items()),
                        sorted(unresolved_deferred.items()),artifact,clarifications],ensure_ascii=False))
                    previous=read('continuity_last_query')
                    if not operator_requested and not consultation_due(previous,fingerprint,now):
                        # Retry one time under the SAME ID only if no delivery intent exists.
                        # Ambiguous transport is never replayed without exact-turn evidence.
                        rid=previous.get('report_id')
                        deferred=read('deferred_report:'+str(rid))
                        if (previous.get('fingerprint')==fingerprint and rid and deferred
                                and not report_archived(store,rid) and not store.get_setting('report_reply:'+rid)
                                and not store.get_setting('delivery_intent:'+rid)
                                and not previous.get('retried') and now-float(previous.get('at',0))>=120):
                            report=dict(id=rid,text=deferred['text'],mission_ids=[],ts=now,
                                        authority_hash=deferred.get('authority_hash',''))
                            previous.update(at=now,retried=True)
                            if not restore_unsent_report(store,report,deferred,'continuity_last_query',json.dumps(previous)):
                                return False
                            ap.pending_report=report
                            ap.pending_report_ts=now
                            queued_status = 'Continuitate: consultare unică pentru situația curentă.'
                        else:
                            if (previous.get('fingerprint')==fingerprint and rid and deferred
                                    and not report_archived(store,rid) and not store.get_setting('report_reply:'+rid)
                                    and (previous.get('retried') or store.get_setting('delivery_intent:'+rid))
                                    and not store.get_setting('continuity_blocker:'+rid)):
                                with store.db:
                                    store.db.execute('INSERT OR IGNORE INTO settings(key,value) VALUES(?,?)',
                                                     ('continuity_blocker:'+rid,'DELIVERY_UNCONFIRMED'))
                                    store.db.execute('INSERT INTO events(at,mission,event,detail) VALUES(?,?,?,?)',
                                                     (now,None,'CONTINUITY_BLOCKED',rid+': livrare neconfirmată; fără retransmitere oarbă.'))
                            if waiting_retries:
                                wait_status = _format_waiting_retry_status(waiting_retries, now)
                            else:
                                return False
                    else:
                        lines=['NEXUS — continuare / reconciliere. Nicio relansare implicită.']
                        if last.get('outcome')=='ALREADY_REGISTERED':
                            lines.append('Ultimul răspuns a conținut doar misiuni deja înregistrate.')
                        if clarifications:
                            lines.append('Clarifică instrucțiunile neacceptate (SHA-256): '+', '.join(clarifications)+
                                         '. Folosește operational_directives cu WAIT_FOR_REPORT, RESUME_COMMUNICATION, CONTINUE_INDEPENDENT sau REFRESH_CODEX.')
                        if missing:
                            lines.append('Mandate indicate restante, absente local: '+', '.join(missing)+'.')
                        if conserved:
                            lines.append('Mandate istorice conservate, fără autorizare de relansare: '+ '; '.join(
                                rid+'/'+','.join(ids) for rid,ids in sorted(conserved.items()))+'.')
                        for mid,r in sorted(rejected.items()):
                            lines.append(mid+' BLOCKED_EXECUTOR; '+str(r.get('reason') or '')[:240]+
                                         '; executori autorizați: '+(', '.join(r.get('requested') or []) or 'UNKNOWN')+'.')
                        if unresolved:
                            lines.append('Stări care contrazic lista restantă: '+', '.join(mid+'/'+st for mid,st in sorted(unresolved.items()))+'.')
                        if held:
                            lines.append('Rapoarte curente neconfirmate (nu retransmit): '+ '; '.join(
                                rid+'/'+','.join(ids) for rid,ids in sorted(held.items()))+'.')
                        if unresolved_deferred:
                            lines.append('Rapoarte cu răspuns tardiv neconfirmat (emite decizia JSON completă sau report_dispositions ARCHIVED): ' + '; '.join(
                                f"{rid}/({','.join(mids) or '-'})" for rid, mids in sorted(unresolved_deferred.items())) + '.')
                        if resolved:
                            blocker_obj = resolved.get('blocker') or {}
                            next_obj = resolved.get('next_mission') or {}
                            art_obj = resolved.get('artifact') or {}
                            ctx_parts = []
                            if blocker_obj.get('id'):
                                ctx_parts.append('blocker ' + str(blocker_obj['id']))
                            if next_obj.get('id'):
                                ctx_parts.append('next_mission ' + str(next_obj['id']))
                            if art_obj.get('mission_id'):
                                ctx_parts.append('misiune sursă ' + str(art_obj['mission_id']))
                            prefix = f" ({', '.join(ctx_parts)})" if ctx_parts else ''
                            lines.append(
                                f"Precondiție artefact verificată{prefix}: "
                                f"{artifact[0]} ({art_obj.get('transfer_status') or 'DELIVERED_VERIFIED'}) SHA-256 {artifact[1]}. "
                                f"Nicio misiune nu a fost importată automat."
                            )
                        if idle:
                            lines.append('Nu există execuții eligibile active. Emite următoarele misiuni independente sau confirmă motivul așteptării.')
                        else:
                            lines.append('Activități active: '+', '.join(m['id']+'/'+m['state'] for m in active)+'.')
                        lines.append('Emite un singur JSON cu missions, pending_missions și status. '
                                     'Închide explicit incidentele rezolvate în mission_dispositions: '
                                     '[{"id":"M-...","status":"CLOSED" sau "WITHDRAWN","reason":"..."}]. '
                                     'Pentru rapoarte istorice care nu mai necesită reconciliere: report_dispositions: '
                                     '[{"id":"REP-...","status":"ARCHIVED","reason":"..."}]. '
                                     'Arhivarea nu confirmă primirea. Reemiterea necesită ID nou și supersedes. '
                                     'Directive operaționale disponibile: operational_directives cu WAIT_FOR_REPORT, RESUME_COMMUNICATION, '
                                     'CONTINUE_INDEPENDENT, REFRESH_CODEX. Dacă proiectul este terminat, roadmap_complete: true.')
                        if store.get_setting('coord_advisory_brief', '1') == '1':
                            try:
                                from nexus_decision_advisory import build_coordinator_predecision_brief
                                brief = build_coordinator_predecision_brief(ap, topic=reason or 'continuity')
                                if brief:
                                    lines.append(brief)
                            except Exception:
                                pass
                        rid='SYNC-'+uuid.uuid4().hex
                        report=dict(id=rid,text='\n'.join(lines),mission_ids=[],ts=now,
                                    authority_hash=store.get_setting('coordinator_last_hash',''),
                                    operator_requested=bool(operator_requested))
                        marker=json.dumps(dict(at=now,fingerprint=fingerprint,report_id=rid))
                        with store.db:
                            store.db.executemany('INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',
                                [('pending_report_json',json.dumps(report,ensure_ascii=False)),('continuity_last_query',marker)])
                            for digest in clarifications:
                                store.db.execute('INSERT OR REPLACE INTO settings(key,value) VALUES(?,?)',
                                                 ('directive_clarification:'+digest,rid))
                            store.db.execute('INSERT INTO events(at,mission,event,detail) VALUES(?,?,?,?)',
                                             (now,None,'COORD_CONTINUITY_QUERY',rid))
                        ap.pending_report=report
                        ap.pending_report_ts=now
                        queued_status = 'Continuitate: consultare unică pentru situația curentă.'
    if wait_status:
        ap._set_status(wait_status)
        return False
    ap._set_status(queued_status or 'Continuitate: consultare unică pentru situația curentă.')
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
        if (not ap.enabled or ap.report_load_error
                or store.get_setting('auto_sync_coordinator','1')!='1'):
            return False
        from nexus_orchestrator import _read_team_mapping
        origin = _norm_url(_read_team_mapping(desk).get('COORDONATOR'))
        if not origin:
            return False
        # The exact-turn marker is written only by the validated historical
        # ingest path. Never try to promote a watch-only response.
        for key, _ in store.db.execute(
                "SELECT key,value FROM settings WHERE key LIKE 'historical_reply:%' ORDER BY rowid DESC").fetchall():
            rid, sep, digest = key.removeprefix('historical_reply:').partition(':')
            if not sep or report_archived(store,rid) or store.get_setting('report_reply:' + rid):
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
