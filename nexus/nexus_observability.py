"""NEXUS v0.10.1 — Unified Observability Engine, Neural Flow Graph Model, Timeline, and Incident Investigator."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re
import time
from typing import Any

from nexus_conversations import ROLES
from nexus_governance import map_operational_state
from nexus_orchestrator import find_codex

WATCHLIST_PRESETS: dict[str, set[str]] = {
    "Toate": set(),
    "Browser Debugging": {"Browser Bridge", "Response Capture", "Comunicații"},
    "Response Capture": {"Response Capture", "Comunicații", "Erori"},
    "AML": {"AML", "Checkpointuri", "Ollama", "Decizii"},
    "Mission Integrity": {"Misiuni", "Aprobări", "Decizii", "Recuperare", "Artefacte"},
    "Performance": {"Ollama", "Codex", "Orchestrator", "System Health"},
    "Persistence": {"Persistență", "Artefacte", "Checkpointuri", "Recuperare"},
}


def matches_mission(row: dict[str, Any], mission_id: str) -> bool:
    target = mission_id.strip().casefold()
    ids = row.get("mission_ids") or ()
    primary = row.get("mission_id") or row.get("mission") or ""
    return not target or any(str(mid).casefold() == target for mid in (primary, *ids))


@dataclass(frozen=True)
class DiagnosticFilters:
    mission_id: str = ""
    agent: str = ""
    query: str = ""
    categories: frozenset[str] = frozenset()

    def matches(self, row: dict[str, Any]) -> bool:
        if not matches_mission(row, self.mission_id):
            return False
        agent = self.agent.strip().casefold()
        if agent and agent not in {
            str(row.get(key) or "").casefold()
            for key in ("agent", "actual_executor", "requested_agent", "sender", "recipient")
        }:
            return False
        if self.categories and row.get("category") not in self.categories:
            return False
        return _matches_query(row, self.query)


def _matches_query(row: dict[str, Any], query: str) -> bool:
    term = query.strip().casefold()
    return not term or any(term in str(value).casefold() for value in row.values())


def communication_status(kind: str, detail: str) -> str:
    """Describe only the operation evidenced by this event."""
    kind = kind.upper()
    if kind == "REPORT_ACK":
        match = re.search(r"\bok=(true|false)\s*$", detail, re.IGNORECASE)
        if match:
            return "CONFIRMAT" if match[1].lower() == "true" else "RESPINS"
        return "INCERT"
    if kind == "HISTORICAL_RESPONSE_REJECTED" or "REJECTED" in kind:
        return "RESPINS"
    if "UNCERTAIN" in kind:
        return "INCERT"
    if kind in {"FAILED", "BLOCKED", "CANCELLED"} or "ERROR" in kind:
        return "EȘUAT" if kind != "CANCELLED" else "ANULAT"
    if kind in {"REPORT_QUEUED", "COORD_NUDGE", "CODEX_QUOTA_NOTICE"}:
        return "ÎN AȘTEPTARE"
    if kind in {"BRIDGE_DISPATCH", "DISPATCHED"}:
        return "PREGĂTIT"
    if kind in {"PROMPT_TRANSMITTED", "PROMPT_OBSERVED"}:
        return "TRANSMIS"
    if kind in {"WORKER_RESULT", "RESULT_READY", "COORD_INGEST", "REPORTED", "ARTIFACT_INGEST"}:
        return "CONFIRMAT"
    return "OBSERVAT"


def categorize_semantic_event(kind: str, source: str = "STORE") -> str:
    k = (kind or "").upper()
    s = (source or "").upper()
    if "AML" in k or s == "AML":
        return "AML"
    if "CHECKPOINT" in k:
        return "Checkpointuri"
    if "CAPTURE" in k or "HISTORICAL_RESPONSE" in k:
        return "Response Capture"
    if s == "BRIDGE" or "POLL" in k or "HEARTBEAT" in k or "CHAT_ROTATE" in k or "CHAT_LIMIT" in k:
        return "Browser Bridge"
    if "ARTIFACT" in k:
        return "Artefacte"
    if "APPROV" in k:
        return "Aprobări"
    if "REPORT" in k or "INGEST" in k or "NUDGE" in k or "INTER_AGENT" in k:
        return "Comunicații"
    if "RECOVER" in k or "REQUEUE" in k:
        return "Recuperare"
    if "NEMOTRON" in k:
        return "Codex"
    if "CODEX" in k:
        return "Codex"
    if "OLLAMA" in k or "FALLBACK" in k:
        return "Ollama"
    if "DECISION" in k or "COORD_DONE" in k:
        return "Decizii"
    if any(x in k for x in ("ERR", "FAIL", "REJECT")):
        return "Erori"
    if any(x in k for x in ("CREATED", "DISPATCH", "RESULT_READY", "BLOCKED", "UNCERTAIN", "CANCELLED")):
        return "Misiuni"
    return "Orchestrator"


def format_duration_mmss(seconds: float | None) -> str:
    if seconds is None or seconds < 0:
        return "—"
    sec = int(round(seconds))
    if sec < 60:
        return f"00:{sec:02d}"
    mins, rem = divmod(sec, 60)
    if mins < 60:
        return f"{mins:02d}:{rem:02d}"
    hrs, mins = divmod(mins, 60)
    return f"{hrs:d}h{mins:02d}m"



_BOILERPLATE_AUTO_PROMPTS = (
    "analizează incidentele observate. solicită reverificare sau prioritate de raportare numai dacă dovezile o justifică.",
    "monitorizarea deterministă continuă fără schimbarea execuțiilor.",
)

_NOISY_STREAM_KINDS = frozenset({"HEARTBEAT_TEST"})


def narrate_event(event: dict[str, Any]) -> dict[str, Any]:
    """Deterministic Romanian narration for an orchestrator/bridge event (zero LLM calls)."""
    kind = str(event.get("kind") or event.get("event") or "EVENT").strip()
    ku = kind.upper()
    mid = str(event.get("mission_id") or event.get("mission") or "").strip()
    agent = str(event.get("agent") or "").strip()
    sender = str(event.get("sender") or "NEXUS").strip()
    recipient = str(event.get("recipient") or "SYSTEM").strip()
    detail = str(event.get("detail") or event.get("reason") or "").strip()
    repeat = int(event.get("repeat_count") or 1)
    rep_suffix = f" (×{repeat})" if repeat > 1 else ""
    mid_tag = f" {mid}" if mid else ""

    if ku == "IMPORTED":
        return {
            "badge": "COORDONATOR → NEXUS",
            "role_kind": "coordinator",
            "headline": f"Misiune nouă primită:{mid_tag}" + (f" → {agent}" if agent else ""),
            "body": f"Coordonatorul a emis misiunea{mid_tag}" + (f" pentru {agent}" if agent else "") + (f". {detail}" if detail else "."),
            "important": True,
        }
    if ku == "APPROVED":
        return {
            "badge": "CREIER NEXUS · DECIZIE",
            "role_kind": "brain",
            "headline": f"Aprobată pentru execuție:{mid_tag}",
            "body": f"Am aprobat{mid_tag} pentru {agent or detail or 'agentul desemnat'} și o pregătesc de lansare.",
            "important": True,
        }
    if ku in ("DISPATCHED", "BRIDGE_DISPATCH"):
        target = agent or recipient
        return {
            "badge": f"NEXUS → {target}",
            "role_kind": "dispatch",
            "headline": f"Pregătită pentru expediere{mid_tag} către {target}{rep_suffix}",
            "body": f"Expedierea este înregistrată ca etapă internă; apariția mesajului în conversație nu este confirmată. {detail}".strip(),
            "important": True,
        }
    if ku == "PROMPT_OBSERVED":
        target = agent or recipient
        return {
            "badge": f"NEXUS → {target}",
            "role_kind": "dispatch",
            "headline": f"Prompt confirmat pe ecran ({target}){mid_tag}",
            "body": detail or f"Promptul a apărut în conversația {target}; aștept generarea răspunsului.",
            "important": True,
        }
    if ku in ("RESULT_READY", "WORKER_RESULT", "LATE_RESULT_RECONCILED"):
        src = agent or sender
        return {
            "badge": f"{src} → NEXUS",
            "role_kind": "worker",
            "headline": f"Rezultat primit de la {src}{mid_tag}",
            "body": (
                f"Am recuperat răspunsul final tardiv de la {src}{mid_tag} fără retransmitere: {detail}"
                if ku == "LATE_RESULT_RECONCILED"
                else f"{src} a finalizat{mid_tag} ({detail or 'răspuns înregistrat'})."
            ),
            "important": True,
        }
    if ku == "ARTIFACT_INGEST":
        src = agent or sender
        return {
            "badge": f"{src} → NEXUS",
            "role_kind": "worker",
            "headline": f"Artefact verificat SHA-256{mid_tag}",
            "body": detail or f"Artefact preluat și verificat pentru{mid_tag}.",
            "important": True,
        }
    if ku in ("CHAT_LIMIT_REACHED", "CHAT_ROTATED"):
        transferred = ku == "CHAT_ROTATED"
        return {"badge": "NEXUS · ECHIPA AI", "role_kind": "brain" if transferred else "issue",
                "headline": ("Rol confirmat în noul chat NAZERA" if transferred else
                             "Conversație la limită · aștept preluarea rolului"),
                "body": detail, "important": True}
    if ku in ("DIALOGUE_QUEUED", "DIALOGUE_RECEIVED"):
        inbound = ku == "DIALOGUE_RECEIVED"
        return {
            "badge": "COORDONATOR → NEXUS" if inbound else "NEXUS → COORDONATOR",
            "role_kind": "coordinator" if inbound else "brain",
            "headline": "Mesaj primit de la Coordonator" if inbound else "Consultare în coadă · livrare neconfirmată",
            "body": detail,
            "important": True,
        }
    if ku in ("DIALOGUE_INCIDENT", "DIALOGUE_LOCAL_FALLBACK"):
        return {"badge": "NEXUS · DIAGNOSTIC", "role_kind": "issue",
                "headline": "Analiză locală indisponibilă" if "FALLBACK" in ku else "Eroare internă repetată",
                "body": detail, "important": True}
    if ku in ("REPORT_QUEUED", "PRIORITY_REVIEW_QUEUED", "REVIEW_NOTICE_QUEUED"):
        return {
            "badge": "NEXUS → COORDONATOR",
            "role_kind": "brain",
            "headline": ("Raport prioritar de incident pregătit" if "PRIORITY" in ku else "Raport pregătit pentru Coordonator") + mid_tag,
            "body": detail or "Am sintetizat rezultatele și pregătesc trimiterea în tabul Coordonator.",
            "important": True,
        }
    if ku in ("REPORTED", "REPORT_ACK"):
        status = communication_status(ku, detail) if ku == "REPORT_ACK" else "INCERT"
        label = {"CONFIRMAT": "ACK de raport acceptat local", "RESPINS": "Confirmare respinsă", "INCERT": "Livrare fără confirmare explicită"}[status]
        if ku == "REPORTED":
            label = "Raport marcat REPORTED în registru"
        return {
            "badge": "NEXUS ↔ COORDONATOR",
            "role_kind": "coordinator" if status == "CONFIRMAT" or ku == "REPORTED" else "issue",
            "headline": f"{label}{mid_tag}",
            "body": (detail or "Nicio dovadă explicită de confirmare în acest eveniment.") + " ACK-ul local nu dovedește acceptarea tehnică a rezultatului.",
            "important": True,
        }
    if ku == "CANCELLED":
        return {"badge": "CREIER NEXUS · REGISTRU", "role_kind": "brain",
                "headline": f"Misiune anulată{mid_tag}",
                "body": detail or "Anulare înregistrată; nu dovedește oprirea unei execuții externe.", "important": True}
    if ku == "REPORT_DEFERRED":
        return {
            "badge": "CREIER NEXUS · PROTECȚIE",
            "role_kind": "issue",
            "headline": "Raport anterior amânat (canal eliberat)",
            "body": f"Am păstrat raportul neconfirmat local fără confirmare falsă: {detail}",
            "important": True,
        }
    if ku == "COORD_INGEST":
        return {
            "badge": "COORDONATOR → NEXUS",
            "role_kind": "coordinator",
            "headline": "Decizie recepționată de la Coordonator",
            "body": f"Am procesat mesajul Coordonatorului: {detail or 'actualizare salvată'}.",
            "important": True,
        }
    if ku == "COORD_STANDBY":
        return {
            "badge": "COORDONATOR → NEXUS",
            "role_kind": "coordinator",
            "headline": "Coordonator: 0 misiuni noi",
            "body": detail or "Coordonatorul nu a emis mandate noi în acest mesaj.",
            "important": True,
        }
    if ku == "COORD_DONE":
        return {
            "badge": "COORDONATOR → NEXUS",
            "role_kind": "coordinator",
            "headline": "ROADMAP COMPLET confirmat",
            "body": detail or "Coordonatorul a confirmat finalizarea roadmapului.",
            "important": True,
        }
    if ku in ("COORD_NUDGE", "COORD_SYNC_MISSING", "COORD_SYNC_UNCERTAIN", "COORD_SYNC_DUPLICATE"):
        return {
            "badge": "NEXUS → COORDONATOR",
            "role_kind": "brain",
            "headline": "Sincronizare automată către Coordonator",
            "body": detail or "Am solicitat clarificare / următorul pas către Coordonator.",
            "important": True,
        }
    if ku in ("CODEX_FALLBACK_OLLAMA", "OLLAMA_PRIMARY", "CODEX_DISABLED_OLLAMA", "REASSIGNED", "CODEX_QUOTA_NOTICE"):
        return {
            "badge": "CREIER NEXUS · RUTARE",
            "role_kind": "brain",
            "headline": f"Decizie de rutare / realocare{mid_tag}",
            "body": detail or f"Am ajustat executorul pentru{mid_tag}.",
            "important": True,
        }
    if ku in ("DUPLICATE_PREVENTED", "HISTORICAL_RESPONSE_REJECTED", "SEND_INTENT_REJECTED"):
        return {
            "badge": "PROTECȚIE NEXUS",
            "role_kind": "issue",
            "headline": f"Protecție activată ({ku}){mid_tag}",
            "body": detail or "Am blocat o duplicare sau o asociere nesigură.",
            "important": True,
        }
    if ku in ("UNCERTAIN", "BLOCKED", "FAILED", "DISPATCHED_TIMEOUT", "PREFLIGHT_FAILED", "REQUEUE_BLOCKED_UNCERTAIN", "REQUEUE_LIMIT_BLOCKED", "CAPTURE_UNCERTAIN", "RESPONSE_CAPTURE_UNCERTAIN"):
        return {
            "badge": f"ALERTĂ · {agent or sender}",
            "role_kind": "issue",
            "headline": f"Problemă / blocaj la{mid_tag or ' operațiune'} ({ku})",
            "body": detail or "Este necesară verificarea operatorului sau a Coordonatorului.",
            "important": True,
        }
    if ku.startswith("SELF_HEAL_"):
        return {
            "badge": "AUTO-REPARARE",
            "role_kind": "issue" if any(x in ku for x in ("WARN", "FAIL", "EXHAUST")) else "infra",
            "headline": f"Watchdog infrastructură ({ku.replace('SELF_HEAL_', '')})",
            "body": detail or kind,
            "important": True,
        }
    if ku.startswith("AML_"):
        return {
            "badge": "AML · DIAGNOSTIC",
            "role_kind": "aml",
            "headline": f"Analiză AML{mid_tag}",
            "body": detail or kind,
            "important": True,
        }
    if ku.startswith("OPERATOR_") or ku.startswith("BROWSER_STOP"):
        return {
            "badge": "OPERATOR → NEXUS",
            "role_kind": "operator",
            "headline": f"Control operator ({ku}){mid_tag}",
            "body": detail or kind,
            "important": True,
        }
    return {
        "badge": f"{sender} → {recipient}",
        "role_kind": "issue" if event.get("severity") in ("err", "warn") else "brain",
        "headline": f"{kind}{mid_tag}{rep_suffix}",
        "body": detail or kind,
        "important": ku not in _NOISY_STREAM_KINDS,
    }


def _is_boilerplate_brain_turn(turn: dict[str, Any]) -> bool:
    role = str(turn.get("role") or "").strip().lower()
    txt = str(turn.get("text") or "").strip().lower()
    if role == "system" and txt in _BOILERPLATE_AUTO_PROMPTS:
        return True
    return False


def build_brain_feed(
    snapshot: dict[str, Any],
    events: list[dict[str, Any]],
    conversation: list[dict[str, Any]],
    filters: DiagnosticFilters,
    *,
    local_activities: dict[str, dict[str, Any]] | None = None,
    include_idle_tabs: bool = False,
) -> list[dict[str, Any]]:
    """Build a unified, chronological (oldest -> newest) chat-style feed of NEXUS brain activity."""
    now = time.time()
    items: list[dict[str, Any]] = []
    seen_keys: set[str] = set()

    def add_item(item: dict[str, Any]) -> None:
        k = str(item.get("key") or "")
        if not k or k in seen_keys:
            return
        seen_keys.add(k)
        items.append(item)

    # 1. Historical & live narrated orchestrator/bridge events (decisions, transfers, results, syncs)
    for ev in reversed(events[:90]):
        if not filters.matches(ev):
            continue
        narr = narrate_event(ev)
        if not narr.get("important"):
            continue
        ts = float(ev.get("ts") or 0.0)
        stamp = time.strftime("%H:%M:%S", time.localtime(ts)) if ts > 0 else "—"
        mid = str(ev.get("mission_id") or "")
        ag = str(ev.get("agent") or "")
        is_issue = ev.get("severity") in ("err", "warn") or narr["role_kind"] == "issue"
        add_item({
            "key": f"event:{ev.get('event_id')}",
            "ts": ts,
            "stamp": stamp,
            "mid": mid,
            "agent": ag,
            "badge": narr["badge"],
            "role_kind": narr["role_kind"],
            "title": f"{stamp} · {narr['badge']} · {narr['headline']}",
            "headline": narr["headline"],
            "message": narr["body"],
            "detail": json.dumps(ev, ensure_ascii=False, indent=2, default=str)[:12000],
            "issue": is_issue,
            "pinned": False,
        })

    # 2. Recent completed (REPORTED / CANCELLED) missions so finished work remains visible
    for cm in reversed(snapshot.get("recent_completed") or []):
        mid = str(cm.get("id") or "")
        actual = str(cm.get("actual_executor") or cm.get("agent") or "")
        if not filters.matches({"mission_id": mid, "agent": actual, "detail": str(cm)}):
            continue
        ts = float(cm.get("updated") or now)
        stamp = time.strftime("%H:%M:%S", time.localtime(ts)) if ts > 0 else "—"
        st = str(cm.get("state") or "REPORTED")
        dur_txt = f" · {cm['elapsed_s']:.1f}s" if cm.get("elapsed_s") is not None else ""
        cancelled = st == "CANCELLED"
        parts = [f"Anulată în registru ({actual}{dur_txt}); oprirea externă nu este implicit confirmată." if cancelled else f"Marcată {st} în registru ({actual}{dur_txt})."]
        if cm.get("prompt_preview"):
            parts.append(f"Cerință: {cm['prompt_preview']}")
        if cm.get("response_preview"):
            parts.append(f"Rezultat: {cm['response_preview']}")
        elif cm.get("error"):
            parts.append(f"Notă: {cm['error']}")
        add_item({
            "key": f"completed:{mid}",
            "ts": ts,
            "stamp": stamp,
            "mid": mid,
            "agent": actual,
            "badge": "CREIER NEXUS · REGISTRU" if cancelled else f"{actual} · REGISTRU",
            "role_kind": "brain" if cancelled else "worker",
            "title": f"{stamp} · {mid} · {actual} · {st}",
            "headline": f"{mid} anulată ({actual}{dur_txt})" if cancelled else f"{mid} · {st} ({actual}{dur_txt})",
            "message": "\n".join(parts),
            "detail": json.dumps(cm, ensure_ascii=False, indent=2, default=str),
            "issue": False,
            "pinned": False,
        })

    # 3. Operator <-> Brain/AML conversation turns (skip repetitive boilerplate auto prompts)
    for idx, turn in enumerate(conversation or []):
        if _is_boilerplate_brain_turn(turn):
            continue
        mid = str(turn.get("mid") or turn.get("target") or "")
        role = str(turn.get("role") or "").lower()
        msg_text = str(turn.get("message") or turn.get("text") or "")
        if not filters.matches({"mission_id": mid, "agent": turn.get("agent") or "", "detail": msg_text}):
            continue
        ts = float(turn.get("ts") or turn.get("at") or now)
        stamp = time.strftime("%H:%M:%S", time.localtime(ts)) if ts > 0 else "—"
        if role == "operator" or str(turn.get("title") or "").startswith("OPERATOR"):
            badge = "TU · OPERATOR"
            rk = "operator"
            headline = "Directivă / întrebare operator"
        elif role == "coordinator":
            badge, rk = "COORDONATOR → NEXUS", "coordinator"
            headline = str(turn["title"])
        elif role == "aml" or "AML" in str(turn.get("title") or ""):
            badge = "AML · ANALIZĂ"
            rk = "aml"
            headline = str(turn.get("headline") or "Recomandare AML")
        else:
            badge = "CREIER NEXUS"
            rk = "brain"
            headline = str(turn.get("headline") or turn.get("title") or "Răspuns NEXUS")
        add_item({
            "key": str(turn.get("key") or f"brain:{idx}"),
            "ts": ts,
            "stamp": stamp,
            "mid": mid,
            "agent": str(turn.get("agent") or ""),
            "badge": badge,
            "role_kind": rk,
            "title": str(turn.get("title") or f"{stamp} · {badge}"),
            "headline": headline,
            "message": msg_text,
            "detail": str(turn.get("detail") or msg_text),
            "issue": bool(turn.get("issue")),
            "pinned": False,
        })

    # 4. Local executor live steps (OLLAMA_LOCAL / NEMOTRON) — visible by default!
    for mid, activity in (local_activities or {}).items():
        if not activity or not activity.get("ok"):
            continue
        actual = str(activity.get("actual_executor") or "OLLAMA_LOCAL")
        if not filters.matches({"mission_id": mid, "agent": actual, "detail": str(activity.get("objective") or "")}):
            continue
        msgs = activity.get("messages") or []
        consumed: set[int] = set()
        for idx, item in enumerate(msgs[-24:]):
            abs_idx = len(msgs) - min(len(msgs), 24) + idx
            if abs_idx in consumed:
                continue
            role = str(item.get("role") or "")
            content = str(item.get("content") or "").strip()
            if not content or role in ("coord", "telemetry", "telemetry_secret"):
                continue
            ts = float(item.get("at") or now)
            stamp = time.strftime("%H:%M:%S", time.localtime(ts)) if ts > 0 else "—"
            seq = item.get("seq", abs_idx)
            if role == "tool":
                obs_preview = ""
                for j in range(abs_idx + 1, len(msgs)):
                    if msgs[j].get("role") == "tool":
                        break
                    if msgs[j].get("role") == "obs":
                        consumed.add(j)
                        obs_preview = str(msgs[j].get("content") or "").strip()[:360]
                        break
                body = content + (f"\n↳ Rezultat: {obs_preview}" if obs_preview else "\n↳ Aștept rezultatul instrumentului…")
                add_item({
                    "key": f"local-tool:{mid}:{seq}",
                    "ts": ts,
                    "stamp": stamp,
                    "mid": mid,
                    "agent": actual,
                    "badge": f"{actual} · TOOL",
                    "role_kind": "dispatch",
                    "title": f"{stamp} · {actual} · {mid} · {content[:80]}",
                    "headline": f"Execuție locală {mid}: {content[:72]}",
                    "message": body,
                    "detail": content + (f"\n\nRezultat:\n{obs_preview}" if obs_preview else ""),
                    "issue": False,
                    "pinned": False,
                })
            elif role == "thought":
                add_item({
                    "key": f"local-trace:{mid}:{seq}",
                    "ts": ts,
                    "stamp": stamp,
                    "mid": mid,
                    "agent": actual,
                    "badge": f"{actual} · RAȚIONAMENT",
                    "role_kind": "brain",
                    "title": f"{stamp} · {actual} · Raționament {mid}",
                    "headline": f"Ce analizează {actual} ({mid})",
                    "message": content[:600],
                    "detail": content[:8000],
                    "issue": False,
                    "pinned": False,
                })
            elif role in ("err", "operator", "operator_undelivered", "assistant"):
                rk = "issue" if role in ("err", "operator_undelivered") else ("operator" if role == "operator" else "worker")
                lbl = "Eroare execuție locală" if role == "err" else ("Intervenție nepredată" if role == "operator_undelivered" else ("Intervenție operator" if role == "operator" else "Răspuns final local"))
                add_item({
                    "key": f"local-trace:{mid}:{seq}",
                    "ts": ts,
                    "stamp": stamp,
                    "mid": mid,
                    "agent": actual,
                    "badge": f"{actual} · {mid}",
                    "role_kind": rk,
                    "title": f"{stamp} · {lbl} · {mid}",
                    "headline": f"{lbl} ({mid})",
                    "message": content[:650],
                    "detail": content[:10000],
                    "issue": role in ("err", "operator_undelivered"),
                    "pinned": False,
                })

    # 5. Active missions (live cards with status, prompt preview, streaming text, and quick controls)
    state_labels = {
        "PENDING_APPROVAL": "Necesită aprobare",
        "APPROVED": "Pregătită",
        "QUEUED": "În coadă",
        "DISPATCHED": "În execuție (browser/local)",
        "RUNNING": "În lucru",
        "VALIDATING": "În verificare",
        "WAITING": "În așteptare",
        "RESULT_READY": "Rezultat gata de raportare",
        "UNCERTAIN": "Rezultat neconfirmat (UNCERTAIN)",
        "BLOCKED": "Blocată",
        "FAILED": "Eșuată",
    }
    previews = snapshot.get("live_previews") or {}
    for m in snapshot.get("active_missions") or []:
        mid = str(m.get("id") or "")
        assigned = str(m.get("requested_agent") or m.get("agent") or "")
        actual = str(m.get("actual_executor") or assigned)
        if not filters.matches({"mission_id": mid, "agent": actual, "requested_agent": assigned, "actual_executor": actual, "detail": str(m)}):
            continue
        st = str(m.get("state") or "")
        is_issue = st in ("UNCERTAIN", "BLOCKED", "FAILED") or bool(m.get("review_requested")) or (st == "RESULT_READY" and bool(m.get("report_held")))
        age_s = m.get("age_s")
        ts = max(0.0, now - float(age_s)) if isinstance(age_s, (int, float)) else now
        stamp = time.strftime("%H:%M:%S", time.localtime(ts))
        dur_s = m.get("duration_s")
        # Avoid seconds-driven rebuilds for every running card.
        if st in ("DISPATCHED", "RUNNING", "VALIDATING") and isinstance(dur_s, (int, float)):
            dur_s = int(dur_s // 10) * 10
        dur_str = f" · {format_duration_mmss(dur_s)}" if dur_s is not None else ""

        lines = []
        if assigned != actual:
            lines.append(f"Agent desemnat: {assigned} → Executant efectiv: {actual} ({m.get('reallocation_reason') or 'realocat'})")
        else:
            lines.append(f"Executant: {actual}" + (f" · Model: {m.get('model')}" if m.get("model") and m.get("model") != "default" else ""))
        if m.get("prompt_preview"):
            lines.append(f"Sarcină: {m['prompt_preview']}")
        if m.get("operator_hold"):
            lines.append("⏸ În pauză locală a cozii (la cererea operatorului).")
        elif m.get("error"):
            lines.append(f"Motiv / Eroare: {str(m['error'])[:320]}")
        elif m.get("response_preview"):
            lines.append(f"Rezultat: {m['response_preview']}")
        if st == "RESULT_READY" and m.get("report_held"):
            lines.append("Raport amânat: livrarea nu este confirmată. Verifică raportarea existentă în Inspector; fără retrimitere automată.")
        if mid in previews:
            lines.append(f"[LIVE STREAMING · parțial, nevalidat]\n{previews[mid]}")

        add_item({
            "key": f"mission:{mid}",
            "ts": now + 1.0,  # active missions sit at the live bottom of the stream
            "stamp": stamp,
            "mid": mid,
            "agent": actual,
            "badge": (f"RAPORT AMÂNAT · {actual}" if m.get("report_held") else f"REZULTAT · {actual}") if st == "RESULT_READY" else (f"ACTIV · {actual}" if not is_issue else f"ATENȚIE · {actual}"),
            "role_kind": "issue" if is_issue else ("worker" if st == "RESULT_READY" else "dispatch"),
            "title": f"{actual} · {mid} · {state_labels.get(st, st)}{dur_str}",
            "headline": f"{mid} — {state_labels.get(st, st)}{dur_str}",
            "message": "\n".join(lines),
            "detail": json.dumps(m, ensure_ascii=False, indent=2, default=str),
            "issue": is_issue,
            "pinned": True,
            "mission_state": st,
            "operator_hold": bool(m.get("operator_hold")),
        })

    # 6. Pending report waiting for Coordinator delivery
    rep = snapshot.get("pending_report") or {}
    if rep and filters.matches({"agent": "COORDONATOR", "mission_ids": rep.get("mission_ids") or [], "detail": str(rep)}):
        rep_id = str(rep.get("id") or "")
        age_s = rep.get("age_s")
        mids_str = ", ".join(rep.get("mission_ids") or []) or "verificare/sincronizare"
        add_item({
            "key": f"report:{rep_id}",
            "ts": now + 2.0,
            "stamp": time.strftime("%H:%M:%S", time.localtime(now)),
            "mid": "",
            "agent": "COORDONATOR",
            "badge": "NEXUS → COORDONATOR",
            "role_kind": "brain",
            "title": f"Raport în așteptare: {rep_id}",
            "headline": f"Raport pregătit pentru Coordonator ({mids_str})",
            "message": f"Aștept trimiterea / confirmarea în tabul COORDONATOR ({int(age_s or 0)}s). ID: {rep_id}.",
            "detail": json.dumps(rep, ensure_ascii=False, indent=2, default=str),
            "issue": bool(age_s and float(age_s) > 45.0),
            "pinned": True,
        })

    # 7. Browser tab notices — ONLY when actively generating, blocked by dialog, or stale (>=45s)
    for role, poll in sorted((snapshot.get("tab_polls") or {}).items()):
        mid = str(poll.get("mission_id") or "")
        if not filters.matches({"agent": role, "mission_id": mid, "detail": str(poll)}):
            continue
        age = poll.get("age_s")
        sig = poll.get("screen_signals") or {}
        stage = str(poll.get("stage") or "").upper()
        is_gen = stage == "GENERATION_ACTIVE" or sig.get("generating") is True or sig.get("reasoning") is True
        has_dialog = sig.get("dialog") is True
        is_stale = age is None or float(age) >= 45.0
        if not (include_idle_tabs or is_gen or has_dialog or is_stale):
            continue
        labels = [("generating", "Stop"), ("reasoning", "Raționament"), ("dialog", "Dialog"), ("hasCopy", "Copy"), ("feedback", "Feedback"), ("ready", "Composer")]
        sig_txt = " · ".join(f"{lbl}: {'da' if sig[k] else 'nu'}" for k, lbl in labels if k in sig)
        if has_dialog:
            expl = f"Tabul {role} are un dialog modal deschis care blochează trimiterea."
        elif is_gen:
            expl = f"{role} generează activ un răspuns în ChatGPT — aștept finalizarea."
        elif is_stale:
            expl = f"Tabul {role} nu a mai trimis heartbeat" + (f" de {int(age)}s." if age is not None else " (neconectat).")
        else:
            expl = f"Tabul {role} este conectat ({int(age)}s)."
        add_item({
            "key": f"tab:{role}",
            "ts": now + 1.5,
            "stamp": time.strftime("%H:%M:%S", time.localtime(now)),
            "mid": mid,
            "agent": role,
            "badge": f"TAB · {role}",
            "role_kind": "issue" if (is_stale or has_dialog) else "dispatch",
            "title": f"{role} · {'Generează activ' if is_gen else ('Dialog blocant' if has_dialog else 'Tab fără heartbeat')}",
            "headline": f"{role}: {'generează răspuns' if is_gen else ('dialog deschis' if has_dialog else 'fără semnal recent')}",
            "message": expl + (f"\nSemnale: {sig_txt}" if sig_txt else ""),
            "detail": json.dumps(poll, ensure_ascii=False, indent=2, default=str),
            "technical_summary": f"Ultima observație: {age if age is not None else 'necunoscut'}s.\n{sig_txt}",
            "issue": bool(is_stale or has_dialog),
            "pinned": True,
        })

    # 8. Ollama Self-Heal warning if non-healthy
    watchdog = snapshot.get("self_heal") or {}
    ol_state = watchdog.get("ollama")
    if ol_state and ol_state != "RECOVERED" and filters.matches({"agent": "OLLAMA_LOCAL", "mission_id": "", "detail": "Ollama Self-Heal"}):
        health = next((h for h in snapshot.get("system_health", []) if h.get("component") == "Ollama"), {})
        msgs_map = {
            "WARNING": "Ollama nu a răspuns la ultimele verificări HTTP locale.",
            "ATTEMPT": "Watchdog încearcă pornirea controlată a serviciului Ollama.",
            "FAILED": "Pornirea Ollama nu a fost confirmată încă.",
            "EXHAUSTED": "Bugetul automat de pornire Ollama s-a epuizat — necesită verificare manuală.",
        }
        if ol_state in msgs_map:
            add_item({
                "key": "self-heal:ollama",
                "ts": now + 1.8,
                "stamp": time.strftime("%H:%M:%S", time.localtime(now)),
                "mid": "",
                "agent": "OLLAMA_LOCAL",
                "badge": "AUTO-REPARARE · OLLAMA",
                "role_kind": "issue",
                "title": f"NEXUS · Recuperare Ollama ({ol_state})",
                "headline": f"Watchdog Ollama: {ol_state}",
                "message": msgs_map[ol_state],
                "detail": json.dumps(health, ensure_ascii=False, indent=2, default=str),
                "issue": True,
                "pinned": True,
            })

    # Sort chronologically: oldest history at top -> newest / live active items at bottom!
    items.sort(key=lambda r: (1 if r.get("pinned") else 0, float(r.get("ts") or 0.0)))
    return items


class ObservabilityEngine:
    """Single passive observability authority built over OrchestratorStore, LocalBridgeServer, and AML."""

    def __init__(self, backend: Any) -> None:
        self.backend = backend
        self._wall_boot = time.time()

    def _redact(self, obj: Any) -> Any:
        from nexus_redaction import redact_obj
        return redact_obj(obj)

    def _last_confirmed_local_progress(self, mission: dict[str, Any]) -> str:
        mid = str(mission.get("id") or "")
        if not mid or (mission.get("actual_executor") or mission.get("agent")) != "OLLAMA_LOCAL":
            return ""
        for item in reversed(self.backend.store.get_chat(mid, limit=200)):
            if item.get("role") != "progress":
                continue
            try:
                progress = json.loads(item.get("content") or "{}")
            except (TypeError, ValueError):
                continue
            if not isinstance(progress, dict) or progress.get("last_tool_ok") is not True:
                continue
            return (
                f"Pas {progress.get('step', '—')} · "
                f"{progress.get('last_tool') or 'operație'} · "
                f"{progress.get('evidence_count', 0)} dovezi observate."
            )
        return ""

    def _last_failed_local_operation(self, mission: dict[str, Any]) -> str:
        mid = str(mission.get("id") or "")
        if not mid or (mission.get("actual_executor") or mission.get("agent")) != "OLLAMA_LOCAL":
            return ""
        for item in reversed(self.backend.store.get_chat(mid, limit=200)):
            if item.get("role") != "progress":
                continue
            try:
                progress = json.loads(item.get("content") or "{}")
            except (TypeError, ValueError):
                continue
            if isinstance(progress, dict) and progress.get("last_tool_ok") is False:
                return str(progress.get("last_tool") or "")
            return ""
        return ""

    # ------------------------------------------------------------------
    # 1. Unified Correlated Event Stream
    # ------------------------------------------------------------------
    def collect_events(self, limit: int = 300, group_repetitive: bool = True, *, mission_rows=None) -> list[dict[str, Any]]:
        if getattr(self.backend, "_closed", False):
            return []
        store = self.backend.store
        missions = {m["id"]: m for m in (store.list_missions(include_local_chat=True) if mission_rows is None else mission_rows)}
        sql_events = store.list_events(limit=limit)

        raw_list: list[dict[str, Any]] = []
        prev_event_by_mission: dict[str, str] = {}

        # Process oldest-first to build parent_event_id & state transitions accurately
        for idx, ev in enumerate(reversed(sql_events)):
            ts = float(ev.get("at") or 0.0)
            mid = str(ev.get("mission") or ev.get("mission_id") or "")
            kind = str(ev.get("event") or ev.get("kind") or "EVENT")
            det = str(ev.get("detail") or "")
            m_obj = missions.get(mid, {})
            ag = str(m_obj.get("actual_executor") or m_obj.get("agent") or "")
            ev_id = f"EVT-S-{ev.get('seq', ev.get('id', idx))}"
            parent_id = prev_event_by_mission.get(mid) if mid else None
            if mid:
                prev_event_by_mission[mid] = ev_id

            cat = categorize_semantic_event(kind, "STORE")
            ku = kind.upper()
            sev = (
                "err"
                if any(x in ku for x in ("ERR", "FAIL", "REJECT"))
                else ("warn" if any(x in ku for x in ("BLOCK", "UNCERTAIN", "TIMEOUT", "QUOTA", "REQUEUE", "LIMIT")) else "info")
            )
            sender, recipient = ("NEXUS", ag or "SYSTEM")
            if ku in ("RESULT_READY", "WORKER_RESULT", "RESPONSE_CAPTURE_UNCERTAIN", "HISTORICAL_RESPONSE_REJECTED", "LATE_RESULT_RECONCILED", "ARTIFACT_INGEST", "INTER_AGENT_PROPOSAL"):
                sender, recipient = (ag or "WORKER", "NEXUS")
            elif ku in ("DIALOGUE_QUEUED", "REPORT_QUEUED", "REPORTED", "COORD_NUDGE", "COORD_SYNC_MISSING", "COORD_SYNC_UNCERTAIN", "COORD_SYNC_DUPLICATE", "PRIORITY_REVIEW_QUEUED", "REVIEW_NOTICE_QUEUED", "CODEX_QUOTA_NOTICE", "REPORT_DEFERRED"):
                sender, recipient = ("NEXUS", "COORDONATOR")
            elif ku in ("DIALOGUE_RECEIVED", "COORD_INGEST", "COORD_DONE", "COORD_STANDBY", "REVIEW_NOTICE_REPLY"):
                sender, recipient = ("COORDONATOR", "NEXUS")
            elif ku.startswith("AML_"):
                sender, recipient = ("AML", "NEXUS")
            elif ku.startswith("OPERATOR_") or ku.startswith("BROWSER_STOP"):
                sender, recipient = ("OPERATOR", ag or "NEXUS")
            elif ku.startswith("SELF_HEAL_"):
                sender, recipient = ("NEXUS", ag or "INFRA")

            dur = None
            if ku in ("RESULT_READY", "FAILED", "BLOCKED", "UNCERTAIN", "CANCELLED") and m_obj.get("dispatched_at") and m_obj.get("completed_at"):
                measured = m_obj.get("elapsed_s") if abs(ts - float(m_obj["completed_at"])) < 0.001 else None
                if measured is not None:
                    dur = round(measured, 2)

            raw_list.append({
                "event_id": ev_id,
                "trace_id": f"TRC-{mid}" if mid else "TRC-SESSION",
                "correlation_id": mid or "SESSION",
                "parent_event_id": parent_id,
                "ts": ts,
                "category": cat,
                "component": "OrchestratorStore",
                "kind": kind,
                "severity": sev,
                "agent": ag,
                "mission_id": mid,
                "sender": sender,
                "recipient": recipient,
                "model": str(m_obj.get("model") or ""),
                "new_state": kind if ku in ("APPROVED", "DISPATCHED", "RESULT_READY", "REPORTED", "BLOCKED", "FAILED", "UNCERTAIN", "CANCELLED") else "",
                "duration_s": dur,
                "reason": self._redact(det)[:260],
                "detail": self._redact(det),
                "repeat_count": 1,
            })

        bridge = getattr(self.backend, "bridge", None)
        if bridge is not None:
            for b_idx, tr in enumerate(reversed(bridge.get_trace(limit=120))):
                ts = float(tr.get("ts") or 0.0)
                src = str(tr.get("source") or "BRIDGE")
                det = str(tr.get("detail") or "")
                mids = tuple(str(mid) for mid in tr.get("mission_ids", ()) if mid)
                mid = str(tr.get("mission_id") or "")
                if not mid and not mids:
                    # Historical bridge entries have no structured mission field.
                    referenced = [
                        key for key in missions
                        if re.search(rf"(?<![\w-]){re.escape(key)}(?![\w-])", det, re.IGNORECASE)
                    ]
                    if len(referenced) == 1:
                        mid = referenced[0]
                ag = str(tr.get("agent") or missions.get(mid, {}).get("agent") or "")
                if not ag:
                    ag = next((role for role in ROLES if re.search(rf"\b{re.escape(role)}\b", det)), "")
                sev = "err" if "ERR" in src.upper() else ("warn" if any(x in src.upper() for x in ("UNCERTAIN", "REQUEUE", "BLOCK")) else "info")
                sender, recipient = ("NEXUS", ag or "BROWSER")
                if "WORKER_RESULT" in src or "CAPTURE" in src or "REPORT_ACK" in src:
                    sender, recipient = (ag or "BROWSER", "NEXUS")
                raw_list.append({
                    "event_id": f"EVT-B-{int(ts * 1000)}-{b_idx}",
                    "trace_id": f"TRC-{mid}" if mid else "TRC-BRIDGE",
                    "correlation_id": mid or "BRIDGE",
                    "parent_event_id": prev_event_by_mission.get(mid) if mid else None,
                    "ts": ts,
                    "category": categorize_semantic_event(src, "BRIDGE"),
                    "component": "BrowserBridge",
                    "kind": src,
                    "severity": sev,
                    "agent": ag,
                    "mission_id": mid,
                    "mission_ids": mids,
                    "sender": sender,
                    "recipient": recipient,
                    "model": "",
                    "new_state": "",
                    "duration_s": None,
                    "reason": self._redact(det)[:260],
                    "detail": self._redact(det),
                    "repeat_count": 1,
                })

        raw_list.sort(key=lambda x: x["ts"], reverse=True)

        if not group_repetitive or not raw_list:
            return raw_list[:limit]

        grouped: list[dict[str, Any]] = []
        for item in raw_list:
            if grouped:
                top = grouped[-1]
                if (
                    top["kind"] == item["kind"]
                    and top["mission_id"] == item["mission_id"]
                    and top["detail"] == item["detail"]
                    and abs(top["ts"] - item["ts"]) < 60.0
                ):
                    top["repeat_count"] = int(top.get("repeat_count", 1)) + 1
                    continue
            grouped.append(item)
        return grouped[:limit]

    # ------------------------------------------------------------------
    # 2. 10-Component System Health (HEALTHY/DEGRADED/UNAVAILABLE/UNKNOWN/STALE)
    # ------------------------------------------------------------------
    def build_system_health(self, *, missions=None) -> list[dict[str, Any]]:
        if getattr(self.backend, "_closed", False):
            return []
        now = time.time()
        ap = self.backend.autopilot
        with ap._lock:
            ap_on = bool(ap.enabled)
            last_dec = str(getattr(ap, "last_decision", ap.status_text) or "")
            rep = dict(ap.pending_report) if ap.pending_report else None

        team = self.backend.desk.mapping()
        browser_roles = [r for r, u in team.items() if not r.startswith("CODEX") and u]
        polls: dict[str, Any] = {}
        cap_telem: dict[str, Any] = {}
        bridge_alive = self.backend.bridge is not None
        if self.backend.bridge is not None:
            with self.backend.bridge._trace_lock:
                polls = dict(self.backend.bridge.tab_polls)
                cap_telem = dict(getattr(self.backend.bridge, "capture_telemetry", {}))

        fresh_roles = [r for r in browser_roles if r in polls and (now - float(polls[r].get("ts") or 0)) < 25.0]
        stale_roles = [r for r in browser_roles if r in polls and (now - float(polls[r].get("ts") or 0)) >= 25.0]
        last_poll_ts = max((float(polls[r]["ts"]) for r in polls if polls[r].get("ts")), default=None)

        # Ollama
        cached_models = getattr(self.backend, "_cached_models", None)
        models_ts = getattr(self.backend, "_models_checked_at", None)
        if cached_models is None:
            ol_status, ol_prob, ol_reason = "UNKNOWN", "Neverificat încă", "Ipoteză: interogarea inițială nu s-a încheiat."
        elif not cached_models:
            ol_status, ol_prob, ol_reason = "UNAVAILABLE", "0 modele / server oprit", "Confirmat: serviciul local Ollama nu a returnat modele."
        elif models_ts and (now - float(models_ts)) > 300:
            ol_status, ol_prob, ol_reason = "STALE", "Observație veche (>5m)", f"{len(cached_models)} modele la ultima verificare."
        else:
            cfg = self.backend.orchestrator_model()
            names = [m.get("name", "") for m in cached_models]
            has_cfg = cfg in names or any(cfg.split(":")[0] in n for n in names)
            ol_status = "HEALTHY" if has_cfg else "DEGRADED"
            ol_prob = "" if has_cfg else f"Modelul configurat {cfg} lipsește"
            ol_reason = f"Confirmat: {len(cached_models)} modele instalate ({cfg})."

        # Codex
        cx_exe = self.backend.display_codex_path() if hasattr(self.backend, "display_codex_path") else find_codex()
        if self.backend.codex_mode() == "disabled":
            cx_status, cx_prob, cx_reason = "UNKNOWN", "Dezactivat din setări", "Mod Codex = disabled."
        elif not cx_exe:
            cx_status, cx_prob, cx_reason = "UNAVAILABLE", "Executabil negăsit", "Confirmat: Codex CLI nu este în PATH."
        elif ap.codex_blocked_until > now:
            cx_status, cx_prob, cx_reason = "DEGRADED", "În cooldown cotă", ap.codex_block_reason or "Limită credite atinsă."
        else:
            cx_status, cx_prob, cx_reason = "HEALTHY", "", f"Confirmat: CLI găsit ({Path(cx_exe).name})."

        missions = self.backend.store.list_missions(include_local_chat=False) if missions is None else missions
        uncertain_ms = [m for m in missions if m.get("state") == "UNCERTAIN"]
        blocked_ms = [m for m in missions if m.get("state") == "BLOCKED"]

        with self.backend.store._lock:
            art_total = self.backend.store.db.execute("SELECT COUNT(*) FROM artifacts").fetchone()[0]
            art_unver = self.backend.store.db.execute(
                "SELECT COUNT(*) FROM artifacts WHERE transfer_status NOT IN ('VERIFIED', 'STORED')"
            ).fetchone()[0]

        aml_sum = self.backend.aml_status_summary() if hasattr(self.backend, "aml_status_summary") else {}
        aml_on = bool(aml_sum.get("enabled", True))
        aml_pending = int(aml_sum.get("pending_handoffs_count") or 0)

        def _age(ts_val: float | None) -> float | None:
            return round(max(0.0, now - float(ts_val)), 1) if ts_val else None

        return [
            {
                "component": "Orchestrator",
                "status": "HEALTHY" if (ap_on or missions is not None) else "UNKNOWN",
                "op_state": "RUNNING" if ap_on else ("WAITING" if rep else "STANDBY"),
                "last_ts": now,
                "age_s": 0.0,
                "problem": "",
                "reason": f"Confirmat: {'Autopilot ACTIV' if ap_on else 'Standby'} · {last_dec}",
            },
            {
                "component": "Ollama Runtime",
                "status": ol_status,
                "op_state": "READY" if ol_status == "HEALTHY" else ("OFFLINE" if ol_status == "UNAVAILABLE" else "UNKNOWN"),
                "last_ts": models_ts,
                "age_s": _age(models_ts),
                "problem": ol_prob,
                "reason": ol_reason,
            },
            {
                "component": "Browser Bridge",
                "status": "HEALTHY" if (bridge_alive and last_poll_ts and (now - last_poll_ts) < 30) else ("STALE" if (bridge_alive and last_poll_ts) else ("UNKNOWN" if bridge_alive else "UNAVAILABLE")),
                "op_state": "READY" if bridge_alive else "OFFLINE",
                "last_ts": last_poll_ts,
                "age_s": _age(last_poll_ts),
                "problem": "" if bridge_alive else "Server HTTP local oprit",
                "reason": f"Confirmat: port {getattr(self.backend.bridge, 'port', '—')}" if bridge_alive else "Bridge neinițializat.",
            },
            {
                "component": "Browser Workers",
                "status": "HEALTHY" if (browser_roles and len(fresh_roles) == len(browser_roles)) else ("DEGRADED" if fresh_roles else ("STALE" if stale_roles else "UNKNOWN")),
                "op_state": "READY" if fresh_roles else "OFFLINE",
                "last_ts": last_poll_ts,
                "age_s": _age(last_poll_ts),
                "problem": f"Taburi fără poll recent: {', '.join(stale_roles)}" if stale_roles else ("" if fresh_roles else "Niciun tab conectat"),
                "reason": f"{len(fresh_roles)}/{len(browser_roles)} roluri cu poll <25s.",
            },
            {
                "component": "Codex",
                "status": cx_status,
                "op_state": "READY" if cx_status == "HEALTHY" else "STANDBY",
                "last_ts": now,
                "age_s": 0.0,
                "problem": cx_prob,
                "reason": cx_reason,
            },
            {
                "component": "Response Capture",
                "status": "DEGRADED" if uncertain_ms else ("HEALTHY" if cap_telem else "UNKNOWN"),
                "op_state": "UNCERTAIN" if uncertain_ms else "READY",
                "last_ts": last_poll_ts,
                "age_s": _age(last_poll_ts),
                "problem": f"{len(uncertain_ms)} capturi incerte" if uncertain_ms else "",
                "reason": f"{len(cap_telem)} capturi telemetrizate în sesiune." if cap_telem else "Nicio captură efectuată încă în această sesiune.",
            },
            {
                "component": "Artifact Transfer",
                "status": "DEGRADED" if art_unver else ("HEALTHY" if art_total > 0 else "UNKNOWN"),
                "op_state": "WAITING" if art_unver else "READY",
                "last_ts": now if art_total else None,
                "age_s": 0.0 if art_total else None,
                "problem": f"{art_unver} artefacte neverificate" if art_unver else "",
                "reason": f"Confirmat: {art_total} artefacte cu SHA-256 în registru." if art_total else "Niciun artefact transferat încă.",
            },
            {
                "component": "AML",
                "status": "DEGRADED" if aml_pending else ("HEALTHY" if aml_on else "UNKNOWN"),
                "op_state": "WAITING" if aml_pending else ("READY" if aml_on else "STANDBY"),
                "last_ts": now,
                "age_s": 0.0,
                "problem": f"{aml_pending} propuneri transfer în așteptare" if aml_pending else "",
                "reason": f"Profil {aml_sum.get('profile', 'Generic')} · {aml_sum.get('last_context_level', 'L0_NATIVE')}.",
            },
            {
                "component": "Persistence",
                "status": "HEALTHY",
                "op_state": "READY",
                "last_ts": now,
                "age_s": 0.0,
                "problem": "",
                "reason": f"Confirmat: SQLite WAL activ ({Path(self.backend.store.root).name}).",
            },
            {
                "component": "Registrul misiunilor",
                "status": "DEGRADED" if (uncertain_ms or blocked_ms) else "HEALTHY",
                "op_state": "BLOCKED" if blocked_ms else ("UNCERTAIN" if uncertain_ms else "READY"),
                "last_ts": now,
                "age_s": 0.0,
                "problem": f"{len(blocked_ms)} blocate, {len(uncertain_ms)} incerte" if (blocked_ms or uncertain_ms) else "",
                "reason": f"Total misiuni: {len(missions)}.",
            },
        ]

    # ------------------------------------------------------------------
    # 3. Deterministic Incident Investigator & Snapshot Saver
    # ------------------------------------------------------------------
    def detect_incidents(self, *, missions=None) -> list[dict[str, Any]]:
        if getattr(self.backend, "_closed", False):
            return []
        now = time.time()
        missions = self.backend.store.list_missions(include_local_chat=False) if missions is None else missions
        events = self.backend.store.list_events(limit=250)
        incidents: list[dict[str, Any]] = []

        polls: dict[str, Any] = {}
        if self.backend.bridge is not None:
            with self.backend.bridge._trace_lock:
                polls = dict(self.backend.bridge.tab_polls)

        # 1. Mission-level deterministic anomalies
        for m in missions:
            mid = m.get("id", "")
            st = str(m.get("state") or "").upper()
            ag = str(m.get("actual_executor") or m.get("agent") or "")
            assigned_agent = str(m.get("requested_agent") or m.get("agent") or "")
            upd = float(m.get("updated") or m.get("created") or now)
            age_s = max(0.0, now - upd)
            err = str(m.get("error") or "")

            if st == "UNCERTAIN":
                incidents.append({
                    "incident_id": f"INC-CAP-{mid}",
                    "category": "Premature Capture / Uncertain Result",
                    "detected_at": upd,
                    "severity": "warn",
                    "component": "Response Capture",
                    "agent": ag,
                    "requested_agent": assigned_agent,
                    "actual_executor": ag,
                    "mission_id": mid,
                    "expected": "Răspuns finalizat cu buton Copy verificat și artefacte integre.",
                    "observed": err or "Răspuns extras fără semnale complete de finalizare.",
                    "evidence": [f"mission.state=UNCERTAIN", f"mission.error={err[:180]}"],
                    "confirmed_cause": err if "Copy" in err or "artefact" in err.lower() else "",
                    "hypotheses": ["Posibilă întrerupere de streaming în browser sau panou Canvas nedisponibil ca fișier."],
                    "impact": "Misiunea nu este transmisă automat Coordonatorului fără verificarea operatorului.",
                    "operation_error": err,
                    "failed_operation": self._last_failed_local_operation(m),
                    "last_confirmed_progress": self._last_confirmed_local_progress(m),
                    "recovery_possible": "UNKNOWN",
                    "operator_action": "Verifică dovezile înainte de reluare; nu există o confirmare automată a recuperării.",
                    "status": "OPEN",
                })
            elif st == "DISPATCHED":
                p = polls.get(ag)
                poll_age = (now - float(p["ts"])) if (p and p.get("ts")) else None
                if poll_age is not None and poll_age > 45.0:
                    incidents.append({
                        "incident_id": f"INC-STALE-{mid}",
                        "category": "Stale Telemetry",
                        "detected_at": now,
                        "severity": "warn",
                        "component": "Browser Bridge",
                        "agent": ag,
                        "requested_agent": assigned_agent,
                        "actual_executor": ag,
                        "mission_id": mid,
                        "expected": "Heartbeat la fiecare ~12s cât timp tabul lucrează la o misiune DISPATCHED.",
                        "observed": f"Ultimul semnal de la tabul {ag} a fost acum {int(poll_age)}s.",
                        "evidence": [f"mission.state=DISPATCHED", f"last_poll_age_s={round(poll_age, 1)}"],
                        "confirmed_cause": "",
                        "hypotheses": ["Tabul browserului a fost închis, blocat sau suspendat de browser."],
                        "impact": "Progresul generării nu poate fi confirmat în timp real.",
                        "operation_error": "",
                        "failed_operation": self._last_failed_local_operation(m),
                        "last_confirmed_progress": self._last_confirmed_local_progress(m),
                        "recovery_possible": "UNKNOWN",
                        "operator_action": "Verifică starea actuală a misiunii și a tabului; telemetria veche nu confirmă oprirea.",
                        "status": "OPEN",
                    })
                elif age_s > 2700.0:
                    incidents.append({
                        "incident_id": f"INC-STUCK-{mid}",
                        "category": "Stuck Mission",
                        "detected_at": now,
                        "severity": "warn",
                        "component": "Orchestrator",
                        "agent": ag,
                        "requested_agent": assigned_agent,
                        "actual_executor": ag,
                        "mission_id": mid,
                        "expected": "Finalizarea execuției în fereastra operațională obișnuită.",
                        "observed": f"Misiune în DISPATCHED de {format_duration_mmss(age_s)}.",
                        "evidence": [f"mission.state=DISPATCHED", f"elapsed_s={int(age_s)}"],
                        "confirmed_cause": "",
                        "hypotheses": ["Generare foarte lungă, reconectare prelungită sau tab blocat."],
                        "impact": "Blochează sinteza raportului final către Coordonator.",
                        "operation_error": "",
                        "failed_operation": self._last_failed_local_operation(m),
                        "last_confirmed_progress": self._last_confirmed_local_progress(m),
                        "recovery_possible": "UNKNOWN",
                        "operator_action": "Verifică ultima progresie și starea executantului înaintea oricărei reluări.",
                        "status": "OPEN",
                    })
            elif st in ("BLOCKED", "FAILED"):
                cat = "Repetitive Loop" if "3 încercări" in err or "loop" in err.lower() else "Mission Blocked / Failed"
                incidents.append({
                    "incident_id": f"INC-BLK-{mid}",
                    "category": cat,
                    "detected_at": upd,
                    "severity": "err" if st == "FAILED" else "warn",
                    "component": (
                        "Executant NVIDIA Nemotron" if ag == "NEMOTRON"
                        else ("Executant local OLLAMA" if ag == "OLLAMA_LOCAL" else "Orchestrator")
                    ),
                    "agent": ag,
                    "requested_agent": assigned_agent,
                    "actual_executor": ag,
                    "mission_id": mid,
                    "expected": "Execuție finalizată cu RESULT_READY.",
                    "observed": f"Stare {st}: {err or 'fără mesaj de eroare'}",
                    "evidence": [f"mission.state={st}", f"attempts={m.get('attempts', 0)}"],
                    "confirmed_cause": "",
                    "hypotheses": (
                        ["Mesajul operațional este observat; cauza rădăcină nu a fost verificată independent."]
                        if err else ["Cauză neînregistrată explicit în eroarea misiunii."]
                    ),
                    "impact": "Necesită decizia Coordonatorului sau intervenția operatorului.",
                    "operation_error": err,
                    "failed_operation": self._last_failed_local_operation(m),
                    "last_confirmed_progress": self._last_confirmed_local_progress(m),
                    "recovery_possible": "UNKNOWN",
                    "operator_action": "Verifică eroarea și dovezile; orice reluare rămâne supusă autorizării existente.",
                    "status": "OPEN",
                })

        # 2. Unconfirmed report transfer
        ap = self.backend.autopilot
        with ap._lock:
            rep = dict(ap.pending_report) if ap.pending_report else None
            rep_ts = float(getattr(ap, "pending_report_ts", 0.0) or 0.0)
        reported_ids: set[str] = set()
        if rep and rep_ts and (now - rep_ts) > 120.0:
            wait_s = round(now - rep_ts, 1)
            report_id = str(rep.get("id") or "")
            report_status = self.backend.coordinator_report_status(report_id)
            if report_status.get("ok") and not report_status.get("response_confirmed"):
                reported_ids.add(report_id)
                reason = str(report_status.get("deferred_reason") or "")
                incidents.append({
                    "incident_id": f"INC-XFER-{report_id}",
                    "category": "Unconfirmed Transfer",
                    "detected_at": now,
                    "severity": "warn",
                    "component": "Browser Bridge",
                    "agent": "COORDONATOR",
                    "requested_agent": "COORDONATOR",
                    "actual_executor": "Browser Bridge",
                    "mission_id": ", ".join(report_status.get("mission_ids") or []),
                    "report_id": report_id,
                    "expected": "Raportul este vizibil în conversația Coordonatorului, iar răspunsul său este confirmat.",
                    "observed": (
                        f"Raportul {report_id}: faza {report_status['phase']} "
                        f"(în așteptare {int(wait_s)}s)."
                    ),
                    "evidence": [
                        f"phase={report_status['phase']}",
                        f"prepared={report_status['prepared']}",
                        f"transmission_initiated={report_status['transmission_initiated']}",
                        f"message_observed={report_status['message_observed']}",
                        f"response_confirmed={report_status['response_confirmed']}",
                    ],
                    "confirmed_cause": reason,
                    "hypotheses": [] if reason else ["Cauza exactă a întârzierii nu este confirmată de jurnal."],
                    "impact": "Rezultatul rămâne conservat; nu se retransmite automat cât timp livrarea este incertă.",
                    "failed_operation": "Observarea și confirmarea răspunsului Coordonatorului.",
                    "last_confirmed_progress": str(report_status["phase"]),
                    "recovery_possible": "YES" if report_status.get("can_recover") else "Verifică starea înainte de orice reluare.",
                    "operator_action": str(report_status.get("next_action") or ""),
                    "status": "OPEN",
                })

        with self.backend.store._lock:
            deferred_rows = self.backend.store.db.execute(
                "SELECT value FROM settings WHERE key LIKE 'deferred_report:%'"
            ).fetchall()
        for row in deferred_rows:
            try:
                deferred = json.loads(row["value"])
            except (TypeError, ValueError):
                continue
            if not isinstance(deferred, dict) or not deferred.get("id"):
                continue
            report_id = str(deferred["id"])
            if report_id in reported_ids:
                continue
            report_status = self.backend.coordinator_report_status(report_id)
            if not report_status.get("ok") or report_status.get("response_confirmed"):
                continue
            reason = str(report_status.get("deferred_reason") or "")
            incidents.append({
                "incident_id": f"INC-XFER-{report_id}",
                "category": "Unconfirmed Transfer",
                "detected_at": float(deferred.get("deferred_at") or now),
                "severity": "warn",
                "component": "Browser Bridge",
                "agent": "COORDONATOR",
                "requested_agent": "COORDONATOR",
                "actual_executor": "Browser Bridge",
                "mission_id": ", ".join(report_status.get("mission_ids") or []),
                "report_id": report_id,
                "expected": "Mesajul și răspunsul Coordonatorului confirmate pentru același ID de livrare.",
                "observed": f"Raportul conservat {report_id}: faza {report_status['phase']}.",
                "evidence": [
                    f"phase={report_status['phase']}",
                    f"prepared={report_status['prepared']}",
                    f"transmission_initiated={report_status['transmission_initiated']}",
                    f"message_observed={report_status['message_observed']}",
                    f"response_confirmed={report_status['response_confirmed']}",
                ],
                "confirmed_cause": reason,
                "hypotheses": [] if reason else ["Cauza amânării nu este înregistrată explicit."],
                "impact": "Raportul rămâne conservat și nu este retransmis automat.",
                "failed_operation": "Confirmarea răspunsului la raportul deja transmis.",
                "last_confirmed_progress": str(report_status["phase"]),
                "recovery_possible": "YES" if report_status.get("can_recover") else "Verifică starea înainte de orice reluare.",
                "operator_action": str(report_status.get("next_action") or ""),
                "status": "OPEN",
            })

        # 3. Historical / Response Mismatch events
        for ev in events[:60]:
            ku = str(ev.get("event") or ev.get("kind") or "").upper()
            if "HISTORICAL_RESPONSE_REJECTED" in ku:
                mid = str(ev.get("mission") or ev.get("mission_id") or "")
                det = str(ev.get("detail") or "")
                incidents.append({
                    "incident_id": f"INC-MISMATCH-{ev.get('seq', ev.get('id', int(ev.get('at') or 0)))}",
                    "category": "Response Mismatch",
                    "detected_at": float(ev.get("at") or now),
                    "severity": "warn",
                    "component": "Response Capture",
                    "agent": "",
                    "mission_id": mid,
                    "expected": "Răspuns nou din conversația agentului responsabil.",
                    "observed": f"Răspuns respins determinist (NX-05): {det}",
                    "evidence": [f"event={ku}", det],
                    "confirmed_cause": det,
                    "hypotheses": [],
                    "impact": "Prevenire reușită a contaminării cu un răspuns vechi/greșit.",
                    "status": "MITIGATED",
                })
                break

        return incidents

    def save_incident_snapshot(self, incident: dict[str, Any], *, automatic: bool = False) -> Path:
        """Save a size-limited, secret-redacted local diagnostic snapshot for an incident."""
        snap_dir = Path(self.backend.store.root).parent / "incident-snapshots"
        snap_dir.mkdir(parents=True, exist_ok=True)
        inc_id = str(incident.get("incident_id") or f"INC-{int(time.time())}")
        safe_id = "".join(c if c.isalnum() or c in "-_" else "_" for c in inc_id)[:96]
        stamp = f"auto-{hashlib.sha256(inc_id.encode()).hexdigest()[:12]}" if automatic else str(time.time_ns())
        out_path = snap_dir / f"{safe_id}_{stamp}.json"
        if automatic and out_path.exists():
            return out_path
        ids = [mid.strip() for mid in str(incident.get("mission_id") or "").split(",") if mid.strip()]
        events = [
            event for event in self.collect_events(limit=120)
            if not ids or any(matches_mission(event, mid) for mid in ids)
        ][:40]
        payload = self._redact({
            "nexus_version": "0.10.1",
            "saved_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "incident": incident,
            "correlated_events": events,
            "system_health": self.build_system_health(),
            "aml_summary": self.backend.aml_status_summary() if hasattr(self.backend, "aml_status_summary") else {},
        })
        raw = json.dumps(payload, indent=2, ensure_ascii=False)
        while len(raw.encode("utf-8")) > 240_000 and payload["correlated_events"]:
            payload["correlated_events"].pop()
            payload["events_truncated"] = True
            raw = json.dumps(payload, indent=2, ensure_ascii=False)
        temp_path = out_path.with_suffix(".tmp")
        temp_path.write_text(raw, encoding="utf-8")
        temp_path.replace(out_path)

        # Retention cap: keep latest 30 snapshots
        snaps = sorted(snap_dir.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
        for old_p in snaps[30:]:
            try:
                old_p.unlink(missing_ok=True)
            except Exception:
                pass
        return out_path

    # ------------------------------------------------------------------
    # 4. Neural Flow Radial Graph Model
    # ------------------------------------------------------------------
    def build_neural_graph(
        self,
        *,
        show_all: bool = False,
        mission_filter: str = "",
        agent_filter: str = "",
        query: str = "",
    ) -> dict[str, Any]:
        if getattr(self.backend, "_closed", False):
            return {"hub": {}, "nodes": [], "edges": [], "incidents": [], "health_summary": {}}
        now = time.time()
        ag_rows = self.backend.agent_status_snapshot()
        health = self.build_system_health()
        scope = DiagnosticFilters(mission_id=mission_filter, agent=agent_filter)
        detected_incidents = self.detect_incidents()
        incidents = [i for i in detected_incidents if scope.matches(i)]
        events = [e for e in self.collect_events(limit=120) if scope.matches(e)]
        mf = mission_filter.strip()
        missions = self.backend.store.list_missions(include_local_chat=False)
        missions_by_id = {m["id"]: m for m in missions}
        selected_mission = next((m for m in missions if m["id"].casefold() == mf.casefold()), None) if mf else None

        inc_by_agent: dict[str, list[dict[str, Any]]] = {}
        inc_by_comp: dict[str, list[dict[str, Any]]] = {}
        for inc in incidents:
            if inc.get("status") != "OPEN":
                continue
            if inc.get("agent"):
                inc_by_agent.setdefault(inc["agent"].upper(), []).append(inc)
            if inc.get("component"):
                inc_by_comp.setdefault(inc["component"], []).append(inc)

        ap = self.backend.autopilot
        with ap._lock:
            ap_on = bool(ap.enabled)
            last_dec = str(getattr(ap, "last_decision", ap.status_text) or "Standby")
            rep = dict(ap.pending_report) if ap.pending_report else None

        aml_sum = self.backend.aml_status_summary() if hasattr(self.backend, "aml_status_summary") else {}
        ctx_lvl = str(aml_sum.get("last_context_level") or "L0_NATIVE").split("_", 1)[0]
        aml_badge = f"AML · {ctx_lvl}" if aml_sum.get("enabled", True) else "AML · OFF"

        open_incidents = [i for i in incidents if i.get("status") == "OPEN"]
        active_agents = [r for r in ag_rows if r.get("relevant") and r.get("id") not in ("ORCHESTRATOR", "AML")]
        if open_incidents:
            hub_label_state = "Necesită atenție"
        elif rep:
            hub_label_state = "Trimite raport"
        elif active_agents:
            hub_label_state = "Coordonează"
        elif ap_on:
            hub_label_state = "Monitorizează"
        else:
            hub_label_state = "Standby"

        sub_ops: list[str] = []
        if ap_on:
            sub_ops.append(f"Autopilot: {last_dec[:64]}")
        if rep:
            sub_ops.append(f"Raport pendinte: {rep.get('id')}")
        for r in active_agents[:4]:
            sub_ops.append(f"{r['name']}: {r['state']} {r.get('mission_id') or ''}".strip())

        hub = {
            "id": "NEXUS",
            "name": "NEXUS",
            "kind": "hub",
            "state": "BLOCKED" if open_incidents else ("RUNNING" if (ap_on or active_agents) else "STANDBY"),
            "state_label": hub_label_state,
            "aml_badge": aml_badge,
            "model": self.backend.orchestrator_model(),
            "decision": last_dec,
            "sub_ops": sub_ops,
            "incidents_count": len(open_incidents),
        }

        nodes: list[dict[str, Any]] = []
        edges: list[dict[str, Any]] = []

        # Recent communication lookup (< 18s = live directional pulse!)
        recent_out: dict[str, dict[str, Any]] = {}
        recent_in: dict[str, dict[str, Any]] = {}
        for ev in events:
            age = now - float(ev.get("ts") or 0)
            ag = str(ev.get("agent") or "").upper()
            if not ag or communication_status(ev["kind"], ev["detail"]) not in {"CONFIRMAT", "TRANSMIS"}:
                continue
            if ev.get("sender") == "NEXUS" and ag not in recent_out:
                recent_out[ag] = {**ev, "age_s": age}
            elif ev.get("recipient") == "NEXUS" and ag not in recent_in:
                recent_in[ag] = {**ev, "age_s": age}

        # 1. Agent Nodes
        selected_requested = (
            str(selected_mission.get("requested_agent") or selected_mission.get("agent") or "")
            if selected_mission else ""
        )
        selected_actual = (
            str(selected_mission.get("actual_executor") or selected_requested)
            if selected_mission else ""
        )
        selected_agents = {agent.casefold() for agent in (selected_requested, selected_actual) if agent}
        agent_names = {
            str(row.get("id") or "").casefold(): str(row.get("name") or row.get("id") or "")
            for row in ag_rows
        }
        for r in ag_rows:
            rid = str(r.get("id") or "")
            if rid in ("ORCHESTRATOR", "AML"):
                continue
            if (
                agent_filter
                and rid.casefold() != agent_filter.strip().casefold()
                and not (
                    selected_mission
                    and agent_filter.strip().casefold() in selected_agents
                    and rid.casefold() in selected_agents
                )
            ):
                continue
            ag_incs = inc_by_agent.get(rid.upper(), [])
            if mf:
                is_assigned = bool(selected_mission and rid.casefold() == selected_requested.casefold())
                is_executor = bool(selected_mission and rid.casefold() == selected_actual.casefold())
                is_participant = is_assigned or is_executor
                has_event = any(str(ev.get("agent") or "").casefold() == rid.casefold() for ev in events)
                if not (is_participant or has_event or ag_incs):
                    continue
                if is_executor and not matches_mission(r, mf):
                    state = map_operational_state(selected_mission["state"])
                    actual_model = r.get("model")
                    if selected_actual.casefold() == selected_requested.casefold():
                        actual_model = selected_mission.get("model") or actual_model
                    r = {**r, "mission_id": selected_mission["id"], "state": state,
                         "activity": state, "duration_s": None, "reason": selected_mission.get("error"),
                         "model": actual_model}
                elif is_assigned and not is_executor:
                    actual_name = agent_names.get(selected_actual.casefold(), selected_actual)
                    r = {
                        **r,
                        "mission_id": selected_mission["id"],
                        "state": "STANDBY",
                        "activity": f"Atribuit, dar executat de {actual_name}",
                        "duration_s": None,
                        "reason": selected_mission.get("reallocation_reason")
                                  or f"Executantul efectiv este {selected_actual}.",
                        "model": selected_mission.get("model") or r.get("model"),
                    }
            mid = str(r.get("mission_id") or "")
            if mf and not matches_mission(r, mf):
                mid = selected_mission["id"] if selected_mission else mf
                r = {**r, "state": "STANDBY", "activity": "Eveniment asociat", "duration_s": None, "reason": ""}
            is_rel = bool(r.get("relevant") or ag_incs or mf)
            if not show_all and not is_rel:
                continue

            st = str(r.get("state") or "STANDBY").upper()
            dur_s = float(r.get("duration_s") or 0.0) if r.get("duration_s") else None
            if st in {"RUNNING", "GENERATING"} and mid:
                current = selected_mission if mf else missions_by_id.get(mid)
                measured = self.backend.store.measured_attempt_duration(current) if current else None
                if measured is not None:
                    dur_s = measured
            last_out = recent_out.get(rid.upper())
            last_in = recent_in.get(rid.upper())

            node = {
                "id": rid,
                "name": r.get("name") or rid,
                "kind": r.get("kind") or "agent",
                "is_infra": False,
                "state": st,
                "connected": bool(r.get("connected")),
                "can_accept": bool(r.get("available")),
                "model": r.get("model") or "",
                "mission_id": mid,
                "activity": r.get("activity") or st,
                "duration_s": dur_s,
                "duration_txt": format_duration_mmss(dur_s) if dur_s else "",
                "reason": r.get("reason") or "",
                "assigned_agent": selected_requested if mf and rid.casefold() in selected_agents else "",
                "actual_executor": selected_actual if mf and rid.casefold() in selected_agents else "",
                "reallocation_reason": (
                    str(selected_mission.get("reallocation_reason") or "")
                    if mf and rid.casefold() in selected_agents
                    and selected_actual.casefold() != selected_requested.casefold()
                    else ""
                ),
                "rerouted_from": (
                    selected_requested if mf and rid.casefold() == selected_requested.casefold()
                    and selected_actual.casefold() != selected_requested.casefold() else ""
                ),
                "rerouted_to": (
                    agent_names.get(selected_actual.casefold(), selected_actual)
                    if mf and rid.casefold() == selected_requested.casefold()
                    and selected_actual.casefold() != selected_requested.casefold() else ""
                ),
                "url": r.get("url") or "",
                "relevant": is_rel,
                "incidents": ag_incs,
                "last_sent": last_out.get("detail", "") if last_out else "",
                "last_received": last_in.get("detail", "") if last_in else "",
            }
            if not _matches_query(node, query):
                continue
            nodes.append(node)

            # Animate only the latest observed transfer, in its recorded direction.
            edge_ev = max((ev for ev in (last_out, last_in) if ev), key=lambda ev: ev["ts"], default=None)
            pulse_dir = ""
            if st == "UNCERTAIN":
                edge_state = "uncertain"
            elif st == "FAILED":
                edge_state = "error"
            elif st in ("WAITING", "BLOCKED") or (rid == "COORDONATOR" and rep):
                edge_state = "waiting"
            elif st in ("GENERATING", "RUNNING"):
                edge_state = "in_progress"
            elif st == "RESULT_READY":
                edge_state = "confirmed"
            elif ag_incs:
                edge_state = "error"
            else:
                edge_state = "observed" if is_rel else "configured"
            if edge_ev and 0 <= edge_ev["age_s"] < 18.0 and edge_state not in {"uncertain", "error", "waiting"}:
                pulse_dir = "in" if edge_ev["recipient"] == "NEXUS" else "out"

            edges.append({
                "id": f"EDGE-NEXUS-{rid}",
                "source": edge_ev["sender"] if edge_ev else "NEXUS",
                "target": edge_ev["recipient"] if edge_ev else rid,
                "peer_id": rid,
                "state": edge_state,
                "pulse": pulse_dir,  # "" | "out" | "in"
                "mission_id": mid or (edge_ev.get("mission_id", "") if edge_ev else ""),
                "trace_id": edge_ev.get("trace_id", f"TRC-{mid}" if mid else "TRC-SESSION") if edge_ev else "TRC-CONFIG",
                "comm_type": edge_ev.get("kind", "CONFIGURED_LINK") if edge_ev else "CONFIGURED_LINK",
                "ts": edge_ev.get("ts") if edge_ev else None,
                "duration_s": dur_s,
                "message": edge_ev.get("detail", "") if edge_ev else "Relație configurată (fără trafic recent în sesiune).",
                "ack_confirmed": bool(edge_ev and communication_status(edge_ev["kind"], edge_ev["detail"]) == "CONFIRMAT"),
                "incidents": ag_incs,
            })

        # 2. Infrastructure Component Nodes (shown when active/problematic, or in Toți mode)
        infra_specs = [
            ("BROWSER_BRIDGE", "Browser Bridge", "Browser Bridge"),
            ("RESPONSE_CAPTURE", "Response Capture", "Response Capture"),
            ("ARTIFACT_TRANSFER", "Artifact Transfer", "Artifact Transfer"),
            ("AML_ENGINE", "AML Runtime", "AML"),
            ("PERSISTENCE", "Persistence", "Persistence"),
        ]
        health_map = {h["component"]: h for h in health}
        for nid, label, h_key in infra_specs:
            h_info = health_map.get(h_key, {})
            c_incs = inc_by_comp.get(h_key, [])
            h_st = str(h_info.get("status") or "UNKNOWN")
            has_issue = h_st in ("DEGRADED", "UNAVAILABLE") or bool(c_incs)
            is_active_infra = has_issue or (nid == "BROWSER_BRIDGE" and bool(active_agents))
            if mf and not c_incs:
                continue
            if not show_all and not is_active_infra:
                continue
            op_st = "BLOCKED" if c_incs else str(h_info.get("op_state") or "READY")
            node = {
                "id": nid,
                "name": label,
                "kind": "infra",
                "is_infra": True,
                "state": op_st,
                "connected": h_st not in ("UNAVAILABLE", "UNKNOWN"),
                "can_accept": True,
                "model": "",
                "mission_id": c_incs[0].get("mission_id", "") if c_incs else "",
                "activity": c_incs[0].get("category", "") if c_incs else (h_info.get("problem") or h_st),
                "duration_s": None,
                "duration_txt": "",
                "reason": h_info.get("reason") or "",
                "url": "",
                "relevant": is_active_infra,
                "incidents": c_incs,
                "last_sent": "",
                "last_received": "",
            }
            if not _matches_query(node, query):
                continue
            if agent_filter and not c_incs:
                continue
            nodes.append(node)
            edges.append({
                "id": f"EDGE-NEXUS-{nid}",
                "source": "NEXUS",
                "target": nid,
                "peer_id": nid,
                "state": "error" if c_incs else ("observed" if is_active_infra else "configured"),
                "pulse": "",
                "mission_id": c_incs[0].get("mission_id", "") if c_incs else "",
                "trace_id": "TRC-INFRA",
                "comm_type": h_key,
                "ts": h_info.get("last_ts"),
                "duration_s": None,
                "message": h_info.get("reason") or "",
                "ack_confirmed": False,
                "incidents": c_incs,
            })

        healthy_cnt = sum(1 for h in health if h["status"] == "HEALTHY")
        warn_cnt = sum(1 for h in health if h["status"] in ("DEGRADED", "UNAVAILABLE", "STALE"))
        return {
            "hub": hub,
            "mission_ids": [m["id"] for m in missions],
            "nodes": nodes,
            "edges": edges,
            "incidents": incidents,
            "open_incidents": [incident for incident in detected_incidents if incident["status"] == "OPEN"],
            "health": health,
            "health_summary": {"healthy": healthy_cnt, "attention": warn_cnt, "total": len(health)},
        }

    # ------------------------------------------------------------------
    # 5. Waterfall Execution Timeline, Communications, State & Decisions
    # ------------------------------------------------------------------
    def build_timeline_spans(self, agent_filter: str = "", mission_filter: str = "") -> list[dict[str, Any]]:
        """Return only spans with real verifiable start & end (or ongoing active start..now)."""
        if getattr(self.backend, "_closed", False):
            return []
        now = time.time()
        missions = self.backend.store.list_missions(include_local_chat=False)
        af = agent_filter.strip().upper()
        mf = mission_filter.strip().upper()
        spans: list[dict[str, Any]] = []

        for m in missions:
            mid = str(m.get("id") or "")
            ag = str(m.get("actual_executor") or m.get("agent") or "")
            if af and af != ag.upper():
                continue
            if mf and mf != mid.upper():
                continue
            disp = m.get("dispatched_at")
            comp = m.get("completed_at")
            st = str(m.get("state") or "")
            if disp:
                t_start = float(disp)
                ongoing = st in ("DISPATCHED", "RUNNING", "VALIDATING") or not comp
                measured = self.backend.store.measured_attempt_duration(m)
                t_end = max(t_start, now if ongoing else float(comp))
                spans.append({
                    "span_id": f"SPAN-{mid}",
                    "mission_id": mid,
                    "agent": ag,
                    "component": "Executor",
                    "label": f"{ag} · {mid}",
                    "state": map_operational_state(st),
                    "raw_state": st,
                    "start_ts": t_start,
                    "end_ts": t_end,
                    "duration_s": round(measured if measured is not None else t_end - t_start, 2),
                    "duration_source": "monotonic" if measured is not None else "calendar",
                    "ongoing": ongoing,
                    "error": m.get("error") or "",
                })
        spans.sort(key=lambda s: s["start_ts"])
        return spans[-60:]

    def build_communications(
        self, agent_filter: str = "", mission_filter: str = "", *, filters: DiagnosticFilters | None = None,
    ) -> list[dict[str, Any]]:
        scope = filters or DiagnosticFilters(mission_id=mission_filter, agent=agent_filter)
        comms: list[dict[str, Any]] = []
        for ev in self.collect_events(limit=250, group_repetitive=False):
            status = communication_status(ev["kind"], ev["detail"])
            if status == "OBSERVAT" and ev["category"] not in ("Comunicații", "Misiuni", "Response Capture", "Browser Bridge"):
                continue
            if ev["kind"] in ("APPROVED", "CREATED"):
                continue
            if not scope.matches({**ev, "status": status}):
                continue
            comms.append({
                "ts": ev["ts"], "sender": ev["sender"], "recipient": ev["recipient"],
                "mission_id": ev["mission_id"], "mission_ids": ev.get("mission_ids", ()),
                "kind": ev["kind"], "status": status, "category": ev["category"],
                "duration_s": ev["duration_s"], "message": ev["detail"], "event_id": ev["event_id"],
            })
        return comms[:150]

    def build_mission_state_chain(self, mission_id: str) -> list[dict[str, Any]]:
        if not mission_id or getattr(self.backend, "_closed", False):
            return []
        evs = [
            e for e in reversed(self.backend.store.list_events(limit=400))
            if str(e.get("mission") or e.get("mission_id") or "") == mission_id
        ]
        chain: list[dict[str, Any]] = []
        for idx, e in enumerate(evs):
            ts = float(e.get("at") or 0.0)
            nxt_ts = float(evs[idx + 1].get("at") or ts) if idx + 1 < len(evs) else time.time()
            chain.append({
                "state": str(e.get("event") or e.get("kind") or ""),
                "ts": ts,
                "spent_s": round(max(0.0, nxt_ts - ts), 1),
                "detail": self._redact(str(e.get("detail") or "")),
            })
        return chain

    def build_response_capture_details(self) -> list[dict[str, Any]]:
        """Build 10-stage verifiable Response Capture monitor entries."""
        if getattr(self.backend, "_closed", False):
            return []
        cap_telem: dict[str, Any] = {}
        if self.backend.bridge is not None:
            with self.backend.bridge._trace_lock:
                cap_telem = dict(getattr(self.backend.bridge, "capture_telemetry", {}))
        missions = {m["id"]: m for m in self.backend.store.list_missions(include_local_chat=False)}
        out: list[dict[str, Any]] = []
        canonical = [
            ("PROMPT_PREPARED", "1. Prompt pregătit"),
            ("PROMPT_TRANSMITTED", "2. Prompt transmis"),
            ("PROMPT_RECOVERED", "2b. Prompt recuperat (fără retransmitere)"),
            ("GENERATION_DETECTED", "3. Generare detectată"),
            ("GENERATION_ACTIVE", "4. Răspuns în generare"),
            ("COMPLETION_VERIFIED", "5. Finalizare verificată (Copy + !Stop)"),
            ("RESPONSE_EXTRACTED", "6. Răspuns extras"),
            ("RESULT_RECORDED", "7. Rezultat înregistrat în SQLite"),
        ]
        all_ids = list(dict.fromkeys([*cap_telem.keys(), *[m for m, obj in missions.items() if obj.get("state") in ("DISPATCHED", "UNCERTAIN", "RESULT_READY", "REPORTED")]]))
        for mid in all_ids[:25]:
            m = missions.get(mid, {})
            tel = cap_telem.get(mid, {})
            seen = {s.get("stage"): s.get("ts") for s in (tel.get("stages") or []) if isinstance(s, dict)}
            if m.get("dispatched_at"):
                seen.setdefault("PROMPT_PREPARED", float(m["dispatched_at"]) * 1000.0)
            if m.get("state") in ("RESULT_READY", "REPORTED"):
                seen.setdefault("RESULT_RECORDED", float(m.get("completed_at") or m.get("updated") or 0) * 1000.0)
            stages_view = [
                {"code": code, "label": lbl, "confirmed": code in seen}
                for code, lbl in canonical
                if code != "PROMPT_RECOVERED" or "PROMPT_RECOVERED" in seen
            ]
            out.append({
                "mission_id": mid,
                "agent": m.get("agent", ""),
                "state": m.get("state", ""),
                "signals": tel.get("signals") or {},
                "elapsed_ms": tel.get("elapsed_ms"),
                "reason": tel.get("reason") or m.get("error") or ("În generare — rezultatul NU este final." if m.get("state") == "DISPATCHED" else "—"),
                "stages": stages_view,
            })
        return out

    def build_performance_profile(self) -> dict[str, Any]:
        stats = self.backend.store.get_operational_stats()
        events = self.backend.store.list_events(limit=500)
        spans = self.build_timeline_spans()
        cum_span_s = round(sum(s["duration_s"] for s in spans), 1)
        wall_span_s = round((max(s["end_ts"] for s in spans) - min(s["start_ts"] for s in spans)), 1) if spans else 0.0
        aml_sum = self.backend.aml_status_summary() if hasattr(self.backend, "aml_status_summary") else {}
        return {
            "total_operations": len(events),
            "unique_missions": stats.get("unique_missions", 0),
            "executions": stats.get("total_executions", 0),
            "retries": stats.get("total_retries", 0),
            "duplicates_prevented": stats.get("duplicates_prevented", 0),
            "fallbacks": stats.get("fallbacks", 0),
            "avg_mission_duration_s": round(float(stats.get("avg_duration_s") or 0.0), 1),
            "cumulative_parallel_duration_s": cum_span_s,
            "calendar_window_s": wall_span_s,
            "aml_interventions": int(aml_sum.get("interventions_count") or 0),
            "errors_count": sum(1 for e in events if any(k in str(e.get("event") or e.get("kind") or "").upper() for k in ("ERR", "FAIL", "BLOCK"))),
            "recovered_count": sum(1 for e in events if "RECOVER" in str(e.get("event") or e.get("kind") or "").upper()),
        }
