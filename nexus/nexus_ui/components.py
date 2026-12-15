"""Shared PySide6 UI components, safe Markdown renderer, and Mission Inspector."""

from __future__ import annotations

import html
import json
import re
import time
from typing import Any, Callable

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QTabWidget,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from nexus_ui.theme import (
    ACCENT_MINT,
    ACCENT_MINT_DARK,
    BG_COMPOSER,
    BG_RAIL,
    BG_SIDEBAR,
    BG_SURFACE,
    BORDER_SUBTLE,
    COLOR_ERR,
    COLOR_INFO,
    COLOR_WARN,
    TEXT_MUTED,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    svg_icon,
)


def state_color(state: str) -> str:
    s = (state or "").upper()
    if s in ("RESULT_READY", "ACCEPTED", "COMPLETED", "REPORTED"):
        return ACCENT_MINT
    if s in ("DISPATCHED", "RUNNING", "APPROVED", "VALIDATING", "DELIVERED"):
        return COLOR_INFO
    if s in ("PENDING_APPROVAL", "AWAITING_DECISION", "CREATED", "QUEUED"):
        return COLOR_WARN
    if s in ("BLOCKED", "FAILED", "REJECTED", "CANCELLED"):
        return COLOR_ERR
    return TEXT_SECONDARY


def format_ts(ts: float | None) -> str:
    if not ts:
        return "—"
    try:
        return time.strftime("%d %b %H:%M", time.localtime(float(ts)))
    except Exception:
        return "—"


class PillBadge(QLabel):
    """Compact status pill without heavy borders."""

    def __init__(self, text: str = "", color: str = TEXT_SECONDARY, parent: QWidget | None = None) -> None:
        super().__init__(text, parent)
        self.set_pill(text, color)

    def set_pill(self, text: str, color: str = TEXT_SECONDARY) -> None:
        self.setText(text)
        self.setStyleSheet(
            f"background-color: {BG_SURFACE}; color: {color}; "
            f"border-radius: 9px; padding: 2px 8px; font-size: 11px; font-weight: 600;"
        )


def safe_markdown_to_html(raw: str) -> str:
    """Convert Markdown to safe HTML (all raw HTML escaped; no scripts/active HTML)."""
    text = raw or ""
    lines = text.splitlines()
    out: list[str] = []
    i = 0
    in_list = False

    def close_list() -> None:
        nonlocal in_list
        if in_list:
            out.append("</ul>")
            in_list = False

    def inline_fmt(s: str) -> str:
        esc = html.escape(s, quote=True)
        # Inline code
        esc = re.sub(
            r"`([^`]+)`",
            rf'<code style="background-color:{BG_SURFACE};color:{ACCENT_MINT};padding:1px 5px;border-radius:4px;font-family:Consolas,monospace;font-size:12px;">\1</code>',
            esc,
        )
        # Bold & Italic
        esc = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", esc)
        esc = re.sub(r"\*([^*]+)\*", r"<i>\1</i>", esc)
        return esc

    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        # Fenced code block
        if stripped.startswith("```"):
            close_list()
            lang = html.escape(stripped[3:].strip() or "code")
            code_buf: list[str] = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code_buf.append(html.escape(lines[i]))
                i += 1
            code_html = "\n".join(code_buf)
            out.append(
                f'<div style="background-color:{BG_RAIL};border:1px solid {BORDER_SUBTLE};border-radius:8px;margin:8px 0;padding:8px 10px;">'
                f'<div style="color:{TEXT_MUTED};font-size:11px;margin-bottom:4px;">{lang}</div>'
                f'<pre style="margin:0;white-space:pre-wrap;font-family:Consolas,monospace;font-size:12px;color:{TEXT_PRIMARY};">{code_html}</pre>'
                f"</div>"
            )
            i += 1
            continue

        # Markdown table
        if stripped.startswith("|") and "|" in stripped[1:]:
            close_list()
            table_rows: list[list[str]] = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                row_s = lines[i].strip().strip("|")
                cells = [c.strip() for c in row_s.split("|")]
                # Skip separator row |---|---|
                if not all(set(c) <= {"-", ":", " "} for c in cells if c):
                    table_rows.append(cells)
                i += 1
            if table_rows:
                out.append(
                    f'<table style="border-collapse:collapse;margin:8px 0;width:100%;font-size:12px;">'
                )
                for r_idx, row in enumerate(table_rows):
                    tag = "th" if r_idx == 0 else "td"
                    bg = BG_SURFACE if r_idx == 0 else "transparent"
                    out.append("<tr>")
                    for cell in row:
                        out.append(
                            f'<{tag} style="border:1px solid {BORDER_SUBTLE};padding:5px 8px;text-align:left;background-color:{bg};">{inline_fmt(cell)}</{tag}>'
                        )
                    out.append("</tr>")
                out.append("</table>")
            continue

        # Headings
        if stripped.startswith("### "):
            close_list()
            out.append(f'<h4 style="color:{ACCENT_MINT};margin:10px 0 4px 0;">{inline_fmt(stripped[4:])}</h4>')
        elif stripped.startswith("## "):
            close_list()
            out.append(f'<h3 style="color:{TEXT_PRIMARY};margin:12px 0 4px 0;">{inline_fmt(stripped[3:])}</h3>')
        elif stripped.startswith("# "):
            close_list()
            out.append(f'<h2 style="color:{TEXT_PRIMARY};margin:14px 0 6px 0;">{inline_fmt(stripped[2:])}</h2>')
        elif re.match(r"^[-*]\s+", stripped):
            if not in_list:
                out.append('<ul style="margin:4px 0 6px 18px;padding:0;">')
                in_list = True
            li_body = inline_fmt(re.sub(r"^[-*]\s+", "", stripped))
            out.append(f'<li style="margin:2px 0;">{li_body}</li>')
        elif stripped == "":
            close_list()
            out.append('<div style="height:6px;"></div>')
        else:
            close_list()
            out.append(f'<p style="margin:2px 0 6px 0;line-height:1.45;">{inline_fmt(line)}</p>')
        i += 1

    close_list()
    return "".join(out)


class MissionInspectorWidget(QFrame):
    """Contextual right-hand Inspector for Overview and Missions pages."""

    close_requested = Signal()
    explain_error_requested = Signal(str)

    def __init__(self, backend: Any, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.backend = backend
        self.setObjectName("InspectorPanel")
        self.setMinimumWidth(260)
        self._current_mid: str | None = None

        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(8)

        # Header
        hdr = QHBoxLayout()
        self.title_lbl = QLabel("Inspector misiune")
        self.title_lbl.setStyleSheet("font-size: 14px; font-weight: 600;")
        self.title_lbl.setWordWrap(True)
        hdr.addWidget(self.title_lbl, 1)

        self.close_btn = QPushButton("×")
        self.close_btn.setObjectName("GhostBtn")
        self.close_btn.setFixedSize(26, 26)
        self.close_btn.setToolTip("Închide inspectorul")
        self.close_btn.clicked.connect(self.close_requested.emit)
        hdr.addWidget(self.close_btn)
        lay.addLayout(hdr)

        self.badge_row = QHBoxLayout()
        self.state_pill = PillBadge("—")
        self.agent_pill = PillBadge("—", COLOR_INFO)
        self.badge_row.addWidget(self.state_pill)
        self.badge_row.addWidget(self.agent_pill)
        self.badge_row.addStretch(1)
        lay.addLayout(self.badge_row)

        # Tabs: Rezumat, Prompt, Rezultat, Diagnostic, Artefacte, Istoric
        self.tabs = QTabWidget()
        self.summary_view = self._make_browser()
        self.prompt_view = self._make_browser()
        self.result_view = self._make_browser()
        self.diag_view = self._make_browser()
        self.artifacts_view = self._make_browser()
        self.history_view = self._make_browser()

        self.tabs.addTab(self.summary_view, "Rezumat")
        self.tabs.addTab(self.prompt_view, "Prompt")
        self.tabs.addTab(self.result_view, "Rezultat")
        self.tabs.addTab(self.diag_view, "Diagnostic")
        self.tabs.addTab(self.artifacts_view, "Artefacte")
        self.tabs.addTab(self.history_view, "Istoric")
        lay.addWidget(self.tabs, 1)

        # Contextual Actions Row
        act = QHBoxLayout()
        act.setSpacing(6)
        self.btn_approve = QPushButton("Aprobă")
        self.btn_approve.setObjectName("PrimaryBtn")
        self.btn_approve.clicked.connect(self._on_approve)

        self.btn_run_local = QPushButton("Rulează local")
        self.btn_run_local.clicked.connect(self._on_run_local)

        self.btn_requeue = QPushButton("Re-trimite")
        self.btn_requeue.clicked.connect(self._on_requeue)

        self.btn_handoff = QPushButton("Aprobă transfer")
        self.btn_handoff.setObjectName("PrimaryBtn")
        self.btn_handoff.clicked.connect(self._on_approve_handoff)

        self.btn_escalate = QPushButton("Escaladează")
        self.btn_escalate.setToolTip("Trimite incidentul către Coordonator pentru decizie")
        self.btn_escalate.clicked.connect(self._on_escalate)

        self.btn_explain = QPushButton("Explică eroarea")
        self.btn_explain.setToolTip("Trimite cauza și ultimele evenimente la Brain Direct pentru explicație")
        self.btn_explain.clicked.connect(self._on_explain_error)

        self.btn_copy_diag = QPushButton("Copiază diag.")
        self.btn_copy_diag.setObjectName("GhostBtn")
        self.btn_copy_diag.setToolTip("Copiază pachetul complet de diagnostic (cu secretele redactate)")
        self.btn_copy_diag.clicked.connect(self._on_copy_diag)

        self.btn_delete = QPushButton("Șterge")
        self.btn_delete.setObjectName("DangerBtn")
        self.btn_delete.clicked.connect(self._on_delete)

        act.addWidget(self.btn_approve)
        act.addWidget(self.btn_run_local)
        act.addWidget(self.btn_requeue)
        act.addWidget(self.btn_handoff)
        act.addWidget(self.btn_escalate)
        act.addStretch(1)
        act.addWidget(self.btn_delete)
        lay.addLayout(act)

        diag_act = QHBoxLayout()
        diag_act.setSpacing(6)
        diag_act.addWidget(self.btn_explain)
        diag_act.addWidget(self.btn_copy_diag)
        diag_act.addStretch(1)
        lay.addLayout(diag_act)

        self.set_mission(None)

    def _make_browser(self) -> QTextBrowser:
        b = QTextBrowser()
        b.setOpenExternalLinks(False)
        b.setStyleSheet(f"background-color: {BG_SIDEBAR}; border: none; padding: 4px 0px;")
        return b

    def set_mission(self, mid: str | None, *, focus_diagnostic: bool = False) -> None:
        self._current_mid = mid
        self._current_diag_bundle: dict[str, Any] = {}
        if not mid:
            self.title_lbl.setText("Selectează o misiune")
            self.state_pill.set_pill("—", TEXT_MUTED)
            self.agent_pill.set_pill("—", TEXT_MUTED)
            for v in (self.summary_view, self.prompt_view, self.result_view, self.diag_view, self.artifacts_view, self.history_view):
                v.setPlainText("Nicio misiune selectată.")
            for b in (self.btn_approve, self.btn_run_local, self.btn_requeue, self.btn_handoff, self.btn_escalate, self.btn_explain, self.btn_copy_diag, self.btn_delete):
                b.setVisible(False)
            return

        m = self.backend.store.get(mid)
        if not m:
            self.set_mission(None)
            return

        title = (m.get("title") or m.get("prompt") or mid).splitlines()[0][:80]
        self.title_lbl.setText(f"{mid} · {title}")
        st = m.get("state", "")
        self.state_pill.set_pill(st, state_color(st))
        req_ag = m.get("requested_agent") or m.get("agent", "")
        act_ag = m.get("actual_executor") or req_ag
        ag_txt = f"{req_ag} → {act_ag}" if act_ag != req_ag else req_ag
        self.agent_pill.set_pill(ag_txt, COLOR_INFO)

        # Rezumat
        summary_lines = [
            f"ID: {m['id']}",
            f"Stare: {st}",
            f"Agent solicitat: {req_ag}",
            f"Executor efectiv: {act_ag}",
            f"Model / Reasoning: {m.get('model') or 'default'} / {m.get('reasoning') or 'default'}",
            f"Încercări: {m.get('attempts') or 0}",
            f"Creat: {format_ts(m.get('created_at'))}",
            f"Actualizat: {format_ts(m.get('updated_at'))}",
        ]
        if m.get("fallback_reason") or m.get("reallocation_reason"):
            summary_lines.append(f"Motiv realocare: {m.get('fallback_reason') or m.get('reallocation_reason')}")
        if m.get("coordinator_decision"):
            summary_lines.append(f"Decizie Coordonator: {m['coordinator_decision']}")

        aml_info = self.backend.get_mission_aml_info(mid) if hasattr(self.backend, "get_mission_aml_info") else {}
        chk = aml_info.get("checkpoint")
        ver = aml_info.get("verification")
        prop = aml_info.get("pending_handoff")
        if chk is not None or ver is not None or prop is not None:
            summary_lines.append("")
            summary_lines.append("— Integrare AML v1.0 —")
            if chk is not None:
                summary_lines.append(f"Context progresiv: {chk.context_level} | Dovezi: {len(chk.evidence_records)} | Checkpoint: {chk.checkpoint_id}")
            if ver is not None:
                summary_lines.append(f"Verificare deterministă: {'PASS' if ver.get('deterministic_pass') else 'NEVALIDAT'} ({ver.get('verifier_version', '')})")
            if prop is not None:
                summary_lines.append(f"Transfer propus: {prop.from_model} -> {prop.to_model} ({prop.status})")
        self.summary_view.setPlainText("\n".join(summary_lines))

        # Prompt & Rezultat
        self.prompt_view.setPlainText(m.get("prompt") or "")
        resp = m.get("response") or ""
        self.result_view.setHtml(safe_markdown_to_html(resp) if resp else f"<i style='color:{TEXT_MUTED}'>Fără rezultat încă.</i>")

        # Diagnostic (complete, self-explanatory bundle)
        from nexus_ui.ops_helpers import build_mission_diagnostic_bundle

        bundle = build_mission_diagnostic_bundle(self.backend, mid)
        self._current_diag_bundle = bundle
        diag_parts = [bundle["text"]] if bundle.get("ok") else []
        if m.get("prompt_hash"):
            diag_parts.append(f"Hash mandat: {m['prompt_hash']}")
        if m.get("result_msg_id"):
            diag_parts.append(f"ID mesaj rezultat: {m['result_msg_id']}")
        if chk is not None:
            diag_parts.append(f"Checkpoint AML: {chk.checkpoint_id} (attempt {chk.attempt_index}, stare {chk.terminal_state}, SHA dovezi {chk.evidence_manifest_sha256[:16]}…)")
        if prop is not None:
            diag_parts.append(f"Propunere transfer ({prop.proposal_id}): {prop.from_model} -> {prop.to_model}\nMotiv: {prop.reason}")
        if ver is not None and ver.get("checks"):
            diag_parts.append("Verificare deterministă AML:\n" + json.dumps(ver["checks"], indent=2, ensure_ascii=False))
        self.diag_view.setPlainText("\n\n".join(diag_parts) if diag_parts else "Fără erori sau blocaje raportate.")

        # Artefacte
        arts = self.backend.store.artifacts.list_for_mission(mid)
        if arts:
            art_lines = [
                f"• {a['name']} ({a.get('size_bytes', 0)} bytes) · {a.get('transfer_status', '')}\n  SHA-256: {a.get('sha256', '')}\n  Path: {a.get('stored_path', '')}"
                for a in arts
            ]
            self.artifacts_view.setPlainText("\n\n".join(art_lines))
        else:
            self.artifacts_view.setPlainText("Niciun artefact asociat.")

        # Istoric
        hist_raw = m.get("history_json") or "[]"
        try:
            hist = json.loads(hist_raw) if isinstance(hist_raw, str) else hist_raw
        except Exception:
            hist = []
        if hist:
            h_lines = [f"[{format_ts(h.get('at'))}] {h.get('event', '')}: {h.get('detail', '')}" for h in hist]
            self.history_view.setPlainText("\n".join(h_lines))
        else:
            self.history_view.setPlainText("Fără istoric suplimentar.")

        # Contextual visibility (no irrelevant permanent buttons)
        self.btn_approve.setVisible(st == "PENDING_APPROVAL")
        self.btn_run_local.setVisible(st in ("APPROVED", "PENDING_APPROVAL", "BLOCKED", "FAILED") and (req_ag.startswith("CODEX") or req_ag in ("OLLAMA_LOCAL", "NEMOTRON")))
        is_issue = st in ("BLOCKED", "FAILED", "UNCERTAIN") or bool(m.get("error"))
        self.btn_requeue.setVisible(st in ("BLOCKED", "FAILED", "CANCELLED", "UNCERTAIN"))
        self.btn_escalate.setVisible(st in ("BLOCKED", "FAILED", "UNCERTAIN"))
        self.btn_explain.setVisible(is_issue)
        self.btn_copy_diag.setVisible(True)
        if prop is not None:
            self.btn_handoff.setText(f"Transfer → {prop.to_model}")
            self.btn_handoff.setVisible(True)
        else:
            self.btn_handoff.setVisible(False)
        self.btn_delete.setVisible(True)
        if focus_diagnostic or (is_issue and self.tabs.currentIndex() == 0):
            self.tabs.setCurrentWidget(self.diag_view)

    def _on_approve(self) -> None:
        if not self._current_mid:
            return
        try:
            self.backend.store.approve(self._current_mid)
        except (ValueError, PermissionError) as exc:
            QMessageBox.warning(self, "Autorizare necesară", str(exc))
            return
        self.backend.missions_changed.emit()

    def _on_run_local(self) -> None:
        if self._current_mid:
            self.backend.run_mission_local(self._current_mid)

    def _on_requeue(self) -> None:
        if not self._current_mid:
            return
        mission = self.backend.store.get(self._current_mid)
        if mission and mission["state"] == "UNCERTAIN":
            reply = QMessageBox.question(
                self, "Reaprobare misiune",
                "Ai verificat efectele execuției incerte și autorizezi o nouă încercare?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if reply != QMessageBox.StandardButton.Yes:
                return
        try:
            self.backend.store.approve(self._current_mid)
        except (ValueError, PermissionError) as exc:
            QMessageBox.warning(self, "Autorizare necesară", str(exc))
            return
        self.backend.missions_changed.emit()

    def _on_approve_handoff(self) -> None:
        if self._current_mid and hasattr(self.backend, "approve_mission_handoff"):
            self.backend.approve_mission_handoff(self._current_mid)

    def _on_escalate(self) -> None:
        if not self._current_mid:
            return
        m = self.backend.store.get(self._current_mid)
        if not m:
            return
        from aml.operation_actions import _version
        ok = self.backend.brain_escalate(self._current_mid, _version(m)) if hasattr(self.backend, "brain_escalate") else False
        if hasattr(self.backend, "status_message"):
            self.backend.status_message.emit(
                f"Incidentul {self._current_mid} a fost pus în coada de verificare către Coordonator."
                if ok
                else f"Nu s-a putut escalada {self._current_mid} (starea s-a schimbat)."
            )

    def _on_explain_error(self) -> None:
        if not self._current_mid:
            return
        from nexus_ui.ops_helpers import build_mission_diagnostic_bundle, format_error_explanation_prompt

        bundle = self._current_diag_bundle or build_mission_diagnostic_bundle(self.backend, self._current_mid)
        self.explain_error_requested.emit(format_error_explanation_prompt(bundle))

    def _on_copy_diag(self) -> None:
        if not self._current_mid:
            return
        txt = self.diag_view.toPlainText().strip()
        if txt:
            QApplication.clipboard().setText(txt)
            if hasattr(self.backend, "status_message"):
                self.backend.status_message.emit(f"Pachetul de diagnostic pentru {self._current_mid} a fost copiat.")

    def _on_delete(self) -> None:
        if not self._current_mid:
            return
        reply = QMessageBox.question(
            self,
            "Confirmare ștergere",
            f"Ștergi misiunea {self._current_mid}? Acțiunea este ireversibilă.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            mid = self._current_mid
            self.backend.store.delete_mission(mid)
            self.set_mission(None)
            self.backend.missions_changed.emit()
