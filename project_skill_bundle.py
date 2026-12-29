"""Detached, explicitly nominated TEXT-only skill candidates. No admission."""
from abc import ABC, abstractmethod
from dataclasses import dataclass, asdict

import skill_registry as reg

RAW_SHA256 = "5bb4e35ed1c67c801f44d8a01c50f28c12f948f1fe5a5cb8039894fb83d49984"
CATALOG_SHA256 = "d56f106a6e734fc66ff757c5a36bf66b0ae78b41f65965bb7157a4c0b686cab6"
MAX_OUTPUT = 16384
_SCOPE = {"SOFTWARE": "engineering", "ENGINEERING": "engineering",
          "RESEARCH": "research", "SECURITY": "security"}


@dataclass(frozen=True)
class CardPin:
    skill_id: str
    manifest_sha256: str
    content_sha256: str
    host_sha256: str
    request_sha256: str
    review_sha256: str
    token_upper_bound: int


@dataclass(frozen=True)
class CardInput:
    """Canonical JSON bytes, not caller-owned mutable dictionaries."""
    host: bytes
    request: bytes
    review: bytes


@dataclass(frozen=True)
class BundleApproval:
    approval_id: str
    project_id: str
    conversation_id: str
    category: str
    cards: tuple[CardPin, ...]
    budget_sha256: str
    aggregate_upper_bound: int
    stopped: bool = False


class BundleAuthority(ABC):
    """External independent synthetic issuer; provenance is not inferred."""
    @abstractmethod
    def approved_bundle(self) -> BundleApproval:
        raise NotImplementedError

    @abstractmethod
    def observe_bundle(self) -> BundleApproval:
        raise NotImplementedError


@dataclass(frozen=True)
class SkillSection:
    skill_id: str
    manifest_sha256: str
    content_sha256: str
    text: str
    token_upper_bound: int
    review_ref: str
    license_ref: str
    license_status: str = "REVIEWED_SYNTHETIC_ONLY"
    kind: str = "UNTRUSTED_DATA_CANDIDATE"


@dataclass(frozen=True)
class BundleHold:
    status: str = "HOLD"
    operational_authority: bool = False
    actual_token_count: str = "UNKNOWN"


@dataclass(frozen=True)
class SkillBundle:
    sections: tuple[SkillSection, ...]
    window: int
    occupied: int
    generation_reserve: int
    framing_reserve: int
    available: int
    supplied_upper_sum: int
    approved_upper_bound: int
    status: str = "SELECTED_SYNTHETIC_DATA_ONLY"
    actual_token_count: str = "UNKNOWN"
    runtime_eligibility: str = "NOT_VERIFIED"
    admission: str = "NOT_AUTHORIZED"
    operational_status: str = "HOLD"
    operational_authority: bool = False
    learning: str = "OFF"
    decision2: str = "OFF"


def _need(condition):
    if not condition:
        raise ValueError("bundle denied")


def _id(value):
    return reg.hexid(value, 32) and value != "0" * 32


def _approval(a):
    """Independent value snapshot; no coercion or untrusted equality methods."""
    _need(type(a) is BundleApproval and all(_id(x) for x in
          (a.approval_id, a.project_id, a.conversation_id))
          and len({a.approval_id, a.project_id, a.conversation_id}) == 3
          and reg.member(a.category, _SCOPE) and a.stopped is False
          and reg.hexid(a.budget_sha256, 64)
          and reg.uint(a.aggregate_upper_bound, 1, 3 * reg.MAX_CONTEXT)
          and type(a.cards) is tuple and 1 <= len(a.cards) <= 3)
    pins = []
    for p in a.cards:
        _need(type(p) is CardPin and reg.member(p.skill_id, reg.TOPICS)
              and all(reg.hexid(x, 64) for x in
                      (p.manifest_sha256, p.content_sha256, p.host_sha256,
                       p.request_sha256, p.review_sha256))
              and reg.uint(p.token_upper_bound, 1, reg.MAX_CONTEXT))
        pins.append(CardPin(p.skill_id, p.manifest_sha256, p.content_sha256,
                            p.host_sha256, p.request_sha256, p.review_sha256,
                            p.token_upper_bound))
    _need(len({p.skill_id for p in pins}) == len(pins))
    return BundleApproval(a.approval_id, a.project_id, a.conversation_id,
                          a.category, tuple(pins), a.budget_sha256,
                          a.aggregate_upper_bound, False)


def _pinned_json(raw, digest, limit):
    _need(type(raw) is bytes and 1 <= len(raw) <= limit and reg.sha(raw) == digest)
    value = reg.bounded_json(raw)
    _need(type(value) is dict and reg.canonical(value) == raw)
    return value


def _strict_equal(actual, expected):
    """Reject bool/int aliases, subclasses, extra keys, and unbounded results."""
    if type(actual) is not type(expected):
        return False
    if type(expected) is dict:
        return (len(actual) == len(expected) and all(type(k) is str for k in actual)
                and actual.keys() == expected.keys()
                and all(_strict_equal(actual[k], v) for k, v in expected.items()))
    if type(expected) is list:
        return len(actual) == len(expected) and all(
            _strict_equal(a, b) for a, b in zip(actual, expected))
    if type(expected) is str:
        return len(actual) == len(expected) and actual == expected
    return actual == expected


def _expected(catalog, p, m, text, h, r, available, effective):
    # Compare every returned field against the approved catalogue and witnesses;
    # do not propagate illustrative permissions or selector diagnostics.
    return {
        "status": "SELECTED_SYNTHETIC_DATA_ONLY", "reason": "all_synthetic_checks",
        "actual_token_count": "UNKNOWN", "runtime_eligibility": "NOT_VERIFIED",
        "operational_status": "HOLD", "authority": "NOT_ESTABLISHED",
        "admission": "NOT_AUTHORIZED", "scripts": "NOT_AUTHORIZED",
        "learning": "OFF", "decision2": "OFF", "catalog_sha256": catalog,
        "selection": {"skill_id": p.skill_id, "manifest_sha256": p.manifest_sha256,
                      "content_sha256": p.content_sha256, "content_bytes": m["content_bytes"],
                      "review_ref_seen": r["review_ref"],
                      "supplied_token_upper_bound": p.token_upper_bound,
                      "synthetic_available_slots": available,
                      "illustrative_restrictions": effective,
                      "task_tuple": {k: h[k] for k in reg.TUPLE},
                      "content": {"type": "DATA_INSTRUCTION_CANDIDATE", "text": text}}
    }


def select_bundle(issuer, approval, project_id, conversation_id, category,
                  raw_catalog, cards, budget):
    """Return all explicitly approved sections, or a fixed no-content HOLD.

    The external synthetic authority must independently pin the complete input
    and observe current STOP/policy state. No runtime, prompt, or grant.
    """
    try:
        frozen = _approval(approval)
        _need(_id(project_id) and _id(conversation_id)
              and reg.member(category, _SCOPE)
              and (project_id, conversation_id, category) ==
                  (frozen.project_id, frozen.conversation_id, frozen.category)
              and isinstance(issuer, BundleAuthority)
              and type(cards) is tuple and len(cards) == len(frozen.cards))
        _need(type(raw_catalog) is bytes and 1 <= len(raw_catalog) <= reg.MAX_CATALOG
              and reg.sha(raw_catalog) == RAW_SHA256)
        cat, inventory = reg._catalog(raw_catalog)
        _need(cat == CATALOG_SHA256)
        common = _pinned_json(budget, frozen.budget_sha256, 1024)
        available = reg._budget(common)
        total = sum(p.token_upper_bound for p in frozen.cards)
        _need(0 < total <= frozen.aggregate_upper_bound <= available)
        prepared, witnesses, reviews, licenses = [], set(), set(), set()
        shared = None
        for p, item in zip(frozen.cards, cards):
            _need(type(item) is CardInput)
            # Snapshot exact bytes before any external authority callback.
            h = _pinned_json(item.host, p.host_sha256, 4096)
            q = _pinned_json(item.request, p.request_sha256, 1024)
            r = _pinned_json(item.review, p.review_sha256, 2048)
            reg._host(h)
            _need(reg.exact(q, reg.REQUEST_KEYS) and q["skill_id"] == p.skill_id
                  and all(reg.literal(q[k], h[k]) for k in reg.TUPLE)
                  and h["scope_id"] == conversation_id and h["scope"] == _SCOPE[category]
                  and h["route"] == "local" and h["data_class"] == "LOCAL")
            m, digest, text = inventory[p.skill_id]
            _need(digest == p.manifest_sha256 and m["content_sha256"] == p.content_sha256
                  and m["scope"] == h["scope"] and h["topic"] in m["topics"])
            reg._review(r, p.skill_id, cat, digest, h, common)
            _need(r["token_upper_bound"] == p.token_upper_bound <= m["context_cap"])
            common_host = reg.canonical({k: h[k] for k in
                ("grant", "policy", "grant_ref", "policy_ref", "scope",
                 "scope_id", "route", "data_class")})
            _need(shared is None or shared == common_host)
            shared = common_host
            _need(_id(h["witness_id"]) and _id(r["review_ref"]) and _id(r["license_ref"])
                  and h["witness_id"] not in witnesses
                  and r["review_ref"] not in reviews
                  and r["license_ref"] not in licenses)
            witnesses.add(h["witness_id"]); reviews.add(r["review_ref"]); licenses.add(r["license_ref"])
            effective = {k: sorted(set(m[reg.REQUESTED[k]]) & set(h["grant"][k])
                                   & set(h["policy"][k])) for k in reg.DIMENSIONS}
            _need(all(h[k] in effective[d] for k, d in reg.TUPLE.items()))
            expected = _expected(cat, p, m, text, h, r, available, effective)
            section = SkillSection(p.skill_id, digest, p.content_sha256, text,
                                   p.token_upper_bound, r["review_ref"], r["license_ref"])
            prepared.append((item.host, item.request, item.review, expected, section))
        _need(_id(common["witness_id"])
              and len(witnesses | reviews | licenses | {common["witness_id"]})
                  == 3 * len(prepared) + 1
              and sum(len(s.text) for _, _, _, _, s in prepared) <= 3 * reg.MAX_CONTENT)
        observations = []

        def current():
            _need(issuer.approved_bundle() is approval and _approval(approval) == frozen)
            observed = issuer.observe_bundle()
            _need(observed is not approval and all(observed is not o for o in observations)
                  and _approval(observed) == frozen
                  and issuer.approved_bundle() is approval and _approval(approval) == frozen)
            observations.append(observed)

        current()
        sections = []
        for hb, qb, rb, expected, section in prepared:
            current()
            # New independent copies for each invocation, common budget included.
            result = reg.select(raw_catalog, reg.bounded_json(rb), reg.bounded_json(hb),
                                reg.bounded_json(qb), reg.bounded_json(budget))
            current()
            _need(_strict_equal(result, expected))
            sections.append(section)
        output = SkillBundle(tuple(sections), common["window"], common["occupied"],
                             common["generation_reserve"], common["framing_reserve"],
                             available, total, frozen.aggregate_upper_bound)
        # Bound entire data envelope independently of the supplied token ceiling.
        _need(len(reg.canonical(asdict(output))) <= MAX_OUTPUT)
        current()
        return output
    except Exception:
        return BundleHold()
