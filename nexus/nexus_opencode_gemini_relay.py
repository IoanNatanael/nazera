"""Host-only Gemini relay for the M147 OpenCode namespace.

No provider availability, billing state or quota is inferred from model names.
Never load this module into the untrusted project process.
"""
import base64
import json
import http.client
import sqlite3
import time
import urllib.error
import urllib.request

from aml.provider_budget import PROBE_NAMES, mark_daily_limit, agent_call, cooldown_until, observe_cooldown
from nexus_provider_transport import Direct
from nexus_opencode_project import RelayFailure
from nexus_redaction import redact_secrets

ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
MAX_REQUEST = 900_000
MAX_RESPONSE = 2_500_000
LIMIT_CODES = {"AGENT_LIMIT", "DAILY_LIMIT", "RPM_LIMIT", "TPM_LIMIT", "TOKEN_ESTIMATE_REQUIRED"}


MAX_ERROR_BODY = 65536
# Fixed vocabulary only; never export provider-controlled arbitrary strings.
GOOGLE_STATUS = frozenset({
    "INVALID_ARGUMENT", "FAILED_PRECONDITION", "OUT_OF_RANGE", "UNAUTHENTICATED",
    "PERMISSION_DENIED", "NOT_FOUND", "ALREADY_EXISTS", "RESOURCE_EXHAUSTED",
    "ABORTED", "CANCELLED", "DEADLINE_EXCEEDED", "UNIMPLEMENTED", "INTERNAL",
    "UNAVAILABLE", "DATA_LOSS", "UNKNOWN"
})
GOOGLE_REASON = frozenset({
    "API_KEY_INVALID", "API_KEY_EXPIRED", "API_KEY_SERVICE_BLOCKED",
    "API_KEY_HTTP_REFERRER_BLOCKED", "API_KEY_IP_ADDRESS_BLOCKED",
    "CREDENTIALS_MISSING", "ACCESS_TOKEN_EXPIRED", "ACCESS_TOKEN_SCOPE_INSUFFICIENT",
    "ACCESS_TOKEN_TYPE_UNSUPPORTED", "SERVICE_DISABLED", "BILLING_DISABLED",
    "RATE_LIMIT_EXCEEDED", "QUOTA_EXCEEDED", "CONSUMER_INVALID"
})


def _http_diagnostic(status, body=b""):
    """Host response metadata only. Unrecognized or incomplete body is ignored."""
    if type(status) is not int or not 100 <= status <= 599:
        return {}
    diagnostic = {"phase": "GEMINI_HTTP_RESPONSE", "http_status": status}
    if not body or len(body) >= MAX_ERROR_BODY:
        return diagnostic
    try:
        # Google may use an object or a single-element error array.
        obj = json.loads(body)
        if isinstance(obj, list) and len(obj) == 1:
            obj = obj[0]
        if not isinstance(obj, dict) or not isinstance(obj.get("error"), dict):
            return diagnostic
        error = obj["error"]
        if type(error.get("code")) is int and error["code"] != status:
            return diagnostic
        value = error.get("status")
        if isinstance(value, str) and value in GOOGLE_STATUS:
            diagnostic["google_status"] = value
        details = error.get("details")
        if isinstance(details, list):
            reasons = {entry["reason"] for entry in details
                       if isinstance(entry, dict)
                       and entry.get("@type") == "type.googleapis.com/google.rpc.ErrorInfo"
                       and isinstance(entry.get("reason"), str)
                       and entry["reason"] in GOOGLE_REASON}
            if len(reasons) == 1:
                diagnostic["google_reason"] = reasons.pop()
    except (ValueError, UnicodeError, RecursionError):
        pass
    return diagnostic


def _optional_error_body(response, deadline, cancel):
    # Non-429 diagnostics must not introduce an unbounded drain of an error
    # stream. Keep the existing transport timeout; stop after a short window.
    end = time.monotonic() + min(1.0, max(0.0, deadline-time.time()))
    parts = bytearray()
    while len(parts) < MAX_ERROR_BODY and time.monotonic() < end and not cancel.is_set():
        read = getattr(response, "read1", None)
        if read is None:
            return b""
        chunk = read(min(8192, MAX_ERROR_BODY-len(parts)))
        if not chunk:
            return bytes(parts)
        parts.extend(chunk)
    return b""  # incomplete or oversized; keep only the actual HTTP status


def gemini_relay(*, budget, mission_key, model, remaining, reserve, cap,
                 free_ready, data_allowed, credential, cancel, before_send=None, ledger=None):
    """Factory called from trusted runtime; no request parameters grant authority.

    free_ready() must independently establish free-only billing, auth and current
    provider/model/quota eligibility. data_allowed(serialized) must approve every
    outbound request for the cleared project. credential() returns host-only key.
    Existing ledger is a local reservation, not Google's reported usage.
    """
    if (model not in PROBE_NAMES or not mission_key or type(cap) is not int
            or not 1 <= cap <= 40 or type(remaining) is not int
            or type(reserve) is not int or not 0 <= reserve <= remaining):
        raise ValueError("configured budget/model")

    def send(body, deadline):
        def ready():
            return not cancel.is_set() and time.time() < deadline and free_ready() is True
        if not ready():
            raise RelayFailure("FREE_OR_QUOTA_UNVERIFIED")
        if (not isinstance(body, dict) or body.get("model") != model
                or body.get("stream") is not True or not isinstance(body.get("messages"), list)):
            raise RelayFailure("INVALID_PROVIDER_REQUEST")
        raw = json.dumps(body, ensure_ascii=False, allow_nan=False)
        data = raw.encode()
        # This is defense in depth, NOT a proof of secret absence. Only a
        # cleared clone and external outbound data policy may authorize sending.
        key = credential()
        if not isinstance(key, str) or not key or any(c in key for c in "\r\n"):
            raise RelayFailure("AUTH_UNVERIFIED")
        if (len(data) > MAX_REQUEST or key in raw or redact_secrets(raw) != raw
                or data_allowed(raw) is not True):
            raise RelayFailure("OUTBOUND_DATA_REJECTED")
        if not ready():
            raise RelayFailure("FREE_OR_QUOTA_UNVERIFIED")
        try:
            if ledger is not None:
                state = ledger.call("reserve", job=mission_key, model=model, tokens=len(data)+8192,
                                    remaining=remaining, reserve=reserve, cap=cap)
            else:
                if cooldown_until(budget.path,model)>budget.clock():
                    raise RelayFailure("QUOTA_COOLDOWN")
                state = agent_call(budget, mission_key, model, len(data)+8192,
                                   remaining, reserve, cap)
        except (sqlite3.Error, OSError, ValueError, TypeError, KeyError):
            raise RelayFailure("QUOTA_UNAVAILABLE") from None
        if state != "ATTEMPT_RESERVED":
            raise RelayFailure(state if state in LIMIT_CODES or state == 'QUOTA_COOLDOWN' else "QUOTA_BLOCKED")
        if not ready():
            raise RelayFailure("STOP_AFTER_RESERVATION")
        if before_send is not None and before_send() is not True:
            raise RelayFailure("FREE_OR_QUOTA_UNVERIFIED_AFTER_RESERVATION")
        if not ready() or credential()!=key:
            raise RelayFailure("STOP_AFTER_RESERVATION")
        req = urllib.request.Request(ENDPOINT, data, {
            "Authorization": "Bearer " + key, "Content-Type": "application/json",
            "User-Agent": "NEXUS-OpenCode-M147/1.0"})
        try:
            with urllib.request.build_opener(urllib.request.ProxyHandler({}), Direct()).open(
                    req, timeout=max(.1, min(90, deadline-time.time()))) as response:
                if response.status != 200:
                    raise RelayFailure("PROVIDER_HTTP", diagnostic=_http_diagnostic(response.status))
                parts = []
                size = 0
                while ready():
                    part = response.read1(min(65536, MAX_RESPONSE + 1 - size))
                    if not part:
                        break
                    parts.append(part)
                    size += len(part)
                    if size > MAX_RESPONSE:
                        raise RelayFailure("PROVIDER_RESPONSE_LIMIT")
                if not ready():
                    raise RelayFailure("STOP_DURING_PROVIDER")
                content = b"".join(parts)
                if key.encode() in content:
                    raise RelayFailure("PROVIDER_RESPONSE_REJECTED")
        except urllib.error.HTTPError as exc:
            with exc:
                diagnostic = _http_diagnostic(exc.code)
                try:
                    raw_error = (exc.read(MAX_ERROR_BODY) if exc.code == 429
                                 else _optional_error_body(exc, deadline, cancel))
                except (OSError, ValueError, http.client.HTTPException):
                    # No body-derived quota decision on an unreadable 429.
                    if exc.code == 429:
                        raise RelayFailure("PROVIDER_HTTP", diagnostic=diagnostic) from None
                    raw_error = b""
                diagnostic = _http_diagnostic(exc.code, raw_error)
                if exc.code == 429:
                    error = raw_error.lower()
                    if any(s in error for s in (b"perday", b"per_day", b"per day", b"requests/day")):
                        try:
                            if ledger is None:
                                mark_daily_limit(budget, model)
                            else:
                                ledger.call('daily', model=model)
                        except (sqlite3.Error, OSError):
                            raise RelayFailure("QUOTA_UNAVAILABLE", diagnostic=diagnostic) from None
                        raise RelayFailure("DAILY_LIMIT", diagnostic=diagnostic) from None
                    try:
                        retry=exc.headers.get('Retry-After','') if exc.headers else ''
                        seconds=max(60,min(86400,int(retry))) if retry.isdecimal() else 60
                        if ledger is None:
                            observe_cooldown(budget,model,seconds)
                        else:
                            ledger.call('observe',model=model,seconds=seconds)
                    except (sqlite3.Error,OSError,ValueError):
                        raise RelayFailure("QUOTA_UNAVAILABLE", diagnostic=diagnostic) from None
                    raise RelayFailure("PROVIDER_RATE_LIMIT", diagnostic=diagnostic) from None
                if exc.code in (401, 402, 403):
                    try:
                        if ledger is None:
                            observe_cooldown(budget,model,300)
                        else:
                            ledger.call('observe',model=model,seconds=300)
                    except (sqlite3.Error,OSError,ValueError):
                        raise RelayFailure("QUOTA_UNAVAILABLE", diagnostic=diagnostic) from None
                    raise RelayFailure("AUTH_REJECTED", diagnostic=diagnostic) from None
                raise RelayFailure("PROVIDER_HTTP", diagnostic=diagnostic) from None
        except (urllib.error.URLError, TimeoutError, OSError):
            raise RelayFailure("PROVIDER_TRANSPORT") from None
        return {"status": 200, "body": base64.b64encode(content).decode("ascii")}
    return send
