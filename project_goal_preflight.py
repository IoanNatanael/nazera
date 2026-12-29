"""Detached, synthetic P-only goal preparation: data, never a Director.

The caller supplies a trusted cooperating fixture owner. No production
registration, planner, prompt, mission, model, route, grant or persistence.
"""
from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass
import hashlib
import json
import re
import threading

import execution_authority as authority
import restricted_policy
import security_state as host
from project_scope import _id, _revision, _text, ScopeError, ConversationSummary, ConversationView
from project_read_only_http import _FixtureReadBinding
from project_fixture_draft_http import _FixtureDraftBinding, _store, _selected
from project_native_transaction_owner import ProtectedFixtureStore, _ProtectedLease

MAX_GOAL_CHARS = 5000  # existing autonomous_engine.MAX_GOAL, no runtime import
MAX_PREVIEW_BYTES = 4096
CATEGORIES = ("SOFTWARE", "ENGINEERING", "RESEARCH")


@dataclass(frozen=True, slots=True)
class GoalSelection:
    project_id: str
    conversation_id: str
    revision: int
    draft_sha256: str
    category: str


@dataclass(frozen=True, slots=True)
class GoalApproval:
    owner: object
    server: object
    mode: str
    generation: str
    read: _FixtureReadBinding
    draft: _FixtureDraftBinding
    lease: object
    pin_identity: host.FixtureIdentity
    verifier: object
    exclusions: tuple
    stop_latch: object
    selection: GoalSelection


class GoalFixtureOwner(ABC):
    """External fixture approval and fresh, independently observed state.

    No native root/principal proof and no authority against hostile local
    Python. The fixture owner, not browser/model text, chooses the category
    and exact selected saved revision/digest.
    """
    def __init__(self):
        self._binding = None
        self._bind_lock = threading.Lock()

    @abstractmethod
    def approved_goal(self) -> GoalApproval: ...

    @abstractmethod
    def observe_goal(self) -> GoalApproval: ...


@dataclass(frozen=True, slots=True)
class GoalBinding:
    owner: GoalFixtureOwner
    approval: GoalApproval


@dataclass(frozen=True, slots=True)
class GoalHold:
    status: str = "HOLD"
    operational_authority: bool = False
    actual_budget: str = "UNKNOWN"


@dataclass(frozen=True, slots=True)
class GoalPreview:
    version: str
    status: str
    category: str
    operational_authority: bool
    actual_budget: str
    semantic_assessment: str
    prerequisite_status: str
    checklist: tuple[str, ...]
    deliverable_types: tuple[str, ...]
    evidence_types: tuple[str, ...]
    missing_prerequisite_types: tuple[str, ...]
    capability_concepts: tuple[str, ...]


def _deny():
    raise ScopeError("HOLD_DENIED")


def _selection(s):
    if type(s) is not GoalSelection:
        _deny()
    _id(s.project_id)
    _id(s.conversation_id)
    _revision(s.revision)
    if (type(s.draft_sha256) is not str or re.fullmatch(r"[a-f0-9]{64}",s.draft_sha256) is None
            or type(s.category) is not str or s.category not in CATEGORIES):
        _deny()
    return s


def _same(a,b):
    if (type(a) is not GoalApproval or type(b) is not GoalApproval or a is b
            or type(a.pin_identity) is not host.FixtureIdentity
            or type(b.pin_identity) is not host.FixtureIdentity):
        return False
    return (all(getattr(a,k) is getattr(b,k) for k in
                ("owner","server","read","draft","lease","verifier","exclusions","stop_latch"))
            and type(b.mode) is str and a.mode==b.mode
            and type(b.generation) is str and a.generation==b.generation
            and a.pin_identity==b.pin_identity
            and _selection(a.selection)==_selection(b.selection))


def _current(binding,selection,mode,*,bound=True):
    # All mismatched or unapproved request scopes fail before selected read.
    if (type(binding) is not GoalBinding or not isinstance(binding.owner,GoalFixtureOwner)
            or type(mode) is not str or mode!="P"
            or restricted_policy.RESTRICTED_SESSION is not True
            or authority.RESTRICTED_SESSION is not True or restricted_policy.OFFLINE_DEMO is not False):
        _deny()
    owner,a=binding.owner,binding.approval
    if (type(a) is not GoalApproval or a.owner is not owner or type(a.mode) is not str or a.mode!="P"
            or type(a.generation) is not str or re.fullmatch(r"[a-f0-9]{32}",a.generation) is None
            or a.generation=="0"*32 or _selection(selection)!=_selection(a.selection)
            or owner.approved_goal() is not a or (bound and owner._binding is not binding)
            or type(a.read) is not _FixtureReadBinding or type(a.draft) is not _FixtureDraftBinding
            or a.draft.read is not a.read or type(a.read.store) is not ProtectedFixtureStore
            or type(a.read.pin) is not host.FixturePin or type(a.lease) is not _ProtectedLease
            or a.read.store._lease is not a.lease or a.draft.lease is not a.lease
            or a.lease.integrity is not a.read.pin or a.read.pin.identity!=a.pin_identity
            or a.read.store._verifier is not a.verifier or a.read.store._exclusions is not a.exclusions
            or a.verifier is None or type(a.exclusions) is not tuple or not a.exclusions
            or type(a.stop_latch) is not threading.Event or a.stop_latch is not authority._STOP
            or a.read.pin._stop_latch is not a.stop_latch or a.stop_latch.is_set()
            or getattr(a.server,"_project_read_only_fixture",None) is not a.read
            or getattr(a.server,"_project_draft_fixture",None) is not a.draft
            or hasattr(a.server,"_adaptive_budget_preview_fixture")
            or not _same(a,owner.observe_goal())):
        _deny()
    store=_store(a.draft,a.read)
    if (store is not a.read.store or owner.approved_goal() is not a
            or not _same(a,owner.observe_goal())
            or owner.approved_goal() is not a
            or (bound and owner._binding is not binding)
            or store._lease is not a.lease or a.lease.integrity is not a.read.pin
            or store._verifier is not a.verifier or store._exclusions is not a.exclusions
            or a.read.pin._failed or a.read.pin.mode!=2
            or getattr(a.server,"_project_read_only_fixture",None) is not a.read
            or getattr(a.server,"_project_draft_fixture",None) is not a.draft
            or hasattr(a.server,"_adaptive_budget_preview_fixture")
            or restricted_policy.RESTRICTED_SESSION is not True
            or authority.RESTRICTED_SESSION is not True or restricted_policy.OFFLINE_DEMO is not False
            or authority._STOP is not a.stop_latch or a.stop_latch.is_set()
            or a.read.pin.metadata_stop_observed()):
        _deny()
    return store


def _bind_fixture(owner):
    """Explicit, in-process trusted fixture setup only; no default binding."""
    if not isinstance(owner,GoalFixtureOwner):
        _deny()
    a=owner.approved_goal()
    b=GoalBinding(owner,a)
    if type(a) is not GoalApproval or not owner._bind_lock.acquire(False):
        _deny()
    try:
        if owner._binding is not None:
            _deny()
        _current(b,a.selection,"P",bound=False)
        owner._binding=b
        return b
    finally:
        owner._bind_lock.release()


def _read(store,s):
    # Actual NZ470 selected read: composite ownership before scope or draft,
    # one protected read transaction, positive reader exit, no history.
    summary,view=_selected(store,s.project_id,s.conversation_id)
    return _validate_selected(summary,view,s)

def _validate_selected(summary,view,s):
    if (type(summary) is not ConversationSummary or type(view) is not ConversationView
            or summary.id!=s.conversation_id or summary.project_id!=s.project_id
            or view.id!=s.conversation_id or view.project_id!=s.project_id
            or summary.name!=view.name or type(summary.revision) is not int
            or type(view.revision) is not int
            or summary.revision!=s.revision or view.revision!=s.revision):
        _deny()
    text=view.draft
    _text(text,nonblank=True)  # existing 16KiB strict UTF-8 / NUL / nonblank bounds
    if len(text)>MAX_GOAL_CHARS or hashlib.sha256(text.encode("utf-8","strict")).hexdigest()!=s.draft_sha256:
        _deny()
    return text


def _template(category):
    # Pure fixed human-readable descriptions of existing capability concepts,
    # not executable action dictionaries, model prompts or tool arguments.
    if category=="SOFTWARE":
        checklist=(
            "Define exact inputs, expected outputs, failure cases and acceptance tests before implementation.",
            "Prepare the smallest implementation and self-authored tests; isolated lab only after separate qualification and approval.",
            "Compare independent test outcomes with expected results; document version, usage and limitations before finalizing."
        )
        deliverables=("SOURCE_CHANGE","ACCEPTANCE_TESTS","TEST_LOG","USAGE_AND_LIMITS")
        evidence=("EXPECTED_ORACLES","ACTUAL_TEST_RESULTS","ARTIFACT_INTEGRITY","INDEPENDENT_REVIEW")
        missing=("AUTHORIZED_SOURCE_SCOPE","EXPLICIT_ACCEPTANCE_CRITERIA","QUALIFIED_ISOLATED_LAB",
                 "SEPARATE_EXECUTION_APPROVAL","CONFIRMED_BUDGET")
        concepts=("lab","inspect","review","finish","stop")
    elif category=="ENGINEERING":
        checklist=(
            "Specify units, input ranges, assumptions, analytical reference and tolerance; separate assumptions from measured data.",
            "Prepare a bounded calculation; choose ISA or an approved simulation template only when applicable and separately authorized.",
            "Independently compare calculated values with the reference; prepare tables/graphs, report deviations and model limitations."
        )
        deliverables=("PARAMETERS_WITH_UNITS","CALCULATION_OR_SIMULATION_RESULTS","TABLE_OR_GRAPH","ENGINEERING_REPORT")
        evidence=("ANALYTICAL_REFERENCE","INPUT_ASSUMPTIONS","NUMERIC_DELTAS_AND_TOLERANCES","ARTIFACT_INTEGRITY")
        missing=("UNIT_AND_RANGE_DEFINITION","REFERENCE_AND_TOLERANCE","QUALIFIED_TEMPLATE_IF_REQUIRED",
                 "SEPARATE_EXECUTION_APPROVAL","CONFIRMED_BUDGET")
        concepts=("calculate","isa","simulate","inspect","review","finish","stop")
    elif category=="RESEARCH":
        checklist=(
            "Define the research question, inclusion criteria and source types; obtain separate consent for any public query.",
            "Record bibliographic metadata, publisher/DOI identity and source provenance; distinguish metadata from accessed full text.",
            "Compare agreement, contradictions and limitations; prepare citations and report only evidence-supported claims."
        )
        deliverables=("RESEARCH_QUESTION_AND_CRITERIA","SOURCE_CATALOGUE","EVIDENCE_COMPARISON","CITATION_REPORT")
        evidence=("SOURCE_IDENTITY","METADATA_VERSUS_FULL_TEXT_STATUS","CONTRADICTIONS_AND_LIMITATIONS","CITATION_TRACE")
        missing=("INCLUSION_CRITERIA","APPROVED_PUBLIC_QUERY_IF_NEEDED","FULL_TEXT_ACCESS_IF_NEEDED",
                 "SEPARATE_EXECUTION_APPROVAL","CONFIRMED_BUDGET")
        concepts=("research","inspect","review","finish","stop")
    else:
        _deny()
    result=GoalPreview("project_goal_preflight_v1","DATA_ONLY",category,False,"UNKNOWN",
                       "NOT_PERFORMED","UNCONFIRMED_TYPES_ONLY",checklist,deliverables,
                       evidence,missing,concepts)
    if len(json.dumps(asdict(result),ensure_ascii=False,allow_nan=False).encode("utf-8"))>MAX_PREVIEW_BYTES:
        _deny()
    return result


def preview(binding=None,selection=None,*,mode=None):
    """No mutation or inference. Only two exact positive selected draft reads.

    The literal objective remains in its existing local draft. Prerequisite
    types are unconfirmed, not factual assessments of supplied material.
    A later brief/mission needs separate explicit approval.
    """
    try:
        from project_pump_input import _PINS,_LOCK
        with _LOCK:
            if binding.approval.read.pin in _PINS:_deny()
        store=_current(binding,selection,mode)
        first=_read(store,selection)
        if _current(binding,selection,mode) is not store:
            _deny()
        result=_template(selection.category)
        if _current(binding,selection,mode) is not store or _read(store,selection)!=first:
            _deny()
        if _current(binding,selection,mode) is not store:
            _deny()
        return result
    except Exception:
        return GoalHold()
