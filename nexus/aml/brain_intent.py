"""Natural-language operator intent router for Brain Direct (Stage 3).

Converts conversational Romanian/English operator messages into a structured,
1-click confirmation proposal WITHOUT auto-executing destructive or external actions.
Pure questions and negated commands are passed through to AML for normal explanation.
"""

from __future__ import annotations

import re
import unicodedata
from typing import Any


def _strip_accents(text: str) -> str:
    norm = "".join(c for c in unicodedata.normalize("NFD", text.lower()) if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", norm).strip()


_QUESTION_OPENERS = re.compile(
    r"^(?:de ce|ce face|ce se intampla|cum|unde|cand|care|cat|explica|explica-mi|spune-mi de ce|why|what is|how does)\b"
)
_NEGATION_RE = re.compile(r"\b(?:nu\s+opri|nu\s+schimba|nu\s+pune\s+pauza|nu\s+trimite|don't\s+stop|do\s+not\s+stop)\b")

_AGENT_ALIASES: tuple[tuple[str, str], ...] = (
    ("worker gpt 2", "WORKER_GPT_II"),
    ("worker gpt ii", "WORKER_GPT_II"),
    ("worker_gpt_ii", "WORKER_GPT_II"),
    ("worker 2", "WORKER_GPT_II"),
    ("worker gpt 1", "WORKER_GPT_I"),
    ("worker gpt i", "WORKER_GPT_I"),
    ("worker_gpt_i", "WORKER_GPT_I"),
    ("worker 1", "WORKER_GPT_I"),
    ("arhitect 2", "ARHITECT_II"),
    ("arhitect ii", "ARHITECT_II"),
    ("arhitect_ii", "ARHITECT_II"),
    ("arhitect 1", "ARHITECT_I"),
    ("arhitect i", "ARHITECT_I"),
    ("arhitect_i", "ARHITECT_I"),
    ("security", "SECURITY"),
    ("designer", "DESIGNER"),
    ("ollama", "OLLAMA_LOCAL"),
    ("nemotron", "NEMOTRON"),
    ("codex 1", "CODEX_1"),
    ("codex 2", "CODEX_2"),
)


def _find_mentioned_missions(text: str, missions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    found = []
    for m in missions:
        mid = str(m.get("id") or "")
        if mid and re.search(rf"(?<![\w-]){re.escape(mid)}(?![\w-])", text, re.IGNORECASE):
            found.append(m)
    return found


def _find_mentioned_agent(norm: str) -> str:
    for alias, canonical in _AGENT_ALIASES:
        if re.search(rf"\b{re.escape(alias)}\b", norm):
            return canonical
    return ""


def _pick_target_mission(
    text: str,
    norm: str,
    missions: list[dict[str, Any]],
    *,
    preferred_states: tuple[str, ...],
    local_only: bool = False,
    local_activities: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    local_ids = set((local_activities or {}).keys())

    def _eligible(m: dict[str, Any]) -> bool:
        if local_only:
            ag = str(m.get("actual_executor") or m.get("agent") or "")
            return m.get("id") in local_ids or ag in ("OLLAMA_LOCAL", "NEMOTRON")
        return True

    # 1. Exact ID mentioned by user
    explicit = set(re.findall(r"(?<![\w-])M-[A-Za-z0-9_-]+(?![\w-])", text, re.IGNORECASE))
    known = {str(m.get("id") or "").casefold() for m in missions}
    if any(mid.casefold() not in known for mid in explicit):
        return None
    mentioned = [m for m in _find_mentioned_missions(text, missions) if _eligible(m)]
    if len(mentioned) == 1:
        return mentioned[0]
    if len(mentioned) > 1:
        return None  # ambiguous multiple IDs

    # 2. Agent role mentioned by user (e.g. "oprește-l pe Worker GPT I")
    role = _find_mentioned_agent(norm)
    if role:
        by_role = [
            m for m in missions
            if _eligible(m)
            and (m.get("agent") == role or m.get("actual_executor") == role)
            and m.get("state") in preferred_states
        ]
        if len(by_role) == 1:
            return by_role[0]

    # 3. Single active mission in preferred states ("ce face acum", "misiunea curentă")
    active = [m for m in missions if _eligible(m) and m.get("state") in preferred_states]
    if len(active) == 1:
        return active[0]
    return None


def propose_natural_intent(
    text: str,
    evidence: dict[str, Any],
    *,
    local_activities: dict[str, Any] | None = None,
    has_deferred_replies: bool = False,
) -> dict[str, Any] | None:
    """Analyze a natural Romanian/English operator message and return a 1-click confirmation proposal,
    or None when the message is a normal question or ambiguous prose for AML."""
    raw = str(text or "").strip()
    if not raw or len(raw) > 2000:
        return None
    norm = _strip_accents(raw)
    if _NEGATION_RE.search(norm):
        return None
    # Pure questions without explicit imperative action go to AML
    if _QUESTION_OPENERS.search(norm) and not re.search(
        r"\b(?:opreste|intrerupe|pauza|schimba|treci pe|spune[- ]?i|zi[- ]?i|trimite|escaladeaza|stop)\b",
        norm,
    ):
        return None

    missions = list(evidence.get("missions") or [])
    local_acts = local_activities or {}

    # ------------------------------------------------------------------
    # 1. Switch primary executor (Codex <-> Ollama)
    # ------------------------------------------------------------------
    if re.search(r"\b(?:schimba|treci|trecem|seteaza|foloseste|muta|switch)\b", norm) and re.search(
        r"\b(?:codex|ollama)\b", norm
    ):
        wants_codex = bool(re.search(r"\b(?:pe|in|la|ca|foloseste|switch to)\s+codex\b", norm)) or (
            "codex" in norm and "din ollama" in norm
        )
        wants_ollama = bool(re.search(r"\b(?:pe|in|la|ca|foloseste|switch to)\s+ollama\b", norm)) or (
            "ollama" in norm and "din codex" in norm
        )
        if wants_codex and not wants_ollama:
            return {
                "kind": "SWITCH_EXECUTOR",
                "target": "codex",
                "payload": "codex",
                "title": "Schimbare executant principal → Codex CLI",
                "summary": "Voi seta Codex CLI ca executant principal (primary_provider=codex, codex_mode=primary).",
                "confirm_label": "✓ Treci pe Codex",
            }
        if wants_ollama and not wants_codex:
            return {
                "kind": "SWITCH_EXECUTOR",
                "target": "ollama",
                "payload": "ollama",
                "title": "Schimbare executant principal → Ollama Local",
                "summary": "Voi seta Ollama Local ca executant principal (primary_provider=ollama, codex_mode=secondary).",
                "confirm_label": "✓ Treci pe Ollama",
            }

    # ------------------------------------------------------------------
    # 2. Direct message to Coordinator in natural language
    #    e.g. "spune-i coordonatorului să verifice mai întâi testele"
    #         "zi-i la coordonator să oprească planul vechi"
    # ------------------------------------------------------------------
    coord_msg_match = re.search(
        r"(?:spune(?:-?i)?|zi(?:-?i)?|transmite(?:-?i)?|scrie(?:-?i)?|trimite(?:\s+mesaj)?|anun[tț][aă](?:-?l)?|tell|message)"
        r"\s+(?:c[aă]tre\s+|la\s+)?(?:coordonator(?:ului|ul)?|coordinator)\s*(?:[:,]\s*|\s+)(.+)$",
        raw,
        re.IGNORECASE | re.DOTALL,
    )
    if coord_msg_match:
        msg_body = coord_msg_match.group(1).strip()
        # Strip leading "sa il intrebi" (that's a simple ASK_COORDINATOR)
        norm_body = _strip_accents(msg_body)
        if re.fullmatch(r"(?:sa\s+(?:il\s+)?intrebi|ce\s+urmeaza|daca\s+mai\s+are\s+ceva)[?!.]?", norm_body):
            return {
                "kind": "ASK_COORDINATOR",
                "target": "COORDONATOR",
                "payload": "",
                "title": "Verificare către COORDONATOR",
                "summary": "Voi trimite o solicitare de verificare către tabul COORDONATOR pentru următorul set de misiuni.",
                "confirm_label": "✓ Întreabă Coordonatorul",
            }
        if len(msg_body) >= 4:
            # Also check if user ALSO asked to stop a mission in the same sentence
            stop_target = None
            if re.search(r"\b(?:opreste|lasa\b.*\bin pace|intrerupe|stop)\b", norm):
                stop_target = _pick_target_mission(
                    raw, norm, missions, preferred_states=("DISPATCHED", "RUNNING", "VALIDATING", "APPROVED", "PENDING_APPROVAL")
                )
            if stop_target:
                mid = stop_target["id"]
                return {
                    "kind": "STOP_AND_MESSAGE_COORDINATOR",
                    "target": mid,
                    "payload": msg_body,
                    "title": f"Oprește {mid} + Mesaj către COORDONATOR",
                    "summary": f"1) Solicit oprirea/pauza pentru {mid}.\n2) Trimit către COORDONATOR: „{msg_body[:220]}”",
                    "confirm_label": f"✓ Oprește {mid} & Trimite",
                }
            return {
                "kind": "MESSAGE_COORDINATOR",
                "target": "COORDONATOR",
                "payload": msg_body,
                "title": "Trimite mesaj către COORDONATOR",
                "summary": f"Voi pune în coadă către tabul COORDONATOR mesajul tău:\n„{msg_body[:280]}”",
                "confirm_label": "✓ Trimite la Coordonator",
            }

    # ------------------------------------------------------------------
    # 3. Redirect / Intervene mid-run on an active local mission
    #    e.g. "oprește ce face la M-101 și verifică README.md"
    #         "schimbă direcția la M-101: verifică testele"
    #         "fă altceva acum: verifică README.md"
    # ------------------------------------------------------------------
    redir_match = re.search(
        r"(?:f[aă]\s+altceva(?:\s+acum)?|schimb[aă]\s+(?:direc[tț]ia|planul|sarcina)|[iî]n\s+schimb|intervine|redirec[tț]ioneaz[aă]|[sș]i\s+(?:verific[aă]|f[aă]|analizeaz[aă]|cite[sș]te|ruleaz[aă]|concentreaz[aă]-te))"
        r"(?:\s+(?:la|pe)\s+[A-Za-z0-9_-]+)?\s*(?:[:,]\s*|\s+)(.+)$",
        raw,
        re.IGNORECASE | re.DOTALL,
    )
    if redir_match:
        new_instruction = redir_match.group(1).strip()
        prefix_m = re.search(
            r"\b[sș]i\s+(verific[aă]|f[aă]|analizeaz[aă]|cite[sș]te|ruleaz[aă]|concentreaz[aă]-te)\b",
            raw,
            re.IGNORECASE,
        )
        if prefix_m and not new_instruction.lower().startswith(prefix_m.group(1).lower()):
            new_instruction = f"{prefix_m.group(1)} {new_instruction}"
        local_target = _pick_target_mission(
            raw,
            norm,
            missions,
            preferred_states=("DISPATCHED", "RUNNING", "VALIDATING"),
            local_only=True,
            local_activities=local_acts,
        )
        if local_target and len(new_instruction) >= 4:
            mid = local_target["id"]
            return {
                "kind": "INTERVENE_LOCAL",
                "target": mid,
                "payload": new_instruction,
                "title": f"Redirecționează execuția locală {mid}",
                "summary": (
                    f"Voi injecta intervenția ta la următorul punct sigur al misiunii {mid} ({local_target.get('agent')}):\n"
                    f"„{new_instruction[:260]}”"
                ),
                "confirm_label": f"✓ Aplică pe {mid}",
            }
        # If target is a browser worker (cannot inject mid-turn), offer Stop + notify Coordinator!
        browser_target = _pick_target_mission(
            raw, norm, missions, preferred_states=("DISPATCHED", "RUNNING", "VALIDATING"), local_only=False
        )
        if browser_target and len(new_instruction) >= 4:
            mid = browser_target["id"]
            coord_note = f"Operatorul a oprit {mid} și cere schimbarea direcției: {new_instruction}"
            return {
                "kind": "STOP_AND_MESSAGE_COORDINATOR",
                "target": mid,
                "payload": coord_note,
                "title": f"Oprește {mid} și redirecționează prin Coordonator",
                "summary": (
                    f"{mid} rulează pe agent extern ({browser_target.get('agent')}) și nu poate fi editată din mers.\n"
                    f"1) Opresc {mid}.\n2) Trimit la COORDONATOR: „{coord_note[:220]}”"
                ),
                "confirm_label": f"✓ Oprește {mid} & Notifică",
            }

    # ------------------------------------------------------------------
    # 4. Natural Stop / Leave alone / Cancel
    # ------------------------------------------------------------------
    if re.search(r"\b(?:opreste|intrerupe|lasa\b.*\bin pace|anuleaza|stop|abort)\b", norm):
        target = _pick_target_mission(
            raw, norm, missions, preferred_states=("DISPATCHED", "RUNNING", "VALIDATING", "APPROVED", "PENDING_APPROVAL", "QUEUED")
        )
        if target:
            mid = target["id"]
            st = target.get("state")
            is_queued = st in ("APPROVED", "PENDING_APPROVAL", "QUEUED")
            return {
                "kind": "HOLD_MISSION" if is_queued else "STOP_MISSION",
                "target": mid,
                "payload": "",
                "title": f"{'Pune în pauză' if is_queued else 'Oprește doar'} {mid}",
                "summary": (
                    f"Voi suspenda lansarea misiunii {mid} (stare {st}) fără să opresc restul Autopilotului."
                    if is_queued
                    else f"Voi solicita oprirea individuală doar pentru {mid} ({target.get('agent')}, stare {st}); Autopilotul și ceilalți agenți rămân activi."
                ),
                "confirm_label": f"✓ {'Pauză' if is_queued else 'Oprește'} {mid}",
            }

    # ------------------------------------------------------------------
    # 5. Natural Pause / Resume
    # ------------------------------------------------------------------
    if re.search(r"\b(?:pauza|pune pe pauza|suspenda|tine pe loc|pause)\b", norm):
        target = _pick_target_mission(
            raw, norm, missions, preferred_states=("DISPATCHED", "RUNNING", "VALIDATING", "APPROVED", "PENDING_APPROVAL", "QUEUED")
        )
        if target:
            mid = target["id"]
            return {
                "kind": "PAUSE_MISSION",
                "target": mid,
                "payload": "",
                "title": f"Pauză pe {mid}",
                "summary": f"Voi pune în pauză misiunea {mid} ({target.get('agent')}, stare {target.get('state')}).",
                "confirm_label": f"✓ Pauză {mid}",
            }

    if re.search(r"\b(?:reia|continua|da-i drumul|elibereaza|porneste din nou|resume)\b", norm):
        target = _pick_target_mission(
            raw, norm, missions, preferred_states=("DISPATCHED", "RUNNING", "APPROVED", "PENDING_APPROVAL", "QUEUED")
        )
        if target:
            mid = target["id"]
            return {
                "kind": "RESUME_MISSION",
                "target": mid,
                "payload": "",
                "title": f"Reia {mid}",
                "summary": f"Voi relua / elibera din pauză misiunea {mid}.",
                "confirm_label": f"✓ Reia {mid}",
            }

    # ------------------------------------------------------------------
    # 6. Escalate an issue mission to Coordinator
    # ------------------------------------------------------------------
    if re.search(r"\b(?:escaladeaza|raporteaza|trimite eroarea|notifica blocajul)\b", norm):
        target = _pick_target_mission(raw, norm, missions, preferred_states=("UNCERTAIN", "BLOCKED", "FAILED"))
        if target:
            mid = target["id"]
            return {
                "kind": "ESCALATE_MISSION",
                "target": mid,
                "payload": "",
                "title": f"Escaladează {mid} către COORDONATOR",
                "summary": f"Voi prioritiza raportarea incidentului {mid} ({target.get('state')}) către Coordonator.",
                "confirm_label": f"✓ Escaladează {mid}",
            }

    # ------------------------------------------------------------------
    # 7. Open conserved deferred replies / errors in Operational Center
    # ------------------------------------------------------------------
    if has_deferred_replies and re.search(r"\b(?:raspuns(?:ul)? tardiv|conservat|alerta de sus)\b", norm):
        return {
            "kind": "OPEN_DEFERRED",
            "target": "",
            "payload": "",
            "title": "Inspectează răspunsul tardiv conservat",
            "summary": "Voi deschide Centrul Operațional direct pe inspectorul răspunsului tardiv ca să îl imporți sau să îl cureți.",
            "confirm_label": "✓ Deschide acum",
        }

    return None


# The model can suggest only bounded mission-control operations; no free-text
# payload, new mandate, provider change, permissions or external dispatch.
MODEL_CONTROL_KINDS = frozenset({"STOP_MISSION", "PAUSE_MISSION", "RESUME_MISSION"})
MISSION_CONTROL_KINDS = MODEL_CONTROL_KINDS | {"HOLD_MISSION", "INTERVENE_LOCAL", "STOP_AND_MESSAGE_COORDINATOR", "ESCALATE_MISSION"}

def model_intent_candidate(question: str, evidence: dict) -> bool:
    if not isinstance(question, str) or not question.strip() or len(question) > 2000:
        return False
    norm = _strip_accents(question)
    if _NEGATION_RE.search(norm) or _QUESTION_OPENERS.search(norm) or re.search(r"\b(?:nu|nici|never|not|don't)\b", norm):
        return False
    missions = list(evidence.get("missions") or [])
    found = _find_mentioned_missions(question, missions)
    ids = {x.casefold() for x in re.findall(r"(?<![\w-])M-[A-Za-z0-9_-]+(?![\w-])", question, re.IGNORECASE)}
    return len(found) == 1 and (not ids or ids == {str(found[0]["id"]).casefold()})

def validate_model_intent(response: str, question: str, evidence: dict) -> dict | None:
    import json
    if not isinstance(response, str) or len(response) > 1024:
        return None
    if not model_intent_candidate(question, evidence):
        return None
    try:
        obj = json.loads(response)
    except (ValueError, TypeError):
        return None
    if not isinstance(obj, dict) or set(obj) != {"kind", "target"}:
        return None
    kind, mid = obj["kind"], obj["target"]
    if not isinstance(kind, str) or kind not in MODEL_CONTROL_KINDS or not isinstance(mid, str):
        return None
    missions = list(evidence.get("missions") or [])
    # Require the operator to identify the mission explicitly. Never guess a target.
    mentioned = _find_mentioned_missions(question, missions)
    if len(mentioned) != 1 or mentioned[0].get("id") != mid:
        return None
    m = mentioned[0]
    if m.get("state") not in {"APPROVED", "QUEUED", "PENDING_APPROVAL", "DISPATCHED", "RUNNING", "VALIDATING"} or not m.get("revision"):
        return None
    verb = {"STOP_MISSION": "Solicită oprirea", "PAUSE_MISSION": "Solicită pauza", "RESUME_MISSION": "Solicită reluarea"}[kind]
    return {"kind": kind, "target": mid, "payload": "", "title": f"{verb} {mid}",
            "summary": f"Sugestie model (neexecutată): {verb} exclusiv pentru {mid}. Stare observată: {m['state']}. Verifică dacă aceasta este intenția ta.",
            "confirm_label": "Confirmă solicitarea"}

def summarize_action_outcomes(outcomes):
    results = list(outcomes)
    count = sum(ok is True for _, ok, _ in results)
    status = "PASS" if results and count == len(results) else "PARTIAL_SUCCESS" if count else "FAIL"
    lines = [f"{status} · {count}/{len(results)} solicitări acceptate (nu confirmă efectul final)."]
    lines.extend(f"{name}: {'ACCEPTATĂ' if ok is True else 'NEACCEPTATĂ'} — {message}" for name, ok, message in results)
    return status, "\n".join(lines)


def confirmation_is_current(raw, current_text, original, current, created, now, *, ttl=60):
    """Fail closed when the instruction or its exact observed identity changed."""
    return bool(raw and current_text.strip() == raw and original == current and 0 <= now - created <= ttl)
