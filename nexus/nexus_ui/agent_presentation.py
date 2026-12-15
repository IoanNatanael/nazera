"""Read-only agent-row attribution. No provider probes, actions or configuration writes."""

from nexus_governance import map_operational_state

# Persisted task states relevant to the activity strip; prefer current execution
# over older incidents, without rewriting either record.
DISPLAY_STATES = ("RUNNING", "DISPATCHED", "VALIDATING", "UNCERTAIN", "BLOCKED",
                  "FAILED", "RESULT_READY", "AWAITING_DECISION", "WAITING", "APPROVED")
_PRIORITY = {s: i for i, s in enumerate(DISPLAY_STATES)}


def presented_executor(mission):
    """Use recorded actual executor if present; never infer a transfer."""
    return str(mission.get("actual_executor") or mission.get("agent") or "").strip().upper()


def visible_missions(missions, executor):
    return sorted((m for m in missions if presented_executor(m) == executor
                   and m.get("state") in _PRIORITY), key=lambda m: _PRIORITY[m["state"]])


def nemotron_display(status, mission):
    """Configured launcher is not a running task or confirmed online runtime."""
    if mission is not None:
        state = map_operational_state(mission.get("state"))
    elif status.get("state") in ("WAITING", "READY"):
        state = "STANDBY"
    else:
        state = status.get("state") or "OFFLINE"
    connected = status.get("connected") is True
    available = bool(connected and status.get("available") is True and state in ("STANDBY", "READY"))
    if mission is not None:
        activity = f"{state} · {mission.get('id')}"
    elif status.get("configured"):
        activity = "Gateway conectat · fără misiune" if connected else "Configurat · gateway neconfirmat · fără misiune"
    else:
        activity = "Launcher Codex NVIDIA indisponibil"
    return {"state": state, "connected": connected, "available": available,
            "relevant": state not in ("STANDBY", "OFFLINE", "STOPPED"), "activity": activity,
            "availability_label": ("Disponibil" if available else "Disponibilitate neconfirmată"
                                   if not connected and status.get("configured") and mission is None
                                   and not status.get("authorization_error") else "Ocupat / Indisponibil")}


def plain_reply_headline(snapshot, autopilot_enabled):
    """Only a status hint: no inference about the coordinator's intent."""
    receipt = snapshot.get("coordinator_last_receipt")
    if (not autopilot_enabled or not isinstance(receipt, dict)
            or receipt.get("outcome") not in ("REPLY_RECEIVED", "NO_NEW_MISSIONS")
            or snapshot.get("pending_report") or snapshot.get("active_missions")
            or snapshot.get("roadmap_completed")):
        return ""
    # Do not replace a more recent runtime/technical status with an older receipt.
    current = str(snapshot.get("last_decision") or "").strip()
    recorded = str(receipt.get("message") or "").strip()
    if current and current not in (recorded, "Răspuns primit · conversație fără mandat nou",
                                    "Mesaj recepționat · 0 misiuni noi"):
        return ""
    return "Răspuns fără mandat nou · finalizare neconfirmată · Clarifică starea"
