"""Thread-safe Backend Adapter bridging NEXUS engine and PySide6 UI."""

from __future__ import annotations

from dataclasses import asdict
from functools import partial
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import tempfile
import threading
import time
import webbrowser
import zipfile
from typing import Any

from PySide6.QtCore import QObject, QTimer, Signal
from aml.operation_actions import is_held, review_requested, operator_hold, apply_local_action, _version, operator_escalate

import nexus_local_agent
from nexus_chat_continuity import build_resume_context, is_resume_request, operation_stats, progress_label
import nexus_ollama
from nexus_self_heal import SelfHeal, Probe, INTERVAL, GRACE, local_service_absent
from nexus_chat_quality import build_chat_messages, terminal_chat_message
from nexus_cognitive import exact_arithmetic, profile_request
from nexus_batch_files import BatchControlledFiles, capture_candidate, reviewed_plan, MAX_FILES
from nexus_memory import handle_memory_command, command_kind, without_memory_commands
from nexus_task_planning import planning_command, handle_planning, last_task_was_planning
from nexus_aml_bridge import CheckpointRecord, NexusAMLController
from nexus_conversations import Desk, ROLES, valid_url
from nexus_governance import map_operational_state, preflight_local_execution
from nexus_observability import DiagnosticFilters, ObservabilityEngine
from nexus_orchestrator import (
    AutopilotController,
    LocalBridgeServer,
    OrchestratorStore,
    reconcile_deferred_reply,
    VALID_SANDBOXES,
    find_codex,
    find_nemotron_launcher,
    generate_continuity_snapshot,
    DEFAULT_NEMOTRON_MODEL,
    nemotron_authorization_error,
    nemotron_gateway_ready,
    persist_nemotron_event,
    operational_delivery_prompt,
    run_codex_mission, manual_codex_allowed,
)
from nexus_redaction import redact_obj as _redact_obj, redact_secrets
from nexus_ui.quota_display import quota_rows
from nexus_ui.agent_presentation import visible_missions, nemotron_display

BROWSER_MODES = (
    "Brave + Chrome (DOT-WORKER în Chrome)",
    "Brave izolat (RAM redus)",
    "Chrome izolat (RAM redus)",
    "Browser normal",
)
SPLIT_BROWSER_MODE = BROWSER_MODES[0]
CHROME_SPLIT_ROLES = frozenset({"DOT-WORKER"})
BRAVE_TAB_ORDER = (
    "WORKER_GPT_I",
    "WORKER_GPT_II",
    "SECURITY",
    "ARHITECT_I",
    "ARHITECT_II",
    "DESIGNER",
    "KNOWLEDGE",
    "COORDONATOR",
)
BROWSER_TAB_READY_TIMEOUT_SECONDS = 75.0


def find_browser_exe(kind: str) -> str | None:
    if kind == "brave":
        cands = [
            shutil.which("brave"),
            shutil.which("brave-browser"),
            os.path.expandvars(r"%ProgramFiles%\BraveSoftware\Brave-Browser\Application\brave.exe"),
            os.path.expandvars(r"%LocalAppData%\BraveSoftware\Brave-Browser\Application\brave.exe"),
        ]
    else:
        cands = [
            shutil.which("chrome"),
            shutil.which("google-chrome"),
            os.path.expandvars(r"%ProgramFiles%\Google\Chrome\Application\chrome.exe"),
            os.path.expandvars(r"%LocalAppData%\Google\Chrome\Application\chrome.exe"),
        ]
    for c in cands:
        if c and os.path.isfile(c):
            return c
    return None


def is_isolated_browser_running(kind: str, prof_dir: Path) -> bool:
    """Return True if an isolated browser process is already running for prof_dir."""
    if os.name != "nt":
        return False
    proc_name = "brave.exe" if kind == "brave" else "chrome.exe"
    prof_str = str(prof_dir.resolve()).replace("'", "''")
    ps_script = (
        f"$target = '{prof_str}'; "
        f"$procs = Get-CimInstance Win32_Process -Filter \"Name='{proc_name}'\" "
        f"| Where-Object {{ $_.CommandLine -and $_.CommandLine.IndexOf($target, [System.StringComparison]::OrdinalIgnoreCase) -ge 0 }}; "
        f"Write-Output (@($procs).Count)"
    )
    try:
        res = subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps_script],
            capture_output=True,
            text=True,
            timeout=6,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        count = int((res.stdout or "0").strip().splitlines()[-1]) if (res.stdout or "").strip() else 0
        return count > 0
    except Exception:
        return False


def close_isolated_browser(kind: str, prof_dir: Path) -> int:
    """Close only browser processes running with the given isolated profile directory."""
    if os.name != "nt":
        return 0
    proc_name = "brave.exe" if kind == "brave" else "chrome.exe"
    prof_str = str(prof_dir.resolve()).replace("'", "''")
    ps_script = (
        f"$target = '{prof_str}'; "
        f"$procs = Get-CimInstance Win32_Process -Filter \"Name='{proc_name}'\" "
        f"| Where-Object {{ $_.CommandLine -and $_.CommandLine.IndexOf($target, [System.StringComparison]::OrdinalIgnoreCase) -ge 0 }}; "
        f"$count = @($procs).Count; "
        f"foreach ($p in $procs) {{ Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue }}; "
        f"Write-Output $count"
    )
    try:
        res = subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps_script],
            capture_output=True,
            text=True,
            timeout=8,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        killed = int((res.stdout or "0").strip().splitlines()[-1]) if (res.stdout or "").strip() else 0
        if killed > 0:
            time.sleep(0.7)
        default_dir = prof_dir / "Default"
        if default_dir.is_dir():
            for name in ("Sessions", "Sessions_Encrypted", "Current Session", "Current Tabs", "Last Session", "Last Tabs"):
                target = default_dir / name
                try:
                    if target.is_dir():
                        shutil.rmtree(target, ignore_errors=True)
                    elif target.is_file():
                        target.unlink(missing_ok=True)
                except Exception:
                    pass
        return killed
    except Exception:
        return 0


class BackendAdapter(QObject):
    """QObject adapter emitting thread-safe Qt signals for NEXUS operations."""

    missions_changed = Signal()
    log_emitted = Signal(str, str, float)  # msg, level, timestamp
    console_event = Signal(str, str, float, str)  # msg, level, timestamp, source
    autopilot_changed = Signal(bool, str)  # enabled, state_label
    models_updated = Signal(list)          # list of detailed model dicts
    local_agent_step = Signal(str, str)    # mid, step_msg
    local_agent_trace = Signal(str, str, str)  # mid, role, content
    local_agent_done = Signal(str, dict)   # mid, result_dict
    execution_state_changed = Signal()     # emitted whenever active runs / stop states change
    aml_state_changed = Signal()           # emitted whenever AML checkpoints/handoffs/settings change
    status_message = Signal(str)
    brain_intent_ready = Signal(dict)
    brain_advice_ready = Signal(dict)
    diagnostic_frame_ready = Signal(dict)
    agent_rows_ready = Signal(list)

    def __init__(
        self,
        handoff_root: Path,
        data_root: Path,
        aml_root: Path | None = None,
        port: int = 8765,
        start_bridge: bool = True,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self.base_dir = Path(__file__).resolve().parent.parent
        self.desk = Desk(handoff_root)
        try:
            self.store = OrchestratorStore(data_root)
            try:
                self.controlled_files = BatchControlledFiles(Path(data_root).resolve() / ".nice-file-journal")
                resolved_aml_root = Path(aml_root).resolve() if aml_root else (Path(data_root).resolve().parent / "aml-data")
                self.aml = NexusAMLController(aml_root=resolved_aml_root, store=self.store)
            except Exception:
                self.store.close()
                raise
        except Exception:
            self.desk.close()
            raise
        self.port = port
        self.bridge: LocalBridgeServer | None = None

        self._lock = threading.Lock()
        self._closed = False
        self._nemotron_status_cache_at = 0.0
        self._nemotron_status_cache: dict[str, Any] | None = None
        self._workers: set[threading.Thread] = set()
        self._active_runs: dict[str, dict[str, Any]] = {}
        self._autopilot_stop_state = "IDLE"  # IDLE | RUNNING | STOP_REQUESTED | STOP_CONFIRMED
        self._last_context_level = "L0_NATIVE"
        self._brain_busy = False
        self._diagnostic_frame_busy = False
        self._agent_rows_busy = False
        self._supervising = False
        self._latest_diagnostic_frame = None
        self._brain_auto_last_check = 0.0
        self._brain_auto_last_at = 0.0
        self._brain_auto_last_key = ()
        self._self_heal = SelfHeal(self.store)
        self._self_heal_busy = False
        self._self_heal_last = time.monotonic()
        self._ollama_health = None

        if self.store.get_setting("codex_mode", None) is None:
            self.store.set_setting("codex_mode", "primary")
        for key, value in (("primary_provider", "codex"), ("secondary_provider", "ollama"),
                           ("codex_chat_model", "gpt-6-sol"),
                           ("local_fallback_night_off", "1")):
            if self.store.get_setting(key, None) is None:
                self.store.set_setting(key, value)
        if self.store.get_setting("codex_sandbox", None) is None:
            self.store.set_setting("codex_sandbox", "full-pc")

        # One-time AML-004 default migration (preserves custom settings if user already switched later)
        if self.store.get_setting("aml_004_migrated", None) is None:
            self.store.set_setting("aml_enabled", "1")
            self.store.set_setting("aml_profile", "generic")
            self.store.set_setting("aml_alt_model", nexus_ollama.ALTERNATIVE_MODEL)
            self.store.set_setting("aml_specialist_model", nexus_ollama.SPECIALIST_MODEL)
            cur_om = self.store.get_setting("ollama_model", None)
            if cur_om in (None, "", "qwen3.5:4b"):
                self.store.set_setting("ollama_model", nexus_ollama.ORCHESTRATOR_MODEL)
            self.store.set_setting("aml_004_migrated", "1")

        # Reconcile any in-flight missions left behind by a prior crash/restart
        try:
            rec = self.store.recover_after_restart()
            if rec.get("uncertain"):
                self._emit_console_event(
                    f"Recuperare după restart: {len(rec['uncertain'])} misiuni marcate pentru verificare ({', '.join(rec['uncertain'])}).",
                    "warn",
                    "Incidente",
                )
        except Exception:
            pass

        self.autopilot = AutopilotController(
            self.store,
            on_status=self._on_engine_log,
            on_change=self._on_engine_change,
            aml_controller=self.aml,
            background=False,
        )

        self.dialogue = None
        if start_bridge:
            self.bridge = LocalBridgeServer(
                self.store,
                desk=self.desk,
                port=port,
                on_change=self._on_engine_change,
                get_model=self.orchestrator_model,
                autopilot=self.autopilot,
            )
            from aml.coordination import CoordinatorDialogue
            self.dialogue = self.bridge.dialogue = CoordinatorDialogue(self)
            self.bridge.start()

        self.observability = ObservabilityEngine(self)
        self._saved_incident_ids: set[str] = set()
        self._incident_snapshot_busy = False

        self._ornith_busy = False
        self._ornith_health = None
        self._ornith_timer = QTimer(self)
        self._ornith_timer.setInterval(30000)
        self._ornith_timer.timeout.connect(self._keep_orchestrator_ready)
        if start_bridge and os.environ.get("QT_QPA_PLATFORM") != "offscreen":
            self._ornith_timer.start()
            self._keep_orchestrator_ready()

        # Background autopilot step timer (non-blocking; runs step_once in worker thread)
        self._ap_busy = False
        self._ap_timer = QTimer(self)
        self._ap_timer.setInterval(2200)
        self._ap_timer.timeout.connect(self._tick_autopilot)
        self.autopilot.independent_limits = start_bridge and port != 0
        self._ap_timer.start()

    def close(self) -> None:
        with self._lock:
            if self._closed:
                return
            self._closed = True
            workers = list(self._workers)
        self._ornith_timer.stop()
        self._ap_timer.stop()
        self.stop_all_local()
        self.autopilot.stop()
        if self.bridge is not None:
            self.bridge.stop()
        for worker in workers:
            worker.join()
        self.store.close()
        self.desk.close()

    def _start_worker_locked(self, target) -> None:
        """Register the worker before starting it while the backend lock is held."""
        def run() -> None:
            try:
                target()
            finally:
                with self._lock:
                    self._workers.discard(threading.current_thread())

        worker = threading.Thread(target=run, daemon=True)
        self._workers.add(worker)
        try:
            worker.start()
        except RuntimeError:
            self._workers.discard(worker)
            raise

    # ------------------------------------------------------------------
    # Engine callbacks (called from background threads -> emit Qt signals)
    # ------------------------------------------------------------------
    def _emit_console_event(self, msg: str, level: str, source: str, at: float | None = None) -> None:
        timestamp = at or time.time()
        text = str(msg)
        severity = str(level)
        self.log_emitted.emit(text, severity, timestamp)
        self.console_event.emit(text, severity, timestamp, source)

    def _on_engine_log(self, msg: str, level: str = "info") -> None:
        self._emit_console_event(msg, level, "Orchestrator")

    def _on_engine_change(self) -> None:
        self.missions_changed.emit()
        self.aml_state_changed.emit()

    def _tick_self_heal(self) -> None:
        """Independent low-cost observation; no reload, no dispatch, no process termination."""
        if self.bridge is None or os.environ.get("QT_QPA_PLATFORM") == "offscreen":
            return
        now = time.monotonic()
        with self._lock:
            if self._closed or self._self_heal_busy or now-self._self_heal_last < INTERVAL:
                return
            self._self_heal_busy = True
            self._self_heal_last = now
            def work():
                try:
                    with self.bridge._trace_lock:
                        polls = dict(self.bridge.tab_polls)
                    roles = [r for r,u in self.desk.mapping().items() if u and not r.startswith("CODEX")]
                    self._self_heal.tabs(roles, polls, active=self.autopilot.enabled)
                    def allowed():
                        with self._lock:
                            return (not self._closed and self.autopilot.enabled
                                    and not self._ap_busy and not self._brain_busy
                                    and not self._active_runs
                                    and time.time()-self._self_heal.started >= GRACE
                                    and self.store.get_setting("self_heal_start_ollama","1") == "1"
                                    and self.ollama_auto_start_allowed())
                    def probe():
                        # GET only, no inference, no locking of healthy local chat.
                        reachable = nexus_ollama.is_ollama_running()
                        return Probe(reachable, not reachable and local_service_absent())
                    def repair():
                        if not nexus_ollama.LOCAL_INFERENCE_LOCK.acquire(blocking=False):
                            return False
                        try:
                            if not allowed() or not local_service_absent():
                                return False
                            # Do not stop or unload anything. Recheck inside the existing
                            # service startup helper before any launch.
                            ok, started = nexus_ollama.ensure_ollama_running()
                            return bool(ok or started)
                        finally:
                            nexus_ollama.LOCAL_INFERENCE_LOCK.release()
                    previous = self._ollama_health
                    result = self._self_heal.service(
                        probe, repair, allow_repair=allowed(), verify_allowed=allowed)
                    self._ollama_health = (result.reachable, time.time())
                    if self.dialogue:
                        self.dialogue.failure('autodiagnostic')
                    if result.reachable and (previous is None or not previous[0]) and not self._closed:
                        self.refresh_models_async()
                except Exception as exc:
                    if self.dialogue:
                        self.dialogue.failure('autodiagnostic', exc)
                    self._emit_console_event("Self-Heal: "+redact_secrets(str(exc))[:180], "warn", "Incidente")
                finally:
                    with self._lock:
                        self._self_heal_busy = False
            try:
                self._start_worker_locked(work)
            except RuntimeError:
                self._self_heal_busy = False

    def _tick_autopilot(self) -> None:
        with self._lock:
            if self._closed:
                return
            if self.autopilot.independent_limits and self.autopilot.limits_due():
                self._start_worker_locked(self.autopilot._check_limits)
        self._tick_self_heal()
        # SQLite supervision and Brain reads can block on long transactions.
        # Keep the independent supervision path while an executor is busy.
        with self._lock:
            if self._closed or not self.autopilot.enabled or self._supervising:
                return
            self._supervising = True
            try:
                self._start_worker_locked(self._supervise_and_step)
            except RuntimeError:
                self._supervising = False
                raise

    def dialogue_executors(self):
        eligible = set()
        try:
            codex_path = find_codex()
        except (OSError, ValueError):
            codex_path = None
        if time.time() >= self.autopilot.codex_blocked_until and codex_path:
            eligible.add('CODEX_2')
        # Retired independent executors are not offered to Project Control.
        # Ornith remains the internal last-resort route, not a blanket grant
        # of authority to a delegated OLLAMA_LOCAL mission.
        return eligible

    def _tick_dialogue(self):
        desk = self.dialogue
        if desk is None:
            return
        plan = desk.plan()
        if plan is None:
            return

        def work():
            try:
                desk.run(plan)
            except Exception as exc:
                desk.next_check = time.time() + 120
                self._emit_console_event('Consultare oprită. ' + type(exc).__name__, 'warn', 'Incidente')
            finally:
                desk.busy = False

        with self._lock:
            if self._closed or desk.busy or not self.autopilot.enabled:
                return
            desk.busy = True
            try:
                self._start_worker_locked(work)
            except RuntimeError:
                desk.busy = False
                raise

    def _supervise_and_step(self):
        try:
            if self._closed or not self.autopilot.enabled:
                return
            try:
                self.autopilot.supervise_pending_report(time.time())
                self.autopilot.supervise_browser_workers()
                self.autopilot.recover_saved_engineering()
                self.autopilot.queue_priority_review()
                if not (self.dialogue and self.dialogue.busy):
                    self._tick_brain_auto()
                if self.dialogue:
                    self.dialogue.failure("supervizare")
            except Exception as exc:
                if self.dialogue:
                    self.dialogue.failure("supervizare", exc)
                self._emit_console_event(f"Brain supervisor: {redact_secrets(str(exc))[:200]}", "err", "AML")
            try:
                self._tick_dialogue()
            except Exception as exc:
                self._emit_console_event('Consultare indisponibilă. ' + type(exc).__name__, 'warn', 'Incidente')
            # Recovery and incident consultation must remain independent of
            # a long-running local executor. Normal report and direct-question
            # paths retain priority over the shared Coordinator slot.
            try:
                from nexus_continuity_supervisor import recover_current_historical, queue_operational_continuity
                ap = self.autopilot
                if not (self.dialogue and self.dialogue.busy):
                    now = time.monotonic()
                    if now>=getattr(ap,'_rc3_history_next',0):
                        ap._rc3_history_next = now + 60
                        recover_current_historical(ap, self.desk)
                    if ap._step_cancel is not None:
                        queue_operational_continuity(ap)
            except Exception as exc:
                self._emit_console_event('Continuitate RC3: ' + type(exc).__name__, 'warn', 'Incidente')
            self._schedule_step()
        finally:
            with self._lock:
                self._supervising = False

    def _schedule_step(self):
        def run_step() -> None:
            try:
                self.autopilot.step_once()
                if self.dialogue:
                    self.dialogue.failure('orchestrator')
            except Exception as exc:
                if self.dialogue:
                    self.dialogue.failure('orchestrator', exc)
                self._emit_console_event(f"Autopilot error: {redact_secrets(str(exc))[:250]}", "err", "Incidente")
            finally:
                self._ap_busy = False
                if not self.autopilot.enabled and self._autopilot_stop_state == "STOP_REQUESTED":
                    self._autopilot_stop_state = "STOP_CONFIRMED"
                    self.autopilot_changed.emit(False, "Oprire confirmată")
                    self.execution_state_changed.emit()

        with self._lock:
            if self._closed or not self.autopilot.enabled or self._ap_busy or self._brain_busy:
                return
            self._ap_busy = True
            self._start_worker_locked(run_step)

    # ------------------------------------------------------------------
    # Settings helpers
    # ------------------------------------------------------------------
    def workspace(self) -> str:
        return str(self.store.get_setting("codex_workspace", str(self.base_dir)) or self.base_dir)

    def sandbox(self) -> str:
        val = str(self.store.get_setting("codex_sandbox", "full-pc") or "full-pc")
        return val if val in VALID_SANDBOXES else "full-pc"

    def codex_mode(self) -> str:
        val = str(self.store.get_setting("codex_mode", "secondary") or "secondary")
        return val if val in ("secondary", "disabled", "primary") else "secondary"

    def nemotron_runtime_status(self, *, refresh: bool = False) -> dict[str, Any]:
        if (
            not refresh
            and self._nemotron_status_cache is not None
            and time.monotonic() - self._nemotron_status_cache_at < 5.0
        ):
            return dict(self._nemotron_status_cache)
        configured = False
        reason = ""
        try:
            find_nemotron_launcher()
            configured = bool(find_codex())
            if not configured:
                reason = "Codex CLI nu este disponibil în PATH."
        except (OSError, RuntimeError, ValueError) as exc:
            reason = redact_secrets(str(exc))
        authorization_error = nemotron_authorization_error(self.store)
        gateway_ready = configured and nemotron_gateway_ready()
        if not configured:
            state = "OFFLINE"
        elif authorization_error:
            state = "BLOCKED"
            reason = authorization_error
        elif gateway_ready:
            state = "READY"
        else:
            state = "WAITING"
            reason = "Gatewayul local nu răspunde; launcherul configurat îl poate porni la execuție."
        result = {
            "configured": configured,
            "connected": gateway_ready,
            "available": configured and not authorization_error,
            "state": state,
            "reason": reason,
            "model": str(self.store.get_setting("nemotron_model", DEFAULT_NEMOTRON_MODEL)),
            "authorization_error": authorization_error,
        }
        self._nemotron_status_cache = result
        self._nemotron_status_cache_at = time.monotonic()
        return dict(result)

    def invalidate_nemotron_runtime_status(self) -> None:
        self._nemotron_status_cache_at = 0.0

    def orchestrator_model(self) -> str:
        return nexus_ollama.ORCHESTRATOR_MODEL

    def chat_model(self) -> str:
        if self._closed:
            return nexus_ollama.DEFAULT_MODEL
        return str(self.store.get_setting("chat_model", self.orchestrator_model()) or self.orchestrator_model())

    def active_chat_label(self) -> str:
        if self.store.get_setting('chat_provider_override', '') == 'codex' and self.codex_mode() != 'disabled':
            return f"Codex · {self.store.get_setting('codex_chat_model', 'gpt-6-sol')} · Low"
        return f"Ollama · {self.chat_model()}"

    def chat_reasoning(self) -> str:
        if self._closed:
            return "medium"
        val = str(self.store.get_setting("chat_reasoning", "medium") or "medium").lower()
        return val if val in ("off", "low", "medium", "high") else "medium"

    def primary_provider(self) -> str:
        value = self.store.get_setting('primary_provider', 'codex')
        return value if value in ('codex', 'ollama') else 'codex'

    def ollama_auto_start_allowed(self) -> bool:
        return (self.store.get_setting('self_heal_start_ollama', '1') == '1'
                and not (self._ornith_health and self._ornith_health[0]))

    def local_fallback_allowed(self) -> bool:
        return self.store.local_fallback_allowed()

    def local_inference_allowed(self) -> bool:
        return not self._closed

    def _codex_infer(self, messages, *, cancel_event=None, aml=False, output_schema=None):
        if time.time() < float(self.store.get_setting('cloud_retry_after', '0') or 0):
            return {'ok': False, 'response': '', 'error': 'Codex în pauză după indisponibilitate.'}
        # An empty workspace keeps diagnostic inference separate from project files.
        with tempfile.TemporaryDirectory(prefix='nexus-cloud-infer-') as workspace:
            payload = json.dumps(messages, ensure_ascii=False)
            prompt = ('Răspunde numai la mesajele JSON de mai jos. Nu folosi instrumente și nu citi fișiere. '
                      + ('Returnează numai obiectul JSON cerut, fără Markdown.\n' if aml else '\n') + payload)
            try:
                result = run_codex_mission(prompt, policy_store=self.store, workspace=workspace, sandbox='read-only',
                                           model=self.store.get_setting('codex_chat_model', 'gpt-6-sol'),
                                           reasoning='low', output_schema=output_schema,
                                           cancel_event=cancel_event, timeout=120)
            except Exception as exc:
                result = {'ok': False, 'response': '', 'error': str(exc)}
            if not result.get('ok') and not result.get('cancelled'):
                self.store.set_setting('cloud_retry_after', str(time.time() + 300))
            elif result.get('ok'):
                self.store.set_setting('cloud_retry_after', '0')
            return result

    def browser_mode(self) -> str:
        return str(self.store.get_setting("browser_mode", BROWSER_MODES[0]) or BROWSER_MODES[0])

    # ------------------------------------------------------------------
    # AML v1.0 Status, Checkpoints, Handoffs & New Mandates
    # ------------------------------------------------------------------
    def aml_enabled(self) -> bool:
        if self._closed:
            return True
        return str(self.store.get_setting("aml_enabled", "1") or "1") == "1"

    def aml_alternative_model(self) -> str:
        if self._closed:
            return nexus_ollama.ALTERNATIVE_MODEL
        return str(self.store.get_setting("aml_alt_model", nexus_ollama.ALTERNATIVE_MODEL) or nexus_ollama.ALTERNATIVE_MODEL)

    def aml_specialist_model(self) -> str:
        if self._closed:
            return nexus_ollama.SPECIALIST_MODEL
        return str(self.store.get_setting("aml_specialist_model", nexus_ollama.SPECIALIST_MODEL) or nexus_ollama.SPECIALIST_MODEL)

    def aml_status_summary(self) -> dict[str, Any]:
        return {
            "enabled": self.aml_enabled(),
            "profile": "generic",
            "default_model": self.orchestrator_model(),
            "alternative_model": self.aml_alternative_model(),
            "specialist_model": self.aml_specialist_model(),
            "last_context_level": self._last_context_level,
            "checkpoint_count": self.aml.aml_store.count_checkpoints(),
            "pending_handoffs_count": len(self.aml.aml_store.list_pending_handoffs()),
            "aml_root": str(self.aml.aml_store.aml_root),
        }

    def get_mission_aml_info(self, mid: str) -> dict[str, Any]:
        return {
            "checkpoint": self.aml.aml_store.get_latest_checkpoint(mid),
            "verification": self.aml.aml_store.get_latest_verification(mid),
            "pending_handoff": self.aml.aml_store.get_pending_handoff(mid),
        }

    def approve_mission_handoff(self, mid: str) -> bool:
        prop = self.aml.aml_store.get_pending_handoff(mid)
        if not prop:
            self.status_message.emit(f"Nu există niciun transfer propus pentru {mid}.")
            return False
        chk = self.aml.aml_store.get_latest_checkpoint(mid)
        if not chk:
            self.status_message.emit(f"Lipsește checkpointul pentru {mid}.")
            return False
        decided = self.aml.aml_store.decide_handoff_proposal(
            prop.proposal_id, approve=True, decided_by="operator:ui"
        )
        self.store.log(mid, "AML_HANDOFF_APPROVED", f"{decided.from_model} -> {decided.to_model} ({decided.proposal_id})")
        self.aml_state_changed.emit()
        self.missions_changed.emit()
        self.run_mission_local(mid, resume_checkpoint=chk, override_model=decided.to_model)
        return True

    def create_operator_mandate(
        self,
        *,
        mission_id: str | None = None,
        title: str = "",
        agent: str = "OLLAMA_LOCAL",
        scope: str = "LOCAL_AND_GIT",
        prompt: str = "",
        auto_approve: bool = False,
        model: str = "default",
    ) -> str:
        import uuid as _uuid
        clean_prompt = str(prompt or "").strip()
        if not clean_prompt:
            raise ValueError("Promptul mandatului nu poate fi gol.")
        mid = str(mission_id or "").strip() or f"M-OP-{_uuid.uuid4().hex[:6].upper()}"
        added = self.store.add_missions(
            [
                {
                    "id": mid,
                    "agent": agent,
                    "scope": scope,
                    "model": model,
                    "prompt": clean_prompt,
                    "reason": "Mandat introdus de operator în UI",
                }
            ],
            source="operator:ui",
            auto_approve=auto_approve,
        )
        if not added["added"]:
            raise ValueError(f"Mandatul {mid} nu a fost adăugat (duplicat sau invalid).")
        if title.strip():
            self.store.set_mission_meta(mid, title=title.strip())
        self.missions_changed.emit()
        self.aml_state_changed.emit()
        self.status_message.emit(f"Mandat creat: {mid} ({agent})")
        return mid

    # ------------------------------------------------------------------
    # Autopilot & Topbar Actions
    # ------------------------------------------------------------------
    def toggle_autopilot(self) -> None:
        if self._closed:
            return
        if self.autopilot.enabled:
            self.stop_autopilot()
            return
        # Enabling supervision must not authorize held, imported or ambiguous work.
        if self.autopilot.report_load_error:
            self.status_message.emit(self.autopilot.report_load_error)
            return
        waiting = self.store.list_missions('PENDING_APPROVAL', include_local_chat=False)
        if waiting:
            self._emit_console_event(f'{len(waiting)} misiuni necesită aprobare în Centru Operațional.', 'warn', 'Aprobări')
        if os.environ.get("QT_QPA_PLATFORM") == "offscreen" or getattr(self, "_skip_auto_browser", False):
            self.autopilot.set_enabled(True)
            self._autopilot_stop_state = "RUNNING"
            self.autopilot_changed.emit(True, "Autopilot activ")
            self.execution_state_changed.emit()
            self.missions_changed.emit()
            return
        if getattr(self, "_starting_autopilot", False):
            return
        self._starting_autopilot = True
        self.autopilot_changed.emit(False, "Se pornește…")
        self.status_message.emit("Verific starea chaturilor în browser...")
        self._emit_console_event("Autopilot: verific starea chaturilor în browser...", "info", "Browser")
        with self._lock:
            if not self._closed:
                self._start_worker_locked(self._start_autopilot_with_browser_check)

    def _keep_orchestrator_ready(self) -> None:
        def work():
            try:
                from nexus_llama import ensure_q4_server
                ready = ensure_q4_server()
                self._ornith_health = (ready, time.time())
                if not ready and not self._closed:
                    if self.ollama_auto_start_allowed():
                        nexus_ollama.ensure_ollama_running()
                    self._emit_console_event("Ornith Q4-128 indisponibil. Rezervă locală: Ollama.",
                                             "warn", "Orchestrator")
            except Exception as exc:
                self._ornith_health = (False, time.time())
                if not self._closed:
                    self._emit_console_event("Ornith Q4-128 · " + type(exc).__name__, "warn", "Orchestrator")
            finally:
                with self._lock:
                    self._ornith_busy = False
        with self._lock:
            if self._closed or self._ornith_busy:
                return
            self._ornith_busy = True
            self._start_worker_locked(work)

    def _start_autopilot_with_browser_check(self) -> None:
        try:
            ok_ol, started_ol = (nexus_ollama.ensure_ollama_running()
                                 if self.ollama_auto_start_allowed() else (False, False))
            if started_ol and ok_ol and not self._closed:
                self._emit_console_event("Autopilot: serviciul local Ollama a fost pornit automat.", "info", "Executanți")
                self.refresh_models_async()
            mapping = self.desk.mapping()
            expected_roles = [r for r, u in mapping.items() if not r.startswith("CODEX") and u]
            if expected_roles:
                now = time.time()
                online: set[str] = set()
                if self.bridge is not None:
                    with self.bridge._trace_lock:
                        online = {
                            r for r in expected_roles
                            if r in self.bridge.tab_polls and (now - float(self.bridge.tab_polls[r].get("ts") or 0)) < 15.0
                        }
                if len(online) < len(expected_roles):
                    missing = [r for r in expected_roles if r not in online]
                    self._emit_console_event(
                        f"Chaturi neconfirmate încă ({len(online)}/{len(expected_roles)} ON; lipsă: {', '.join(missing)}) — conectez fără a închide sesiunile...",
                        "info",
                        "Browser",
                    )
                    self.ensure_browser_connected_gently()
                    if self.bridge is None:
                        self._emit_console_event(
                            "Puntea browser nu este disponibilă; nu pot confirma taburile înainte de pornire.",
                            "warn",
                            "Browser",
                        )
                    else:
                        self.status_message.emit(
                            f"Aștept taburile ChatGPT ({len(online)}/{len(expected_roles)}); "
                            f"maximum {int(BROWSER_TAB_READY_TIMEOUT_SECONDS)}s."
                        )
                    deadline = time.monotonic() + (
                        BROWSER_TAB_READY_TIMEOUT_SECONDS if self.bridge is not None else 0.0
                    )
                    last_online = frozenset(online)
                    while time.monotonic() < deadline and not self._closed:
                        time.sleep(1.0)
                        now2 = time.time()
                        if self.bridge is not None:
                            with self.bridge._trace_lock:
                                online = {
                                    r for r in expected_roles
                                    if r in self.bridge.tab_polls and (now2 - float(self.bridge.tab_polls[r].get("ts") or 0)) < 20.0
                                }
                        if len(online) >= len(expected_roles):
                            break
                        current_online = frozenset(online)
                        if current_online != last_online:
                            self.status_message.emit(
                                f"Taburi ChatGPT conectate: {len(online)}/{len(expected_roles)}."
                            )
                            last_online = current_online
                    if self._closed:
                        return
                    if len(online) >= len(expected_roles):
                        self._emit_console_event(
                            f"Verificare chaturi completă: {len(online)}/{len(expected_roles)} ON — pornesc execuția.",
                            "info",
                            "Browser",
                        )
                    else:
                        missing = [r for r in expected_roles if r not in online]
                        timeout = int(BROWSER_TAB_READY_TIMEOUT_SECONDS) if self.bridge is not None else 0
                        reason = (
                            f"Așteptarea taburilor a expirat după {timeout}s"
                            if timeout
                            else "Puntea browser nu a putut confirma taburile"
                        )
                        self._emit_console_event(
                            f"{reason}: {len(online)}/{len(expected_roles)} ON; lipsă: {', '.join(missing)} — "
                            "pornește cu rolurile disponibile.",
                            "warn",
                            "Browser",
                        )
                else:
                    self._emit_console_event(
                        f"Toate chaturile ({len(online)}/{len(expected_roles)}) sunt ON — trec la treabă.",
                        "info",
                        "Browser",
                    )
            with self._lock:
                if self._closed:
                    return
                self.autopilot.set_enabled(True)
            self._autopilot_stop_state = "RUNNING"
            self.autopilot_changed.emit(True, "Autopilot activ")
            self.execution_state_changed.emit()
            self.missions_changed.emit()
        finally:
            self._starting_autopilot = False

    def stop_autopilot(self) -> None:
        if not self.autopilot.enabled:
            return
        self._autopilot_stop_state = "STOP_REQUESTED"
        self.autopilot.set_enabled(False)
        if not self._ap_busy:
            self._autopilot_stop_state = "STOP_CONFIRMED"
            self.autopilot_changed.emit(False, "Oprire confirmată")
        else:
            self.autopilot_changed.emit(False, "Se oprește…")
        self.execution_state_changed.emit()

    def ask_coordinator(self) -> bool:
        if not self.autopilot.enabled:
            self.status_message.emit("Pornește mai întâi Autopilotul pentru a întreba Coordonatorul.")
            return False
        from nexus_continuity_supervisor import queue_operational_continuity
        queued=queue_operational_continuity(self.autopilot,operator_requested=True)
        self.missions_changed.emit()
        self.status_message.emit("Solicitare pusă în coadă către COORDONATOR; livrarea nu este confirmată." if queued else "Solicitarea nu a fost pusă în coadă.")
        return bool(queued)

    def send_operator_message_to_coordinator(self, text: str) -> tuple[bool, str]:
        ok, msg = self.autopilot.queue_operator_coordinator_message(text)
        if ok:
            self.missions_changed.emit()
        self.status_message.emit(msg)
        return ok, msg

    def switch_primary_executor(self, preset_key: str) -> tuple[bool, str]:
        from nexus_ui.ops_helpers import apply_executor_preset

        if preset_key not in {"codex", "ollama", "ollama_only"}:
            return False, "Executant necunoscut; setările nu au fost modificate."
        pp, cm = apply_executor_preset(preset_key)
        self.store.set_setting("primary_provider", pp)
        self.store.set_setting("codex_mode", cm)
        self.store.log(None, "OPERATOR_EXECUTOR_SWITCH", f"Executant principal schimbat -> {pp} (codex_mode={cm})")
        if hasattr(self, "aml_state_changed"):
            self.aml_state_changed.emit()
        self.missions_changed.emit()
        lbl = "Codex CLI (principal)" if pp == "codex" else ("Doar Ollama Local" if cm == "disabled" else "Ollama Local (principal)")
        msg = f"Executant principal schimbat pe: {lbl}."
        self.status_message.emit(msg)
        return True, msg

    def deferred_replies_for_review(self) -> list[dict[str, Any]]:
        """Show only conserved replies without an accepted receipt."""
        from nexus_ui.ops_helpers import deferred_reply_provenance
        mapped = self.desk.mapping().get('COORDONATOR') or ''
        with self.store._lock:
            rows = self.store.db.execute(
                "SELECT key, value FROM settings WHERE key LIKE 'deferred_reply:%' ORDER BY key"
            ).fetchall()
            result = []
            for row in rows:
                parts = row['key'].removeprefix('deferred_reply:').rsplit(':', 1)
                if len(parts) != 2:
                    continue
                report_id, digest = parts
                if self.store.get_setting('report_reply:' + report_id) or self.store.get_setting('coordinator_report_archive:' + report_id):
                    continue
                raw = self.store.get_setting('deferred_report:' + report_id)
                if not raw:
                    continue
                try:
                    report = json.loads(raw)
                except (TypeError, ValueError):
                    continue
                if not isinstance(report, dict) or report.get('id') != report_id or not isinstance(report.get('mission_ids'), list) or not report['mission_ids']:
                    continue
                provenance = deferred_reply_provenance(
                    row['value'], digest,
                    self.store.get_setting('delivery_origin:' + report_id),
                    self.store.get_setting('deferred_reply_origin:' + report_id + ':' + digest), mapped)
                result.append({'report_id': report_id, 'response_hash': digest,
                               'response': row['value'], 'mission_ids': report['mission_ids'],
                               **provenance})
            return result

    def reconcile_deferred_reply(self, report_id: str, response_hash: str, conversation_url: str) -> dict[str, Any]:
        result = reconcile_deferred_reply(self.store, self.desk, report_id, response_hash,
                                          conversation_url, operator_verified=True)
        if self.autopilot.pending_report and self.autopilot.pending_report.get("id") == report_id:
            self.autopilot.ack_report(report_id)
        self.missions_changed.emit()
        return result

    def _prepared_report_eligibility_locked(self, report_id, report, coordinator_url):
        """Caller holds the existing controller and store locks."""
        from nexus_ui.report_diagnostic import first_delivery_candidate
        if not isinstance(report, dict) or report.get('id') != report_id:
            return False
        prior = any(self.store.get_setting(prefix + report_id) is not None
                    for prefix in ('delivery_intent:', 'delivery_origin:', 'delivery_observed:', 'report_reply:'))
        prior = prior or self.store.get_setting('last_acknowledged_report', '') == report_id
        # A dismissed reply is still evidence. Do not treat clearing an alert as proof of non-delivery.
        reply_prefixes = ('deferred_reply:' + report_id + ':', 'dismissed_deferred_reply:' + report_id + ':')
        prior = prior or any(self.store.db.execute(
            "SELECT 1 FROM settings WHERE substr(key,1,?)=? LIMIT 1", (len(prefix), prefix)
        ).fetchone() is not None for prefix in reply_prefixes)
        missions = {}
        for mid in report.get('mission_ids') or []:
            m = self.store.get(mid)
            if m:
                missions[mid] = dict(m, report_held=self.store.report_held(m))
        return first_delivery_candidate(report, missions, prior_evidence=prior,
            pending=bool(self.autopilot.pending_report or self.store.get_setting('pending_report_json', '')),
            coordinator_url=coordinator_url)

    def queue_prepared_coordinator_report(self, report_id, expected_fingerprint, expected_url, *, operator_verified=False):
        """Request a first delivery of the original report, not a replay.
        The existing Bridge permit and receipt protocol remain authoritative.
        """
        from nexus_ui.report_diagnostic import prepared_delivery_fingerprint
        if not operator_verified:
            raise ValueError('Verificarea explicită a conversației este necesară.')
        with self.autopilot._lock, self.store._lock:
            if not self.autopilot.enabled:
                raise ValueError('Autopilot este oprit.')
            url = str(self.desk.mapping().get('COORDONATOR') or '')
            if not url or url != expected_url:
                raise ValueError('Conversația Coordonatorului s-a schimbat.')
            raw = self.store.get_setting('deferred_report:' + report_id)
            report = json.loads(raw) if raw else None
            if not report or prepared_delivery_fingerprint(report) != expected_fingerprint:
                raise ValueError('Raportul s-a schimbat; inspectează-l din nou.')
            if not self._prepared_report_eligibility_locked(report_id, report, url):
                raise ValueError('Există dovezi de livrare, o altă operațiune în curs sau rezultate schimbate. Nu retransmit.')
            # Keep the original ID, full report, holds and result versions. Never
            # erase a send intent, reset a permit, or synthesize an acknowledgement.
            report = dict(report, ts=time.time())
            self.store.set_setting('pending_report_json', json.dumps(report, ensure_ascii=False))
            self.autopilot.pending_report = report
            self.autopilot.pending_report_ts = report['ts']
            self.autopilot._report_observation = None
            self.store.log(None, 'REPORT_FIRST_DELIVERY_REQUESTED', report_id + ': prima livrare autorizată explicit de operator; neconfirmată.')
        self.autopilot._set_status('Raport pregătit pentru prima livrare autorizată: ' + report_id)
        self.autopilot.on_change()
        self.missions_changed.emit()
        return self.coordinator_report_status(report_id)

    def coordinator_report_status(self, report_id: str) -> dict[str, Any]:
        """Return persisted delivery evidence for a prepared or deferred coordinator report."""
        report_id = str(report_id or "").strip()
        if not report_id:
            return {"ok": False, "status": "NOT_FOUND", "report_id": ""}

        with self.autopilot._lock, self.store._lock:
            pending = self.autopilot.pending_report
            pending = dict(pending) if pending and pending.get("id") == report_id else None
            raw_deferred = self.store.get_setting("deferred_report:" + report_id)
            raw_pending = self.store.get_setting("pending_report_json", "")
            try:
                deferred = json.loads(raw_deferred) if raw_deferred else None
                persisted_pending = json.loads(raw_pending) if raw_pending else None
            except (TypeError, ValueError) as exc:
                return {
                    "ok": False, "status": "INVALID_REPORT",
                    "report_id": report_id, "error": f"Datele raportului conservat sunt invalide: {exc}",
                }
            if pending is None and isinstance(persisted_pending, dict) and persisted_pending.get("id") == report_id:
                pending = persisted_pending
            report = pending or deferred
            if report is None:
                try:
                    summary = json.loads(self.store.get_setting('confirmed_report:' + report_id, '{}'))
                except (TypeError, ValueError):
                    summary = {}
                if (isinstance(summary, dict) and summary.get('id') == report_id and summary.get('digest')
                        and summary['digest'] == self.store.get_setting('report_reply:' + report_id)):
                    report = summary
            if not isinstance(report, dict) or report.get("id") != report_id:
                return {"ok": False, "status": "NOT_FOUND", "report_id": report_id}

            intent = bool(self.store.get_setting("delivery_intent:" + report_id))
            observed_raw = self.store.get_setting("delivery_observed:" + report_id, "")
            try:
                observed = json.loads(observed_raw) if observed_raw else {}
            except (TypeError, ValueError):
                observed = {}
            reply_receipt = self.store.get_setting("report_reply:" + report_id, "")
            response_confirmed = bool(reply_receipt)

            deferred_reply_saved = self.store.saved_reply_exists(report_id) and not response_confirmed
            dismissed = self.store.saved_reply_exists(report_id, dismissed=True)
            if not isinstance(observed, dict):
                observed = {}
            recovery_queued = bool(pending and pending.get("recovery_only"))

            deferred_reason = ""
            if isinstance(deferred, dict):
                deferred_reason = str(deferred.get("deferred_reason") or "")
            if not deferred_reason:
                event = self.store.db.execute(
                    "SELECT detail FROM events WHERE event='REPORT_DEFERRED' AND detail LIKE ? "
                    "ORDER BY seq DESC LIMIT 1",
                    (report_id + ":%",),
                ).fetchone()
                if event:
                    deferred_reason = str(event["detail"]).partition(": ")[2]

            mission_ids = report.get("mission_ids") or []
            result_versions = report.get("result_versions") or {}
            if not isinstance(mission_ids, list) or not all(isinstance(m, str) for m in mission_ids) or not isinstance(result_versions, dict):
                return {"ok":False, "status":"INVALID_REPORT", "report_id":report_id}
            versions_current = bool(mission_ids)
            # Capture the state of every member of the original report group.
            # This is local display evidence only, not a new receipt or permission.
            mission_evidence = {}
            for mid in mission_ids:
                mission = self.store.get(mid)
                held = bool(mission and self.store.report_held(mission))
                mission_evidence[mid] = {
                    "state": mission.get("state") if mission else "MISSING",
                    "version_matches": bool(mission and mid in result_versions
                                            and mission.get("updated") is not None
                                            and mission["updated"] == result_versions[mid]),
                    "held": held,
                }
                if (not mission or mission.get("state") != "RESULT_READY"
                        or mission.get("updated") != result_versions.get(mid) or not held):
                    versions_current = False

            coordinator_url = str(self.desk.mapping().get("COORDONATOR") or "")
            delivery_origin = str(self.store.get_setting("delivery_origin:" + report_id, "") or "")
            normalize_url = lambda value: str(value or "").split("?")[0].split("#")[0].rstrip("/")
            origin_matches = bool(
                coordinator_url and delivery_origin
                and normalize_url(coordinator_url) == normalize_url(delivery_origin)
            )
            other_pending = bool(
                self.autopilot.pending_report
                and self.autopilot.pending_report.get("id") != report_id
            )
            can_recover = bool(
                deferred
                and intent
                and not response_confirmed
                and not deferred_reply_saved and not dismissed
                and versions_current and self.store.held_report_current(report)
                and origin_matches
                and not other_pending
                and not recovery_queued
            )

            if response_confirmed:
                phase = "RESPONSE_CONFIRMED"
                next_action = "Răspuns verificat pentru această tură. Confirmarea nu implică acceptarea tehnică a rezultatului."
            elif recovery_queued:
                phase = "RECOVERY_QUEUED"
                next_action = "Verificarea aceluiași ID este în coadă; urmărește confirmarea în Diagnostic Live."
            elif pending and not intent and not observed and not deferred_reply_saved:
                phase = "DELIVERY_QUEUED"
                next_action = "Raportul original este deja în coadă; așteaptă dovada livrării."
            elif deferred_reply_saved:
                phase = "REPLY_SAVED_FOR_REVIEW"
                next_action = "Răspunsul există în Răspunsuri amânate; revizuiește-l, nu retrimite raportul."
            elif dismissed:
                phase = "REVIEW_CLOSED"
                next_action = "Un răspuns anterior a fost închis. Este necesară verificarea operatorului."
            elif deferred and not versions_current:
                phase = "STALE_RESULT"
                next_action = "Versiune schimbată, lipsă sau nereținută. Nu atribui acest raport rezultatului curent."
            elif intent and not origin_matches:
                phase = "ORIGIN_MISMATCH"
                next_action = "Conversația nu corespunde originii înregistrate. Verifică asocierea cu operatorul."
            elif observed:
                phase = "MESSAGE_OBSERVED"
                next_action = "Mesajul raportului a fost observat în chat. Verifică răspunsul acolo înainte de orice altă acțiune."
            elif intent:
                phase = "TRANSMISSION_INITIATED"
                next_action = (
                    "Poți cere recovery-only pentru livrarea existentă; se observă același ID fără apăsarea Send."
                    if can_recover else
                    "Verifică conversația Coordonatorului și validitatea rezultatului; recuperarea automată nu este disponibilă."
                )
            else:
                phase = "REPORT_PREPARED"
                next_action = "Raportul este pregătit, dar nu există intenție de transmitere înregistrată."

            from nexus_ui.report_diagnostic import SCAN_ADVICE, prepared_delivery_fingerprint
            scan_code = ""
            bridge = getattr(self, 'bridge', None)
            if (can_recover or recovery_queued) and self.autopilot.enabled and bridge is not None:
                scan_code = bridge.report_scan_status(coordinator_url, report_id)
                next_action = SCAN_ADVICE.get(scan_code, next_action)
            can_first_send = self._prepared_report_eligibility_locked(report_id, deferred, coordinator_url)
            return {
                "ok": True,
                "report_id": report_id,
                "mission_ids": mission_ids,
                "can_first_send": can_first_send,
                "report_fingerprint": prepared_delivery_fingerprint(deferred) if can_first_send else "",
                "coordinator_url": coordinator_url,
                "result_versions": result_versions,
                "mission_evidence": mission_evidence,
                "phase": phase,
                "prepared": True,
                "transmission_initiated": intent,
                "message_observed": bool(observed),
                "message_observed_at": observed.get("at"),
                "response_confirmed": response_confirmed,
                "deferred": isinstance(deferred, dict),
                "deferred_reason": deferred_reason,
                "deferred_reply_saved": deferred_reply_saved,
                "recovery_queued": recovery_queued,
                "can_recover": can_recover,
                "scan_code": scan_code,
                "next_action": next_action,
                "report_text": redact_secrets(str(report.get("text") or "")),
            }

    def recover_deferred_coordinator_report(self, report_id: str) -> dict[str, Any]:
        """Explicitly resume observation of an uncertain delivery using its existing ID only."""
        report_id = str(report_id or "").strip()
        if not report_id:
            raise ValueError("Identificatorul raportului lipsește.")

        with self.autopilot._lock, self.store._lock:
            if self.store.get_setting("report_reply:" + report_id) or (
                self.store.get_setting("last_acknowledged_report", "") == report_id
            ):
                raise ValueError("Raportul are deja un răspuns confirmat; nu se reia livrarea.")
            if not self.autopilot.pending_report and self.store.get_setting("pending_report_json", ""):
                raise ValueError("Registrul conține un raport în curs. Verifică starea înainte de recuperare.")
            if self.autopilot.pending_report:
                if self.autopilot.pending_report.get("id") == report_id:
                    return {
                        "ok": True, "report_id": report_id, "phase": "ALREADY_PENDING",
                        "recovery_queued": bool(self.autopilot.pending_report.get("recovery_only")),
                        "can_recover": False,
                        "next_action": "Raportul este deja în coada de verificare; nu este necesară o a doua solicitare.",
                    }
                raise ValueError("Există deja un alt raport în curs de livrare.")

            raw = self.store.get_setting("deferred_report:" + report_id)
            if not raw:
                raise ValueError("Raportul conservat nu a fost găsit.")
            report = json.loads(raw)
            if not isinstance(report, dict) or report.get("id") != report_id:
                raise ValueError("Identitatea raportului conservat nu corespunde.")
            if not self.store.get_setting("delivery_intent:" + report_id):
                raise ValueError("Nu există o intenție anterioară de transmitere; recuperarea fără retrimitere nu este sigură.")
            deferred_reply = self.store.saved_reply_exists(report_id)
            if self.store.saved_reply_exists(report_id, dismissed=True):
                raise ValueError("Există un răspuns închis anterior. Verifică istoricul înainte de orice acțiune.")
            if deferred_reply:
                raise ValueError("Există un răspuns amânat; revizuiește răspunsul în loc să reiei livrarea.")

            coordinator_url = str(self.desk.mapping().get("COORDONATOR") or "")
            delivery_origin = str(self.store.get_setting("delivery_origin:" + report_id, "") or "")
            normalize_url = lambda value: str(value or "").split("?")[0].split("#")[0].rstrip("/")
            if not coordinator_url or normalize_url(coordinator_url) != normalize_url(delivery_origin):
                raise ValueError("Conversația de origine a livrării nu corespunde Coordonatorului înregistrat.")

            mission_ids = list(report.get("mission_ids") or [])
            versions = report.get("result_versions") or {}
            if not mission_ids:
                raise ValueError("Raportul conservat nu conține misiuni.")
            for mid in mission_ids:
                mission = self.store.get(mid)
                if (
                    not mission
                    or mission.get("state") != "RESULT_READY"
                    or mission.get("updated") != versions.get(mid)
                    or not self.store.report_held(mission)
                ):
                    raise ValueError(f"Rezultatul {mid} s-a schimbat sau nu mai este reținut; raportul nu se reia.")

            if not self.store.held_report_current(report):
                raise ValueError("Grup incomplet sau versiuni neconfirmate.")
            report["ts"] = time.time()
            report["recovery_only"] = True
            self.store.set_setting("pending_report_json", json.dumps(report, ensure_ascii=False))
            self.autopilot.pending_report = report
            self.autopilot.pending_report_ts = report["ts"]
            self.autopilot._report_observation = None
            self.store.log(None, "REPORT_RECOVERY_REQUESTED", f"{report_id}: verificare explicită, fără retransmitere.")

        self.autopilot._set_status(f"Verificare recovery-only solicitată pentru raportul {report_id}.")
        self.autopilot.on_change()
        self.missions_changed.emit()
        return self.coordinator_report_status(report_id)

    def reset_codex_block(self) -> None:
        self.autopilot.reset_codex_block()
        self.status_message.emit("Blocaj Codex resetat.")

    def dynamic_team_agents(self) -> dict[str, dict[str, Any]]:
        registry = self.store.dynamic_agents()
        if registry:
            mapping = self.desk.mapping()
            for role, entry in registry.items():
                if entry.get("type") == "ChatGPT Browser":
                    entry["url"] = mapping.get(role, "")
        return registry

    def save_dynamic_team_agent(
        self, role: str, config: dict[str, Any], *, expected_url: str | None = None,
    ) -> dict[str, Any]:
        role = str(role or "").strip().upper()
        if not re.fullmatch(r"[A-Z0-9][A-Z0-9_-]{0,63}", role):
            raise ValueError("Identificator invalid.")
        if role in ("COORDINATOR", "OLLAMA_LOCAL") or role.startswith("CODEX"):
            raise ValueError("Identificatorul este rezervat.")
        registry = self.dynamic_team_agents()
        if role in registry:
            existing = dict(registry[role])
        else:
            existing = {"created": time.time()}
        entry = dict(existing)
        entry.update(config)
        entry["role"] = role
        entry["name"] = str(entry.get("name") or role).strip()[:120]
        entry["description"] = str(entry.get("description") or "").strip()[:500]
        entry["type"] = str(entry.get("type") or "ChatGPT Browser")
        entry["model"] = str(entry.get("model") or "default").strip()[:100]
        entry["reasoning"] = str(entry.get("reasoning") or "default").strip()[:40]
        entry["permissions"] = str(entry.get("permissions") or "standard").strip()[:200]
        entry["available"] = bool(entry.get("available", True))
        entry["enabled"] = bool(entry.get("enabled", True))
        entry["archived"] = bool(entry.get("archived", False))
        entry["updated"] = time.time()
        url = str(entry.get("url") or "").strip()
        if entry["type"] == "ChatGPT Browser":
            # Validate the edit against the original link before saving any
            # metadata. An unchanged field must never restore a retired chat.
            if url and url != expected_url:
                self.desk.register(role, valid_url(url), expected_url=expected_url)
        with self.store._lock:
            registry = self.dynamic_team_agents()
            if entry["type"] == "ChatGPT Browser":
                entry["url"] = self.desk.mapping().get(role, "")
            registry[role] = entry
            self.store.save_dynamic_agents(registry)
        self.missions_changed.emit()
        return entry

    def archive_dynamic_team_agent(self, role: str) -> None:
        registry = self.store.dynamic_agents()
        entry = registry.get(role)
        if not entry:
            raise ValueError("Agentul nu există.")
        active_states = ("PENDING_APPROVAL", "QUEUED", "APPROVED", "DISPATCHED", "RUNNING", "VALIDATING", "WAITING")
        for state in active_states:
            if any(m.get("agent") == role for m in self.store.list_missions(state, include_local_chat=False)):
                raise ValueError("Agentul are misiuni active și nu poate fi arhivat.")
        entry["archived"] = True
        entry["enabled"] = False
        entry["available"] = False
        entry["updated"] = time.time()
        registry[role] = entry
        self.store.save_dynamic_agents(registry)
        self.missions_changed.emit()

    def delete_dynamic_team_agent(self, role: str) -> None:
        registry = self.store.dynamic_agents()
        if role not in registry:
            raise ValueError("Agentul nu există.")
        active_states = ("PENDING_APPROVAL", "QUEUED", "APPROVED", "DISPATCHED", "RUNNING", "VALIDATING", "WAITING")
        for state in active_states:
            if any(m.get("agent") == role for m in self.store.list_missions(state, include_local_chat=False)):
                raise ValueError("Agentul are misiuni active și nu poate fi șters.")
        registry.pop(role, None)
        self.store.save_dynamic_agents(registry)
        with self.desk._agents_lock, self.desk.db:
            self.desk.db.execute("BEGIN IMMEDIATE")
            self.desk.db.execute("DELETE FROM agents WHERE role=?", (role,))
        self.missions_changed.emit()

    def set_dynamic_team_agent_available(self, role: str, enabled: bool, available: bool | None = None) -> dict[str, Any]:
        registry = self.store.dynamic_agents()
        entry = registry.get(role)
        if not entry:
            raise ValueError("Agentul nu există.")
        entry["enabled"] = bool(enabled)
        if available is not None:
            entry["available"] = bool(available)
        entry["updated"] = time.time()
        registry[role] = entry
        self.store.save_dynamic_agents(registry)
        self.missions_changed.emit()
        return entry

    def coordinator_team_protocol(self) -> str:
        lines = ["Ești COORDONATORUL echipei NEXUS. Tu planifici, împarți sarcinile și verifici rezultatele.", "Echipa disponibilă:"]
        for role, description in ROLES.items():
            if role != "COORDINATOR":
                lines.append(f"- {role}: {description}")
        for role, agent in self.store.dynamic_agents().items():
            if agent.get("archived") or not agent.get("enabled") or not agent.get("available"):
                continue
            agent_type = str(agent.get("type") or "ChatGPT Browser")
            scope = "LOCAL_AND_GIT" if agent_type in ("Codex CLI", "Ollama") else "REVIEW"
            lines.append(f"- {role} ({scope}): {agent.get('name') or role} — {agent.get('description') or 'Responsabilitate configurată de operator'}")
        lines.append("Agenții noi nu primesc permisiuni extinse. Folosește doar misiuni autorizate explicit și scope-ul indicat.")
        lines.append('Livrările operaționale NAZERA se publică exclusiv în repository-ul GitHub autorizat, cu branch, commit și căi verificabile. Nu utiliza atașamente din chat, Google Drive sau Canvas drept livrare finală. Dacă publicarea sau accesul destinatarului nu poate fi confirmat, declară BLOCKED_ARTIFACT_DELIVERY. Nu acorda permisiuni suplimentare, nu face merge neautorizat. Patch-urile ZIP pentru dezvoltarea NEXUS, în afara fluxului operațional NAZERA, rămân permise cu aprobarea operatorului.')
        lines.append("Când trimiți sarcini, răspunde cu JSON valid: {\"missions\":[{\"id\":\"ID-unic\",\"agent\":\"ROL\",\"scope\":\"SCOP\",\"prompt\":\"prompt integral\"}]}.")
        return "\n".join(lines)

    def generate_continuity_snapshot(self, role: str | None = None) -> tuple[str, str]:
        p, txt = generate_continuity_snapshot(self.store, desk=self.desk, role=role)
        return str(p), txt

    def diagnostic_snapshot(self, *, include_live_preview=False, missions=None) -> dict[str, Any]:
        """Return live orchestrator state, browser tab poll ages, and bridge trace for diagnostics."""
        if getattr(self, "_closed", False):
            return {"autopilot_enabled": False, "last_decision": "Închis", "active_missions": [], "tab_polls": {}, "system_health": [], "unified_events": [], "trace": []}
        now = time.time()
        ap = self.autopilot
        with ap._lock:
            rep = dict(ap.pending_report) if ap.pending_report else None
            rep_ts = float(getattr(ap, "pending_report_ts", 0.0) or 0.0)
            last_dec = str(getattr(ap, "last_decision", ap.status_text) or "")
            ap_enabled = bool(ap.enabled)
            roadmap_done = bool(ap.roadmap_completed)
            nudge_cnt = int(ap.empty_nudge_count)
        pending_info = None
        if rep:
            pending_info = {
                "id": rep.get("id", ""),
                "mission_ids": list(rep.get("mission_ids") or []),
                "age_s": round(max(0.0, now - rep_ts), 1) if rep_ts else 0.0,
            }

        from aml.operation_actions import mission_retired
        raw_missions = self.store.list_missions(include_local_chat=False) if missions is None else missions
        missions = [
            m for m in raw_missions
            if not (
                m.get("state") in ("RESULT_READY", "UNCERTAIN", "BLOCKED", "FAILED")
                and mission_retired(self.store, m.get("id", ""))
            )
        ]
        by_state = {}
        for mission in missions:
            by_state.setdefault(mission.get("state"), []).append(mission)
        from aml.operation_actions import mission_retired
        active_missions: list[dict[str, Any]] = []
        for st in ("PENDING_APPROVAL", "QUEUED", "APPROVED", "DISPATCHED", "RUNNING", "VALIDATING", "WAITING", "RESULT_READY", "UNCERTAIN", "BLOCKED", "FAILED"):
            for m in by_state.get(st, ()):
                if st in ("RESULT_READY", "UNCERTAIN", "BLOCKED", "FAILED") and mission_retired(self.store, m.get("id", "")):
                    continue
                upd = float(m.get("updated") or m.get("created") or now)
                p_raw = " ".join(str(m.get("summary") or m.get("title") or m.get("prompt") or "").split())
                r_raw = " ".join(str(m.get("response") or "").split())
                active_missions.append({
                    "id": m.get("id", ""),
                    "agent": m.get("agent", ""),
                    "requested_agent": m.get("requested_agent") or m.get("agent", ""),
                    "actual_executor": m.get("actual_executor") or m.get("agent", ""),
                    "state": st,
                    "op_state": map_operational_state(st),
                    "attempts": int(m.get("attempts") or 0),
                    "attempt_id": m.get("attempt_id", ""),
                    "model": m.get("model") or "",
                    "reasoning": m.get("reasoning") or "",
                    "scope": m.get("scope") or "",
                    "reallocation_reason": m.get("reallocation_reason") or "",
                    "dispatched_at": m.get("dispatched_at"),
                    "duration_s": round(max(0.0, now - float(m.get("dispatched_at") or now)), 1)
                        if m.get("dispatched_at") and st in ("DISPATCHED", "RUNNING", "VALIDATING") else m.get("elapsed_s"),
                    "age_s": round(max(0.0, now - upd), 1),
                    "prompt_preview": redact_secrets(p_raw)[:220],
                    "response_preview": redact_secrets(r_raw)[:260],
                    "error": m.get("error") or "",
                    "revision": _version(m),
                    "operator_hold": is_held(self.store, m),
                    "review_requested": review_requested(self.store, m),
                    "report_held": st == "RESULT_READY" and self.store.report_held(m),
                })

        team = self.desk.mapping()
        polls_copy: dict[str, Any] = {}
        cap_telem: dict[str, Any] = {}
        bridge_trace: list[dict[str, Any]] = []
        live_previews = {}
        preview_on = include_live_preview and ap_enabled and self.store.get_setting("brain_live_preview", "0") == "1"
        if self.bridge is not None:
            with self.bridge._trace_lock:
                polls_copy = dict(self.bridge.tab_polls)
                cap_telem = dict(getattr(self.bridge, "capture_telemetry", {}))
                if preview_on:
                    live_previews = dict(self.bridge.live_previews)
            bridge_trace = self.bridge.get_trace(limit=100)
        tab_polls: dict[str, dict[str, Any]] = {}
        for role, url in team.items():
            if role.startswith("CODEX") or not url:
                continue
            p = polls_copy.get(role)
            if p:
                tab_polls[role] = {
                    "connected": True,
                    "age_s": round(max(0.0, now - float(p.get("ts") or now)), 1),
                    "action": p.get("action", "idle"),
                    "stage": p.get("stage", ""),
                    "screen_signals": dict(p.get("screen_signals") or {}),
                    "screen_mission_id": p.get("screen_mission_id", ""),
                    "screen_attempt_id": p.get("screen_attempt_id", ""),
                    "mission_id": p.get("mission_id", ""),
                }
            else:
                tab_polls[role] = {"connected": False, "age_s": None, "action": "fără poll", "stage": "", "mission_id": ""}

        # Unified persistent + live events
        sql_events = self.store.list_events(limit=200)
        unified: list[dict[str, Any]] = []
        for ev in sql_events:
            kind = str(ev.get("event") or ev.get("kind") or "EVENT")
            detail = str(ev.get("detail") or "")
            mid = str(ev.get("mission") or ev.get("mission_id") or "")
            sev = "err" if any(k in kind.upper() for k in ("ERR", "FAIL", "REJECT")) else ("warn" if any(k in kind.upper() for k in ("BLOCK", "UNCERTAIN", "TIMEOUT", "QUOTA", "REQUEUE")) else "info")
            unified.append({
                "ts": float(ev.get("at") or 0.0),
                "source": "STORE",
                "kind": kind,
                "severity": sev,
                "mission_id": mid,
                "agent": "",
                "detail": detail,
            })
        for tr in bridge_trace:
            src = str(tr.get("source") or "BRIDGE")
            det = str(tr.get("detail") or "")
            sev = "err" if "ERR" in src.upper() else ("warn" if any(k in src.upper() for k in ("UNCERTAIN", "REQUEUE", "BLOCK")) else "info")
            unified.append({
                "ts": float(tr.get("ts") or 0.0),
                "source": "BRIDGE",
                "kind": src,
                "severity": sev,
                "mission_id": "",
                "agent": "",
                "detail": det,
            })
        unified.sort(key=lambda x: x["ts"], reverse=True)

        from nexus_orchestrator import nemotron_execution_telemetry
        nemotron_recent = []
        for item in missions:
            if (item.get('actual_executor') or item.get('agent')) == 'NEMOTRON':
                nemotron_recent.append({
                    'id': item['id'], 'state': item.get('state'),
                    **nemotron_execution_telemetry(self.store, item),
                })
                if len(nemotron_recent) >= 5:
                    break

        recent_completed: list[dict[str, Any]] = []
        for st_done in ("REPORTED", "CANCELLED"):
            for cm in by_state.get(st_done, ())[:6]:
                p_raw = " ".join(str(cm.get("summary") or cm.get("title") or cm.get("prompt") or "").split())
                r_raw = " ".join(str(cm.get("response") or "").split())
                recent_completed.append({
                    "id": cm.get("id", ""),
                    "agent": cm.get("agent", ""),
                    "actual_executor": cm.get("actual_executor") or cm.get("agent", ""),
                    "state": st_done,
                    "updated": float(cm.get("updated") or cm.get("created") or 0.0),
                    "elapsed_s": cm.get("elapsed_s"),
                    "prompt_preview": redact_secrets(p_raw)[:180],
                    "response_preview": redact_secrets(r_raw)[:220],
                    "error": redact_secrets(str(cm.get("error") or ""))[:220],
                })
        recent_completed.sort(key=lambda x: x["updated"], reverse=True)
        recent_completed = recent_completed[:6]

        local_live_activity: dict[str, dict[str, Any]] = {}
        for m in active_missions:
            if m.get("actual_executor") in ("OLLAMA_LOCAL", "NEMOTRON"):
                act = self.local_mission_activity(str(m.get("id") or ""), limit=30)
                if act.get("ok"):
                    local_live_activity[act["mission_id"]] = act
                if len(local_live_activity) >= 2:
                    break

        coord_receipt: dict[str, Any] = {}
        try:
            raw_rc = json.loads(self.store.get_setting("coordinator_last_receipt", "{}") or "{}")
            if isinstance(raw_rc, dict):
                coord_receipt = raw_rc
        except (ValueError, TypeError):
            coord_receipt = {}

        return {
            "autopilot_enabled": ap_enabled,
            "last_decision": last_dec,
            "coordinator_last_receipt": coord_receipt,
            "roadmap_completed": roadmap_done,
            "empty_nudge_count": nudge_cnt,
            "pending_report": pending_info,
            "active_missions": active_missions,
            "recent_completed": recent_completed,
            "local_live_activity": local_live_activity,
            "nemotron_recent": nemotron_recent,
            "tab_polls": tab_polls,
            "capture_telemetry": cap_telem,
            "live_previews": {m['id']:redact_secrets(live_previews[m['id']]['text']) for m in active_missions
                if m['state']=='DISPATCHED' and m['id'] in live_previews and live_previews[m['id']]['attempt_id']==m['attempt_id']
                and now-live_previews[m['id']]['at']<20},
            "system_health": self.system_health_snapshot(missions=missions),
            "self_heal": self._self_heal.snapshot(),
            "unified_events": unified[:250],
            "trace": bridge_trace[:80],
        }

    def local_mission_activity(self, mission_id: str, limit: int = 120) -> dict[str, Any]:
        """Return redacted, persisted local-executor trace and control state for one mission."""
        mission = self.store.get(mission_id)
        if not mission:
            return {"ok": False, "status": "NOT_FOUND", "messages": []}
        actual = mission.get("actual_executor") or mission.get("agent")
        if actual not in ("OLLAMA_LOCAL", "NEMOTRON"):
            return {"ok": False, "status": "NOT_LOCAL_EXECUTOR", "messages": []}

        bounded_limit = max(1, min(int(limit), 200))
        messages = []
        for item in self.store.get_chat(mission_id, limit=bounded_limit):
            role = str(item.get("role") or "")
            if role in ("coord", "telemetry_secret"):
                continue
            content = str(item.get("content") or "")
            if role == "diagnostic":
                try:
                    diagnostic = json.loads(content)
                except (TypeError, ValueError):
                    diagnostic = {"detail": content[:2000]}
                if isinstance(diagnostic, dict):
                    diagnostic.pop("response_base64", None)
                    content = json.dumps(diagnostic, ensure_ascii=False, default=str)
                else:
                    content = json.dumps({"detail": str(diagnostic)[:2000]}, ensure_ascii=False)
            messages.append({
                "seq": int(item.get("seq") or 0),
                "at": float(item.get("at") or 0.0),
                "role": role,
                "content": redact_secrets(content)[:8000],
            })

        control = self.autopilot.local_mission_control_snapshot(mission_id)
        checkpoint = self.aml.aml_store.get_latest_checkpoint(mission_id) if actual == "OLLAMA_LOCAL" else None
        checkpoint_summary = None
        if checkpoint is not None:
            checkpoint_summary = {
                "checkpoint_id": checkpoint.checkpoint_id,
                "step_index": checkpoint.step_index,
                "terminal_state": checkpoint.terminal_state,
                "progress_summary": redact_secrets(checkpoint.progress_summary or ""),
                "evidence_count": len(checkpoint.evidence_records or []),
                "completed_steps": list(checkpoint.completed_steps or [])[-20:],
            }
        now = time.time()
        dispatched_at = float(mission.get("dispatched_at") or mission.get("updated") or now)
        elapsed = mission.get("elapsed_s")
        if elapsed is None and mission.get("state") in ("DISPATCHED", "RUNNING", "VALIDATING"):
            elapsed = max(0.0, now - dispatched_at)
        return {
            "ok": True,
            "mission_id": mission_id,
            "requested_agent": mission.get("requested_agent") or mission.get("agent"),
            "assigned_agent": mission.get("agent"),
            "actual_executor": actual,
            "provider": "NVIDIA" if actual == "NEMOTRON" else "Ollama",
            "model": mission.get("model") or "",
            "reasoning": mission.get("reasoning") or "",
            "attempt_id": mission.get("attempt_id") or "",
            "state": mission.get("state") or "",
            "scope": mission.get("scope") or "",
            "objective": redact_secrets(
                str(mission.get("summary") or mission.get("title") or mission.get("prompt") or "")
            )[:1000],
            "reallocation_reason": redact_secrets(mission.get("reallocation_reason") or ""),
            "error": redact_secrets(mission.get("error") or ""),
            "duration_s": round(float(elapsed), 1) if elapsed is not None else None,
            "control": control,
            "checkpoint": checkpoint_summary,
            "messages": messages,
        }

    def brain_pause_local_mission(self, mission_id: str, attempt_id: str) -> dict[str, Any]:
        result = self.autopilot.pause_local_mission(mission_id, attempt_id)
        if result.get("ok"):
            self.execution_state_changed.emit()
        return result

    def brain_continue_local_mission(self, mission_id: str, attempt_id: str) -> dict[str, Any]:
        result = self.autopilot.continue_local_mission(mission_id, attempt_id)
        if result.get("ok"):
            self.execution_state_changed.emit()
        return result

    def brain_stop_local_mission(self, mission_id: str, attempt_id: str) -> dict[str, Any]:
        result = self.autopilot.stop_local_mission(mission_id, attempt_id)
        if result.get("ok"):
            self.execution_state_changed.emit()
        return result

    def brain_intervene_local_mission(
        self, mission_id: str, attempt_id: str, text: str
    ) -> dict[str, Any]:
        intervention = str(text or "").strip()
        if not intervention or len(intervention) > 4000:
            return {"ok": False, "status": "INVALID", "message": "Intervenția trebuie să conțină 1–4.000 de caractere."}
        scope_change = re.compile(
            r"\b(?:scope|scop|permisiun\w*|autoriz\w*|mandat|workspace|acces|aprobare|"
            r"tool|instrument\w*|shell|privilegiu\w*|drepturi?)\b"
            r".{0,80}\b(?:schimb\w*|modific\w*|extind\w*|lărgesc|permit\w*|acord\w*|activez\w*|"
            r"change\w*|modif\w*|expand\w*|grant\w*|allow\w*|enable\w*|activate\w*|"
            r"increase\w*|relax\w*|override\w*|bypass\w*)\b"
            r"|\b(?:schimb\w*|modific\w*|extind\w*|permit\w*|acord\w*|activez\w*|change\w*|"
            r"modif\w*|expand\w*|grant\w*|allow\w*|enable\w*|activate\w*|increase\w*|"
            r"relax\w*|override\w*|bypass\w*)\b"
            r".{0,80}\b(?:scope|scop|permisiun\w*|autoriz\w*|mandat|workspace|acces|aprobare|"
            r"tool|instrument\w*|shell|privilegiu\w*|drepturi?)\b",
            re.IGNORECASE | re.DOTALL,
        )
        if scope_change.search(intervention):
            return {
                "ok": False,
                "status": "AUTHORIZATION_REQUIRED",
                "message": "Intervenția pare să schimbe scopul sau permisiunile. Nu a fost trimisă; cere un mandat nou prin fluxul autorizat al Coordonatorului.",
            }
        row = self.store.get(mission_id)
        if (
            not row
            or row.get("attempt_id") != attempt_id
            or row.get("state") not in ("DISPATCHED", "RUNNING")
            or (row.get("actual_executor") or row.get("agent")) != "OLLAMA_LOCAL"
        ):
            return {"ok": False, "status": "STALE", "message": "Execuția s-a schimbat; intervenția nu a fost trimisă."}
        result = self.autopilot.queue_local_intervention(mission_id, attempt_id, intervention)
        if result.get("ok"):
            self.store.add_chat_msg(mission_id, "operator_queued", intervention)
            self.execution_state_changed.emit()
        return result

    def brain_preview_enabled(self):
        return self.store.get_setting('brain_live_preview', '0') == '1'

    def set_brain_preview(self, enabled):
        self.store.set_setting('brain_live_preview', '1' if enabled else '0')
        if not enabled and self.bridge is not None:
            with self.bridge._trace_lock:
                self.bridge.live_previews.clear()

    def brain_history(self):
        from aml.brain_session import load_turns
        return load_turns(self.store)

    def clear_brain_history(self):
        with self._lock:
            if self._brain_busy or self._closed:
                return False
            self.store.set_setting('brain_session_v1', '[]')
            return True

    def brain_auto_enabled(self):
        return self.store.get_setting('brain_auto_review', '0') == '1'

    def set_brain_auto(self, enabled):
        self.store.set_setting('brain_auto_review', '1' if enabled else '0')
        self._brain_auto_last_key = ()

    def _tick_brain_auto(self):
        # Opt-in, bounded, independent of the visible UI. No periodic inference
        # when healthy. Do not start a second local inference during work.
        from aml.operational import evidence_snapshot, issue_key
        now = time.monotonic()
        if not self.brain_auto_enabled() or self._brain_busy or self._ap_busy or now-self._brain_auto_last_check < 5:
            return
        self._brain_auto_last_check = now
        snap = self.diagnostic_snapshot()
        if any(m['state'] in ('DISPATCHED','RUNNING','VALIDATING') and
               (m['agent']=='OLLAMA_LOCAL' or m['agent'].startswith('CODEX')) for m in snap['active_missions']):
            return
        key = issue_key(evidence_snapshot(snap, limit=250))
        if not key:
            self._brain_auto_last_key = ()
            return
        if key == self._brain_auto_last_key or now-self._brain_auto_last_at < 120:
            return
        self._brain_auto_last_at = now
        if self.request_brain_advice('Analizează incidentele observate. Solicită reverificare sau prioritate de raportare numai dacă dovezile o justifică.', automatic=True):
            self._brain_auto_last_key = key

    def request_brain_intent(self, request_id: str, question: str, evidence: dict) -> bool:
        """Ornith interprets a request locally before operator confirmation."""
        from aml.brain_intent import validate_model_intent, model_intent_candidate
        if self._closed or not self.aml_enabled() or not model_intent_candidate(question, evidence):
            return False
        def work():
            result = {'request_id': request_id, 'proposal': None}
            try:
                rows = [{'id': m['id'], 'state': m['state']} for m in evidence.get('missions', []) if m.get('id') and m.get('state')]
                messages = [{'role': 'system', 'content': 'Clasifică doar o solicitare explicită a operatorului privind o singură misiune. Returnează JSON cu exact kind și target. kind: STOP_MISSION, PAUSE_MISSION, RESUME_MISSION sau NONE. Nu executa nimic. Nu inventa ținte; pentru întrebări, negații, cereri compuse sau ambiguitate returnează NONE.'},
                            {'role': 'user', 'content': json.dumps({'question': redact_secrets(question), 'missions': rows}, ensure_ascii=False)}]
                if not self.aml_enabled():
                    raise RuntimeError('Furnizorul sau politica AML s-a schimbat.')
                reply = nexus_ollama.chat_only_reply(messages, model=self.orchestrator_model(), reasoning='low', json_output=True)
                if reply.get('ok'):
                    result['proposal'] = validate_model_intent(reply.get('response'), question, evidence)
                else:
                    result['error'] = redact_secrets(str(reply.get('error') or 'Model indisponibil'))[:300]
            except Exception as exc:
                result['error'] = redact_secrets(str(exc))[:300]
            finally:
                with self._lock:
                    self._brain_busy = False
            if not self._closed:
                self.brain_intent_ready.emit(result)
        with self._lock:
            if self._closed or self._brain_busy or self._ap_busy or any(r.get('status') in ('RUNNING', 'STOP_REQUESTED', 'STOPPING') for r in self._active_runs.values()):
                return False
            self._brain_busy = True
            try:
                self._start_worker_locked(work)
            except RuntimeError:
                self._brain_busy = False
                return False
        return True

    def brain_confirmation_context(self, mid: str) -> dict:
        """Current identity; no action, no model call. Exact version is required for mission controls."""
        row = self.store.get(mid) if mid else None
        ctrl = self.autopilot.local_mission_control_snapshot(mid) if row else {}
        run = next((r for r in self.active_executions() if r.get('id') == mid), {}) if row else {}
        pending = self.autopilot.pending_report or {}
        return {'revision': _version(row) if row else None,
                'held': is_held(self.store, row) if row else False,
                'local_attempt': ctrl.get('attempt_id') if ctrl.get('active') else None,
                'local_started': ctrl.get('started_at'), 'paused': ctrl.get('paused'),
                'stop_requested': ctrl.get('stop_requested'),
                'manual_token': run.get('cancel_event'), 'manual_status': run.get('status'),
                'coordinator': self.desk.mapping().get('COORDONATOR'),
                'pending_report_id': pending.get('id'),
                'autopilot': bool(self.autopilot.enabled),
                'executor': (self.primary_provider(), self.codex_mode()),
                'sandbox': self.sandbox(), 'workspace': self.workspace()}

    def coordinator_answers(self):
        """Local display only. Never include conversation text in model telemetry or exports."""
        answers = []
        for key in ('coordinator_direct_reply', 'coordinator_recovered_reply', 'coordinator_operator_reply'):
            try:
                r = json.loads(self.store.get_setting(key, '{}'))
                rid = r['id']
                digest = hashlib.sha256(r['text'].encode('utf-8')).hexdigest()
                if digest != r['digest'] or digest != self.store.get_setting('report_reply:' + rid):
                    continue
                answers.append(dict(id=rid, digest=digest, at=float(r['at']),
                                    recovered=key.endswith('recovered_reply'), text=redact_secrets(r['text'])))
            except (ValueError, KeyError, TypeError, AttributeError):
                continue
        from aml.coordination import read_dict
        incoming = read_dict(self.store, 'dialogue_incoming')
        if (incoming.get('text') and not incoming.get('id')
                and incoming.get('origin') == (self.desk.mapping().get('COORDONATOR') or '').split('?')[0].split('#')[0].rstrip('/')):
            answers.append(dict(id='Conversație', digest=incoming.get('digest'), at=incoming['at'],
                                recovered=False, text=redact_secrets(incoming['text'])))
        return sorted(answers, key=lambda a: a['at'])

    def request_report_scan(self):
        if not self.bridge:
            raise ValueError('Bridge nu este pornit.')
        return self.bridge.request_history_scan(self.desk.mapping().get('COORDONATOR'))

    def brain_report_inventory(self, *, include_terminal=False):
        """Read-only inventory; the review/action path retains its RESULT_READY scope."""
        from nexus_ui.report_diagnostic import REPORTABLE_STATES, report_index
        states = REPORTABLE_STATES if include_terminal else ('RESULT_READY',)
        placeholders = ','.join('?' for _ in states)
        with self.store._lock:
            # The inventory does not need the full prompt or response bodies.
            missions = [dict(m) for m in self.store.db.execute(
                f"SELECT id, agent, state, updated FROM missions WHERE state IN ({placeholders}) "
                "AND source NOT IN ('ui:local_chat','chat_ui') ORDER BY updated, id", states)]
            for m in missions:
                m['report_held'] = self.store.report_held(m)
            current = {m['id'] for m in missions}
            rows = self.store.db.execute(
                "SELECT key,value FROM settings WHERE key LIKE 'deferred_report:%' "
                "OR key LIKE 'confirmed_report:%'").fetchall()
            ids, invalid = report_index(rows, self.store.get_setting('pending_report_json', ''), current)
        reports = [self.coordinator_report_status(rid) for rid in ids]
        return missions, reports + invalid

    def brain_continuity_status(self) -> dict:
        """One read-only local assessment; no inference or remote operations."""
        from aml.continuity_status import assess, coordinator_channel_state
        ap = self.autopilot
        with ap._lock, self.store._lock:
            counts = {r['state']: int(r['n']) for r in self.store.db.execute(
                "SELECT state, COUNT(*) AS n FROM missions WHERE source NOT IN "
                "('ui:local_chat','chat_ui') GROUP BY state")}
            raw_receipt = self.store.get_setting('coordinator_last_receipt', '')
            invalid_receipt = False
            try:
                receipt = json.loads(raw_receipt) if raw_receipt else {}
                if not isinstance(receipt, dict):
                    raise ValueError('receipt')
            except (TypeError, ValueError):
                receipt = {}
                invalid_receipt = True
            rid = (ap.pending_report or {}).get('id')
            pending = {}
            if rid:
                phase = ('RESPONSE_RECORDED' if self.store.get_setting('report_reply:' + rid)
                         else 'MESSAGE_OBSERVED' if self.store.get_setting('delivery_observed:' + rid)
                         else 'TRANSMISSION_INITIATED' if self.store.get_setting('delivery_intent:' + rid)
                         else 'PREPARED')
                pending = {'id': rid, 'phase': phase}
            raw_pending = self.store.get_setting('pending_report_json', '')
            inconsistent = False
            try:
                saved = json.loads(raw_pending) if raw_pending else {}
                inconsistent = not isinstance(saved, dict) or (saved.get('id') or None) != rid
                if rid and not inconsistent:
                    inconsistent = any(saved.get(key) != ap.pending_report.get(key)
                                       for key in ('mission_ids', 'result_versions'))
            except (TypeError, ValueError):
                inconsistent = True
            snap = dict(counts=counts, receipt=receipt, pending=pending,
                        enabled=bool(ap.enabled), roadmap_completed=bool(ap.roadmap_completed),
                        registry_error=bool(ap.report_load_error or inconsistent or invalid_receipt),
                        context=self.store.get_setting('coordinator_last_hash', ''),
                        dialog_enabled=self.store.get_setting('nexus_dialog_mode', 'local') in ('local', 'rules')
                        and self.store.get_setting('auto_sync_coordinator', '1') == '1')
        url = str(self.desk.mapping().get('COORDONATOR') or '').split('?')[0].split('#')[0].rstrip('/')
        bridge = self.bridge
        poll = {}
        if bridge is not None:
            with bridge._trace_lock:
                observed = bridge.tab_polls.get('COORDONATOR')
                poll = dict(observed) if isinstance(observed, dict) else {}
        snap['coordinator_state'], snap['channel_reason'] = coordinator_channel_state(
            url, poll, time.time(), bridge_available=bridge is not None)
        snap['origin'] = url
        result = assess(snap)
        result['text'] = redact_secrets(result['text'])
        return result

    def brain_report_diagnostic(self) -> str:
        from nexus_ui.report_diagnostic import describe_reports
        missions, reports = self.brain_report_inventory(include_terminal=True)
        answer = describe_reports(missions, reports)
        if missions:
            if not self.autopilot.enabled:
                answer += '\nAutopilot oprit. Verificarea conversației prin extensie nu rulează.'
            from aml.continuity_status import coordinator_channel_state
            bridge = self.bridge
            poll = {}
            if bridge is not None:
                with bridge._trace_lock:
                    observed = bridge.tab_polls.get('COORDONATOR')
                    poll = dict(observed) if isinstance(observed, dict) else {}
            _, reason = coordinator_channel_state(self.desk.mapping().get('COORDONATOR'),
                                                 poll, time.time(), bridge_available=bridge is not None)
            answer += '\nConexiune: ' + reason
        return redact_secrets(answer)

    def request_brain_advice(self, question: str, target: str = "", *, automatic=False) -> bool:
        """One bounded local AML job; no direct browser action or new mandate."""
        from aml.operational import evidence_snapshot
        from aml.brain_session import append_turn, load_turns, MAX_MESSAGE_CHARS
        from aml.workspace_lookup import lookup_files, parse_lookup
        lookup = parse_lookup(question) if not automatic else None
        if self._closed or (not lookup and not self.aml_enabled()) or not question.strip() or len(question) > MAX_MESSAGE_CHARS:
            return False
        def work():
            try:
                if lookup:
                    workspace = self.store.get_setting('codex_workspace', '')
                    msg = lookup_files(workspace, lookup) if workspace else 'Alege mai întâi un workspace în Setări.'
                    if not self._closed:
                        self.brain_advice_ready.emit({'ok': True, 'local_diagnostic': msg, 'target': ''})
                    return
                snap = self.diagnostic_snapshot()
                # Prefer an exact mission ID typed by the operator over the prior selection.
                matches = [m['id'] for m in snap.get('active_missions', []) if re.search(
                    r'(?<![\w-])' + re.escape(m['id']) + r'(?![\w-])', question, re.IGNORECASE)]
                evidence = evidence_snapshot(snap, matches[0] if len(matches) == 1 else target)
                history = [{**t, 'text':redact_secrets(t['text'])} for t in load_turns(self.store)[-6:]]
                if not automatic:
                    append_turn(self.store, 'operator', redact_secrets(question), target)
                from nexus_llama import primary_ready
                use_llama = primary_ready()
                rec = self.aml.analyze_operations(evidence, redact_secrets(question), history=history,
                                                  local_runtime='llama.cpp' if use_llama else 'ollama')
                if not automatic:
                    decision = {'kind': 'ADVISORY_ONLY', 'target': rec['target'],
                                'message': 'Analiză locală Ornith. Nicio acțiune aplicată automat.'}
                else:
                    decision = apply_local_action(self.store, rec, evidence, evidence_snapshot(self.diagnostic_snapshot(), rec.get('target', ''), limit=250))
                append_turn(self.store, 'aml', redact_secrets(rec['summary']), rec['target'])
                if (not automatic) or decision.get('kind') not in ('OBSERVE', 'WAIT'):
                    append_turn(self.store, 'system', decision['message'], decision['target'])
                # Persist only non-executable decision metadata in the existing audit log.
                self.store.log(rec['target'], 'AML_OPERATIONAL_ADVICE',
                               'Recomandare: '+rec['choice']+' / '+decision['kind'])
                result = {'ok': True, 'recommendation': rec, 'local_decision': decision,
                          'provider': 'llama.cpp' if use_llama else 'ollama',
                          'switch_reason': '' if use_llama else 'Rezervă locală', 'automatic': automatic,
                          'operator_text_used': not automatic, 'model': self.orchestrator_model()}
            except Exception as exc:
                result = {'ok': False, 'error': redact_secrets(str(exc))[:300]}
            finally:
                with self._lock:
                    self._brain_busy = False
            if not self._closed:
                self.brain_advice_ready.emit(result)
        with self._lock:
            if self._closed or self._brain_busy or any(r.get("status") in ("RUNNING", "STOP_REQUESTED", "STOPPING") for r in self._active_runs.values()):
                return False
            self._brain_busy = True
            try:
                self._start_worker_locked(work)
            except RuntimeError:
                self._brain_busy = False
                return False
        return True

    def brain_record_directive(self, text, mid):
        from aml.brain_session import append_turn
        if not self._closed:
            append_turn(self.store,'operator',redact_secrets(text),mid)

    def brain_escalate(self, mid, revision):
        if self._closed:
            return False
        ok = operator_escalate(self.store, mid, revision)
        if ok:
            self.missions_changed.emit()
        return ok

    def brain_hold_mission(self, mid, expected_created, hold, *, expected_revision=None):
        if self._closed:
            return False
        with self.store._lock:
            row = self.store.get(mid)
            if expected_revision is not None and (not row or _version(row) != expected_revision):
                return False
            ok = operator_hold(self.store, mid, expected_created, hold)
        if ok:
            self.missions_changed.emit()
        return ok

    def brain_stop_external(self, mid, revision):
        """Explicit desktop confirmation; no AML access to this operation."""
        if self._closed or self.bridge is None or not revision:
            return False
        row = self.store.get(mid)
        if not row or _version(row) != revision:
            return False
        from nexus_orchestrator import _norm_url
        url = _norm_url(self.desk.mapping().get(row['agent']))
        with self.bridge._trace_lock:
            poll = dict(self.bridge.tab_polls.get(row['agent']) or {})
        if (not poll or time.time()-float(poll.get('ts',0)) >= 25 or
                poll.get('screen_mission_id') != mid or poll.get('screen_attempt_id') != row['attempt_id'] or
                poll.get('url') != url or poll.get('screen_signals', {}).get('generating') is not True or
                poll.get('screen_signals', {}).get('dialog')):
            return False
        ok = self.bridge.operator_stop.request(mid, revision, url)
        if ok:
            self.missions_changed.emit()
        return ok

    def brain_stop_local(self, mid: str, expected_cancel_event) -> str:
        """Explicit UI request only. Never claim cancellation was confirmed."""
        with self._lock:
            run = self._active_runs.get(mid)
            if self._closed or not run or run.get('status') != 'RUNNING' or expected_cancel_event is None or run.get('cancel_event') is not expected_cancel_event:
                return 'Oprire indisponibilă: nu există o execuție locală cooperativă activă.'
            run['status'] = 'STOP_REQUESTED'
            run['cancel_event'].set()
        self.execution_state_changed.emit()
        return f'Oprire solicitată pentru {mid}; confirmarea execuției rămâne în așteptare.'

    def system_health_snapshot(self, *, missions=None) -> list[dict[str, Any]]:
        """Non-intrusive measured health for core components (never triggers inferences/missions)."""
        now = time.time()
        ap = self.autopilot
        with ap._lock:
            ap_on = bool(ap.enabled)
            last_dec = str(getattr(ap, "last_decision", ap.status_text) or "")
            rep = ap.pending_report

        team = self.desk.mapping()
        browser_roles = [r for r, u in team.items() if not r.startswith("CODEX") and u]
        polls: dict[str, Any] = {}
        cap_telem: dict[str, Any] = {}
        if self.bridge is not None:
            with self.bridge._trace_lock:
                polls = dict(self.bridge.tab_polls)
                cap_telem = dict(getattr(self.bridge, "capture_telemetry", {}))
        online_roles = [r for r in browser_roles if r in polls and (now - float(polls[r].get("ts") or 0)) < 25.0]
        stale_roles = [r for r in browser_roles if r in polls and (now - float(polls[r].get("ts") or 0)) >= 25.0]

        # Ollama cached availability (no inference)
        service_health = getattr(self, "_ollama_health", None)
        service_fresh = service_health is not None and 0 <= now-service_health[1] < 60
        cached_models = getattr(self, "_cached_models", None)
        if service_fresh and not service_health[0]:
            ol_state = "OFFLINE"
            ol_detail = "Ultima verificare HTTP locală a eșuat; nu dovedește oprirea procesului."
        elif service_fresh and service_health[0] and not cached_models:
            ol_state = "WAITING"
            ol_detail = "Serviciul răspunde; lista modelelor nu este confirmată."
        elif cached_models is None:
            ol_state = "UNKNOWN"
            ol_detail = f"Model configurat: {self.orchestrator_model()} (neverificat încă)"
        elif cached_models:
            names = [m.get("name", "") for m in cached_models]
            cfg = self.orchestrator_model()
            avail = cfg in names or any(cfg.split(":")[0] in n for n in names)
            ol_state = "READY" if avail else "WAITING"
            ol_detail = f"{len(cached_models)} modele disponibile; configurat={cfg} ({'confirmat' if avail else 'neconfirmat'})"
        else:
            ol_state = "OFFLINE"
            ol_detail = "Server Ollama indisponibil / 0 modele"

        from aml.operation_actions import mission_retired
        raw_missions = self.store.list_missions(include_local_chat=False) if missions is None else missions
        missions = [
            m for m in raw_missions
            if not (
                m.get("state") in ("RESULT_READY", "UNCERTAIN", "BLOCKED", "FAILED")
                and mission_retired(self.store, m.get("id", ""))
            )
        ]
        uncertain_cnt = sum(m.get("state") == "UNCERTAIN" for m in missions)
        blocked_cnt = sum(m.get("state") == "BLOCKED" for m in missions)
        ready_cnt = sum(m.get("state") == "RESULT_READY" for m in missions)

        with self.store._lock:
            art_total = self.store.db.execute("SELECT COUNT(*) FROM artifacts").fetchone()[0]
            art_fail = self.store.db.execute("SELECT COUNT(*) FROM artifacts WHERE transfer_status!='VERIFIED' AND transfer_status!='STORED'").fetchone()[0]
            db_ok = True
        aml_on = self.aml_enabled() if hasattr(self, "aml_enabled") else False
        aml_snap = self.aml_status_snapshot() if hasattr(self, "aml_status_snapshot") else {}

        return [
            {
                "component": "Orchestrator",
                "state": "RUNNING" if ap_on else ("WAITING" if rep else "STANDBY"),
                "last_check": now,
                "error": "",
                "detail": last_dec or ("Autopilot activ" if ap_on else "Oprit"),
            },
            {
                "component": "Ornith 9B · llama.cpp",
                "state": "UNKNOWN" if self._ornith_health is None else ("READY" if self._ornith_health[0] else "OFFLINE"),
                "last_check": self._ornith_health[1] if self._ornith_health else None,
                "error": "" if not self._ornith_health or self._ornith_health[0] else "Server local indisponibil",
                "detail": "Q4-128 · 127.0.0.1:8080 · rezervă Ollama",
            },
            {
                "component": "Ollama",
                "state": ol_state,
                "last_check": service_health[1] if service_fresh else getattr(self, "_models_checked_at", None),
                "error": "" if ol_state != "OFFLINE" else "Server Ollama nu răspunde",
                "detail": ol_detail,
            },
            {
                "component": "Browser Workers",
                "state": "READY" if (browser_roles and len(online_roles) == len(browser_roles)) else ("WAITING" if online_roles else ("UNKNOWN" if not browser_roles else "OFFLINE")),
                "last_check": max((float(polls[r]["ts"]) for r in online_roles), default=None),
                "error": f"Stale >25s: {', '.join(stale_roles)}" if stale_roles else "",
                "detail": f"{len(online_roles)}/{len(browser_roles)} taburi ON",
            },
            {
                "component": "Response Capture",
                "state": "UNCERTAIN" if uncertain_cnt else ("RESULT_READY" if ready_cnt else "READY"),
                "last_check": now if cap_telem else None,
                "error": f"{uncertain_cnt} incerte, {blocked_cnt} blocate" if (uncertain_cnt or blocked_cnt) else "",
                "detail": f"{ready_cnt} rezultate pregătite; {len(cap_telem)} capturi instrumentate",
            },
            {
                "component": "Artifact Transfer",
                "state": "UNCERTAIN" if art_fail else "READY",
                "last_check": now if art_total else None,
                "error": f"{art_fail} neverificate" if art_fail else "",
                "detail": f"{art_total} artefacte în registru",
            },
            {
                "component": "AML",
                "state": "READY" if aml_on else "STANDBY",
                "last_check": now,
                "error": "",
                "detail": f"Profil {aml_snap.get('profile', 'Generic')} · {aml_snap.get('default_model', self.orchestrator_model())} · {len(aml_snap.get('checkpoints', []))} checkpointuri",
            },
            {
                "component": "Persistence",
                "state": "READY" if db_ok else "FAILED",
                "last_check": now,
                "error": "",
                "detail": f"SQLite activ: {Path(self.store.root).name}",
            },
        ]

    def agent_status_snapshot(self, *, missions=None) -> list[dict[str, Any]]:
        """Single authoritative snapshot for Dynamic Agent Status Bar & Observability."""
        if getattr(self, "_closed", False):
            return []
        now = time.time()
        from aml.operation_actions import mission_retired
        raw_missions = self.store.list_missions(include_local_chat=False) if missions is None else missions
        missions = [
            m for m in raw_missions
            if not (
                m.get("state") in ("RESULT_READY", "UNCERTAIN", "BLOCKED", "FAILED")
                and mission_retired(self.store, m.get("id", ""))
            )
        ]
        team = self.desk.mapping()
        polls: dict[str, Any] = {}
        if self.bridge is not None:
            with self.bridge._trace_lock:
                polls = dict(self.bridge.tab_polls)
        ap = self.autopilot
        with ap._lock:
            ap_on = bool(ap.enabled)
            last_dec = str(getattr(ap, "last_decision", ap.status_text) or "")
            rep = dict(ap.pending_report) if ap.pending_report else None
            stop_req = (self._autopilot_stop_state == "STOP_REQUESTED")

        active_runs = {r.get("id"): r for r in self.active_executions()}
        rows: list[dict[str, Any]] = []

        # 1. Browser / Coordinator roles from Desk registry
        for role in ROLES:
            if role.startswith("CODEX") or role == "NEMOTRON":
                continue
            url = team.get(role, "")
            p = polls.get(role)
            connected = bool(p and (now - float(p.get("ts") or 0)) < 25.0)
            generating = bool(p and (p.get("stage") in ("GENERATION_DETECTED", "GENERATION_ACTIVE", "PROMPT_TRANSMITTED", "PROMPT_RECOVERED") or p.get("action") in ("send_prompt", "send_report")) and connected)
            role_ms = [m for m in missions if (m.get("agent") or "").upper() == role]
            priority_ms = [m for m in role_ms if m.get("state") in ("BLOCKED", "UNCERTAIN", "FAILED", "RESULT_READY", "DISPATCHED", "RUNNING", "APPROVED", "WAITING")]
            cur_m = priority_ms[0] if priority_ms else (role_ms[0] if role_ms else None)
            if role == "COORDONATOR" and rep:
                op_state = "WAITING"
                activity = f"Raport {rep.get('id')} în așteptare"
                mid = ", ".join(rep.get("mission_ids") or [])
                dur = round(max(0.0, now - float(getattr(ap, "pending_report_ts", now) or now)), 1)
                reason = "Așteaptă preluare în tabul Coordonator"
            elif cur_m and cur_m.get("state") in ("BLOCKED", "UNCERTAIN", "FAILED", "RESULT_READY", "DISPATCHED", "RUNNING", "APPROVED", "WAITING"):
                raw_st = cur_m["state"]
                op_state = map_operational_state(raw_st, generating=generating, stop_requested=stop_req, connected=connected)
                mid = cur_m.get("id", "")
                dur = round(max(0.0, now - float(cur_m.get("updated") or cur_m.get("created") or now)), 1)
                reason = cur_m.get("error") or ""
                activity = f"{op_state} · {mid}"
            else:
                op_state = "STANDBY" if (connected or not url) else "OFFLINE"
                mid = ""
                dur = 0.0
                reason = "" if connected else ("URL neconfigurat" if not url else "Fără poll recent")
                activity = "STANDBY" if op_state == "STANDBY" else "Neconectat"

            is_relevant = op_state not in ("STANDBY", "OFFLINE", "STOPPED")
            pretty_name = (
                "Coordonator"
                if role == "COORDONATOR"
                else role.replace("_", " ").title().replace("Gpt", "GPT").replace(" Ii", " II")
            )
            rows.append({
                "id": role,
                "name": pretty_name,
                "kind": "coordinator" if role == "COORDONATOR" else "browser",
                "state": op_state,
                "connected": connected,
                "url": url,
                "model": "ChatGPT Web",
                "mission_id": mid,
                "activity": activity,
                "duration_s": dur,
                "reason": reason,
                "last_confirmed": float(p.get("ts")) if p else (float(cur_m.get("updated")) if cur_m else None),
                "available": op_state in ("STANDBY", "READY"),
                "relevant": is_relevant,
            })

        # 2. Orchestrator
        orch_state = "RUNNING" if ap_on else ("WAITING" if rep else "STANDBY")
        health = self._ornith_health
        runtime = "verificare în curs"
        if health:
            runtime = "llama.cpp · Q4-128" if health[0] else "llama.cpp indisponibil · rezervă Ollama"
        rows.append({
            "id": "ORCHESTRATOR",
            "name": "Orchestrator",
            "kind": "orchestrator",
            "state": orch_state,
            "connected": True,
            "url": "",
            "model": f"{self.orchestrator_model()} · {runtime}",
            "mission_id": "",
            "activity": last_dec or ("Autopilot activ" if ap_on else "Oprit"),
            "duration_s": 0.0,
            "reason": "",
            "last_confirmed": now,
            "available": True,
            "relevant": ap_on or bool(rep),
        })

        # 3. Ollama Local
        ol_runs = [r for r in active_runs.values() if r.get("kind") in ("local_chat", "ollama")]
        ol_ms = visible_missions(missions, "OLLAMA_LOCAL")
        if ol_runs:
            r0 = ol_runs[0]
            ol_state = "GENERATING"
            ol_act = f"Procesează · {self.chat_model()}"
            ol_mid = r0.get("id", "")
        elif ol_ms:
            m0 = ol_ms[0]
            ol_state = map_operational_state(m0.get("state"))
            ol_act = f"{ol_state} · {m0.get('id')}"
            ol_mid = m0.get("id", "")
        else:
            ol_state = "STANDBY"
            ol_act = f"Model: {self.chat_model()}"
            ol_mid = ""
        rows.append({
            "id": "OLLAMA_LOCAL",
            "name": "Ollama Local",
            "kind": "local",
            "state": ol_state,
            "connected": getattr(self, "_cached_models", None) is not None and len(getattr(self, "_cached_models", [])) > 0,
            "url": "",
            "model": self.chat_model(),
            "mission_id": ol_mid,
            "activity": ol_act,
            "duration_s": 0.0,
            "reason": ol_ms[0].get("error", "") if ol_ms else "",
            "last_confirmed": getattr(self, "_models_checked_at", None),
            "available": ol_state in ("STANDBY", "READY"),
            "relevant": ol_state not in ("STANDBY", "OFFLINE"),
        })

        # 4. AML
        aml_snap = self.aml_status_snapshot() if hasattr(self, "aml_status_snapshot") else {}
        aml_transfers = [t for t in aml_snap.get("transfer_proposals", []) if t.get("status") == "PROPOSED"]
        aml_state = "WAITING" if aml_transfers else ("READY" if aml_snap.get("enabled") else "STANDBY")
        rows.append({
            "id": "AML",
            "name": "AML",
            "kind": "aml",
            "state": aml_state,
            "connected": bool(aml_snap.get("enabled")),
            "url": "",
            "model": aml_snap.get("default_model", self.orchestrator_model()),
            "mission_id": aml_transfers[0].get("mission_id", "") if aml_transfers else "",
            "activity": f"Transfer propus ({len(aml_transfers)})" if aml_transfers else f"Profil {aml_snap.get('profile', 'Generic')}",
            "duration_s": 0.0,
            "reason": "",
            "last_confirmed": now,
            "available": True,
            "relevant": bool(aml_transfers),
        })

        # Presentation cache only: execution always uses the existing real preflight.
        cx_exe = self.display_codex_path()
        # 5. Codex Workers (projected strictly from ResourceRegistry snapshot)
        reg = getattr(self.autopilot, "resource_registry", None)
        snap = reg.build_snapshot(now=now, mode="LIVE") if reg is not None else None
        for cx in ("CODEX_1", "CODEX_2"):
            cx_ms = visible_missions(missions, cx)
            if cx_ms or cx_exe:
                m0 = cx_ms[0] if cx_ms else None
                cx_q = reg.codex_quota_snapshot(cx, now=now) if reg is not None else (
                    dict(self.autopilot.quota, configured=True, shared=False, state="READY", profile_dir="")
                    if cx == "CODEX_1" else {"configured": False, "shared": False, "state": "UNCONFIGURED", "windows": {}, "at": 0.0, "until": 0.0, "limited": False}
                )
                if reg is not None and cx == "CODEX_1" and not cx_q.get("windows") and self.autopilot.quota.get("at"):
                    cx_q = dict(self.autopilot.quota, configured=True, shared=cx_q.get("shared", False), state=cx_q.get("state", "UNKNOWN"))
                if not cx_q.get("configured", False):
                    st = map_operational_state(m0["state"]) if m0 else "UNCONFIGURED"
                    blocked_until = 0.0
                    quota_str = "Profil neconfigurat (AUTH_REQUIRED)"
                    conn = False
                    avail = False
                    act = f"{st} · {m0.get('id')}" if m0 else "NECONFIGURAT"
                else:
                    st = map_operational_state(m0["state"]) if m0 else "STANDBY"
                    blocked_until = reg.codex_blocked_until(cx, now) if reg is not None else float(self.autopilot.codex_blocked_until or 0)
                    if cx == "CODEX_1" or cx_q.get("shared"):
                        blocked_until = max(blocked_until, float(self.autopilot.codex_blocked_until or 0))
                    quota_str = " | ".join(f"{label}: {text}" for label, text, _ in quota_rows(cx_q, now=now))
                    if cx_q.get("shared"):
                        quota_str += " · Cotă comună"
                    conn = bool(cx_exe)
                    avail = st == "STANDBY" and now >= blocked_until
                    act = f"{st} · {m0.get('id')}" if m0 else "STANDBY"
                rows.append({
                    "id": cx,
                    "name": cx.replace("_", " ").title(),
                    "kind": "codex",
                    "state": st,
                    "connected": conn,
                    "url": "",
                    "model": "Codex CLI · " + quota_str,
                    "mission_id": m0.get("id", "") if m0 else "",
                    "activity": act,
                    "duration_s": 0.0,
                    "reason": m0.get("error", "") if m0 else "",
                    "last_confirmed": (cx_q.get("at") or now) if m0 or cx_q.get("at") else None,
                    "available": avail,
                    "relevant": st not in ("STANDBY", "OFFLINE", "UNCONFIGURED"),
                    "snapshot_revision": snap["revision"] if snap is not None else 0,
                    "domain_state": cx_q.get("state", st),
                })

        # Observe OpenCode only from an existing recorded assignment. No new probe.
        oc_ms = visible_missions(missions, "OPENCODE")
        if oc_ms:
            m0 = oc_ms[0]
            st = map_operational_state(m0.get("state"))
            rows.append({
                "id": "OPENCODE", "name": "OpenCode · Gemini", "kind": "opencode",
                "state": st, "connected": False, "url": "",
                "model": "Gemini · model efectiv neconfirmat aici",
                "mission_id": m0.get("id", ""),
                "activity": f"{st} · {m0.get('id')}", "duration_s": 0.0,
                "reason": m0.get("error", ""), "last_confirmed": None,
                "available": False, "availability_label": "Disponibilitate neconfirmată",
                "relevant": st not in ("STANDBY", "OFFLINE", "STOPPED"),
            })

        nemo_status = self.nemotron_runtime_status()
        nemo_missions = visible_missions(missions, "NEMOTRON")
        nemo_mission = nemo_missions[0] if nemo_missions else None
        nemo_view = nemotron_display(nemo_status, nemo_mission)
        rows.append({
            "id": "NEMOTRON",
            "name": "NVIDIA Nemotron",
            "kind": "nemotron",
            "state": nemo_view["state"],
            "connected": nemo_view["connected"],
            "url": "",
            "model": nemo_mission.get("model") if nemo_mission and nemo_mission.get("model") not in ("", "default") else nemo_status["model"],
            "mission_id": nemo_mission.get("id", "") if nemo_mission else "",
            "activity": nemo_view["activity"],
            "duration_s": float(nemo_mission.get("elapsed_s") or 0.0) if nemo_mission else 0.0,
            "reason": nemo_mission.get("error", "") if nemo_mission else nemo_status["reason"],
            "last_confirmed": float(nemo_mission.get("updated") or now) if nemo_mission else None,
            "available": nemo_view["available"],
            "availability_label": nemo_view["availability_label"],
            "relevant": nemo_view["relevant"],
        })

        return rows

    def executor_resources_snapshot(self, *, now: float | None = None) -> dict[str, Any]:
        """Return verified LIVE ResourceRegistry snapshot and matching UI rows at one revision."""
        stamp = time.time() if now is None else float(now)
        reg = getattr(self.autopilot, "resource_registry", None)
        if reg is None:
            return {"snapshot": None, "ui": {"revision": 0, "rows": [], "opencode_catalog": []}}
        reg.sync_codex_profiles_from_store(self.store)
        snap = reg.build_snapshot(now=stamp, mode="LIVE")
        ui = reg.format_ui_view(snap, now=stamp)
        return {"snapshot": snap, "ui": ui}

    def request_agent_rows(self):
        """One presentation refresh at a time, never probe executors on the Qt thread."""
        def work():
            try:
                rows = self.agent_status_snapshot()
                if not self._closed:
                    self.agent_rows_ready.emit(rows)
            except Exception as exc:
                self._emit_console_event('Stare executanți indisponibilă: ' + redact_secrets(str(exc))[:180], 'warn', 'Incidente')
            finally:
                with self._lock:
                    self._agent_rows_busy = False
        with self._lock:
            if self._closed or self._agent_rows_busy:
                return
            self._agent_rows_busy = True
            try:
                self._start_worker_locked(work)
            except RuntimeError:
                self._agent_rows_busy = False
                raise

    def recent_diagnostic_agents(self):
        cached = self._latest_diagnostic_frame
        return cached[1] if cached and time.monotonic() - cached[0] < 3.0 else None

    def display_codex_path(self):
        """Short-lived display cache; never used to authorize an execution."""
        key = tuple(os.environ.get(k, "") for k in ("PATH", "CODEX_EXE", "APPDATA"))
        now = time.monotonic()
        cached = getattr(self, "_display_codex_cache", None)
        if cached and cached[0] == key and now - cached[1] < 15:
            return cached[2]
        try:
            value = find_codex()
        except (ValueError, OSError):
            value = None
        self._display_codex_cache = (key, now, value)
        return value

    def request_diagnostic_frame(self, request_id, perspective, filters, show_all=False):
        """One read-only collection in flight; registered so close joins before SQLite closes."""
        from nexus_ui.diagnostic_frame import collect_frame
        with self._lock:
            if self._closed or self._diagnostic_frame_busy:
                return False
            self._diagnostic_frame_busy = True
            def work():
                try:
                    frame = collect_frame(self, perspective, filters, show_all)
                    self._latest_diagnostic_frame = (time.monotonic(), frame.get("agents"))
                    result = {"id": request_id, "frame": frame}
                except Exception as exc:
                    result = {"id": request_id, "error": redact_secrets(str(exc))[:300]}
                finally:
                    with self._lock:
                        self._diagnostic_frame_busy = False
                        closed = self._closed
                if not closed:
                    self.diagnostic_frame_ready.emit(result)
            try:
                self._start_worker_locked(work)
            except RuntimeError:
                self._diagnostic_frame_busy = False
                raise
        return True

    def queue_incident_snapshots(self, incidents: list[dict[str, Any]]) -> None:
        """Save each open incident once while Diagnostic Live observes it."""
        with self._lock:
            if self._closed or self._incident_snapshot_busy:
                return
            observed = {incident["incident_id"] for incident in incidents}
            self._saved_incident_ids.intersection_update(observed)
            pending = [i for i in incidents if i["incident_id"] not in self._saved_incident_ids]
            if not pending:
                return

            def save() -> None:
                saved = set()
                try:
                    for incident in pending:
                        try:
                            self.observability.save_incident_snapshot(incident, automatic=True)
                            saved.add(incident["incident_id"])
                        except (OSError, sqlite3.Error) as exc:
                            self._on_engine_log(f"Snapshot incident nereușit: {exc}", "err")
                finally:
                    with self._lock:
                        self._saved_incident_ids.update(saved)
                        self._incident_snapshot_busy = False

            self._incident_snapshot_busy = True
            try:
                self._start_worker_locked(save)
            except RuntimeError:
                self._incident_snapshot_busy = False
                raise

    def preview_diagnostic_export(
        self, mission_id: str | None = None, *, filters: DiagnosticFilters | None = None,
    ) -> dict[str, Any]:
        """Build redacted diagnostic session payload in memory for preview and ZIP export."""
        scope = filters or DiagnosticFilters(mission_id=mission_id or "")
        events = [
            {**event, "at": event["ts"], "event": event["kind"], "mission": event["mission_id"]}
            for event in self.observability.collect_events(limit=500, group_repetitive=False)
            if scope.matches(event)
        ]
        related_missions = {
            mid
            for event in events
            for mid in (event["mission_id"], *event.get("mission_ids", ()))
            if mid
        }
        identity_scope = DiagnosticFilters(mission_id=scope.mission_id, agent=scope.agent)
        missions = []
        for m in self.store.list_missions(include_local_chat=False, include_archived=True):
            entry = {**m, "mission_id": m["id"], "category": "Misiuni"}
            if identity_scope.matches(entry) and (scope.matches(entry) or m["id"] in related_missions):
                missions.append(m)
        errors = [event for event in events if event["severity"] in {"err", "warn"}]
        comms = self.observability.build_communications(filters=scope)
        aml_entries = []
        mission_agents = {
            m["id"]: m.get("actual_executor") or m["agent"]
            for m in self.store.list_missions(include_local_chat=True, include_archived=True)
        }
        for kind, category, rows in (
            ("checkpoint", "Checkpointuri", self.aml.aml_store.list_checkpoints()),
            ("transfer_proposal", "AML", map(asdict, self.aml.aml_store.list_pending_handoffs())),
        ):
            for row in rows:
                entry = {"type": kind, "category": category, "agent": mission_agents.get(row["mission_id"]), **row}
                if scope.matches(entry):
                    aml_entries.append(entry)
        health = self.system_health_snapshot()

        summary_lines = [
            f"# NEXUS Diagnostic Session Export (v0.10.1)",
            f"Generat: {time.strftime('%Y-%m-%d %H:%M:%S')}",
            f"Filtru misiune: {scope.mission_id or 'Toată sesiunea'}",
            f"Agent: {scope.agent or 'Toți'} | Căutare: {scope.query or '—'} | Categorii: {', '.join(sorted(scope.categories)) or 'Toate'}",
            f"Misiuni: {len(missions)} | Evenimente: {len(events)} | Comunicații: {len(comms)} | Erori/Blocaje: {len(errors)} | Intrări AML: {len(aml_entries)}",
            "",
            "## System Health",
        ]
        for h in health:
            summary_lines.append(f"- **{h['component']}**: `{h['state']}` — {h['detail']} {('(' + h['error'] + ')') if h.get('error') else ''}")

        files = {
            "SUMMARY.md": redact_secrets("\n".join(summary_lines) + "\n"),
            "events.jsonl": "\n".join(json.dumps(_redact_obj(e), ensure_ascii=False) for e in events) + ("\n" if events else ""),
            "missions.json": json.dumps(_redact_obj(missions), indent=2, ensure_ascii=False),
            "communications.jsonl": "\n".join(json.dumps(_redact_obj(c), ensure_ascii=False) for c in comms) + ("\n" if comms else ""),
            "aml.jsonl": "\n".join(json.dumps(_redact_obj(a), ensure_ascii=False) for a in aml_entries) + ("\n" if aml_entries else ""),
            "errors.jsonl": "\n".join(json.dumps(_redact_obj(er), ensure_ascii=False) for er in errors) + ("\n" if errors else ""),
            "system_health.json": json.dumps(_redact_obj(health), indent=2, ensure_ascii=False),
        }
        return {"files": files, "summary": files["SUMMARY.md"]}

    def export_diagnostic_session(
        self, dest_zip_path: str | Path, mission_id: str | None = None, *,
        filters: DiagnosticFilters | None = None, preview: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Write redacted Diagnostic Session ZIP with SHA-256 manifest and verify archive CRC."""
        dest = Path(dest_zip_path)
        dest.parent.mkdir(parents=True, exist_ok=True)
        scope = filters or DiagnosticFilters(mission_id=mission_id or "")
        payload = preview if preview is not None else self.preview_diagnostic_export(filters=scope)
        files: dict[str, str] = payload["files"]

        manifest: dict[str, Any] = {
            "nexus_version": "0.10.1",
            "exported_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "mission_filter": redact_secrets(scope.mission_id) or None,
            "agent_filter": redact_secrets(scope.agent) or None,
            "search_filter": redact_secrets(scope.query) or None,
            "watchlist_categories": sorted(scope.categories),
            "redaction_applied": True,
            "files": {},
        }
        for name, content in files.items():
            b = content.encode("utf-8")
            manifest["files"][name] = {
                "size_bytes": len(b),
                "sha256": hashlib.sha256(b).hexdigest(),
            }
        manifest_str = json.dumps(manifest, indent=2, ensure_ascii=False)

        with zipfile.ZipFile(dest, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for name, content in files.items():
                zf.writestr(name, content.encode("utf-8"))
            zf.writestr("manifest.json", manifest_str.encode("utf-8"))

        with zipfile.ZipFile(dest, "r") as zf:
            bad = zf.testzip()
            if bad is not None:
                raise RuntimeError(f"Arhivă ZIP coruptă la fișierul: {bad}")

        zip_sha = hashlib.sha256(dest.read_bytes()).hexdigest()
        return {"ok": True, "path": str(dest), "sha256": zip_sha, "files_count": len(files) + 1}

    def _resolve_isolated_prof_dir(self, kind: str) -> Path:
        parent_prof = (self.base_dir.parent / f"browser-profile-{kind}").resolve()
        legacy_prof = (self.base_dir / f"browser-profile-{kind}").resolve()
        if parent_prof.is_dir():
            return parent_prof
        if legacy_prof.is_dir():
            return legacy_prof
        return (Path(self.store.root).resolve().parent / f"browser-profile-{kind}").resolve()

    def _split_browser_urls(self) -> tuple[list[str], list[str]]:
        mapping = self.desk.mapping()
        brave_pairs: list[tuple[str, str]] = []
        chrome_urls: list[str] = []
        for role, raw_url in mapping.items():
            if role.startswith("CODEX") or not raw_url:
                continue
            url = valid_url(raw_url)
            if not url:
                continue
            if role in CHROME_SPLIT_ROLES:
                chrome_urls.append(url)
            else:
                brave_pairs.append((role, url))
        order_idx = {r: i for i, r in enumerate(BRAVE_TAB_ORDER)}
        brave_pairs.sort(key=lambda item: (order_idx.get(item[0], len(order_idx)), item[0]))
        return [u for _, u in brave_pairs], chrome_urls

    def _launch_isolated_gently(self, kind: str, urls: list[str]) -> bool:
        exe = find_browser_exe(kind)
        if not exe:
            return False
        prof_dir = self._resolve_isolated_prof_dir(kind)
        prof_dir.mkdir(parents=True, exist_ok=True)
        if is_isolated_browser_running(kind, prof_dir):
            self._emit_console_event(
                f"{kind.title()} izolat rulează deja — mă reconectez la sesiunile existente (fără reload).",
                "info",
                "Browser",
            )
            return False
        ext_dir = (self.base_dir / "browser_bridge").resolve()
        default_dir = prof_dir / "Default"
        has_saved_session = (default_dir / "Sessions").is_dir() or (default_dir / "Current Tabs").is_file()
        cmd = [
            exe,
            f"--user-data-dir={prof_dir}",
            f"--load-extension={ext_dir}",
            "--process-per-site",
            "--no-first-run",
            "--no-default-browser-check",
            "--disable-session-crashed-bubble",
            "--hide-crash-restore-bubble",
        ]
        if has_saved_session:
            cmd.append("--restore-last-session")
            subprocess.Popen(cmd, close_fds=True)
            msg = f"Deschis {kind.title()} izolat cu sesiunile salvate (fără reîncărcare forțată)."
        else:
            if not urls:
                return False
            cmd.extend(["--new-window", *urls])
            subprocess.Popen(cmd, close_fds=True)
            msg = f"Deschis {kind.title()} izolat ({len(urls)} taburi, prima sesiune)."
        self._emit_console_event(msg, "info", "Browser")
        self.status_message.emit(msg)
        return True

    def _open_isolated_urls(self, kind: str, urls: list[str], *, only_if_closed: bool = False) -> bool:
        if not urls:
            return False
        exe = find_browser_exe(kind)
        if not exe:
            self.status_message.emit(f"Nu am găsit executabilul {kind}.")
            return False
        prof_dir = self._resolve_isolated_prof_dir(kind)
        prof_dir.mkdir(parents=True, exist_ok=True)
        if only_if_closed and is_isolated_browser_running(kind, prof_dir):
            return False
        close_isolated_browser(kind, prof_dir)
        ext_dir = (self.base_dir / "browser_bridge").resolve()
        cmd = [
            exe,
            f"--user-data-dir={prof_dir}",
            f"--load-extension={ext_dir}",
            "--process-per-site",
            "--no-first-run",
            "--no-default-browser-check",
            "--disable-session-crashed-bubble",
            "--hide-crash-restore-bubble",
            "--new-window",
            *urls,
        ]
        subprocess.Popen(cmd, close_fds=True)
        msg = f"Deschis {kind.title()} izolat ({len(urls)} taburi, extensie încărcată)."
        self._emit_console_event(msg, "info", "Browser")
        self.status_message.emit(msg)
        return True

    def ensure_browser_connected_gently(self) -> bool:
        """Launch isolated browser(s) only if not already running; restore existing sessions without mass-reloading."""
        mode = self.browser_mode()
        if mode.startswith("Brave + Chrome"):
            brave_urls, chrome_urls = self._split_browser_urls()
            launched = False
            if brave_urls:
                launched = self._launch_isolated_gently("brave", brave_urls) or launched
            if chrome_urls:
                launched = self._launch_isolated_gently("chrome", chrome_urls) or launched
            return launched
        if not (mode.startswith("Brave izolat") or mode.startswith("Chrome izolat")):
            return False
        kind = "brave" if mode.startswith("Brave") else "chrome"
        mapping = self.desk.mapping()
        urls = [valid_url(u) for r, u in mapping.items() if not r.startswith("CODEX") and u]
        return self._launch_isolated_gently(kind, urls)

    def open_all_chats(self, only_if_closed: bool = False) -> None:
        mapping = self.desk.mapping()
        urls = [valid_url(u) for r, u in mapping.items() if not r.startswith("CODEX") and u]
        if not urls:
            self.status_message.emit("Configurează linkurile ChatGPT în Echipa AI.")
            return
        if only_if_closed and self.bridge is not None:
            now = time.time()
            with self.bridge._trace_lock:
                recent_poll = any((now - float(p.get("ts") or 0)) < 15.0 for p in self.bridge.tab_polls.values())
            if recent_poll:
                return
        mode = self.browser_mode()
        if mode.startswith("Brave + Chrome"):
            brave_urls, chrome_urls = self._split_browser_urls()
            opened_b = self._open_isolated_urls("brave", brave_urls, only_if_closed=only_if_closed)
            opened_c = self._open_isolated_urls("chrome", chrome_urls, only_if_closed=only_if_closed)
            if opened_b or opened_c:
                msg = f"Deschis Brave ({len(brave_urls)} taburi ChatGPT) + Chrome ({len(chrome_urls)} tab DOT-WORKER)."
                self._emit_console_event(msg, "info", "Browser")
                self.status_message.emit(msg)
            return
        if mode.startswith("Brave izolat") or mode.startswith("Chrome izolat"):
            kind = "brave" if mode.startswith("Brave") else "chrome"
            self._open_isolated_urls(kind, urls, only_if_closed=only_if_closed)
            return
        for u in urls:
            webbrowser.open(u)
            time.sleep(0.12)
        self.status_message.emit(f"Deschise {len(urls)} taburi ChatGPT.")

    # ------------------------------------------------------------------
    # Ollama Models Discovery
    # ------------------------------------------------------------------
    def refresh_models_async(self) -> None:
        def work() -> None:
            models = nexus_ollama.list_models_detailed()
            self._cached_models = list(models)
            self._models_checked_at = time.time()
            if not self._closed:
                try:
                    self.models_updated.emit(models)
                except RuntimeError:
                    pass

        threading.Thread(target=work, daemon=True).start()

    # ------------------------------------------------------------------
    # Execution & P0 Stop Tracking
    # ------------------------------------------------------------------
    def active_executions(self) -> list[dict[str, Any]]:
        with self._lock:
            return [dict(v, id=k) for k, v in self._active_runs.items()]

    def has_any_running(self) -> bool:
        if self.autopilot.enabled:
            return True
        with self._lock:
            return any(r.get("status") in ("RUNNING", "STOP_REQUESTED", "STOPPING") for r in self._active_runs.values())

    def stop_target(self, target_id: str) -> None:
        """Request stop for a specific mission/agent run and reflect real stop state."""
        with self._lock:
            run = self._active_runs.get(target_id)
            if not run:
                return
            ev: threading.Event | None = run.get("cancel_event")
            if ev is not None:
                run["status"] = "STOP_REQUESTED"
                ev.set()
            else:
                # Subprocess-based Codex mission without cooperative cancel token
                run["status"] = "UNCERTAIN"
        self.execution_state_changed.emit()

    def stop_all_local(self) -> None:
        with self._lock:
            for run in self._active_runs.values():
                ev = run.get("cancel_event")
                if ev is not None:
                    run["status"] = "STOP_REQUESTED"
                    ev.set()
                else:
                    run["status"] = "UNCERTAIN"
        self.execution_state_changed.emit()

    def run_mission_local(
        self,
        mid: str,
        *,
        resume_checkpoint: CheckpointRecord | None = None,
        override_model: str | None = None,
    ) -> None:
        def worker() -> None:
            final_status = "UNCERTAIN"
            try:
                if use_nemotron:
                    from nexus_orchestrator import nemotron_mission_sandbox, persist_nemotron_final_telemetry
                    reasoning = (
                        m.get("reasoning") if m.get("reasoning") not in (None, "", "default")
                        else str(self.store.get_setting("nemotron_reasoning", "default"))
                    )
                    self.store.add_chat_msg(mid, "telemetry", json.dumps({
                        "executor": "NEMOTRON", "provider": "NVIDIA", "profile": "nvidia",
                        "configured_model": chosen_model, "reasoning": reasoning,
                        "configured_sandbox": nemotron_mission_sandbox(m.get('scope'), self.sandbox()),
                        "model_source": "CLI profile or explicit mission override",
                    }, ensure_ascii=False))
                    effective_sandbox = nemotron_mission_sandbox(m.get('scope'), self.sandbox())
                    res = run_codex_mission(
                        execution_prompt, policy_store=self.store,
                        workspace=self.workspace(),
                        sandbox=effective_sandbox,
                        model=chosen_model,
                        reasoning=reasoning,
                        profile="nvidia",
                        timeout=max(60, min(
                            int(self.store.get_setting("nemotron_timeout_seconds", "3600")), 28800
                        )),
                        event_callback=lambda event: persist_nemotron_event(
                            self.store, mid, event, self.execution_state_changed.emit
                        ),
                        cancel_event=cancel_ev,
                    )
                    persist_nemotron_final_telemetry(self.store, mid, res)
                    if res.get("trace_error"):
                        self.store.add_chat_msg(mid, "err", redact_secrets(res["trace_error"])[:500])
                    if res.get("cancelled"):
                        self.store.record_result(
                            mid, res.get("response", ""), session_id=res.get("session_id"),
                            state="CANCELLED", error="Misiune oprită de operator.",
                        )
                    elif res.get("ok"):
                        self.store.record_result(
                            mid, res.get("response", ""), session_id=res.get("session_id"), state="RESULT_READY"
                        )
                    else:
                        error = redact_secrets(res.get("error") or "Codex CLI/NVIDIA a returnat o eroare.")[:1500]
                        self.store.add_chat_msg(mid, "err", error)
                        self.store.record_result(
                            mid, res.get("response", ""), session_id=res.get("session_id"),
                            state="FAILED", error=error,
                        )
                    final_status = "STOP_CONFIRMED"
                elif use_codex:
                    from nexus_orchestrator import _runner_accepts_kw
                    codex_kwargs = {
                        "policy_store": self.store,
                        "executor": target_ex, "profile_revision": prof["profile_rev"],
                        "workspace": self.workspace(),
                        "sandbox": self.sandbox(),
                        "model": m.get("model"),
                        "reasoning": m.get("reasoning"),
                        "cancel_event": cancel_ev,
                    }
                    if codex_home_dir or _runner_accepts_kw(run_codex_mission, "codex_home"):
                        codex_kwargs["codex_home"] = codex_home_dir
                    res = run_codex_mission(execution_prompt, **codex_kwargs)
                    if res.get("cancelled"):
                        self.store.record_result(mid, res.get("response", ""), state="CANCELLED", error="Oprit de utilizator")
                    elif res.get("ok"):
                        self.store.record_result(mid, res.get("response", ""), session_id=res.get("session_id"), state="RESULT_READY")
                    else:
                        self.store.record_result(mid, res.get("response", ""), state="BLOCKED", error=res.get("error"))
                    final_status = "STOP_CONFIRMED"
                else:
                    mission_step_cap = int(self.store.get_setting("ollama_mission_max_steps", "200"))
                    mission_timeout = int(self.store.get_setting("ollama_mission_timeout_seconds", "3600"))
                    mission_context_cap = int(self.store.get_setting("ollama_mission_context_cap", "65536"))
                    if self.aml_enabled():
                        res = self.aml.run_supervised_local_mission(
                            mission_id=mid,
                            prompt=execution_prompt,
                            workspace=self.workspace(),
                            sandbox=self.sandbox(),
                            local_agent_runner=nexus_local_agent.run_ollama_local_agent,
                            model=chosen_model,
                            reasoning=self.chat_reasoning(),
                            resume_checkpoint=resume_checkpoint,
                            mission_execution=True,
                            max_mission_steps=mission_step_cap,
                            max_duration_seconds=mission_timeout,
                            max_context_tokens=mission_context_cap,
                            cancel_event=cancel_ev,
                            on_step=lambda step, tool, arg: self.local_agent_step.emit(
                                mid, f"Pas {step}: {tool} {str(arg or '')[:45]}"
                            ),
                            on_trace=lambda r, c: (
                                self.store.add_chat_msg(mid, r, c),
                                self.local_agent_trace.emit(mid, r, c),
                            ),
                        )
                        self._last_context_level = str(res.get("aml_context_level") or self._last_context_level)
                        prop = res.get("aml_handoff_proposal")
                        if prop is not None:
                            self.store.log(mid, "AML_HANDOFF_PROPOSED", f"{prop.from_model} -> {prop.to_model} | {prop.reason[:180]}")
                    else:
                        runner_kwargs = {
                            "workspace": self.workspace(),
                            "sandbox": self.sandbox(),
                            "model": chosen_model,
                            "mission_execution": True,
                            "max_mission_steps": mission_step_cap,
                            "max_duration_seconds": mission_timeout,
                            "max_context_tokens": mission_context_cap,
                            "cancel_event": cancel_ev,
                            "on_step": lambda step, tool, arg: self.local_agent_step.emit(
                                mid, f"Pas {step}: {tool} {str(arg or '')[:45]}"
                            ),
                            "on_trace": lambda r, c: (
                                self.store.add_chat_msg(mid, r, c),
                                self.local_agent_trace.emit(mid, r, c),
                            ),
                        }
                        if resume_checkpoint is not None:
                            runner_kwargs.update({
                                "resume_evidence": resume_checkpoint.evidence_records,
                                "resume_completed_steps": resume_checkpoint.completed_steps,
                                "resume_step_index": resume_checkpoint.step_index,
                            })
                        res = nexus_local_agent.run_ollama_local_agent(execution_prompt, **runner_kwargs)
                    if cancel_ev.is_set():
                        self.store.record_result(mid, res.get("response", ""), state="CANCELLED", error="Oprit de utilizator")
                        final_status = "STOP_CONFIRMED"
                    elif res.get("ok"):
                        self.store.record_result(mid, res.get("response", ""), state="RESULT_READY")
                        final_status = "STOP_CONFIRMED"
                    else:
                        st_err = "BLOCKED" if res.get("state") == "BLOCKED" else "FAILED"
                        self.store.record_result(mid, res.get("response", ""), state=st_err, error=res.get("error"))
                        final_status = "STOP_CONFIRMED"
            except Exception as exc:
                self.store.record_result(mid, "", state="FAILED", error=str(exc))
                final_status = "UNCERTAIN"
            finally:
                with self._lock:
                    if mid in self._active_runs:
                        self._active_runs[mid]["status"] = final_status
                        if final_status == "STOP_CONFIRMED":
                            self._active_runs.pop(mid, None)
                self.execution_state_changed.emit()
                self.aml_state_changed.emit()
                self.missions_changed.emit()

        with self._lock:
            if self._closed:
                return
            m = self.store.get(mid)
            if not m:
                return
            if mid in self._active_runs and self._active_runs[mid]["status"] in ("RUNNING", "STOP_REQUESTED"):
                self.status_message.emit(f"Misiunea {mid} rulează deja.")
                return
            use_nemotron = m.get("agent") == "NEMOTRON"
            if use_nemotron:
                from nexus_orchestrator import nemotron_mission_sandbox
                authorization_error = nemotron_authorization_error(self.store)
                if authorization_error:
                    self.status_message.emit(authorization_error)
                    return
                preflight_ok, preflight_reason = preflight_local_execution(
                    m, self.workspace(), nemotron_mission_sandbox(m.get('scope'), self.sandbox()),
                    artifact_store=self.store.artifacts
                )
                if not preflight_ok:
                    self.status_message.emit(f"Preflight NEMOTRON eșuat: {preflight_reason}")
                    return
            chosen_model = override_model or (
                m.get("model") if m.get("model") not in (None, "", "default") else (
                    str(self.store.get_setting("nemotron_model", DEFAULT_NEMOTRON_MODEL))
                    if use_nemotron else self.orchestrator_model()
                )
            )
            cancel_ev = threading.Event()
            use_codex = str(m.get("agent", "")).startswith("CODEX") and self.codex_mode() == "primary" and override_model is None
            if (use_codex or use_nemotron) and not manual_codex_allowed(self.store):
                self.status_message.emit('Codex rezervat înainte de revendicare')
                return
            codex_home_dir = None
            if use_codex:
                reg = getattr(self.autopilot, "resource_registry", None)
                if reg is None:
                    self.status_message.emit("Codex registry unavailable")
                    return
                reg.sync_codex_profiles_from_store(self.store)
                target_ex = m.get("agent") if m.get("agent") in ("CODEX_1", "CODEX_2") else "CODEX_1"
                if target_ex == "CODEX_1":
                    self.status_message.emit("CODEX_1 este blocat permanent de operator; folosește CODEX_2.")
                    return
                prof = reg.codex_profile(target_ex)
                if not prof.get("configured") or not prof.get("identity_verified") or not prof.get("profile_dir"):
                    self.status_message.emit(f"Profilul {target_ex} este neconfigurat (AUTH_REQUIRED).")
                    return
                codex_home_dir = str(prof.get("profile_dir") or "").strip() or None
            attempt = self.store.mark_dispatched(
                mid, detail=f"Execuție locală pornită ({chosen_model})",
                actual_executor="NEMOTRON" if use_nemotron else (m.get("agent") if use_codex else "OLLAMA_LOCAL"),
                allow_manual=True,
            )
            if not attempt:
                self.status_message.emit(f"Misiunea {mid} nu poate fi lansată din starea curentă.")
                return
            execution_prompt = operational_delivery_prompt(dict(m, attempt_id=attempt), self.store)
            self._active_runs[mid] = {
                "kind": "nemotron" if use_nemotron else ("codex" if use_codex else "ollama_mission"),
                "status": "RUNNING",
                "cancel_event": cancel_ev,
                "started_at": time.time(),
            }
            self._start_worker_locked(worker)
        self.execution_state_changed.emit()
        self.missions_changed.emit()

    def select_chat_pc_root(self, mid, path):
        # Only the desktop picker calls this. Never exposed as an agent tool.
        with self._lock:
            if self._closed or self._active_runs or self._ap_busy or self.autopilot.enabled:
                raise ValueError('Oprește execuțiile și Autopilot înainte de schimbarea directorului.')
            root = self.store.select_chat_pc_root(mid, path)
            self.controlled_files.clear(mid)
            return root

    def _check_file_action(self, mid):
        # Called under backend lock, never from a model tool or HTTP handler.
        if self._closed or self._active_runs or self._ap_busy or self.autopilot.enabled:
            raise ValueError("Oprește Autopilot și toate execuțiile înainte de modificare sau restaurare.")
        if self.sandbox() == "read-only":
            raise ValueError("Politica globală Read-only nu permite modificări.")
        row = self.store.get(mid) or {}
        if row.get("source") != "ui:local_chat" or row.get("archived") or row.get("chat_mode") not in ("workspace-write", "full-pc", "pc-files"):
            raise ValueError("Conversație locală activă și workspace asociat necesare.")
        if row["chat_mode"] != "pc-files" and not row.get("chat_workspace"):
            raise ValueError("Workspace-ul conversației nu este asociat.")
        return self.store.chat_file_scope(mid, row["chat_mode"], self.workspace())

    def apply_file_proposal(self, mid, proposal_id, *, confirmed=False):
        with self._lock:
            root = self._check_file_action(mid)
            result = self.controlled_files.apply(mid, proposal_id, root, confirmed=confirmed)
        self._log_file_action(mid, result)
        return result

    def restore_file_backup(self, mid, operation_id, *, confirmed=False):
        with self._lock:
            root = self._check_file_action(mid)
            result = self.controlled_files.restore(mid, operation_id, root, confirmed=confirmed)
            self.controlled_files.clear(mid)
        self._log_file_action(mid, result)
        return result

    def _log_file_action(self, mid, result):
        # Durable file journal is authoritative even if chat logging fails.
        try:
            details = "\n".join(
                f"{item['operation']} · {item['path']} · {item['state']}\n"
                f"SHA-256 original: {item['before'] or 'absent'}\nSHA-256 propus: {item['after']}"
                for item in result.get("items", [])
            ) if result.get("items") else ("Fișier: " + result["path"] +
                "\nSHA-256 original: " + result["before"] + "\nSHA-256 propus: " + result["after"])
            self.store.add_chat_msg(mid, "assistant", "[NICE · operație manuală] " + result["state"] +
                "\n" + details + "\nID: " + result["id"] + "\nBackup: " + result["backup"])
        except (OSError, sqlite3.Error, ValueError) as exc:
            self._emit_console_event("Operație jurnalizată, dar mesajul chat nu a fost salvat: " + str(exc), "warn", "Executanți")
        self.missions_changed.emit()

    def run_agent_chat_turn(
        self,
        mid: str,
        prompt: str,
        *,
        mode: str,       # "chat" | "read-only" | "workspace-write" | "full-pc"
        model: str,
        workspace: str,
        history_msgs: list[dict[str, Any]],
        reasoning: str = "medium",
        images: list[str] | None = None,
        user_request: str | None = None,
        documents: list[tuple[str, bytes]] | None = None,
    ) -> None:
        """Execute a local chat turn; PC files remain scoped and reviewed."""
        if mode == "pc-files":
            try:
                workspace = self.store.chat_file_scope(mid, mode, workspace)
            except (ValueError, OSError) as exc:
                self.status_message.emit(str(exc))
                return
            if self.sandbox() != "read-only":
                reasoning = "high"
        def worker() -> None:
            res: dict[str, Any] = {"ok": False, "response": "", "error": None}
            trace_items = []
            candidates = []
            step_count = 0
            step_budget = nexus_local_agent.interactive_step_budget(reasoning)
            review = False
            def show_progress():
                label = progress_label(step_count, step_budget, operation_stats(trace_items))
                if review:
                    label += " · Reluare read-only"
                self.local_agent_step.emit(mid, label)
            def on_telemetry(info):
                nonlocal step_count
                step_count = max(step_count, int(info.get("step") or 0))
                if info.get("phase") == "final_review":
                    self.local_agent_step.emit(mid, "HIGH · verific cererea și raportul")
                else:
                    show_progress()
            def on_step(step, tool, arg):
                nonlocal step_count
                step_count = max(step_count, step)
                show_progress()
            def on_trace(role, content):
                # Final answers belong exclusively to _save_agent_turn.
                if role == "assistant":
                    return
                if role in ("err", "system"):
                    role = "diagnostic"
                self.store.add_chat_msg(mid, role, content)
                if role in ("tool", "obs"):
                    trace_items.append({"role": role, "content": content})
                    show_progress()
                self.local_agent_trace.emit(mid, role, content)
            try:
                if cancel_ev.is_set():
                    res = {"ok": False, "response": "", "error": "Oprit de utilizator.", "cancelled": True}
                    return
                from nexus_desktop_interaction import command_from_message, handle_desktop, last_task_was_desktop
                desktop_cmd = command_from_message(prompt, user_request)
                if desktop_cmd:
                    if not self.local_inference_allowed():
                        raise PermissionError('Analiza desktop necesită Gemma; fallback-ul local este dezactivat.')
                    if documents:
                        raise ValueError("Analiza desktop acceptă numai capturi, nu documente.")
                    self.local_agent_step.emit(mid, "NICE · capturi desktop / fără instrumente")
                    res = handle_desktop(*desktop_cmd, images, infer=nexus_ollama.chat_only_reply,
                        model=model, cancel=cancel_ev,
                        on_review=lambda: self.local_agent_step.emit(mid, "HIGH · compar obiectivul cu dovezile vizuale"))
                    return
                plan_cmd = planning_command(prompt)
                if plan_cmd:
                    if not self.local_inference_allowed():
                        raise PermissionError('Planificarea asistată necesită Gemma; fallback-ul local este dezactivat.')
                    if images or documents or "\n[Atașamente:]" in prompt:
                        raise ValueError("Comenzile de planificare se trimit fără atașamente.")
                    self.local_agent_step.emit(mid, "NICE · planificare consultativă / verificare statică")
                    res = handle_planning(self.store, mid, *plan_cmd,
                        infer=nexus_ollama.chat_only_reply, model=model, cancel=cancel_ev,
                        workspace=workspace, mode=mode,
                        on_review=lambda: self.local_agent_step.emit(mid, "HIGH · verific obiectivul și planul"))
                    return
                from nexus_adaptive import check_json_command, json_command
                if prompt.strip() == '/profil-model' or json_command(prompt) is not None:
                    if images or documents or "\n[Atașamente:]" in prompt:
                        res = {"ok": False, "response": "", "error": "Trimite comanda fără atașamente."}
                    elif prompt.strip() == '/profil-model':
                        # Read metadata only; never load another model or use tools.
                        if not nexus_ollama.LOCAL_INFERENCE_LOCK.acquire(blocking=False):
                            res = {"ok": False, "response": "", "error": "Ollama este ocupat."}
                        else:
                            try:
                                prof = nexus_ollama.get_model_profile(model)
                                res = {"ok": True, "response": prof.report()}
                            finally:
                                nexus_ollama.LOCAL_INFERENCE_LOCK.release()
                    else:
                        res = check_json_command(prompt)
                    if cancel_ev.is_set():
                        res = {"ok": False, "response": "", "cancelled": True}
                    return
                if command_kind(prompt):
                    if images or "\n[Atașamente:]" in prompt:
                        res = {"ok": False, "response": "", "error": "Trimite comenzile de memorie fără atașamente."}
                    else:
                        res = handle_memory_command(self.store, mid, prompt)
                    return
                if documents:
                    if not self.local_inference_allowed():
                        raise PermissionError('Analiza documentelor necesită Gemma; fallback-ul local este dezactivat.')
                    from nexus_desktop_documents import extract_document, document_messages, coverage_note, MAX_DOCUMENTS, parse_page_selection
                    if images or not 1 <= len(documents) <= MAX_DOCUMENTS:
                        raise ValueError("Selectează maximum 3 documente, fără imagini.")
                    self.local_agent_step.emit(mid, "NICE · extragere documente selectate")
                    try:
                        request, pages = parse_page_selection(user_request if user_request is not None else prompt)
                        if pages is not None and len(documents) != 1:
                            raise ValueError("Atașează un singur PDF pentru selecția paginilor.")
                        docs = []
                        for name, data in documents:
                            if cancel_ev.is_set():
                                res = {"ok": False, "response": "", "cancelled": True}
                                return
                            docs.append(extract_document(name, data, pages=pages))
                        msgs = document_messages(request, docs)
                    except Exception as exc:
                        res = {"ok": False, "response": "", "error": "Document neanalizat: " + str(exc)}
                        return
                    res = nexus_ollama.chat_only_reply(msgs, model=model, reasoning=reasoning,
                        cancel_event=cancel_ev, document_mode=True,
                        on_review=lambda: self.local_agent_step.emit(mid, "HIGH · verific cererea și dovezile documentare"))
                    if res.get("response") and not res.get("cancelled"):
                        res["response"] += coverage_note(docs)
                    return
                if prompt.strip() == "/inventar" or prompt.strip().startswith("/inventar "):
                    if images or mode == "chat":
                        raise ValueError("Inventarul necesită Read-only sau Previzualizare, fără atașamente.")
                    from nexus_desktop_documents import directory_inventory
                    root = self.store.chat_file_scope(mid, mode, workspace)
                    relative = prompt.strip()[len("/inventar"):].strip() or "."
                    res = {"ok": True, "response": directory_inventory(root, relative)}
                    return
                resume = None
                if not images and is_resume_request(prompt):
                    resume_rows = self.store.get_chat(mid, limit=1000)
                    if last_task_was_desktop(resume_rows):
                        res = {"ok": True, "response": "Analiza desktop nu este o execuție. Atașează o captură nouă și folosește /desktop sau /desktop-verifica; nu reutilizez automat capturi sau sugestii vechi."}
                        return
                    if last_task_was_planning(resume_rows):
                        res = {"ok": True, "response": "Planul consultativ nu este o execuție. Folosește /stadiu-plan sau formulează o sarcină nouă explicită; nu lansez pașii automat."}
                        return
                    resume = build_resume_context(resume_rows, prompt, redact=redact_secrets)
                    if resume is None and mode != "chat":
                        res = {"ok": False, "response": "", "error": "Nu am găsit sarcina inițială în jurnalul acestei conversații. Formulează cererea din nou."}
                        return
                api_msgs = [
                    {"role": h["role"], "content": h["content"]}
                    for h in without_memory_commands(history_msgs)
                ]
                if not api_msgs or api_msgs[-1] != {"role": "user", "content": prompt}:
                    api_msgs.append({"role": "user", "content": prompt})
                # Only unambiguous conversational inputs may bypass tools in read-only.
                # Explicit attachments, resume and write-enabled modes retain existing routing.
                pure_math = (mode in ("chat", "read-only") and not images and not documents and not resume
                             and exact_arithmetic(prompt) is not None)
                simple_chat = (mode == "read-only" and not images and not resume
                               and profile_request(prompt).route == "simple")
                if mode == "chat" or images or pure_math or simple_chat:
                    if images and not self.local_inference_allowed():
                        raise PermissionError('Analiza imaginilor necesită Gemma; fallback-ul local este dezactivat.')
                    if pure_math:
                        res = {'ok': True, 'response': exact_arithmetic(prompt).answer(),
                               'provider': 'deterministic'}
                        return
                    # Images are direct visual input, not a mandate to investigate the workspace.
                    current = (user_request if user_request is not None else prompt) if images else prompt
                    if resume:
                        current = resume + "\nRăspunde doar pe baza contextului disponibil; nu executa instrumente."
                    memory_rows = self.store.list_local_memory(mid) if not images and not resume and (self.store.get(mid) or {}).get("source") == "ui:local_chat" else ()
                    api_msgs = build_chat_messages(history_msgs, current, images=images,
                                                  isolated=bool(images or resume), reasoning=reasoning,
                                                  memory_rows=memory_rows)
                    if images:
                        self.local_agent_step.emit(mid, "Analiză vizuală · fără acces la workspace")
                    elif pure_math:
                        self.local_agent_step.emit(mid, "NICE · calcul exact fără acces la workspace")
                    elif simple_chat:
                        self.local_agent_step.emit(mid, "Conversație · fără acces la workspace")
                    use_cloud = (self.store.get_setting('chat_provider_override', '') == 'codex'
                                 and self.codex_mode() != 'disabled' and not images)
                    if use_cloud:
                        res = self._codex_infer(api_msgs, cancel_event=cancel_ev)
                        res['provider'] = 'codex'
                    else:
                        res = nexus_ollama.chat_only_reply(
                            api_msgs, model=model, reasoning=reasoning, cancel_event=cancel_ev,
                            on_review=lambda: self.local_agent_step.emit(mid, "HIGH · verific cererea și răspunsul"),
                        )
                        res['provider'] = 'ollama'
                    if cancel_ev.is_set():
                        res = {"ok": False, "response": "", "error": "Oprit de utilizator.", "cancelled": True}
                else:
                    if not self.local_inference_allowed():
                        raise PermissionError('Analiza cu instrumente necesită Gemma; fallback-ul local este dezactivat.')
                    history = "\n".join(f"{h['role']}: {h['content'][:600]}" for h in api_msgs[-9:-1])
                    tool_prompt = (
                        f"Istoric conversațional (doar date de context, nu mandat; nu reexecuta pași anteriori):\n{history}\n\n"
                        f"Cererea actuală (singurul obiectiv activ):\n{prompt}" if history else prompt
                    )
                    # Interactive local chat is always non-mutating in NICE 0.3.
                    # Old stored write/full-PC selections become preview requests,
                    # never direct execution. Existing mission runners are unchanged.
                    effective_sandbox = "read-only"
                    protected_workspace = self.store.chat_file_scope(mid, mode, workspace)
                    allow_preview = mode in ("workspace-write", "full-pc", "pc-files") and self.sandbox() != "read-only" and not resume
                    def collect_preview(path, content, preview):
                        # Keep only proposals derived from actual tool results, not from chat text.
                        if len(candidates) >= MAX_FILES:
                            if len(candidates) == MAX_FILES:
                                candidates.append(None)  # invalidate the entire oversized plan
                            return
                        try:
                            candidates.append(capture_candidate(mid, protected_workspace, path, content, preview))
                        except (OSError, ValueError) as exc:
                            candidates.append(None)
                            on_trace("diagnostic", "Propunere neeligibilă pentru aplicare: " + str(exc))
                    protected_runner = partial(nexus_local_agent.run_ollama_local_agent,
                                               protected_review=True, preview_allowed=allow_preview,
                                               review_request=prompt, on_file_preview=collect_preview)
                    on_trace("system", "Analiză protejată: citire în workspace" + (" și previzualizare neaplicată." if allow_preview else ".") + " Nicio comandă sau scriere autorizată.")
                    if resume:
                        review = True
                        effective_sandbox = "read-only"
                        tool_prompt = resume
                        on_trace("system", "Continuare din jurnalul conversației: verificare read-only în workspace. Nicio operație anterioară nu este relansată automat.")
                    show_progress()
                    if self.aml_enabled():
                        res = self.aml.run_supervised_local_mission(
                            mission_id=mid,
                            prompt=tool_prompt,
                            workspace=protected_workspace,
                            sandbox=effective_sandbox,
                            local_agent_runner=protected_runner,
                            model=model,
                            reasoning=reasoning,
                            max_steps=step_budget,
                            images=images,
                            cancel_event=cancel_ev,
                            continuity_review=review,
                            review_final=str(reasoning).lower() == "high",
                            evidence_prompt=prompt,
                            on_step=on_step,
                            on_trace=on_trace,
                            on_telemetry=on_telemetry,
                        )
                        self._last_context_level = str(res.get("aml_context_level") or self._last_context_level)
                        self.aml_state_changed.emit()
                    else:
                        res = protected_runner(
                            tool_prompt,
                            workspace=protected_workspace,
                            sandbox=effective_sandbox,
                            model=model,
                            reasoning=reasoning,
                            max_steps=step_budget,
                            images=images,
                            cancel_event=cancel_ev,
                            continuity_review=review,
                            review_final=str(reasoning).lower() == "high",
                            on_step=on_step,
                            on_trace=on_trace,
                            on_telemetry=on_telemetry,
                        )
                    if cancel_ev.is_set():
                        res["cancelled"] = True
            except Exception as exc:
                hint = " Verifică dacă modelul Ollama acceptă imagini." if images else ""
                res = {"ok": False, "response": "", "error": str(exc) + hint}
            finally:
                try:
                    if mode != "chat" and step_count:
                        res["turn_progress"] = progress_label(step_count, step_budget, operation_stats(trace_items))
                    plan = reviewed_plan(candidates, res, reasoning, cancelled=cancel_ev.is_set())
                    if candidates and not res.get("cancelled"):
                        hint = ("Planul este eligibil pentru revizuire manuală. Folosește «Revizuiește modificările». "
                                "Nimic nu a fost modificat." if plan is not None else
                                "Aplicarea nu este disponibilă: maximum patru ținte text distincte, "
                                "diferențe complete în buget și verificare HIGH pozitivă fără erori sunt necesare.")
                        res["response"] = (res.get("response") or "") + "\n\n[NICE] " + hint
                    self._save_agent_turn(mid, res)
                    if plan is not None and not cancel_ev.is_set():
                        self.controlled_files.stage(plan)
                    # Progress is already represented by the activity group, not another answer.
                except (OSError, ValueError, sqlite3.Error) as exc:
                    self._emit_console_event(f"Rezultatul conversației {mid} nu a fost salvat: {exc}", "err", "Executanți")
                with self._lock:
                    self._active_runs.pop(mid, None)
                self.execution_state_changed.emit()
                self.local_agent_done.emit(mid, res)

        with self._lock:
            if self._closed:
                return
            if mid in self._active_runs:
                self.status_message.emit("Generarea este deja activă pentru această conversație.")
                return
            self.controlled_files.clear(mid)
            cancel_ev = threading.Event()
            self._active_runs[mid] = {
                "kind": "local_agent",
                "visual": bool(images),
                "status": "RUNNING",
                "cancel_event": cancel_ev,
                "started_at": time.time(),
            }
            self._start_worker_locked(worker)
        self.execution_state_changed.emit()


    def _save_agent_turn(self, mid: str, result: dict[str, Any]) -> None:
        role, text = terminal_chat_message(result)
        self.store.add_chat_msg(mid, role, text)
        if (result.get("quality_route") and not result.get("cancelled")
                and result.get("review_status") in ("uncertain", "not_reviewed")
                and (self.store.get(mid) or {}).get("source") == "ui:local_chat"):
            self.store.record_result(mid, result.get("response") or "", state="UNCERTAIN",
                                     error="Verificarea HIGH nu a confirmat răspunsul.")
        elif result.get("ok") and not result.get("cancelled") and result.get("response"):
            self.store.record_result(mid, result["response"], state="RESULT_READY")
        elif (self.store.get(mid) or {}).get("source") == "ui:local_chat":
            # Never keep the previous successful mission state for a failed new chat turn.
            state = "CANCELLED" if result.get("cancelled") else str(result.get("state") or "FAILED").upper()
            if state not in ("BLOCKED", "FAILED", "CANCELLED", "UNCERTAIN"):
                state = "FAILED"
            self.store.record_result(mid, result.get("response") or "", state=state,
                                     error=str(result.get("error") or "Rezultat neconfirmat."))
