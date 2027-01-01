"""Versioned memory-source advisory binding for the fixed selected LOCAL turn.

The existing protected execution V1 schema seals a fixed inert arithmetic
prompt; this adapter DOES NOT amend that prompt or send memory to transport.
Instead the independently approved actual NZ657 combined LOCAL packet is the
exact advisory source_sha256 of the existing run (used by its original hybrid
route proof, budget proof and claim digest). A separate accepted factual
witness qualifies the fixed arithmetic rehearsal, never operational authority.
Two separately provisioned disposable fixture stores with the same exact
logical selection and shared STOP are explicitly bound; no physical identity,
migration, authentication, cross-store atomicity, inference or live use.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
import hashlib
import json
import time

import project_local_memory_context_packet as context
import project_mission_execution as execution
import project_mission_local_turn_schema as schema
import project_mission_handoff_schema as mh
import project_goal_preflight as goal
import project_memory_scope as pm
import security_state as host
from autonomous_ready import LOCAL_TURN_GOAL

VERSION='project_selected_local_memory_turn_v1'
ARITHMETIC_NOTE='2+2, unit 1'


@dataclass(frozen=True,slots=True)
class MemoryWitness:
    source_ref:str
    revision:int
    record_sha256:str


@dataclass(frozen=True,slots=True)
class Approval:
    version:str
    approval_id:str
    expires_ns:int
    context_issuer:context.MemoryContextAuthority=field(repr=False)
    context_approval:context.MemoryContextApproval=field(repr=False)
    run_owner:execution.RunOwner=field(repr=False)
    run:execution.LocalRunApproval=field(repr=False)
    witness:MemoryWitness


class MemoryTurnAuthority(ABC):
    @abstractmethod
    def approved_turn(self)->Approval: ...

    @abstractmethod
    def observe_turn(self)->Approval: ...

    @abstractmethod
    def claim_turn(self,approval:Approval)->bool: ...


@dataclass(frozen=True,slots=True)
class TurnResult:
    status:str
    execution:str
    source_sha256:str|None=None
    mission_id:str|None=None
    operational_authority:bool=False
    memory_transport:str='NOT_SENT_FIXED_V1_PROMPT'


HOLD=TurnResult('HOLD','HOLD_NOT_STARTED')
UNCERTAIN=TurnResult('HOLD','UNCERTAIN')


def _need(x):
    if not x:raise ValueError('HOLD')


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _shape(a,selection):
    _need(type(a) is Approval and type(a.version) is str and a.version==VERSION
          and mh.hexvalue(a.approval_id,32) and type(a.expires_ns) is int
          and time.monotonic_ns()<a.expires_ns<=time.monotonic_ns()+120_000_000_000
          and isinstance(a.context_issuer,context.MemoryContextAuthority)
          and type(a.context_approval) is context.MemoryContextApproval
          and isinstance(a.run_owner,execution.RunOwner)
          and type(a.run) is execution.LocalRunApproval
          and type(a.run.binding) is execution.LocalTurnBinding
          and type(a.run.binding.approval) is execution.LocalTurnApproval
          and type(a.witness) is MemoryWitness and mh.hexvalue(a.witness.source_ref,32)
          and type(a.witness.revision) is int and 1<=a.witness.revision<=2**53-1
          and mh.hexvalue(a.witness.record_sha256,64))
    ctx=a.context_approval
    run=a.run
    ca=run.binding.approval
    claim=ca.claim
    selected=goal._selection(selection)
    _need(type(claim) is mh.Claim
          and selected==goal._selection(ctx.base_approval.goal_binding.approval.selection)
          ==goal._selection(ca.binding.goal.approval.selection)
          and (selected.project_id,selected.conversation_id,selected.revision,selected.draft_sha256)==
              (claim.project_id,claim.conversation_id,claim.saved_revision,claim.draft_sha256)
          and selected.category=='ENGINEERING' and selected.draft_sha256==mh.digest(LOCAL_TURN_GOAL)
          and run.source_sha256==ctx.expected_prompt_sha256
          and a.expires_ns<=min(run.expires_ns,ca.expires_ns,ca.permit.expires_ns,ca.binding.approval.expires_ns)
          and a.approval_id not in (ctx.approval_id,ctx.turn_id,run.consent_id,ca.consent_id,
                                    claim.approval_id,claim.mission_id))


def _current(issuer,a,selection,query,*,verify_run):
    _shape(a,selection)
    _need(isinstance(issuer,MemoryTurnAuthority)
          and len({id(x) for x in (issuer,a.context_issuer,a.run_owner,a.run.binding.owner,
                                  a.run.binding.approval.binding.owner,
                                  a.run.binding.approval.binding.goal.owner)})==6
          and issuer.approved_turn() is a)
    o=issuer.observe_turn()
    _need(type(o) is Approval and o is not a and o==a
          and all(getattr(o,k) is getattr(a,k) for k in ('context_issuer','context_approval','run_owner','run','witness'))
          and issuer.approved_turn() is a)
    # Original independent admission is kept intact. During terminal
    # readback the original run has consumed that approval and cannot recur.
    run_store=execution._local_approval(a.run_owner,a.run) if verify_run else a.run.binding.approval.binding.goal.approval.read.store
    ctx_store,profile,boundary=context._current(a.context_issuer,a.context_approval,selection,query,'P')
    run_pin=run_store._lease.integrity
    ctx_pin=ctx_store._lease.integrity
    _need(run_store is not ctx_store and run_pin is not ctx_pin
          and run_pin.metadata_policy==host.PROJECT_MISSION_LOCAL_TURN_V1
          and ctx_pin.metadata_policy==host.PROJECT_METADATA_BOUNDS_V1
          and run_pin._stop_latch is ctx_pin._stop_latch is pm.authority._STOP
          and not pm.authority._STOP.is_set() and not run_pin.metadata_stop_observed()
          and not ctx_pin.metadata_stop_observed() and issuer.approved_turn() is a)
    return run_store,ctx_store,profile,boundary


def _ready_prompt(a,run_store):
    b=a.run.binding
    with run_store._transaction():
        state=execution._selected(b,run_store,run_store._conn,claimed=False)
        m=json.loads(state[2][0][1])
    projected={**m,'used':{**m['used'],'steps':1,'local':1}}
    prompt=schema.prompt(projected)
    _need(mh.digest(prompt)==a.run.prompt_sha256)
    return prompt


def _witness(a,raw):
    data=json.loads(raw)
    _need(type(data) is dict and data['objective']==LOCAL_TURN_GOAL and data['category']=='ENGINEERING')
    facts=data['factual_memory']
    _need(facts['accepted']['kind']==context.lexical.ACCEPTED_LABEL
          and facts['pending']['kind']==context.lexical.PENDING_LABEL)
    # This fixture supports ONLY the fixed arithmetic allowlist. Memory
    # provides data coverage, never chooses a new tool/expression or grant.
    witnesses=[r for r in facts['accepted']['records'] if r['source_ref']==a.witness.source_ref]
    _need(len(witnesses)==1)
    w=witnesses[0]
    _need(w['revision']==a.witness.revision and w['record_sha256']==a.witness.record_sha256
          and w['provenance']=='USER_REPORTED' and w['kind']=='pin'
          and w['value']==ARITHMETIC_NOTE and w['match'] in ('semantic','lexical_and_semantic'))
    return data


def _context_fence(a,selection,query,ctx_store,profile,boundary,data,initial=None):
    b=a.context_approval.base_approval
    _need(pm._boundary_bound(boundary)
          and set(pm._project_check(ctx_store,b.permit))==set(a.context_approval.lexical_approval.registered_projects)
          and goal._read(ctx_store,selection)==LOCAL_TURN_GOAL)
    snapshot=context._factual_snapshot(a.context_approval,query)
    _need(context._merge(snapshot[2],snapshot[3],'project:'+selection.project_id)==data['factual_memory']
          and (initial is None or snapshot==initial))
    _need(pm._file_pin(pm._memory_path(profile,b.permit.identity),b.permit.identity)==b.permit.memory_file_sha256
          and pm._hash(pm.host._anchor_bytes(ctx_store._lease.db))==b.permit.project_anchor_sha256
          and not pm.authority._STOP.is_set() and not ctx_store._lease.integrity.metadata_stop_observed()
          and not pm.stop_signal.requested(profile/'workspace'))
    return snapshot


def run_memory_turn(issuer,approval,selection,query,query_vector,k,raw_catalog,cards,budget):
    """Actual packet -> original source-digest advisory -> fixed calculator.

    The extra full packet is conservatively charged by UTF-8 bytes against
    the existing approved LOCAL input cap; no measured token claim. Original
    transport still sees only its already sealed V1 arithmetic prompt.
    """
    attempted=False
    try:
        a=approval
        stores=_current(issuer,a,selection,query,verify_run=True)
        run_store,ctx_store,profile,boundary=stores
        prompt=_ready_prompt(a,run_store)
        _need(issuer.claim_turn(a) is True)
        packet=context.compose(a.context_issuer,a.context_approval,selection,query,query_vector,k,raw_catalog,cards,budget)
        _need(type(packet) is context.MemoryContextPacket and packet.version==context.VERSION
              and packet.status=='SYNTHETIC_LOCAL_DATA_ONLY' and packet.route=='local'
              and packet.data_class=='LOCAL' and packet.cloud_export is False
              and packet.operational_authority is False and packet.admission=='NOT_AUTHORIZED'
              and packet.prompt_sha256==a.run.source_sha256==_sha(packet.prompt.encode('ascii'))
              and len(packet.prompt.encode('ascii'))+len(prompt.encode('utf-8'))+a.run.overhead_tokens<=a.run.context_tokens
              and packet.bounds.window<=a.run.route_proof.context_window)
        data=_witness(a,packet.prompt)
        fresh=_current(issuer,a,selection,query,verify_run=True)
        _need(fresh[0] is run_store and fresh[1] is ctx_store and fresh[2]==profile and fresh[3] is boundary)
        _need(_ready_prompt(a,run_store)==prompt)
        before=_context_fence(a,selection,query,ctx_store,profile,boundary,data)
        attempted=True
        receipt=execution.run_local_turn(a.run_owner,a.run)
        if receipt==execution.HOLD:return HOLD
        _need(type(receipt) is execution.Receipt and receipt.status=='SYNTHETIC_LOCAL_TURN_VERIFIED'
              and receipt.execution=='PAUSED_NO_FURTHER_DISPATCH' and receipt.operational_authority is False
              and receipt.mission_id==a.run.binding.approval.claim.mission_id)
        fresh=_current(issuer,a,selection,query,verify_run=False)
        _need(fresh[0] is run_store and fresh[1] is ctx_store and fresh[2]==profile and fresh[3] is boundary)
        _context_fence(a,selection,query,ctx_store,profile,boundary,data,before)
        return TurnResult('SYNTHETIC_LOCAL_MEMORY_SOURCE_VERIFIED',receipt.execution,
                          packet.prompt_sha256,receipt.mission_id)
    except Exception:
        return UNCERTAIN if attempted else HOLD
