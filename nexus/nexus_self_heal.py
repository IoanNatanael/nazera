"""Bounded local infrastructure watchdog. No browser actions or mission dispatch.

A missing heartbeat is evidence of missing observation, not of a stopped agent.
The only repair here is starting the existing local Ollama service when absence
is independently confirmed; never kill, unload, reload, or resend.
"""
from __future__ import annotations

import errno
import csv
import io
import json
import socket
import subprocess
import time
from dataclasses import dataclass

KEY = "self_heal_v1"
INTERVAL = 15
GRACE = 90
WINDOW = 600
MAX_ATTEMPTS = 2
COOLDOWN = 60


def local_service_absent():
    """Positive evidence of local absence; unresolved process names fail closed."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.settimeout(1.0)
            code = sock.connect_ex(("127.0.0.1", 11434))
        if code not in (errno.ECONNREFUSED, 10061):
            return False
        import psutil
        unknown = []
        for proc in psutil.process_iter(["name"]):
            try:
                name = proc.info.get("name")
                if name and "ollama" in name.lower():
                    return False
                if not name:
                    unknown.append(proc.pid)
            except (psutil.AccessDenied, psutil.ZombieProcess):
                unknown.append(proc.pid)
            except psutil.NoSuchProcess:
                continue
        # Windows can expose a protected process PID but omit its name through
        # psutil. tasklist often supplies that name without elevation.
        for pid in unknown:
            result = subprocess.run(
                ["tasklist", "/FO", "CSV", "/NH", "/FI", f"PID eq {pid}"],
                capture_output=True, text=True, timeout=3, check=True,
            )
            rows = list(csv.reader(io.StringIO(result.stdout)))
            matches = [row for row in rows if len(row) >= 2 and row[1] == str(pid)]
            if len(matches) != 1 or not matches[0][0]:
                return False
            if "ollama" in matches[0][0].lower():
                return False
        return True
    except Exception:
        return False


@dataclass(frozen=True)
class Probe:
    reachable: bool
    absent: bool = False


class SelfHeal:
    """Single caller, bounded persistent recovery budget and transition journal."""
    def __init__(self, store, clock=time.time):
        self.store = store
        self.clock = clock
        self.started = clock()
        self.failures = 0
        self.last_probe = None
        self.state = {}
        try:
            raw = json.loads(store.get_setting(KEY, "{}"))
            if isinstance(raw, dict):
                self.state = {k:v for k,v in raw.items()
                              if isinstance(k,str) and isinstance(v,dict)}
        except (ValueError, TypeError):
            pass
        self._published = self._view()

    def _view(self):
        return {k:v.get("status", "UNKNOWN") for k,v in self.state.items()
                if k == "ollama" or k.startswith("tab:")}

    def snapshot(self):
        return dict(self._published)

    def _save(self):
        self.store.set_setting(KEY, json.dumps(self.state, ensure_ascii=False))
        self._published = self._view()

    def _transition(self, key, status, message):
        entry = self.state.setdefault(key, {})
        if entry.get("status") != status:
            entry["status"] = status
            self._save()
            self.store.log(None, "SELF_HEAL_"+status, message)

    def tabs(self, roles, polls, *, active=True):
        if not active or self.clock()-self.started < GRACE:
            return
        now = self.clock()
        for role in sorted(set(roles))[:32]:
            poll = polls.get(role) or {}
            try:
                stamp = float(poll.get("ts") or 0)
                fresh = 0 <= now-stamp < GRACE and stamp > 0
            except (ValueError, TypeError):
                fresh = False
            key = "tab:"+role
            if fresh:
                if self.state.get(key, {}).get("status") == "WARNING":
                    self._transition(key, "RECOVERED", f"{role}: observațiile browserului au revenit. Nu confirm finalizarea unei misiuni.")
            else:
                self._transition(key, "WARNING", f"{role}: lipsesc observațiile recente. Nu reîncarc tabul; generarea poate continua. Verificarea rămâne necesară.")

    def service(self, probe, repair, *, allow_repair, verify_allowed=lambda: True):
        """Probe and, only on positive absence and idle authorization, start once.
        Persist the attempt before executing; verify by an independent probe.
        """
        now = self.clock()
        current = probe()
        self.last_probe = current
        key = "ollama"
        if current.reachable:
            self._recovered("Ollama răspunde din nou la verificarea HTTP locală.")
            return current
        self.failures += 1
        if self.failures < 2:
            return current
        entry = self.state.setdefault(key, {})
        if entry.get("status") not in ("WARNING","FAILED","ATTEMPT","EXHAUSTED"):
            self._transition(key, "WARNING", "Ollama nu răspunde la două verificări. Cauza și execuțiile existente trebuie protejate.")
        if entry.get("status") == "EXHAUSTED":
            return current
        if not current.absent or not allow_repair or not verify_allowed():
            return current
        attempts = entry.get("attempts", [])
        attempts = [v for v in attempts if type(v) in (float,int) and -WINDOW <= now-v < WINDOW] if isinstance(attempts,list) else []
        # An unresolved incident has its own persistent budget, independent of the rolling window.
        count = entry.get("incident_attempts", len(entry.get("attempts", [])) if isinstance(entry.get("attempts"), list) else 0)
        if type(count) is not int or count < 0 or count >= MAX_ATTEMPTS:
            self._transition(key, "EXHAUSTED", "Ollama: buget de pornire epuizat; necesită verificarea operatorului.")
            return current
        if len(attempts) >= MAX_ATTEMPTS:
            return current
        if attempts and now-max(attempts) < COOLDOWN:
            return current
        # A fresh probe and authorization are required even after the initial observation.
        current = probe()
        self.last_probe = current
        if current.reachable:
            self._recovered("Ollama a revenit fără intervenție.")
            return current
        if not current.absent or not verify_allowed():
            return current
        entry["attempts"] = [*attempts, now]
        entry["incident_attempts"] = count + 1
        self._save()
        self._transition(key, "ATTEMPT", "Ollama: serviciul local pare absent; încerc pornirea controlată, fără oprirea proceselor.")
        attempted = None
        try:
            attempted = repair()
        except Exception:
            pass
        current = probe()
        self.last_probe = current
        if current.reachable:
            self._recovered("Ollama răspunde după pornire; efectul a fost verificat prin HTTP.")
        elif attempted is False:
            self._transition(key, "FAILED", "Pornirea a fost amânată: precondițiile nu mai sunt confirmate. Nu opresc procese.")
        else:
            self._transition(key, "FAILED", "Ollama nu răspunde după încercarea de pornire. Nu opresc procese și nu repet imediat.")
        if not current.reachable and count + 1 >= MAX_ATTEMPTS:
            self._transition(key, "EXHAUSTED", "Ollama: două încercări fără revenire confirmată. Nu mai intervin până la o verificare HTTP reușită.")
        return current

    def _recovered(self, message):
        self.failures = 0
        entry = self.state.get("ollama")
        if entry and (entry.get("status") in ("WARNING", "FAILED", "ATTEMPT", "EXHAUSTED") or entry.get("incident_attempts")):
            entry["incident_attempts"] = 0
            # Retain rolling-window timestamps to avoid rapid restart across separate incidents.
            self._transition("ollama", "RECOVERED", message)
            self._save()


def status_text(snapshot):
    """Explain cached evidence, not inferred browser or mission completion."""
    lines = ["Auto-reparare: monitorizare locală. Pornirea Ollama este permisă doar cu Autopilot activ și serviciu confirmat absent." if snapshot.get("autopilot_enabled") else "Autopilot este oprit: numai monitorizare, fără pornire automată prin watchdog."]
    health = next((h for h in snapshot.get("system_health", []) if h.get("component") == "Ollama"), {})
    watch = snapshot.get("self_heal") or {}
    lines.append("Ollama: " + str(health.get("state", "UNKNOWN")) + " · " + str(health.get("detail", "Disponibilitatea nu este încă verificată.")))
    if watch.get("ollama"):
        lines.append("Ultima stare de recuperare: " + str(watch["ollama"]) + ".")
    for role, poll in sorted((snapshot.get("tab_polls") or {}).items()):
        age = poll.get("age_s")
        if age is None:
            msg = "fără observație recentă"
        elif age >= GRACE:
            msg = f"ultima observație acum {int(age)} s; starea curentă necunoscută"
        else:
            msg = f"observație acum {int(age)} s"
        stage = str(poll.get("stage") or "")
        signals = poll.get("screen_signals") or {}
        if stage == "GENERATION_ACTIVE" or signals.get("generating") or signals.get("reasoning"):
            msg += "; ultima observație indica generare/raționament"
        lines.append(f"{role}: {msg}.")
    lines.append("Lipsa heartbeatului nu confirmă blocarea sau finalizarea. Verifică manual tabul afectat înainte de reîncărcare; nu se retrimit misiuni.")
    return "\n".join(lines)
