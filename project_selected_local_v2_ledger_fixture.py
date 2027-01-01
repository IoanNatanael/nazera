"""Atomic V2 LOCAL synthetic accounting lifecycle in dedicated SQLite memory.

Actual NZ682 invokes actual NZ679 NOT_SENT request and strict response
validation. Its pure arithmetic witness is independently consented. Only
after that succeeds do we use the existing SecurityControl transaction API
on an explicitly fresh, isolated in-memory SQLite fixture. The custom
versioned receipt is NOT SecurityControl's anchored production result
receipt; that requires a real HostConnection and action/evidence files.
No production/V1 grant or transport, provider, model or operational action.
Explicit V3 HYBRID accounting uses a distinct dedicated in-memory receipt
schema and approval, never the existing V2 path or its receipts.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field, asdict
import hashlib
import json
import sqlite3
import threading
import time

import project_selected_local_context_response_v2 as response
import project_selected_local_context_request_v2 as request
import project_local_proof_context_packet as proof_context
import project_local_memory_context_packet as memory_context
import project_local_bundle_prompt as base
import project_goal_preflight as goal
import project_mission_handoff_schema as mh
import project_memory_scope as pm
from security_control import SecurityControl, MissionGrant, ExecutionRequest, ExecutionOutcome, POLICY
from autonomous_ready import LOCAL_TURN_GOAL

VERSION='project_selected_local_v2_ledger_fixture_v1'
VERSION_HYBRID='project_selected_local_v3_hybrid_ledger_fixture_v1'
SCHEMA=('CREATE TABLE v2_fixture_receipt (singleton INTEGER PRIMARY KEY CHECK(singleton=1), '
        'binding_sha256 TEXT NOT NULL, receipt_sha256 TEXT NOT NULL, canonical TEXT NOT NULL)')
SCHEMA_HYBRID=('CREATE TABLE v3_hybrid_fixture_receipt (singleton INTEGER PRIMARY KEY CHECK(singleton=1), '
               'binding_sha256 TEXT NOT NULL, receipt_sha256 TEXT NOT NULL, canonical TEXT NOT NULL)')
MAX_RECEIPT_BYTES=8192
LIMITS=(2,1,32768,60)


@dataclass(frozen=True,slots=True)
class LedgerBinding:
    connection:sqlite3.Connection=field(repr=False)
    catalog:tuple=field(repr=False)
    _used:threading.Event=field(default_factory=threading.Event,init=False,repr=False,compare=False)
    _lock:object=field(default_factory=threading.Lock,init=False,repr=False,compare=False)

    def claim(self):
        with self._lock:
            if self._used.is_set():return False
            self._used.set()
            return True


@dataclass(frozen=True,slots=True)
class HybridLedgerBinding(LedgerBinding):
    """Dedicated V3 in-memory ledger only; no V2 receipt conversion."""


@dataclass(frozen=True,slots=True)
class LedgerApproval:
    version:str
    approval_id:str
    expires_ns:int
    response_issuer:response.ResponseAuthority=field(repr=False)
    response_approval:response.ResponseApproval=field(repr=False)
    ledger:LedgerBinding=field(repr=False)
    synthetic_mission_id:str
    fixture_now:int
    expected_binding_sha256:str
    confirmed:bool
    enabled:bool
    stop:bool
    simulate_uncertain:bool=False


@dataclass(frozen=True,slots=True)
class HybridLedgerApproval(LedgerApproval):
    """Independent consent for exact V3 synthetic accounting only."""


class LedgerAuthority(ABC):
    @abstractmethod
    def approved_ledger(self)->LedgerApproval: ...

    @abstractmethod
    def observe_ledger(self)->LedgerApproval: ...

    @abstractmethod
    def claim_ledger(self,approval:LedgerApproval)->bool: ...


@dataclass(frozen=True,slots=True)
class SyntheticLedgerResult:
    status:str
    receipt_sha256:str|None=None
    binding_sha256:str|None=None
    arithmetic_result:float|None=None
    synthetic_reserved_calls:int=0
    synthetic_reserved_tokens:int=0
    transport_started:bool=False
    operational_authority:bool=False
    billing_inference:bool=False
    runtime_admission:str='NOT_AUTHORIZED_NEW_PROTECTED_POLICY_REQUIRED'


@dataclass(frozen=True,slots=True)
class HybridSyntheticLedgerResult(SyntheticLedgerResult):
    version:str=VERSION_HYBRID
    actual_token_count:str='UNKNOWN'
    synthetic_only:bool=True
    runtime_requirements:tuple=request.RUNTIME_REQUIREMENTS_HYBRID


HOLD=SyntheticLedgerResult('HOLD')
ROLLED_BACK=SyntheticLedgerResult('HOLD_ROLLED_BACK')
UNCERTAIN=SyntheticLedgerResult('UNCERTAIN')
HYBRID_HOLD=HybridSyntheticLedgerResult('HOLD')
HYBRID_ROLLED_BACK=HybridSyntheticLedgerResult('HOLD_ROLLED_BACK')
HYBRID_UNCERTAIN=HybridSyntheticLedgerResult('UNCERTAIN')


def _need(x):
    if not x:raise ValueError('HOLD')


def _canonical(data):
    return json.dumps(data,ensure_ascii=True,sort_keys=True,separators=(',',':'),allow_nan=False)


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _q(db,sql,args=()):
    cursor=db.execute(sql,args)
    try:return tuple(cursor.fetchall())
    finally:cursor.close()


def _connection(db,transaction):
    _need(type(db) is sqlite3.Connection and db.in_transaction is transaction
          and db.row_factory is None and db.text_factory is str)
    databases=_q(db,'PRAGMA database_list')
    _need(all(r[1] in ('main','temp') and r[2]=='' for r in databases)
          and sum(r[1]=='main' for r in databases)==1
          and _q(db,'PRAGMA journal_mode')==(('memory',),)
          and _q(db,'PRAGMA query_only')==((0,),)
          and not _q(db,'SELECT 1 FROM temp.sqlite_schema LIMIT 1'))


def _catalog(db):
    catalog=_q(db,"SELECT type,name,tbl_name,CASE WHEN sql IS NULL OR length(CAST(sql AS BLOB))<=8192 "
               "THEN sql END FROM main.sqlite_schema ORDER BY name COLLATE BINARY LIMIT 16")
    _need(len(catalog)<16)
    return catalog


def initialize_fixture(db):
    """Frozen V2 initialization of a fresh dedicated in-memory DB."""
    return _initialize_fixture(db,hybrid=False)


def initialize_hybrid_fixture(db):
    """Explicit V3 initialization; never a production or V2 database."""
    return _initialize_fixture(db,hybrid=True)


def _initialize_fixture(db,*,hybrid):
    schema,table,binding_type=((SCHEMA_HYBRID,'v3_hybrid_fixture_receipt',HybridLedgerBinding)
                               if hybrid else (SCHEMA,'v2_fixture_receipt',LedgerBinding))
    _connection(db,False)
    _need(not _catalog(db))
    db.execute('PRAGMA foreign_keys=ON')
    db.execute('BEGIN IMMEDIATE')
    try:
        SecurityControl.in_transaction(db,install=True)
        db.execute(schema)
        catalog=_catalog(db)
        _need(('table',table,table,schema) in catalog)
        db.commit()
    except BaseException:
        db.rollback()
        raise
    binding=binding_type(db,catalog)
    _need(_empty(_snapshot(binding,False,hybrid=hybrid)))
    return binding


def _snapshot(binding,transaction,*,hybrid=False):
    binding_type,table=((HybridLedgerBinding,'v3_hybrid_fixture_receipt') if hybrid
                        else (LedgerBinding,'v2_fixture_receipt'))
    _need(type(binding) is binding_type)
    if hybrid:
        _need(('table',table,table,SCHEMA_HYBRID) in binding.catalog
              and not any(row[1]=='v2_fixture_receipt' for row in binding.catalog))
    db=binding.connection
    _connection(db,transaction)
    _need(_q(db,'PRAGMA foreign_keys')==((1,),) and _catalog(db)==binding.catalog)
    result=(_q(db,'SELECT * FROM main.control LIMIT 2'),
            _q(db,'SELECT * FROM main.grants ORDER BY mission LIMIT 2'),
            _q(db,'SELECT * FROM main.executions ORDER BY rowid LIMIT 3'),
            _q(db,'SELECT * FROM main.execution_activity LIMIT 2'),
            _q(db,'SELECT singleton,binding_sha256,receipt_sha256,CASE WHEN typeof(canonical)=\'text\' '
                  'AND length(CAST(canonical AS BLOB))<=? THEN canonical END '
                  f'FROM main.{table} LIMIT 2',(MAX_RECEIPT_BYTES,)))
    _need(len(result[0])==1 and len(result[1])<=1 and len(result[2])<=2
          and not result[3] and len(result[4])<=1)
    return result


def _empty(snapshot):
    return snapshot==(((1,POLICY.identity,0),),(),(),(),())


def _binding_data(a,*,hybrid=False):
    p=a.response_approval
    r=p.receipt
    data={'version':VERSION_HYBRID if hybrid else VERSION,'mission_id':a.synthetic_mission_id,'approval_id':a.approval_id,
            'request_approval_id':p.request_approval.approval_id,'response_approval_id':p.approval_id,
            'synthetic_receipt_id':r.receipt_id,'project':r.project_id,'conversation':r.conversation_id,
            'revision':r.revision,'draft_sha256':r.draft_sha256,'request_sha256':r.request_sha256,
            'prompt_sha256':r.prompt_sha256,'source_sha256':r.source_sha256,'response_sha256':r.response_sha256,
            'fixture_declared_usage':[1,r.declared_prompt_tokens+r.declared_output_tokens],
            'pure_witness':{'expression':'2+2','unit':'1','result':4.0},
            'fixture_now':a.fixture_now,'limits':LIMITS,'simulate_uncertain':a.simulate_uncertain}
    if hybrid:
        data.update(query_sha256=r.query_sha256,memory_prompt_sha256=r.memory_prompt_sha256,
                    proof_packet_sha256=r.proof_packet_sha256,selection_projection_sha256=r.selection_projection_sha256,
                    request_version=request.VERSION_HYBRID,
                    response_version=response.VERSION_HYBRID)
    return data


def _shape(a,selection,query,mode,*,hybrid=False):
    approval_type,version,resp_type,binding_type=((HybridLedgerApproval,VERSION_HYBRID,response.HybridResponseApproval,HybridLedgerBinding)
        if hybrid else (LedgerApproval,VERSION,response.ResponseApproval,LedgerBinding))
    _need(type(a) is approval_type and type(a.version) is str and a.version==version
          and mh.hexvalue(a.approval_id,32) and mh.hexvalue(a.synthetic_mission_id,32)
          and type(a.expires_ns) is int and time.monotonic_ns()<a.expires_ns<=time.monotonic_ns()+120_000_000_000
          and isinstance(a.response_issuer,response.ResponseAuthority) and type(a.response_approval) is resp_type
          and type(a.ledger) is binding_type and type(a.fixture_now) is int and 0<=a.fixture_now<=2**53-61
          and mh.hexvalue(a.expected_binding_sha256,64) and a.confirmed is True and a.enabled is True and a.stop is False
          and type(a.simulate_uncertain) is bool)
    p=a.response_approval
    response._shape(p,selection,query,mode,hybrid=hybrid)
    v1=p.request_approval.v1_run.binding.approval
    _need(p.verify_arithmetic is True and a.expires_ns<=p.expires_ns
          and len({a.approval_id,a.synthetic_mission_id,v1.claim.mission_id,p.approval_id,
                   p.request_approval.approval_id,p.receipt.receipt_id})==6
          and _sha(_canonical(_binding_data(a,hybrid=hybrid)).encode('ascii'))==a.expected_binding_sha256)
    if hybrid:
        req=p.request_approval;c=req.context_approval;mem=c.context_approval;b=mem.base_approval
        _need(not {a.approval_id,a.synthetic_mission_id} & {req.v1_run.consent_id,v1.consent_id,v1.claim.approval_id,
              c.approval_id,c.proof_approval.approval_id,mem.approval_id,mem.turn_id,b.approval_id,
              mem.lexical_approval.approval_id,mem.semantic_approval.approval_id,b.bundle_approval.approval_id,b.permit.approval_id})


def _current(issuer,a,selection,query,mode,*,hybrid=False):
    _shape(a,selection,query,mode,hybrid=hybrid)
    if hybrid:
        actors=(issuer,a.response_issuer,*response._hybrid_actors(a.response_approval))
        _need(len({id(actor) for actor in actors})==len(actors))
    p=a.response_approval
    _need(isinstance(issuer,LedgerAuthority) and len({id(x) for x in
          (issuer,a.response_issuer,p.request_issuer,p.request_approval.context_issuer,p.request_approval.v1_owner)})==5
          and issuer.approved_ledger() is a)
    o=issuer.observe_ledger()
    _need(type(o) is type(a) and o is not a and o==a
          and all(getattr(o,k) is getattr(a,k) for k in ('response_issuer','response_approval','ledger'))
          and issuer.approved_ledger() is a)
    stores=response._current(a.response_issuer,p,selection,query,mode,hybrid=hybrid)
    _need(issuer.approved_ledger() is a and not pm.authority._STOP.is_set())
    return stores


def _source_snapshot(a,selection,query,stores,*,hybrid=False):
    run,ctx,profile,boundary=stores
    p=a.response_approval.request_approval
    proof=p.context_approval
    b=proof.context_approval.base_approval
    _need(pm._boundary_bound(boundary)
          and set(pm._project_check(ctx,b.permit))==set(proof.context_approval.lexical_approval.registered_projects)
          and goal._read(ctx,selection)==LOCAL_TURN_GOAL)
    factual=memory_context._factual_snapshot(proof.context_approval,query)
    verified=proof_context._proof_snapshot(proof)
    if hybrid:
        # The response was validated against exact source bytes. Independently
        # reproject current selected facts and proof now, before taking the
        # accounting baseline; a changed-but-valid decision cannot be reused.
        merged=memory_context._merge_hybrid(factual[2],factual[3],'project:'+selection.project_id,query)
        advisory=proof_context._projection(proof,verified[2])
        _need(response._projection_sha(merged,asdict(advisory))==a.response_approval.receipt.selection_projection_sha256)
    _need(pm._file_pin(pm._memory_path(profile,b.permit.identity),b.permit.identity)==b.permit.memory_file_sha256
          and pm._hash(pm.host._anchor_bytes(ctx._lease.db))==b.permit.project_anchor_sha256
          and not pm.authority._STOP.is_set() and not ctx._lease.integrity.metadata_stop_observed()
          and not run._lease.integrity.metadata_stop_observed() and not pm.stop_signal.requested(profile/'workspace'))
    return factual,verified


def _fence(issuer,a,selection,query,mode,stores,source,ready,transaction,*,hybrid=False):
    ledger_before=_snapshot(a.ledger,transaction,hybrid=hybrid)
    fresh=_current(issuer,a,selection,query,mode,hybrid=hybrid)
    request._same(fresh,stores)
    _need(request._ready(a.response_approval.request_approval,stores[0])==ready
          and _source_snapshot(a,selection,query,stores,hybrid=hybrid)==source
          and _snapshot(a.ledger,transaction,hybrid=hybrid)==ledger_before)


def _requests(a,*,hybrid=False):
    b=_binding_data(a,hybrid=hybrid)
    refs={'fixture_binding_sha256':a.expected_binding_sha256,
          'request_sha256':b['request_sha256'],'response_sha256':b['response_sha256'],
          'source_sha256':b['source_sha256']}
    if hybrid:
        refs.update(query_sha256=b['query_sha256'],memory_prompt_sha256=b['memory_prompt_sha256'],
                    proof_packet_sha256=b['proof_packet_sha256'],selection_projection_sha256=b['selection_projection_sha256'],
                    request_version=b['request_version'],
                    response_version=b['response_version'])
    director=ExecutionRequest.create(a.synthetic_mission_id,'director',
                dict(refs,prompt_sha256=b['prompt_sha256'],origin='SYNTHETIC_NOT_SENT'),
                destination='local',data_class='LOCAL',calls=1,tokens=LIMITS[2],seconds=30)
    arithmetic=ExecutionRequest.create(a.synthetic_mission_id,'calculate',
                dict(refs,expression='2+2',unit='1',origin='PURE_WITNESS_ACCOUNTING_ONLY'),
                data_class='LOCAL',calls=0,tokens=0,seconds=5)
    return director,arithmetic


def _check_row(row,lease,req,state,observed,cleanup,now):
    _need(row==(lease.execution_id,req.mission_id,POLICY.identity,req.fingerprint,req.binding,
               req.action,req.destination,req.calls,req.tokens,req.seconds,lease.expires_at,
               float(now+req.seconds),None,None,None,0,state,cleanup,*observed))


def _receipt_value(a,terminal,rows,*,hybrid=False):
    return {'binding':_binding_data(a,hybrid=hybrid),'binding_sha256':a.expected_binding_sha256,
          'terminal':terminal,'synthetic_only':True,'transport_started':False,
          'operational_authority':False,'executions':[
              {'id':r[0],'fingerprint':r[3],'binding':r[4],'action':r[5],'state':r[16],
               'reserved_calls':r[7],'reserved_tokens':r[8],
               'fixture_observed_calls':r[18],'fixture_observed_tokens':r[19]} for r in rows]}
def _receipt(a,terminal,rows,*,hybrid=False):
    raw=_canonical(_receipt_value(a,terminal,rows,hybrid=hybrid))
    _need(0<len(raw)<=MAX_RECEIPT_BYTES)
    return raw,_sha(raw.encode('ascii'))


def run_ledger(issuer,approval,selection,query,query_vector,k,raw_catalog,cards,budget,*,mode='P'):
    """Frozen V2 synthetic lifecycle transaction."""
    return _run(issuer,approval,selection,query,query_vector,k,raw_catalog,cards,budget,mode=mode,hybrid=False)


def run_hybrid_ledger(issuer,approval,selection,query,query_vector,k,raw_catalog,cards,budget,*,mode='P'):
    """Explicit V3 synthetic lifecycle, distinct receipt, no real effect."""
    return _run(issuer,approval,selection,query,query_vector,k,raw_catalog,cards,budget,mode=mode,hybrid=True)


def _run(issuer,approval,selection,query,query_vector,k,raw_catalog,cards,budget,*,mode,hybrid):
    db=None;baseline=None;began=False;committed=False
    result_type,hold,rolled,uncertain,table=((HybridSyntheticLedgerResult,HYBRID_HOLD,HYBRID_ROLLED_BACK,HYBRID_UNCERTAIN,
        'v3_hybrid_fixture_receipt') if hybrid else (SyntheticLedgerResult,HOLD,ROLLED_BACK,UNCERTAIN,'v2_fixture_receipt'))
    try:
        a=approval
        _shape(a,selection,query,mode,hybrid=hybrid)
        p=a.response_approval.request_approval
        b=p.context_approval.context_approval.base_approval
        base._input_pins(b,selection,query,query_vector,k,raw_catalog,cards,budget,mode,v2=True)
        stores=_current(issuer,a,selection,query,mode,hybrid=hybrid)
        ready=request._ready(p,stores[0])
        baseline=_snapshot(a.ledger,False,hybrid=hybrid)
        _need(_empty(baseline) and issuer.claim_ledger(a) is True and a.ledger.claim())
        validate=response.validate_hybrid_response if hybrid else response.validate_response
        response_type=response.ValidatedHybridResponse if hybrid else response.ValidatedResponse
        result=validate(a.response_issuer,a.response_approval,selection,query,
                                         query_vector,k,raw_catalog,cards,budget,mode=mode)
        r=a.response_approval.receipt
        _need(type(result) is response_type and result.status=='SYNTHETIC_RESPONSE_VALIDATED_NOT_SENT'
              and result.transport_started is False and result.operational_authority is False
              and result.billing_inference is False and result.response_origin==response.ORIGIN
              and result.request_sha256==r.request_sha256 and result.response_sha256==r.response_sha256
              and result.source_sha256==r.source_sha256
              and result.fixture_prompt_tokens==r.declared_prompt_tokens
              and result.fixture_output_tokens==r.declared_output_tokens
              and result.suggestion==response.ArithmeticSuggestion()
              and type(result.arithmetic_result) is float and result.arithmetic_result==4.0 and result.arithmetic_verification=='PURE_ARITHMETIC_ONLY_NO_ACTION')
        if hybrid:
            _need(result.version==response.VERSION_HYBRID and result.query_sha256==r.query_sha256
                  and result.memory_prompt_sha256==r.memory_prompt_sha256
                  and result.proof_packet_sha256==r.proof_packet_sha256
                  and result.selection_projection_sha256==r.selection_projection_sha256
                  and result.actual_token_count=='UNKNOWN'
                  and result.runtime_admission=='NOT_AUTHORIZED_NEW_PROTECTED_POLICY_REQUIRED'
                  and result.runtime_requirements==request.RUNTIME_REQUIREMENTS_HYBRID)
        source=_source_snapshot(a,selection,query,stores,hybrid=hybrid)
        _fence(issuer,a,selection,query,mode,stores,source,ready,False,hybrid=hybrid)
        _need(_snapshot(a.ledger,False,hybrid=hybrid)==baseline)
        db=a.ledger.connection
        db.execute('BEGIN IMMEDIATE');began=True
        control=SecurityControl.in_transaction(db,clock=lambda:a.fixture_now)
        def fence():
            _fence(issuer,a,selection,query,mode,stores,source,ready,True,hybrid=hybrid)
        control.register_grant(MissionGrant(a.synthetic_mission_id,frozenset({'director','calculate'}),
                  frozenset({'local'}),*LIMITS,a.fixture_now+LIMITS[3],frozenset()))
        director,arithmetic=_requests(a,hybrid=hybrid)
        fence()
        first=control.reserve(director,ttl=5)
        fence()
        _need(control.dispatch(first,director)==first.execution_id)
        fence()
        usage=(1,r.declared_prompt_tokens+r.declared_output_tokens)
        outcome=ExecutionOutcome('succeeded',not a.simulate_uncertain,a.simulate_uncertain,*usage)
        state=control.finalize(first.execution_id,outcome)
        _need(state==('uncertain' if a.simulate_uncertain else 'succeeded'))
        second=None
        if not a.simulate_uncertain:
            fence()
            second=control.reserve(arithmetic,ttl=5)
            fence()
            _need(control.dispatch(second,arithmetic)==second.execution_id)
            fence()
            _need(control.finalize(second.execution_id,ExecutionOutcome('succeeded',True,False,0,0))=='succeeded')
        fence()
        _need(control.revoke_mission(a.synthetic_mission_id)==())
        snapshot=_snapshot(a.ledger,True,hybrid=hybrid)
        _need(snapshot[0]==baseline[0] and snapshot[1]==((a.synthetic_mission_id,POLICY.identity,1,
              '["calculate","director"]','["local"]','[]',*LIMITS,float(a.fixture_now+LIMITS[3]),'[]'),)
              and not snapshot[3] and not snapshot[4] and len(snapshot[2])==(1 if second is None else 2))
        _check_row(snapshot[2][0],first,director,state,usage,int(not a.simulate_uncertain),a.fixture_now)
        if second is not None:_check_row(snapshot[2][1],second,arithmetic,'succeeded',(0,0),1,a.fixture_now)
        raw,digest=_receipt(a,state,snapshot[2],hybrid=hybrid)
        _need(raw==_canonical(_receipt_value(a,state,snapshot[2],hybrid=hybrid)) and _sha(raw.encode('ascii'))==digest)
        db.execute(f'INSERT INTO main.{table} VALUES (1,?,?,?)',(a.expected_binding_sha256,digest,raw))
        expected=(*snapshot[:4],((1,a.expected_binding_sha256,digest,raw),))
        _need(_snapshot(a.ledger,True,hybrid=hybrid)==expected)
        fence()
        base._input_pins(b,selection,query,query_vector,k,raw_catalog,cards,budget,mode,v2=True)
        _need(_snapshot(a.ledger,True,hybrid=hybrid)==expected)
        db.commit();committed=True
        _need(_snapshot(a.ledger,False,hybrid=hybrid)==expected and not pm.authority._STOP.is_set())
        return result_type('UNCERTAIN_SYNTHETIC_ACCOUNTING' if a.simulate_uncertain else 'SYNTHETIC_LEDGER_VERIFIED',
                                     digest,a.expected_binding_sha256,None if a.simulate_uncertain else 4.0,1,LIMITS[2])
    except Exception:
        if began and not committed:
            # If a cooperating owner broke transaction ownership by committing,
            # exact rollback cannot be proved. Report UNCERTAIN, leave this
            # one-shot disposable ledger unavailable for any replay/recovery.
            try:
                if db is not None and db.in_transaction:db.rollback()
                if _snapshot(approval.ledger,False,hybrid=hybrid)==baseline:return rolled
            except Exception:
                pass
            return uncertain
        return uncertain if committed else hold
