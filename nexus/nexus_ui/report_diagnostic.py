"""Read-only report inventory. No retransmission, ACK or state mutation."""
import re
import unicodedata

REPORTABLE_STATES = ('RESULT_READY', 'FAILED', 'BLOCKED', 'CANCELLED', 'UNCERTAIN')

def report_question(text):
    norm = "".join(c for c in unicodedata.normalize("NFD", str(text).lower()) if unicodedata.category(c) != "Mn")
    if re.match(r"^\s*(?:spune(?:-i)?|zi(?:-i)?|scrie(?:-i)?|anunta)\b", norm) and "coordonator" in norm:
        return False  # explicit message intent belongs to existing confirmation flow
    return bool(re.search(r"\b(?:rapoart\w*|raport\w*|rezultat\w*|result_ready)\b", norm) and re.search(r"\b(?:aman\w*|trimi\w*|transmi\w*|livr\w*|gata|restant\w*|blocat\w*|rezolv\w*|verific\w*|de ce|status|stare)\b", norm))

def _matching_reports(mission, reports):
    mid = mission.get('id')
    return [r for r in reports if r.get('ok') and mid in (r.get('mission_ids') or [])]


def _version_matches(mission, report):
    versions = report.get('result_versions')
    mid = mission.get('id')
    return (isinstance(versions, dict) and mid in versions and mission.get('updated') is not None
            and versions[mid] == mission['updated'])


def audit_reports(missions, reports):
    """Classify local evidence, not delivery or technical acceptance. No side effects."""
    ready = [m for m in missions if m.get('state') in REPORTABLE_STATES]
    cases = {}
    for m in ready:
        matched = _matching_reports(m, reports)
        current = [r for r in matched if _version_matches(m, r)]
        if not matched:
            status = 'NO_REPORT'
        elif not current:
            status = 'STALE'
        elif len(current) > 1:
            status = 'AMBIGUOUS'
        elif current[0].get('response_confirmed') or current[0].get('phase') == 'RESPONSE_CONFIRMED':
            # A ready mission is not closed just because a receipt exists.
            status = 'RECEIPT_STATE_CONFLICT'
        else:
            status = 'UNCONFIRMED'
        cases[m['id']] = status
    invalid = sorted({str(r.get('report_id') or '?') for r in reports if not r.get('ok')})
    groups = {r.get('report_id') for m in ready for r in _matching_reports(m, reports) if r.get('report_id')}
    return {'cases': cases, 'invalid': invalid, 'groups': len(groups)}


def describe_reports(missions, reports):
    ready = sorted((m for m in missions if m.get("state") in REPORTABLE_STATES), key=lambda m: (m.get("updated") or 0, m.get("id") or ""))
    audit = audit_reports(missions, reports)
    if not ready:
        if audit['invalid']:
            return ('Nu există rezultate sau incidente în stări raportabile, dar registrul conține înregistrări neverificabile: '
                    + ', '.join(audit['invalid']) + '. Nicio trimitere inițiată.')
        return "Nu există rezultate sau incidente în stări raportabile în registrul consultat. Nicio trimitere inițiată."
    labels = {'NO_REPORT': 'fără raport asociat', 'STALE': 'versiune veche', 'AMBIGUOUS': 'asociere ambiguă',
              'RECEIPT_STATE_CONFLICT': 'confirmare în conflict cu starea locală', 'UNCONFIRMED': 'neconfirmat'}
    from collections import Counter
    counts = Counter(audit['cases'].values())
    label = "rezultate gata de raportare" if all(m.get("state") == "RESULT_READY" for m in ready) else "rezultate sau incidente în stări raportabile"
    lines = [f"Am verificat local {len(ready)} {label}, asociate cu {audit['groups']} ID-uri de raport.",
             'Rezumat: ' + '; '.join(f'{counts[k]} {labels[k]}' for k in labels if counts[k]) + '.']
    if audit['invalid']:
        lines.append('Înregistrări neverificabile (asocierea nu poate fi dedusă): ' + ', '.join(audit['invalid']) + '.')
    for m in ready:
        mid = m.get("id") or "?"
        matches = _matching_reports(m, reports)
        status = audit['cases'][mid]
        lines.append(f"\n{mid} · {m.get('agent') or '?'} · {m['state']}")
        if m.get("report_held"):
            lines.append("Amânat: orchestratorul nu îl retransmite automat.")
        if status == 'AMBIGUOUS':
            lines.append('Mai multe rapoarte revendică versiunea curentă. Necesită verificare; nu aleg automat unul.')
        if status == 'RECEIPT_STATE_CONFLICT':
            lines.append(f'Există o confirmare înregistrată pentru această versiune, dar misiunea este încă {m["state"]}. Nu o declar predată.')
        if not matches:
            lines.append("Nu am identificat dovezi pentru un raport asociat. Livrare neconfirmată.")
        else:
            for r in matches:
                lines.append(f"{r.get('report_id')} · {r.get('phase') or 'NECUNOSCUT'}")
                if r.get('deferred_reason'):
                    lines.append("Motiv înregistrat: " + str(r['deferred_reason'])[:500])
                if not _version_matches(m, r):
                    lines.append("Apartenența la versiunea curentă nu este confirmată; nu folosi acest raport drept dovadă a livrării rezultatului actual.")
                elif m['state'] != 'RESULT_READY':
                    lines.append('Incident raportabil: verificare manuală a dovezilor. Nu se extinde eligibilitatea de livrare sau recuperare.')
                elif status not in ('AMBIGUOUS', 'RECEIPT_STATE_CONFLICT'):
                    lines.append(str(r.get('next_action') or 'Verificare manuală necesară.'))
    lines.append("\nDiagnostic read-only. Nu am retransmis, confirmat sau relansat nimic. Folosește inspectorul raportului pentru reconciliere, fără dublarea livrării.")
    return "\n".join(lines)


def report_index(rows, pending_raw, current):
    """Extract candidate IDs and surface malformed persisted records without guessing their ownership."""
    from aml.contracts import strict_json_loads
    ids, invalid = [], []
    def inspect(rid, raw):
        try:
            record = strict_json_loads(raw)
            if not isinstance(record, dict):
                raise ValueError('record')
            candidate = record.get('id')
            if not isinstance(candidate, str) or not candidate or (rid and rid != candidate):
                raise ValueError('id')
            mids = record.get('mission_ids')
            if not isinstance(mids, list) or not all(isinstance(m, str) and m for m in mids):
                raise ValueError('mission_ids')
            if len(set(mids)) != len(mids):
                raise ValueError('duplicate mission_ids')
            if current.intersection(mids) and candidate not in ids:
                ids.append(candidate)
        except (ValueError, TypeError, RecursionError):
            invalid.append({'ok': False, 'status': 'INVALID_REPORT',
                            'report_id': rid or 'pending_report_json'})
    for key, raw in rows:
        prefix, sep, rid = key.partition(':') if isinstance(key, str) else ('', '', '')
        if not sep or prefix not in ('deferred_report', 'confirmed_report') or not rid:
            invalid.append({'ok': False, 'status': 'INVALID_REPORT',
                            'report_id': 'invalid_report_key'})
            continue
        inspect(rid, raw)
    if pending_raw:
        inspect('', pending_raw)
    return ids, invalid


def report_action_request(text):
    """Route direct requests to the existing review. Never authorize a send."""
    norm = "".join(c for c in unicodedata.normalize("NFD", str(text).lower()) if unicodedata.category(c) != "Mn").strip()
    if not norm or norm.endswith("?") or re.match(r"^(?:de ce|cum|ce|cand|cate|explica|nu\b|spune-i|scrie-i|anunta)\b", norm):
        return False
    if not re.search(r"\b(?:rapoart\w*|raport\w*|rezultat\w*|result_ready|restantele)\b", norm):
        return False
    if not re.search(r"\b(?:coordonator\w*|amanat\w*|restant\w*|bloc(at|ate)|result_ready|gata de raportare)\b", norm):
        return False
    # Paragraphs, numbered instructions and a short preamble are common in mandates.
    return bool(re.search(
        r"(?:^|[\n.!:]\s*|^nexus[, ]+)(?:[-*]\s*|\d+[.)]\s*)?(?:te rog(?: sa)?[ ,]+)?"
        r"(?:trimite|trimiti|transmite|transmiti|livreaza|livrezi|raporteaza|raportezi|"
        r"proceseaza|procesezi|rezolva|rezolvi|verifica|verifici|recupereaza|recuperezi|"
        r"reconciliaza|reconciliezi|gestioneaza|finalizeaza|deblocheaza|confirma|"
        r"asigura-te|ai (?:sarcina|misiunea|obligatia|mandatul) (?:de a|sa)|"
        r"vreau sa (?:rezolvi|procesezi|trimiti|verifici|recuperezi|transmiti))\b", norm))


SCAN_ADVICE = {
    'OFFLINE': 'Fila Coordonatorului nu a contactat recent Bridge. Verifică asocierea și conexiunea.',
    'OLD_BRIDGE': 'Fila folosește un script vechi. Reîncarcă extensia NEXUS 0.9.22.6 și fila Coordonatorului când este liberă.',
    'BUSY': 'Fila este ocupată. Așteaptă finalizarea răspunsului și păstrează orice ciornă.',
    'WAITING': 'Aștept verificarea în fila Coordonatorului.',
    'NOT_VISIBLE': 'Marcajul lipsește din istoricul afișat. Caută ID-ul raportului în fila Coordonatorului, afișează mesajul complet și apasă „Verifică toate”.',
    'PROMPT_MISMATCH': 'Am găsit marcajul, dar textul complet diferă sau este restrâns. Extinde mesajul original și verifică din nou.',
    'DUPLICATE': 'Marcajul apare de mai multe ori. Verifică manual mesajele.',
    'NO_REPLY': 'Raportul este vizibil, însă nu apare niciun răspuns asociat înainte de mesajul următor.',
    'MULTIPLE_REPLIES': 'Există mai multe răspunsuri posibile. Asocierea necesită verificare manuală.',
    'NO_ID': 'Răspunsul nu are un identificator distinct sau nu are conținut vizibil.',
    'NO_COPY': 'Finalizarea răspunsului nu a fost verificată. Afișează răspunsul complet și comenzile lui.',
    'FILES': 'Răspunsul are atașamente care necesită verificare separată.',
    'STABILIZING': 'Verific dacă același răspuns rămâne stabil cel puțin opt secunde.',
    'REJECTED': 'Registrul nu a validat asocierea răspunsului. Verifică situația raportului.',
}


def receipt_question(reports):
    """Draft only. A reply to this question cannot acknowledge the original reports."""
    lines = []
    for r in reports:
        rid = str(r.get('report_id') or '')
        if not (r.get('can_recover') and re.fullmatch(r'REP-[a-zA-Z0-9_-]{1,64}', rid)):
            continue
        mids = [mid for mid in r.get('mission_ids', []) if re.fullmatch(r'[a-zA-Z0-9_-]{1,64}', mid)]
        line = rid + (' · ' + ', '.join(mids) if mids else '')
        if len(lines) < 4 and len(line) <= 165 and line not in lines:
            lines.append(line)
    if not lines:
        return ''
    return ('Verifică în conversația anterioară dacă ai primit aceste rapoarte NEXUS.\n'
            + '\n'.join(lines)
            + '\nPentru fiecare ID indică ce mesaj original ai găsit și răspunsul aferent. '
              'Dacă nu ai dovada, scrie „neconfirmat”. Nu emite misiuni și nu relansa lucrările.')


def current_report_rows(missions, reports):
    """Keep the original report groups, ordered by the oldest current result."""
    ready = {m['id']: m for m in missions if m.get('state') == 'RESULT_READY'}
    rows = []
    covered = set()
    for r in reports:
        ids = [mid for mid in r.get('mission_ids', ()) if mid in ready]
        if not ids or not r.get('ok'):
            continue
        covered.update(ids)
        rows.append(dict(r, oldest=min(float(ready[mid].get('updated') or 0) for mid in ids)))
    for mid, m in ready.items():
        if mid not in covered:
            rows.append({'report_id': '', 'mission_ids': [mid], 'phase': 'NO_ASSOCIATED_REPORT',
                         'oldest': float(m.get('updated') or 0), 'next_action':
                         'Nu există un raport asociat verificabil. Nu crea un duplicat; verifică registrul și conversația.'})
    return sorted(rows, key=lambda r: (r['oldest'], r.get('report_id') or '', tuple(r['mission_ids'])))


def prepared_delivery_fingerprint(report):
    import hashlib
    import json
    return hashlib.sha256(json.dumps(report, sort_keys=True, ensure_ascii=False,
                                     separators=(',', ':')).encode('utf-8')).hexdigest()


def first_delivery_candidate(report, missions, *, prior_evidence, pending, coordinator_url):
    """An original prepared report is eligible only with no previous delivery evidence.
    Eligibility is not proof of no manual send; the operator must verify the conversation.
    """
    if (not isinstance(report, dict) or not report.get('id') or not report.get('text')
            or report.get('recovery_only') or prior_evidence or pending or not coordinator_url):
        return False
    ids = report.get('mission_ids') or []
    versions = report.get('result_versions') or {}
    if (not isinstance(ids, list) or not all(isinstance(mid, str) and mid for mid in ids)
            or not isinstance(versions, dict) or not ids or len(ids) != len(set(ids)) or set(ids) != set(versions)):
        return False
    return all(mid in missions and missions[mid].get('state') == 'RESULT_READY'
               and missions[mid].get('updated') == versions[mid]
               and missions[mid].get('report_held') for mid in ids)


# Review status is deliberately separate from the backend delivery phase.
# A recorded response is not proof that each member of the group was closed.
def review_group(row, status):
    """Classify an original review row using fresh, local evidence only."""
    if not row.get('report_id') and row.get('phase') == 'NO_ASSOCIATED_REPORT':
        return {'state': 'NO_REPORT', 'label': 'Fără raport asociat',
                'detail': 'Rezultat fără raport identificat la deschiderea inspectorului. Reîncarcă inventarul pentru o citire nouă.'}
    if not isinstance(status, dict) or not status.get('ok'):
        return {'state': 'UNVERIFIED', 'label': 'Neverificat',
                'detail': 'Nu există o citire validă a raportului.'}
    rid = row.get('report_id')
    if not rid or status.get('report_id') != rid:
        return {'state': 'UNVERIFIED', 'label': 'Neverificat',
                'detail': 'Identitatea raportului nu este confirmată.'}
    original = row.get('result_versions')
    versions = status.get('result_versions')
    if not isinstance(original, dict) or not original or original != versions:
        return {'state': 'UNVERIFIED', 'label': 'Versiune neverificată',
                'detail': 'Versiunea raportului diferă sau lipsește.'}
    members = status.get('mission_ids')
    evidence = status.get('mission_evidence')
    if (not isinstance(members, list) or not all(isinstance(m, str) for m in members)
            or len(members) != len(set(members)) or set(members) != set(original)
            or not isinstance(evidence, dict) or set(evidence) != set(members)
            or not all(isinstance(v, dict) for v in evidence.values())):
        return {'state': 'UNVERIFIED', 'label': 'Grup neverificat',
                'detail': 'Nu există dovezi locale pentru întregul grup.'}
    states = {mid: evidence[mid].get('state') for mid in members}
    detail = '; '.join(f'{mid}: {states[mid] or "NECUNOSCUT"}' for mid in members)
    if status.get('response_confirmed'):
        if all(state == 'REPORTED' for state in states.values()):
            return {'state': 'LOCAL_CLOSED', 'label': 'Închis în registrul local',
                    'detail': detail + '. Răspuns înregistrat; stările locale nu dovedesc singure versiunea livrată sau acceptarea tehnică.'}
        return {'state': 'RECEIPT_CONFLICT', 'label': 'Răspuns înregistrat · grup neînchis',
                'detail': detail + '. Confirmarea răspunsului nu dovedește închiderea grupului.'}
    if any(state != 'RESULT_READY' for state in states.values()):
        return {'state': 'STATE_CONFLICT', 'label': 'Stare locală diferită',
                'detail': detail + '. Nu toate rezultatele mai sunt în RESULT_READY; livrarea curentă nu este confirmată.'}
    if any(evidence[mid].get('version_matches') is not True for mid in members):
        return {'state': 'STALE', 'label': 'Rezultat schimbat sau neverificat',
                'detail': detail + '. Cel puțin o versiune locală nu corespunde raportului.'}
    if status.get('deferred_reply_saved'):
        return {'state': 'REVIEW', 'label': 'Răspuns de revizuit', 'detail': detail}
    return {'state': 'OPEN', 'label': 'Neconfirmat', 'detail': detail}


def review_summary(groups):
    """Keep confirmed responses, conflicts and unavailable evidence distinct."""
    from collections import Counter
    counts = Counter(g['state'] for g in groups)
    return ('Grupuri urmărite: ' + str(len(groups))
            + ' · închise local: ' + str(counts['LOCAL_CLOSED'])
            + ' · de revizuit: ' + str(counts['REVIEW'])
            + ' · conflicte: ' + str(counts['RECEIPT_CONFLICT'] + counts['STATE_CONFLICT'])
            + ' · versiuni diferite: ' + str(counts['STALE'])
            + ' · fără raport: ' + str(counts['NO_REPORT'])
            + ' · neconfirmate: ' + str(counts['OPEN'])
            + ' · neverificate: ' + str(counts['UNVERIFIED']))


def local_review_summary(observations):
    """Copyable local evidence, without report contents, URLs or model calls."""
    from nexus_redaction import redact_secrets
    groups = []
    lines = []
    def safe_id(value):
        value = str(value or '')
        return redact_secrets(value)[:100] if re.fullmatch(r'[A-Za-z0-9_-]{1,100}', value) else 'necunoscut'
    for row, status in observations:
        group = review_group(row, status)
        groups.append(group)
        status = status if isinstance(status, dict) else {}
        ids = ', '.join(safe_id(mid) for mid in row.get('mission_ids', [])[:30])
        rid = safe_id(row.get('report_id')) if row.get('report_id') else 'fără ID'
        code = status.get('scan_code')
        scan = code if isinstance(code, str) and code in SCAN_ADVICE else 'fără rezultat de scanare verificabil'
        def evidence(key):
            value = status.get(key) if status.get('ok') is True else None
            return 'da' if value is True else 'nu' if value is False else 'necunoscut'
        lines.append(f'{rid} · {ids} · {group["label"]} · scanare: {scan}')
        lines.append(f'  Transmitere inițiată: {evidence("transmission_initiated")}; mesaj observat: {evidence("message_observed")}; răspuns înregistrat: {evidence("response_confirmed")}.')
    return '\n'.join(['NEXUS — instantaneu local al verificării', review_summary(groups), *lines,
                      'Acest rezumat nu confirmă livrarea reală, nu transmite rapoarte și nu modifică registrul.'])
