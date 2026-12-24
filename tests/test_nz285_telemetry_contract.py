"""NZ285 disposable telemetry schema experiment. Pure data only, no product imports.

No runtime hook, file I/O, network, authority, replay, learning or export.
Only detached synthetic JSON bytes are accepted. A valid record is not proof.
"""
import json
import re
import unittest

VERSION = "nazera.telemetry-poc/1"
UNKNOWN = "UNKNOWN"
MAX_RECORD_BYTES = 4096
MAX_EVENTS = 128
MAX_SEQ = 32
CORE = {"version", "mission_id", "task_id", "attempt_id", "execution_id",
        "seq", "phase", "state", "reason", "record_kind"}
OPTIONAL = {"parent_mission_id", "identity", "metrics"}
DIGESTS = ("binding_sha256", "approval_sha256", "source_sha256",
           "config_sha256", "model_sha256", "receipt_sha256")
PHASES = ("PRE_ADMISSION", "RESERVED", "STARTED", "QUOTA_LINKED",
          "TRANSPORT_CLAIMED", "TERMINAL")
TERMINAL = {"SUCCEEDED", "FAILED", "CANCELLED", "UNCERTAIN", "REVOKED", UNKNOWN}
REASONS = {"none", "unknown", "policy_restriction", "access_denied",
           "local_quota", "local_resource_limit", "local_context_limit",
           "timeout", "transport_failure", "invalid_protocol_response",
           "response_truncated", "response_size_limit", "model_unavailable",
           "missing_model_response", "validation_failed", "storage_failure",
           "orchestration_error", "interrupted", "cancelled",
           "quota_binding_denied", "transport_not_authorized",
           "classic_revision_family_hold", "checkpoint_not_authorized"}
# Integer units only; ceilings are schema/resource bounds, not product budgets.
LIMITS = {
    "reserved_calls": 200, "reserved_tokens": 2_000_000,
    "reserved_seconds": 86_400,
    "observed_calls": 200, "input_tokens": 2_000_000,
    "output_tokens": 2_000_000, "total_tokens": 2_000_000,
    "thoughts_tokens": 2_000_000,
    "elapsed_ms": 86_400_000, "queue_ms": 86_400_000,
    "ttft_ms": 86_400_000, "cpu_ms": 86_400_000,
    "peak_ram_bytes": 1 << 40, "peak_vram_bytes": 1 << 40,
    "read_bytes": 1 << 40, "written_bytes": 1 << 40,
}


class TelemetryDenied(ValueError):
    """Fixed code only. Never echo the rejected JSON or a key/value."""


def deny(code):
    raise TelemetryDenied(code)


def canonical(record):
    return json.dumps(record, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("ascii")


def _hex(value, sizes):
    return (type(value) is str and len(value) in sizes
            and re.fullmatch(r"[0-9a-f]+", value) is not None)


def _unknown_hex(value, sizes):
    return value == UNKNOWN or _hex(value, sizes)


def _int(value, minimum, maximum):
    return type(value) is int and minimum <= value <= maximum


def _pairs(items):
    result = {}
    for key, value in items:
        if key in result:
            deny("duplicate_key")
        result[key] = value
    return result


def _reject_number(_):
    deny("invalid_number")


def parse_event(raw):
    """Strict bounded JSON ingress. Optional absent facts normalize to UNKNOWN."""
    if type(raw) is not bytes or not 1 <= len(raw) <= MAX_RECORD_BYTES:
        deny("record_limit")
    try:
        event = json.loads(raw.decode("utf-8"), object_pairs_hook=_pairs,
                           parse_float=_reject_number, parse_constant=_reject_number)
    except TelemetryDenied:
        raise
    except (ValueError, UnicodeError, RecursionError):
        deny("invalid_json")
    if type(event) is not dict or not CORE <= set(event) <= CORE | OPTIONAL:
        deny("field_allowlist")
    if event["version"] != VERSION:
        deny("version_denied")
    for field, lengths in (("mission_id", (12, 32)), ("task_id", (32,)),
                           ("attempt_id", (32,))):
        if not _hex(event[field], lengths):
            deny("identity_denied")
    if not _unknown_hex(event["execution_id"], (32,)):
        deny("identity_denied")
    parent = event.get("parent_mission_id", UNKNOWN)
    if not _unknown_hex(parent, (12, 32)) or parent == event["mission_id"]:
        deny("identity_denied")
    event["parent_mission_id"] = parent
    if not _int(event["seq"], 1, MAX_SEQ):
        deny("sequence_denied")
    phase, state, reason, kind = (event[k] for k in ("phase", "state", "reason", "record_kind"))
    if any(type(v) is not str for v in (phase, state, reason, kind)):
        deny("enum_denied")
    if phase not in PHASES or reason not in REASONS or kind not in ("OBSERVATION", "RECEIPT_REFERENCE"):
        deny("enum_denied")
    states = TERMINAL if phase == "TERMINAL" else {"OBSERVED", UNKNOWN}
    if phase == "PRE_ADMISSION":
        states = states | {"DENIED"}
    if (state not in states
            or state == UNKNOWN and reason != "unknown"
            or state in ("OBSERVED", "SUCCEEDED") and reason not in ("none", "unknown")
            or state in ("DENIED", "FAILED", "CANCELLED", "UNCERTAIN", "REVOKED") and reason == "none"):
        deny("state_reason_denied")
    identity, metrics = event.get("identity", {}), event.get("metrics", {})
    if type(identity) is not dict or not set(identity) <= set(DIGESTS):
        deny("identity_allowlist")
    if type(metrics) is not dict or not set(metrics) <= set(LIMITS):
        deny("metric_allowlist")
    normalized_id = {k: identity.get(k, UNKNOWN) for k in DIGESTS}
    if any(not _unknown_hex(v, (64,)) for v in normalized_id.values()):
        deny("digest_denied")
    normalized_metrics = {k: metrics.get(k, UNKNOWN) for k in LIMITS}
    if any(v != UNKNOWN and not _int(v, 0, LIMITS[k]) for k, v in normalized_metrics.items()):
        deny("metric_denied")
    m = normalized_metrics
    if state == "DENIED" and (event["execution_id"] != UNKNOWN
            or any(m[k] not in (0, UNKNOWN) for k in (
                "reserved_calls", "reserved_tokens", "reserved_seconds",
                "observed_calls", "input_tokens", "output_tokens", "total_tokens",
                "thoughts_tokens"))):
        deny("denial_metric_conflict")
    # Provider totals can include additional tokens, never infer an absent total.
    if (all(m[k] != UNKNOWN for k in ("input_tokens", "output_tokens", "total_tokens"))
            and m["input_tokens"] + m["output_tokens"] > m["total_tokens"]):
        deny("metric_conflict")
    if (m["elapsed_ms"] != UNKNOWN and m["ttft_ms"] != UNKNOWN
            and m["ttft_ms"] > m["elapsed_ms"]):
        deny("metric_conflict")
    if kind == "RECEIPT_REFERENCE":
        if (phase not in ("QUOTA_LINKED", "TERMINAL")
                or (phase == "QUOTA_LINKED" and state != "OBSERVED")
                or (phase == "TERMINAL" and state not in ("SUCCEEDED", "FAILED", "UNCERTAIN"))
                or event["execution_id"] == UNKNOWN
                or normalized_id["binding_sha256"] == UNKNOWN
                or normalized_id["receipt_sha256"] == UNKNOWN
                or any(v != UNKNOWN for v in normalized_metrics.values())):
            deny("receipt_reference_denied")
    elif normalized_id["receipt_sha256"] != UNKNOWN:
        deny("receipt_reference_denied")
    event["identity"], event["metrics"] = normalized_id, normalized_metrics
    return event


def summarize(records):
    """One deterministic row per distinct mission/task/attempt, never spend totals.

    No inference of transport outcome, current approval, actual charge or safety.
    Exact normalized duplicates collapse; conflicting facts refuse entire batch.
    """
    if type(records) not in (list, tuple) or not 1 <= len(records) <= MAX_EVENTS:
        deny("batch_limit")
    groups, execution_owners = {}, {}
    for raw in records:
        event = parse_event(raw)
        key = tuple(event[x] for x in ("mission_id", "task_id", "attempt_id"))
        seq = event["seq"]
        group = groups.setdefault(key, {})
        if seq in group and group[seq] != event:
            deny("sequence_conflict")
        group[seq] = event
        eid = event["execution_id"]
        if eid != UNKNOWN:
            if execution_owners.setdefault(eid, key) != key:
                deny("execution_owner_conflict")
    rows = []
    for key, group in sorted(groups.items()):
        events = [group[n] for n in sorted(group)]
        phases = [PHASES.index(e["phase"]) for e in events]
        if phases != sorted(phases):
            deny("phase_conflict")
        if any(e["state"] == "DENIED" for e in events[:-1]):
            deny("denial_continuation_conflict")
        def agreed(values):
            seen = set(values) - {UNKNOWN}
            if len(seen) > 1:
                deny("attempt_identity_conflict")
            return next(iter(seen)) if seen else UNKNOWN
        parent = agreed(e["parent_mission_id"] for e in events)
        eid = agreed(e["execution_id"] for e in events)
        identities = {k: agreed(e["identity"][k] for e in events)
                      for k in DIGESTS if k != "receipt_sha256"}
        # Separate ledgers may have separate receipt digests. One ref per phase.
        references = {}
        observations = [e for e in events if e["record_kind"] == "OBSERVATION"]
        for e in events:
            if e["record_kind"] == "RECEIPT_REFERENCE":
                ref = {"state": e["state"], "receipt_sha256": e["identity"]["receipt_sha256"]}
                if e["phase"] in references and references[e["phase"]] != ref:
                    deny("receipt_conflict")
                references[e["phase"]] = ref
        terminals = [e for e in observations if e["phase"] == "TERMINAL"]
        if len(terminals) > 1:
            deny("terminal_conflict")
        if terminals and "TERMINAL" in references:
            if terminals[0]["state"] not in (UNKNOWN, references["TERMINAL"]["state"]):
                deny("terminal_conflict")
        latest = observations[-1] if observations else None
        rows.append({
            "mission_id": key[0], "task_id": key[1], "attempt_id": key[2],
            "parent_mission_id_seen": parent, "execution_id_seen": eid,
            "identity_seen": identities, "distinct_events": len(events),
            "latest_observation": ({"phase": latest["phase"], "state": latest["state"],
                                    "reason": latest["reason"], "seq": latest["seq"],
                                    "metrics": latest["metrics"]} if latest else UNKNOWN),
            "terminal_observation": terminals[0]["state"] if terminals else UNKNOWN,
            "receipt_references": references,
            "effect": "NOT_ESTABLISHED", "authority": "NOT_ESTABLISHED",
            "retry": "NOT_AUTHORIZED", "learning": "OFF",
        })
    return {"version": VERSION, "distinct_attempts": len(rows),
            "distinct_events": sum(r["distinct_events"] for r in rows),
            "attempts": rows, "spend_total": UNKNOWN,
            "admission": "NOT_AUTHORIZED", "export": "NOT_AUTHORIZED"}


def fixture(**changes):
    """Only synthetic fixture identities, never derived from user data."""
    event = dict(version=VERSION, mission_id="1"*12, task_id="2"*32,
                 attempt_id="3"*32, execution_id=UNKNOWN, seq=1,
                 phase="PRE_ADMISSION", state="OBSERVED", reason="none",
                 record_kind="OBSERVATION")
    event.update(changes)
    return event


class TelemetryContractTests(unittest.TestCase):
    def refuse(self, event, code=None):
        with self.assertRaises(TelemetryDenied) as cm:
            parse_event(canonical(event))
        if code:
            self.assertEqual(str(cm.exception), code)

    def test_minimal_record_positive(self):
        value = parse_event(canonical(fixture()))
        self.assertEqual(value["version"], VERSION)
        self.assertEqual(set(value["metrics"].values()), {UNKNOWN})
        self.assertEqual(set(value["identity"].values()), {UNKNOWN})
        self.assertEqual(value["parent_mission_id"], UNKNOWN)

    def test_extra_sensitive_fields_and_arbitrary_text_refused(self):
        for key in ("prompt", "source", "response", "headers", "credentials",
                    "path", "message", "api_key", "authority", "export"):
            self.refuse(fixture(**{key: "synthetic-sensitive-text"}), "field_allowlist")
        for changes in ({"reason": "arbitrary text"}, {"task_id": "C:/fake/path"},
                        {"identity": {"model_sha256": "model label"}},
                        {"identity": {"secret": "fake"}}, {"metrics": {"raw": 1}},
                        {"mission_id": "personal-name"}, {"version": "2"}):
            self.refuse(fixture(**changes))

    def test_invalid_metrics_and_nonfinite_refused(self):
        for value in (-1, True, 1.5, 2_000_001, "12", None):
            self.refuse(fixture(metrics={"total_tokens": value}))
        for invalid in ("NaN", "Infinity", "-Infinity"):
            raw = canonical(fixture(metrics={"total_tokens": "BAD"})).replace(b'"BAD"', invalid.encode("ascii"))
            with self.assertRaisesRegex(TelemetryDenied, "^invalid_number$"):
                parse_event(raw)
        self.refuse(fixture(metrics={"input_tokens": 9, "output_tokens": 8, "total_tokens": 10}),
                    "metric_conflict")
        self.refuse(fixture(metrics={"elapsed_ms": 1, "ttft_ms": 2}), "metric_conflict")

    def test_ambiguous_phase_reason_and_receipt_state_refused(self):
        for changes in ({"phase": "STARTED", "state": "SUCCEEDED"},
                        {"state": UNKNOWN, "reason": "none"},
                        {"state": "DENIED", "reason": "none"},
                        {"state": "DENIED", "reason": "access_denied", "execution_id": "4"*32},
                        {"state": "DENIED", "reason": "access_denied", "metrics": {"observed_calls": 1}},
                        {"phase": "TERMINAL", "state": "SUCCEEDED", "reason": "timeout"},
                        {"record_kind": "AUTHORITY"}, {"phase": ["TERMINAL"]},
                        {"record_kind": "RECEIPT_REFERENCE"},
                        {"identity": {"receipt_sha256": "a"*64}}):
            self.refuse(fixture(**changes))

    def test_missing_and_zero_are_distinct_no_effect_claim(self):
        raw = canonical(fixture(phase="TERMINAL", state="UNCERTAIN", reason="unknown",
                                metrics={"observed_calls": 0, "input_tokens": 7}))
        row = summarize([raw])["attempts"][0]
        self.assertEqual(row["latest_observation"]["metrics"]["observed_calls"], 0)
        self.assertEqual(row["latest_observation"]["metrics"]["total_tokens"], UNKNOWN)
        self.assertEqual(row["latest_observation"]["metrics"]["peak_vram_bytes"], UNKNOWN)
        self.assertEqual(row["effect"], "NOT_ESTABLISHED")
        self.assertEqual(row["execution_id_seen"], UNKNOWN)
        self.assertEqual(row["retry"], "NOT_AUTHORIZED")

    def test_bounds_duplicate_keys_and_invalid_json(self):
        raw = canonical(fixture())
        for data in (b" "*(MAX_RECORD_BYTES+1), b"", raw[:-1],
                     raw.replace(b'"seq":1', b'"seq":1,"seq":1'), b"\xff"):
            with self.assertRaises(TelemetryDenied):
                parse_event(data)
        missing = fixture()
        del missing["attempt_id"]
        self.refuse(missing, "field_allowlist")
        self.refuse(fixture(seq=MAX_SEQ+1))
        self.refuse(fixture(metrics={"peak_ram_bytes": (1 << 40)+1}))
        with self.assertRaisesRegex(TelemetryDenied, "^batch_limit$"):
            summarize([raw]*(MAX_EVENTS+1))

    def test_distinct_attempts_order_dedup_and_no_fake_totals(self):
        a = canonical(fixture(phase="RESERVED", execution_id="4"*32,
                              metrics={"reserved_tokens": 100, "observed_calls": 0}))
        b = canonical(fixture(seq=2, phase="TERMINAL", state="SUCCEEDED", reason="none",
                              execution_id="4"*32, metrics={"observed_calls": 1, "total_tokens": 30}))
        c = canonical(fixture(attempt_id="5"*32, phase="TERMINAL", state="UNCERTAIN",
                              reason="timeout", execution_id="6"*32,
                              metrics={"reserved_tokens": 90}))
        first = summarize([a, b, c, b])
        self.assertEqual(first, summarize([c, b, a, a]))
        self.assertEqual((first["distinct_attempts"], first["distinct_events"]), (2, 3))
        self.assertEqual(first["attempts"][0]["latest_observation"]["metrics"]["reserved_tokens"], UNKNOWN)
        self.assertEqual(first["attempts"][0]["latest_observation"]["metrics"]["total_tokens"], 30)
        self.assertEqual(first["attempts"][1]["latest_observation"]["metrics"]["total_tokens"], UNKNOWN)
        self.assertEqual(first["spend_total"], UNKNOWN)

    def test_conflicting_sequence_owner_identity_and_denial_refused(self):
        a = canonical(fixture(phase="STARTED", execution_id="4"*32))
        for second in (fixture(phase="RESERVED"), fixture(seq=2, phase="PRE_ADMISSION"),
                       fixture(seq=2, phase="STARTED", execution_id="5"*32),
                       fixture(attempt_id="5"*32, execution_id="4"*32)):
            with self.assertRaises(TelemetryDenied):
                summarize([a, canonical(second)])
        with self.assertRaisesRegex(TelemetryDenied, "^denial_continuation_conflict$"):
            summarize([canonical(fixture(state="DENIED", reason="access_denied")),
                       canonical(fixture(seq=2, phase="STARTED"))])
        with self.assertRaisesRegex(TelemetryDenied, "^terminal_conflict$"):
            summarize([canonical(fixture(phase="TERMINAL", state="FAILED", reason="timeout")),
                       canonical(fixture(seq=2, phase="TERMINAL", state="SUCCEEDED"))])

    def test_receipt_reference_not_authority_or_effect(self):
        ref = fixture(phase="TERMINAL", state="SUCCEEDED", execution_id="4"*32,
                      record_kind="RECEIPT_REFERENCE",
                      identity={"binding_sha256": "a"*64, "receipt_sha256": "b"*64,
                                "approval_sha256": "c"*64})
        summary = summarize([canonical(ref)])
        row = summary["attempts"][0]
        self.assertEqual(row["receipt_references"]["TERMINAL"]["receipt_sha256"], "b"*64)
        self.assertEqual(row["terminal_observation"], UNKNOWN)
        self.assertEqual(row["latest_observation"], UNKNOWN)
        self.assertEqual((row["effect"], row["authority"], summary["admission"], summary["export"]),
                         ("NOT_ESTABLISHED", "NOT_ESTABLISHED", "NOT_AUTHORIZED", "NOT_AUTHORIZED"))
        self.refuse(dict(ref, metrics={"observed_calls": 1}), "receipt_reference_denied")
        with self.assertRaisesRegex(TelemetryDenied, "^terminal_conflict$"):
            summarize([canonical(ref), canonical(fixture(seq=2, phase="TERMINAL", state="FAILED",
                       reason="timeout", execution_id="4"*32))])
