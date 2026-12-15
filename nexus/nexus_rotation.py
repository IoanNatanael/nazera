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
VERSION = '0.9.22.4'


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
    return record['old_url'] == url and not record.get('done')


def _check(bridge, role, old):
    if not bridge.desk or not bridge.autopilot or not bridge.autopilot.enabled:
        raise ValueError('Continuitatea automată necesită Autopilot și Echipa AI active.')
    if (not ROLE.fullmatch(role) or role.startswith('CODEX') or role in ('NEMOTRON','OLLAMA_LOCAL')
            or not (role in WORKER_AGENTS or role in ('COORDONATOR','KNOWLEDGE')
                    or bridge.store.is_dynamic_browser_agent(role))):
        raise ValueError('Rolul nu este un agent ChatGPT activ.')
    if bridge.desk.mapping().get(role) != old:
        raise ValueError('Conversația veche nu mai este asociată acestui rol.')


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
        from nexus_operational_directives import outbound_allowed
        if role=='COORDONATOR' and not outbound_allowed(store):
            raise ValueError('Rotire Coordonator suspendată prin directivă.')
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
                              prompt=prompt, ack=ack, created=time.time(), held=held, movable=movable)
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
                sent=bool(record.get('intent')), snapshot_path=str(snap_path), uncertain=record['held'])


def _load(bridge, body):
    role = str(body.get('role') or '')
    if not ROLE.fullmatch(role):
        raise ValueError('Rol invalid.')
    record = json.loads(bridge.store.get_setting(PREFIX+role,'{}'))
    if (not record or record['rotation_id'] != body.get('rotation_id')
            or record['old_url'] != body.get('old_url') or record['role'] != role):
        raise ValueError('Transferul nu corespunde rolului și conversației inițiale.')
    return record


def context(bridge, body, *, claim=False):
    ap, store = bridge.autopilot, bridge.store
    if not ap:
        raise ValueError('Autopilot indisponibil.')
    with ap._lock, store._lock:
        r = _load(bridge, body)
        url = body.get('page_url')
        if r.get('done'):
            if not claim and url == r['new_url'] == bridge.desk.mapping().get(r['role']):
                return dict(ok=True,done=True)
            raise ValueError('Transfer deja finalizat.')
        # A restart after the Desk commit can resume bookkeeping only for the
        # exact conversation whose proof was persisted before the switch.
        registered = (not claim and r.get('new_url') and url == r['new_url']
                      and bridge.desk.mapping().get(r['role']) == url)
        if not registered:
            _check(bridge, r['role'], r['old_url'])
        if url != r['project_url']:
            if claim or not r.get('intent') or project(url) != project(r['old_url']) or cid(url) == cid(r['old_url']):
                raise ValueError('Pagina nu corespunde transferului NAZERA.')
        granted = False
        if claim and not r.get('intent'):
            from nexus_operational_directives import outbound_allowed
            if r['role']=='COORDONATOR' and not outbound_allowed(store):
                raise ValueError('Comunicare Coordonator suspendată.')
            r['intent'] = time.time()
            store.set_setting(PREFIX+r['role'],json.dumps(r,ensure_ascii=False))
            granted = True
        return dict(ok=True, granted=granted, sent=bool(r.get('intent')), prompt=r['prompt'], ack=r['ack'])


def finish(bridge, body):
    ap, store = bridge.autopilot, bridge.store
    if not ap or not bridge.desk:
        raise ValueError('Bridge indisponibil.')
    with ap._lock, store._lock:
        r = _load(bridge, body)
        old, role, new = r['old_url'], r['role'], valid_url(body.get('new_url'))
        if (not r.get('intent') or project(new) != project(old) or cid(new) == cid(old)
                or body.get('reply') != r['ack'] or body.get('prompt') != r['prompt']
                or not re.fullmatch(r'[A-Za-z0-9_.:-]{1,180}', str(body.get('msg_id') or ''))):
            raise ValueError('Nu există o confirmare completă a identității în noul chat NAZERA.')
        current = bridge.desk.mapping().get(role)
        if r.get('done'):
            if r['new_url'] != new or current != new:
                raise ValueError('Identitate deja asociată altei conversații.')
            return dict(ok=True,role=role,new_url=new,deduplicated=True)
        if r.get('new_url') and r['new_url'] != new:
            raise ValueError('Există deja o altă confirmare pentru transfer.')
        if current == old:
            _check(bridge, role, old)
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
            r.update(done=time.time(),prompt_digest=hashlib.sha256(r['prompt'].encode()).hexdigest())
            store.db.execute('UPDATE settings SET value=? WHERE key=?',(json.dumps(r,ensure_ascii=False),PREFIX+role))
            store.db.execute('INSERT INTO events(at,mission,event,detail) VALUES(?,?,?,?)',
                             (time.time(),None,'CHAT_ROTATED',f'{role} · identitate confirmată · {old} → {new}'))
        with bridge._trace_lock:
            bridge.tab_polls.pop(role,None)
            for aid in moved:
                bridge.delivery_seen[aid] = 0
    if bridge.on_change:
        bridge.on_change()
    return dict(ok=True,role=role,new_url=new)
