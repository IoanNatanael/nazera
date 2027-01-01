"""Socketless V2 synthetic response validation, never model or action admission.

Actual NZ679 preparation is invoked once with its own independent consent.
A separately approved fixture receipt binds exact synthetic response bytes
to that NOT_SENT request, selection, role and original protected READY guard.
No received model/output claims, transport, action grant or tool execution.
Optional arithmetic uses only the existing pure bounded evaluator for the
fixed 2+2 literal, separately approved and read-only; no artifact/evidence
or execution record is created. V1 policy remains untouched.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field, asdict
import hashlib
import json
import time

import project_selected_local_context_request_v2 as request
import project_local_proof_context_packet as proof_context
import project_local_memory_context_packet as memory_context
import project_local_bundle_prompt as base
import project_mission_handoff_schema as mh
import project_mission_local_turn_schema as v1
import project_goal_preflight as goal
import project_memory_scope as pm
from secure_http import _body

VERSION='project_selected_local_context_response_v2'
ORIGIN='SYNTHETIC_FIXTURE_NOT_MODEL'
MAX_RESPONSE_BYTES=16384


@dataclass(frozen=True,slots=True)
class SyntheticReceipt:
    receipt_id:str
    request_sha256:str
    prompt_sha256:str
    source_sha256:str
    project_id:str
    conversation_id:str
    revision:int
    draft_sha256:str
    raw:bytes=field(repr=False)
    response_sha256:str
    declared_prompt_tokens:int
    declared_output_tokens:int
    origin:str=ORIGIN
    transport_started:bool=False


@dataclass(frozen=True,slots=True)
class ResponseApproval:
    version:str
    approval_id:str
    expires_ns:int
    request_issuer:request.RequestAuthority=field(repr=False)
    request_approval:request.RequestApproval=field(repr=False)
    receipt:SyntheticReceipt=field(repr=False)
    role:str
    route:str
    data_class:str
    confirmed:bool
    enabled:bool
    stop:bool
    verify_arithmetic:bool


class ResponseAuthority(ABC):
    @abstractmethod
    def approved_response(self)->ResponseApproval: ...

    @abstractmethod
    def observe_response(self)->ResponseApproval: ...

    @abstractmethod
    def claim_response(self,approval:ResponseApproval)->bool:
        """Consume this exact synthetic validation consent only."""


@dataclass(frozen=True,slots=True)
class ArithmeticSuggestion:
    kind:str='calculate'
    expression:str='2+2'
    unit:str='1'
    operational_authority:bool=False


@dataclass(frozen=True,slots=True)
class ValidatedResponse:
    version:str
    request_sha256:str
    source_sha256:str
    response_sha256:str
    suggestion:ArithmeticSuggestion
    fixture_prompt_tokens:int
    fixture_output_tokens:int
    arithmetic_result:float|None
    arithmetic_verification:str
    status:str='SYNTHETIC_RESPONSE_VALIDATED_NOT_SENT'
    response_origin:str=ORIGIN
    transport_started:bool=False
    operational_authority:bool=False
    billing_inference:bool=False
    actual_token_count:str='UNKNOWN'
    runtime_admission:str='NOT_AUTHORIZED_NEW_PROTECTED_POLICY_REQUIRED'
    runtime_requirements:tuple=request.RUNTIME_REQUIREMENTS


@dataclass(frozen=True,slots=True)
class Hold:
    status:str='HOLD'
    transport_started:bool=False
    operational_authority:bool=False


HOLD=Hold()


def _need(x):
    if not x:raise ValueError('HOLD')


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _shape(a,selection,query,mode):
    _need(type(a) is ResponseApproval and type(a.version) is str and a.version==VERSION
          and mh.hexvalue(a.approval_id,32) and type(a.expires_ns) is int
          and time.monotonic_ns()<a.expires_ns<=time.monotonic_ns()+120_000_000_000
          and isinstance(a.request_issuer,request.RequestAuthority)
          and type(a.request_approval) is request.RequestApproval and type(a.receipt) is SyntheticReceipt
          and all(type(x) is str for x in (a.role,a.route,a.data_class))
          and (a.role,a.route,a.data_class)==('director','local','LOCAL')
          and a.confirmed is True and a.enabled is True and a.stop is False
          and type(a.verify_arithmetic) is bool)
    p=a.request_approval
    request._shape(p,selection,query,mode)
    r=a.receipt
    selected=goal._selection(selection)
    _need(mh.hexvalue(r.receipt_id,32) and r.receipt_id not in (a.approval_id,p.approval_id,p.v1_run.consent_id)
          and a.approval_id not in (p.approval_id,p.context_approval.approval_id,p.v1_run.consent_id)
          and a.expires_ns<=p.expires_ns
          and type(r.origin) is str and r.origin==ORIGIN and r.transport_started is False
          and all(mh.hexvalue(x,64) for x in (r.request_sha256,r.prompt_sha256,r.source_sha256,
                                            r.draft_sha256,r.response_sha256))
          and r.request_sha256==p.expected_request_sha256 and r.prompt_sha256==p.expected_prompt_sha256
          and r.source_sha256==p.context_approval.expected_packet_sha256
          and mh.hexvalue(r.project_id,32) and mh.hexvalue(r.conversation_id,32)
          and type(r.revision) is int and (r.project_id,r.conversation_id,r.revision,r.draft_sha256)==
              (selected.project_id,selected.conversation_id,selected.revision,selected.draft_sha256)
          and type(r.raw) is bytes and 0<len(r.raw)<=MAX_RESPONSE_BYTES and _sha(r.raw)==r.response_sha256
          and type(r.declared_prompt_tokens) is int and 1<=r.declared_prompt_tokens<=p.input_limit
          and type(r.declared_output_tokens) is int and 1<=r.declared_output_tokens<=p.output_limit
          and r.declared_prompt_tokens+r.declared_output_tokens<=p.context_window)


def _current(issuer,a,selection,query,mode):
    _shape(a,selection,query,mode)
    p=a.request_approval
    _need(isinstance(issuer,ResponseAuthority)
          and len({id(x) for x in (issuer,a.request_issuer,p.context_issuer,p.v1_owner,
                                  p.v1_run.binding.owner,
                                  p.v1_run.binding.approval.binding.goal.owner)})==6
          and issuer.approved_response() is a)
    o=issuer.observe_response()
    _need(type(o) is ResponseApproval and o is not a and o==a
          and all(getattr(o,k) is getattr(a,k) for k in ('request_issuer','request_approval','receipt'))
          and issuer.approved_response() is a)
    stores=request._current(a.request_issuer,p,selection,query,mode)
    _need(issuer.approved_response() is a and not pm.authority._STOP.is_set())
    return stores


def _prepared_source(a,p):
    r=a.receipt
    _need(type(p) is request.PreparedContextRequest and p.version==request.VERSION
          and p.status=='PREPARED_NOT_SENT' and p.transport_started is False
          and p.operational_authority is False and p.billing_inference is False and p.cloud_export is False
          and p.runtime_admission=='NOT_AUTHORIZED_NEW_PROTECTED_POLICY_REQUIRED'
          and (p.role,p.route,p.data_class,p.model)==('director','local','LOCAL','fixture-inert')
          and p.request_sha256==r.request_sha256 and p.prompt_sha256==r.prompt_sha256
          and p.source_sha256==r.source_sha256
          and type(p.request_body) is bytes and 0<len(p.request_body)<=request.MAX_REQUEST_BYTES
          and _sha(p.request_body)==r.request_sha256
          and p.v1_prompt_sha256==a.request_approval.v1_run.prompt_sha256
          and p.prompt_sha256!=p.v1_prompt_sha256
          and type(p.input_bytes) is int and type(p.overhead_tokens) is int
          and p.overhead_tokens==a.request_approval.v1_run.overhead_tokens
          and p.input_bytes+p.overhead_tokens<=p.input_limit
          and (p.input_limit,p.output_limit,p.context_window)==
              (a.request_approval.input_limit,a.request_approval.output_limit,a.request_approval.context_window))
    body=_body(p.request_body.decode('utf-8','strict'))
    _need(type(body) is dict and set(body)=={'model','messages','stream','options','format'}
          and body['model']=='fixture-inert' and body['stream'] is False and body['format']=='json'
          and type(body['options']) is dict and set(body['options'])=={'temperature','num_ctx','num_predict'}
          and type(body['options']['temperature']) is float and body['options']['temperature']==.2
          and type(body['options']['num_ctx']) is int and body['options']['num_ctx']==p.context_window
          and type(body['options']['num_predict']) is int and body['options']['num_predict']==p.output_limit
          and type(body['messages']) is list and len(body['messages'])==1
          and type(body['messages'][0]) is dict and set(body['messages'][0])=={'role','content'}
          and body['messages'][0]['role']=='user' and type(body['messages'][0]['content']) is str
          and json.dumps(body).encode('utf-8')==p.request_body)
    prompt=body['messages'][0]['content']
    raw=prompt.encode('utf-8')
    _need(len(raw)==p.input_bytes and _sha(raw)==p.prompt_sha256 and prompt.startswith(request.FRAME))
    data_raw=prompt[len(request.FRAME):].encode('ascii')
    _need(_sha(data_raw)==p.source_sha256)
    data=_body(data_raw.decode('ascii'))
    _need(set(data)=={'version','context','proof_advisory'} and data['version']==proof_context.VERSION
          and json.dumps(data,ensure_ascii=True,sort_keys=True,separators=(',',':'),allow_nan=False).encode('ascii')==data_raw)
    return data


def _validate_response(a):
    receipt=a.receipt
    response=_body(receipt.raw.decode('utf-8','strict'))
    _need(type(response) is dict and set(response)=={
        'model','done','done_reason','message','prompt_eval_count','eval_count'}
        and type(response['model']) is str and response['model']=='fixture-inert'
        and response['done'] is True and type(response['done_reason']) is str and response['done_reason']=='stop'
        and type(response['prompt_eval_count']) is int and response['prompt_eval_count']==receipt.declared_prompt_tokens
        and type(response['eval_count']) is int and response['eval_count']==receipt.declared_output_tokens)
    message=response['message']
    _need(type(message) is dict and set(message)=={'role','content'} and type(message['role']) is str
          and message['role']=='assistant' and type(message['content']) is str
          and 0<len(message['content'].encode('utf-8','strict'))<=a.request_approval.output_limit)
    action=_body(message['content'])
    # Reuse the independently frozen V1 arithmetic allowlist, not its
    # mismatched transport/token observations or execution path.
    _need(type(action) is dict and set(action)=={'kind','reason','args','evidence'}
          and type(action['kind']) is str and action['kind']=='calculate'
          and type(action['reason']) is str and action['reason']=='Synthetic bounded arithmetic'
          and type(action['args']) is dict and set(action['args'])=={'expression','unit'}
          and all(type(x) is str for x in action['args'].values())
          and action['args']=={'expression':'2+2','unit':'1'}
          and type(action['evidence']) is list and not action['evidence']
          and action==v1.RAW_ACTION)
    return ArithmeticSuggestion()


def _source_snapshot(a,selection,query,ctx_store,profile,boundary,data,initial=None):
    ctx=a.request_approval.context_approval
    b=ctx.context_approval.base_approval
    original=data['context']
    raw=json.dumps(original,ensure_ascii=True,sort_keys=True,separators=(',',':'),allow_nan=False).encode('ascii')
    _need(_sha(raw)==ctx.context_approval.expected_prompt_sha256
          and pm._boundary_bound(boundary)
          and set(pm._project_check(ctx_store,b.permit))==set(ctx.context_approval.lexical_approval.registered_projects)
          and goal._read(ctx_store,selection)==original['objective'])
    factual=memory_context._factual_snapshot(ctx.context_approval,query)
    _need(memory_context._merge(factual[2],factual[3],'project:'+selection.project_id)==original['factual_memory'])
    proof=proof_context._proof_snapshot(ctx)
    projection=proof_context._projection(ctx,proof[2])
    _need(json.loads(json.dumps(asdict(projection)))==data['proof_advisory'])
    _need(pm._file_pin(pm._memory_path(profile,b.permit.identity),b.permit.identity)==b.permit.memory_file_sha256
          and pm._hash(pm.host._anchor_bytes(ctx_store._lease.db))==b.permit.project_anchor_sha256
          and not pm.authority._STOP.is_set() and not ctx_store._lease.integrity.metadata_stop_observed()
          and not pm.stop_signal.requested(profile/'workspace'))
    result=factual,proof
    _need(initial is None or result==initial)
    return result


def validate_response(issuer,approval,selection,query,query_vector,k,raw_catalog,cards,budget,*,mode='P'):
    """Actual NOT_SENT prepared request -> exact synthetic receipt -> data."""
    try:
        a=approval
        _shape(a,selection,query,mode)
        p=a.request_approval
        b=p.context_approval.context_approval.base_approval
        base._input_pins(b,selection,query,query_vector,k,raw_catalog,cards,budget,mode,v2=True)
        stores=_current(issuer,a,selection,query,mode)
        run_store,ctx_store,profile,boundary=stores
        before=request._ready(p,run_store)
        _need(issuer.claim_response(a) is True)
        request._same(_current(issuer,a,selection,query,mode),stores)
        suggestion=_validate_response(a)
        # No accepting a caller-constructed or reconstructed prepared object.
        # Acquire the actual one-shot NZ679 request under its own authority.
        prepared=request.prepare_request(a.request_issuer,p,selection,query,query_vector,k,
                                         raw_catalog,cards,budget,mode=mode)
        data=_prepared_source(a,prepared)
        _need(_validate_response(a)==suggestion)
        source_before=_source_snapshot(a,selection,query,ctx_store,profile,boundary,data)
        pm._guard_record({'version':VERSION,'response':a.receipt.raw.decode('utf-8')},boundary)
        request._same(_current(issuer,a,selection,query,mode),stores)
        _need(request._ready(p,run_store)==before)
        _source_snapshot(a,selection,query,ctx_store,profile,boundary,data,source_before)
        result=None
        verification='NOT_REQUESTED'
        if a.verify_arithmetic:
            # The existing pure AST evaluator, invoked only with the fixed
            # literal; no tools.execute/action/admission or evidence artifact.
            from autonomous_tools import arithmetic
            result=arithmetic(suggestion.expression)
            _need(type(result) is float and result==4.0)
            verification='PURE_ARITHMETIC_ONLY_NO_ACTION'
        request._same(_current(issuer,a,selection,query,mode),stores)
        base._input_pins(b,selection,query,query_vector,k,raw_catalog,cards,budget,mode,v2=True)
        _need(request._ready(p,run_store)==before)
        _source_snapshot(a,selection,query,ctx_store,profile,boundary,data,source_before)
        _need(_prepared_source(a,prepared)==data and _validate_response(a)==suggestion
              and not pm.authority._STOP.is_set() and not run_store._lease.integrity.metadata_stop_observed())
        r=a.receipt
        return ValidatedResponse(VERSION,r.request_sha256,r.source_sha256,r.response_sha256,suggestion,
                                 r.declared_prompt_tokens,r.declared_output_tokens,result,verification)
    except Exception:
        return HOLD
