"""Operator-facing actions for existing reports. Never replay an uncertain send."""
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QApplication, QDialog, QVBoxLayout, QHBoxLayout, QLabel,
                               QListWidget, QListWidgetItem, QPlainTextEdit, QPushButton,
                               QMessageBox)
from nexus_ui.report_diagnostic import (current_report_rows, audit_reports,
                                        review_group, review_summary, local_review_summary)


def review_reports(parent, backend, open_deferred, *, scan=False, draft=None):
    try:
        missions, reports = backend.brain_report_inventory()
        rows = current_report_rows(missions, reports)
        audit = audit_reports(missions, reports)
    except Exception:
        return "Registrul rapoartelor nu a putut fi citit; nicio livrare inițiată."
    if not rows:
        if audit["invalid"]:
            return "Nu există rezultate gata de raportare, dar există înregistrări neverificabile: " + ", ".join(audit["invalid"]) + ". Nicio livrare inițiată."
        return "Nu există rezultate gata de raportare; nicio livrare inițiată."
    dlg = QDialog(parent)
    dlg.setWindowTitle("NEXUS · Rezultate restante")
    dlg.resize(850, 620)
    layout = QVBoxLayout(dlg)
    intro = QLabel(f"{len(missions)} rezultate · {len(rows)} înregistrări. Ordine: cel mai vechi rezultat întâi. "
                   "Rapoartele conservate își păstrează ID-ul și grupul inițial. "
                   "Verifică livrarea existentă înainte de o nouă trimitere.")
    if audit["invalid"]:
        intro.setText(intro.text() + " Înregistrări neverificabile: " + str(len(audit["invalid"])) + ". Consultă diagnosticul local.")
    intro.setWordWrap(True)
    layout.addWidget(intro)
    controls = QHBoxLayout()
    scan_all = QPushButton("Verifică toate")
    scan_all.setToolTip("Caută răspunsurile în istoricul încărcat, fără trimitere sau relansare.")
    copy_id = QPushButton("Copiază ID")
    progress = QLabel("Verificarea folosește doar istoricul afișat în fila Coordonatorului.")
    progress.setWordWrap(True)
    controls.addWidget(scan_all)
    controls.addWidget(copy_id)
    copy_diagnostic = QPushButton("Copiază diagnostic")
    copy_diagnostic.setToolTip("Copiază ultima citire: ID-uri și stări locale, fără textul rapoartelor sau adrese. Folosește Actualizează pentru o citire nouă.")
    controls.addWidget(copy_diagnostic)
    inquire = QPushButton("Pregătește întrebare")
    inquire.setToolTip("Pregătește în Brain o întrebare pentru Coordonator despre rapoartele neconfirmate. Trimiterea se confirmă separat.")
    inquire.setEnabled(draft is not None and any(r.get("can_recover") for r in rows))
    if draft is None:
        inquire.setToolTip("Păstrează sau golește ciorna curentă din Brain înainte de a pregăti alt mesaj.")
    controls.addWidget(inquire)
    controls.addWidget(progress, 1)
    layout.addLayout(controls)
    last_request = QLabel("Nicio verificare solicitată în acest inspector.")
    last_request.setWordWrap(True)
    layout.addWidget(last_request)
    listing = QListWidget()
    listing.setMaximumHeight(155)
    for row in rows:
        item = QListWidgetItem(f"{', '.join(row['mission_ids'])} · {row.get('phase', '?')} · {row.get('report_id') or 'fără ID raport'}")
        item.setData(Qt.ItemDataRole.UserRole, row)
        listing.addItem(item)
    layout.addWidget(listing)
    details = QPlainTextEdit()
    details.setReadOnly(True)
    layout.addWidget(details, 1)
    actions = QHBoxLayout()
    recover = QPushButton("Verifică livrarea")
    first_send = QPushButton("Prima trimitere")
    late = QPushButton("Răspuns tardiv")
    copy = QPushButton("Copiază raport")
    open_coord = QPushButton("Coordonator")
    refresh = QPushButton("Actualizează")
    close = QPushButton("Închide")
    recover.setToolTip("Verifică același ID fără a retrimite raportul.")
    first_send.setToolTip("Solicită prima livrare numai după verificarea conversației.")
    for button in (recover, first_send, late, copy, open_coord, refresh, close):
        actions.addWidget(button)
    layout.addLayout(actions)
    outcome = ["Am deschis controlul rapoartelor restante. Nicio livrare inițiată."]
    selected = [{}]
    def scan_label(code):
        return {'OFFLINE': 'Fila nu răspunde', 'OLD_BRIDGE': 'Reîncarcă fila', 'BUSY': 'Filă ocupată',
                'WAITING': 'În așteptare', 'NOT_VISIBLE': 'Mesaj negăsit', 'PROMPT_MISMATCH': 'Text diferit',
                'DUPLICATE': 'Marcaj repetat', 'NO_REPLY': 'Fără răspuns', 'MULTIPLE_REPLIES': 'Răspuns ambiguu',
                'NO_ID': 'ID absent', 'NO_COPY': 'Final neconfirmat', 'FILES': 'Atașamente',
                'STABILIZING': 'Verific răspunsul', 'REJECTED': 'Asociere respinsă'}.get(code, code)

    def read_status(row):
        rid = row.get('report_id')
        if not rid:
            return dict(row)
        try:
            status = backend.coordinator_report_status(rid)
            if not isinstance(status, dict):
                raise ValueError('invalid report status')
            return status
        except Exception:
            return {'ok': False, 'phase': 'UNKNOWN', 'next_action': 'Citirea stării a eșuat.'}

    def render(item, status):
        old = (item.data(Qt.ItemDataRole.UserRole) or {}) if item else {}
        rid = old.get('report_id')
        group = review_group(old, status)
        selected[0] = status
        copy_id.setEnabled(bool(rid))
        scan_all.setEnabled(bool(backend.autopilot.enabled and hasattr(backend, 'request_report_scan')))
        if not hasattr(backend, 'request_report_scan'):
            progress.setText('Repornește NEXUS pentru a activa verificarea tuturor rapoartelor.')
        phase = status.get('phase') or status.get('status') or 'NECUNOSCUT'
        if item:
            item.setText(f"{', '.join(old.get('mission_ids', []))} · {group['label']} · {scan_label(status.get('scan_code') or phase)} · {rid or 'fără ID raport'}")
        lines = [', '.join(old.get('mission_ids', [])), str(rid or ''),
                 f"Fază: {phase}", group['label'], group['detail'],
                 f"Transmitere inițiată: {status.get('transmission_initiated', 'necunoscut')} · mesaj observat: {status.get('message_observed', 'necunoscut')} · răspuns înregistrat: {status.get('response_confirmed', 'necunoscut')}",
                 str(status.get('next_action') or ''), str(status.get('deferred_reason') or ''),
                 '', str(status.get('report_text') or '')]
        if (status.get('can_recover') or status.get('can_first_send')) and not backend.autopilot.enabled:
            lines.append('Autopilot este oprit; verificarea prin Bridge nu poate începe acum.')
        text = '\n'.join(lines)
        if details.toPlainText() != text:
            bar = details.verticalScrollBar()
            offset = bar.value()
            details.setPlainText(text)
            bar.setValue(min(offset, bar.maximum()))
        # Never retain an enabled action from a stale or unreadable status.
        actionable = group['state'] == 'OPEN'
        recover.setEnabled(bool(actionable and status.get('can_recover') and backend.autopilot.enabled))
        first_send.setEnabled(bool(actionable and status.get('can_first_send') and backend.autopilot.enabled))
        late.setEnabled(bool(status.get('ok') and group['state'] == 'REVIEW' and status.get('deferred_reply_saved')))
        copy.setEnabled(bool(status.get('ok') and status.get('report_text')))
        open_coord.setEnabled(bool(status.get('ok') and status.get('coordinator_url')))

    def display(*_):
        item = listing.currentItem()
        row = (item.data(Qt.ItemDataRole.UserRole) or {}) if item else {}
        render(item, read_status(row))

    # Keep the original cohort during review; do not infer delivery from a row
    # disappearing, and avoid reading the selected status a second time.
    timer = QTimer(dlg)
    timer.setInterval(3000)
    remaining = [0]
    observations = []

    def read_checks(*_):
        if timer.isActive():
            remaining[0] -= 1
        groups = []
        observations.clear()
        eligible_question = False
        for index in range(listing.count()):
            item = listing.item(index)
            row = item.data(Qt.ItemDataRole.UserRole) or {}
            status = read_status(row)
            group = review_group(row, status)
            observations.append((row, status))
            groups.append(group)
            eligible_question |= bool(group['state'] == 'OPEN' and status.get('can_recover'))
            if item == listing.currentItem():
                render(item, status)
            else:
                phase = status.get('scan_code') or status.get('phase') or status.get('status') or '?'
                item.setText(f"{', '.join(row.get('mission_ids', []))} · {group['label']} · {scan_label(phase)} · {row.get('report_id') or 'fără ID raport'}")
        inquire.setEnabled(draft is not None and eligible_question)
        was_active = timer.isActive()
        all_closed = bool(groups and all(g['state'] == 'LOCAL_CLOSED' for g in groups))
        if remaining[0] <= 0 or all_closed:
            timer.stop()
        if was_active and not timer.isActive():
            last_request.setText('Monitorizare locală încheiată: toate grupurile apar închise în registru.' if all_closed else
                                 'Intervalul de monitorizare locală a expirat. Grupurile neconfirmate nu sunt declarate livrate.')
        prefix = 'Verificare în curs' if timer.isActive() else 'Ultima citire locală'
        progress.setText(prefix + ' · ' + review_summary(groups) + '. Fără retrimitere.')
        outcome[0] = progress.text()

    def do_scan():
        try:
            count = backend.request_report_scan()
        except Exception as exc:
            from nexus_redaction import redact_secrets
            progress.setText('Verificare indisponibilă. ' + redact_secrets(str(exc))[:220])
            outcome[0] = progress.text()
            last_request.setText(outcome[0])
            return
        outcome[0] = (f'Am cerut verificarea a {count} rapoarte în istoricul Coordonatorului. Fără retrimitere.'
                      if count else 'Nu sunt rapoarte eligibile pentru verificarea automată. Consultă detaliile.')
        progress.setText(outcome[0])
        last_request.setText(outcome[0])
        display()
        if count:
            remaining[0] = 18
            timer.start()

    def do_recover():
        rid = selected[0].get('report_id')
        if not rid:
            return
        if QMessageBox.question(dlg, 'Confirmă verificarea',
                                f'Verifici livrarea existentă {rid}, fără retrimitere sau relansarea misiunii?') != QMessageBox.StandardButton.Yes:
            return
        try:
            # Rechecks identity, result versions, original conversation, receipts and pending slot.
            if not backend.autopilot.enabled:
                raise ValueError('Autopilot este oprit.')
            result = backend.recover_deferred_coordinator_report(rid)
            remaining[0] = 18
            timer.start()
            outcome[0] = (f"{rid}: {result.get('phase', 'NECUNOSCUT')} — "
                          f"{result.get('next_action', '')} Nu am confirmat livrarea și nu am retrimis raportul.")
        except Exception as exc:
            from nexus_redaction import redact_secrets
            outcome[0] = 'Verificarea nu a fost pusă în coadă: ' + redact_secrets(str(exc))[:300]
        last_request.setText(outcome[0])
        display()
        details.appendPlainText(outcome[0])
    def do_first_send():
        status = dict(selected[0])
        if not status.get('can_first_send'):
            return
        rid = status['report_id']
        if QMessageBox.question(dlg, 'Verificare înainte de prima trimitere',
                'Confirmi că ai verificat conversația Coordonatorului și raportul nu a fost trimis nici manual?\n'
                + str(status.get('coordinator_url') or '') + '\nRaport original: ' + rid +
                '\nSe solicită o singură primă livrare, nu o retransmitere.') != QMessageBox.StandardButton.Yes:
            return
        try:
            backend.queue_prepared_coordinator_report(rid, status['report_fingerprint'],
                status['coordinator_url'], operator_verified=True)
            outcome[0] = rid + ': prima livrare pusă în coadă. Aștept dovada recepției; nu este încă REPORTED.'
        except Exception as exc:
            from nexus_redaction import redact_secrets
            outcome[0] = 'Prima livrare nu a fost pusă în coadă: ' + redact_secrets(str(exc))[:300]
        last_request.setText(outcome[0])
        display()
        details.appendPlainText(outcome[0])

    def do_inquire():
        try:
            from nexus_ui.report_diagnostic import receipt_question
            statuses = [backend.coordinator_report_status(row['report_id']) for row in rows if row.get('report_id')]
            question = receipt_question(statuses)
        except Exception:
            progress.setText('Nu pot verifica starea actuală a rapoartelor.')
            return
        if not question or draft is None:
            progress.setText('Nu există rapoarte eligibile pentru această întrebare.')
            return
        draft(question, [s['report_id'] for s in statuses if s.get('can_recover') and s.get('report_id') in question])
        outcome[0] = 'Întrebare pregătită în Brain. Trimiterea cere confirmare. Răspunsul nu închide automat rapoartele.'
        dlg.accept()

    def do_open_coord():
        import webbrowser
        from nexus_conversations import valid_url
        url = selected[0].get('coordinator_url')
        if not url or url != backend.desk.mapping().get('COORDONATOR'):
            details.appendPlainText('Conversația s-a schimbat; selectează din nou raportul.')
            return
        try:
            webbrowser.open(valid_url(url))
        except (ValueError, OSError):
            details.appendPlainText('Conversația Coordonatorului nu a putut fi deschisă.')

    def do_late():
        dlg.accept()
        open_deferred(selected[0]['report_id'])
        outcome[0] = 'Am deschis inspectorul răspunsurilor tardive; nicio decizie importată automat.'
    listing.currentItemChanged.connect(display)
    scan_all.clicked.connect(do_scan)
    inquire.clicked.connect(do_inquire)
    copy_diagnostic.clicked.connect(lambda: QApplication.clipboard().setText(local_review_summary(observations)))
    copy_id.clicked.connect(lambda: QApplication.clipboard().setText(str((listing.currentItem().data(Qt.ItemDataRole.UserRole) or {}).get('report_id') or '')))
    recover.clicked.connect(do_recover)
    first_send.clicked.connect(do_first_send)
    late.clicked.connect(do_late)
    copy.clicked.connect(lambda: QApplication.clipboard().setText(str(selected[0].get('report_text') or '')))
    open_coord.clicked.connect(do_open_coord)
    refresh.clicked.connect(read_checks)
    close.clicked.connect(dlg.accept)
    listing.setCurrentRow(0)
    read_checks()
    if scan and scan_all.isEnabled():
        do_scan()
    dlg.exec()
    timer.stop()
    dlg.deleteLater()
    return outcome[0]
