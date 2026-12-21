"""NAZERA chat handover. The old conversation remains authoritative until the identity reply."""
import hashlib
import json
import re
import time
import uuid

from nexus_conversations import valid_url, cid
from nexus_ollama import WORKER_AGENTS

PROJECT = re.compile(r'(https://chatgpt\.com/g/g-p-[0-9a-f]{32}-nazera)/c/[A-Za-z0-9_-]+')
ROLE = re.compile(r'[A-Z][A-Z0-9_]{0,62}')
PREFIX = 'chat_handover:'
VERSION = '0.9.23.0'
PROTOCOL = 2
TOKEN = re.compile(r'[A-Za-z0-9_-]{1,100}')
MESSAGE = re.compile(r'[A-Za-z0-9_.:-]{1,180}')
RENAME_LIMIT = 3


def project(url):
    m = PROJECT.fullmatch(valid_url(url))
    if not m:
        raise ValueError('Adresa nu este o conversație din proiectul NAZERA.')
    return m[1]


def identity(store, role, rid, brief):
    # The full local snapshot can contain prompts, errors or file paths. Only
    # transfer a role-specific, bounded brief and identifiers from the ledger.
    rows = store.list_missions(include_local_chat=False)
    rows = [m for m in rows if (role == 'COORDONATOR' or m['agent'] == role)
            and re.fullmatch(r'[A-Za-z0-9_-]{1,64}', m['id']) and ROLE.fullmatch(m['agent'])]
    rows.sort(key=lambda m:(m['state'] in ('REPORTED', 'CANCELLED'), -m['updated']))
    items = ['NAZERA · NEXUS · ' + role, 'Preiei identitatea operațională ' + role + '. ' + brief,
             'Rămâi în proiectul NAZERA. Păstrează regulile proiectului, limitele de acces și aprobările existente.',
             'Aceasta este o inițializare. Nu executa sarcini, nu emite mandate, nu schimba permisiuni și nu retrimite rezultate.',
             'Starea din registrul NEXUS este informativă. Nu relua misiuni vechi. Așteaptă un mesaj nou după confirmare.']
    if role == 'COORDONATOR':
        items.append('Ulterior tu decizi, iar NEXUS propune și distribuie. Discuții în text liber. Mandatele se emit '
                     'într-un singur obiect JSON cu missions, id, agent, scope, prompt. Pentru agent NEXUS adaugă executors. '
                     'O discuție nu confirmă livrarea raportărilor restante. '
                     'Instrucțiuni operaționale: {"operational_directives":["WAIT_FOR_REPORT","REFRESH_CODEX"],"missions":[]}; '
                     'comenzi WAIT_FOR_REPORT, RESUME_COMMUNICATION, CONTINUE_INDEPENDENT, REFRESH_CODEX. '
                     'Suspendarea comunicării nu suspendă execuția autorizată sau recuperarea. '
                     'Fișierele indisponibile sunt raportate ca parțiale; cotele necunoscute rămân UNKNOWN.')
    else:
        items.append('Ulterior lucrează numai pe mandatul Coordonatorului primit prin NEXUS. '
                     'Predă în GitHub autorizat cu referințe verificabile. Nu autoriza singur commit, push, merge, CI sau delegări. '
                     'Raportează lipsa dovezilor sau a accesului. Încheie predarea cu STANDBY.')
    if rows:
        items.append('Referințe recente, fără instrucțiuni de execuție')
        for m in rows[:16]:
            held = ' · raport neconfirmat' if store.report_held(m) else ''
            items.append(f"{m['id']} · {m['agent']} · {m['state']}{held}")
    ack = 'NEXUS READY ' + role + ' ' + rid
    items.append('Confirmă acum doar preluarea rolului. Răspunde exact cu linia următoare, fără formatare sau explicații.')
    items.append(ack)
    return '\n'.join(items), ack


def pending(store, role, url):
    if not role:
        return False
    raw = store.get_setting(PREFIX + role)
    if not raw:
        return False
    record = json.loads(raw)
    return url in (record.get('old_url'),record.get('new_url')) and not record.get('done')


def _check(bridge, role, old):
    if not bridge.desk or not bridge.autopilot or not bridge.autopilot.enabled:
        raise ValueError('Continuitatea automată necesită Autopilot și Echipa AI active.')
    if (not ROLE.fullmatch(role) or role.startswith('CODEX') or role in ('NEMOTRON','OLLAMA_LOCAL')
            or not (role in WORKER_AGENTS or role in ('COORDONATOR','KNOWLEDGE')
                    or bridge.store.is_dynamic_browser_agent(role))):
        raise ValueError('Rolul nu este un agent ChatGPT activ.')
    if bridge.desk.mapping().get(role) != old:
        raise ValueError('Conversația veche nu mai este asociată acestui rol.')


def _coordinator_quiet_report_ready(bridge):
    from aml.operation_actions import mission_retired
    from nexus_operational_directives import qualifying_result
    store = getattr(bridge, 'store', None)
    ap = getattr(bridge, 'autopilot', None)
    rep = getattr(ap, 'pending_report', None) if ap else None
    if not store or not ap or not ap.enabled or not rep:
        return False
    rid = str(rep.get('id') or '')
    if not rid.startswith('REP-'):
        return False
    if store.get_setting('delivery_intent:' + rid) or store.get_setting('report_reply:' + rid):
        return False
    if not qualifying_result(store, rep):
        return False
    return all(not mission_retired(store, mid) for mid in rep.get('mission_ids') or ())


def _mutation_allowed(bridge, role):
    from aml.operation_actions import coordinator_execution_paused
    from nexus_operational_directives import outbound_allowed
    if not bridge.autopilot or not bridge.autopilot.enabled or coordinator_execution_paused(bridge.store):
        return False
    if role != 'COORDONATOR':
        return True
    return bool(outbound_allowed(bridge.store) or _coordinator_quiet_report_ready(bridge))


def _prepare_work(store, role, old):
    held = []
    movable = {}
    for m in store.list_missions('DISPATCHED', include_local_chat=False):
        if m['agent'] != role:
            continue
        aid, mid = m.get('attempt_id'), m['id']
        if (aid and store.get_setting('delivery_protocol:' + aid) == old
                and not store.get_setting('delivery_intent:' + aid)):
            movable[mid] = aid
            continue
        # The click might have succeeded before the banner appeared. Preserve evidence.
        store.db.execute("UPDATE missions SET state='UNCERTAIN',error=?,updated=? WHERE id=? AND state='DISPATCHED'",
                         ('Limită chat. Verifică încercarea din conversația veche înainte de reluare.',time.time(),mid))
        held.append(mid)
    return held, movable


def begin(bridge, body, briefs, snapshot):
    role = str(body.get('role') or '')
    old = valid_url(body.get('conversation_url'))
    base = project(old)
    if body.get('bridge_version') != VERSION or body.get('limit') != 'MAX_CONVERSATION_LENGTH':
        raise ValueError('Reîncarcă extensia NEXUS și fila cu limita explicită.')
    store, ap = bridge.store, bridge.autopilot
    if not ap:
        raise ValueError('Autopilot indisponibil.')
    with ap._lock, store._lock:
        _check(bridge, role, old)
        if not _mutation_allowed(bridge, role):
            raise ValueError('Rotire suspendată prin control operațional.')
        mid = body.get('mission_id')
        if mid and role != 'COORDONATOR':
            mission = store.get(mid)
            if not mission or mission['agent'] != role:
                raise ValueError('Misiunea nu aparține rolului cu limită.')
        key = PREFIX + role
        record = json.loads(store.get_setting(key,'{}'))
        if record.get('old_url') != old or record.get('done'):
            rid = 'ROT-' + uuid.uuid4().hex
            with store.db:
                store.db.execute('BEGIN IMMEDIATE')
                held, movable = _prepare_work(store, role, old)
                prompt, ack = identity(store, role, rid, briefs.get(role, 'Agent specializat din echipa NAZERA.'))
                record = dict(role=role, rotation_id=rid, old_url=old, project_url=base+'/project',
                              prompt=prompt, ack=ack, created=time.time(), held=held, movable=movable,
                              protocol=PROTOCOL, title=role)
                store.db.execute('INSERT OR REPLACE INTO settings(key,value) VALUES(?,?)',
                                 (key,json.dumps(record,ensure_ascii=False)))
                store.db.execute('INSERT INTO events(at,mission,event,detail) VALUES(?,?,?,?)',
                                 (time.time(),mid or None,'CHAT_LIMIT_REACHED',
                                  f'{role} · continuitate NAZERA pregătită · {len(held)} încercări incerte'))
        rep = dict(ap.pending_report or {}) if role == 'COORDONATOR' else {}
    if rep and store.get_setting('delivery_intent:'+rep['id']):
        if store.get_setting('report_reply:'+rep['id']):
            ap.ack_report(rep['id'])
        else:
            ap.defer_pending_report(rep['id'],'Limită la Coordonator. Păstrez livrarea veche, fără retransmitere.')
    try:
        snap_path, _ = snapshot(store, desk=bridge.desk, role=role)
    except OSError:
        # The role brief and its ID are already persisted. The optional local
        # Markdown export should not stop an otherwise verifiable handover.
        snap_path = ''
        store.log(None,'CHAT_SNAPSHOT_WARNING',role + ' · exportul local de continuitate nu a putut fi scris.')
    if bridge.on_change:
        bridge.on_change()
    return dict(ok=True, rotation={k:record[k] for k in ('rotation_id','old_url','role','project_url')},
                sent=bool(record.get('submitted')), snapshot_path=str(snap_path), uncertain=record['held'])


def _load(bridge, body):
    role = str(body.get('role') or '')
    if not ROLE.fullmatch(role):
        raise ValueError('Rol invalid.')
    record = json.loads(bridge.store.get_setting(PREFIX+role,'{}'))
    if (not record or record['rotation_id'] != body.get('rotation_id')
            or record['old_url'] != body.get('old_url') or record['role'] != role):
        raise ValueError('Transferul nu corespunde rolului și conversației inițiale.')
    return record


def _save(store, r):
    store.set_setting(PREFIX+r['role'], json.dumps(r, ensure_ascii=False))


def _bind(r, body, url):
    token = body.get('binding')
    if body.get('protocol') != PROTOCOL or not isinstance(token,str) or not TOKEN.fullmatch(token):
        raise ValueError('Protocolul transferului necesită extensia actualizată.')
    if r.get('binding') and r['binding'] != token:
        raise ValueError('Transferul aparține altei file.')
    if not r.get('binding'):
        if url != r['project_url'] and not r.get('intent'):
            raise ValueError('Fila nouă nu a fost inițializată.')
        r['binding'] = token
    return token


def _destination(r, url):
    return project(url) == project(r['old_url']) and cid(url) != cid(r['old_url'])


def _observe(r, body, url):
    if (not r.get('intent') or not _destination(r,url) or body.get('prompt') != r['prompt']
            or not isinstance(body.get('user_msg_id'),str) or not MESSAGE.fullmatch(body['user_msg_id'])):
        raise ValueError('Tura inițială nu este confirmată.')
    observed = dict(url=url,user_msg_id=body['user_msg_id'])
    if r.get('submitted') and r['submitted'] != observed:
        raise ValueError('Există deja o altă tură inițială.')
    r['submitted'] = observed


def context(bridge, body, *, claim=False):
    ap, store = bridge.autopilot, bridge.store
    if not ap or not bridge.desk:
        raise ValueError('Autopilot indisponibil.')
    with ap._lock, store._lock:
        r = _load(bridge, body)
        url = body.get('page_url')
        # Opening is still on the old tab: check the exact pending rotation
        # without binding a new tab or issuing another send reservation.
        if body.get('stage') == 'open_authority':
            if (claim or body.get('protocol') != PROTOCOL or url != r['old_url']
                    or body.get('project_url') != r['project_url']
                    or body.get('binding') != r['rotation_id']
                    or (r.get('binding') and r['binding'] != body['binding'])
                    or r.get('done') or bridge.desk.mapping().get(r['role']) != url):
                raise ValueError('Deschiderea nu corespunde transferului activ.')
            allowed = _mutation_allowed(bridge,r['role'])
            if allowed:
                _check(bridge,r['role'],url)
            return dict(ok=True,allowed=allowed)
        before = json.dumps(r,sort_keys=True)
        _bind(r, body, url)
        current = bridge.desk.mapping().get(r['role'])
        stage = body.get('stage','context')
        gate = {'allowed': False}
        if url == r['project_url']:
            gate = bridge.guard.check(url, body.get('guard') or {},
                rotation_origin=r['old_url'])
        allowed = _mutation_allowed(bridge,r['role'])
        if url == r['project_url'] and not gate['allowed']:
            allowed = False
        if r.get('done'):
            if claim or url != r['new_url'] or current != url:
                raise ValueError('Transfer deja finalizat sau asociere schimbată.')
            granted = False
            if stage == 'title_verified':
                if body.get('title') != r['role']:
                    raise ValueError('Titlu neconfirmat.')
                if r.get('rename_status') != 'VERIFIED':
                    r['rename_status'] = 'VERIFIED'
                    _save(store,r)
                    store.log(None,'CHAT_TITLE_VERIFIED',r['role'])
            elif stage == 'rename_attempt':
                if (allowed and r.get('rename_status') != 'VERIFIED'
                        and r.get('rename_attempts',0)<RENAME_LIMIT
                        and time.time()>=r.get('rename_retry_at',0)):
                    r['rename_attempts']=r.get('rename_attempts',0)+1
                    r['rename_retry_at']=time.time()+15
                    r['rename_status']='PENDING'
                    _save(store,r)
                    granted=True
            elif stage == 'rename_pending':
                if r.get('rename_status') != 'VERIFIED':
                    r['rename_status']='PENDING'
                    _save(store,r)
                    store.log(None,'CHAT_TITLE_PENDING',r['role']+' · asociere confirmată, titlu neconfirmat')
            elif stage != 'context':
                raise ValueError('Etapă invalidă.')
            if before != json.dumps(r,sort_keys=True):
                _save(store,r)
            return dict(ok=True,done=True,allowed=allowed,title=r['role'],granted=granted,
                        rename_status=r.get('rename_status','PENDING'),
                        rename_attempts=r.get('rename_attempts',0),rename_limit=RENAME_LIMIT)
        registered = bool(r.get('new_url') and url == r['new_url'] == current)
        if not registered:
            # Read-only observation/reconciliation remains possible while paused;
            # only mutations require current authority.
            if current != r['old_url']:
                raise ValueError('Conversația veche nu mai este asociată acestui rol.')
        if url != r['project_url']:
            if claim or not r.get('intent') or not _destination(r,url):
                raise ValueError('Pagina nu corespunde transferului NAZERA.')
            if r.get('submitted') and r['submitted']['url'] != url:
                raise ValueError('Destinația transferului s-a schimbat.')
        granted = False
        legacy = bool(r.get('intent') and not r.get('action_id'))
        if claim:
            _check(bridge,r['role'],r['old_url'])
            if stage != 'arm' or not r.get('prepared') or not allowed or registered or r.get('submitted') or legacy:
                raise ValueError('Trimiterea nu este autorizată sau este incertă.')
            action = body.get('action_id')
            if not isinstance(action,str) or not TOKEN.fullmatch(action):
                raise ValueError('Identificator de acțiune invalid.')
            if r.get('action_id') and r['action_id'] != action:
                raise ValueError('Altă acțiune de inițializare este deja rezervată.')
            gate = bridge.guard.check(url, body.get('guard') or {}, attempt=action, rotation_origin=r['old_url'],
                                      rotation_role=r['role'])
            if not gate['allowed']:
                raise ValueError('Rotation guard denied')
            if not r.get('intent'):
                r.update(intent=time.time(),action_id=action)
            # Same grant may be read again; the bound extension holds the
            # independent durable one-click fence before invoking the UI.
            granted = True
        elif stage == 'prepared':
            if url != r['project_url'] or not allowed or legacy or r.get('submitted'):
                raise ValueError('Ciorna nu este autorizată.')
            r['prepared'] = r.get('prepared') or time.time()
        elif stage == 'action_fenced':
            if not r.get('intent') or url != r['project_url']:
                raise ValueError('Acțiune neconfirmată.')
            r['action_fenced'] = r.get('action_fenced') or time.time()
        elif stage == 'submitted':
            _observe(r,body,url)
            bridge.guard.submitted(r['project_url'], r.get('action_id'))
        elif stage == 'diagnostic':
            code=body.get('code')
            if code not in ('SEND_DRAFT_MISMATCH','SEND_COMPOSER_MISSING','SEND_UI_BUSY',
                            'SEND_BUTTON_NOT_CONFIRMED','SEND_GUARD_CHANGED','SEND_NOT_ARMED',
                            'SEND_INSERT_FAILED','SEND_ATTEMPT_UNKNOWN','LEGACY_SEND_UNKNOWN',
                            'SEND_PRECLICK_LIMIT'):
                raise ValueError('Diagnostic invalid.')
            if r.get('diagnostic') != code:
                r['diagnostic']=code
                _save(store,r)
                store.log(None,'CHAT_ROTATION_DIAGNOSTIC',r['role']+' · '+code)
        elif stage != 'context':
            raise ValueError('Etapă invalidă.')
        if before != json.dumps(r,sort_keys=True):
            _save(store,r)
        return dict(ok=True,guard=gate,granted=granted,allowed=allowed,sent=bool(r.get('submitted')),
                    intent=bool(r.get('intent')),legacy=legacy,action_id=r.get('action_id'),
                    mapping_committed=registered,
                    prompt=r['prompt'],ack=r['ack'],title=r['role'])


def finish(bridge, body):
    ap, store = bridge.autopilot, bridge.store
    if not ap or not bridge.desk:
        raise ValueError('Bridge indisponibil.')
    with ap._lock, store._lock:
        r = _load(bridge, body)
        old, role, new = r['old_url'], r['role'], valid_url(body.get('new_url'))
        _bind(r,body,new)
        if (not r.get('intent') or not _destination(r,new)
                or body.get('reply') != r['ack'] or body.get('prompt') != r['prompt']
                or r.get('submitted') != dict(url=new,user_msg_id=body.get('user_msg_id'))
                or body.get('msg_id') == body.get('user_msg_id')
                or not isinstance(body.get('msg_id'),str) or not MESSAGE.fullmatch(body['msg_id'])
                or (r.get('msg_id') and r['msg_id'] != body['msg_id'])):
            raise ValueError('Nu există o confirmare completă a identității în noul chat NAZERA.')
        current = bridge.desk.mapping().get(role)
        if r.get('done'):
            if r['new_url'] != new or current != new:
                raise ValueError('Identitate deja asociată altei conversații.')
            return dict(ok=True,role=role,new_url=new,deduplicated=True,rename_status=r.get('rename_status','PENDING'))
        if r.get('new_url') and r['new_url'] != new:
            raise ValueError('Există deja o altă confirmare pentru transfer.')
        if current == old:
            _check(bridge, role, old)
            if not _mutation_allowed(bridge,role):
                raise ValueError('Asociere suspendată prin control operațional.')
            if any(cid(url) == cid(new) for url in bridge.desk.mapping().values()):
                raise ValueError('Conversația nouă este deja folosită.')
            # Store the verified destination before the compare-and-swap. A lost
            # acknowledgement can finish the same transition without another send.
            r.update(new_url=new,msg_id=body['msg_id'])
            store.set_setting(PREFIX+role,json.dumps(r,ensure_ascii=False))
            bridge.desk.register(role,new,expected_url=old)
        elif current != new or r.get('new_url') != new:
            raise ValueError('Asocierea a fost schimbată de operator.')
        moved = []
        with store.db:
            store.db.execute('BEGIN IMMEDIATE')
            for mid, aid in r['movable'].items():
                m = store.get(mid)
                if (m and m['state']=='DISPATCHED' and m['attempt_id']==aid and m['agent']==role
                        and not store.get_setting('delivery_intent:'+aid)):
                    changed = store.db.execute('UPDATE settings SET value=? WHERE key=? AND value=?',
                                               (new,'delivery_protocol:'+aid,old))
                    if changed.rowcount:
                        moved.append(aid)
            registry = store.dynamic_agents()
            if isinstance(registry.get(role),dict) and registry[role].get('type')=='ChatGPT Browser':
                registry[role]['url'] = new
                store.db.execute('UPDATE settings SET value=? WHERE key=?',
                                 (json.dumps(registry,ensure_ascii=False),'dynamic_agent_registry'))
            r.update(done=time.time(),rename_status='PENDING',title=role,prompt_digest=hashlib.sha256(r['prompt'].encode()).hexdigest())
            store.db.execute('UPDATE settings SET value=? WHERE key=?',(json.dumps(r,ensure_ascii=False),PREFIX+role))
            store.db.execute('INSERT INTO events(at,mission,event,detail) VALUES(?,?,?,?)',
                             (time.time(),None,'CHAT_ROTATED',f'{role} · identitate confirmată · {old} → {new}'))
        with bridge._trace_lock:
            bridge.tab_polls.pop(role,None)
            if role == 'COORDONATOR':
                bridge._coord_channel = {'available': False, 'stage': 'ROTATED', 'url': '', 'poll_ts': 0.0, 'available_since': 0.0}
            for aid in moved:
                bridge.delivery_seen[aid] = 0
    if bridge.on_change:
        bridge.on_change()
    return dict(ok=True,role=role,new_url=new,rename_status='PENDING')
