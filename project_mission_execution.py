"""Private claim and separately approved bounded selected offline recipe.
No public START, resume, arbitrary result or download capability.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, replace, field, asdict
import threading
import time
import weakref
import project_mission_handoff as hand
import project_mission_handoff_schema as mh
import project_mission_execution_schema as schema
import security_state as host
from security_control import LAUNCH_GATE
from adaptive_resource_budget import Account, Route

_LOCK=threading.Lock()
_SPENT=weakref.WeakSet()
_ATTR='_project_mission_execution_fixture'

@dataclass(frozen=True,slots=True)
class Approval:
    binding: hand._DemoBinding
    claim: mh.Claim
    association: mh.Association
    permit: hand.ReadPermit
    consent_id: str
    session: hand.Session
    expires_ns: int
    limits: tuple=(4,0,0,3,180)

@dataclass(frozen=True,slots=True)
class LocalTurnApproval:
    binding: hand._LocalBinding
    claim: mh.Claim
    association: mh.Association
    permit: hand.ReadPermit
    consent_id: str
    session: hand.Session
    expires_ns: int
    limits: tuple=(4,1,0,1,600)
    route: str='local'
    model: str='fixture-inert'
    recipe: str='LOCAL_TURN_RECIPE_V1'
    # Independent current ready anchor, not a caller-derived start request.
    ready_pair: host.SnapshotPair|None=None
    anchor_sha256: str=''
    run_sha256: str|None=None

@dataclass(frozen=True,slots=True)
class SoftwareClaimApproval:
    binding: hand._SoftwareBinding
    claim: mh.Claim
    association: mh.Association
    permit: hand.ReadPermit
    consent_id: str
    session: hand.Session
    expires_ns: int
    ready_pair: host.SnapshotPair
    anchor_sha256: str
    policy_sha256: str
    source_sha256: str
    recipe: str='SOFTWARE_CSV_VALIDATOR_V1'
    limits: tuple=(4,0,0,1,180)
    run_sha256: str|None=None

@dataclass(frozen=True,slots=True)
class SoftwareClaimSpent:
    approval: SoftwareClaimApproval
    disposition: str='SPENT'

@dataclass(frozen=True,slots=True)
class ResearchClaimApproval:
    binding: hand._ResearchBinding
    claim: mh.Claim
    association: mh.Association
    permit: hand.ReadPermit
    consent_id: str
    session: hand.Session
    expires_ns: int
    ready_pair: host.SnapshotPair
    anchor_sha256: str
    policy_sha256: str
    input_pins: tuple
    recipe: str='RESEARCH_BIBLIOGRAPHY_V1'
    limits: tuple=(4,0,0,1,180)

@dataclass(frozen=True,slots=True)
class ResearchClaimSpent:
    approval: ResearchClaimApproval
    disposition: str='SPENT'

@dataclass(frozen=True,slots=True)
class ResearchPublicationClaimApproval(ResearchClaimApproval):
    run_sha256: str=''

@dataclass(frozen=True,slots=True)
class ResearchPublicationClaimSpent:
    approval: ResearchPublicationClaimApproval
    disposition: str='SPENT'

@dataclass(frozen=True,slots=True)
class PumpPublicationClaimApproval:
    binding: hand._PumpBinding
    claim: mh.Claim
    association: mh.Association
    permit: hand.ReadPermit
    consent_id: str
    session: hand.Session
    expires_ns: int
    ready_pair: host.SnapshotPair
    anchor_sha256: str
    policy_sha256: str
    input_pins: tuple
    run_sha256: str
    recipe: str='PUMP_SYSTEM_DEMAND_V1'
    limits: tuple=(4,0,0,1,180)

@dataclass(frozen=True,slots=True)
class PumpPublicationClaimSpent:
    approval: PumpPublicationClaimApproval
    disposition: str='SPENT'

@dataclass(frozen=True,slots=True)
class GeminiTurnProof:
    scope: str
    source_sha256: str
    project_id: str
    conversation_id: str
    mission_id: str
    generation: str
    saved_revision: int
    goal_sha256: str
    export_approval_id: str
    export_scope: str
    data_class: str
    export_approved: bool
    synthetic_only: bool
    model: str
    shared_id: str
    account: Account
    route: Route
    as_of: int
    expires: int
    input_upper: int
    total_upper: int

@dataclass(frozen=True,slots=True)
class GeminiPublicExport:
    approval_id: str
    scope: str
    data_class: str
    project_id: str
    conversation_id: str
    mission_id: str
    generation: str
    saved_revision: int
    goal_sha256: str
    expires_ns: int
    approved: bool
    synthetic_only: bool

@dataclass(frozen=True,slots=True)
class GeminiTurnApproval:
    binding: hand._GeminiBinding
    claim: mh.Claim
    association: mh.Association
    permit: hand.ReadPermit
    consent_id: str
    session: hand.Session
    expires_ns: int
    proof: GeminiTurnProof
    export: GeminiPublicExport
    limits: tuple=(4,0,1,1,600)
    route: str='gemini:gemini-4-hydrogen'
    model: str='gemini-4-hydrogen'
    recipe: str='GEMINI_TURN_CLAIM_V1'
    ready_pair: host.SnapshotPair|None=None
    anchor_sha256: str=''
    run_sha256: str|None=None

@dataclass(frozen=True,slots=True)
class GeminiTurnSpent:
    approval: GeminiTurnApproval
    disposition: str='SPENT'

@dataclass(frozen=True,slots=True)
class LocalTurnSpent:
    approval: LocalTurnApproval
    disposition: str='SPENT'

@dataclass(frozen=True,slots=True)
class Spent:
    approval: Approval
    disposition: str='SPENT'

class Owner(ABC):
    def __init__(self):
        self._binding=None
        self._active=None
        self._entered=False
    @abstractmethod
    def approved_execution(self): ...
    @abstractmethod
    def observe_execution(self): ...
    @abstractmethod
    def consume_execution(self,approval): ...

class GeminiClaimOwner(Owner):
    """Separate explicit public synthetic export observation, not a route grant."""
    @abstractmethod
    def approved_export(self): ...
    @abstractmethod
    def observe_export(self): ...

@dataclass(frozen=True,slots=True)
class Binding:
    owner: Owner
    approval: Approval

@dataclass(frozen=True,slots=True)
class LocalTurnBinding:
    owner: Owner
    approval: LocalTurnApproval

@dataclass(frozen=True,slots=True)
class GeminiTurnBinding:
    owner: Owner
    approval: GeminiTurnApproval

@dataclass(frozen=True,slots=True)
class SoftwareClaimBinding:
    owner: Owner
    approval: SoftwareClaimApproval

class ResearchClaimOwner(Owner):
    """Independent claim-only port; no run or historical authority."""

@dataclass(frozen=True,slots=True)
class ResearchClaimBinding:
    owner: Owner
    approval: ResearchClaimApproval

@dataclass(frozen=True,slots=True)
class ResearchPublicationClaimBinding:
    owner: ResearchClaimOwner
    approval: ResearchPublicationClaimApproval

class PumpClaimOwner(Owner):
    """Independent publication claim issuer, no adoption of READY."""

@dataclass(frozen=True,slots=True)
class PumpPublicationClaimBinding:
    owner: PumpClaimOwner
    approval: PumpPublicationClaimApproval

@dataclass(frozen=True,slots=True)
class _Admission:
    binding: Binding
    receipt: Spent
    before: host.SnapshotPair
    anchor: bytes

@dataclass(frozen=True,slots=True)
class Receipt:
    status: str
    execution: str
    operational_authority: bool=False
    mission_id: str|None=None

HOLD=Receipt('HOLD','HOLD_NOT_STARTED')
UNCERTAIN=Receipt('HOLD','UNCERTAIN')

def _deny():hand._deny()

def _gemini_proof(a):
    # Prospective independent synthetic observations ONLY. No quota DB, registry,
    # credentials, or actual project-wide provider entitlement are consulted.
    import adaptive_resource_budget as budget
    p=a.proof
    budget._shape(p,GeminiTurnProof)
    c=a.claim;r=p.route;account=p.account;export=a.export
    budget._shape(export,GeminiPublicExport)
    if (export.approval_id!=p.export_approval_id or export.scope!=p.export_scope or export.data_class!='PUBLIC'
            or export.approved is not True or export.synthetic_only is not True
            or (export.project_id,export.conversation_id,export.mission_id,export.generation,export.saved_revision,export.goal_sha256)!=
               (c.project_id,c.conversation_id,c.mission_id,c.owner_generation,c.saved_revision,c.draft_sha256)
            or not time.monotonic_ns()<export.expires_ns<=time.monotonic_ns()+300_000_000_000):_deny()
    now=int(time.time())
    if (p.scope!='SYNTHETIC_GEMINI_CLAIM_V1' or p.synthetic_only is not True
            or p.data_class!='PUBLIC' or p.export_scope!='SYNTHETIC_PUBLIC_GOAL_ONLY' or p.export_approved is not True
            or p.model!=hand.ready.GEMINI_TURN_MODEL or not budget.pin(p.source_sha256)
            or not budget.ident(p.shared_id) or not budget.ident(p.export_approval_id)
            or p.export_approval_id in (c.approval_id,c.mission_id,a.consent_id,a.binding.goal.approval.read.pin._handoff_source)
            or (p.project_id,p.conversation_id,p.mission_id,p.generation,p.saved_revision,p.goal_sha256)!=
               (c.project_id,c.conversation_id,c.mission_id,c.owner_generation,c.saved_revision,c.draft_sha256)
            or c.draft_sha256!=mh.digest(hand.ready.GEMINI_TURN_GOAL)
            or not p.as_of<=now<p.expires<=p.as_of+budget.MAX_AGE
            or account.provider!='gemini' or account.entitlement!='FREE' or account.entitlement_verified is not True
            or account.binding_verified is not True or not budget.ident(account.account_id)
            or r.route_id!=hand.ready.GEMINI_TURN_ROUTE or r.account_id!=account.account_id
            or r.config_sha256!=account.config_sha256 or not budget.pin(r.config_sha256) or not budget.ident(r.family_id)
            or r.eligible is not True or r.tier!='FREE' or r.zero_price is not True or r.no_fallback is not True
            or (r.as_of,r.expires)!=(p.as_of,p.expires) or (account.as_of,account.expires)!=(p.as_of,p.expires)
            or r.cooldown_until is None or r.cooldown_until>now
            or (r.context_window,r.input_limit,r.max_output)!=(32768,16000,4096)
            or any(v is not None for v in (r.neurons_manual,r.neurons_input_rate,r.neurons_output_rate))
            or not budget.integer(p.input_upper,1,r.input_limit)
            or not budget.integer(p.total_upper,p.input_upper+r.max_output,32768)):_deny()
    # Check every independently supplied window without adding overlapping
    # scopes or treating the hard input+total bounds as measured usage.
    for q in (account.shared,account.account,r.model):
        if q is None or q.as_of!=p.as_of:_deny()
        left=budget._window_set(q,now)
        if set(left)!={'rpm','tpm','rpd'} or left['rpm']<1 or left['rpd']<1 or left['tpm']<p.input_upper:_deny()
    return mh.digest(mh.canonical(asdict(p)))

def _claim_component(b):
    return {Binding:'selected_claim',LocalTurnBinding:'local_claim',GeminiTurnBinding:'gemini_claim',SoftwareClaimBinding:'software_claim',ResearchClaimBinding:'research_claim',ResearchPublicationClaimBinding:'research_claim',PumpPublicationClaimBinding:'pump_claim'}[type(b)]

def _claim_spent_type(b):
    return {Binding:Spent,LocalTurnBinding:LocalTurnSpent,GeminiTurnBinding:GeminiTurnSpent,SoftwareClaimBinding:SoftwareClaimSpent,ResearchClaimBinding:ResearchClaimSpent,ResearchPublicationClaimBinding:ResearchPublicationClaimSpent,PumpPublicationClaimBinding:PumpPublicationClaimSpent}[type(b)]

def _current(b,*,bound=True,_ready_run=None):
    if _ready_run is not None:
        from project_pump_ready_run import validate_context,callback_guard
        st=validate_context(_ready_run,b)
        with callback_guard(st._lease.integrity):
            return _current_fields(b,bound=bound,_ready_run=_ready_run)
    return _current_fields(b,bound=bound)

def _current_fields(b,*,bound=True,_ready_run=None):
    local=type(b) is LocalTurnBinding
    gemini=type(b) is GeminiTurnBinding
    pump_b=type(b) is PumpPublicationClaimBinding
    research_b=type(b) is ResearchPublicationClaimBinding
    research_claim=type(b) in (ResearchClaimBinding,ResearchPublicationClaimBinding)
    software=type(b) is SoftwareClaimBinding
    if type(b) not in (Binding,LocalTurnBinding,GeminiTurnBinding,SoftwareClaimBinding,ResearchClaimBinding,ResearchPublicationClaimBinding,PumpPublicationClaimBinding) or not isinstance(b.owner,Owner) or type(b.approval) is not (PumpPublicationClaimApproval if pump_b else ResearchPublicationClaimApproval if research_b else ResearchClaimApproval if research_claim else SoftwareClaimApproval if software else GeminiTurnApproval if gemini else LocalTurnApproval if local else Approval):_deny()
    a=b.approval; p=a.permit; h=a.binding
    if _ready_run is not None:
        from project_pump_ready_run import _PREFLIGHT,_Preflight
        if (not pump_b or type(_ready_run) is not _Preflight or _PREFLIGHT.get(h.goal.approval.read.pin) is not _ready_run
                or _ready_run.permit.binding is not b or not _ready_run.observing):_deny()
    if pump_b and hand.pump_input_isolated(h.goal.approval.server) and _ready_run is None:_deny()
    if software:
        from software_execution_policy import IDENTITY
        from project_mission_software_schema import SOURCE_SHA256
        if (type(a.policy_sha256) is not str or a.policy_sha256!=IDENTITY
                or type(a.source_sha256) is not str or a.source_sha256!=SOURCE_SHA256
                or a.run_sha256 is not None and not mh.hexvalue(a.run_sha256,64)
                or type(a.recipe) is not str or a.recipe!='SOFTWARE_CSV_VALIDATOR_V1'
                or type(a.ready_pair) is not host.SnapshotPair or not mh.hexvalue(a.ready_pair.ledger_sha256,64)
                or not mh.hexvalue(a.ready_pair.metadata_sha256,64) or not mh.hexvalue(a.anchor_sha256,64)):_deny()
    if research_claim:
        if research_b and not mh.hexvalue(a.run_sha256,64):_deny()
        if not isinstance(b.owner,ResearchClaimOwner) or type(h) is not hand._ResearchBinding or b.owner is h.owner or b.owner is h.goal.owner:_deny()
        from research_execution_policy import IDENTITY
        from project_mission_research_schema import INPUT_PINS
        if (type(a.policy_sha256) is not str or a.policy_sha256!=IDENTITY
                or type(a.input_pins) is not tuple or a.input_pins!=INPUT_PINS
                or any(type(row) is not tuple or len(row)!=3 or type(row[0]) is not str
                       or type(row[1]) is not int or type(row[2]) is not str for row in a.input_pins)
                or type(a.recipe) is not str or a.recipe!='RESEARCH_BIBLIOGRAPHY_V1'
                or type(a.ready_pair) is not host.SnapshotPair or not mh.hexvalue(a.ready_pair.ledger_sha256,64)
                or not mh.hexvalue(a.ready_pair.metadata_sha256,64) or not mh.hexvalue(a.anchor_sha256,64)):_deny()
    if pump_b:
        if not mh.hexvalue(a.run_sha256,64):_deny()
        if not isinstance(b.owner,PumpClaimOwner) or type(h) is not hand._PumpBinding or b.owner is h.owner or b.owner is h.goal.owner:_deny()
        from pump_execution_policy import IDENTITY
        from project_mission_pump_schema import INPUT_PINS
        if (type(a.policy_sha256) is not str or a.policy_sha256!=IDENTITY
                or type(a.input_pins) is not tuple or a.input_pins!=INPUT_PINS
                or any(type(row) is not tuple or len(row)!=3 or type(row[0]) is not str
                       or type(row[1]) is not int or type(row[2]) is not str for row in a.input_pins)
                or type(a.recipe) is not str or a.recipe!='PUMP_SYSTEM_DEMAND_V1'
                or type(a.ready_pair) is not host.SnapshotPair or not mh.hexvalue(a.ready_pair.ledger_sha256,64)
                or not mh.hexvalue(a.ready_pair.metadata_sha256,64) or not mh.hexvalue(a.anchor_sha256,64)):_deny()
    if local and (a.route!='local' or a.model!='fixture-inert' or a.recipe!='LOCAL_TURN_RECIPE_V1'
                  or type(a.route) is not str or type(a.model) is not str or type(a.recipe) is not str
                  or type(a.ready_pair) is not host.SnapshotPair or not mh.hexvalue(a.ready_pair.ledger_sha256,64)
                  or not mh.hexvalue(a.ready_pair.metadata_sha256,64) or not mh.hexvalue(a.anchor_sha256,64)
                  or a.run_sha256 is not None and not mh.hexvalue(a.run_sha256,64)):_deny()
    if gemini and (type(a.route) is not str or a.route!=hand.ready.GEMINI_TURN_ROUTE or type(a.model) is not str or a.model!=hand.ready.GEMINI_TURN_MODEL
                   or type(a.recipe) is not str or a.recipe!='GEMINI_TURN_CLAIM_V1'
                   or type(a.ready_pair) is not host.SnapshotPair or not mh.hexvalue(a.ready_pair.ledger_sha256,64)
                   or not mh.hexvalue(a.ready_pair.metadata_sha256,64) or not mh.hexvalue(a.anchor_sha256,64)
                   or a.run_sha256 is not None and not mh.hexvalue(a.run_sha256,64)):_deny()
    if (type(h) is not (hand._PumpBinding if pump_b else hand._ResearchBinding if research_claim else hand._SoftwareBinding if software else hand._GeminiBinding if gemini else hand._LocalBinding if local else hand._DemoBinding) or type(p) is not hand.ReadPermit
            or type(a.claim) is not mh.Claim or type(a.association) is not mh.Association
            or p.claim!=a.claim or a.association.mission_id!=a.claim.mission_id
            or not mh.hexvalue(a.consent_id,32) or a.consent_id in (a.claim.approval_id,a.claim.mission_id)
            or type(a.limits) is not tuple or a.limits!=((4,0,0,1,180) if software or research_claim or pump_b else (4,0,1,1,600) if gemini else (4,1,0,1,600) if local else (4,0,0,3,180))
            or any(type(x) is not int for x in a.limits)
            or type(a.expires_ns) is not int or not time.monotonic_ns()<a.expires_ns<=time.monotonic_ns()+300_000_000_000):_deny()
    server=h.goal.approval.server
    if (bound and (b.owner._binding is not b or getattr(server,_ATTR,None) is not b)):_deny()
    if b.owner.approved_execution() is not a:_deny()
    observed=b.owner.observe_execution()
    if (type(observed) is not type(a) or observed is a or observed!=a
            or observed.binding is not h or observed.permit is not p):_deny()
    if h.approval is None or a.claim.mission_id!=h.approval.mission_id or a.claim.approval_id!=h.approval.approval_id:_deny()
    if local or gemini or software or research_claim or pump_b:
        sel=h.goal.approval.selection
        if (a.claim.project_id,a.claim.conversation_id,a.claim.saved_revision,a.claim.draft_sha256,a.claim.owner_generation)!=(
                sel.project_id,sel.conversation_id,sel.revision,sel.draft_sha256,h.goal.approval.generation):_deny()
    if gemini:
        if (not isinstance(b.owner,GeminiClaimOwner) or observed.proof is a.proof or observed.export is not a.export
                or b.owner.approved_export() is not a.export):_deny()
        export=b.owner.observe_export()
        if type(export) is not GeminiPublicExport or export is a.export or export!=a.export:_deny()
        _gemini_proof(a)
    store=hand._common_fields(h) if _ready_run is not None else hand._common(h)
    # Exact approved preparation claim and independent read permit; no new
    # selection inferred from a supplied path/MID or generic ready status.
    if (a.claim.mission_id!=h.approval.mission_id or a.claim.approval_id!=h.approval.approval_id
            or a.claim!=hand._claim(h,h.approval,store)
            or (hand._read_fields(h,p,a.claim.mission_id,store) if _ready_run is not None else hand._read_permit(h,p,a.claim.mission_id)) is not store):_deny()
    hand._session(h.owner,a.session)
    pin=store._lease.integrity
    if research_claim and b.owner is pin._research_owner:_deny()
    if pump_b and b.owner is pin._pump_owner:_deny()
    if (pin.metadata_policy!=(host.PROJECT_MISSION_PUMP_DEMAND_V1 if pump_b else host.PROJECT_MISSION_RESEARCH_DELIVERY_V1 if research_claim else host.PROJECT_MISSION_SOFTWARE_DELIVERY_V1 if software else host.PROJECT_MISSION_GEMINI_TURN_V1 if gemini else host.PROJECT_MISSION_LOCAL_TURN_V1 if local else host.PROJECT_MISSION_DEMO_EXECUTION_V1) or
            pin.metadata_stop_observed() or a.consent_id==pin._handoff_source):_deny()
    return store

def bind(owner,approval):
    if not isinstance(owner,Owner) or type(approval) is not Approval or type(approval.binding) is not hand._DemoBinding:_deny()
    return _bind_claim(owner,approval,Binding)

def bind_local_turn(owner,approval):
    if not isinstance(owner,Owner) or type(approval) is not LocalTurnApproval or type(approval.binding) is not hand._LocalBinding:_deny()
    return _bind_claim(owner,approval,LocalTurnBinding)

def bind_gemini_turn(owner,approval):
    if not isinstance(owner,GeminiClaimOwner) or type(approval) is not GeminiTurnApproval or type(approval.binding) is not hand._GeminiBinding:_deny()
    return _bind_claim(owner,approval,GeminiTurnBinding)

def bind_software_claim(owner,approval):
    if not isinstance(owner,Owner) or type(approval) is not SoftwareClaimApproval or type(approval.binding) is not hand._SoftwareBinding:_deny()
    return _bind_claim(owner,approval,SoftwareClaimBinding)

def bind_research_claim(owner,approval):
    if not isinstance(owner,ResearchClaimOwner) or type(approval) is not ResearchClaimApproval or type(approval.binding) is not hand._ResearchBinding:_deny()
    return _bind_claim(owner,approval,ResearchClaimBinding)

def bind_research_publication_claim(owner,approval):
    if not isinstance(owner,ResearchClaimOwner) or type(approval) is not ResearchPublicationClaimApproval or type(approval.binding) is not hand._ResearchBinding:_deny()
    return _bind_claim(owner,approval,ResearchPublicationClaimBinding)

def bind_pump_publication_claim(owner,approval):
    if not isinstance(owner,PumpClaimOwner) or type(approval) is not PumpPublicationClaimApproval or type(approval.binding) is not hand._PumpBinding:_deny()
    return _bind_claim(owner,approval,PumpPublicationClaimBinding)

def _bind_claim(owner,approval,cls):
    b=cls(owner,approval)
    server=approval.binding.goal.approval.server
    with _LOCK:
        if owner._binding is not None or hasattr(server,_ATTR):_deny()
        _current(b,bound=False)
        owner._binding=b
        if cls is PumpPublicationClaimBinding:approval.binding.goal.approval.read.pin._pump_execution_binding=b
        setattr(server,_ATTR,b)
    return b

def _file(b,store):
    from project_pump_ready_run import callback_guard
    with callback_guard(store._lease.integrity):return _file_fields(b,store)

def _file_fields(b,store):
    a=b.approval
    with hand._directory(store,a.permit,a.claim.mission_id,create=False) as (folder,fd,_,st):
        hand._file(folder,fd,st,a.claim,a.association,pin=store._lease.integrity)
        if (folder/'steps').exists() or (folder/'steps').is_symlink():_deny()

def _selected(b,store,db,*,claimed):
    from project_pump_ready_run import callback_guard
    with callback_guard(store._lease.integrity):return _selected_fields(b,store,db,claimed=claimed)

def _selected_fields(b,store,db,*,claimed):
    a=b.approval; pin=store._lease.integrity
    if type(b) in (LocalTurnBinding,GeminiTurnBinding,SoftwareClaimBinding,ResearchClaimBinding,ResearchPublicationClaimBinding,PumpPublicationClaimBinding):
        if type(b) is PumpPublicationClaimBinding:
            import project_mission_pump_schema as local_schema
        elif type(b) in (ResearchClaimBinding,ResearchPublicationClaimBinding):
            import project_mission_research_schema as local_schema
        elif type(b) is SoftwareClaimBinding:
            import project_mission_software_schema as local_schema
        elif type(b) is GeminiTurnBinding:
            import project_mission_gemini_turn_schema as local_schema
        else:import project_mission_local_turn_schema as local_schema
        state=local_schema.state(db,pin)
        if not claimed:
            import hashlib
            if db._before!=a.ready_pair or hashlib.sha256(host._anchor_bytes(store._lease.db)).hexdigest()!=a.anchor_sha256:_deny()
    else:state=schema.state(db,pin)
    if state[1]!=(a.claim.row(),) or state[4]!=(a.association.row(),) or bool(state[6])!=claimed:_deny()
    hand._selected(store,a.binding.goal.approval.selection,a.claim.root_identity,a.claim.root_binding_sha256,current=True)
    _file(b,store)
    return state

def _digest(a):
    # No raw token or draft text; original claim binds generation/root/pin.
    fields=[a.consent_id,a.claim.row(),a.association.row(),
             a.expires_ns,a.limits,a.permit.parent_identity,a.permit.workspace_exclusion.object_identity]
    if type(a) is SoftwareClaimApproval:
        fields.extend([host.PROJECT_MISSION_SOFTWARE_DELIVERY_V1,a.policy_sha256,a.source_sha256,a.recipe,
                       a.ready_pair.ledger_sha256,a.ready_pair.metadata_sha256,a.anchor_sha256,
                       mh.digest(a.session.token),a.permit.expires_ns])
        if a.run_sha256 is not None:fields.append(a.run_sha256)
    elif type(a) in (ResearchClaimApproval,ResearchPublicationClaimApproval):
        fields.extend([host.PROJECT_MISSION_RESEARCH_DELIVERY_V1,a.policy_sha256,a.input_pins,a.recipe,
                       a.ready_pair.ledger_sha256,a.ready_pair.metadata_sha256,a.anchor_sha256,
                       mh.digest(a.session.token),a.permit.expires_ns])
        if type(a) is ResearchPublicationClaimApproval:fields.extend(["RESEARCH_PUBLICATION",a.run_sha256])
    elif type(a) is PumpPublicationClaimApproval:
        fields.extend([host.PROJECT_MISSION_PUMP_DEMAND_V1,a.policy_sha256,a.input_pins,a.recipe,
                       a.ready_pair.ledger_sha256,a.ready_pair.metadata_sha256,a.anchor_sha256,
                       mh.digest(a.session.token),a.permit.expires_ns,a.run_sha256])
        from project_pump_ready_run import claim_digest
        scope=claim_digest(a)
        if scope is not None:fields.append(scope)
    elif type(a) is LocalTurnApproval:
        fields.extend([host.PROJECT_MISSION_LOCAL_TURN_V1,a.recipe,a.route,a.model,
                       a.ready_pair.ledger_sha256,a.ready_pair.metadata_sha256,a.anchor_sha256,
                       mh.digest(a.session.token),a.permit.expires_ns])
        if a.run_sha256 is not None:fields.append(a.run_sha256)
    elif type(a) is GeminiTurnApproval:
        fields.extend([host.PROJECT_MISSION_GEMINI_TURN_V1,a.recipe,a.route,a.model,
                       a.ready_pair.ledger_sha256,a.ready_pair.metadata_sha256,a.anchor_sha256,
                       mh.digest(a.session.token),a.permit.expires_ns,_gemini_proof(a),mh.digest(mh.canonical(asdict(a.export)))])
        if a.run_sha256 is not None:fields.append(a.run_sha256)
    return mh.digest(mh.canonical(fields))

def _writer_admission(db,admission):
    if type(admission) is not _Admission:_deny()
    b=admission.binding; a=b.approval
    from project_pump_ready_run import for_db
    store=_current(b,_ready_run=for_db(db))
    if (b.owner._active is not admission or b.owner._entered or
            type(admission.receipt) is not _claim_spent_type(b) or admission.receipt.approval is not a
            or admission.receipt.disposition!='SPENT' or store._conn is not db
            or db._fixture is not store._lease.integrity or db._before!=admission.before
            or db._anchor_before!=admission.anchor
            or db._component!=_claim_component(b)):_deny()
    b.owner._entered=True
    _selected(b,store,db,claimed=False)
    return a.claim,a.association,a.consent_id,_digest(a)

def _release_fence(db,admission):
    b=admission.binding
    from project_pump_ready_run import for_db
    ctx=for_db(db);store=_current(b,_ready_run=ctx)
    if b.owner._active is not admission or not b.owner._entered or store._conn is not db:_deny()
    if type(b) is SoftwareClaimBinding and b.approval.run_sha256 is not None:
        pending=_SOFTWARE_PENDING.get(store._lease.integrity)
        if pending is None or pending[1].binding is not b or _software_approval(*pending) is not store:_deny()
    if type(b) is ResearchPublicationClaimBinding:
        pending=_RESEARCH_PENDING.get(store._lease.integrity)
        if pending is None or pending[1].binding is not b or _research_approval(*pending) is not store:_deny()
    if type(b) is PumpPublicationClaimBinding:
        pending=_PUMP_PENDING.get(store._lease.integrity)
        if pending is None or pending[1].binding is not b or _pump_approval(*pending,_ready_run=ctx) is not store:_deny()
    _file(b,store)

def _finish_admission(db,admission):
    _release_fence(db,admission)
    b=admission.binding
    from project_pump_ready_run import for_db
    store=_current(b,_ready_run=for_db(db))
    state=_selected(b,store,db,claimed=True)
    if state[6][0][1]!=b.approval.consent_id or state[6][0][4]!=_digest(b.approval):_deny()

def claim_selected(binding,approval):
    if type(binding) is not Binding:return HOLD
    return _claim_selected(binding,approval)

def claim_local_turn(binding,approval):
    if type(binding) is not LocalTurnBinding or binding.approval.run_sha256 is not None:return HOLD
    return _claim_selected(binding,approval)

def claim_gemini_turn(binding,approval):
    if type(binding) is not GeminiTurnBinding or binding.approval.run_sha256 is not None:return HOLD
    return _claim_selected(binding,approval)

def claim_software(binding,approval):
    if type(binding) is not SoftwareClaimBinding or binding.approval.run_sha256 is not None:return HOLD
    return _claim_selected(binding,approval)

def claim_research(binding,approval):
    if type(binding) is not ResearchClaimBinding:return HOLD
    return _claim_selected(binding,approval)

def _claim_selected(binding,approval,*,_ready_run=None):
    from project_pump_ready_run import selected_reader,callback_guard
    ctx=_ready_run
    attempted=False
    try:
        if type(binding) not in (Binding,LocalTurnBinding,GeminiTurnBinding,SoftwareClaimBinding,ResearchClaimBinding,ResearchPublicationClaimBinding,PumpPublicationClaimBinding) or binding.approval is not approval:return HOLD
        b=binding; a=approval;store=_current(b,_ready_run=ctx);pin=store._lease.integrity
        if type(b) is ResearchPublicationClaimBinding:
            pending=_RESEARCH_PENDING.get(pin)
            if pending is None or pending[1].binding is not b or _research_approval(*pending) is not store:return HOLD
        if type(b) is PumpPublicationClaimBinding:
            pending=_PUMP_PENDING.get(pin)
            if pending is None or pending[1].binding is not b or _pump_approval(*pending,_ready_run=ctx) is not store:return HOLD
        if type(b) is SoftwareClaimBinding and a.run_sha256 is not None:
            pending=_SOFTWARE_PENDING.get(pin)
            if pending is None or pending[1].binding is not b or _software_approval(*pending) is not store:return HOLD
        if type(b) is LocalTurnBinding and a.run_sha256 is not None:
            pending=_LOCAL_PENDING.get(pin)
            if pending is None or pending[1].binding is not b or _local_approval(*pending) is not store:return HOLD
        if type(b) is GeminiTurnBinding and a.run_sha256 is not None:
            pending=_GEMINI_PENDING.get(pin)
            if pending is None or pending[1].binding is not b or _gemini_run_approval(*pending) is not store:return HOLD
        with (selected_reader(ctx) if ctx is not None else store._transaction()):
            db=store._conn
            _selected(b,store,db,claimed=False)
            before=db._before;raw=host._anchor_bytes(store._lease.db)
            if host._decode_anchor(raw)!=before:_deny()
        if _current(b,_ready_run=ctx) is not store or host._anchor_bytes(store._lease.db)!=raw:_deny()
        with LAUNCH_GATE:
            if ctx is not None:
                if _current(b,_ready_run=ctx) is not store or ctx.phase!='RUN_SPENT':_deny()
                with _LOCK:
                    if pin in _SPENT:return UNCERTAIN
                    _SPENT.add(pin);attempted=True
                with callback_guard(pin):spent=b.owner.consume_execution(a)
                if type(spent) is not _claim_spent_type(b) or spent.approval is not a or spent.disposition!='SPENT':_deny()
                admission=_Admission(b,spent,before,raw)
                ctx.admission=admission;b.owner._active=admission
            else:
                with _LOCK:
                    if pin in _SPENT:return UNCERTAIN
                    if _current(b,_ready_run=ctx) is not store:_deny()
                    _SPENT.add(pin);attempted=True
                    spent=b.owner.consume_execution(a)
                    if type(spent) is not _claim_spent_type(b) or spent.approval is not a or spent.disposition!='SPENT':_deny()
                    admission=_Admission(b,spent,before,raw)
                    b.owner._active=admission
            try:
                with hand._writer(store,_claim_component(b),_ready_run=ctx) as db:
                    ex=host.selected_claim(db,admission)
                    db.commit()
                with (selected_reader(ctx) if ctx is not None else store._transaction()):
                    state=_selected(b,store,store._conn,claimed=True)
                    if state[6]!=(ex.row(),):_deny()
                    pair=store._conn._before
                    observed=host._anchor_bytes(store._lease.db)
                    if host._decode_anchor(observed)!=pair or pair==before:_deny()
                if _current(b,_ready_run=ctx) is not store or host._anchor_bytes(store._lease.db)!=observed:_deny()
                _file(b,store)
                if _current(b,_ready_run=ctx) is not store or host._anchor_bytes(store._lease.db)!=observed:_deny()
                return Receipt('CLAIMED','HOLD_NO_DISPATCH',mission_id=a.claim.mission_id)
            finally:b.owner._active=None
    except Exception:
        if attempted and type(binding) in (SoftwareClaimBinding,ResearchClaimBinding,ResearchPublicationClaimBinding,PumpPublicationClaimBinding):pin.poison()
        return UNCERTAIN if attempted else HOLD

def _software_claim_grant(db,m,pin):
    from autonomous_ready import software_checkpoint,dump
    from security_control import MissionGrant
    from software_execution_policy import IDENTITY
    admission=db._selected_admission
    if (type(admission) is not _Admission or type(admission.binding) is not SoftwareClaimBinding
            or db._fixture is not pin or db._component!='software_claim' or not db._handoff_sql or not db._checked
            or m['id']!=admission.binding.approval.claim.mission_id or admission.binding.approval.policy_sha256!=IDENTITY):_deny()
    _release_fence(db,admission)
    expected=software_checkpoint(m['id'],m['created']);expected['deadline']=m['deadline']
    if dump(m)!=dump(expected) or not mh.positive_time(m['deadline']):_deny()
    return MissionGrant(m['id'],frozenset(('software_publish_v1',)),frozenset(),
                        1,0,0,180,m['deadline'],frozenset(),'execution/software-csv-fixture/1.0')

def _research_claim_grant(db,m,pin):
    from autonomous_ready import research_checkpoint,dump
    from security_control import MissionGrant
    from research_execution_policy import IDENTITY
    admission=db._selected_admission
    if (type(admission) is not _Admission or type(admission.binding) not in (ResearchClaimBinding,ResearchPublicationClaimBinding)
            or db._fixture is not pin or db._component!='research_claim' or not db._handoff_sql or not db._checked
            or m['id']!=admission.binding.approval.claim.mission_id or admission.binding.approval.policy_sha256!=IDENTITY):_deny()
    _release_fence(db,admission)
    expected=research_checkpoint(m['id'],m['created']);expected['deadline']=m['deadline']
    if dump(m)!=dump(expected) or not mh.positive_time(m['deadline']):_deny()
    return MissionGrant(m['id'],frozenset(('research_publish_v1',)),frozenset(),
                        1,0,0,180,m['deadline'],frozenset(),'execution/research-bibliography-fixture/1.0')

def _pump_claim_grant(db,m,pin):
    from autonomous_ready import fixture_checkpoint,dump
    from security_control import MissionGrant
    from pump_execution_policy import IDENTITY
    admission=db._selected_admission
    if (type(admission) is not _Admission or type(admission.binding) is not PumpPublicationClaimBinding
            or db._fixture is not pin or db._component!='pump_claim' or not db._handoff_sql or not db._checked
            or m['id']!=admission.binding.approval.claim.mission_id or admission.binding.approval.policy_sha256!=IDENTITY):_deny()
    _release_fence(db,admission)
    expected=fixture_checkpoint(m['id'],m['created'],policy=pin.metadata_policy,parameters=admission.binding.approval.binding.approval.parameters);expected['deadline']=m['deadline']
    if dump(m)!=dump(expected) or not mh.positive_time(m['deadline']):_deny()
    return MissionGrant(m['id'],frozenset(('pump_publish_v1',)),frozenset(),
                        1,0,0,180,m['deadline'],frozenset(),'execution/pump-demand-fixture/1.0')

def _local_claim_grant(db,m,pin):
    # Only the actual host's admitted joined claim may choose the narrow grant.
    from security_control import MissionGrant
    from autonomous_ready import local_turn_checkpoint, dump
    admission=db._selected_admission
    if (type(admission) is not _Admission or type(admission.binding) is not LocalTurnBinding
            or db._fixture is not pin or db._component!='local_claim' or not db._handoff_sql or not db._checked
            or m['id']!=admission.binding.approval.claim.mission_id):_deny()
    _release_fence(db,admission)
    expected=local_turn_checkpoint(m['id'],m['created'])
    expected['deadline']=m['deadline']
    if dump(m)!=dump(expected) or not mh.positive_time(m['deadline']):_deny()
    return MissionGrant(m['id'],frozenset(('director','calculate')),frozenset(('local',)),
                        2,1,32768,600,m['deadline'],frozenset())

def _gemini_claim_grant(db,m,pin):
    from security_control import MissionGrant
    from autonomous_ready import gemini_turn_checkpoint, dump, GEMINI_TURN_ROUTE
    admission=db._selected_admission
    if (type(admission) is not _Admission or type(admission.binding) is not GeminiTurnBinding
            or db._fixture is not pin or db._component!='gemini_claim' or not db._handoff_sql or not db._checked
            or m['id']!=admission.binding.approval.claim.mission_id):_deny()
    _release_fence(db,admission)
    expected=gemini_turn_checkpoint(m['id'],m['created'])
    expected['deadline']=m['deadline']
    if dump(m)!=dump(expected) or not mh.positive_time(m['deadline']):_deny()
    return MissionGrant(m['id'],frozenset(('director','calculate')),frozenset((GEMINI_TURN_ROUTE,)),
                        2,1,32768,600,m['deadline'],frozenset(('PUBLIC',)))

# Gate B1 only: separate consent for one real first calculator attempt. The
# claim-only API above never constructs a run capability.
from contextlib import contextmanager, closing
_RUN_SPENT=weakref.WeakSet()
_RUNS=weakref.WeakKeyDictionary()

@dataclass(frozen=True,slots=True)
class RunApproval:
    binding: Binding
    consent_id: str
    expires_ns: int
    recipe: str='CALCULATE_FAILURE_ONLY'

FULL_RECIPE='CALCULATE_ISA_FINISH'  # legacy cutoff through ISA
CLOSURE_RECIPE='CALCULATE_ISA_FINISH_CLOSE_V1'

@dataclass(frozen=True,slots=True)
class RunSpent:
    approval: RunApproval
    disposition: str='SPENT'

class RunOwner(ABC):
    @abstractmethod
    def approved_run(self): ...
    @abstractmethod
    def observe_run(self): ...
    @abstractmethod
    def consume_run(self,approval): ...

@dataclass(eq=False)
class _Run:
    owner: RunOwner
    approval: RunApproval
    pin: host.FixturePin
    expected: host.SnapshotPair
    anchor: bytes
    phase: str='claimed'
    action: str|None=None
    folder_identity: tuple|None=None
    steps_identity: tuple|None=None
    prior: tuple|None=None
    isa_prior: tuple|None=None
    report_pin: tuple|None=None

    @property
    def mid(self):return self.approval.binding.approval.claim.mission_id

def _run_approval(owner,a):
    if (not isinstance(owner,RunOwner) or type(a) is not RunApproval or type(a.binding) is not Binding
            or type(a.recipe) is not str or a.recipe not in ('CALCULATE_FAILURE_ONLY',FULL_RECIPE,CLOSURE_RECIPE) or not mh.hexvalue(a.consent_id,32)
            or type(a.expires_ns) is not int or not time.monotonic_ns()<a.expires_ns<=time.monotonic_ns()+300_000_000_000
            or owner.approved_run() is not a):_deny()
    observed=owner.observe_run()
    if type(observed) is not RunApproval or observed is a or observed!=a or observed.binding is not a.binding:_deny()
    b=a.binding; c=b.approval.claim
    if a.consent_id in (c.mission_id,c.approval_id,b.approval.consent_id):_deny()
    st=_current(b)
    if a.consent_id==st._lease.integrity._handoff_source:_deny()
    return st

@dataclass(frozen=True,slots=True)
class LocalRunApproval:
    binding: LocalTurnBinding
    consent_id: str
    expires_ns: int
    source_sha256: str
    route_proof: object
    context_tokens: int
    overhead_tokens: int
    response: bytes
    prompt_sha256: str

@dataclass(frozen=True,slots=True)
class LocalRunSpent:
    approval: LocalRunApproval
    disposition: str='SPENT'

@dataclass(eq=False)
class LocalRun(_Run):
    prompt: str=''
    sent: bool=False
    validated: bool=False
    approved_budget: bool=False

_LOCAL_PENDING=weakref.WeakKeyDictionary()

def local_run_digest(a):
    import hashlib
    from dataclasses import asdict
    import adaptive_resource_budget as budget
    if type(a) is not LocalRunApproval or type(a.binding) is not LocalTurnBinding:_deny()
    budget._shape(a.route_proof,budget.Route)
    return mh.digest(mh.canonical(['LOCAL_TURN_RECIPE_V1',a.binding.approval.claim.row(),a.consent_id,
        a.expires_ns,a.source_sha256,asdict(a.route_proof),a.context_tokens,a.overhead_tokens,a.prompt_sha256,
        hashlib.sha256(a.response).hexdigest()]))

def _local_approval(owner,a):
    import adaptive_resource_budget as budget
    if (not isinstance(owner,RunOwner) or type(a) is not LocalRunApproval or type(a.binding) is not LocalTurnBinding
            or not mh.hexvalue(a.consent_id,32) or not mh.hexvalue(a.source_sha256,64) or not mh.hexvalue(a.prompt_sha256,64)
            or type(a.expires_ns) is not int or not time.monotonic_ns()<a.expires_ns<=time.monotonic_ns()+300_000_000_000
            or type(a.response) is not bytes or not 1<=len(a.response)<=16384
            or type(a.context_tokens) is not int or not 1<=a.context_tokens<=4800
            or type(a.overhead_tokens) is not int or not 0<=a.overhead_tokens<=256
            or owner.approved_run() is not a):_deny()
    observed=owner.observe_run()
    if type(observed) is not LocalRunApproval or observed is a or observed!=a or observed.binding is not a.binding:_deny()
    r=a.route_proof;budget._shape(r,budget.Route)
    budget._fresh(r.as_of,int(time.time()),r.expires)
    if (r.route_id!='local' or r.eligible is not True or r.tier!='FREE' or r.zero_price is not True
            or r.no_fallback is not True or (r.context_window,r.input_limit,r.max_output)!=(8192,4800,3000)
            or any(v is not None for v in (r.account_id,r.model,r.neurons_manual,r.neurons_input_rate,r.neurons_output_rate))
            or a.binding.approval.run_sha256!=local_run_digest(a)):_deny()
    b=a.binding;c=b.approval.claim
    if a.consent_id in (c.mission_id,c.approval_id,b.approval.consent_id):_deny()
    st=_current(b)
    if a.consent_id==st._lease.integrity._handoff_source:_deny()
    return st

@dataclass(frozen=True,slots=True)
class GeminiRunApproval:
    binding: GeminiTurnBinding
    consent_id: str
    expires_ns: int
    prompt_sha256: str
    context_tokens: int
    overhead_tokens: int
    quota_identity: object
    quota_anchor_sha256: str

@dataclass(frozen=True,slots=True)
class FullGeminiApproval(GeminiRunApproval):
    response: bytes
    response_sha256: str

@dataclass(frozen=True,slots=True)
class FullGeminiSpent:
    approval: FullGeminiApproval
    disposition: str='SPENT'

@dataclass(frozen=True,slots=True)
class GeminiRunSpent:
    approval: GeminiRunApproval
    disposition: str='SPENT'

@dataclass(frozen=True,slots=True)
class GeminiScopeContext:
    project_id: str
    conversation_id: str
    mission_id: str
    revision: int
    generation: str
    claim_sha256: str
    association_sha256: str
    goal_sha256: str
    export_sha256: str
    prompt_sha256: str
    proof_sha256: str
    execution_id: str
    studio_pair: host.SnapshotPair
    studio_anchor_sha256: str
    quota_identity: object
    quota_anchor_sha256: str
    project_limit: object
    input_upper: int
    total_upper: int

@dataclass(frozen=True,slots=True)
class GeminiScopeApproval:
    context: GeminiScopeContext
    binding: object

class GeminiRunOwner(RunOwner):
    @abstractmethod
    def issue_scope(self,context): ...
    @abstractmethod
    def approved_scope(self): ...
    @abstractmethod
    def observe_scope(self): ...

@dataclass(eq=False)
class GeminiRun(_Run):
    prompt: str=''
    approved_budget: bool=False
    project_limit: object=None
    eid: str|None=None
    scope_approval: GeminiScopeApproval|None=None
    scope_context: GeminiScopeContext|None=None
    witness: object=None
    sent: bool=False
    response_checked: bool=False
    validated: bool=False

_GEMINI_PENDING=weakref.WeakKeyDictionary()

def gemini_run_digest(a):
    import hashlib
    import scoped_cloud_budget as quota
    if type(a) not in (GeminiRunApproval,FullGeminiApproval) or type(a.binding) is not GeminiTurnBinding or type(a.quota_identity) is not quota.Identity:_deny()
    fields=['GEMINI_PREWIRE_V1',a.binding.approval.claim.row(),a.consent_id,a.expires_ns,
              a.prompt_sha256,a.context_tokens,a.overhead_tokens,asdict(a.quota_identity),a.quota_anchor_sha256]
    if type(a) is FullGeminiApproval:
        if type(a.response) is not bytes or not 1<=len(a.response)<=16384 or hashlib.sha256(a.response).hexdigest()!=a.response_sha256:_deny()
        fields[0]='GEMINI_FULL_SYNTHETIC_V1';fields.append(a.response_sha256)
    return mh.digest(mh.canonical(fields))

def _gemini_run_approval(owner,a):
    import scoped_cloud_budget as quota
    if (not isinstance(owner,GeminiRunOwner) or type(a) not in (GeminiRunApproval,FullGeminiApproval) or type(a.binding) is not GeminiTurnBinding
            or not mh.hexvalue(a.consent_id,32) or not mh.hexvalue(a.prompt_sha256,64) or not mh.hexvalue(a.quota_anchor_sha256,64)
            or type(a.context_tokens) is not int or not 1<=a.context_tokens<=a.binding.approval.proof.input_upper
            or type(a.overhead_tokens) is not int or not 0<=a.overhead_tokens<=256
            or type(a.expires_ns) is not int or not time.monotonic_ns()<a.expires_ns<=time.monotonic_ns()+300_000_000_000
            or owner.approved_run() is not a):_deny()
    observed=owner.observe_run()
    if type(observed) is not type(a) or observed is a or observed!=a or observed.binding is not a.binding:_deny()
    b=a.binding;c=b.approval.claim
    if (a.consent_id in (c.mission_id,c.approval_id,b.approval.consent_id,b.approval.export.approval_id)
            or b.approval.run_sha256!=gemini_run_digest(a)):_deny()
    if type(a) is FullGeminiApproval and (b.approval.proof.input_upper,b.approval.proof.total_upper)!=(1800,5896):_deny()
    st=_current(b)
    if a.consent_id==st._lease.integrity._handoff_source:_deny()
    path=quota._identity(a.quota_identity)
    if str(path.parent)!=st._lease.integrity.identity.workspace:_deny()
    return st

def _full_gemini(run):
    return type(run) is GeminiRun and type(run.approval) is FullGeminiApproval

def _verify_full_quota(run):
    import scoped_cloud_budget as quota
    if not _full_gemini(run) or run.witness is None or not quota.reference_matches(run.witness):_deny()
    binding,_=_check_quota_scope(run)
    if quota.verify_reservation(binding,run.eid,run.witness.row_id)!=run.witness:_deny()
    _quota_anchor_fence(run)

def _schema_for(run):
    if type(run) is SoftwareRun:
        import project_mission_software_schema as sw
        return sw
    if type(run) is ResearchRun:
        import project_mission_research_schema as sw
        return sw
    if type(run) is PumpRun:
        import project_mission_pump_schema as sw
        return sw
    if type(run) is GeminiRun:
        import project_mission_gemini_turn_schema as gemini
        return gemini
    if type(run) is LocalRun:
        import project_mission_local_turn_schema as local
        return local
    return schema

def _run_current(run,mid=None):
    if type(run) not in (_Run,LocalRun,GeminiRun,SoftwareRun,ResearchRun,PumpRun) or _RUNS.get(run.pin) is not run or (mid is not None and mid!=run.mid):_deny()
    from project_pump_ready_run import for_run
    if type(run) is PumpRun:
        st=_pump_approval(run.owner,run.approval,_ready_run=for_run(run))
    else:st=(_pump_approval if type(run) is PumpRun else _research_approval if type(run) is ResearchRun else _software_approval if type(run) is SoftwareRun else _gemini_run_approval if type(run) is GeminiRun else _local_approval if type(run) is LocalRun else _run_approval)(run.owner,run.approval)
    if st._lease.integrity is not run.pin or run.pin.metadata_stop_observed():_deny()
    return st

def _inventory(root,sub,names):
    import os
    import safe_artifacts as safe
    with safe._directory(root,sub) as (_,fd):
        if fd is None:_deny()
        # At most the expected tiny catalogue plus one sentinel entry.
        with os.scandir(fd) as entries:
            seen=set()
            for item in entries:
                if item.name not in names or item.name in seen:_deny()
                seen.add(item.name)
        if seen!=names:_deny()

def _run_root(run,mid=None):
    import sys
    history=sys.modules.get('project_selected_local_history')
    if history is not None and type(run) is history._HistoricalLocal:return history._root(run,mid)
    if type(run) is _Historical:return _historical_root(run,mid)
    if type(run) is _HistoricalSoftware:return _historical_software_root(run,mid)
    if type(run) is _HistoricalResearch:return _historical_research_root(run,mid)
    if type(run) is _HistoricalPump:return _historical_pump_root(run,mid)
    st=_run_current(run,mid);a=run.approval.binding.approval
    from project_pump_ready_run import callback_guard
    with callback_guard(run.pin),hand._directory(st,a.permit,run.mid,create=False) as (folder,fd,_,info):
        hand._file(folder,fd,info,a.claim,a.association,pin=run.pin)
        if type(run) is GeminiRun and not _full_gemini(run):_inventory(folder,(),{'mission.md'})
        if type(run) in (LocalRun,SoftwareRun,ResearchRun,PumpRun) or _full_gemini(run):
            if run.action is None:_inventory(folder,(),{'mission.md'})
            elif run.folder_identity is not None:
                _inventory(folder,(),{'mission.md','steps'});_inventory(folder,('steps',),{run.action})
        if run.action is not None and run.folder_identity is not None:
            import safe_artifacts as safe
            if (safe.result_folder_identity(folder,'steps/'+run.action)!=run.folder_identity
                    or safe.result_folder_identity(folder,'steps')!=run.steps_identity):_deny()
        if run.prior is not None:
            import safe_artifacts as safe
            prior_id,identity,entry,raw=run.prior
            _inventory(folder,('steps',prior_id),{'action.json'})
            if (safe.result_folder_identity(folder,'steps')!=run.steps_identity
                    or safe.result_folder_identity(folder,'steps/'+prior_id)!=identity
                    or safe.read_snapshot(folder,entry['path'],65536,digest=entry['sha256'],
                        size=entry['size'],identity=(entry['dev'],entry['ino']))!=raw):_deny()
        for pinned in (run.isa_prior,run.report_pin):
            if pinned is not None:_check_pinned(folder,pinned)
        return folder

def _check_pinned(root,pinned):
    import safe_artifacts as safe
    aid,identity,entries,snapshots=pinned
    _inventory(root,('steps',aid),{x['path'].rsplit('/',1)[1] for x in entries})
    if safe.result_folder_identity(root,'steps/'+aid)!=identity:_deny()
    for entry in entries:
        if safe.read_snapshot(root,entry['path'],65536,digest=entry['sha256'],size=entry['size'],
                              identity=(entry['dev'],entry['ino']))!=snapshots[entry['path']]:_deny()
    if safe.result_folder_identity(root,'steps/'+aid)!=identity:_deny()

def _run_state(run,st,db):
    a=run.approval.binding.approval
    s=_schema_for(run).state(db,run.pin)
    if (s[1]!=(a.claim.row(),) or s[4]!=(a.association.row(),) or not s[6]
            or s[6][0][1]!=a.consent_id or s[6][0][4]!=_digest(a)):_deny()
    from project_pump_ready_run import callback_guard
    with callback_guard(run.pin):hand._selected(st,a.binding.goal.approval.selection,a.claim.root_identity,a.claim.root_binding_sha256,current=True)
    _run_root(run)
    return s

def _run_connect(run,path,component,pin):
    st=_run_current(run)
    if type(run) is SoftwareRun:
        pairs=dict(zip(_schema_for(run).PHASES,('claimed','decision','action','tool')))
        if pin is not run.pin or path!=st._lease.db or pairs.get(component)!=run.phase or host._anchor_bytes(path)!=run.anchor or component=='software_close' and run.report_pin is None:_deny()
        return
    if type(run) is ResearchRun:
        pairs=dict(zip(_schema_for(run).PHASES,('claimed','decision','action','tool')))
        if pin is not run.pin or path!=st._lease.db or pairs.get(component)!=run.phase or host._anchor_bytes(path)!=run.anchor or component=='research_close' and run.report_pin is None:_deny()
        return
    if type(run) is PumpRun:
        pairs=dict(zip(_schema_for(run).PHASES,('claimed','decision','action','tool')))
        if pin is not run.pin or path!=st._lease.db or pairs.get(component)!=run.phase or host._anchor_bytes(path)!=run.anchor or component=='pump_close' and run.report_pin is None:_deny()
        return
    if type(run) is GeminiRun:
        pairs=dict(zip(_schema_for(run).PHASES[:4],('claimed','decision','director','effect')))
        if _full_gemini(run):pairs.update(gemini_transport='quota_bound',gemini_action='transport',gemini_tool_dispatch='action',gemini_close='tool')
        if component=='gemini_transport':
            import execution_authority as authority
            active=authority.current()
            if (not _full_gemini(run) or active is None or active._selected_run is not run
                    or active.execution_id!=run.eid or active.action!='director'
                    or active.route!='gemini:gemini-4-hydrogen' or not active.model_used
                    or not active.effect_used or active.transport_claimed or run.sent):_deny()
        if (component in ('gemini_action','gemini_tool_dispatch','gemini_close') and not run.validated
                or component=='gemini_close' and run.report_pin is None):_deny()
        if (pin is not run.pin or path!=st._lease.db or pairs.get(component)!=run.phase or not run.approved_budget
                or host._anchor_bytes(path)!=run.anchor or component=='gemini_quota' and run.witness is None):_deny()
        if component in ('gemini_quota','gemini_transport','gemini_action','gemini_tool_dispatch','gemini_close'):_quota_anchor_fence(run)
        return
    if type(run) is LocalRun:
        pairs=dict(zip(_schema_for(run).PHASES,('claimed','decision','director','effect','transport','action','tool')))
        if (pin is not run.pin or path!=st._lease.db or pairs.get(component)!=run.phase
                or not run.approved_budget or host._anchor_bytes(path)!=run.anchor
                or component=='local_action' and not run.validated
                or component=='local_close' and run.report_pin is None):_deny()
        return
    pairs={k:(v,) for k,v in zip(schema.PHASES,('claimed','decision','action','dispatched'))}
    if run.approval.recipe in (FULL_RECIPE,CLOSURE_RECIPE) and run.prior is not None:
        pairs={key:values+(second,) for (key,values),second in zip(pairs.items(),('failed','decision2','action2','dispatched2'))}
    if run.approval.recipe==CLOSURE_RECIPE and run.isa_prior is not None:
        for key,third in zip(schema.PHASES[:3],('isa_done','decision3','action3')):pairs[key]+= (third,)
        pairs['demo_close']=('dispatched3',)
    if (pin is not run.pin or path!=st._lease.db or run.phase not in pairs.get(component,())
            or component=='demo_close' and run.report_pin is None):_deny()
    if host._anchor_bytes(path)!=run.anchor:_deny()

def _phase_fence(db,run):
    st=_run_current(run)
    if (st._conn is not db or db._fixture is not run.pin or db._selected_run is not run
            or db._component in ('demo_close','software_close','research_close','pump_close') and run.report_pin is None):_deny()
    _run_root(run)
    if type(run) is GeminiRun and db._component in ('gemini_quota','gemini_transport','gemini_action','gemini_tool_dispatch','gemini_close'):_quota_anchor_fence(run)

@contextmanager
def _phase_writer(run,component):
    st=_run_current(run)
    from project_pump_ready_run import for_run,writer_ticket,writer_finish,child_reader
    ctx=for_run(run) if type(run) is PumpRun else None
    ticket=None;positive=False
    with LAUNCH_GATE:
        _run_connect(run,st._lease.db,component,run.pin)
        if not st._busy.acquire(False):_deny()
        try:
            if ctx is not None:ticket=writer_ticket(ctx,component,run)
            with closing(host.connect(st._lease.db,must_exist=True,timeout=.1,fixture=run.pin,
                                      component=component,_run=run,**({'_ready_run_ticket':ticket} if ticket is not None else {}))) as db:
                db.execute('PRAGMA foreign_keys=ON');db.execute('BEGIN IMMEDIATE')
                st._conn=db
                try:
                    st._schema()
                    if db._before!=run.expected or db._anchor_before!=run.anchor:_deny()
                    state=_run_state(run,st,db)
                    if _schema_for(run).phase(state)!=run.phase:_deny()
                    db._handoff_sql=True
                    try:yield db
                    finally:db._handoff_sql=False
                    _phase_fence(db,run)
                    state=_run_state(run,st,db)
                    next_phase=_schema_for(run).phase(state)
                    db.commit()
                    with (child_reader(db,'phase') if ticket is not None else host.read_transaction(st._lease.db,fixture=run.pin)) as check:
                        if _schema_for(run).state(check,run.pin)!=state:_deny()
                        pair=check._before;anchor=host._anchor_bytes(st._lease.db)
                        if host._decode_anchor(anchor)!=pair:_deny()
                    _phase_fence(db,run)
                    if host._anchor_bytes(st._lease.db)!=anchor:_deny()
                    run.expected=pair;run.anchor=anchor;run.phase=next_phase
                    positive=True
                finally:
                    if db.in_transaction:db.rollback()
                    st._conn=None
        finally:
            try:
                if ticket is not None:writer_finish(ticket,positive)
            finally:st._busy.release()

@contextmanager
def _reader(run):
    st=_run_current(run)
    from project_pump_ready_run import for_run,selected_reader
    ctx=for_run(run) if type(run) is PumpRun else None
    with (selected_reader(ctx) if ctx is not None else st._transaction()):
        db=st._conn
        if db._before!=run.expected or host._anchor_bytes(st._lease.db)!=run.anchor:_deny()
        s=_run_state(run,st,db)
        if _schema_for(run).phase(s)!=run.phase:_deny()
        yield db
    _run_current(run)
    if host._anchor_bytes(st._lease.db)!=run.anchor:_deny()

def _step(run):
    if run.phase in ('decision','action','dispatched'):return 1
    if (run.approval.recipe in (FULL_RECIPE,CLOSURE_RECIPE) and run.prior is not None
            and run.phase in ('decision2','action2','dispatched2')):return 2
    if (run.approval.recipe==CLOSURE_RECIPE and run.isa_prior is not None
            and run.phase in ('decision3','action3','dispatched3')):return 3
    _deny()

def _check_action(run,action):
    _run_current(run)
    if type(run) is PumpRun:
        if run.phase not in ('decision','action','tool') or type(action) is not dict or hand.ready.dump(action)!=hand.ready.dump(_schema_for(run).action(run.approval.binding.approval.binding.approval.parameters)):_deny()
        return
    if type(run) in (SoftwareRun,ResearchRun):
        if run.phase not in ('decision','action','tool') or type(action) is not dict or hand.ready.dump(action)!=hand.ready.dump(_schema_for(run).action()):_deny()
        return
    if type(run) is GeminiRun and (not _full_gemini(run) or not run.response_checked or run.phase not in ('transport','action','tool') or (run.phase!='transport' and not run.validated)):_deny()
    if type(run) is LocalRun or _full_gemini(run):
        if type(action) is not dict or hand.ready.dump(action)!=hand.ready.dump(_schema_for(run).action()):_deny()
        return
    from autonomous_ready import dump
    if type(action) is not dict or dump(action)!=dump(schema.action(_step(run),run.isa_prior[0] if run.isa_prior is not None else None)):_deny()

def _capture_begin(run,root,mid,action):
    if run.phase not in ('action','action2','action3') or run.action is not None or not mh.hexvalue(action,32) or _run_root(run,mid)!=root:_deny()
    with _reader(run) as db:
        import json
        m=json.loads(db.execute('SELECT payload FROM agent_missions WHERE id=?',(mid,)).fetchone()[0])
        if m['inflight']['id']!=action:_deny()
    if run.phase=='action':
        if (root/'steps').exists() or (root/'steps').is_symlink():_deny()
    else:
        import safe_artifacts as safe
        if run.prior is None:_deny()
        names={run.prior[0]};paths={run.prior[2]['path']}
        if run.phase=='action3':
            if run.approval.recipe!=CLOSURE_RECIPE or run.isa_prior is None:_deny()
            names.add(run.isa_prior[0]);paths.update(x['path'] for x in run.isa_prior[2])
        _inventory(root,('steps',),names)
        if (run.approval.recipe not in (FULL_RECIPE,CLOSURE_RECIPE)
                or safe.result_folder_identity(root,'steps')!=run.steps_identity
                or set(safe.list_files(root,'steps',maximum=7,strict=True))!=paths
                or (root/'steps'/action).exists()):_deny()
    run.action=action

def _capture_ready(run,root,identity):
    if _run_root(run)!=root or run.folder_identity is not None:_deny()
    import safe_artifacts as safe
    identity_steps=safe.result_folder_identity(root,'steps')
    if run.steps_identity is not None and run.steps_identity!=identity_steps:_deny()
    run.steps_identity=identity_steps
    run.folder_identity=identity
    _run_root(run)

def _capture_write(run,root,path,raw):
    from experience_journal import action_summary
    from autonomous_ready import dump
    if _run_root(run)!=root or type(raw) is not bytes or not 0<len(raw)<=65536:_deny()
    prefix='steps/'+run.action+'/'
    if type(run) is PumpRun:
        if path==prefix+'action.json' and run.phase=='action' and raw==dump(action_summary(_schema_for(run).action(run.approval.binding.approval.binding.approval.parameters))).encode():return
        if run.phase!='tool' or run.bundle is None or dict(run.bundle).get(path[len(prefix):])!=raw or len(raw)>16384 or not path.startswith(prefix):_deny()
        import execution_authority as authority
        authority.recheck(_run=run);return
    if type(run) in (SoftwareRun,ResearchRun):
        if path==prefix+'action.json' and run.phase=='action' and raw==dump(action_summary(_schema_for(run).action())).encode():return
        if run.phase!='tool' or run.bundle is None or dict(run.bundle).get(path[len(prefix):])!=raw or len(raw)>16384 or not path.startswith(prefix):_deny()
        import execution_authority as authority
        authority.recheck(_run=run);return
    if type(run) is LocalRun or _full_gemini(run):
        if path==prefix+'action.json' and run.phase=='action' and raw==dump(action_summary(_schema_for(run).action())).encode():return
        if path==prefix+'result.txt' and run.phase=='tool' and raw==_schema_for(run).calculation_text().encode():
            import execution_authority as authority
            authority.recheck(_run=run);return
        _deny()
    if path==prefix+'action.json':
        if run.phase not in ('action','action2','action3') or raw!=dump(action_summary(schema.action(_step(run),run.isa_prior[0] if run.isa_prior is not None else None))).encode('utf-8'):_deny()
    elif run.phase=='dispatched2' and run.approval.recipe in (FULL_RECIPE,CLOSURE_RECIPE) and path in {
            prefix+'parameters.json',prefix+'wind.csv',prefix+'result.txt'}:
        import execution_authority as authority,hashlib
        if (len(raw),hashlib.sha256(raw).hexdigest())!=schema.ISA_FILES[path[len(prefix):]]:_deny()
        authority.recheck(_run=run)
    elif run.phase=='dispatched3' and run.approval.recipe==CLOSURE_RECIPE and path==prefix+'report.md':
        import execution_authority as authority
        authority.recheck(_run=run)
        raw.decode('utf-8','strict')
    else:_deny()

def _capture_check(run):
    _run_root(run)
    if run.folder_identity is None or host._anchor_bytes(_run_current(run)._lease.db)!=run.anchor:_deny()

def _verify_failed(run,*,advance=False):
    from security_control import SecurityControl
    import autonomous_engine as ae
    import autonomous_tools as tools
    if run.phase!='failed':_deny()
    with _reader(run) as db:
        m=ae.load(db,run.mid)
        record=m['diagnostics'][0]
        snapshots=tools.verified_record(m,record,'diagnostic',_run_root(run),
                                        control=SecurityControl.in_transaction(db),_run=run)
        if set(snapshots)!={'steps/'+run.action+'/action.json'}:_deny()
        receipt=SecurityControl.in_transaction(db).result_receipt(run.mid,record['execution_id'],record['id'],'diagnostic')
    # Final same-file readback after positive anchored reader exit.
    import safe_artifacts as safe
    for entry in receipt['files']:
        raw=safe.read_snapshot(_run_root(run),entry['path'],65536,digest=entry['sha256'],
                               size=entry['size'],identity=(entry['dev'],entry['ino']))
        if raw!=snapshots[entry['path']]:_deny()
    _capture_check(run)
    if host._anchor_bytes(_run_current(run)._lease.db)!=run.anchor:_deny()
    if advance:
        if run.approval.recipe not in (FULL_RECIPE,CLOSURE_RECIPE) or run.prior is not None:_deny()
        run.prior=(run.action,run.folder_identity,receipt['files'][0],snapshots[receipt['files'][0]['path']])
        run.action=None;run.folder_identity=None
        _run_root(run)
    return Receipt('CALCULATOR_FAILED_VERIFIED','HOLD_NO_LATER_DISPATCH',mission_id=run.mid)

def _verify_isa(run,*,advance=False):
    from security_control import SecurityControl
    import autonomous_engine as ae
    import autonomous_tools as tools
    import safe_artifacts as safe
    if run.phase!='isa_done' or run.approval.recipe not in (FULL_RECIPE,CLOSURE_RECIPE) or run.prior is None:_deny()
    def inventory():
        root=_run_root(run)
        _inventory(root,('steps',),{run.prior[0],run.action})
        _inventory(root,('steps',run.action),{'action.json','parameters.json','wind.csv','result.txt'})
    inventory()
    with _reader(run) as db:
        m=ae.load(db,run.mid);record=m['evidence'][0]
        control=SecurityControl.in_transaction(db)
        root=_run_root(run)
        snapshots=tools.verified_record(m,record,'evidence',root,control=control,_run=run)
        receipt=control.result_receipt(run.mid,record['execution_id'],record['id'],'evidence')
        if set(snapshots)!={'steps/'+run.action+'/'+n for n in ('action.json','parameters.json','wind.csv','result.txt')}:_deny()
    for entry in receipt['files']:
        raw=safe.read_snapshot(_run_root(run),entry['path'],65536,digest=entry['sha256'],
                               size=entry['size'],identity=(entry['dev'],entry['ino']))
        if raw!=snapshots[entry['path']]:_deny()
    inventory();_capture_check(run)
    if host._anchor_bytes(_run_current(run)._lease.db)!=run.anchor:_deny()
    if advance:
        if run.approval.recipe!=CLOSURE_RECIPE or run.isa_prior is not None:_deny()
        run.isa_prior=(run.action,run.folder_identity,tuple(receipt['files']),snapshots)
        run.action=None;run.folder_identity=None
        _run_root(run)
    return Receipt('ISA_EVIDENCE_VERIFIED','HOLD_NO_FINISH_DISPATCH',mission_id=run.mid)

def _pin_report(run,capture):
    import safe_artifacts as safe
    if run.phase!='dispatched3' or run.approval.recipe!=CLOSURE_RECIPE or run.report_pin is not None:_deny()
    root=_run_root(run)
    entries=tuple(capture.rows('report'))
    if {r['path'] for r in entries}!={'steps/'+run.action+'/'+n for n in ('action.json','report.md')}:_deny()
    snapshots={r['path']:safe.read_snapshot(root,r['path'],65536,digest=r['sha256'],size=r['size'],identity=(r['dev'],r['ino'])) for r in entries}
    run.report_pin=(run.action,run.folder_identity,entries,snapshots)
    _run_root(run)

def _verified_records(m,root,control,scope):
    import autonomous_tools as tools
    if m['status']!='completed_unreviewed' or len(m['diagnostics'])!=1 or len(m['evidence'])!=1 or m['report'] is None:_deny()
    if control.activity() is not None:_deny()
    evidence=tools.evidence_rows(m,[m['evidence'][0]['id']],root,control=control,_run=scope)
    out=[]
    for record,role in ((m['diagnostics'][0],'diagnostic'),(m['evidence'][0],'evidence'),(m['report'],'report')):
        snapshots=tools.verified_record(m,record,role,root,control=control,
                          evidence_checked=evidence if role=='report' else None,_run=scope)
        receipt=control.result_receipt(m['id'],record['execution_id'],record['id'],role)
        out.append((record['id'],(receipt['folder_dev'],receipt['folder_ino']),tuple(receipt['files']),snapshots))
    _inventory(root,('steps',),{x[0] for x in out})
    for pinned in out:_check_pinned(root,pinned)
    return tuple(out)

def _verify_complete(run):
    from security_control import SecurityControl
    import autonomous_engine as ae
    if run.phase!='complete' or run.approval.recipe!=CLOSURE_RECIPE or run.report_pin is None or run.isa_prior is None or run.prior is None:_deny()
    with _reader(run) as db:
        m=ae.load(db,run.mid)
        pins=_verified_records(m,_run_root(run),SecurityControl.in_transaction(db),run)
    root=_run_root(run)
    for pinned in pins:_check_pinned(root,pinned)
    _inventory(root,('steps',),{x[0] for x in pins})
    _capture_check(run)
    return Receipt('COMPLETED_UNREVIEWED_VERIFIED','TERMINAL_NO_FURTHER_DISPATCH',mission_id=run.mid)

def run_selected(owner,approval):
    """Fixed recipe cutoff; missing/uncertain result is never a replay ticket."""
    attempted=False;run=None
    try:
        st=_run_approval(owner,approval);pin=st._lease.integrity
        with _LOCK:
            if pin in _SPENT or pin in _RUN_SPENT:return UNCERTAIN
            _RUN_SPENT.add(pin);attempted=True
            spent=owner.consume_run(approval)
            if type(spent) is not RunSpent or spent.approval is not approval or spent.disposition!='SPENT':_deny()
        b=approval.binding
        if claim_selected(b,b.approval).status!='CLAIMED':return UNCERTAIN
        st=_run_approval(owner,approval)
        with st._transaction():
            db=st._conn;s=_selected(b,st,db,claimed=True)
            if schema.phase(s)!='claimed':_deny()
            pair=db._before;anchor=host._anchor_bytes(st._lease.db)
            if host._decode_anchor(anchor)!=pair:_deny()
        run=_Run(owner,approval,pin,pair,anchor)
        with _LOCK:_RUNS[pin]=run
        import autonomous_engine as ae
        ae.run_loop(run.mid,_run=run)
        return _verify_complete(run) if approval.recipe==CLOSURE_RECIPE else _verify_isa(run) if approval.recipe==FULL_RECIPE else _verify_failed(run)
    except Exception:
        return UNCERTAIN if attempted else HOLD
    finally:
        if run is not None:
            with _LOCK:
                if _RUNS.get(run.pin) is run:del _RUNS[run.pin]

# Read-only capability, separate from the spent execution owner/approval and
# never accepted by _run_current/_run_connect. Scoped exact historical permit.
@dataclass(eq=False)
class _Historical:
    binding: hand._DemoBinding
    permit: hand.ReadPermit
    pin: host.FixturePin
    expected: host.SnapshotPair
    anchor: bytes
    association: mh.Association
    @property
    def mid(self):return self.permit.claim.mission_id

_HISTORICAL=weakref.WeakSet()

def _historical_current(scope,mid=None):
    if (type(scope) is not _Historical or scope not in _HISTORICAL
            or mid is not None and mid!=scope.mid):_deny()
    store=hand._read_permit(scope.binding,scope.permit,scope.mid)
    if (store._lease.integrity is not scope.pin or scope.pin.metadata_stop_observed()
            or host._anchor_bytes(store._lease.db)!=scope.anchor):_deny()
    return store

def _historical_root(scope,mid=None):
    store=_historical_current(scope,mid)
    with hand._directory(store,scope.permit,scope.mid,create=False) as (folder,fd,_,info):
        hand._file(folder,fd,info,scope.permit.claim,scope.association)
        return folder

ARTIFACT_NAMES=('parameters.json','wind.csv','report.md')

@dataclass(frozen=True,slots=True)
class TerminalProof:
    # Private proof. Anchor is never serialized to HTTP.
    anchor: bytes=field(repr=False)
    status: str
    used: tuple
    events: int
    receipts: int
    artifacts: tuple

def _historical_verified(binding,permit,project_id,conversation_id,mid,name):
    """Same checked read for a terminal proof or the fixed original download body."""
    scope=None
    try:
        if (type(binding) is not hand._DemoBinding or type(permit) is not hand.ReadPermit
                or type(permit.claim) is not mh.Claim
                or (name is not None and (type(name) is not str or name not in ARTIFACT_NAMES))
                or any(not mh.hexvalue(x,32) for x in (project_id,conversation_id,mid))
                or (project_id,conversation_id,mid)!=(permit.claim.project_id,permit.claim.conversation_id,permit.claim.mission_id)):_deny()
        store=hand._read_permit(binding,permit,mid);pin=store._lease.integrity
        if pin.metadata_policy!=host.PROJECT_MISSION_DEMO_EXECUTION_V1 or pin.metadata_stop_observed():_deny()
        from security_control import SecurityControl
        import autonomous_engine as ae
        import export_guard
        with store._transaction():
            db=store._conn;s=schema.state(db,pin)
            if schema.phase(s)!='complete' or s[1]!=(permit.claim.row(),):_deny()
            association=mh.Association(*s[4][0])
            hand._selected(store,binding.goal.approval.selection,permit.claim.root_identity,permit.claim.root_binding_sha256,current=True)
            pair=db._before;anchor=host._anchor_bytes(store._lease.db)
            if host._decode_anchor(anchor)!=pair:_deny()
            scope=_Historical(binding,permit,pin,pair,anchor,association)
            with _LOCK:_HISTORICAL.add(scope)
            root=_historical_root(scope)
            m=ae.load(db,mid);control=SecurityControl.in_transaction(db)
            pins=_verified_records(m,root,control,scope)
            proof=TerminalProof(anchor,m['status'],tuple(m['used'][k] for k in ('steps','tool','local','cloud')),
                                len(s[3]),len(s[7]),ARTIFACT_NAMES)
            raw=None
            if name is not None:
                item=m['report'] if name=='report.md' else m['evidence'][0]
                paths=[f['path'] for f in item['files'] if f['path'].rsplit('/',1)[1]==name]
                if len(paths)!=1:_deny()
                path=paths[0]
                raw=ae._download_records(m,path,root,control=control,_run=scope)
                expected=[snap[path] for _,_,_,snap in pins if path in snap]
                if type(raw) is not bytes or len(expected)!=1 or raw!=expected[0] or not 0<len(raw)<=65536:_deny()
        def recheck():
            root=_historical_root(scope)
            _inventory(root,('steps',),{x[0] for x in pins})
            for pinned in pins:_check_pinned(root,pinned)
            _historical_current(scope)
        recheck()
        if raw is not None and export_guard.checked_bytes(raw)!=raw:_deny()
        recheck()
        return proof,raw
    except Exception:
        return None
    finally:
        if scope is not None:
            with _LOCK:_HISTORICAL.discard(scope)


def terminal_selected(binding,permit,project_id,conversation_id,mid):
    """Independent historical permission, exact completed anchored proof only."""
    result=_historical_verified(binding,permit,project_id,conversation_id,mid,None)
    return result[0] if result is not None else None

def download_selected(binding,permit,project_id,conversation_id,mid,name):
    """Fixed enum only. None means HOLD; bytes only after complete anchored receipt closure."""
    if type(name) is not str or name not in ARTIFACT_NAMES:return None
    result=_historical_verified(binding,permit,project_id,conversation_id,mid,name)
    return result[1] if result is not None else None

def _budget_local(run):
    """Build the existing advisory types from the real claimed joined state."""
    import math
    import hashlib
    import adaptive_resource_budget as b
    import hybrid_director as hybrid
    import autonomous_engine as ae
    from dataclasses import replace
    a=run.approval;c=a.binding.approval.claim
    with _reader(run) as db:
        m=ae.load(db,run.mid)
        row=db.execute('SELECT actions,calls,tokens,seconds,deadline,policy,revoked,capabilities,routes,cloud_data FROM grants WHERE mission=?',(run.mid,)).fetchone()
        if db.execute('SELECT COUNT(*) FROM agent_missions').fetchone()!=(1,) or db.execute('SELECT COUNT(*) FROM executions').fetchone()!=(0,):_deny()
        checkpoint=mh.digest(hand.ready.dump(m))
    now=math.ceil(time.time()); deadline=math.floor(row[4])
    b._fresh(a.route_proof.as_of,now,a.route_proof.expires)
    limits=b.MissionLimits(**m['limits']); used=b.Counters(**m['used'])
    g=b.Grant(run.mid,'0'*64,row[5],bool(row[6]),*row[:4],deadline,
              tuple(__import__('json').loads(row[7])),tuple(__import__('json').loads(row[8])),tuple(__import__('json').loads(row[9])))
    g=replace(g,grant_sha256=b._grant_pin(g))
    missions=(b.MissionUsage(run.mid,c.project_id,used),);inventory=b._inventory_pin(missions,())
    project=b.ProjectLimit(limits.steps,limits.local,limits.cloud,limits.tool,row[0],row[1],row[2],row[3],deadline)
    projected={**m,'used':{**m['used'],'steps':1,'local':1}}
    run.prompt=_schema_for(run).prompt(projected)
    actual=run.prompt.encode()
    if mh.digest(run.prompt)!=a.prompt_sha256 or ae.tools.quotas.estimate_input(run.prompt)+a.overhead_tokens>a.context_tokens:_deny()
    work=mh.digest(a.consent_id+'work')[:32];actionid=mh.digest(a.consent_id+'action')[:32]
    def make(payload):
        digest=mh.digest(payload)
        from security_control import ExecutionRequest
        sec=min(deadline-now-1,240)
        req=ExecutionRequest.create(run.mid,'director',{'prompt':payload,'structured':True},destination='local',
                data_class='LOCAL',calls=1,tokens=32768,seconds=sec)
        proof=b.RequestProof('local',mh.digest(a.consent_id+'prospective')[:32],req.fingerprint,
            b._request_binding(req.fingerprint,1,32768,sec),digest,mh.digest(a.source_sha256+digest),True,a.context_tokens)
        p=b.Proposal(1,run.mid,g.grant_sha256,checkpoint,inventory,now,work,actionid,1,1,'director','local',
            digest,False,False,len(payload.encode()),len(payload),a.overhead_tokens,(proof,))
        s=b.Snapshot(1,'ISOLATED_SYNTHETIC',c.project_id,c.root_binding_sha256,True,inventory,True,
            run.mid,checkpoint,g,work,now,now,deadline,'running',False,True,True,False,False,
            limits,used,'local',('local',),(),project,missions,(),(),(a.route_proof,),2,p)
        return s,p
    s,p=make(m['goal'])
    proof=hybrid.RouteProof(a.source_sha256,mh.digest(m['goal']),'fixture-inert',True,90,'fixture-current-suite',False,s,p)
    approval=hybrid.Approval(hybrid.SCOPE,a.source_sha256,mh.digest(m['goal']),c.project_id,'PRIVATE',True,
        'fixture-current-suite',a.route_proof.as_of,a.route_proof.expires,(hybrid.proof_digest(proof),))
    choice=hybrid.select(approval,(proof,),enabled=True,now=now)
    s,p=make(run.prompt);d=b.evaluate(s,p)
    if (choice.status,choice.route,choice.model,choice.estimated_calls)!=('SYNTHETIC_CHOSEN','local','fixture-inert',1) or d.status!='ADVISORY_CONTINUE' or d.route!='local' or d.estimated_calls!=1:_deny()
    run.approved_budget=True

def run_local_turn(owner,approval):
    """Fresh, one-shot synthetic local turn; never adopt a prior claimed pin."""
    attempted=False;run=None;pin=None
    import sys
    history=sys.modules.get('project_selected_local_history')
    enrolled=None;publication=None;closed=False
    try:
        if history is not None:enrolled=history._begin(owner,approval)
        st=_local_approval(owner,approval);pin=st._lease.integrity
        if enrolled is not None and st is not enrolled.store:_deny()
        if history is None and hasattr(approval.binding.approval.binding.goal.approval.server,'_project_selected_local_history_fixture'):_deny()
        with _LOCK:
            if pin in _SPENT or pin in _RUN_SPENT:return UNCERTAIN
            _RUN_SPENT.add(pin);attempted=True
            spent=owner.consume_run(approval)
            if type(spent) is not LocalRunSpent or spent.approval is not approval or spent.disposition!='SPENT':_deny()
            _LOCAL_PENDING[pin]=(owner,approval)
        b=approval.binding
        if _claim_selected(b,b.approval).status!='CLAIMED':return UNCERTAIN
        st=_local_approval(owner,approval)
        with st._transaction():
            db=st._conn;s=_selected(b,st,db,claimed=True)
            pair=db._before;anchor=host._anchor_bytes(st._lease.db)
            if host._decode_anchor(anchor)!=pair:_deny()
        run=LocalRun(owner,approval,pin,pair,anchor)
        with _LOCK:_RUNS[pin]=run
        _budget_local(run)
        import autonomous_engine as ae
        import execution_authority as authority
        m=ae.begin_decision(run.mid,_run=run)
        fresh=ae.admit_decision(run.mid,'local',run.prompt,True,_run=run)
        f=fresh['inflight']
        with authority.scope(run.mid,f['security_execution'],'director','local',f['security_seconds'],
                             args={'prompt':run.prompt,'structured':True},local_model='fixture-inert',_run=run):
            answer,usage=ae.tools.invoke(fresh,'local',run.prompt,True)
        import json
        raw=json.loads(answer)
        if raw!=_schema_for(run).RAW_ACTION or usage!=_schema_for(run).USAGE:_deny()
        action=ae.validate(fresh,raw,_run=run);run.validated=True
        m=ae.begin_action(run.mid,action,usage,_run=run)
        aid=m['inflight']['id'];root=ae.workspace(run.mid,_run=run)
        with ae.safe.capture_result(root,run.mid,aid,_run=run) as capture:
            folder=ae.tools.safe_path(root,'steps/'+aid)
            ae.safe.write_text(root,'steps/'+aid+'/action.json',ae.dump(ae.journal.action_summary(action)),exclusive=True)
            result=ae.tools.execute(m,action,root,folder,_run=run)
        # Pin the actual captured evidence before atomic close.
        rows=capture.rows('evidence')
        snapshots={x['path']:ae.safe.read_snapshot(root,x['path'],65536,digest=x['sha256'],size=x['size'],
                                    identity=(x['dev'],x['ino'])) for x in rows}
        run.report_pin=(aid,capture.folder_identity,rows,snapshots)
        m=ae.finish_action(run.mid,aid,result=result,capture=capture,_run=run)
        with _reader(run) as db:
            from security_control import SecurityControl
            control=SecurityControl.in_transaction(db)
            checked=ae.tools.verified_record(m,m['evidence'][0],'evidence',root,control=control,_run=run)
            if checked!=snapshots or run.phase!='closed':_deny()
            if enrolled is not None:publication=history._capture(enrolled,run,db,root,checked,control)
        closed=True
        return Receipt('SYNTHETIC_LOCAL_TURN_VERIFIED','PAUSED_NO_FURTHER_DISPATCH',mission_id=run.mid)
    except Exception:
        return UNCERTAIN if attempted else HOLD
    finally:
        if pin is not None and attempted:
            with _LOCK:
                if _LOCAL_PENDING.get(pin)==(owner,approval):_LOCAL_PENDING.pop(pin,None)
                if run is not None and _RUNS.get(pin) is run:del _RUNS[pin]
        if enrolled is not None:
            if closed:
                if not history._publish(enrolled,publication):return UNCERTAIN
            else:history._failed(enrolled)

def _budget_gemini(run):
    import math,json
    import adaptive_resource_budget as b
    import hybrid_director as hybrid
    import autonomous_engine as ae
    from security_control import ExecutionRequest
    a=run.approval;ca=a.binding.approval;c=ca.claim;gp=ca.proof
    with _reader(run) as db:
        m=ae.load(db,run.mid)
        row=db.execute('SELECT actions,calls,tokens,seconds,deadline,policy,revoked,capabilities,routes,cloud_data FROM grants WHERE mission=?',(run.mid,)).fetchone()
        if db.execute('SELECT COUNT(*) FROM agent_missions').fetchone()!=(1,) or db.execute('SELECT COUNT(*) FROM executions').fetchone()!=(0,):_deny()
        checkpoint=mh.digest(hand.ready.dump(m))
    now=math.ceil(time.time()); deadline=math.floor(row[4])
    b._fresh(gp.as_of,now,gp.expires)
    limits=b.MissionLimits(**m['limits']); used=b.Counters(**m['used'])
    g=b.Grant(run.mid,'0'*64,row[5],bool(row[6]),*row[:4],deadline,
              tuple(json.loads(row[7])),tuple(json.loads(row[8])),tuple(json.loads(row[9])))
    g=replace(g,grant_sha256=b._grant_pin(g))
    missions=(b.MissionUsage(run.mid,c.project_id,used),);inventory=b._inventory_pin(missions,())
    project=b.ProjectLimit(limits.steps,limits.local,limits.cloud,limits.tool,row[0],row[1],row[2],row[3],deadline)
    projected={**m,'used':{**m['used'],'steps':1,'cloud':1}}
    run.prompt=_schema_for(run).prompt(projected)
    if mh.digest(run.prompt)!=a.prompt_sha256 or ae.tools.quotas.estimate_input(run.prompt)+a.overhead_tokens>a.context_tokens:_deny()
    work=mh.digest(a.consent_id+'work')[:32];actionid=mh.digest(a.consent_id+'action')[:32]
    export_digest=mh.digest(mh.canonical(asdict(ca.export)))
    def make(payload):
        digest=mh.digest(payload)
        sec=min(deadline-now-1,180)
        req=ExecutionRequest.create(run.mid,'director',{'prompt':payload,'structured':True},destination=ca.route,
                data_class='PUBLIC',calls=1,tokens=32768,seconds=sec)
        proof=b.RequestProof(ca.route,mh.digest(a.consent_id+'prospective')[:32],req.fingerprint,
            b._request_binding(req.fingerprint,1,32768,sec),digest,mh.digest(gp.source_sha256+digest),True,a.context_tokens)
        p=b.Proposal(1,run.mid,g.grant_sha256,checkpoint,inventory,now,work,actionid,1,1,'director',ca.route,
            digest,False,False,len(payload.encode()),len(payload),a.overhead_tokens,(proof,))
        s=b.Snapshot(1,'ISOLATED_SYNTHETIC',c.project_id,c.root_binding_sha256,True,inventory,True,
            run.mid,checkpoint,g,work,now,now,deadline,'running',False,True,True,False,False,
            limits,used,ca.route,(ca.route,),(),project,missions,(),(gp.account,),(gp.route,),2,p)
        public=b.SelectedPublicAdvisory('SELECTED_SYNTHETIC_GEMINI_PUBLIC_V1',c.project_id,run.mid,
            checkpoint,g.grant_sha256,inventory,digest,c.draft_sha256,export_digest,gp.source_sha256,
            gp.account.account_id,gp.account.config_sha256,gp.input_upper,gp.total_upper,gp.expires)
        return s,p,public
    s,p,public=make(m['goal'])
    proof=hybrid.RouteProof(gp.source_sha256,c.draft_sha256,ca.model,True,90,'fixture-current-suite',True,s,p)
    approval=hybrid.Approval(hybrid.SCOPE,gp.source_sha256,c.draft_sha256,c.project_id,'PUBLIC',False,
        'fixture-current-suite',gp.as_of,gp.expires,(hybrid.proof_digest(proof),))
    choice=hybrid.select_selected_public(approval,(proof,),public,enabled=True,now=now)
    s,p,public=make(run.prompt);d=b.evaluate_selected_public(s,p,public)
    if (choice.status,choice.route,choice.model,choice.estimated_calls)!=('SYNTHETIC_CHOSEN',ca.route,ca.model,1) or d.status!='ADVISORY_CONTINUE' or d.route!=ca.route or d.estimated_calls!=1:_deny()
    run.project_limit=project;run.approved_budget=True

def _scope_context(run):
    import hashlib
    ca=run.approval.binding.approval;c=ca.claim
    return GeminiScopeContext(c.project_id,c.conversation_id,c.mission_id,c.saved_revision,c.owner_generation,
        mh.digest(mh.canonical(c.row())),mh.digest(mh.canonical(ca.association.row())),c.draft_sha256,
        mh.digest(mh.canonical(asdict(ca.export))),run.approval.prompt_sha256,_gemini_proof(ca),run.eid,
        run.expected,hashlib.sha256(run.anchor).hexdigest(),run.approval.quota_identity,run.approval.quota_anchor_sha256,
        run.project_limit,ca.proof.input_upper,ca.proof.total_upper)

def gemini_scope_digest(context):
    if type(context) is not GeminiScopeContext:_deny()
    return mh.digest(mh.canonical(asdict(context)))

def _check_quota_scope(run):
    import scoped_cloud_budget as quota
    a=run.scope_approval;ctx=run.scope_context;ca=run.approval.binding.approval;gp=ca.proof
    _run_current(run)
    if type(a) is not GeminiScopeApproval or a.context is not ctx or run.owner.approved_scope() is not a:_deny()
    observed=run.owner.observe_scope()
    if type(observed) is not GeminiScopeApproval or observed is a or observed!=a or observed.binding is not a.binding:_deny()
    if type(a.binding) is not quota.Binding or type(a.binding.approval) is not quota.Approval:_deny()
    q=a.binding.approval
    intent=quota.Intent(ctx.project_id,ctx.mission_id,ctx.execution_id,gp.shared_id,1,32768,
                       ctx.project_limit,gp.account,gp.route,ctx.input_upper,ctx.total_upper)
    if (q.scope!=quota.SCOPE or q.generation!=ctx.generation or q.source_sha256!=gemini_scope_digest(ctx)
            or q.identity!=ctx.quota_identity or (q.as_of,q.expires)!=(gp.as_of,gp.expires)
            or q.intents!=(intent,)):_deny()
    path,now=quota._current(a.binding)
    quota._catalogue(q,now)
    return a.binding,path

def _quota_anchor_fence(run):
    import hashlib
    if run.witness is None:_deny()
    binding,path=_check_quota_scope(run)
    if hashlib.sha256(host._anchor_bytes(path)).hexdigest()!=run.witness.anchor_sha256:_deny()

def run_gemini_prewire(owner,approval):
    """Actual fresh PUBLIC lease + scoped quota binding. No transport capability."""
    if type(approval) is not GeminiRunApproval:return HOLD
    return _run_gemini(owner,approval)

def run_full_gemini(owner,approval):
    """Fresh full synthetic approval only; never adopt B1."""
    if type(approval) is not FullGeminiApproval:return HOLD
    return _run_gemini(owner,approval)

def _run_gemini(owner,approval):
    import hashlib
    import scoped_cloud_budget as quota
    attempted=False;run=None;pin=None
    try:
        st=_gemini_run_approval(owner,approval);pin=st._lease.integrity
        path=quota._identity(approval.quota_identity)
        if hashlib.sha256(host._anchor_bytes(path)).hexdigest()!=approval.quota_anchor_sha256:_deny()
        with _LOCK:
            if pin in _SPENT or pin in _RUN_SPENT:return UNCERTAIN
            _RUN_SPENT.add(pin);attempted=True
            spent=owner.consume_run(approval)
            if type(spent) is not (FullGeminiSpent if type(approval) is FullGeminiApproval else GeminiRunSpent) or spent.approval is not approval or spent.disposition!='SPENT':_deny()
            _GEMINI_PENDING[pin]=(owner,approval)
        b=approval.binding
        if _claim_selected(b,b.approval).status!='CLAIMED':return UNCERTAIN
        st=_gemini_run_approval(owner,approval)
        with st._transaction():
            db=st._conn;_selected(b,st,db,claimed=True)
            pair=db._before;anchor=host._anchor_bytes(st._lease.db)
            if host._decode_anchor(anchor)!=pair:_deny()
        run=GeminiRun(owner,approval,pin,pair,anchor)
        with _LOCK:_RUNS[pin]=run
        _budget_gemini(run)
        import autonomous_engine as ae
        import execution_authority as authority
        m=ae.begin_decision(run.mid,_run=run)
        fresh=ae.admit_decision(run.mid,b.approval.route,run.prompt,True,_run=run)
        run.eid=fresh['inflight']['security_execution']
        authority.bind_gemini_prewire(run,run.eid)
        # No studio lock is retained while independent scope is issued or quota is read/written.
        ctx=_scope_context(run);run.scope_context=ctx
        run.scope_approval=owner.issue_scope(ctx)
        binding,path=_check_quota_scope(run)
        if hashlib.sha256(host._anchor_bytes(path)).hexdigest()!=ctx.quota_anchor_sha256:_deny()
        with _reader(run):pass
        # Exact one fresh selected intent. No optimistic deduction of other rows.
        result=quota.reserve(binding,run.eid,enabled=True,expected_anchor_sha256=ctx.quota_anchor_sha256)
        if result.status!='SYNTHETIC_RESERVED' or type(result.row_id) is not int:return UNCERTAIN
        run.witness=quota.verify_reservation(binding,run.eid,result.row_id)
        if not quota.reference_matches(run.witness):_deny()
        _quota_anchor_fence(run)
        authority.record_gemini_prewire_quota(run,run.eid)
        with _reader(run) as db:
            if run.phase!='quota_bound' or db.execute('SELECT quota_receipt,transport_started FROM executions WHERE id=?',(run.eid,)).fetchone()!=(run.witness.reference,0):_deny()
        if quota.verify_reservation(binding,run.eid,result.row_id)!=run.witness:_deny()
        _quota_anchor_fence(run)
        _run_current(run)
        if host._anchor_bytes(st._lease.db)!=run.anchor:_deny()
        if not _full_gemini(run):return Receipt('QUOTA_BOUND','HOLD_NO_TRANSPORT',mission_id=run.mid)
        f=fresh['inflight']
        with authority.scope(run.mid,run.eid,'director',b.approval.route,f['security_seconds'],
                             args={'prompt':run.prompt,'structured':True},_run=run):
            answer,usage=ae.tools.invoke(fresh,b.approval.route,run.prompt,True)
        import json
        raw=json.loads(answer)
        if raw!=_schema_for(run).RAW_ACTION or usage!=_schema_for(run).USAGE or not run.sent:_deny()
        _verify_full_quota(run)
        action=ae.validate(fresh,raw,_run=run);run.validated=True
        m=ae.begin_action(run.mid,action,usage,_run=run)
        aid=m['inflight']['id'];root=ae.workspace(run.mid,_run=run)
        with ae.safe.capture_result(root,run.mid,aid,_run=run) as capture:
            folder=ae.tools.safe_path(root,'steps/'+aid)
            ae.safe.write_text(root,'steps/'+aid+'/action.json',ae.dump(ae.journal.action_summary(action)),exclusive=True)
            result=ae.tools.execute(m,action,root,folder,_run=run)
        rows=capture.rows('evidence')
        snapshots={x['path']:ae.safe.read_snapshot(root,x['path'],65536,digest=x['sha256'],size=x['size'],
                                    identity=(x['dev'],x['ino'])) for x in rows}
        run.report_pin=(aid,capture.folder_identity,rows,snapshots)
        _verify_full_quota(run)
        m=ae.finish_action(run.mid,aid,result=result,capture=capture,_run=run)
        with _reader(run) as db:
            from security_control import SecurityControl
            checked=ae.tools.verified_record(m,m['evidence'][0],'evidence',root,control=SecurityControl.in_transaction(db),_run=run)
            if checked!=snapshots or run.phase!='closed':_deny()
        _verify_full_quota(run)
        with _reader(run):pass
        _quota_anchor_fence(run)
        return Receipt('SYNTHETIC_GEMINI_TURN_VERIFIED','PAUSED_NO_FURTHER_DISPATCH',mission_id=run.mid)
    except Exception:
        return UNCERTAIN if attempted else HOLD
    finally:
        if pin is not None and attempted:
            with _LOCK:
                if _GEMINI_PENDING.get(pin)==(owner,approval):_GEMINI_PENDING.pop(pin,None)
                if run is not None and _RUNS.get(pin) is run:del _RUNS[pin]


@dataclass(frozen=True,slots=True)
class SoftwareRunApproval:
    binding: SoftwareClaimBinding
    consent_id: str
    expires_ns: int
    pins: tuple
    source_identities: tuple
    recipe: str='SOFTWARE_CSV_VALIDATOR_V1'

@dataclass(frozen=True,slots=True)
class SoftwareRunSpent:
    approval: SoftwareRunApproval
    disposition: str='SPENT'

@dataclass(eq=False)
class SoftwareRun(_Run):
    bundle: tuple|None=None

_SOFTWARE_PENDING=weakref.WeakKeyDictionary()

def software_run_digest(a):
    if type(a) is not SoftwareRunApproval or type(a.binding) is not SoftwareClaimBinding:_deny()
    b=a.binding.approval
    return mh.digest(mh.canonical([a.recipe,a.consent_id,a.expires_ns,a.pins,a.source_identities,b.claim.row(),b.association.row(),
        b.consent_id,b.policy_sha256,b.source_sha256,b.limits,b.ready_pair.ledger_sha256,
        b.ready_pair.metadata_sha256,b.anchor_sha256,mh.digest(b.session.token),b.permit.expires_ns]))

def _software_approval(owner,a):
    import software_delivery_fixture as recipe
    if (not isinstance(owner,RunOwner) or type(a) is not SoftwareRunApproval or type(a.binding) is not SoftwareClaimBinding
            or owner is a.binding.owner or type(a.recipe) is not str or a.recipe!=recipe.RECIPE
            or type(a.pins) is not tuple or a.pins!=recipe.PINS or not mh.hexvalue(a.consent_id,32)
            or type(a.expires_ns) is not int or not time.monotonic_ns()<a.expires_ns<=time.monotonic_ns()+300_000_000_000
            or owner.approved_run() is not a):_deny()
    b=a.binding;c=b.approval.claim
    observed=owner.observe_run()
    if (type(observed) is not SoftwareRunApproval or observed is a or observed!=a or observed.binding is not b
            or b.approval.run_sha256!=software_run_digest(a) or a.consent_id in (c.mission_id,c.approval_id,b.approval.consent_id)):_deny()
    st=_current(b)
    if a.consent_id==st._lease.integrity._handoff_source:_deny()
    if type(a.source_identities) is not tuple or a.source_identities!=recipe.source_identities():_deny()
    recipe.reviewed_files(a.pins)
    if a.source_identities!=recipe.source_identities():_deny()
    return st

def run_software(owner,approval):
    """One fresh separately approved recipe. Never adopts a claim-only profile."""
    attempted=False;pin=None;run=None
    try:
        st=_software_approval(owner,approval);pin=st._lease.integrity
        with _LOCK:
            if pin in _SPENT or pin in _RUN_SPENT:return UNCERTAIN
            _RUN_SPENT.add(pin);attempted=True
            spent=owner.consume_run(approval)
            if type(spent) is not SoftwareRunSpent or spent.approval is not approval or spent.disposition!='SPENT':_deny()
            _SOFTWARE_PENDING[pin]=(owner,approval)
        b=approval.binding
        if _claim_selected(b,b.approval).status!='CLAIMED':_deny()
        st=_software_approval(owner,approval)
        with st._transaction():
            db=st._conn;s=_selected(b,st,db,claimed=True)
            pair=db._before;anchor=host._anchor_bytes(st._lease.db)
            if host._decode_anchor(anchor)!=pair:_deny()
        pin._software_run_claim_digest=_digest(b.approval)
        run=SoftwareRun(owner,approval,pin,pair,anchor)
        with _LOCK:_RUNS[pin]=run
        import autonomous_engine as ae
        import software_delivery_fixture as recipe
        m=ae.begin_decision(run.mid,_run=run)
        action=ae.validate(m,_schema_for(run).RAW_ACTION,_run=run)
        m=ae.begin_action(run.mid,action,{},_run=run)
        aid=m['inflight']['id'];root=ae.workspace(run.mid,_run=run)
        with ae.safe.capture_result(root,run.mid,aid,_run=run) as capture:
            folder=root/'steps'/aid
            ae.safe.write_text(root,'steps/'+aid+'/action.json',ae.dump(ae.journal.action_summary(action)),exclusive=True)
            result=ae.tools.execute(m,action,root,folder,_run=run)
        rows=capture.rows('evidence')
        snapshots={x['path']:ae.safe.read_snapshot(root,x['path'],16384,digest=x['sha256'],size=x['size'],
                                    identity=(x['dev'],x['ino'])) for x in rows}
        expected={'steps/'+aid+'/'+name:raw for name,raw in run.bundle}
        expected['steps/'+aid+'/action.json']=ae.dump(ae.journal.action_summary(action)).encode()
        if snapshots!=expected or len(rows)!=6 or sum(len(raw) for raw in snapshots.values())>65536:_deny()
        run.report_pin=(aid,capture.folder_identity,rows,snapshots)
        m=ae.finish_action(run.mid,aid,result=result,capture=capture,_run=run)
        with _reader(run) as db:
            from security_control import SecurityControl
            checked=ae.tools.verified_record(m,m['evidence'][0],'evidence',root,control=SecurityControl.in_transaction(db),_run=run)
            if checked!=snapshots or run.phase!='closed':_deny()
        return Receipt('ARTIFACTS_VERIFIED_CLI_HOLD','PAUSED_NO_FURTHER_DISPATCH',mission_id=run.mid)
    except Exception:
        if attempted and pin is not None:pin.poison()
        return UNCERTAIN if attempted else HOLD
    finally:
        if pin is not None and attempted:
            with _LOCK:
                if _SOFTWARE_PENDING.get(pin)==(owner,approval):_SOFTWARE_PENDING.pop(pin,None)
                if run is not None and _RUNS.get(pin) is run:del _RUNS[pin]

class ResearchRunOwner(RunOwner):
    """Separate independently observed one-shot publication owner."""

@dataclass(frozen=True,slots=True)
class ResearchRunApproval:
    binding: ResearchPublicationClaimBinding
    consent_id: str
    expires_ns: int
    pins: tuple
    source_identities: tuple
    provenance: tuple
    recipe: str='RESEARCH_BIBLIOGRAPHY_V1'

@dataclass(frozen=True,slots=True)
class ResearchRunSpent:
    approval: ResearchRunApproval
    disposition: str='SPENT'

@dataclass(eq=False)
class ResearchRun(_Run):
    bundle: tuple|None=None
    eid: str|None=None

_RESEARCH_PENDING=weakref.WeakKeyDictionary()

def research_run_digest(a):
    if type(a) is not ResearchRunApproval or type(a.binding) is not ResearchPublicationClaimBinding:_deny()
    b=a.binding.approval
    return mh.digest(mh.canonical([a.recipe,a.consent_id,a.expires_ns,a.pins,a.source_identities,a.provenance,b.claim.row(),b.association.row(),
        b.consent_id,b.policy_sha256,b.input_pins,b.limits,b.ready_pair.ledger_sha256,
        b.ready_pair.metadata_sha256,b.anchor_sha256,mh.digest(b.session.token),b.permit.expires_ns]))

def _research_approval(owner,a):
    import research_delivery_fixture as recipe
    if (not isinstance(owner,ResearchRunOwner) or type(a) is not ResearchRunApproval or type(a.binding) is not ResearchPublicationClaimBinding
            or owner is a.binding.owner or type(a.recipe) is not str or a.recipe!=recipe.RECIPE
            or type(a.pins) is not tuple or a.pins!=recipe.PINS
            or any(type(row) is not tuple or len(row)!=3 or type(row[0]) is not str or type(row[1]) is not int or type(row[2]) is not str for row in a.pins)
            or not mh.hexvalue(a.consent_id,32)
            or type(a.expires_ns) is not int or not time.monotonic_ns()<a.expires_ns<=time.monotonic_ns()+300_000_000_000
            or owner.approved_run() is not a):_deny()
    b=a.binding;c=b.approval.claim
    observed=owner.observe_run()
    if (type(observed) is not ResearchRunApproval or observed is a or observed!=a or observed.binding is not b
            or b.approval.run_sha256!=research_run_digest(a) or a.consent_id in (c.mission_id,c.approval_id,b.approval.consent_id)):_deny()
    st=_current(b)
    if any(owner is x for x in (b.approval.binding.owner,b.approval.binding.goal.owner,st._lease.integrity._research_owner)) or a.consent_id==st._lease.integrity._handoff_source:_deny()
    if (type(a.source_identities) is not tuple or a.source_identities!=recipe.source_identities()
            or any(type(row) is not tuple or len(row)!=5 or any(type(v) is not int for v in row) for row in a.source_identities)):_deny()
    recipe.reviewed_files(a.pins,a.provenance)
    if a.source_identities!=recipe.source_identities():_deny()
    return st

def run_research(owner,approval):
    """One fresh separately approved recipe. Never adopts a claim-only profile."""
    attempted=False;pin=None;run=None
    try:
        st=_research_approval(owner,approval);pin=st._lease.integrity
        with _LOCK:
            if pin in _SPENT or pin in _RUN_SPENT:return UNCERTAIN
            _RUN_SPENT.add(pin);attempted=True
            spent=owner.consume_run(approval)
            if type(spent) is not ResearchRunSpent or spent.approval is not approval or spent.disposition!='SPENT':_deny()
            _RESEARCH_PENDING[pin]=(owner,approval)
        b=approval.binding
        if _claim_selected(b,b.approval).status!='CLAIMED':_deny()
        st=_research_approval(owner,approval)
        with st._transaction():
            db=st._conn;s=_selected(b,st,db,claimed=True)
            pair=db._before;anchor=host._anchor_bytes(st._lease.db)
            if host._decode_anchor(anchor)!=pair:_deny()
        pin._research_run_claim_digest=_digest(b.approval)
        run=ResearchRun(owner,approval,pin,pair,anchor)
        with _LOCK:_RUNS[pin]=run
        import autonomous_engine as ae
        import research_delivery_fixture as recipe
        m=ae.begin_decision(run.mid,_run=run)
        action=ae.validate(m,_schema_for(run).RAW_ACTION,_run=run)
        m=ae.begin_action(run.mid,action,{},_run=run)
        aid=m['inflight']['id'];root=ae.workspace(run.mid,_run=run)
        with ae.safe.capture_result(root,run.mid,aid,_run=run) as capture:
            folder=root/'steps'/aid
            ae.safe.write_text(root,'steps/'+aid+'/action.json',ae.dump(ae.journal.action_summary(action)),exclusive=True)
            result=ae.tools.execute(m,action,root,folder,_run=run)
        rows=capture.rows('evidence')
        snapshots={x['path']:ae.safe.read_snapshot(root,x['path'],16384,digest=x['sha256'],size=x['size'],
                                    identity=(x['dev'],x['ino'])) for x in rows}
        expected={'steps/'+aid+'/'+name:raw for name,raw in run.bundle}
        expected['steps/'+aid+'/action.json']=ae.dump(ae.journal.action_summary(action)).encode()
        if snapshots!=expected or len(rows)!=6 or sum(len(raw) for raw in snapshots.values())!=4372:_deny()
        run.report_pin=(aid,capture.folder_identity,rows,snapshots)
        m=ae.finish_action(run.mid,aid,result=result,capture=capture,_run=run)
        with _reader(run) as db:
            from security_control import SecurityControl
            checked=ae.tools.verified_record(m,m['evidence'][0],'evidence',root,control=SecurityControl.in_transaction(db),_run=run)
            if checked!=snapshots or run.phase!='closed':_deny()
        _run_root(run)
        if host._anchor_bytes(st._lease.db)!=run.anchor:_deny()
        return Receipt('BIBLIOGRAPHIC_ARTIFACTS_VERIFIED','PAUSED_NO_FURTHER_DISPATCH',mission_id=run.mid)
    except Exception:
        if attempted and pin is not None:pin.poison()
        return UNCERTAIN if attempted else HOLD
    finally:
        if pin is not None and attempted:
            with _LOCK:
                if _RESEARCH_PENDING.get(pin)==(owner,approval):_RESEARCH_PENDING.pop(pin,None)
                if run is not None and _RUNS.get(pin) is run:del _RUNS[pin]

class PumpRunOwner(RunOwner):
    """Separate independently observed one-shot publication owner."""

@dataclass(frozen=True,slots=True)
class PumpRunApproval:
    binding: PumpPublicationClaimBinding
    consent_id: str
    expires_ns: int
    pins: tuple
    source_identities: tuple
    recipe: str='PUMP_SYSTEM_DEMAND_V1'

@dataclass(frozen=True,slots=True)
class PumpRunSpent:
    approval: PumpRunApproval
    disposition: str='SPENT'

@dataclass(eq=False)
class PumpRun(_Run):
    bundle: tuple|None=None
    eid: str|None=None
    producer_started: bool=False

_PUMP_PENDING=weakref.WeakKeyDictionary()

def pump_run_digest(a):
    if type(a) is not PumpRunApproval or type(a.binding) is not PumpPublicationClaimBinding:_deny()
    b=a.binding.approval
    return mh.digest(mh.canonical([a.recipe,a.consent_id,a.expires_ns,a.pins,a.source_identities,b.claim.row(),b.association.row(),
        b.consent_id,b.policy_sha256,b.input_pins,b.limits,b.ready_pair.ledger_sha256,
        b.ready_pair.metadata_sha256,b.anchor_sha256,mh.digest(b.session.token),b.permit.expires_ns]))

def _pump_approval(owner,a,*,_ready_run=None):
    if _ready_run is not None:
        from project_pump_ready_run import validate_context,callback_guard
        ctx=_ready_run
        if ctx.owner is not owner or ctx.permit.run is not a:_deny()
        st=validate_context(ctx,a.binding)
        with callback_guard(st._lease.integrity):return _pump_approval_fields(owner,a,_ready_run=ctx,store=st)
    return _pump_approval_fields(owner,a)

def _pump_approval_fields(owner,a,*,_ready_run=None,store=None):
    if (type(a) is PumpRunApproval and type(a.binding) is PumpPublicationClaimBinding
            and type(a.binding.approval) is PumpPublicationClaimApproval
            and type(a.binding.approval.binding) is hand._PumpBinding
            and hand.pump_input_isolated(a.binding.approval.binding.goal.approval.server) and _ready_run is None):_deny()
    import pump_delivery_fixture as recipe
    if (not isinstance(owner,PumpRunOwner) or type(a) is not PumpRunApproval or type(a.binding) is not PumpPublicationClaimBinding
            or owner is a.binding.owner or type(a.recipe) is not str or a.recipe!=recipe.RECIPE
            or type(a.pins) is not tuple or a.pins!=recipe.PINS
            or any(type(row) is not tuple or len(row)!=3 or type(row[0]) is not str or type(row[1]) is not int or type(row[2]) is not str for row in a.pins)
            or not mh.hexvalue(a.consent_id,32)
            or type(a.expires_ns) is not int or not time.monotonic_ns()<a.expires_ns<=time.monotonic_ns()+300_000_000_000
            or owner.approved_run() is not a):_deny()
    b=a.binding;c=b.approval.claim
    observed=owner.observe_run()
    if (type(observed) is not PumpRunApproval or observed is a or observed!=a or observed.binding is not b
            or b.approval.run_sha256!=pump_run_digest(a) or a.consent_id in (c.mission_id,c.approval_id,b.approval.consent_id)):_deny()
    st=_current_fields(b,_ready_run=_ready_run) if _ready_run is not None else _current(b)
    if any(owner is x for x in (b.approval.binding.owner,b.approval.binding.goal.owner,st._lease.integrity._pump_owner)) or a.consent_id==st._lease.integrity._handoff_source:_deny()
    if (type(a.source_identities) is not tuple or a.source_identities!=recipe.source_identities()
            or any(type(row) is not tuple or len(row)!=5 or any(type(v) is not int for v in row) for row in a.source_identities)):_deny()
    recipe.reviewed_files(a.pins)
    if a.source_identities!=recipe.source_identities():_deny()
    return st

def run_pump(owner,approval,*,_ready_run=None):
    """One fresh separately approved recipe. Never adopts a claim-only profile."""
    attempted=False;pin=None;run=None
    from project_pump_ready_run import enter_core,selected_reader,callback_guard
    ctx=_ready_run
    try:
        if ctx is not None:enter_core(ctx,owner,approval)
        st=_pump_approval(owner,approval,_ready_run=ctx);pin=st._lease.integrity
        if pin in _SPENT or pin in _RUN_SPENT:return UNCERTAIN
        with (selected_reader(ctx) if ctx is not None else st._transaction()):
            _selected(approval.binding,st,st._conn,claimed=False)
        if _pump_approval(owner,approval,_ready_run=ctx) is not st or __import__('hashlib').sha256(host._anchor_bytes(st._lease.db)).hexdigest()!=approval.binding.approval.anchor_sha256:_deny()
        if ctx is not None:
            with _LOCK:
                if pin in _SPENT or pin in _RUN_SPENT:return UNCERTAIN
                _RUN_SPENT.add(pin);attempted=True
            with callback_guard(pin):spent=owner.consume_run(approval)
            if type(spent) is not PumpRunSpent or spent.approval is not approval or spent.disposition!='SPENT':_deny()
            with _LOCK:_PUMP_PENDING[pin]=(owner,approval)
            ctx.phase='RUN_SPENT'
        else:
            with _LOCK:
                if pin in _SPENT or pin in _RUN_SPENT:return UNCERTAIN
                _RUN_SPENT.add(pin);attempted=True
                spent=owner.consume_run(approval)
                if type(spent) is not PumpRunSpent or spent.approval is not approval or spent.disposition!='SPENT':_deny()
                _PUMP_PENDING[pin]=(owner,approval)
        b=approval.binding
        if _claim_selected(b,b.approval,_ready_run=ctx).status!='CLAIMED':_deny()
        st=_pump_approval(owner,approval,_ready_run=ctx)
        with (selected_reader(ctx) if ctx is not None else st._transaction()):
            db=st._conn;s=_selected(b,st,db,claimed=True)
            pair=db._before;anchor=host._anchor_bytes(st._lease.db)
            if host._decode_anchor(anchor)!=pair:_deny()
        digest=_digest(b.approval)
        if ctx is not None:
            from project_pump_input import _LOCK as marker_lock
            with marker_lock:ctx.claim_digest=digest;pin._pump_run_claim_digest=digest
        else:pin._pump_run_claim_digest=digest
        run=PumpRun(owner,approval,pin,pair,anchor)
        with _LOCK:_RUNS[pin]=run
        if ctx is not None:ctx.run=run;ctx.phase='RUNNING'
        import autonomous_engine as ae
        import pump_delivery_fixture as recipe
        m=ae.begin_decision(run.mid,_run=run)
        action=ae.validate(m,_schema_for(run).raw_action(approval.binding.approval.binding.approval.parameters),_run=run)
        m=ae.begin_action(run.mid,action,{},_run=run)
        aid=m['inflight']['id'];root=ae.workspace(run.mid,_run=run)
        with ae.safe.capture_result(root,run.mid,aid,_run=run) as capture:
            folder=root/'steps'/aid
            ae.safe.write_text(root,'steps/'+aid+'/action.json',ae.dump(ae.journal.action_summary(action)),exclusive=True)
            result=ae.tools.execute(m,action,root,folder,_run=run)
        rows=capture.rows('evidence')
        snapshots={x['path']:ae.safe.read_snapshot(root,x['path'],16384,digest=x['sha256'],size=x['size'],
                                    identity=(x['dev'],x['ino'])) for x in rows}
        expected={'steps/'+aid+'/'+name:raw for name,raw in run.bundle}
        expected['steps/'+aid+'/action.json']=ae.dump(ae.journal.action_summary(action)).encode()
        if snapshots!=expected or len(rows)!=6 or sum(len(raw) for raw in snapshots.values())>65536:_deny()
        recipe.verify_bundle(approval.binding.approval.binding.approval.parameters,{k.rsplit('/',1)[1]:v for k,v in snapshots.items() if not k.endswith('/action.json')})
        if getattr(pin,'_pump_result_witness',None) is not None:_deny()
        run.report_pin=(aid,capture.folder_identity,rows,snapshots)
        witness=_schema_for(run).witness(run,rows,snapshots)
        if ctx is not None:
            with marker_lock:ctx.witness=witness;pin._pump_result_witness=witness
        else:pin._pump_result_witness=witness
        m=ae.finish_action(run.mid,aid,result=result,capture=capture,_run=run)
        with _reader(run) as db:
            from security_control import SecurityControl
            checked=ae.tools.verified_record(m,m['evidence'][0],'evidence',root,control=SecurityControl.in_transaction(db),_run=run)
            if checked!=snapshots or run.phase!='closed':_deny()
        _run_root(run)
        if host._anchor_bytes(st._lease.db)!=run.anchor:_deny()
        if ctx is not None:
            if ctx.writer is not None or ctx.ticket is not None or run.expected!=ctx.pair or run.anchor!=ctx.raw:_deny()
            ctx.phase='PAUSED_NO_FURTHER_DISPATCH'
        return Receipt('PUMP_ARTIFACTS_VERIFIED','PAUSED_NO_FURTHER_DISPATCH',mission_id=run.mid)
    except Exception:
        if attempted and pin is not None:pin.poison()
        return UNCERTAIN if attempted else HOLD
    finally:
        if pin is not None and attempted:
            with _LOCK:
                if _PUMP_PENDING.get(pin)==(owner,approval):_PUMP_PENDING.pop(pin,None)
                if run is not None and _RUNS.get(pin) is run:del _RUNS[pin]

# Independent historical SOFTWARE read. No execution owner or run is retained
# here; the original pin's volatile claim proof must still be current.
SOFTWARE_ARTIFACT_NAMES=('validator.py','test_validator.py','README.md','verification.json')
_SOFTWARE_CAPTURE_NAMES=frozenset((*SOFTWARE_ARTIFACT_NAMES,'action.json','result.txt'))


@dataclass(frozen=True,slots=True)
class SoftwareArtifactReadPermit:
    binding: hand._SoftwareBinding=field(repr=False)
    original: hand.ReadPermit=field(repr=False)
    pin: host.FixturePin=field(repr=False)
    association: mh.Association=field(repr=False)
    terminal_pair: host.SnapshotPair=field(repr=False)
    anchor_sha256: str=field(repr=False)
    execution_claim_sha256: str=field(repr=False)
    execution_id: str=field(repr=False)
    action_id: str=field(repr=False)
    record_sha256: str=field(repr=False)
    source_identities: tuple=field(repr=False)
    read_id: str=field(repr=False)
    expires_ns: int


class SoftwareArtifactReadOwner(ABC):
    @abstractmethod
    def approved_artifacts(self): ...
    @abstractmethod
    def observe_artifacts(self): ...


@dataclass(eq=False)
class _HistoricalSoftware:
    owner: SoftwareArtifactReadOwner
    permit: SoftwareArtifactReadPermit
    anchor: bytes=field(repr=False)

    @property
    def mid(self):return self.permit.original.claim.mission_id

    @property
    def action(self):return self.permit.action_id


@dataclass(frozen=True,slots=True)
class SoftwareTerminalProof:
    status: str
    execution: str
    used: tuple
    events: int
    receipts: int
    artifacts: int
    captured_files: int
    operational_authority: bool=False


_HISTORICAL_SOFTWARE=weakref.WeakKeyDictionary()


def _software_read_shape(binding,permit,project_id,conversation_id,mid):
    # Compare exact requested pair before consulting any owner, store or root.
    if (type(binding) is not hand._SoftwareBinding or type(permit) is not SoftwareArtifactReadPermit
            or permit.binding is not binding or type(binding.goal) is not hand.goal.GoalBinding
            or type(binding.goal.approval) is not hand.goal.GoalApproval or type(binding.approval) is not hand.Approval
            or type(permit.original) is not hand.ReadPermit or permit.original.goal is not binding.goal
            or type(permit.original.claim) is not mh.Claim or type(permit.association) is not mh.Association
            or permit.pin is not binding.goal.approval.read.pin
            or (project_id,conversation_id,mid)!=(binding.goal.approval.selection.project_id,binding.goal.approval.selection.conversation_id,binding.approval.mission_id)
            or (permit.original.claim.approval_id,permit.original.claim.saved_revision,permit.original.claim.draft_sha256,permit.original.claim.owner_generation)!=(
                binding.approval.approval_id,binding.goal.approval.selection.revision,binding.goal.approval.selection.draft_sha256,binding.goal.approval.generation)
            or any(not mh.hexvalue(v,32) for v in (project_id,conversation_id,mid))
            or (project_id,conversation_id,mid)!=(permit.original.claim.project_id,permit.original.claim.conversation_id,permit.original.claim.mission_id)
            or permit.association.mission_id!=mid or type(permit.pin) is not host.FixturePin
            or type(permit.terminal_pair) is not host.SnapshotPair or type(permit.source_identities) is not tuple
            or any(not mh.hexvalue(v,64) for v in (permit.terminal_pair.ledger_sha256,permit.terminal_pair.metadata_sha256,
                    permit.anchor_sha256,permit.execution_claim_sha256,permit.record_sha256))
            or any(not mh.hexvalue(v,32) for v in (permit.execution_id,permit.action_id,permit.read_id))
            or len({permit.execution_id,permit.action_id,permit.read_id,mid,permit.original.claim.approval_id})!=5
            or type(permit.expires_ns) is not int or not time.monotonic_ns()<permit.expires_ns<=time.monotonic_ns()+300_000_000_000):_deny()


def _software_read_approval(owner,binding,p,mid):
    import hashlib
    import software_delivery_fixture as recipe
    c=p.original.claim
    _software_read_shape(binding,p,c.project_id,c.conversation_id,mid)
    if (not isinstance(owner,SoftwareArtifactReadOwner) or isinstance(owner,(Owner,RunOwner,hand.Owner,host.SoftwareBootstrapOwner))
            or owner is binding.owner or owner is binding.goal.owner or owner.approved_artifacts() is not p):_deny()
    observed=owner.observe_artifacts()
    if (type(observed) is not SoftwareArtifactReadPermit or observed is p or observed!=p
            or observed.binding is not binding or observed.original is not p.original or observed.pin is not p.pin
            or owner.approved_artifacts() is not p):_deny()
    pin=p.pin
    if (pin.metadata_policy!=host.PROJECT_MISSION_SOFTWARE_DELIVERY_V1 or pin.mode!=2 or pin.metadata_stop_observed()
            or getattr(pin,'_software_mid',None)!=mid or getattr(pin,'_software_run_claim_digest',None)!=p.execution_claim_sha256
            or pin in _RUNS or pin in _SOFTWARE_PENDING or pin not in _RUN_SPENT or pin not in _SPENT
            or p.read_id==pin._handoff_source):_deny()
    store=hand._read_permit(binding,p.original,mid)
    if (store._lease.integrity is not pin or c!=hand._claim(binding,binding.approval,store)
            or recipe.source_identities()!=p.source_identities):_deny()
    recipe.reviewed_files(recipe.PINS)
    if recipe.source_identities()!=p.source_identities:_deny()
    raw=host._anchor_bytes(store._lease.db)
    if type(raw) is not bytes or hashlib.sha256(raw).hexdigest()!=p.anchor_sha256 or host._decode_anchor(raw)!=p.terminal_pair:_deny()
    return store,raw


def _historical_software_current(scope,mid=None):
    if (type(scope) is not _HistoricalSoftware or _HISTORICAL_SOFTWARE.get(scope.permit.pin) is not scope
            or mid is not None and mid!=scope.mid):_deny()
    store,raw=_software_read_approval(scope.owner,scope.permit.binding,scope.permit,scope.mid)
    if raw!=scope.anchor:_deny()
    return store


def _historical_software_root(scope,mid=None):
    store=_historical_software_current(scope,mid);p=scope.permit
    with hand._directory(store,p.original,scope.mid,create=False) as (folder,fd,_,info):
        hand._file(folder,fd,info,p.original.claim,p.association,pin=p.pin)
        _inventory(folder,(),{'mission.md','steps'})
        _inventory(folder,('steps',),{p.action_id})
        _inventory(folder,('steps',p.action_id),_SOFTWARE_CAPTURE_NAMES)
    _historical_software_current(scope,mid)
    return folder


def _historical_software_state(scope,db):
    import project_mission_software_schema as sw
    import autonomous_engine as ae
    from security_control import result_record_digest
    st=_historical_software_current(scope);p=scope.permit;c=p.original.claim
    if (type(db) is not host.HostConnection or st._conn is not db or db._fixture is not p.pin
            or db._component!='read' or not db._checked or not db.in_transaction
            or db._before!=p.terminal_pair or db._selected_run is not None or db._handoff_sql):_deny()
    # SecurityControl's joined methods may temporarily use sqlite3.Row.
    previous=db.row_factory
    db.row_factory=None
    try:
        if db.execute('PRAGMA query_only').fetchone()!=(1,):_deny()
        s=sw.state(db,p.pin)
        if (sw.phase(s)!='closed' or s[1]!=(c.row(),) or s[4]!=(p.association.row(),)
                or len(s[3])!=7 or len(s[6])!=1 or s[6][0][4]!=p.execution_claim_sha256
                or s[6][0][1]==p.read_id or len(s[7])!=1 or s[7][0][0]!=p.execution_id):_deny()
        hand._selected(st,p.binding.goal.approval.selection,c.root_identity,c.root_binding_sha256,current=True)
        m=ae.load(db,scope.mid)
        if (m['status']!='paused' or m['reason']!=sw.REASON or m['inflight'] is not None
                or m['used']!={'steps':1,'tool':1,'cloud':0,'local':0} or m['uncertain']
                or m['reviews'] or m['diagnostics'] or m['report'] is not None or len(m['evidence'])!=1):_deny()
        record=m['evidence'][0]
        if (record['id']!=p.action_id or record['execution_id']!=p.execution_id
                or record['kind']!='software_publish_v1' or result_record_digest(record)!=p.record_sha256):_deny()
        _historical_software_root(scope)
        return m,record
    finally:
        db.row_factory=previous


def _historical_software_scope(db,pin):
    scope=_HISTORICAL_SOFTWARE.get(pin)
    if type(scope) is not _HistoricalSoftware or scope.permit.pin is not pin:_deny()
    _historical_software_state(scope,db)
    return scope


def _software_verified(owner,binding,p,project_id,conversation_id,mid,name):
    scope=None
    try:
        if name is not None and (type(name) is not str or name not in SOFTWARE_ARTIFACT_NAMES):_deny()
        _software_read_shape(binding,p,project_id,conversation_id,mid)
        st,anchor=_software_read_approval(owner,binding,p,mid)
        scope=_HistoricalSoftware(owner,p,anchor)
        with _LOCK:
            if p.pin in _HISTORICAL_SOFTWARE or p.pin in _RUNS:_deny()
            _HISTORICAL_SOFTWARE[p.pin]=scope
        from security_control import SecurityControl
        import autonomous_engine as ae
        import autonomous_tools as at
        import software_delivery_fixture as recipe
        import export_guard
        with st._transaction():
            db=st._conn;m,record=_historical_software_state(scope,db)
            root=_historical_software_root(scope)
            control=SecurityControl.in_transaction(db)
            receipt=control.result_receipt(mid,p.execution_id,p.action_id,'evidence')
            snapshots=at.verified_record(m,record,'evidence',root,control=control,_run=scope)
            prefix='steps/'+p.action_id+'/'
            entries=tuple(receipt['files'])
            if (receipt['record_sha256']!=p.record_sha256 or receipt['terminal_state']!='succeeded'
                    or set(snapshots)!={prefix+n for n in _SOFTWARE_CAPTURE_NAMES}
                    or len(entries)!=6 or sum(len(raw) for raw in snapshots.values())!=15700
                    or any(type(raw) is not bytes or not 0<len(raw)<=16384 for raw in snapshots.values())):_deny()
            # This is comparison against the independently pinned literal
            # expected observations, not a second run of the validator.
            expected=recipe.verification(tuple((k,s,v) for k,_,s,v in recipe.vectors()))
            if snapshots[prefix+'verification.json']!=expected:_deny()
            for n,raw in recipe.reviewed_files(recipe.PINS):
                if snapshots[prefix+n]!=raw:_deny()
            pinned=(p.action_id,(receipt['folder_dev'],receipt['folder_ino']),entries,snapshots)
            raw=None
            if name is not None:
                raw=ae._download_records(m,prefix+name,root,control=control,_run=scope)
                if type(raw) is not bytes or raw!=snapshots[prefix+name]:_deny()
            def recheck():
                current=_historical_software_root(scope)
                _check_pinned(current,pinned)
                _historical_software_current(scope)
            recheck()
        # Success of the protected read exit is mandatory. Recheck all six
        # files and exact owner/anchor across export, then a fresh anchored
        # read of the same closed state, not a second execution or repair.
        recheck()
        if raw is not None and export_guard.checked_bytes(raw)!=raw:_deny()
        recheck()
        with st._transaction():
            m2,r2=_historical_software_state(scope,st._conn)
            if m2!=m or r2!=record:_deny()
            recheck()
        recheck()
        proof=SoftwareTerminalProof('ARTIFACTS_VERIFIED_CLI_HOLD','PAUSED_NO_FURTHER_DISPATCH',
                                    (1,1,0,0),7,1,4,6)
        return proof,raw
    except Exception:
        return None
    finally:
        if scope is not None:
            with _LOCK:
                if _HISTORICAL_SOFTWARE.get(p.pin) is scope:del _HISTORICAL_SOFTWARE[p.pin]


def software_terminal(owner,binding,permit,project_id,conversation_id,mid):
    result=_software_verified(owner,binding,permit,project_id,conversation_id,mid,None)
    return result[0] if result is not None else None


def software_download(owner,binding,permit,project_id,conversation_id,mid,name):
    if type(name) is not str or name not in SOFTWARE_ARTIFACT_NAMES:return None
    result=_software_verified(owner,binding,permit,project_id,conversation_id,mid,name)
    return result[1] if result is not None else None


# Independent historical RESEARCH read. No execution owner or run is retained
# here; the original pin's volatile claim proof must still be current.
RESEARCH_ARTIFACT_NAMES=('sources.json','report.md','verification.json','fixture-response.json')
_RESEARCH_CAPTURE_NAMES=frozenset((*RESEARCH_ARTIFACT_NAMES,'action.json','result.txt'))


@dataclass(frozen=True,slots=True)
class ResearchArtifactReadPermit:
    binding: hand._ResearchBinding=field(repr=False)
    original: hand.ReadPermit=field(repr=False)
    pin: host.FixturePin=field(repr=False)
    association: mh.Association=field(repr=False)
    terminal_pair: host.SnapshotPair=field(repr=False)
    anchor_sha256: str=field(repr=False)
    execution_claim_sha256: str=field(repr=False)
    execution_id: str=field(repr=False)
    action_id: str=field(repr=False)
    record_sha256: str=field(repr=False)
    source_identities: tuple=field(repr=False)
    steps_identity: tuple=field(repr=False)
    read_id: str=field(repr=False)
    expires_ns: int


class ResearchArtifactReadOwner(ABC):
    @abstractmethod
    def approved_artifacts(self): ...
    @abstractmethod
    def observe_artifacts(self): ...


@dataclass(eq=False)
class _HistoricalResearch:
    owner: ResearchArtifactReadOwner
    permit: ResearchArtifactReadPermit
    anchor: bytes=field(repr=False)

    @property
    def mid(self):return self.permit.original.claim.mission_id

    @property
    def action(self):return self.permit.action_id

    @property
    def eid(self):return self.permit.execution_id


@dataclass(frozen=True,slots=True)
class ResearchTerminalProof:
    status: str
    execution: str
    used: tuple
    events: int
    receipts: int
    artifacts: int
    captured_files: int
    evidence_status: str="UNVERIFIED_METADATA"
    scientific_validation: str="UNCONFIRMED"
    operational_authority: bool=False


_HISTORICAL_RESEARCH=weakref.WeakKeyDictionary()


def _research_read_shape(binding,permit,project_id,conversation_id,mid):
    # Compare exact requested pair before consulting any owner, store or root.
    if (any(type(v) is not str for v in (project_id,conversation_id,mid))
            or type(binding) is not hand._ResearchBinding or type(permit) is not ResearchArtifactReadPermit
            or permit.binding is not binding or type(binding.goal) is not hand.goal.GoalBinding
            or type(binding.goal.approval) is not hand.goal.GoalApproval or type(binding.approval) is not hand.Approval
            or type(binding.goal.approval.selection) is not hand.goal.GoalSelection
            or type(permit.original) is not hand.ReadPermit or permit.original.goal is not binding.goal
            or type(permit.original.claim) is not mh.Claim or type(permit.association) is not mh.Association
            or type(permit.original.session) is not hand.Session or type(permit.original.session.token) is not str
            or not permit.original.session.token or type(permit.original.session.closing) is not bool or permit.original.session.closing
            or type(permit.original.expires_ns) is not int or permit.original.expires_ns<=time.monotonic_ns()
            or permit.pin is not binding.goal.approval.read.pin
            or (project_id,conversation_id,mid)!=(binding.goal.approval.selection.project_id,binding.goal.approval.selection.conversation_id,binding.approval.mission_id)
            or (permit.original.claim.approval_id,permit.original.claim.saved_revision,permit.original.claim.draft_sha256,permit.original.claim.owner_generation)!=(
                binding.approval.approval_id,binding.goal.approval.selection.revision,binding.goal.approval.selection.draft_sha256,binding.goal.approval.generation)
            or any(not mh.hexvalue(v,32) for v in (project_id,conversation_id,mid))
            or (project_id,conversation_id,mid)!=(permit.original.claim.project_id,permit.original.claim.conversation_id,permit.original.claim.mission_id)
            or permit.association.mission_id!=mid or type(permit.pin) is not host.FixturePin
            or permit.pin.metadata_policy!=host.PROJECT_MISSION_RESEARCH_DELIVERY_V1
            or type(permit.association.created_seq) is not int or permit.association.created_seq!=1
            or type(permit.association.mission_file_bytes) is not int or permit.association.mission_file_bytes!=92
            or permit.association.mission_file_sha256!=permit.original.claim.draft_sha256
            or any(not mh.hexvalue(v,64) for v in (permit.association.checkpoint_sha256,permit.association.created_event_sha256,permit.association.mission_file_sha256))
            or not mh.identity(permit.association.directory_identity) or not mh.identity(permit.association.file_identity)
            or permit.association.directory_identity==permit.association.file_identity
            or type(permit.terminal_pair) is not host.SnapshotPair or type(permit.source_identities) is not tuple
            or len(permit.source_identities)!=4 or any(type(row) is not tuple or len(row)!=5 or
                any(type(v) is not int or v<0 for v in row) for row in permit.source_identities)
            or type(permit.steps_identity) is not tuple or len(permit.steps_identity)!=2
            or any(type(v) is not int or v<=0 for v in permit.steps_identity)
            or any(not mh.hexvalue(v,64) for v in (permit.terminal_pair.ledger_sha256,permit.terminal_pair.metadata_sha256,
                    permit.anchor_sha256,permit.execution_claim_sha256,permit.record_sha256))
            or any(not mh.hexvalue(v,32) for v in (permit.execution_id,permit.action_id,permit.read_id))
            or len({permit.execution_id,permit.action_id,permit.read_id,mid,permit.original.claim.approval_id})!=5
            or type(permit.expires_ns) is not int or not time.monotonic_ns()<permit.expires_ns<=time.monotonic_ns()+300_000_000_000):_deny()
    mh.claim_fields(permit.original.claim,permit.pin)


def _research_read_approval(owner,binding,p,mid):
    import hashlib
    import research_delivery_fixture as recipe
    c=p.original.claim
    _research_read_shape(binding,p,c.project_id,c.conversation_id,mid)
    if (not isinstance(owner,ResearchArtifactReadOwner) or isinstance(owner,(Owner,RunOwner,hand.Owner,host.ResearchBootstrapOwner,host.ResearchEnableOwner,host.SoftwareBootstrapOwner,host.SoftwareEnableOwner,hand.goal.GoalFixtureOwner))
            or owner is binding.owner or owner is binding.goal.owner or owner.approved_artifacts() is not p):_deny()
    observed=owner.observe_artifacts()
    if (type(observed) is not ResearchArtifactReadPermit or observed is p or observed!=p
            or observed.binding is not binding or observed.original is not p.original or observed.pin is not p.pin
            or owner.approved_artifacts() is not p):_deny()
    pin=p.pin
    if (pin.metadata_policy!=host.PROJECT_MISSION_RESEARCH_DELIVERY_V1 or pin.mode!=2 or pin.metadata_stop_observed()
            or getattr(pin,'_research_mid',None)!=mid or getattr(pin,'_research_run_claim_digest',None)!=p.execution_claim_sha256
            or pin in _RUNS or pin in _RESEARCH_PENDING or pin not in _RUN_SPENT or pin not in _SPENT
            or p.read_id==pin._handoff_source):_deny()
    store=hand._read_permit(binding,p.original,mid)
    if (store._lease.integrity is not pin or c!=hand._claim(binding,binding.approval,store)
            or recipe.source_identities()!=p.source_identities):_deny()
    recipe.reviewed_files(recipe.PINS,recipe.PROVENANCE)
    if recipe.source_identities()!=p.source_identities:_deny()
    raw=host._anchor_bytes(store._lease.db)
    if type(raw) is not bytes or hashlib.sha256(raw).hexdigest()!=p.anchor_sha256 or host._decode_anchor(raw)!=p.terminal_pair:_deny()
    return store,raw


def _historical_research_current(scope,mid=None):
    if (type(scope) is not _HistoricalResearch or _HISTORICAL_RESEARCH.get(scope.permit.pin) is not scope
            or mid is not None and mid!=scope.mid):_deny()
    store,raw=_research_read_approval(scope.owner,scope.permit.binding,scope.permit,scope.mid)
    if raw!=scope.anchor:_deny()
    return store


def _historical_research_root(scope,mid=None):
    store=_historical_research_current(scope,mid);p=scope.permit
    with hand._directory(store,p.original,scope.mid,create=False) as (folder,fd,_,info):
        hand._file(folder,fd,info,p.original.claim,p.association,pin=p.pin)
        _inventory(folder,(),{'mission.md','steps'})
        _inventory(folder,('steps',),{p.action_id})
        _inventory(folder,('steps',p.action_id),_RESEARCH_CAPTURE_NAMES)
        import safe_artifacts as safe
        if safe.result_folder_identity(folder,'steps')!=p.steps_identity:_deny()
    _historical_research_current(scope,mid)
    return folder


def _historical_research_state(scope,db):
    import project_mission_research_schema as sw
    import autonomous_engine as ae
    from security_control import result_record_digest
    st=_historical_research_current(scope);p=scope.permit;c=p.original.claim
    if (type(db) is not host.HostConnection or st._conn is not db or db._fixture is not p.pin
            or db._component!='read' or not db._checked or not db.in_transaction
            or db._before!=p.terminal_pair or db._selected_run is not None or db._handoff_sql):_deny()
    # SecurityControl's joined methods may temporarily use sqlite3.Row.
    previous=db.row_factory
    db.row_factory=None
    try:
        if db.execute('PRAGMA query_only').fetchone()!=(1,):_deny()
        s=sw.state(db,p.pin)
        if (sw.phase(s)!='closed' or s[1]!=(c.row(),) or s[4]!=(p.association.row(),)
                or len(s[3])!=7 or len(s[6])!=1 or s[6][0][4]!=p.execution_claim_sha256
                or s[6][0][1]==p.read_id or len(s[7])!=1 or s[7][0][0]!=p.execution_id):_deny()
        hand._selected(st,p.binding.goal.approval.selection,c.root_identity,c.root_binding_sha256,current=True)
        m=ae.load(db,scope.mid)
        if (m['status']!='paused' or m['reason']!=sw.REASON or m['inflight'] is not None
                or m['used']!={'steps':1,'tool':1,'cloud':0,'local':0} or m['uncertain']
                or m['reviews'] or m['diagnostics'] or m['report'] is not None or len(m['evidence'])!=1):_deny()
        record=m['evidence'][0]
        if (record['id']!=p.action_id or record['execution_id']!=p.execution_id
                or record['kind']!='research_publish_v1' or result_record_digest(record)!=p.record_sha256):_deny()
        _historical_research_root(scope)
        return m,record
    finally:
        db.row_factory=previous


def _historical_research_scope(db,pin):
    scope=_HISTORICAL_RESEARCH.get(pin)
    if type(scope) is not _HistoricalResearch or scope.permit.pin is not pin:_deny()
    _historical_research_state(scope,db)
    return scope


def _research_verified(owner,binding,p,project_id,conversation_id,mid,name):
    scope=None
    try:
        if name is not None and (type(name) is not str or name not in RESEARCH_ARTIFACT_NAMES):_deny()
        _research_read_shape(binding,p,project_id,conversation_id,mid)
        st,anchor=_research_read_approval(owner,binding,p,mid)
        scope=_HistoricalResearch(owner,p,anchor)
        with _LOCK:
            if p.pin in _HISTORICAL_RESEARCH or p.pin in _RUNS:_deny()
            _HISTORICAL_RESEARCH[p.pin]=scope
        from security_control import SecurityControl
        import autonomous_engine as ae
        import autonomous_tools as at
        import research_delivery_fixture as recipe
        import export_guard
        with st._transaction():
            db=st._conn;m,record=_historical_research_state(scope,db)
            root=_historical_research_root(scope)
            control=SecurityControl.in_transaction(db)
            receipt=control.result_receipt(mid,p.execution_id,p.action_id,'evidence')
            snapshots=at.verified_record(m,record,'evidence',root,control=control,_run=scope)
            prefix='steps/'+p.action_id+'/'
            entries=tuple(receipt['files'])
            if (receipt['record_sha256']!=p.record_sha256 or receipt['terminal_state']!='succeeded'
                    or set(snapshots)!={prefix+n for n in _RESEARCH_CAPTURE_NAMES}
                    or len(entries)!=6 or sum(len(raw) for raw in snapshots.values())!=4372
                    or any(type(raw) is not bytes or not 0<len(raw)<=16384 for raw in snapshots.values())):_deny()
            # Compare actual snapshots against the fixed independent oracle,
            # never call the metadata parser or produce replacement evidence.
            for n in _RESEARCH_CAPTURE_NAMES:
                recipe.exact(snapshots[prefix+n],recipe.FILES[n])
            if snapshots[prefix+'fixture-response.json']!=recipe.reviewed_files(recipe.PINS,recipe.PROVENANCE):_deny()
            records=[dict(zip(recipe.FIELDS,r[:5],strict=True)) for r in recipe.PROVENANCE]
            source={'evidence_status':'UNVERIFIED_METADATA','records':records,'response_kind':recipe.KIND,
                    'response_sha256':recipe.FILES['fixture-response.json'][1],'schema_version':'research_bibliography_fixture_v1'}
            verification={'evidence_status':'UNVERIFIED_METADATA',
                'files':{n:{'bytes':recipe.FILES[n][0],'sha256':recipe.FILES[n][1]}
                         for n in ('fixture-response.json','sources.json','report.md')},
                'full_text_accessed':False,'live_crossref':False,'operational_authority':False,
                'publisher_identity_observation':recipe.OBSERVATION,'publisher_identity_status':'PREVIOUSLY_REVIEWED_SUPPLIED_RECORD',
                'publisher_records':[dict(r,publisher_url=v[5]) for r,v in zip(records,recipe.PROVENANCE,strict=True)],
                'records_count':2,'schema':'research_bibliography_verification_v1',
                'scientific_validation':'UNCONFIRMED','scope':'SYNTHETIC_OFFLINE_FIXTURE','source_response_kind':recipe.KIND}
            if (recipe.canonical(recipe._json(snapshots[prefix+'sources.json']))!=recipe.canonical(source)
                    or recipe.canonical(recipe._json(snapshots[prefix+'verification.json']))!=recipe.canonical(verification)):_deny()
            if at.evidence_rows(m,[p.action_id],root,control=control,_run=scope)!=[(record,snapshots)]:_deny()
            pinned=(p.action_id,(receipt['folder_dev'],receipt['folder_ino']),entries,snapshots)
            raw=None
            if name is not None:
                raw=ae._download_records(m,prefix+name,root,control=control,_run=scope)
                if type(raw) is not bytes or raw!=snapshots[prefix+name]:_deny()
            def recheck():
                current=_historical_research_root(scope)
                _check_pinned(current,pinned)
                _historical_research_current(scope)
            recheck()
        # Success of the protected read exit is mandatory. Recheck all six
        # files and exact owner/anchor across export, then a fresh anchored
        # read of the same closed state, not a second execution or repair.
        recheck()
        if raw is not None:
            if export_guard.checked_bytes(raw)!=raw:_deny()
            if not export_guard.permitted(raw,extra=(p.read_id,p.original.claim.approval_id,p.original.session.token)):_deny()
        recheck()
        with st._transaction():
            m2,r2=_historical_research_state(scope,st._conn)
            if m2!=m or r2!=record:_deny()
            recheck()
        recheck()
        proof=ResearchTerminalProof('BIBLIOGRAPHIC_ARTIFACTS_VERIFIED','PAUSED_NO_FURTHER_DISPATCH',
                                    (1,1,0,0),7,1,4,6)
        return proof,raw
    except Exception:
        return None
    finally:
        if scope is not None:
            with _LOCK:
                if _HISTORICAL_RESEARCH.get(p.pin) is scope:del _HISTORICAL_RESEARCH[p.pin]


def research_terminal(owner,binding,permit,project_id,conversation_id,mid):
    result=_research_verified(owner,binding,permit,project_id,conversation_id,mid,None)
    return result[0] if result is not None else None


def research_download(owner,binding,permit,project_id,conversation_id,mid,name):
    if type(name) is not str or name not in RESEARCH_ARTIFACT_NAMES:return None
    result=_research_verified(owner,binding,permit,project_id,conversation_id,mid,name)
    return result[1] if result is not None else None


PUMP_ARTIFACT_NAMES=('curve.csv','curve.svg','report.md','verification.json')
_PUMP_CAPTURE_NAMES=frozenset((*PUMP_ARTIFACT_NAMES,'action.json','result.txt'))


@dataclass(frozen=True,slots=True)
class PumpArtifactReadPermit:
    binding: hand._PumpBinding=field(repr=False)
    original: hand.ReadPermit=field(repr=False)
    pin: host.FixturePin=field(repr=False)
    association: mh.Association=field(repr=False)
    terminal_pair: host.SnapshotPair=field(repr=False)
    anchor_sha256: str=field(repr=False)
    execution_claim_sha256: str=field(repr=False)
    execution_id: str=field(repr=False)
    action_id: str=field(repr=False)
    record_sha256: str=field(repr=False)
    source_identities: tuple=field(repr=False)
    steps_identity: tuple=field(repr=False)
    witness: object=field(repr=False)
    execution_binding: PumpPublicationClaimBinding=field(repr=False)
    read_id: str=field(repr=False)
    expires_ns: int


class PumpArtifactReadOwner(ABC):
    @abstractmethod
    def approved_artifacts(self): ...
    @abstractmethod
    def observe_artifacts(self): ...


@dataclass(eq=False)
class _HistoricalPump:
    owner: PumpArtifactReadOwner
    permit: PumpArtifactReadPermit
    anchor: bytes=field(repr=False)
    history: object=field(default=None,repr=False)

    @property
    def mid(self):return self.permit.original.claim.mission_id

    @property
    def action(self):return self.permit.action_id

    @property
    def eid(self):return self.permit.execution_id


@dataclass(frozen=True,slots=True)
class PumpTerminalProof:
    status: str
    execution: str
    used: tuple
    events: int
    receipts: int
    artifacts: int
    captured_files: int
    head_m: float
    hydraulic_w: float
    shaft_w: float
    evidence_status: str="MODEL_ASSUMPTIONS_NOT_MEASURED"
    measured: bool=False
    operational_authority: bool=False


_HISTORICAL_PUMP=weakref.WeakKeyDictionary()


def _pump_read_shape(binding,permit,project_id,conversation_id,mid):
    if type(binding) is hand._PumpBinding and hand.pump_input_isolated(binding.goal.approval.server):_deny()
    return _pump_read_shape_fields(binding,permit,project_id,conversation_id,mid)

def _pump_read_shape_fields(binding,permit,project_id,conversation_id,mid):
    from project_mission_pump_schema import PumpResultWitness, canonical_goal, TOOL_SHA
    # Compare exact requested pair before consulting any owner, store or root.
    if (any(type(v) is not str for v in (project_id,conversation_id,mid))
            or type(binding) is not hand._PumpBinding or type(permit) is not PumpArtifactReadPermit
            or permit.binding is not binding or type(binding.goal) is not hand.goal.GoalBinding
            or type(binding.goal.approval) is not hand.goal.GoalApproval or type(binding.approval) is not hand.PumpApproval
            or type(binding.goal.approval.selection) is not hand.goal.GoalSelection
            or type(permit.original) is not hand.ReadPermit or permit.original.goal is not binding.goal
            or type(permit.original.claim) is not mh.Claim or type(permit.association) is not mh.Association
            or type(permit.original.session) is not hand.Session or type(permit.original.session.token) is not str
            or not permit.original.session.token or type(permit.original.session.closing) is not bool or permit.original.session.closing
            or type(permit.original.expires_ns) is not int or permit.original.expires_ns<=time.monotonic_ns()
            or permit.pin is not binding.goal.approval.read.pin
            or (project_id,conversation_id,mid)!=(binding.goal.approval.selection.project_id,binding.goal.approval.selection.conversation_id,binding.approval.mission_id)
            or (permit.original.claim.approval_id,permit.original.claim.saved_revision,permit.original.claim.draft_sha256,permit.original.claim.owner_generation)!=(
                binding.approval.approval_id,binding.goal.approval.selection.revision,binding.goal.approval.selection.draft_sha256,binding.goal.approval.generation)
            or any(not mh.hexvalue(v,32) for v in (project_id,conversation_id,mid))
            or (project_id,conversation_id,mid)!=(permit.original.claim.project_id,permit.original.claim.conversation_id,permit.original.claim.mission_id)
            or permit.association.mission_id!=mid or type(permit.pin) is not host.FixturePin
            or permit.pin.metadata_policy!=host.PROJECT_MISSION_PUMP_DEMAND_V1
            or type(permit.association.created_seq) is not int or permit.association.created_seq!=1
            or type(permit.association.mission_file_bytes) is not int or permit.association.mission_file_bytes!=len(canonical_goal(binding.approval.parameters).encode("ascii"))
            or permit.association.mission_file_sha256!=permit.original.claim.draft_sha256
            or any(not mh.hexvalue(v,64) for v in (permit.association.checkpoint_sha256,permit.association.created_event_sha256,permit.association.mission_file_sha256))
            or not mh.identity(permit.association.directory_identity) or not mh.identity(permit.association.file_identity)
            or permit.association.directory_identity==permit.association.file_identity
            or type(permit.terminal_pair) is not host.SnapshotPair or type(permit.source_identities) is not tuple
            or len(permit.source_identities)!=2 or any(type(row) is not tuple or len(row)!=5 or
                any(type(v) is not int or v<0 for v in row) for row in permit.source_identities)
            or type(permit.steps_identity) is not tuple or len(permit.steps_identity)!=2
            or any(type(v) is not int or v<=0 for v in permit.steps_identity)
            or any(not mh.hexvalue(v,64) for v in (permit.terminal_pair.ledger_sha256,permit.terminal_pair.metadata_sha256,
                    permit.anchor_sha256,permit.execution_claim_sha256,permit.record_sha256))
            or any(not mh.hexvalue(v,32) for v in (permit.execution_id,permit.action_id,permit.read_id))
            or len({permit.execution_id,permit.action_id,permit.read_id,mid,permit.original.claim.approval_id})!=5
            or type(permit.witness) is not PumpResultWitness
            or permit.witness is not getattr(permit.pin,'_pump_result_witness',None)
            or (permit.witness.eid,permit.witness.aid,permit.witness.record_sha256,permit.witness.steps,
                permit.witness.goal_sha256,permit.witness.tool_sha256)!=(permit.execution_id,permit.action_id,
                permit.record_sha256,permit.steps_identity,permit.original.claim.draft_sha256,TOOL_SHA)
            or type(permit.execution_binding) is not PumpPublicationClaimBinding
            or permit.execution_binding is not getattr(permit.pin,'_pump_execution_binding',None)
            or type(permit.execution_binding.approval) is not PumpPublicationClaimApproval
            or permit.execution_binding.approval.binding is not binding
            or permit.execution_binding.approval.claim!=permit.original.claim
            or permit.execution_binding.approval.association!=permit.association
            or permit.original.session!=permit.execution_binding.approval.session
            or permit.original.session!=binding.approval.session
            or getattr(binding.goal.approval.server,'_project_mission_execution_fixture',None) is not permit.execution_binding
            or any(hasattr(binding.goal.approval.server,k) for k in ('_adaptive_budget_preview_fixture',
                '_project_mission_research_http_fixture','_project_mission_research_http_read_permit',
                '_project_mission_software_http_fixture','_project_mission_software_http_read_permit',
                '_project_mission_execution_http_fixture','_project_mission_execution_http_read_permit',
                '_project_mission_handoff_read_permit','_project_create_conversation_fixture',
                '_project_append_note_fixture','_project_register_fixture','_project_context_preview_fixture',
                '_project_goal_preflight_fixture'))
            or type(permit.expires_ns) is not int or not time.monotonic_ns()<permit.expires_ns<=time.monotonic_ns()+300_000_000_000):_deny()
    mh.claim_fields(permit.original.claim,permit.pin)


def _pump_read_approval(owner,binding,p,mid):
    import hashlib
    import pump_delivery_fixture as recipe
    c=p.original.claim
    _pump_read_shape(binding,p,c.project_id,c.conversation_id,mid)
    server=binding.goal.approval.server
    if any(hasattr(server,k) for k in ('_project_mission_pump_http_fixture','_project_mission_pump_http_read_permit')):
        from project_mission_pump_http import registered
        if not registered(server,owner,p):_deny()
    if (not isinstance(owner,PumpArtifactReadOwner) or isinstance(owner,(Owner,RunOwner,hand.Owner,host.PumpBootstrapOwner,host.PumpEnableOwner,host.ResearchBootstrapOwner,host.ResearchEnableOwner,host.SoftwareBootstrapOwner,host.SoftwareEnableOwner,hand.goal.GoalFixtureOwner))
            or owner is binding.owner or owner is binding.goal.owner or owner is p.execution_binding.owner or owner.approved_artifacts() is not p):_deny()
    observed=owner.observe_artifacts()
    if (type(observed) is not PumpArtifactReadPermit or observed is p or observed!=p
            or observed.binding is not binding or observed.original is not p.original or observed.pin is not p.pin
            or observed.witness is not p.witness or observed.execution_binding is not p.execution_binding
            or owner.approved_artifacts() is not p):_deny()
    pin=p.pin
    if (pin.metadata_policy!=host.PROJECT_MISSION_PUMP_DEMAND_V1 or pin.mode!=2 or pin.metadata_stop_observed()
            or getattr(pin,'_pump_mid',None)!=mid or getattr(pin,'_pump_run_claim_digest',None)!=p.execution_claim_sha256
            or pin in _RUNS or pin in _PUMP_PENDING or pin not in _RUN_SPENT or pin not in _SPENT
            or p.read_id in (pin._handoff_source,p.execution_binding.approval.consent_id)
            or _digest(p.execution_binding.approval)!=p.execution_claim_sha256):_deny()
    store=hand._read_permit(binding,p.original,mid)
    if (store._lease.integrity is not pin or c!=hand._claim(binding,binding.approval,store)
            or recipe.source_identities()!=p.source_identities):_deny()
    recipe.reviewed_files(recipe.PINS)
    if recipe.source_identities()!=p.source_identities:_deny()
    raw=host._anchor_bytes(store._lease.db)
    if type(raw) is not bytes or hashlib.sha256(raw).hexdigest()!=p.anchor_sha256 or host._decode_anchor(raw)!=p.terminal_pair:_deny()
    return store,raw


def _historical_pump_current(scope,mid=None):
    if (type(scope) is not _HistoricalPump or _HISTORICAL_PUMP.get(scope.permit.pin) is not scope
            or mid is not None and mid!=scope.mid):_deny()
    if scope.history is not None:
        from project_pump_ready_history import current
        store,raw=current(scope.history)
    else:store,raw=_pump_read_approval(scope.owner,scope.permit.binding,scope.permit,scope.mid)
    if raw!=scope.anchor:_deny()
    return store


def _historical_pump_root(scope,mid=None):
    store=_historical_pump_current(scope,mid);p=scope.permit
    from project_pump_ready_run import callback_guard
    with callback_guard(p.pin),hand._directory(store,p.original,scope.mid,create=False) as (folder,fd,_,info):
        hand._file(folder,fd,info,p.original.claim,p.association,pin=p.pin)
        _inventory(folder,(),{'mission.md','steps'})
        _inventory(folder,('steps',),{p.action_id})
        _inventory(folder,('steps',p.action_id),_PUMP_CAPTURE_NAMES)
        import safe_artifacts as safe
        if (safe.result_folder_identity(folder,'steps')!=p.steps_identity
                or safe.result_folder_identity(folder,'steps/'+p.action_id)!=p.witness.folder):_deny()
    _historical_pump_current(scope,mid)
    return folder


def _historical_pump_state(scope,db):
    import project_mission_pump_schema as sw
    import autonomous_engine as ae
    from security_control import result_record_digest
    st=_historical_pump_current(scope);p=scope.permit;c=p.original.claim
    if (type(db) is not host.HostConnection or st._conn is not db or db._fixture is not p.pin
            or db._component!='read' or not db._checked or not db.in_transaction
            or db._before!=p.terminal_pair or db._selected_run is not None or db._handoff_sql):_deny()
    # SecurityControl's joined methods may temporarily use sqlite3.Row.
    previous=db.row_factory
    db.row_factory=None
    try:
        if db.execute('PRAGMA query_only').fetchone()!=(1,):_deny()
        s=sw.state(db,p.pin)
        if (sw.phase(s)!='closed' or s[1]!=(c.row(),) or s[4]!=(p.association.row(),)
                or len(s[3])!=7 or len(s[6])!=1 or s[6][0][4]!=p.execution_claim_sha256
                or s[6][0][1]==p.read_id or len(s[7])!=1 or s[7][0][0]!=p.execution_id):_deny()
        from project_pump_ready_run import callback_guard
        with callback_guard(p.pin):hand._selected(st,p.binding.goal.approval.selection,c.root_identity,c.root_binding_sha256,current=True)
        m=ae.load(db,scope.mid)
        if (m['status']!='paused' or m['reason']!=sw.REASON or m['inflight'] is not None
                or m['used']!={'steps':1,'tool':1,'cloud':0,'local':0} or m['uncertain']
                or m['reviews'] or m['diagnostics'] or m['report'] is not None or len(m['evidence'])!=1):_deny()
        record=m['evidence'][0]
        if (record['id']!=p.action_id or record['execution_id']!=p.execution_id
                or record['kind']!='pump_publish_v1' or result_record_digest(record)!=p.record_sha256):_deny()
        _historical_pump_root(scope)
        return m,record
    finally:
        db.row_factory=previous


def _historical_pump_scope(db,pin):
    scope=_HISTORICAL_PUMP.get(pin)
    if type(scope) is not _HistoricalPump or scope.permit.pin is not pin:_deny()
    _historical_pump_state(scope,db)
    return scope


def _pump_verified(owner,binding,p,project_id,conversation_id,mid,name,*,_history=None):
    scope=None
    try:
        if name is not None and (type(name) is not str or name not in PUMP_ARTIFACT_NAMES):_deny()
        if _history is None:
            _pump_read_shape(binding,p,project_id,conversation_id,mid)
            st,anchor=_pump_read_approval(owner,binding,p,mid)
        else:
            from project_pump_ready_history import current,reader
            if _history.owner is not owner or _history.permit.original is not p:_deny()
            _pump_read_shape_fields(binding,p,project_id,conversation_id,mid)
            st,anchor=current(_history)
        scope=_HistoricalPump(owner,p,anchor,_history)
        with _LOCK:
            if p.pin in _HISTORICAL_PUMP or p.pin in _RUNS:_deny()
            _HISTORICAL_PUMP[p.pin]=scope
        from security_control import SecurityControl
        import autonomous_engine as ae
        import autonomous_tools as at
        import pump_delivery_fixture as recipe
        import export_guard
        with (reader(_history) if _history is not None else st._transaction()):
            db=st._conn;m,record=_historical_pump_state(scope,db)
            root=_historical_pump_root(scope)
            control=SecurityControl.in_transaction(db)
            receipt=control.result_receipt(mid,p.execution_id,p.action_id,'evidence')
            snapshots=at.verified_record(m,record,'evidence',root,control=control,_run=scope)
            prefix='steps/'+p.action_id+'/'
            entries=tuple(receipt['files'])
            if (receipt['record_sha256']!=p.record_sha256 or receipt['terminal_state']!='succeeded'
                    or set(snapshots)!={prefix+n for n in _PUMP_CAPTURE_NAMES}
                    or len(entries)!=6 or sum(len(raw) for raw in snapshots.values())>65536
                    or tuple(tuple(x[k] for k in ("path","size","sha256","role","dev","ino")) for x in entries)!=p.witness.entries
                    or (receipt["folder_dev"],receipt["folder_ino"])!=p.witness.folder
                    or any(type(raw) is not bytes or not 0<len(raw)<=16384 for raw in snapshots.values())):_deny()
            # Read-only independent verification of the actual sealed bundle,
            # never import/call the producer or regenerate any output.
            params=p.binding.approval.parameters
            recipe.verify_bundle(params,{n:snapshots[prefix+n] for n in recipe.NAMES})
            import json
            last=json.loads(snapshots[prefix+'verification.json'])['last']
            if recipe.identity(snapshots[prefix+'verification.json'])[1]!=p.witness.verification_sha256:_deny()
            if at.evidence_rows(m,[p.action_id],root,control=control,_run=scope)!=[(record,snapshots)]:_deny()
            pinned=(p.action_id,(receipt['folder_dev'],receipt['folder_ino']),entries,snapshots)
            raw=None
            if name is not None:
                raw=ae._download_records(m,prefix+name,root,control=control,_run=scope)
                if type(raw) is not bytes or raw!=snapshots[prefix+name]:_deny()
            def recheck():
                current=_historical_pump_root(scope)
                _check_pinned(current,pinned)
                _historical_pump_current(scope)
            recheck()
        # Success of the protected read exit is mandatory. Recheck all six
        # files and exact owner/anchor across export, then a fresh anchored
        # read of the same closed state, not a second execution or repair.
        recheck()
        proof=PumpTerminalProof('PUMP_ARTIFACTS_VERIFIED','PAUSED_NO_FURTHER_DISPATCH',
                                (1,1,0,0),7,1,4,6,last["head_m"],last["hydraulic_w"],last["shaft_w"])
        # Proof and attachment both cross the existing export boundary. SVG is
        # only a private sealed snapshot, never a generic downloadable format.
        candidate=raw if raw is not None else mh.canonical(asdict(proof)).encode("ascii")
        candidate.decode("utf-8","strict")
        from project_pump_ready_run import callback_guard
        with callback_guard(p.pin):
            if export_guard.checked_bytes(candidate)!=candidate:_deny()
            if not export_guard.permitted(candidate,extra=(p.read_id,p.original.claim.approval_id,
                    p.original.session.token,p.execution_binding.approval.consent_id)):_deny()
        recheck()
        with (reader(_history) if _history is not None else st._transaction()):
            m2,r2=_historical_pump_state(scope,st._conn)
            if m2!=m or r2!=record:_deny()
            recheck()
        recheck()
        return proof,raw
    except Exception:
        return None
    finally:
        if scope is not None:
            with _LOCK:
                if _HISTORICAL_PUMP.get(p.pin) is scope:del _HISTORICAL_PUMP[p.pin]


def pump_terminal(owner,binding,permit,project_id,conversation_id,mid):
    result=_pump_verified(owner,binding,permit,project_id,conversation_id,mid,None)
    return result[0] if result is not None else None


def pump_download(owner,binding,permit,project_id,conversation_id,mid,name):
    if type(name) is not str or name not in PUMP_ARTIFACT_NAMES:return None
    result=_pump_verified(owner,binding,permit,project_id,conversation_id,mid,name)
    return result[1] if result is not None else None
