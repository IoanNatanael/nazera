"""Explicit, detached synthetic lesson preview. No admission or effect port."""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from decimal import Decimal
import hashlib
import json
import os
from pathlib import Path
import sys
import threading

_POLICY_SHA='18f7d9c70ff3fdf22f4f380f838f3e148669dcd22baaaf4ce9801e0793995697'
_POLICY=('exact_rational_reference','1.1.0',_POLICY_SHA,'0.13.0-core.2')
_SOURCE_PINS=(
    ('__init__','dfe679ef5df241bf3e70ef0b060ebc02fbc832f4b87569aa19c3e15aa2276421'),
    ('contract','b1d138dd0b4f7708c41f58530161827452f89643fbc21f5b36fa7625750417bc'),
    ('store','f3a54bd7770b3db6057bc0846a9b349156afc590be6c86f333324ea7e8dd3c98'),
    ('engine','394374307e0b2173b03fc1753a295ab5e115cfded743d3f1eee64b820c9200f1'),
    ('budget','cedef4bd0fd2b399e7b4651d5348a5c2d2eb6f6589235856f76287530f6811d6'),
    ('policy',_POLICY_SHA),
    ('authorized','ca1e216e91bd885d29316ee8191d96a7708bddf88c92819c336dea33e7a1decc'),
    ('semantic','94b6542819877bd18c3de169e240385ba49ad6284b74a614e02a1f7d6fd96a31'),
    ('exact_use','ca44588866b91e9428416146f155577170fb4a3740390dd6967339db7b43c735'),
    ('release_reader','e07caca6f61423aade35982bddf5b1b1e408b3270b4cc8f541d742de8f7a58da'),
    ('offline','9b5a022860ec084e9ba177ea9abd5ff72d6193f2f8e03d494c70da4c74a0bde4'),
)
_CLAIM_SHA='ceade1eb0feed621a9ea3eb0340f44ea372c9da3ddaea7e7c672f51ca243c9eb'
_CANDIDATE_SHA='2f8be1641890fd4d457a61fe09d1b27007548a477a36b6aafda30030e2eb61b6'
HOLD=b'{"admission":"NOT_AUTHORIZED","learning_mode":"OFF","operational_authority":false,"promotion":"NOT_AUTHORIZED","status":"HOLD","use":"NOT_AUTHORIZED"}'
_LOCK=threading.Lock()
_SPENT={}
_IDS=set()
_ACTIVE={}

def _need(value):
    if not value:raise ValueError('preview HOLD')

def _sha(raw):return hashlib.sha256(raw).hexdigest()

def _pairs(items):
    result={}
    for k,v in items:
        _need(k not in result);result[k]=v
    return result

def _constant(_):raise ValueError('nonfinite')

def _parse(raw,limit):
    _need(type(raw) is bytes and 0<len(raw)<=limit)
    value=json.loads(raw.decode('utf-8','strict'),object_pairs_hook=_pairs,
                     parse_float=Decimal,parse_constant=_constant)
    def depth(obj,n=0):
        _need(n<=8)
        if type(obj) is dict:
            for v in obj.values():depth(v,n+1)
        elif type(obj) is list:
            for v in obj:depth(v,n+1)
    depth(value)
    return value

def _claim(raw):
    c=_parse(raw,2048)
    _need(type(c) is dict and set(c)=={'a','b','denominator','kind','numerator','op'}
          and all(type(c[k]) is int for k in ('a','b','denominator','numerator'))
          and (c['a'],c['b'],c['denominator'],c['numerator'])==(2,2,1,4)
          and c['kind']=='exact_arithmetic' and c['op']=='add'
          and len(raw)==80 and _sha(raw)==_CLAIM_SHA)
    return c

def _artifacts(action,result):
    a=_parse(action,4096);r=_parse(result,4096)
    _need(type(a) is dict and type(r) is dict
          and (len(action),_sha(action))==(192,'114ed75dab37e83e738a6c1896ad0aaea26ed17ac784bce4693a7aa6f801c2d0')
          and (len(result),_sha(result))==(154,'de46ac735ef58b7416d6722ea450091179ce6f6a48e8fd9f653003a39a38e430')
          and a=={'args':{'expression':'2+2'},'evidence':[],
                  'fingerprint':'bc082a05777c7fb240c3283c35a22ab7ecb4fd0cd8b40f67fc3cbc16691f14f0',
                  'kind':'calculate','omitted_args':['unit'],'route':None}
          and set(r)=={'expression','value','unit_label','limitation'}
          and r['expression']=='2+2' and type(r['value']) is Decimal
          and r['value'].as_tuple()==Decimal('4.0').as_tuple()
          and r['unit_label']=='1'
          and r['limitation']=='Numeric inputs and unit label supplied by agent; dimensional validity not checked.')
    return r['value'].as_integer_ratio()

@dataclass(frozen=True,slots=True)
class PreviewApproval:
    history_owner: object=field(repr=False)
    history: object=field(repr=False)
    project: str=field(repr=False)
    conversation: str=field(repr=False)
    mission: str=field(repr=False)
    revision: int
    claim_sha256: str
    policy_sha256: str
    candidate_sha256: str
    preview_id: str=field(repr=False)
    expires_ns: int
    pid: int

class PreviewOwner(ABC):
    @abstractmethod
    def approved_preview(self):...
    @abstractmethod
    def observe_preview(self):...

@dataclass(frozen=True,slots=True)
class _Attempt:
    owner: PreviewOwner=field(repr=False)
    approval: PreviewApproval=field(repr=False)
    slot: object=field(repr=False)
    claim: bytes=field(repr=False)
    thread: int
    hooks: tuple=field(repr=False)

def _shape(a,h):
    _need(type(a) is PreviewApproval and type(a.history) is h.LocalHistoryPermit
          and type(a.history.terminal) is h.LocalTerminalPublication
          and type(a.history.original) is h.hand.ReadPermit
          and type(a.history.original.claim) is h.mh.Claim)
    c=a.history.original.claim
    ph=a.history
    _need(type(ph.purpose) is str and ph.purpose==h.PURPOSE
          and type(ph.read_id) is str and h.mh.hexvalue(ph.read_id,32) and ph.read_id!='0'*32
          and type(ph.pid) is int and ph.pid==os.getpid() and h._expiry(ph.expires_ns))
    _need(all(type(x) is str and h.mh.hexvalue(x,32) for x in
              (a.project,a.conversation,a.mission,a.preview_id))
          and type(a.revision) is int and (a.project,a.conversation,a.mission,a.revision)==
              (c.project_id,c.conversation_id,c.mission_id,c.saved_revision)
          and all(type(x) is str for x in (a.claim_sha256,a.policy_sha256,a.candidate_sha256))
          and (a.claim_sha256,a.policy_sha256,a.candidate_sha256)==(_CLAIM_SHA,_POLICY_SHA,_CANDIDATE_SHA)
          and a.preview_id!='0'*32 and type(a.pid) is int and a.pid==os.getpid()
          and h._expiry(a.expires_ns) and a.expires_ns<=a.history.expires_ns)

def _offline():
    # The detached host's already loaded volatile status, if present, must
    # remain OFF. Do not initialize a host merely to read this indicator.
    host=sys.modules.get('learning_host')
    if host is not None:
        s=host._STATUS
        _need(type(s) is dict and s.get('mode')=='OFF' and s.get('running') is False
              and s.get('shadow')=='BLOCKED' and s.get('active')=='UNAVAILABLE')

def _valid(attempt):
    import project_selected_local_history as h
    _need(type(attempt) is _Attempt)
    a=attempt.approval;s=attempt.slot
    _shape(a,h)
    _need(_SPENT.get(s.pin) is attempt and _ACTIVE.get(s.pin) is attempt
          and attempt.thread==threading.get_ident() and attempt.hooks is _HOOKS
          and h._SLOTS.get(s.pin) is s and s.terminal is a.history.terminal
          and a.history.original is s.approval.run.binding.approval.permit
          and not s.bad and s.phase=='PUBLISHED')
    _offline()
    return h

def _observe(attempt):
    h=_valid(attempt);a=attempt.approval;owner=attempt.owner
    _need(owner.approved_preview() is a)
    seen=owner.observe_preview()
    _shape(seen,h)
    _need(seen is not a and seen==a and seen.history is a.history
          and seen.history_owner is a.history_owner
          and owner.approved_preview() is a)
    _valid(attempt)

def _source_pins(*,loaded=False):
    path=Path(__file__).resolve().parents[2]/'learning_core'
    _need(not path.is_symlink() and path.is_dir())
    for name,digest in _SOURCE_PINS:
        source=path/(name+'.py')
        _need(not source.is_symlink() and _sha(source.read_bytes())==digest)
        if loaded:
            mod=sys.modules.get('learning_core' if name=='__init__' else 'learning_core.'+name)
            _need(mod is not None and Path(mod.__file__).resolve()==source)
    return path

def _policy_pin(policy,contract):
    path=_source_pins(loaded=True)
    _need(Path(policy.__file__).resolve()==path/'policy.py'
          and Path(contract.__file__).resolve()==path/'contract.py'
          and _sha((path/'policy.py').read_bytes())==_POLICY_SHA
          and _sha((path/'contract.py').read_bytes())=='b1d138dd0b4f7708c41f58530161827452f89643fbc21f5b36fa7625750417bc'
          and policy.POLICY==_POLICY and policy.canonical is contract.canonical)
    for fn,mod in ((policy.reference_spec,policy),(policy.evaluate_arithmetic,policy),
                   (policy.arithmetic_supported,policy),(contract.canonical,contract)):
        _need(getattr(fn,'__globals__',None) is mod.__dict__
              and getattr(getattr(fn,'__code__',None),'co_filename',None)==mod.__file__)

def _project(attempt,evidence):
    # Only the existing H operation may supply a currently registered,
    # actual checked source projection. No caller-provided facts or bytes.
    h=_valid(attempt);a=attempt.approval
    op=h._ACTIVE.get(attempt.slot.pin)
    _need(type(op) is h._HistoricalLocal and op.lesson is attempt
          and op.projection is evidence and type(evidence) is h._LessonEvidence
          and op.observing and op.db is None and op.permit is a.history
          and op.owner is a.history_owner)
    claim=_claim(attempt.claim)
    numerator,denominator=_artifacts(evidence.action,evidence.result)
    _need((numerator,denominator)==(claim['numerator'],claim['denominator'])
          and (claim['a']+claim['b'])*denominator==numerator)
    # Sole detached lazy pure-Core import. Its package loads definitions,
    # not a LearningStore/Engine/reader or authority operation.
    _source_pins()
    from learning_core import policy, contract
    _policy_pin(policy,contract)
    spec=policy.reference_spec(claim)
    _need(type(spec) is tuple and len(spec)==5
          and spec[:3]==('mathematics',{'arithmetic':'exact_rational'},('kind','op','a','b'))
          and spec[3] is policy.evaluate_arithmetic and spec[4] is policy.arithmetic_supported
          and spec[4](claim) is True and spec[3](claim) is True
          and contract.canonical(claim).encode('utf-8')==attempt.claim)
    result={'admission':'NOT_AUTHORIZED','applicability':{
        'assumptions':spec[1],'coverage':'exact_proposition','exclusions':[],
        'fixed':{},'limits':['ground_proposition_only'],'unknown':[],
        'validated_points':[],'varied':[]},'claim':claim,'domain':spec[0],
        'learning_mode':'OFF','memory_type':'semantic','operational_authority':False,
        'policy_identity':list(policy.POLICY),'promotion':'NOT_AUTHORIZED',
        'provenance':'SELECTED_SYNTHETIC_SOURCE_VERIFIED','reference':'TRUE_EXACT_REFERENCE',
        'source_kind':'LOCAL_TURN_RECIPE_V1','status':'SYNTHETIC_SELECTED_LESSON_CANDIDATE_PREVIEW',
        'use':'NOT_AUTHORIZED'}
    raw=contract.canonical(result).encode('utf-8')
    _need(len(raw)==792 and _sha(raw)==a.candidate_sha256)
    _policy_pin(policy,contract);_valid(attempt)
    return raw

def _finish(attempt):
    _valid(attempt)
    _policy_pin(sys.modules['learning_core.policy'],sys.modules['learning_core.contract'])

_HOOKS=(_observe,_project,_finish)

def preview(owner,approval,claim):
    """One explicit independent selected preview. Fixed HOLD on denial."""
    attempt=None
    try:
        # Import no product module until strict caller data is checked.
        _claim(claim)
        _need(os.name=='posix' and os.geteuid()!=0 and isinstance(owner,PreviewOwner))
        import project_selected_local_history as h
        a=approval;_shape(a,h);p=a.history
        with h._LOCK:s=next((x for x in h._SLOTS.values() if x.terminal is p.terminal),None)
        _need(s is not None and not s.bad and not s.spent and s.phase=='PUBLISHED'
              and p.original is s.approval.run.binding.approval.permit
              and a.history_owner is not owner
              and isinstance(a.history_owner,h.LocalHistoryOwner)
              and not isinstance(owner,(h.LocalHistoryOwner,h.EnrollmentOwner,h.execution.Owner,
                    h.execution.RunOwner,h.hand.Owner,h.hand.goal.GoalFixtureOwner))
              and a.preview_id not in (p.read_id,s.approval.enrollment_id,
                  s.approval.run.consent_id,s.approval.run.binding.approval.consent_id,
                  p.original.claim.approval_id,p.original.claim.mission_id,s.pin._handoff_source)
              and a.preview_id not in h._IDS)
        h._distinct(owner,s)
        attempt=_Attempt(owner,a,s,claim,threading.get_ident(),_HOOKS)
        with _LOCK:
            _need(len(_SPENT)<32 and s.pin not in _SPENT and a.preview_id not in _IDS)
            _SPENT[s.pin]=attempt;_IDS.add(a.preview_id);_ACTIVE[s.pin]=attempt
        with h._LOCK:
            _need(a.preview_id not in h._IDS)
            h._IDS.add(a.preview_id)
        result=h._read_history(a.history_owner,p,a.project,a.conversation,a.mission,a.revision,lesson=attempt)
        return result if type(result) is bytes and len(result)==792 and _sha(result)==_CANDIDATE_SHA else HOLD
    except Exception:
        return HOLD
    finally:
        if attempt is not None:
            with _LOCK:
                if _ACTIVE.get(attempt.slot.pin) is attempt:_ACTIVE.pop(attempt.slot.pin)

if __name__=='__main__':
    sys.stdout.buffer.write(HOLD)
    raise SystemExit(3)
