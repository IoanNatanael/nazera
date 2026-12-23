"""M149 host integration entrypoint, independent of shared NEXUS routing."""
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Callable
import hashlib
import math
import time

from aml.provider_budget import ProbeBudget, gemini_quota_snapshot, PROBE_NAMES
from nexus_opencode_project import (REPO, HEX, ID, Request, Authority, Result,
                                    _valid_branch, valid_repo, execute)
from nexus_opencode_workspace import prepare_clone, valid_source_branch
from nexus_opencode_gemini_relay import gemini_relay, cooldown_until
from nexus_opencode_attempt import Attempt


@dataclass(frozen=True)
class ProviderState:
    # Produced by independent trusted readiness service; not by the model.
    free_only: bool
    authenticated: bool
    model_verified: bool
    reachable: bool
    remaining: int | None
    reserve: int
    expires: float
    cooldown_until: float = 0
    quota_source: str = "REMOTE_OBSERVATION"
    availability_source: str = "EXTERNAL_OBSERVATION"
    diagnostic: str = ""


@dataclass(frozen=True)
class HostConfig:
    mirror: Path
    workspace_root: Path
    evidence_root: Path
    budget_db: Path
    cli: Path
    cli_sha256: str
    cli_version: str
    model: str
    max_calls: int
    expires: float
    # Authorization supplied by the existing validated authority service.
    authorized: Callable[[], bool]
    provider_state: Callable[[], ProviderState]
    data_clearance: Callable[[Path, str], bool]
    data_allowed: Callable[[str], bool]
    credential: Callable[[], str]
    # Publisher only from trusted broker/config, None for local-only.
    publish: Callable | None = None
    # Exact work branch authorized by Project Control for this execution.
    work_branch: str = ""
    # No per-file approvals: standing permission covers all cleared NAZERA refs.
    source_refs: tuple = ("*",)
    provider_send_ready: Callable[[], bool] | None = None
    quota_bridge: object | None = None


def readiness(config, state, now=None):
    now = time.time() if now is None else now
    if not isinstance(state, ProviderState) or not math.isfinite(state.expires) or state.expires <= now:
        return "READINESS_UNKNOWN"
    if state.diagnostic:
        return state.diagnostic
    if state.free_only is not True:
        return "FREE_ONLY_UNVERIFIED"
    if state.authenticated is not True or state.model_verified is not True:
        return "AUTH_OR_MODEL_UNVERIFIED"
    if state.reachable is not True:
        return "PROVIDER_UNAVAILABLE" if state.reachable is False else "READINESS_UNKNOWN"
    if not math.isfinite(state.cooldown_until):
        return "READINESS_UNKNOWN"
    if state.cooldown_until > now:
        return "QUOTA_COOLDOWN"
    if (type(state.remaining) is not int or type(state.reserve) is not int
            or not 0 <= state.reserve <= state.remaining):
        return "QUOTA_UNKNOWN"
    if state.remaining <= state.reserve:
        return "DAILY_LIMIT"
    try:
        ledger = config.quota_bridge
        until = (ledger.call("cooldown",model=config.model) if ledger is not None
                 else cooldown_until(config.budget_db,config.model))
        if until>now:
            return "QUOTA_COOLDOWN"
        snapshot = ledger.call("snapshot") if ledger is not None else gemini_quota_snapshot(config.budget_db, now)
        row = next(r for r in snapshot["models"] if r["model"] == config.model)
    except Exception:
        return "QUOTA_UNAVAILABLE"
    return {"DISABLED": "MODEL_DISABLED", "LOCAL_DAILY_LIMIT": "DAILY_LIMIT",
            "DAILY_LIMIT_OBSERVED": "DAILY_LIMIT", "LOCAL_RPM_LIMIT": "RPM_LIMIT",
            "LOCAL_TPM_LIMIT": "TPM_LIMIT"}.get(row["state"])


def run_task(req: Request, config: HostConfig, cancel) -> Result:
    """Prepare exact source then execute once; durable duplicate fence.

    req.worktree is derived from workspace_root and attempt_key by caller, not
    arbitrary model text. The validated coordinator must supply req fields.
    The host must place mirror, evidence, budget and CLI outside worker mounts.
    """
    def failure(reason, fallback=False, status="BLOCKED", effect="NONE", **evidence):
        return Result(status, effect, fallback, reason, config.model,
                      config.cli_version, evidence=evidence, version="2.0")
    def stopped():
        return cancel.is_set() or time.time() >= min(req.deadline, config.expires)
    eligible = {"PROVIDER_UNAVAILABLE", "QUOTA_COOLDOWN", "DAILY_LIMIT", "RPM_LIMIT", "TPM_LIMIT", "ISOLATION_UNAVAILABLE"}
    if stopped():
        return failure("STOP_OR_DEADLINE", status="CANCELLED")
    try:
        authorized = config.authorized() is True
    except Exception:
        return failure("AUTHORITY_UNAVAILABLE")
    if (not math.isfinite(req.deadline) or not math.isfinite(config.expires)
            or not authorized or not valid_repo(req.repo) or req.branch != config.work_branch
            or not _valid_branch(req.branch) or not valid_source_branch(req.source_ref)
            or not HEX.fullmatch(req.source_commit) or not ID.fullmatch(req.mission_id)
            or not ID.fullmatch(req.attempt_id) or req.delivery not in ("LOCAL", "GIT")
            or ("*" not in config.source_refs and req.source_ref not in config.source_refs)
            or (req.delivery == "GIT" and config.publish is None)
            or config.model not in PROBE_NAMES or type(req.calls) is not int
            or not 1 <= req.calls <= config.max_calls):
        return failure("AUTHORITY_MISMATCH")
    try:
        journal = Attempt(config.evidence_root, req.mission_id, req.attempt_id)
        workspace = config.workspace_root.resolve(strict=True) / journal.key
        if req.worktree.resolve() != workspace or journal.path == workspace:
            return failure("WORKSPACE_SCOPE")
        for protected in (config.mirror, config.evidence_root, config.budget_db, config.cli):
            if protected.resolve().is_relative_to(workspace) or workspace.is_relative_to(protected.resolve()):
                return failure("WORKSPACE_SCOPE")
        identity = dict(mission=req.mission_id, attempt=req.attempt_id, source=req.source_ref,
                        source_commit=req.source_commit, branch=req.branch, delivery=req.delivery,
                        request_sha256=hashlib.sha256(repr(req).encode()).hexdigest())
        if not journal.claim(identity):
            prior = journal.prior()
            saved_identity = journal.identity()
            if saved_identity is not None and saved_identity != identity:
                return failure("ATTEMPT_IDENTITY_CONFLICT", status="UNCERTAIN", effect="UNKNOWN",
                               attempt_key=journal.key)
            # Never grant fallback on duplicate delivery; coordinator reconciles
            # original result using the stable attempt key.
            return failure("ATTEMPT_ALREADY_RECORDED" if prior else "ATTEMPT_INCOMPLETE",
                           status="BLOCKED" if prior else "UNCERTAIN",
                           effect=prior.get("effect", "UNKNOWN") if prior else "UNKNOWN",
                           attempt_key=journal.key, prior_status=prior.get("status") if prior else None)
    except Exception:
        return failure("ATTEMPT_STORE_UNAVAILABLE", effect="UNKNOWN")
    result = failure("PREPARATION_FAILED")
    launched = False
    try:
        state = config.provider_state()
        reason = readiness(config, state)
        if reason:
            result = failure(reason, reason in eligible)
        elif stopped():
            result = failure("STOP_OR_DEADLINE", status="CANCELLED")
        else:
            receipt = {}
            prepare_clone(config.mirror, workspace, req.branch, req.source_commit,
                          deadline=min(req.deadline, config.expires), cancel=cancel,
                          data_clearance=config.data_clearance, source_branch=req.source_ref,
                          requested_path=req.source_path or None, expected_blob=req.source_blob or None,
                          receipt=receipt)
            if not journal.record(dict(kind="source", **receipt), config.data_allowed):
                raise ValueError("SOURCE_EVIDENCE_WITHHELD")
            def ready():
                return not stopped() and config.authorized() is True
            def free_ready():
                current = config.provider_state()
                return (ready() and isinstance(current, ProviderState)
                        and current.expires > time.time() and current.free_only is True
                        and current.authenticated is True and current.model_verified is True
                        and current.reachable is True and current.cooldown_until <= time.time()
                        and type(current.remaining) is int and type(current.reserve) is int
                        and 0 <= current.reserve < current.remaining)
            relay = gemini_relay(budget=ProbeBudget(config.budget_db) if config.quota_bridge is None else None,
                                 mission_key=req.mission_id, model=config.model,
                                 remaining=state.remaining, reserve=state.reserve,
                                 cap=req.calls, free_ready=free_ready,
                                 data_allowed=config.data_allowed, credential=config.credential,
                                 cancel=cancel,before_send=config.provider_send_ready,ledger=config.quota_bridge)
            def sink(event):
                if not journal.record(event, config.data_allowed, (config.credential(),)):
                    raise ValueError("EVIDENCE_WITHHELD")
            auth = Authority(workspace, req.branch, req.source_commit, config.cli,
                             config.cli_sha256, config.cli_version, config.model,
                             config.max_calls, config.expires, ready, relay, config.publish,
                             sink, lambda: readiness(config, config.provider_state()))
            launched = True
            result = execute(req, auth, cancel)
            result = replace(result, version="2.0",
                             evidence=dict(result.evidence, source=receipt,
                                           quota_source=state.quota_source, availability_source=state.availability_source,
                                           remote_remaining_verified=False,
                                           workspace_retained=workspace.exists()))
    except Exception as exc:
        known = {"SOURCE_MOVED", "INVALID_SOURCE_REF", "INVALID_SOURCE_PATH",
                 "SOURCE_FILE_NOT_FOUND", "SOURCE_REF_NOT_FOUND", "SOURCE_BLOB_MISMATCH",
                 "SOURCE_FILE_UNSAFE", "SOURCE_EVIDENCE_WITHHELD", "INVALID_BLOB_PIN"}
        code = str(exc) if isinstance(exc, ValueError) and str(exc) in known else "PREPARATION_FAILED"
        result = failure("STOP_OR_DEADLINE" if stopped() else code,
                         status="CANCELLED" if stopped() else ("UNCERTAIN" if launched else "BLOCKED"),
                         effect="UNKNOWN" if launched else "NONE")
    try:
        result = replace(result, evidence=dict(result.evidence, **journal.evidence()))
        journal.finish(result)
    except Exception:
        return failure("ATTEMPT_RESULT_PERSISTENCE_FAILED", status="UNCERTAIN",
                       effect="UNKNOWN", attempt_key=journal.key)
    return result
