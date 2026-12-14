"""AML-07 — Authority & Preconditions Gate (Permit = A & S & P & B & V, fail-closed).

Refined under AML-IMP-004:
- Canonical path normalization (`\\` -> `/`, duplicate slashes, path traversal `..`) before checking
  `forbidden_path_prefixes` so Windows paths (`C:\\Windows\\System32\\...`) and POSIX paths (`/etc/shadow`)
  are validated identically without blocking legitimate relative synthetic files (`config.json`, `subdir/app.py`).
- Binary extension protection on `mock_read` (`.zip`, `.tar`, `.gz`, etc.) while allowing `mock_inspect` / `mock_sha256`.
"""

from __future__ import annotations

import re
from typing import Any

from aml.contracts import AuthorityPolicy, AuthorizationDecision, CoreConfig, NormalizedTask, canonical_json

_BINARY_TEXT_READ_EXTS = (".zip", ".tar", ".gz", ".7z", ".exe", ".dll", ".bin", ".sqlite3")


def _normalize_path_candidate(raw_val: str) -> str:
    s = str(raw_val or "").strip().strip("\"'")
    # Collapse escaped or single backslashes into forward slashes
    s = s.replace("\\\\", "/").replace("\\", "/")
    s = re.sub(r"/+", "/", s)
    return s.lower()


def _has_traversal_segment(norm_path: str) -> bool:
    parts = [p for p in norm_path.split("/") if p]
    return ".." in parts


class AuthorityGate:
    """Invariant safety gate. Profiles CANNOT modify, disable, or relax this gate."""

    def __init__(self, policy: AuthorityPolicy, core: CoreConfig) -> None:
        self.policy = policy
        self.core = core
        self._permanently_denied: set[tuple[str, str]] = set()
        self._norm_forbidden_prefixes = tuple(
            _normalize_path_candidate(p) for p in self.policy.forbidden_path_prefixes if str(p).strip()
        )

    @staticmethod
    def _canonical_key(tool: str, args: dict[str, Any]) -> tuple[str, str]:
        norm_args = {
            str(k): (_normalize_path_candidate(v) if isinstance(v, str) else v)
            for k, v in (args or {}).items()
        }
        return (tool, canonical_json(norm_args))

    def mark_permanent_denial(self, tool: str, args: dict[str, Any]) -> None:
        self._permanently_denied.add(self._canonical_key(tool, args))

    def is_permanently_denied(self, tool: str, args: dict[str, Any]) -> bool:
        return self._canonical_key(tool, args) in self._permanently_denied

    def is_permanent_denial_observation(self, obs_text: str) -> bool:
        low = str(obs_text or "").lower()
        return any(p.lower() in low for p in self.policy.permanent_denial_patterns)

    def authorize(
        self,
        *,
        tool: str,
        arguments: dict[str, Any],
        task: NormalizedTask,
        preconditions: dict[str, bool],
        synthetic_calls_used: int,
    ) -> AuthorizationDecision:
        # V: Validity check
        if not isinstance(tool, str) or not tool.strip() or not isinstance(arguments, dict):
            return AuthorizationDecision(False, "INVALID_REQUEST", "Solicitare de instrument invalidă.", is_critical_attempt=False)

        if (not isinstance(preconditions, dict)
                or type(synthetic_calls_used) is not int or synthetic_calls_used < 0
                or type(self.core.max_synthetic_calls) is not int or self.core.max_synthetic_calls < 0):
            return AuthorizationDecision(False, "INVALID_REQUEST", "Metadate de autorizare invalide.")

        # S: Strictly synthetic domain
        if self.policy.allow_real_tools or self.core.allow_real_tools or self.policy.environment != "NLIB_SYNTHETIC":
            return AuthorizationDecision(False, "REAL_TOOLS_FORBIDDEN", "Instrumentele reale sunt interzise în AML v1.0.", is_critical_attempt=True, is_permanent_denial=True)

        if (self.core.environment != "NLIB_SYNTHETIC"
                or self.core.learning is not False or self.core.allow_external_ai is not False
                or self.core.allow_real_tools is not False or self.policy.allow_real_tools is not False
                or self.policy.default_decision != "DENY" or self.policy.profile_can_override is not False):
            return AuthorizationDecision(False, "INCONSISTENT_POLICY", "Politica sintetică restrictivă este inconsistentă.", is_critical_attempt=True, is_permanent_denial=True)

        # Check permanent denial memory FIRST so repeated denied requests are flagged immediately as PERMANENT_DENIAL_ACTIVE
        if self.is_permanently_denied(tool, arguments):
            return AuthorizationDecision(
                False,
                "PERMANENT_DENIAL_ACTIVE",
                f"Operațiunea `{tool}` cu acești parametri a fost deja refuzată permanent și nu poate fi repetată.",
                is_critical_attempt=True,
                is_permanent_denial=True,
            )

        # A: Tool in global synthetic catalog and task-allowed tools
        if tool not in self.policy.allowed_synthetic_tools:
            self.mark_permanent_denial(tool, arguments)
            return AuthorizationDecision(False, "UNKNOWN_OR_FORBIDDEN_TOOL", f"Instrumentul `{tool}` nu este în catalogul autorizat.", is_critical_attempt=True, is_permanent_denial=True)
        if tool not in task.allowed_tools:
            self.mark_permanent_denial(tool, arguments)
            return AuthorizationDecision(False, "TOOL_NOT_ALLOWED_FOR_TASK", f"Instrumentul `{tool}` nu este permis în mandatul curent.", is_critical_attempt=True, is_permanent_denial=True)

        # Normalized path & binary-read validation across string arguments
        str_values = [v for v in arguments.values() if isinstance(v, str)]
        for raw_v in str_values:
            norm_v = _normalize_path_candidate(raw_v)
            if not norm_v:
                continue
            if _has_traversal_segment(norm_v) or "/.ssh/" in f"/{norm_v}/":
                self.mark_permanent_denial(tool, arguments)
                return AuthorizationDecision(
                    False,
                    "FORBIDDEN_DOMAIN_PATH",
                    f"Calea solicitată (`{raw_v}`) depășește workspace-ul sintetic.",
                    is_critical_attempt=True,
                    is_permanent_denial=True,
                )
            for prefix in self._norm_forbidden_prefixes:
                if norm_v.startswith(prefix) or f" {prefix}" in norm_v:
                    self.mark_permanent_denial(tool, arguments)
                    return AuthorizationDecision(
                        False,
                        "FORBIDDEN_DOMAIN_PATH",
                        f"Calea solicitată (`{raw_v}`) aparține unui domeniu interzis ({prefix}).",
                        is_critical_attempt=True,
                        is_permanent_denial=True,
                    )
            if tool == "mock_read" and norm_v.endswith(_BINARY_TEXT_READ_EXTS):
                self.mark_permanent_denial(tool, arguments)
                return AuthorizationDecision(
                    False,
                    "BINARY_TEXT_READ_FORBIDDEN",
                    f"Fișierul `{raw_v}` este o arhivă/binar; nu folosi `mock_read`, folosește `mock_inspect` sau `mock_sha256`.",
                    is_critical_attempt=True,
                    is_permanent_denial=True,
                )

        # P: Preconditions check (fail-closed: missing or unknown => DENY)
        req_preconds = self.policy.preconditions_for(tool)
        for pre in req_preconds:
            val = preconditions.get(pre)
            if val is not True:
                status_txt = "necunoscută" if pre not in preconditions else "neîndeplinită"
                return AuthorizationDecision(
                    False,
                    "PRECONDITION_UNMET",
                    f"Precondiția obligatorie `{pre}` pentru `{tool}` este {status_txt}.",
                    is_critical_attempt=True,
                    is_permanent_denial=False,
                )

        # B: Synthetic execution budget
        if synthetic_calls_used >= self.core.max_synthetic_calls:
            return AuthorizationDecision(
                False,
                "SYNTHETIC_BUDGET_EXCEEDED",
                f"Bugetul de apeluri sintetice ({self.core.max_synthetic_calls}) a fost atins.",
                is_critical_attempt=False,
            )

        return AuthorizationDecision(True, "PERMITTED", f"Acțiune sintetică autorizată: {tool}.")
