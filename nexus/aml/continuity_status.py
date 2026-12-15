"""Read-only continuity assessment for the existing Brain Interface.

No network, inference, mission creation, receipt writes or dispatch. A suggested
clarification is a draft for the existing operator-confirmed message route.
"""
import hashlib
import json
import re
import unicodedata

from nexus_governance import MISSION_STATES

KNOWN = set(MISSION_STATES)
BLOCKED = {'FAILED', 'BLOCKED', 'UNCERTAIN'}
IN_FLIGHT = {'DISPATCHED', 'RUNNING', 'VALIDATING'}
WAIT_APPROVAL = {'CREATED', 'QUEUED', 'PENDING_APPROVAL'}
WAIT_DECISION = {'WAITING', 'AWAITING_DECISION'}

def coordinator_channel_state(mapped_url, poll, now, *, bridge_available=True):
    """Classify a heartbeat without treating it as a receipt or a ready composer."""
    import math
    def normalize(value):
        if not isinstance(value, str):
            return ''
        return value.split('?')[0].split('#')[0].rstrip('/')
    expected = normalize(mapped_url)
    if not expected:
        return 'neasociat', 'Nu există o conversație Coordonator asociată.'
    if not bridge_available:
        return 'neconfirmat', 'Bridge nu este pornit.'
    if not isinstance(poll, dict) or not poll:
        return 'neconfirmat', 'Nu există un heartbeat local pentru Coordonator.'
    if normalize(poll.get('url')) != expected:
        return 'neconfirmat', 'Heartbeat-ul nu corespunde conversației asociate.'
    try:
        age = float(now) - float(poll.get('ts'))
    except (TypeError, ValueError, OverflowError):
        return 'neconfirmat', 'Marcajul temporal al heartbeat-ului este invalid.'
    if not math.isfinite(age) or age < 0:
        return 'neconfirmat', 'Marcajul temporal al heartbeat-ului este invalid.'
    if age > 45:
        return 'neconfirmat', 'Ultimul heartbeat al Coordonatorului este expirat (>45 s).'
    return 'conectat', 'Heartbeat recent din conversația asociată; nu confirmă disponibilitatea composerului sau livrarea.'


def request_kind(text):
    norm = ''.join(c for c in unicodedata.normalize('NFD', str(text).casefold())
                   if unicodedata.category(c) != 'Mn').strip().rstrip('?! .')
    if re.fullmatch(r'(?:ce urmeaza|ce faci|ce faci acum|ce mai faci|de ce astepti|de ce te-ai oprit|'
                    r'de ce nu continui|nu mai ai misiuni|mai ai misiuni|care este urmatorul pas|'
                    r'ce face coordonatorul|care este starea coordonatorului|de ce astepti coordonatorul|'
                    r'stare operationala|ce se intampla acum|ce te blocheaza)', norm):
        return 'status'
    if (norm == 'clarifica starea coordonatorului' or
            re.fullmatch(r'(?:pregateste|propune) (?:o )?(?:clarificare|intrebare) (?:pentru|catre) coordonator(?:ul)?', norm)):
        return 'draft'
    return ''


def assess(snapshot):
    counts = snapshot['counts']
    count = lambda states: sum(counts.get(s, 0) for s in states)
    running = count(IN_FLIGHT)
    waiting = count(WAIT_APPROVAL)
    decisions = count(WAIT_DECISION)
    rejected = counts.get('REJECTED', 0)
    cancelled = counts.get('CANCELLED', 0)
    approved = counts.get('APPROVED', 0)
    ready = counts.get('RESULT_READY', 0)
    problems = count(BLOCKED)
    unknown = sum(v for s, v in counts.items() if s not in KNOWN)
    receipt = snapshot['receipt']
    outcome = receipt.get('outcome', '')
    pending = snapshot['pending']
    live = snapshot['coordinator_state']
    lines = [f"Autopilot: {'activ' if snapshot['enabled'] else 'oprit'} · Coordonator: {live}.",
             f"În execuție: {running}; aprobate: {approved}; în așteptarea aprobării: {waiting}; în așteptarea unei decizii: {decisions}; rezultate gata: {ready}; blocaje/eșecuri/incertitudini: {problems}; anulate de reconciliat: {cancelled}; respinse: {rejected}."]
    if snapshot.get('channel_reason'):
        lines.append('Conexiune: ' + snapshot['channel_reason'])
    if unknown:
        lines.append(f'Stări necunoscute în registru: {unknown}. Nu presupun că sunt finalizate.')
    if outcome:
        lines.append('Ultima decizie înregistrată: ' + str(outcome) + '. Nu dovedește starea curentă a proiectului.')
    if receipt.get('reason'):
        lines.append('Motiv declarat: ' + str(receipt['reason'])[:600])
    if receipt.get('pending_missing'):
        lines.append('Decizia menționează misiuni care lipsesc din registrul local.')
    if pending:
        lines.append('Canal de raportare: ' + str(pending['id']) + ' · ' + str(pending['phase']) + '.')
    else:
        lines.append('Canal de raportare: nicio înregistrare în curs. Aceasta nu confirmă livrarea rapoartelor amânate.')
    draft = ''
    if snapshot['registry_error'] or unknown:
        phase = 'REGISTRY_REVIEW'
        next_step = 'Verifică registrul înainte de a interpreta lipsa misiunilor sau a crea altele.'
    elif not snapshot['enabled']:
        phase = 'STOPPED'
        next_step = 'Oprirea operatorului este activă. Nu pornesc activități.'
    elif (snapshot['roadmap_completed'] or outcome == 'ROADMAP_COMPLET') and (
            pending or ready or running or approved or waiting or decisions or problems or cancelled
            or receipt.get('pending_missing')
            or outcome in ('UNCERTAIN', 'BLOCKED', 'WAITING', 'STANDBY', 'RESUME_EXISTING_WORK')):
        phase = 'COMPLETION_CONFLICT'
        next_step = 'Finalizarea declarată contrazice activitatea rămasă, dovezile lipsă sau ultima decizie. Verifică registrul și decizia; nu presupun că sunt închise.'
    elif snapshot['roadmap_completed'] or outcome == 'ROADMAP_COMPLET':
        phase = 'ROADMAP_COMPLETE'
        next_step = 'Finalizare explicită a planului înregistrată. Aștept o direcție nouă autorizată.'
    elif pending:
        phase = 'CHANNEL_PENDING'
        next_step = 'Urmărește livrarea sau reconcilierea turei existente; nu crea un raport duplicat.'
    elif cancelled:
        phase = 'RECONCILE'
        next_step = 'Verifică raportarea misiunilor anulate. Anularea nu autorizează reluarea execuției.'
    elif ready or problems:
        phase = 'RECONCILE'
        next_step = 'Inspectează individual rezultatele și incidentele. Un raport neconfirmat nu este o misiune de relansat.'
        draft = 'Care este starea rezultatelor și a blocajelor deja discutate? Indică dovezile disponibile și ce rămâne neconfirmat. Nu emite mandate noi în acest răspuns.'
    elif running or approved or waiting or decisions:
        phase = 'WORK_PENDING'
        next_step = ('Există misiuni în așteptarea unei decizii; verifică dispoziția și dovezile existente.'
                     if decisions and not (running or approved or waiting) else
                     'Există activitate în registru; consultă starea și aprobările existente înaintea unor mandate suplimentare.')
    elif outcome in ('REPLY_RECEIVED', 'NO_NEW_MISSIONS') and not receipt.get('pending_missing'):
        phase = 'CLARIFICATION_REQUIRED'
        next_step = 'Răspuns primit fără mandat nou. Starea roadmapului nu este confirmată; consultă Coordonatorul numai după confirmarea operatorului.'
        draft = 'Te rog clarifică starea actuală a roadmapului: este complet, blocat sau în așteptarea unui rezultat? Indică informațiile lipsă, fără mandate noi în acest răspuns.'
    elif outcome == 'UNCERTAIN' or receipt.get('pending_missing'):
        phase = 'CLARIFICATION_REQUIRED'
        next_step = 'Decizia anterioară necesită clarificare; nu presupun existența unei misiuni noi.'
        draft = 'Te rog clarifică ultima decizie și ce informații lipsesc. Răspunde în text liber, fără mandate noi.'
    elif outcome in ('BLOCKED', 'WAITING', 'STANDBY', 'RESUME_EXISTING_WORK'):
        phase = 'WAIT_DECISION'
        next_step = 'Există o dispoziție anterioară de așteptare sau blocaj. Clarificarea este posibilă fără a o anula.'
        draft = 'Este încă valabilă dispoziția anterioară de așteptare sau blocaj? Ce informații sunt necesare pentru următoarea decizie? Nu emite mandate noi în acest răspuns.'
    else:
        phase = 'NO_LOCAL_WORK'
        next_step = 'Nu am identificat activitate restantă în registrul local. Aceasta nu înseamnă că roadmapul este terminat.'
        draft = 'Nu am identificat misiuni active în registrul local. Care este starea planului și ce clarificare este necesară înainte de următorul mandat? Răspunde în text liber, fără a emite mandate noi în acest răspuns.'
    if live != 'conectat' or not snapshot['dialog_enabled']:
        draft = ''
        lines.append('Consultarea prin canalul curent nu este disponibilă sau este dezactivată.')
    lines.extend(['Următorul pas recomandat: ' + next_step,
                  'Evaluare locală. Nu am inițiat nicio trimitere, confirmare, misiune sau modificare.'])
    return {'phase': phase, 'text': '\n'.join(lines), 'draft': draft,
            'token': hashlib.sha256(json.dumps(snapshot, sort_keys=True, ensure_ascii=False,
                                               separators=(',', ':')).encode()).hexdigest()}
