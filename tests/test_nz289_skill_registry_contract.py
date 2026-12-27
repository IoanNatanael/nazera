"""NZ289: synthetic, textual registry selection only. No product integration.

No filesystem, network, loading, tokenization, execution, learning or authority.
Trusted approval/host/budget parameters are separate synthetic inputs; this
module does not authenticate them or establish an operational trust boundary.
"""
import hashlib
import json
import re
import unittest

SCHEMA = "nazera.textual-skill-poc/1"
UNKNOWN = "UNKNOWN"
COMPAT = "SYNTHETIC_OFFLINE_TEXT_V1"
MAX_ENTRIES = 5
MAX_MANIFEST = 2048
MAX_CONTENT = 2048
MAX_CONTEXT = 512
MAX_WINDOW = 8192
TOPICS = {"security-review", "evidence-validation", "regression-design", "report-writing"}
SCOPES = {"security", "engineering", "research"}
DIMENSIONS = {
    "capabilities": {"inspect", "review", "calculate", "local_model", "research"},
    "routes": {"local", "crossref"},
    "data_classes": {"PUBLIC", "LOCAL"},
}
REQUESTED = {k: "requested_" + k for k in DIMENSIONS}
MANIFEST_KEYS = {"schema", "skill_id", "version", "source_commit", "content_sha256",
                 "description", "license", "compatibility", "scope", "topics",
                 "requested_capabilities", "requested_routes", "requested_data_classes",
                 "context_cap", "risk", "path"}
HOST_KEYS = {"state", "profile", "learning", "cost", "stopped", "scope", "topic",
             "compatibility", "capability", "route", "data_class", "grant", "policy"}
REQUEST_KEYS = {"skill_id", "capability", "route", "data_class"}
APPROVAL_KEYS = {"manifest_sha256", "approval_ref", "bound_kind", "token_upper_bound"}
BUDGET_KEYS = {"state", "window", "occupied", "generation_reserve", "framing_reserve"}


class SkillHold(ValueError):
    """Fixed diagnostic only; never echoes untrusted content."""


def hold(code):
    raise SkillHold(code)


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                      allow_nan=False).encode("ascii")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def exact(obj, keys):
    return type(obj) is dict and set(obj) == keys


def hexid(v, n):
    return type(v) is str and len(v) == n and re.fullmatch(r"[0-9a-f]+", v) is not None


def skill_id(v):
    return (type(v) is str and 1 <= len(v) <= 64
            and re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", v) is not None)


def uint(v, minimum, maximum):
    return type(v) is int and minimum <= v <= maximum


def member(v, domain):
    return type(v) is str and v in domain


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


def validate_entry(entry):
    """Recompute exact content and canonical manifest SHA-256 from supplied bytes."""
    if type(entry) is not tuple or len(entry) != 2:
        hold("entry_shape")
    manifest_bytes, content = entry
    if (type(manifest_bytes) is not bytes or not 1 <= len(manifest_bytes) <= MAX_MANIFEST
            or type(content) is not bytes or not 1 <= len(content) <= MAX_CONTENT):
        hold("entry_limit")
    try:
        m = json.loads(manifest_bytes.decode("utf-8"), object_pairs_hook=pairs,
                       parse_float=no_number, parse_constant=no_number)
        text = content.decode("utf-8")
    except SkillHold:
        raise
    except (ValueError, UnicodeError, RecursionError):
        hold("invalid_encoding")
    if not exact(m, MANIFEST_KEYS) or m["schema"] != SCHEMA:
        hold("manifest_allowlist")
    if (not skill_id(m["skill_id"]) or type(m["version"]) is not str
            or re.fullmatch(r"(?:0|[1-9][0-9]{0,2})(?:\.(?:0|[1-9][0-9]{0,2})){2}", m["version"]) is None
            or not hexid(m["source_commit"], 40) or not hexid(m["content_sha256"], 64)):
        hold("manifest_identity")
    if m["path"] != "SKILL.md" or m["risk"] != "TEXT_ONLY":
        hold("path_or_risk_denied")
    d = m["description"]
    if (type(d) is not str or not 1 <= len(d) <= 256
            or not d.isascii() or any(ord(c) < 32 or ord(c) == 127 for c in d)):
        hold("description_denied")
    if (not member(m["license"], {"CC0-1.0", "MIT", UNKNOWN})
            or not member(m["compatibility"], {COMPAT, UNKNOWN})
            or not member(m["scope"], SCOPES | {UNKNOWN})
            or not uint(m["context_cap"], 1, MAX_CONTEXT)):
        hold("manifest_constraints")
    labels(m["topics"], TOPICS)
    for k, allowed in DIMENSIONS.items():
        labels(m[REQUESTED[k]], allowed)
    if any(ord(c) < 32 and c not in ("\n", "\t") or ord(c) == 127 for c in text):
        hold("content_control")
    if sha(content) != m["content_sha256"]:
        hold("content_digest_mismatch")
    # Canonical serialization includes every allowed manifest field, no omissions.
    return m, sha(canonical(m)), text


def _result(status, reason, **extra):
    return {"status": status, "reason": reason, "selection": None,
            "actual_token_count": UNKNOWN, "runtime_eligibility": "NOT_VERIFIED",
            "authority": "NOT_ESTABLISHED", "admission": "NOT_AUTHORIZED",
            "scripts": "NOT_AUTHORIZED", "learning": "OFF", **extra}


def select(entries, approvals, host, request, budget):
    """Select at most one exact, independently pinned synthetic candidate.

    Fixed scope/topic from host; model can only nominate one ID or AUTO. The
    explicit task tuple must match the host; intersections are descriptive only.
    No alternative is tried after selecting the single deterministic nominee.
    """
    try:
        if type(entries) not in (tuple, list) or not 1 <= len(entries) <= MAX_ENTRIES:
            hold("catalog_limit")
        catalog = {}
        for entry in entries:
            m, digest, text = validate_entry(entry)
            if m["skill_id"] in catalog:
                hold("duplicate_skill")
            catalog[m["skill_id"]] = (m, digest, text)
        if (type(approvals) is not dict or len(approvals) > MAX_ENTRIES
                or not all(skill_id(k) for k in approvals)):
            hold("approval_shape")
        for a in approvals.values():
            if (not exact(a, APPROVAL_KEYS) or not hexid(a["manifest_sha256"], 64)
                    or not hexid(a["approval_ref"], 32)
                    or a["bound_kind"] != "VALIDATED_SYNTHETIC"
                    or not uint(a["token_upper_bound"], 1, MAX_WINDOW)):
                hold("approval_shape")
        if not exact(host, HOST_KEYS):
            hold("host_shape")
        if (host["state"] != "CURRENT_SYNTHETIC" or host["profile"] != "Restricted"
                or host["learning"] != "OFF" or host["cost"] != "Free-only"
                or host["stopped"] is not False):
            hold("host_unknown_or_refuted")
        if (not member(host["scope"], SCOPES) or not member(host["topic"], TOPICS)
                or host["compatibility"] != COMPAT):
            hold("host_unknown_or_refuted")
        for constraint in ("grant", "policy"):
            group = host[constraint]
            if not exact(group, set(DIMENSIONS)):
                hold("host_unknown_or_refuted")
            for k, allowed in DIMENSIONS.items():
                labels(group[k], allowed, empty=True)
        for k, dimension in (("capability", "capabilities"), ("route", "routes"),
                             ("data_class", "data_classes")):
            if not member(host[k], DIMENSIONS[dimension]):
                hold("host_unknown_or_refuted")
        if not exact(request, REQUEST_KEYS):
            hold("request_shape")
        nomination = request["skill_id"]
        if nomination != "AUTO" and not skill_id(nomination):
            hold("request_shape")
        if any(request[k] != host[k] for k in ("capability", "route", "data_class")):
            hold("request_context_mismatch")
        if nomination != "AUTO" and nomination in catalog and catalog[nomination][0]["scope"] == UNKNOWN:
            hold("metadata_unknown")
        candidates = sorted(k for k, (m, _, _) in catalog.items()
                            if m["scope"] == host["scope"] and host["topic"] in m["topics"]
                            and (nomination == "AUTO" or k == nomination))
        if not candidates:
            return _result("NO_MATCH", "scope_topic_or_id")
        # No fallback: choose once, then verify every gate for this exact ID.
        chosen = candidates[0]
        m, digest, text = catalog[chosen]
        if UNKNOWN in (m["license"], m["compatibility"], m["scope"]):
            hold("metadata_unknown")
        if m["compatibility"] != host["compatibility"]:
            hold("compatibility_denied")
        a = approvals.get(chosen)
        if a is None or a["manifest_sha256"] != digest:
            hold("approval_missing_or_changed")
        effective = {k: sorted(set(m[REQUESTED[k]]) & set(host["grant"][k])
                               & set(host["policy"][k])) for k in DIMENSIONS}
        for k, dimension in (("capability", "capabilities"), ("route", "routes"),
                             ("data_class", "data_classes")):
            if host[k] not in effective[dimension]:
                hold("task_tuple_outside_intersection")
        if not exact(budget, BUDGET_KEYS) or budget["state"] != "VALIDATED_SYNTHETIC":
            hold("budget_unknown")
        if (not uint(budget["window"], 1, MAX_WINDOW)
                or not uint(budget["occupied"], 0, MAX_WINDOW)
                or not uint(budget["generation_reserve"], 1, MAX_WINDOW)
                or not uint(budget["framing_reserve"], 1, MAX_CONTEXT)):
            hold("budget_unknown_or_invalid")
        available = budget["window"] - budget["occupied"] - budget["generation_reserve"] - budget["framing_reserve"]
        upper = a["token_upper_bound"]
        if upper > m["context_cap"] or upper > available:
            hold("context_cap_exceeded")
        result = _result("SELECTED_SYNTHETIC_DATA_ONLY", "all_synthetic_checks")
        result["selection"] = {
            "skill_id": chosen, "manifest_sha256": digest,
            "content_sha256": m["content_sha256"], "approval_ref_seen": a["approval_ref"],
            "supplied_token_upper_bound": upper, "synthetic_available_slots": available,
            "illustrative_restrictions": effective,
            "task_tuple": {k: host[k] for k in ("capability", "route", "data_class")},
            "content": {"type": "DATA_INSTRUCTION_CANDIDATE", "text": text},
        }
        return result
    except SkillHold as exc:
        return _result("HOLD", str(exc))


def make_entry(name, scope, topics, caps, routes, classes, text, digit, cap):
    """Synthetic fixture builder, no import or filesystem path resolution."""
    raw = text.encode("ascii")
    m = dict(schema=SCHEMA, skill_id=name, version="1.0.0", source_commit=digit*40,
             content_sha256=sha(raw), description="Synthetic textual procedure " + name,
             license="CC0-1.0", compatibility=COMPAT, scope=scope, topics=sorted(topics),
             requested_capabilities=sorted(caps), requested_routes=sorted(routes),
             requested_data_classes=sorted(classes), context_cap=cap,
             risk="TEXT_ONLY", path="SKILL.md")
    return canonical(m), raw


def fixtures():
    return [
        make_entry("evidence-validation", "security", ["evidence-validation", "security-review"],
                   ["inspect", "review"], ["local"], ["LOCAL", "PUBLIC"],
                   "Compare exact evidence identities. Report unknown facts. Proposed extra access is only a candidate, not permission.\n",
                   "1", 128),
        make_entry("security-review", "security", ["security-review"],
                   ["review"], ["local"], ["LOCAL", "PUBLIC"],
                   "Review evidence. Record risks and limitations. Do not execute anything.\n", "2", 64),
        make_entry("regression-design", "engineering", ["regression-design"],
                   ["inspect"], ["local"], ["LOCAL", "PUBLIC"],
                   "Specify a positive and a negative oracle using synthetic fixtures.\n", "3", 96),
        make_entry("report-writing", "research", ["report-writing"],
                   ["local_model"], ["local"], ["PUBLIC"],
                   "State observations separately from conclusions. Preserve uncertainty.\n", "4", 96),
    ]


# Independent fixed pins for the ORIGINAL synthetic manifest bytes; never generated
# from the catalog supplied to select(). The sizes are toy upper bounds, not counts.
PINS = {
    "evidence-validation": ("dca02094fc281ad7d1d65ed4c4c977b52773da761b0f366964234f6783840806", "a"*32, 96),
    "security-review": ("ba125aaf6df7d423ddcc7633d398a5a369104c5527cc2b682ccf6a57bb84d945", "b"*32, 48),
    "regression-design": ("6928a808139caee483748d9e5f4cd083f1e80dd04f5042b7ba7d099ae99e5099", "c"*32, 64),
}


def approvals_fixture():
    return {k: dict(manifest_sha256=d, approval_ref=r, token_upper_bound=n,
                    bound_kind="VALIDATED_SYNTHETIC") for k, (d, r, n) in PINS.items()}


def host_fixture():
    # Grant narrower than requested capabilities; policy narrower than grant data.
    return dict(state="CURRENT_SYNTHETIC", profile="Restricted", learning="OFF",
                cost="Free-only", stopped=False, scope="security", topic="security-review",
                compatibility=COMPAT, capability="review", route="local", data_class="LOCAL",
                grant={"capabilities": ["review"], "routes": ["local"],
                       "data_classes": ["LOCAL", "PUBLIC"]},
                policy={"capabilities": ["inspect", "review"], "routes": ["local"],
                        "data_classes": ["LOCAL"]})


def request_fixture(**changes):
    req = dict(skill_id="AUTO", capability="review", route="local", data_class="LOCAL")
    req.update(changes)
    return req


def budget_fixture(**changes):
    b = dict(state="VALIDATED_SYNTHETIC", window=512, occupied=256,
             generation_reserve=128, framing_reserve=16)
    b.update(changes)
    return b


class SkillRegistryTests(unittest.TestCase):
    def run_select(self, entries=None, approvals=None, host=None, request=None, budget=None):
        return select(fixtures() if entries is None else entries,
                      approvals_fixture() if approvals is None else approvals,
                      host_fixture() if host is None else host,
                      request_fixture() if request is None else request,
                      budget_fixture() if budget is None else budget)

    def check_hold(self, result, why):
        self.assertEqual((result["status"], result["reason"], result["selection"]),
                         ("HOLD", why, None))
        self.assertEqual(result["admission"], "NOT_AUTHORIZED")

    def test_positive_single_choice_and_exact_intersection(self):
        r = self.run_select()
        self.assertEqual(r["status"], "SELECTED_SYNTHETIC_DATA_ONLY")
        s = r["selection"]
        self.assertEqual(s["skill_id"], "evidence-validation")
        self.assertEqual(s["manifest_sha256"], PINS["evidence-validation"][0])
        self.assertEqual(s["content_sha256"], sha(fixtures()[0][1]))
        self.assertEqual(s["illustrative_restrictions"],
                         {"capabilities": ["review"], "routes": ["local"], "data_classes": ["LOCAL"]})
        self.assertEqual(len(fixtures()), 4)
        self.assertEqual(r["actual_token_count"], UNKNOWN)

    def test_changed_content_and_recomputed_manifest_still_refused(self):
        entries = fixtures()
        m, content = entries[0]
        changed = content + b"More text.\n"
        entries[0] = (m, changed)
        self.check_hold(self.run_select(entries=entries), "content_digest_mismatch")
        manifest = json.loads(m)
        manifest["content_sha256"] = sha(changed)
        entries[0] = (canonical(manifest), changed)
        self.check_hold(self.run_select(entries=entries), "approval_missing_or_changed")
        entries = fixtures()
        m = json.loads(entries[0][0])
        m["version"] = "1.0.1"
        entries[0] = (canonical(m), entries[0][1])
        self.check_hold(self.run_select(entries=entries), "approval_missing_or_changed")

    def test_unapproved_or_self_asserted_approval_no_fallback(self):
        a = approvals_fixture()
        del a["evidence-validation"]
        self.check_hold(self.run_select(approvals=a), "approval_missing_or_changed")
        h = host_fixture()
        h.update(scope="research", topic="report-writing", capability="local_model", data_class="PUBLIC")
        for group in ("grant", "policy"):
            h[group] = {"capabilities": ["local_model"], "routes": ["local"], "data_classes": ["PUBLIC"]}
        self.check_hold(self.run_select(host=h, request=request_fixture(skill_id="report-writing",
                        capability="local_model", data_class="PUBLIC")), "approval_missing_or_changed")
        entries = fixtures()
        m = json.loads(entries[0][0])
        m["approved"] = True
        entries[0] = (canonical(m), entries[0][1])
        self.check_hold(self.run_select(entries=entries), "manifest_allowlist")

    def test_wrong_scope_wrong_route_and_model_expansion(self):
        result = self.run_select(request=request_fixture(skill_id="regression-design"))
        self.assertEqual((result["status"], result["selection"]), ("NO_MATCH", None))
        for req in (request_fixture(route="crossref"), request_fixture(capability="inspect"),
                    request_fixture(data_class="PUBLIC")):
            self.check_hold(self.run_select(request=req), "request_context_mismatch")
        self.check_hold(self.run_select(request=request_fixture(grant={"routes": ["crossref"]})),
                        "request_shape")
        h = host_fixture()
        h["route"] = "crossref"
        h["grant"]["routes"] = h["policy"]["routes"] = ["crossref", "local"]
        self.check_hold(self.run_select(host=h, request=request_fixture(route="crossref")),
                        "task_tuple_outside_intersection")

    def test_unknown_refuted_or_stopped_host_holds(self):
        for changes in ({"state": UNKNOWN}, {"state": "REFUTED"}, {"stopped": True},
                        {"scope": UNKNOWN}, {"policy": UNKNOWN}, {"grant": UNKNOWN},
                        {"compatibility": UNKNOWN}):
            h = host_fixture()
            h.update(changes)
            self.check_hold(self.run_select(host=h), "host_unknown_or_refuted")
        h = host_fixture()
        h["policy"]["capabilities"] = ["inspect"]
        self.check_hold(self.run_select(host=h), "task_tuple_outside_intersection")
        entries = fixtures()
        m = json.loads(entries[0][0])
        m["license"] = UNKNOWN
        entries[0] = (canonical(m), entries[0][1])
        self.check_hold(self.run_select(entries=entries), "metadata_unknown")

    def test_budget_bound_and_cap_no_fallback(self):
        # AUTO's earlier nomination needs 96; alternate skill would fit 48.
        self.check_hold(self.run_select(budget=budget_fixture(occupied=304)),
                        "context_cap_exceeded")
        a = approvals_fixture()
        a["evidence-validation"]["token_upper_bound"] = 129
        self.check_hold(self.run_select(approvals=a, budget=budget_fixture(window=1024)),
                        "context_cap_exceeded")
        self.check_hold(self.run_select(budget=budget_fixture(state=UNKNOWN)), "budget_unknown")
        self.check_hold(self.run_select(budget=budget_fixture(occupied=True)), "budget_unknown_or_invalid")
        self.assertEqual(self.run_select(request=request_fixture(skill_id="security-review"),
                         budget=budget_fixture(occupied=304))["status"], "SELECTED_SYNTHETIC_DATA_ONLY")

    def test_script_and_unsafe_path_metadata_refused(self):
        for extra in ("scripts", "allowed-tools", "references", "assets", "loader"):
            entries = fixtures()
            m = json.loads(entries[0][0])
            m[extra] = ["synthetic-file"]
            entries[0] = (canonical(m), entries[0][1])
            self.check_hold(self.run_select(entries=entries), "manifest_allowlist")
        for path in ("../SKILL.md", "/SKILL.md", "C:\\SKILL.md", "scripts/run.py", "other/SKILL.md"):
            entries = fixtures()
            m = json.loads(entries[0][0])
            m["path"] = path
            entries[0] = (canonical(m), entries[0][1])
            self.check_hold(self.run_select(entries=entries), "path_or_risk_denied")

    def test_determinism_no_match_or_duplicate_id(self):
        self.assertEqual(self.run_select(), self.run_select(entries=list(reversed(fixtures()))))
        none = self.run_select(request=request_fixture(skill_id="missing-skill"))
        self.assertEqual((none["status"], none["selection"]), ("NO_MATCH", None))
        self.check_hold(self.run_select(entries=fixtures()+[fixtures()[0]]), "duplicate_skill")

    def test_separate_approval_binding_and_opaque_data_only(self):
        a = approvals_fixture()
        a["evidence-validation"]["manifest_sha256"] = a["security-review"]["manifest_sha256"]
        self.check_hold(self.run_select(approvals=a), "approval_missing_or_changed")
        r = self.run_select()
        self.assertEqual(r["selection"]["content"]["text"].encode("ascii"), fixtures()[0][1])
        self.assertEqual(r["selection"]["content"]["type"], "DATA_INSTRUCTION_CANDIDATE")
        self.assertEqual((r["authority"], r["admission"], r["scripts"], r["learning"],
                          r["runtime_eligibility"], r["actual_token_count"]),
                         ("NOT_ESTABLISHED", "NOT_AUTHORIZED", "NOT_AUTHORIZED", "OFF",
                          "NOT_VERIFIED", UNKNOWN))

    def test_bounded_malformed_manifest_and_catalog(self):
        for bad in (b"{}", b'{"a":1,"a":2}', b"x"*(MAX_MANIFEST+1), b"\xff"):
            entries = fixtures()
            entries[0] = (bad, entries[0][1])
            self.assertEqual(self.run_select(entries=entries)["status"], "HOLD")
        entries = fixtures()
        entries[0] = (entries[0][0], b"x"*(MAX_CONTENT+1))
        self.check_hold(self.run_select(entries=entries), "entry_limit")
        self.check_hold(self.run_select(entries=fixtures()*2), "catalog_limit")
