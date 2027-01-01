"""Metadata-only selected LOCAL Director V2 prepared request preview.

The independent cooperating view owner retains the exact prepared object from
NZ679 and issues a separate one-use view consent. No preparation replay,
transport, model, route, body release, token estimation or startup.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from hashlib import sha256
import json
import re
import threading

import project_selected_local_context_request_v2 as request
import project_local_proof_context_packet as proof
import project_local_memory_context_packet as memory

VERSION='director_prepared_preview_fixture_v1'


@dataclass(frozen=True,slots=True)
class Scope:
    project:str
    conversation:str
    revision:int
    generation:int
    session:str=field(repr=False)
    enabled:bool
    stop:bool
    visible:bool


@dataclass(frozen=True,slots=True)
class ViewApproval:
    identifier:str
    issuer:request.RequestAuthority=field(repr=False)
    original:request.RequestApproval=field(repr=False)
    prepared:request.PreparedContextRequest=field(repr=False)
    selection:object=field(repr=False)
    query:str=field(repr=False)
    scope:Scope
    confirmed:bool
    _lock:object=field(default_factory=threading.Lock,init=False,repr=False,compare=False)
    _used:threading.Event=field(default_factory=threading.Event,init=False,repr=False,compare=False)

    def take(self):
        with self._lock:
            if self._used.is_set():return False
            self._used.set();return True


class ViewOwner(ABC):
    @abstractmethod
    def approved_view(self)->ViewApproval:...
    @abstractmethod
    def observe_scope(self)->Scope:...
    @abstractmethod
    def retained_prepared(self)->request.PreparedContextRequest:...


def need(x):request._need(x)
def hx(x,n):return type(x) is str and re.fullmatch('[a-f0-9]{%d}'%n,x) is not None
def uint(x,lo=0,hi=2**53-1):return type(x) is int and lo<=x<=hi
def digest(raw):return sha256(raw).hexdigest()
def hold():return {'status':'HOLD','operational_authority':False}


def _scope(s):
    need(type(s) is Scope and all(hx(x,32) for x in (s.project,s.conversation,s.session))
         and uint(s.revision) and uint(s.generation) and s.enabled is True and s.stop is False and s.visible is True)


def _observe(owner,a):
    need(isinstance(owner,ViewOwner) and type(a) is ViewApproval and hx(a.identifier,32)
         and a.confirmed is True and owner.approved_view() is a
         and owner.retained_prepared() is a.prepared and owner is not a.issuer
         and a.identifier!=a.original.approval_id)
    _scope(a.scope);s=owner.observe_scope();_scope(s)
    need(s is not a.scope and s==a.scope and owner.approved_view() is a and owner.retained_prepared() is a.prepared
         and (s.project,s.conversation,s.revision)==(a.selection.project_id,a.selection.conversation_id,a.selection.revision))


def _verified(a):
    p=a.prepared;o=a.original
    need(type(p) is request.PreparedContextRequest and p.version==request.VERSION
         and p.status=='PREPARED_NOT_SENT' and (p.role,p.route,p.data_class,p.model)==('director','local','LOCAL','fixture-inert')
         and p.actual_token_count=='UNKNOWN' and p.runtime_admission=='NOT_AUTHORIZED_NEW_PROTECTED_POLICY_REQUIRED'
         and p.runtime_requirements==request.RUNTIME_REQUIREMENTS
         and all(x is False for x in (p.transport_started,p.operational_authority,p.billing_inference,p.cloud_export))
         and type(p.request_body) is bytes and 0<len(p.request_body)<=request.MAX_REQUEST_BYTES
         and digest(p.request_body)==p.request_sha256==o.expected_request_sha256
         and p.prompt_sha256==o.expected_prompt_sha256 and p.source_sha256==o.context_approval.expected_packet_sha256
         and p.v1_prompt_sha256==o.v1_run.prompt_sha256 and p.prompt_sha256!=p.v1_prompt_sha256
         and uint(p.input_bytes,1,4800) and uint(p.overhead_tokens,0,256)
         and uint(p.input_limit,1,4800) and p.output_limit==3000 and type(p.output_limit) is int
         and p.context_window==8192 and type(p.context_window) is int
         and (p.input_limit,p.output_limit,p.context_window,p.overhead_tokens)==
             (o.input_limit,o.output_limit,o.context_window,o.v1_run.overhead_tokens)
         and p.input_bytes+p.overhead_tokens<=p.input_limit and p.input_limit+p.output_limit<=p.context_window)
    obj=json.loads(p.request_body);prompt=obj['messages'][0]['content']
    expected={'model':'fixture-inert','messages':[{'role':'user','content':prompt}],'stream':False,
        'options':{'temperature':.2,'num_ctx':8192,'num_predict':3000},'format':'json'}
    need(type(prompt) is str and prompt.startswith(request.FRAME) and json.dumps(expected).encode()==p.request_body
         and len(prompt.encode())==p.input_bytes and digest(prompt.encode())==p.prompt_sha256)
    raw=prompt[len(request.FRAME):].encode('ascii')
    need(digest(raw)==p.source_sha256)
    wire=json.loads(raw)
    need(set(wire)=={'version','context','proof_advisory'} and wire['version']==proof.VERSION)
    return raw,wire


def _current(a,raw,wire):
    stores=request._current(a.issuer,a.original,a.selection,a.query,'P')
    ready=request._ready(a.original,stores[0])
    ctx=a.original.context_approval
    p=proof._proof_snapshot(ctx)
    factual=memory._factual_snapshot(ctx.context_approval,a.query)
    need(memory._merge(factual[2],factual[3],'project:'+a.scope.project)==wire['context']['factual_memory'])
    text=json.dumps(wire['context'],ensure_ascii=True,sort_keys=True,separators=(',',':'),allow_nan=False)
    need(proof._wire(text,proof._projection(ctx,p[2]))==raw)
    need(request.goal._read(stores[1],a.selection)==wire['context']['objective'])
    return stores,ready,p,factual


def preview(owner,a):
    try:
        # Consent claim precedes current guard so a stale failed read cannot replay.
        need(isinstance(owner,ViewOwner) and type(a) is ViewApproval and owner.approved_view() is a
             and a.confirmed is True and a.take())
        _observe(owner,a);raw,wire=_verified(a)
        before=_current(a,raw,wire)
        _observe(owner,a);after=_current(a,raw,wire)
        request._same(after[0],before[0]);need(after[1:]==before[1:])
        # Final independent selection check then pure local reads. No new
        # preparation, and no owner callback after the final parity checks.
        _observe(owner,a)
        need(_verified(a)==(raw,wire) and request.goal._read(after[0][1],a.selection)==wire['context']['objective']
             and request._ready(a.original,after[0][0])==after[1]
             and proof._proof_snapshot(a.original.context_approval)==after[2]
             and memory._factual_snapshot(a.original.context_approval.context_approval,a.query)==after[3]
             and not request.pm.authority._STOP.is_set())
        p=a.prepared;s=a.scope
        return {'status':'PREPARED_NOT_SENT','operational_authority':False,'preview':{
            'version':VERSION,'project':s.project,'conversation':s.conversation,'revision':s.revision,
            'generation':s.generation,'session':s.session,'role':'director','route':'local','data_class':'LOCAL',
            'model':'fixture-inert','input_bytes':p.input_bytes,'overhead_tokens':p.overhead_tokens,
            'input_limit':p.input_limit,'output_limit':p.output_limit,'context_window':p.context_window,
            'actual_token_count':'UNKNOWN','transport_started':False,'cloud_export':False,'billing_inference':False,
            'runtime_admission':'NOT_AUTHORIZED_NEW_PROTECTED_POLICY_REQUIRED',
            'limits':{'steps':4,'local':1,'cloud':0,'tool':1,'seconds':600},
            'used':{'steps':0,'local':0,'cloud':0,'tool':0}}}
    except Exception:return hold()
