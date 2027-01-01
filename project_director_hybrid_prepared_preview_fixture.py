"""One-use explicit metadata view of a retained NZ721 V3 NOT_SENT request.

The independently approved fixture owner confirms inspection of this exact
already-approved prepared object for counts only. No raw text, query, IDs,
proof aliases or opaque body leave this adapter; no preparation replay, model,
transport, reservation or admission. Cooperating owners serialize selection,
store access and controls, not a live runtime or a cross-store transaction.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
import json
import threading

import project_local_memory_context_packet as memory
import project_local_proof_context_packet as proof
import project_selected_local_context_request_v2 as request
from project_director_prepared_preview_fixture import need, hx, uint, digest, hold

VERSION='director_prepared_preview_fixture_v2_hybrid'
FIXTURE='DIRECTOR_HYBRID_PREPARED_PREVIEW_V1'


@dataclass(frozen=True,slots=True)
class HybridScope:
    project:str=field(repr=False)
    conversation:str=field(repr=False)
    revision:int
    generation:int
    session:str=field(repr=False)
    turn:str=field(repr=False)
    request_sha256:str=field(repr=False)
    prompt_sha256:str=field(repr=False)
    source_sha256:str=field(repr=False)
    enabled:bool
    stop:bool
    visible:bool


@dataclass(frozen=True,slots=True)
class HybridViewApproval:
    identifier:str=field(repr=False)
    issuer:request.RequestAuthority=field(repr=False)
    original:request.HybridRequestApproval=field(repr=False)
    prepared:request.PreparedHybridContextRequest=field(repr=False)
    selection:object=field(repr=False)
    query:str=field(repr=False)
    scope:HybridScope=field(repr=False)
    confirmed:bool
    _lock:object=field(default_factory=threading.Lock,init=False,repr=False,compare=False)
    _used:threading.Event=field(default_factory=threading.Event,init=False,repr=False,compare=False)

    def take(self):
        with self._lock:
            if self._used.is_set():return False
            self._used.set();return True


class HybridViewOwner(ABC):
    @abstractmethod
    def approved_view(self)->HybridViewApproval:...
    @abstractmethod
    def observe_scope(self)->HybridScope:...
    @abstractmethod
    def retained_prepared(self)->request.PreparedHybridContextRequest:...


def _scope(s):
    need(type(s) is HybridScope and all(hx(x,32) for x in (s.project,s.conversation,s.session,s.turn))
         and all(hx(x,64) for x in (s.request_sha256,s.prompt_sha256,s.source_sha256))
         and uint(s.revision) and uint(s.generation) and s.enabled is True and s.stop is False and s.visible is True)


def binding_digest(s):
    """Only a correlation digest is returned to the fixture frontend."""
    _scope(s)
    return digest(json.dumps([VERSION,s.project,s.conversation,s.revision,s.generation,s.session,s.turn,
        s.request_sha256,s.prompt_sha256,s.source_sha256],separators=(',',':'),ensure_ascii=True).encode('ascii'))


def _observe(owner,a):
    need(isinstance(owner,HybridViewOwner) and type(a) is HybridViewApproval and hx(a.identifier,32)
         and a.confirmed is True and type(a.original) is request.HybridRequestApproval
         and type(a.prepared) is request.PreparedHybridContextRequest
         and owner.approved_view() is a and owner.retained_prepared() is a.prepared)
    o=a.original;ctx=o.context_approval;c=ctx.context_approval;b=c.base_approval;run=o.v1_run
    actors=(a.issuer,o.context_issuer,o.v1_owner,run.binding.owner,run.binding.approval.binding.owner,
        run.binding.approval.binding.goal.owner,ctx.context_issuer,ctx.proof_issuer,c.base_issuer,c.lexical_issuer,
        c.semantic_issuer,b.goal_binding.owner,b.bundle_authority)
    need(all(owner is not actor for actor in actors) and a.identifier not in (
        o.approval_id,ctx.approval_id,c.approval_id,c.turn_id,ctx.proof_approval.approval_id,b.approval_id,
        c.lexical_approval.approval_id,c.semantic_approval.approval_id,b.bundle_approval.approval_id,
        b.permit.approval_id,run.consent_id,run.binding.approval.consent_id,
        run.binding.approval.claim.approval_id,run.binding.approval.claim.mission_id))
    _scope(a.scope);s=owner.observe_scope();_scope(s)
    need(s is not a.scope and s==a.scope and owner.approved_view() is a and owner.retained_prepared() is a.prepared
         and (s.project,s.conversation,s.revision,s.turn)==(a.selection.project_id,a.selection.conversation_id,a.selection.revision,c.turn_id)
         and (s.request_sha256,s.prompt_sha256,s.source_sha256)==(a.prepared.request_sha256,a.prepared.prompt_sha256,a.prepared.source_sha256)
         and a.issuer.approved_request() is o)


def _verified(a):
    p=a.prepared;o=a.original;ctx=o.context_approval;c=ctx.context_approval
    need(type(p) is request.PreparedHybridContextRequest and p.version==request.VERSION_HYBRID
         and p.status=='PREPARED_NOT_SENT' and (p.role,p.route,p.data_class,p.model)==('director','local','LOCAL','fixture-inert')
         and p.actual_token_count=='UNKNOWN' and p.runtime_admission=='NOT_AUTHORIZED_NEW_PROTECTED_POLICY_REQUIRED'
         and p.runtime_requirements==request.RUNTIME_REQUIREMENTS_HYBRID
         and all(x is False for x in (p.transport_started,p.operational_authority,p.billing_inference,p.cloud_export))
         and type(p.request_body) is bytes and 0<len(p.request_body)<=request.MAX_REQUEST_BYTES
         and digest(p.request_body)==p.request_sha256==o.expected_request_sha256
         and p.prompt_sha256==o.expected_prompt_sha256 and p.source_sha256==ctx.expected_packet_sha256==o.v1_run.source_sha256
         and p.v1_prompt_sha256==o.v1_run.prompt_sha256 and p.prompt_sha256!=p.v1_prompt_sha256
         and uint(p.input_bytes,1,4800) and uint(p.overhead_tokens,0,256)
         and uint(p.input_limit,1,4800) and uint(p.output_limit,3000,3000) and uint(p.context_window,8192,8192)
         and (p.input_limit,p.output_limit,p.context_window,p.overhead_tokens)==(o.input_limit,o.output_limit,o.context_window,o.v1_run.overhead_tokens)
         and p.input_bytes+p.overhead_tokens<=p.input_limit and p.input_limit+p.output_limit<=p.context_window)
    # The independent view permit authorizes local inspection of this exact
    # already approved fixture body solely to verify and count selected metadata.
    obj=json.loads(p.request_body);prompt=obj['messages'][0]['content']
    expected={'model':'fixture-inert','messages':[{'role':'user','content':prompt}],'stream':False,
        'options':{'temperature':.2,'num_ctx':8192,'num_predict':3000},'format':'json'}
    need(type(prompt) is str and prompt.startswith(request.FRAME_HYBRID) and json.dumps(expected).encode()==p.request_body
         and len(prompt.encode())==p.input_bytes and digest(prompt.encode())==p.prompt_sha256)
    raw=prompt[len(request.FRAME_HYBRID):].encode('ascii');need(digest(raw)==p.source_sha256)
    wire=json.loads(raw);need(set(wire)=={'version','context','proof_advisory'} and wire['version']==proof.VERSION_HYBRID)
    content=memory._json(wire['context']);need(digest(content.encode('ascii'))==c.expected_prompt_sha256)
    need(set(wire['context'])=={'frame','category','objective','memory','skills','factual_memory'})
    return raw,wire


def _pure(a,stores,raw,wire):
    run,ctx_store,profile,boundary=stores;ctx=a.original.context_approval;c=ctx.context_approval;b=c.base_approval
    request._shape(a.original,a.selection,a.query,'P',hybrid=True)
    pin=run._lease.integrity;engine=request.execution
    need(pin not in engine._SPENT and pin not in engine._RUN_SPENT and pin not in engine._RUNS and pin not in engine._LOCAL_PENDING)
    # Run selected-root checks before taking the final direct SQLite evidence
    # snapshots: a cooperating root probe must not leave a stale count behind.
    need(request.pm._boundary_bound(boundary)
         and set(request.pm._project_check(ctx_store,b.permit))==set(c.lexical_approval.registered_projects)
         and request.goal._read(ctx_store,a.selection)==wire['context']['objective'])
    ready=request._ready(a.original,run);p=proof._proof_snapshot(ctx);facts=memory._factual_snapshot(c,a.query)
    merged=memory._merge_hybrid(facts[2],facts[3],'project:'+a.scope.project,a.query)
    need(merged==wire['context']['factual_memory'] and merged['selection_policy']==memory.HYBRID_POLICY
         and proof._wire(memory._json(wire['context']),proof._projection(ctx,p[2]),hybrid=True)==raw
         and request.pm._file_pin(request.pm._memory_path(profile,b.permit.identity),b.permit.identity)==b.permit.memory_file_sha256
         and request.pm._hash(request.pm.host._anchor_bytes(ctx_store._lease.db))==b.permit.project_anchor_sha256
         and not request.pm.authority._STOP.is_set() and not run._lease.integrity.metadata_stop_observed()
         and not ctx_store._lease.integrity.metadata_stop_observed() and not request.pm.stop_signal.requested(profile/'workspace')
         and pin not in engine._SPENT and pin not in engine._RUN_SPENT and pin not in engine._RUNS and pin not in engine._LOCAL_PENDING)
    return ready,p,facts,merged


def preview(owner,a):
    try:
        need(isinstance(owner,HybridViewOwner) and type(a) is HybridViewApproval and owner.approved_view() is a
             and a.confirmed is True and a.take())
        _observe(owner,a);raw,wire=_verified(a)
        stores=request._current(a.issuer,a.original,a.selection,a.query,'P',hybrid=True)
        before=_pure(a,stores,raw,wire)
        _observe(owner,a);again=request._current(a.issuer,a.original,a.selection,a.query,'P',hybrid=True)
        request._same(again,stores);need(_pure(a,again,raw,wire)==before)
        # Last independent callback, then verify exact prepared bytes and
        # current pinned read-only evidence again without any preparation replay.
        _observe(owner,a);need(_verified(a)==(raw,wire) and _pure(a,again,raw,wire)==before)
        p=a.prepared;ctx=a.original.context_approval;c=ctx.context_approval;merged=before[3]
        rows=merged['accepted']['records'];pending=merged['pending']['records'];q=memory.lexical._tokens(a.query)
        sem=[r for r in rows if r['match']=='semantic'];advisory=before[1][2]
        stars=sum(r['kind']=='pin' and r['importance']==10 for r in rows)
        analogies=sum(not(q & memory.lexical._tokens(r['value'])) for r in sem)
        return {'status':'PREPARED_NOT_SENT','operational_authority':False,'preview':{
            'version':VERSION,'binding_sha256':binding_digest(a.scope),'role':'director','route':'local','data_class':'LOCAL',
            'model':'fixture-inert','input_bytes':p.input_bytes,'overhead_tokens':p.overhead_tokens,'input_limit':p.input_limit,
            'output_limit':p.output_limit,'context_window':p.context_window,'actual_token_count':'UNKNOWN',
            'factual_reserve_bytes':c.factual_reserve,'proof_reserve_bytes':ctx.proof_reserve,
            'selected_accepted':len(rows),'selected_pending_unconfirmed':len(pending),'semantic_only':len(sem),
            'no_shared_word_analogies':analogies,'selected_stars':stars,'proof_state':advisory.state,
            'proof_reason':advisory.reason,'independent_proof_count':advisory.independent_count,
            'proof_metadata_count':len(advisory.evidence),'transport_started':False,'cloud_export':False,'billing_inference':False,
            'runtime_admission':'NOT_AUTHORIZED_NEW_PROTECTED_POLICY_REQUIRED','v3_reservation':'NOT_RESERVED',
            'v1_ready_reference_limits':{'steps':4,'local':1,'cloud':0,'tool':1,'seconds':600},
            'v1_ready_reference_used':{'steps':0,'local':0,'cloud':0,'tool':0}}}
    except Exception:return hold()
