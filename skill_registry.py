"""NZ449 original built-in textual catalogue, detached-data candidate only.

NZ273 design blob 9debf41623d1d8fa0dd809639d4b11cd0f709bbd; NZ289 donor
577ad7a0595b941bf0ee6d8ff84596fe66594d32 (test contract only).
No file reader, engine hook, execution, learning, or authority. A synthetically
reviewed selection is DATA, not a licensed/authorized runtime skill. The
independent review, current host and budget witnesses must come from outside
this module. This module cannot authenticate their provenance or currency.
"""
import hashlib
import json
import re

SCHEMA = "nazera.builtin-text-skills/1"
CARD_SCHEMA = "nazera.builtin-text-card/1"
COMPAT = "SYNTHETIC_OFFLINE_TEXT_V1"
DESIGN_COMMIT = "577ad7a0595b941bf0ee6d8ff84596fe66594d32"
DESIGN_BLOB = "9debf41623d1d8fa0dd809639d4b11cd0f709bbd"
MAX_CARDS = 10
MAX_CATALOG = 48 * 1024
MAX_MANIFEST = 2048
MAX_CONTENT = 2048
MAX_CONTEXT = 512
MAX_WINDOW = 8192
# Exact initial NZ273 inventory. An evidence-validation card can also be
# relevant to security-review; AUTO chooses once before gates, never fallback.
CARD_TOPICS = {
    "security-review": ("security", ("security-review",)),
    "evidence-validation": ("security", ("evidence-validation", "security-review")),
    "regression-design": ("engineering", ("regression-design",)),
    "python-review": ("engineering", ("python-review",)),
    "engineering-analysis": ("engineering", ("engineering-analysis",)),
    "technical-research": ("research", ("technical-research",)),
    "incident-analysis": ("security", ("incident-analysis",)),
    "report-writing": ("research", ("report-writing",)),
    "context-selection": ("research", ("context-selection",)),
    "mission-planning": ("engineering", ("mission-planning",)),
}
TOPICS = frozenset(CARD_TOPICS)
SCOPES = frozenset(scope for scope, _ in CARD_TOPICS.values())
DIMENSIONS = {
    "capabilities": frozenset(("inspect", "review", "calculate", "local_model", "research")),
    "routes": frozenset(("local",)),
    "data_classes": frozenset(("LOCAL", "PUBLIC")),
}
REQUESTED = {k: "requested_" + k for k in DIMENSIONS}
TUPLE = {"capability": "capabilities", "route": "routes", "data_class": "data_classes"}
MANIFEST_KEYS = {"schema", "skill_id", "version", "design_commit", "design_blob",
                 "provenance", "license", "compatibility", "scope", "topics",
                 "requested_capabilities", "requested_routes", "requested_data_classes",
                 "context_cap", "risk", "content_sha256", "content_bytes"}
HOST_KEYS = {"state", "profile", "learning", "cost", "decision2", "stopped",
             "scope", "scope_id", "topic", "compatibility", "capability", "route",
             "data_class", "grant", "policy", "grant_ref", "policy_ref", "witness_id"}
REQUEST_KEYS = {"skill_id", *TUPLE}
REVIEW_KEYS = {"state", "review_ref", "license_status", "license_ref", "eligibility",
               "catalog_sha256", "manifest_sha256", "skill_id", "host_sha256",
               "budget_sha256", "token_upper_bound"}
BUDGET_KEYS = {"state", "window", "occupied", "generation_reserve", "framing_reserve",
               "witness_id"}


class SkillHold(ValueError):
    """Fixed diagnostic codes only; never echoes untrusted bytes."""


def hold(code):
    raise SkillHold(code)


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                      allow_nan=False).encode("ascii")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def exact(obj, keys):
    return type(obj) is dict and all(type(k) is str for k in obj) and set(obj) == keys


def hexid(v, n):
    return type(v) is str and len(v) == n and re.fullmatch(r"[0-9a-f]+", v) is not None


def uint(v, minimum, maximum):
    return type(v) is int and minimum <= v <= maximum


def member(v, domain):
    return type(v) is str and v in domain


def literal(v, expected):
    return type(v) is str and v == expected


def labels(values, allowed, *, empty=False):
    if (type(values) is not list or len(values) > len(allowed)
            or not (empty or values) or not all(member(v, allowed) for v in values)
            or values != sorted(set(values))):
        hold("label_allowlist")
    return set(values)


def pairs(items):
    result = {}
    for key, value in items:
        if key in result:
            hold("duplicate_key")
        result[key] = value
    return result


def no_number(_):
    hold("invalid_number")


def bounded_int(value):
    if len(value) > 8:
        hold("invalid_number")
    return int(value)


def bounded_json(raw):
    if type(raw) is not bytes or not 1 <= len(raw) <= MAX_CATALOG:
        hold("catalog_limit")
    try:
        text = raw.decode("utf-8", "strict")
        depth = 0
        quoted = escaped = False
        for c in text:
            if quoted:
                if escaped:
                    escaped = False
                elif c == "\\":
                    escaped = True
                elif c == '"':
                    quoted = False
            elif c == '"':
                quoted = True
            elif c in "[{":
                depth += 1
                if depth > 12:
                    hold("json_depth")
            elif c in "]}":
                depth -= 1
                if depth < 0:
                    hold("invalid_encoding")
        if depth or quoted:
            hold("invalid_encoding")
        return json.loads(text, object_pairs_hook=pairs, parse_float=no_number,
                          parse_constant=no_number, parse_int=bounded_int)
    except SkillHold:
        raise
    except (ValueError, UnicodeError, RecursionError):
        hold("invalid_encoding")


def _card(entry):
    if not exact(entry, {"manifest", "manifest_sha256", "text"}):
        hold("entry_shape")
    m, text = entry["manifest"], entry["text"]
    if not exact(m, MANIFEST_KEYS):
        hold("manifest_allowlist")
    name = m["skill_id"]
    if (not member(name, TOPICS) or not literal(m["schema"], CARD_SCHEMA)
            or type(m["version"]) is not str
            or re.fullmatch(r"(?:0|[1-9][0-9]{0,2})(?:\.(?:0|[1-9][0-9]{0,2})){2}", m["version"]) is None
            or not hexid(m["content_sha256"], 64) or not hexid(entry["manifest_sha256"], 64)):
        hold("manifest_identity")
    scope, topics = CARD_TOPICS[name]
    if (not literal(m["scope"], scope) or labels(m["topics"], TOPICS) != set(topics)
            or not literal(m["design_commit"], DESIGN_COMMIT)
            or not literal(m["design_blob"], DESIGN_BLOB)
            or not literal(m["provenance"], "ORIGINAL_NZ449_CANDIDATE")
            or not literal(m["license"], "REVIEW_REQUIRED")
            or not literal(m["compatibility"], COMPAT)
            or not literal(m["risk"], "TEXT_ONLY")
            or not uint(m["context_cap"], 1, MAX_CONTEXT)
            or not uint(m["content_bytes"], 1, MAX_CONTENT)):
        hold("manifest_constraints")
    for k, allowed in DIMENSIONS.items():
        labels(m[REQUESTED[k]], allowed)
    # ASCII procedural text only, LF permitted; no URL, markup loader or
    # executable metadata. Syntax cannot prove arbitrary text safe to follow.
    if type(text) is not str or len(text) > MAX_CONTENT:
        hold("entry_limit")
    try:
        body = text.encode("utf-8", "strict")
    except UnicodeError:
        hold("invalid_encoding")
    if len(body) != m["content_bytes"] or not 1 <= len(body) <= MAX_CONTENT:
        hold("entry_limit")
    if (not text.isascii() or any(not 32 <= ord(c) <= 126 and c != "\n" for c in text)
            or "://" in text or "www." in text.lower() or not text.strip()):
        hold("content_denied")
    mb = canonical(m)
    if len(mb) > MAX_MANIFEST:
        hold("entry_limit")
    if sha(body) != m["content_sha256"]:
        hold("content_digest_mismatch")
    digest = sha(mb)
    if digest != entry["manifest_sha256"]:
        hold("manifest_digest_mismatch")
    return m, digest, text


def _catalog(raw):
    d = bounded_json(raw)
    if (not exact(d, {"schema", "manifest_sha256", "cards"}) or not literal(d["schema"], SCHEMA)
            or not hexid(d["manifest_sha256"], 64) or type(d["cards"]) is not list
            or len(d["cards"]) != MAX_CARDS):
        hold("catalog_shape")
    cards = {}
    for item in d["cards"]:
        m, digest, text = _card(item)
        if m["skill_id"] in cards:
            hold("duplicate_skill")
        cards[m["skill_id"]] = (m, digest, text)
    if set(cards) != TOPICS:
        hold("catalog_inventory")
    digest = sha(canonical({"schema": SCHEMA, "inventory": [
        {"skill_id": k, "manifest_sha256": cards[k][1]} for k in sorted(cards)]}))
    if digest != d["manifest_sha256"]:
        hold("catalog_digest_mismatch")
    return digest, cards


def _result(status, reason, **extra):
    return {"status": status, "reason": reason, "selection": None,
            "actual_token_count": "UNKNOWN", "runtime_eligibility": "NOT_VERIFIED",
            "operational_status": "HOLD", "authority": "NOT_ESTABLISHED",
            "admission": "NOT_AUTHORIZED", "scripts": "NOT_AUTHORIZED",
            "learning": "OFF", "decision2": "OFF", **extra}


def list_catalog(raw):
    """List only validated metadata, never procedural text; not approval."""
    try:
        digest, cards = _catalog(raw)
        inventory = [{**cards[k][0], "manifest_sha256": cards[k][1]} for k in sorted(cards)]
        return _result("CATALOG_METADATA_ONLY", "structural_only",
                       catalog_sha256=digest, inventory=inventory)
    except SkillHold as exc:
        return _result("HOLD", str(exc), inventory=[])


def _host(host):
    if not exact(host, HOST_KEYS):
        hold("host_shape")
    for key, val in (("state", "CURRENT_SYNTHETIC"), ("profile", "Restricted"),
                     ("learning", "OFF"), ("cost", "Free-only"), ("decision2", "OFF"),
                     ("compatibility", COMPAT)):
        if not literal(host[key], val):
            hold("host_unknown_or_refuted")
    if host["stopped"] is not False:
        hold("host_unknown_or_refuted")
    if (not member(host["scope"], SCOPES) or not member(host["topic"], TOPICS)
            or not hexid(host["scope_id"], 32) or not hexid(host["witness_id"], 32)
            or not hexid(host["grant_ref"], 64) or not hexid(host["policy_ref"], 64)):
        hold("host_unknown_or_refuted")
    for group in ("grant", "policy"):
        if not exact(host[group], set(DIMENSIONS)):
            hold("host_unknown_or_refuted")
        for k, allowed in DIMENSIONS.items():
            labels(host[group][k], allowed, empty=True)
    for k, dimension in TUPLE.items():
        if not member(host[k], DIMENSIONS[dimension]):
            hold("host_unknown_or_refuted")


def _budget(budget):
    if (not exact(budget, BUDGET_KEYS) or not literal(budget["state"], "VALIDATED_SYNTHETIC")
            or not hexid(budget["witness_id"], 32)
            or not uint(budget["window"], 1, MAX_WINDOW)
            or not uint(budget["occupied"], 0, MAX_WINDOW)
            or not uint(budget["generation_reserve"], 1, MAX_WINDOW)
            or not uint(budget["framing_reserve"], 1, MAX_CONTEXT)):
        hold("budget_unknown_or_invalid")
    return budget["window"] - budget["occupied"] - budget["generation_reserve"] - budget["framing_reserve"]


def _review(review, chosen, catalog_digest, card_digest, host, budget):
    # No license is asserted for the original cards. A separately supplied
    # hypothetical *synthetic* positive license review may exercise selection;
    # this remains operational HOLD. UNKNOWN or absent license proof refuses.
    if (not exact(review, REVIEW_KEYS)
            or not literal(review["state"], "CURRENT_INDEPENDENT_SYNTHETIC")
            or not literal(review["license_status"], "REVIEWED_SYNTHETIC_ONLY")
            or not literal(review["eligibility"], "VALIDATED_SYNTHETIC")
            or not hexid(review["review_ref"], 32) or not hexid(review["license_ref"], 32)
            or not uint(review["token_upper_bound"], 1, MAX_WINDOW)):
        hold("review_unknown_or_invalid")
    if (not literal(review["skill_id"], chosen)
            or not literal(review["catalog_sha256"], catalog_digest)
            or not literal(review["manifest_sha256"], card_digest)
            or not literal(review["host_sha256"], sha(canonical(host)))
            or not literal(review["budget_sha256"], sha(canonical(budget)))):
        hold("review_binding_mismatch")


def select(raw, review=None, host=None, request=None, budget=None):
    """One explicit or stable AUTO choice. No fallback or runtime authorization."""
    try:
        _host(host)
        available = _budget(budget)
        if not exact(request, REQUEST_KEYS):
            hold("request_shape")
        for k in TUPLE:
            if not literal(request[k], host[k]):
                hold("request_context_mismatch")
        nomination = request["skill_id"]
        if not literal(nomination, "AUTO") and not (
                type(nomination) is str and 1 <= len(nomination) <= 64
                and re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", nomination)):
            hold("request_shape")
        catalog_digest, cards = _catalog(raw)
        matches = sorted(k for k, (m, _, _) in cards.items()
                         if m["scope"] == host["scope"] and host["topic"] in m["topics"]
                         and (nomination == "AUTO" or k == nomination))
        if not matches:
            return _result("NO_MATCH", "scope_topic_or_id")
        chosen = matches[0]
        m, card_digest, text = cards[chosen]
        _review(review, chosen, catalog_digest, card_digest, host, budget)
        effective = {k: sorted(set(m[REQUESTED[k]]) & set(host["grant"][k])
                               & set(host["policy"][k])) for k in DIMENSIONS}
        for k, dimension in TUPLE.items():
            if host[k] not in effective[dimension]:
                hold("task_tuple_outside_intersection")
        upper = review["token_upper_bound"]
        if upper > m["context_cap"] or upper > available:
            hold("context_cap_exceeded")
        result = _result("SELECTED_SYNTHETIC_DATA_ONLY", "all_synthetic_checks",
                         catalog_sha256=catalog_digest)
        result["selection"] = {"skill_id": chosen, "manifest_sha256": card_digest,
                               "content_sha256": m["content_sha256"], "content_bytes": m["content_bytes"],
                               "review_ref_seen": review["review_ref"],
                               "supplied_token_upper_bound": upper,
                               "synthetic_available_slots": available,
                               "illustrative_restrictions": effective,
                               "task_tuple": {k: host[k] for k in TUPLE},
                               "content": {"type": "DATA_INSTRUCTION_CANDIDATE", "text": text}}
        return result
    except SkillHold as exc:
        return _result("HOLD", str(exc))
