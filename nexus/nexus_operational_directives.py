"""Deterministic operational directives on the existing SQLite authority."""
import hashlib
import json
import math
import re
import unicodedata

KEY = 'coordinator_communication_directive'
COMMANDS = {'WAIT_FOR_REPORT','RESUME_COMMUNICATION','CONTINUE_INDEPENDENT','REFRESH_CODEX'}
OUTCOMES = {'RESULT_READY','FAILED','BLOCKED','CANCELLED','UNCERTAIN'}


def read(store, key):
    try:
        obj=json.loads(store.get_setting(key,'{}'))
        return obj if isinstance(obj,dict) else {}
    except (ValueError,TypeError):
        return {}


def write(store,key,obj):
    store.db.execute('INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',
                     (key,json.dumps(obj,ensure_ascii=False)))


def _strip_json_code_wrapper(s):
    s = s.strip()
    if s.startswith('\x60'*3):
        return re.sub(r'^\x60{3}(?:json)?\s*|\s*\x60{3}$', '', s, flags=re.I).strip()
    if re.match(r'^json\s*(?:\r?\n|\s+)(?:(?:copy(?:\s+code)?|copiaz[ăa](?:\s+codul)?)\s*(?:\r?\n|\s+))?\{', s, flags=re.I):
        return re.sub(r'^json\s*(?:\r?\n|\s+)(?:(?:copy(?:\s+code)?|copiaz[ăa](?:\s+codul)?)\s*(?:\r?\n|\s+))?(?=\{)', '', s, count=1, flags=re.I).strip()
    return s


def parse(text):
    """Entire direct sentence or explicit top-level field; never worker prompts."""
    if not isinstance(text,str):
        return (),False
    v=_strip_json_code_wrapper(text.replace('\u00a0',' ').replace('\u200b','').replace('\ufeff',''))
    if v.startswith('{'):
        try:
            obj=json.loads(v)
        except ValueError:
            # Tolerate only an exact DOM-duplicated copy of the same JSON object
            # (e.g. "JSON\n{...}\n\nJSON\n{...}"), never mismatched or trailing text.
            obj=None
            try:
                first_obj,end_pos=json.JSONDecoder().raw_decode(v)
                rest=_strip_json_code_wrapper(v[end_pos:])
                if rest.startswith('{') and json.loads(rest)==first_obj:
                    obj=first_obj
            except ValueError:
                obj=None
            if obj is None:
                return (),'operational_directives' in v
        if not isinstance(obj,dict) or 'operational_directives' not in obj:
            return (),False
        items=obj['operational_directives']
        if (not isinstance(items,list) or not items or len(items)>4
                or any(not isinstance(x,str) or x not in COMMANDS for x in items)
                or len(set(items))!=len(items)
                or {'WAIT_FOR_REPORT','RESUME_COMMUNICATION'}<=set(items)):
            return (),True
        return tuple(items),False
    v=''.join(c for c in unicodedata.normalize('NFKD',v.lower()) if not unicodedata.combining(c))
    v=v.strip().rstrip('.!')
    addressed=bool(re.match(r'^nexus[, :]',v))
    v=re.sub(r'^(?:nexus[, :]\s*)?(?:te rog\s+|please\s+)?','',v)
    patterns=(
        ('WAIT_FOR_REPORT',r"(?:nu(?:-mi| imi)? (?:trimite|transmite) nimic pana (?:cand )?nu ai un raport gata|do not send anything until (?:a )?(?:result )?report is ready|don't send anything until (?:a )?(?:result )?report is ready)"),
        ('RESUME_COMMUNICATION',r'(?:reia comunicarea normala|resume normal communication)'),
        ('CONTINUE_INDEPENDENT',r'(?:continua activitatile independente|continue independent (?:work|activities))'),
        ('REFRESH_CODEX',r'(?:actualizeaza disponibilitatea codex|refresh codex availability|update codex availability)'),
    )
    for command,pattern in patterns:
        if re.fullmatch(pattern,v):
            return (command,),False
    return (),bool(addressed or re.match(r'^(?:nu(?:-mi| imi)? (?:trimite|transmite)|do not send|resume communication|actualizeaza|refresh codex)\b',v))


def codex_snapshot(store,now):
    """Refresh local evidence, without starting an executor or resetting quota."""
    cached=read(store,'codex_limits_v1')
    def number(v):
        return float(v) if type(v) in (int,float) and math.isfinite(v) else None
    stamp=number(cached.get('at'))
    until=number(cached.get('until'))
    if until is not None and until>now:
        state='COOLDOWN'
    elif stamp is None or not 0<=now-stamp<=660 or type(cached.get('limited')) is not bool:
        state='UNKNOWN'
    else:
        state='LIMITED_OBSERVED' if cached['limited'] else 'QUOTA_AVAILABLE_OBSERVED'
    return dict(state=state,source='codex_limits_v1',refreshed_at=now,
                observed_at=stamp,cooldown_until=until,windows=cached.get('windows',{}),
                runtime='UNKNOWN',probe_performed=False)


def apply(store,text,digest,origin,now,*,valid_group=True,turn_id=None):
    """Caller owns live mapped Coordinator import transaction."""
    commands,unclear=parse(text)
    if not commands and not unclear:
        return
    if not origin or hashlib.sha256(text.encode()).hexdigest()!=digest:
        raise ValueError('Directivă fără origine/hash.')
    # A stable fresh turn can repeat the same text intentionally; legacy
    # clients without a turn identifier retain the conservative digest fence.
    identity=hashlib.sha256((origin+'\n'+turn_id).encode()).hexdigest() if turn_id else digest
    key='coordinator_directive_evidence:'+identity
    seen=read(store,key)
    if seen:
        if seen.get('digest')!=digest:
            raise ValueError('Identitatea turei a fost deja folosită.')
        return
    if not turn_id and store.get_setting('directive_seen_digest:'+digest):
        return
    record=dict(commands=list(commands),origin=origin,digest=digest,at=now,text=text,
                turn_id=turn_id,state='APPLIED')
    write(store,'directive_seen_digest:'+digest,dict(identity=identity))
    if unclear or not valid_group:
        record.update(commands=[],state='CLARIFICATION_REQUIRED')
        write(store,key,record)
        return
    write(store,key,record)
    for command in commands:
        if command in ('WAIT_FOR_REPORT','RESUME_COMMUNICATION'):
            old=read(store,KEY)
            waiting=command=='WAIT_FOR_REPORT'
            write(store,KEY,dict(version=int(old.get('version',0))+1,
                mode='WAIT_FOR_REPORT' if waiting else 'NORMAL',
                condition='CORRELATED_RESULT_RECEIPT' if waiting else None,
                scope='COORDINATOR_OUTBOUND',origin=origin,digest=digest,at=now,turn_id=turn_id,
                state='ACTIVE' if waiting else 'REVOKED'))
        elif command=='REFRESH_CODEX':
            snapshot=codex_snapshot(store,now)
            write(store,'coordinator_codex_refresh',dict(snapshot,request_id=identity,digest=digest,origin=origin))
            write(store,'operational_request:'+identity,dict(digest=digest,request_id=identity,
                origin=origin,at=now,kinds=['executor_status'],executor_explicit=True,
                durable_refresh=True,text=text))
        # CONTINUE_INDEPENDENT never overrides external STOP/PAUSE.
    store.db.execute('INSERT INTO events(at,mission,event,detail) VALUES(?,?,?,?)',
                     (now,None,'COORD_DIRECTIVE',digest+': '+','.join(commands)))


def quiet(store):
    return read(store,KEY).get('mode')=='WAIT_FOR_REPORT'


def qualifying_result(store,report):
    if not isinstance(report,dict) or not str(report.get('id','')).startswith('REP-'):
        return False
    ids=report.get('mission_ids')
    versions=report.get('result_versions')
    return bool(isinstance(ids,list) and ids and all(isinstance(mid,str) and mid for mid in ids)
        and isinstance(report.get('text'),str) and report['text'].strip()
        and isinstance(versions,dict) and len(ids)==len(set(ids)) and set(ids)==set(versions)
        and all((m:=store.get(mid)) and m['state'] in OUTCOMES
                and m.get('source') not in ('ui:local_chat','chat_ui')
                and m['updated']==versions[mid] for mid in ids))


def outbound_allowed(store,report=None):
    return not quiet(store) or qualifying_result(store,report)


def bind(store,report,origin):
    """Called with the one-shot send permit, in its transaction."""
    if quiet(store):
        if not origin or not qualifying_result(store,report):
            raise ValueError('Comunicare suspendată până la raport.')
        d=read(store,KEY)
        write(store,'directive_delivery:'+report['id'],
              dict(version=d['version'],origin=origin,versions=report['result_versions']))


def release(store,report,now):
    """Called only inside a correlated result receipt transaction."""
    d=read(store,KEY)
    rid=report.get('id','')
    b=read(store,'directive_delivery:'+rid)
    if (d.get('mode')!='WAIT_FOR_REPORT' or not b or b.get('version')!=d.get('version')
            or b.get('versions')!=report.get('result_versions')
            or not report.get('mission_ids') or not store.get_setting('report_reply:'+rid)
            or not store.get_setting('delivery_intent:'+rid)
            or b.get('origin')!=store.get_setting('delivery_origin:'+rid)):
        return False
    d.update(mode='NORMAL',state='SATISFIED',satisfied_by=rid,satisfied_at=now)
    write(store,KEY,d)
    return True


def clarification_ids(store):
    ids=[]
    for key,raw in store.db.execute("SELECT key,value FROM settings WHERE key LIKE 'coordinator_directive_evidence:%'"):
        try:
            obj=json.loads(raw)
        except (ValueError,TypeError):
            continue
        if isinstance(obj,dict) and obj.get('state')=='CLARIFICATION_REQUIRED':
            digest=key.rsplit(':',1)[-1]
            rid=store.get_setting('directive_clarification:'+digest)
            if not rid or not (store.get_setting('report_reply:'+rid) or store.get_setting('delivery_intent:'+rid)):
                ids.append(digest)
    return sorted(ids)
