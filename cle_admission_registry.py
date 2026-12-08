"""Trusted, anchored registry for CLE admission. No runtime/model entrypoint.

These helpers require the existing common-authority transaction. Registration
is an explicit operator mutation, not evidence validity or mode activation.
The Learning SQLite schema is not changed.
"""
from __future__ import annotations
from dataclasses import asdict
import json
from pathlib import Path
import time

import cle_budget as b

CHECKS={'admit':1,'validate':2,'applicability':2,'ingest':0,'retrieve':2,'consume_recheck':2}
STAGES={
    'ingest':(),
    'admit':('admit','resolve','verify','verified','commit_admission'),
    'validate':('validate','resolve','verify','verified','eligible','evaluate_gate','promote','commit_promotion'),
    'applicability':('resolve','verify','verified','eligible','evaluate_gate','reuse','return_eligible'),
    'revoke':('revoke','commit_revocation'),
    'retrieve':('retrieve','resolve','verify','verified','eligible','evaluate_gate','reuse','return_eligible'),
    'consume_recheck':('consume_recheck','resolve','verify','verified','eligible','evaluate_gate','reuse','return_eligible'),
}


def scope(context):
    from learning_core.authorized import AdmissionContext
    from learning_core.contract import identifier
    if type(context) is not AdmissionContext or context.mode not in ('SHADOW','ACTIVE') or context.operation not in STAGES:
        b.deny('cle_admission_context_denied')
    exact=context.operation in ('retrieve','consume_recheck')
    if exact:
        if context.mode!='ACTIVE' or type(context.limit) is not int or context.limit!=1:b.deny('cle_admission_context_denied')
    elif context.limit is not None:b.deny('cle_admission_context_denied')
    if context.mode=='ACTIVE' and context.operation=='applicability':b.deny('cle_admission_context_denied')
    for value in (context.baseline_id,context.budget_id):identifier(value)
    if type(context.store_path) is not str or not Path(context.store_path).is_absolute():b.deny('cle_admission_store_denied')
    return b.canonical({k:getattr(context,k) for k in ('mode','baseline_id','budget_id','store_path')})


def operation_binding(context,handle,invocation=None):
    from learning_core.authorized import validate_handle
    scope(context)
    if context.operation=='ingest':
        if handle is not None:b.deny('cle_admission_context_denied')
    else:validate_handle(handle)
    value={'context':asdict(context),'handle':handle}
    if invocation is not None:
        if type(invocation) is not str or not b.HEX64.fullmatch(invocation):b.deny('cle_admission_invocation_denied')
        value['invocation']=invocation
    return b.digest(value)


def operator_check(db, owner, now):
    from security_control import POLICY
    b.require_transaction(db)
    ctl=db.execute('SELECT policy,stopped FROM control WHERE singleton=1').fetchone()
    slot=db.execute('SELECT owner,kind FROM execution_activity').fetchone()
    grant=db.execute('SELECT policy,revoked,deadline FROM grants WHERE mission=?',(owner,)).fetchone()
    if (ctl is None or tuple(ctl)!=(POLICY.identity,0) or slot is None or tuple(slot)!=(owner,'operator')
            or grant is None or tuple(grant[:2])!=(POLICY.identity,0) or now>=grant[2]):
        b.deny('cle_registry_operator_denied')


def register(db,owner,context,request,claim_json,material,now):
    """Only called after host verifies exact current source and classification."""
    from learning_evidence_adapter import _request_valid
    from learning_core import contract,policy
    b.require_transaction(db);operator_check(db,owner,now)
    if context.operation!='admit':b.deny('cle_admission_context_denied')
    if not b.installed(db):b.deny('cle_global_envelope_required')
    _request_valid(request)
    claim=json.loads(claim_json)
    contract.check_safe(claim)
    if contract.canonical(claim)!=claim_json or not (spec:=policy.reference_spec(claim)) or not spec[4](claim):
        b.deny('cle_registry_claim_denied')
    if len(claim_json.encode('utf8'))>4096:b.deny('cle_registry_claim_limit')
    raw=b.canonical(asdict(request));sc=scope(context)
    proof=b.digest([request.source_id,request.experience_id,request.experience_revision,asdict(request.evidence),contract.digest(claim)])
    handle='obs-ref:'+proof
    prior=db.execute('SELECT proof,mission,scope,request,claim,material,revoked FROM cle_observation WHERE handle=?',(handle,)).fetchone()
    expected=(proof,request.mission_id,sc,raw,claim_json,b.canonical(material))
    if prior is not None:
        if tuple(prior[:6])!=expected or prior[6]:b.deny('cle_registry_binding_conflict')
        return handle
    db.execute('INSERT INTO cle_observation(handle,proof,mission,scope,request,claim,material) VALUES(?,?,?,?,?,?,?)',(handle,*expected))
    return handle


def lookup(db,context,handle,*,administrative=False):
    from learning_core.authorized import validate_handle
    from learning_evidence_adapter import EvidenceRequest,EvidenceRef,_request_valid
    from learning_core import contract
    validate_handle(handle);sc=scope(context)
    if not b.installed(db):b.deny('cle_global_envelope_required')
    row=db.execute('SELECT proof,mission,scope,request,claim,material,revoked,propagation_pending FROM cle_observation WHERE handle=?',(handle,)).fetchone()
    if row is None or row[2]!=sc or bool(row[6])!=administrative:b.deny('cle_registry_unavailable')
    data=json.loads(row[3]);ref=EvidenceRef(**data.pop('evidence'));req=EvidenceRequest(**data,evidence=ref)
    _request_valid(req)
    claim=json.loads(row[4]);contract.check_safe(claim)
    proof=b.digest([req.source_id,req.experience_id,req.experience_revision,asdict(req.evidence),contract.digest(claim)])
    if (handle!='obs-ref:'+proof or row[0]!=proof or row[1]!=req.mission_id or b.canonical(asdict(req))!=row[3] or contract.canonical(claim)!=row[4]):
        b.deny('cle_registry_integrity')
    if not administrative:
        from security_control import POLICY
        grant=db.execute('SELECT policy,revoked FROM grants WHERE mission=?',(req.mission_id,)).fetchone()
        if grant is None or tuple(grant)!=(POLICY.identity,0):b.deny('cle_registry_source_revoked')
    material=json.loads(row[5])
    if b.canonical(material)!=row[5]:b.deny('cle_registry_integrity')
    return req,row[4],material


def tombstone(db,owner,context,handle,now):
    """Separate administrative authority; no learning charge or Core access."""
    b.require_transaction(db);operator_check(db,owner,now)
    from learning_core.authorized import validate_handle
    validate_handle(handle)
    row=db.execute('SELECT scope,revoked FROM cle_observation WHERE handle=?',(handle,)).fetchone()
    if row is None or row[0]!=scope(context):b.deny('cle_registry_unavailable')
    if not row[1]:
        db.execute('UPDATE cle_observation SET revoked=1,propagation_pending=1 WHERE handle=?',(handle,))


def reserve(db,owner,context,handle,binding,requested,now,*,invocation=None):
    """One precharge per invocation; never a bearer-handle authorization."""
    from security_control import POLICY
    import uuid
    b.require_transaction(db)
    if b.unresolved(db):b.deny('cle_reconciliation_required')
    if context.operation not in CHECKS or binding!=operation_binding(context,handle,invocation):b.deny('cle_admission_context_denied')
    if context.mode=='ACTIVE':
        import cle_active_profile as active
        import learning_host as host
        import execution_authority as authority
        paths=host._runtime()[3]
        def guard():
            if authority.is_stopped():b.deny('cle_active_stopped')
        active.verify(db,paths,json.loads(scope(context)),guard)
        if context.operation in ('retrieve','consume_recheck') and invocation is None:b.deny('cle_active_exact_context_denied')
    if context.operation!='ingest':lookup(db,context,handle)
    elif context.mode=='SHADOW':
        import cle_shadow_profile as profile
        if profile.load(db)['scope']!=json.loads(scope(context)):b.deny('cle_shadow_scope_changed')
    req=b.amounts(requested)
    slot=db.execute('SELECT owner,kind FROM execution_activity').fetchone()
    ctl=db.execute('SELECT policy,stopped FROM control WHERE singleton=1').fetchone()
    grant=db.execute('SELECT policy,revoked,deadline FROM grants WHERE mission=?',(owner,)).fetchone()
    kind='operator' if context.mode=='ACTIVE' and context.operation=='consume_recheck' else 'shadow'
    if (slot is None or tuple(slot)!=(owner,kind) or ctl is None or tuple(ctl)!=(POLICY.identity,0)
            or grant is None or tuple(grant[:2])!=(POLICY.identity,0) or now+req['milliseconds']/1000>grant[2]
            or req['actions']!=1 or req['checks']!=CHECKS[context.operation] or any(req[k] for k in ('calls','tokens','cost_micros'))):
        b.deny('cle_admission_reservation_denied')
    ident=uuid.uuid4().hex
    b.reserve(db,ident,'learning',req,now)
    db.execute("INSERT INTO cle_operation VALUES(?,?,? ,?,'RESERVED',NULL,NULL)",(ident,owner,'evidence',binding))
    return ident
