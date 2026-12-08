"""Host-side proposed AuthorityPort for Worker I's cle-evidence/1.0.

No dependency on Worker I at import time. No issuance of evidence sessions in
CLE-I2/I4: construction/consumption require a pre-admitted exact evidence
operation in the COMMON ledger. No Core admission or epistemic gate here.
"""
from __future__ import annotations
from contextlib import contextmanager, nullcontext
import hashlib
import json
import math
from pathlib import Path
import re
import time

import cle_budget as budget

OPS=frozenset({'experience_metadata','evidence_metadata','mission_terminal','read_result',
               'evaluate_reference','issue_attestation','admit_attestation','consume_attestation'})
NO_REF=frozenset({'experience_metadata','mission_terminal'})
MAX_BYTES=4096


def _deny(reason):budget.deny(reason)


def _event(db, seq):
    row=db.execute('SELECT mission,created,kind,payload FROM agent_events WHERE seq=?',(seq,)).fetchone()
    if row is None:_deny('cle_terminal_event_missing')
    return row


def _receipt_row(db, source, mid, eid, kind):
    from security_control import POLICY
    r=db.execute('SELECT execution_id,event_seq,event_digest,source,kind,closure_seq,closure_digest FROM cle_action_receipt WHERE action_id=? AND mission=?',(eid,mid)).fetchone()
    if r is None or tuple(r[3:5])!=(source,kind):
        _deny('cle_action_receipt_missing')
    execution,seq,expected,_,_,closure_seq,closure_digest=tuple(r)
    ledger=db.execute('SELECT mission,policy,action,state,cleanup FROM executions WHERE id=?',(execution,)).fetchone()
    charge=db.execute('SELECT domain FROM cle_charge WHERE id=?',(execution,)).fetchone()
    if ledger is None or tuple(ledger)!=(mid,POLICY.identity,kind,'succeeded',1) or charge is None or charge[0]!='execution':
        _deny('cle_action_receipt_invalid')
    event=_event(db,seq)
    if event[0]!=mid or event[2]!='action_finished' or budget.event_digest(seq,event)!=expected:
        _deny('cle_terminal_event_changed')
    p=json.loads(event[3])
    if p.get('id')!=eid or p.get('kind')!=kind or p.get('journal',{}).get('operational_status')!='succeeded':
        _deny('cle_action_receipt_invalid')
    return seq,p,closure_seq,closure_digest


def terminal_material(db, exp, source, mid, eid):
    """Derive closure ONLY from anchored operational receipts + committed state.

    This is not a truth/eligibility decision. Existing historical events without
    these exact links are deliberately not upgraded or backfilled.
    Caller must already hold the live authority transaction and slot.
    """
    from security_control import POLICY
    if exp.get('mission_id')!=mid or exp.get('action_id')!=eid or exp.get('output_evidence_id')!=eid or exp.get('action_kind')!='calculate' or exp.get('operational_status')!='succeeded':
        _deny('cle_experience_binding_invalid')
    g=db.execute('SELECT policy,revoked FROM grants WHERE mission=?',(mid,)).fetchone()
    m=db.execute('SELECT payload FROM agent_missions WHERE id=?',(mid,)).fetchone()
    if g is None or tuple(g)!=(POLICY.identity,0) or m is None:
        _deny('cle_source_grant_revoked_or_missing')
    m=json.loads(m[0]);state=m.get('status')
    if m.get('id')!=mid or m.get('security_granted') is not True or state not in ('completed','completed_unreviewed') or m.get('inflight') is not None or m.get('pause_requested') is not False:
        _deny('cle_mission_not_closed')
    if db.execute("SELECT 1 FROM executions WHERE mission=? AND state IN ('reserved','started','cancel_requested','uncertain') LIMIT 1",(mid,)).fetchone():
        _deny('cle_mission_effect_uncertain')
    seq,action,cl,cd=_receipt_row(db,source,mid,eid,'calculate')
    if seq!=exp.get('terminal_event_seq') or cl is not None or cd is not None:
        _deny('cle_experience_terminal_mismatch')
    record=action.get('journal',{})
    if record.get('started_event_seq')!=exp.get('started_event_seq') or record.get('evidence_id')!=eid:
        _deny('cle_experience_terminal_mismatch')
    finishes=db.execute("SELECT action_id FROM cle_action_receipt WHERE mission=? AND source=? AND kind='finish'",(mid,source)).fetchall()
    if len(finishes)!=1:_deny('cle_mission_closure_missing')
    finish_seq,finish,closure_seq,closure_digest=_receipt_row(db,source,mid,finishes[0][0],'finish')
    if type(closure_seq) is not int or not seq<finish_seq<closure_seq or finish.get('status')!=state:
        _deny('cle_mission_closure_invalid')
    closure=_event(db,closure_seq)
    if closure[0]!=mid or closure[2]!=state or budget.event_digest(closure_seq,closure)!=closure_digest:
        _deny('cle_mission_closure_changed')
    # No later terminal transition or action. Usage corrections are handled
    # by the real reader's exact/current revision checks, not inferred here.
    if db.execute("SELECT 1 FROM agent_events WHERE mission=? AND seq>? AND kind IN ('started','running','planning','completed','completed_unreviewed','interrupted','paused','inconclusive','budget_exhausted','action_started','action_finished','uncertain') LIMIT 1",(mid,closure_seq)).fetchone():
        _deny('cle_mission_closure_superseded')
    items=[x for x in m.get('evidence',[]) if x.get('id')==eid and x.get('kind')=='calculate']
    if len(items)!=1:_deny('cle_artifact_manifest_unavailable')
    path='steps/'+eid+'/result.txt'
    rows=[r for r in items[0].get('files',[]) if r.get('path')==path]
    if len(rows)!=1:_deny('cle_artifact_manifest_unavailable')
    row=rows[0];sha,size=row.get('sha256'),row.get('bytes')
    if (not isinstance(sha,str) or not budget.HEX64.fullmatch(sha) or type(size) is not int or not 0<size<=MAX_BYTES
            or sum(r=={'sha256':sha,'bytes':size} for r in exp.get('artifact_digests',[]))!=1
            or sum(r=={'sha256':sha,'bytes':size} for r in record.get('artifact_digests',[]))!=1
            or items[0].get('evidence_metadata',{}).get('integrity_digest')!='sha256:'+sha):
        _deny('cle_artifact_manifest_mismatch')
    return {'terminal_event_seq':closure_seq,'terminal_event_digest':closure_digest,'operational_status':state,
            'path':path,'sha256':sha,'bytes':size}


def _classified_calculation(raw):
    """Content class only. Do not recalculate or validate the claim here."""
    import export_guard
    export_guard.checked_bytes(raw)
    if type(raw) is not bytes or not 0<len(raw)<=MAX_BYTES:_deny('cle_content_class_denied')
    def pairs(xs):
        result={}
        for k,v in xs:
            if k in result:_deny('cle_content_class_denied')
            result[k]=v
        return result
    def reject(_):_deny('cle_content_class_denied')
    obj=json.loads(raw.decode('utf-8'),object_pairs_hook=pairs,parse_constant=reject)
    if (type(obj) is not dict or set(obj)!={'expression','value','unit_label','limitation'}
            or not isinstance(obj['expression'],str) or not re.fullmatch(r'\s*[+-]?[0-9]{1,13}\s*[+*/-]\s*[+-]?[0-9]{1,13}\s*',obj['expression'],re.ASCII)
            or type(obj['value']) not in (int,float) or not math.isfinite(obj['value'])
            or obj['unit_label'] not in ('1','mA')
            or obj['limitation']!='Numeric inputs and unit label supplied by agent; dimensional validity not checked.'):
        _deny('cle_content_class_denied')
    return raw


def material_identity(exp,mat,meta):
    from learning_core import contract
    from learning_evidence_adapter import _policy_identity
    return {'experience_digest':exp['integrity_digest'],'metadata_digest':contract.digest(meta),
            'closure':{k:mat[k] for k in ('terminal_event_seq','terminal_event_digest','operational_status','sha256','bytes')},
            'policy':list(_policy_identity())}


class EvidenceAuthorityPort:
    """The trusted constructor is for the future reconciled SHADOW host only.

    The expected binding must already be bound to a persistent evidence lease,
    exact local classification and budget. No such lease is issued in I2/I4.
    Worker I owns verification, attestation and Core admission. This port owns
    only the operational authorization and access boundary.
    """
    def __init__(self, session, expected_binding, *, fence_db=None, fence_guard=None, expected_material=None):
        self._session=session
        self._binding=expected_binding
        self._fence_db=fence_db
        self._fence_guard=fence_guard
        self._expected_material=expected_material
        if (fence_db is None)!=(fence_guard is None):_deny('cle_evidence_fence_invalid')

    @contextmanager
    def _transaction(self,binding,operation,reference=None):
        import execution_authority as authority
        import engine
        import storage_paths
        import profile_guard
        from security_control import SecurityControl,LAUNCH_GATE
        from learning_evidence_adapter import Binding,EvidenceRef,INTERFACE_VERSION
        from learning_core import policy,contract
        from experience_journal import ExperienceReader
        s=self._session
        if (type(binding) is not Binding or binding!=self._binding or operation not in OPS or
                s.purpose!='evidence' or binding.lease_id!=s.id or (self._fence_db is None and binding.digest!=s.binding) or
                binding.interface_version!=INTERFACE_VERSION or authority.is_stopped()):
            _deny('cle_evidence_authority_denied')
        req=binding.request
        if (not isinstance(req.source_id,str) or not budget.HEX32.fullmatch(req.source_id)
                or not isinstance(req.mission_id,str) or not budget.HEX32.fullmatch(req.mission_id)
                or type(req.evidence) is not EvidenceRef or not budget.HEX32.fullmatch(req.evidence.id)
                or type(req.evidence.revision) is not int or req.evidence.revision!=1
                or type(req.experience_revision) is not int or req.experience_revision<1):
            _deny('cle_evidence_binding_invalid')
        if (operation in NO_REF and reference is not None or operation not in NO_REF and reference!=req.evidence):
            _deny('cle_evidence_reference_denied')
        if (binding.policy_id,binding.policy_version,binding.evaluator_digest,binding.validator_version)!=policy.POLICY or hashlib.sha256(Path(policy.__file__).read_bytes()).hexdigest()!=binding.evaluator_digest:
            _deny('cle_evidence_policy_changed')
        claim=json.loads(binding.claim_json)
        if contract.canonical(claim)!=binding.claim_json or contract.digest(claim)!=binding.claim_digest:_deny('cle_claim_binding_invalid')
        paths=storage_paths.session_paths()
        profile_guard.acquire(paths.profile);profile_guard.acquire(paths.workspace)
        if (paths.profile,paths.workspace)!=(s.profile,s.workspace):_deny('cle_profile_changed')
        if self._fence_db is not None:
            if operation not in OPS-{'admit_attestation','consume_attestation'}:_deny('cle_evidence_use_denied')
            self._fence_guard()
        with (LAUNCH_GATE if self._fence_db is None else nullcontext()),(engine.conn() if self._fence_db is None else nullcontext(self._fence_db)) as db:
            if self._fence_db is None:
                db.execute('BEGIN IMMEDIATE');SecurityControl.in_transaction(db)
            elif not db.in_transaction:
                _deny('cle_evidence_fence_lost')
            amount=s._check(db)
            if amount['checks']<1 or amount['calls'] or amount['tokens'] or amount['cost_micros']:_deny('cle_evidence_budget_denied')
            # Exact current revision, source and mission. Never caller data.
            reader=ExperienceReader(s.workspace/'studio.sqlite')
            if reader.source_id!=req.source_id:_deny('cle_source_changed')
            exp=reader.get_experience(req.experience_id,revision=req.experience_revision)
            latest=reader.get_experience(req.experience_id,revision=None)
            if exp is None or latest is None or exp!=latest or exp.get('mission_id')!=req.mission_id or exp.get('output_evidence_id')!=req.evidence.id:
                _deny('cle_experience_revision_changed')
            contract.validate_experience(exp,req.source_id)
            import export_guard
            export_guard.checked_record(exp)
            material=terminal_material(db,exp,req.source_id,req.mission_id,req.evidence.id)
            meta=reader.get_evidence(req.evidence.id,revision=1)
            if meta is None:_deny('cle_evidence_unavailable')
            contract.validate_evidence(meta)
            export_guard.checked_record(meta)
            if meta.get('access_class')!='metadata_only' or meta.get('integrity_digest')!='sha256:'+material['sha256']:
                _deny('cle_evidence_classification_denied')
            if self._expected_material is not None and material_identity(exp,material,meta)!=self._expected_material:
                _deny('cle_registry_proof_changed')
            yield db,exp,material,meta
            # Serialized revocation/commit boundary, not a boolean idle check.
            s._check(db)

    def check(self,binding,operation,reference=None):
        from learning_evidence_adapter import AuthorityDecision
        import execution_authority as authority
        try:
            with self._transaction(binding,operation,reference):pass
            return AuthorityDecision.ALLOW
        except Exception:
            try:
                if authority.is_stopped():return AuthorityDecision.REVOKED
                # Explicit live grant revocation must also be surfaced.
                if self._fence_db is None and not authority.control().grant_exists(self._session.owner):return AuthorityDecision.REVOKED
            except Exception:return AuthorityDecision.REVOKED
            return AuthorityDecision.DENY

    def terminal_receipt(self,binding):
        from learning_evidence_adapter import TerminalReceipt
        try:
            with self._transaction(binding,'mission_terminal') as (_,exp,mat,_meta):
                return TerminalReceipt(binding.digest,binding.request.source_id,binding.request.mission_id,exp['integrity_digest'],mat['terminal_event_seq'],mat['terminal_event_digest'],mat['operational_status'])
        except Exception:return None

    def _read(self,binding,mat):
        import safe_artifacts
        # No path argument from adapter or model. The exact manifest row is
        # matched to the original journal/receipt, and read_snapshot pins it.
        root=self._session.workspace/'autonomous'/binding.request.mission_id
        raw=safe_artifacts.read_snapshot(root,mat['path'],MAX_BYTES,digest=mat['sha256'],size=mat['bytes'])
        return _classified_calculation(raw)

    def read_result(self,binding,expected_digest,expected_size):
        try:
            with self._transaction(binding,'read_result',binding.request.evidence) as (_,exp,mat,_meta):
                if (expected_digest,expected_size)!=(mat['sha256'],mat['bytes']) or type(expected_size) is not int:
                    _deny('cle_artifact_binding_invalid')
                return self._read(binding,mat)
        except Exception:return None

    def recheck_for_use(self,binding,attestation,*,phase):
        """Proposed admission/consumption revalidation, NOT admission API.

        Only trusted reconciled host code can call. Reverify receipt, raw bytes,
        exact revision, authority and attestation binding. The eventual Core
        commit protocol is NOT implemented here; no effects authorized today.
        """
        from dataclasses import asdict
        from learning_evidence_adapter import Attestation,TerminalReceipt
        from learning_core import contract
        if phase not in ('admission','consumption') or type(attestation) is not Attestation:_deny('cle_use_denied')
        op='admit_attestation' if phase=='admission' else 'consume_attestation'
        with self._transaction(binding,op,binding.request.evidence) as (_,exp,mat,meta):
            receipt=TerminalReceipt(binding.digest,binding.request.source_id,binding.request.mission_id,exp['integrity_digest'],mat['terminal_event_seq'],mat['terminal_event_digest'],mat['operational_status'])
            if (attestation.binding_digest!=binding.digest or attestation.experience_digest!=exp['integrity_digest']
                    or attestation.evidence_ref!=binding.request.evidence or attestation.evidence_metadata_digest!=contract.digest(meta)
                    or attestation.claim_digest!=binding.claim_digest or attestation.claim_json!=binding.claim_json
                    or attestation.source_id!=binding.request.source_id or attestation.mission_id!=binding.request.mission_id
                    or attestation.experience_id!=binding.request.experience_id or attestation.experience_revision!=binding.request.experience_revision
                    or (attestation.policy_id,attestation.policy_version,attestation.evaluator_digest,attestation.validator_version)!=(binding.policy_id,binding.policy_version,binding.evaluator_digest,binding.validator_version)
                    or attestation.terminal_receipt_digest!=contract.digest(asdict(receipt))
                    or (attestation.artifact_digest,attestation.artifact_bytes)!=(mat['sha256'],mat['bytes'])):
                _deny('cle_attestation_binding_changed')
            self._read(binding,mat)
            return receipt
