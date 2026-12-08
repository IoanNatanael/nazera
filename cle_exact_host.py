"""CP05 host binding for the Worker I exact-use API. No epistemic evaluator.

The fixed consumer uses the rational value supplied by KnowledgeData to build
an observable deterministic result. The eligibility decision stays in Core.
"""
from dataclasses import asdict
import json
from fractions import Fraction
import cle_budget as b

STAGES={op:(op,'resolve','verify','verified','eligible','evaluate_gate','reuse','return_eligible') for op in ('retrieve','consume_recheck')}


def approved_mission(request, mission_id):
    import cle_active_profile as profile
    from learning_core import exact_use as X, contract
    if type(request) is not X.ExactUseRequest:b.deny('cle_active_exact_request_required')
    contract.identifier(mission_id)
    profile.require_active_harness()
    config=json.loads(profile._APPROVAL.get()[3])
    missions=config.get('consumer_missions')
    # The approved configuration selects the context and fixed local consumer,
    # not a candidate-provided callable or execution destination.
    expected={'application':asdict(request.application),'consumer':'rational_plus_one/1.0'}
    if type(missions) is not dict or missions.get(mission_id)!=expected:b.deny('cle_active_consumer_denied')
    return expected


def invocation(context, request_id, mission_id, *, retrieval=None):
    from learning_core import exact_use as X,contract
    import cle_active_profile as profile
    if type(context) is not X.ExactUseContext or type(request_id) is not str or not b.HEX32.fullmatch(request_id):b.deny('cle_active_exact_context_denied')
    approved_mission(context.request,mission_id)
    ident=profile._identity()
    if (context.admission.baseline_id,context.admission.budget_id,context.admission.store_path)!=(ident['baseline_id'],ident['budget_id'],str(profile.require_active_harness()/'learning'/'active.sqlite')):b.deny('cle_active_scope_invalid')
    if (context.admission.operation=='retrieve')!=(retrieval is None):b.deny('cle_active_retrieval_binding_denied')
    if retrieval is not None and (type(retrieval) is not dict or set(retrieval)!={'request_id','operation','receipt_digest'} or not b.HEX32.fullmatch(retrieval['request_id']) or not b.HEX32.fullmatch(retrieval['operation']) or not b.HEX64.fullmatch(retrieval['receipt_digest']) or retrieval['request_id']==request_id):b.deny('cle_active_retrieval_binding_denied')
    return contract.digest({'exact':context.as_record(),'request_id':request_id,'mission_id':mission_id,'experiment':ident,'retrieval':retrieval})


def checked_result(context, value, stages, checks):
    from learning_core import exact_use as X,contract
    if type(context) is not X.ExactUseContext or type(value) is not X.ExactUseResult:b.deny('cle_active_exact_result_denied')
    seq=STAGES[context.admission.operation]
    if not stages or tuple(stages)!=seq[:len(stages)] or checks!=sum(t in ('verify','evaluate_gate') for t in stages) or checks>2:b.deny('cle_active_stage_invalid')
    record=value.as_record()
    if value.status is X.ExactUseStatus.ELIGIBLE:
        if (tuple(stages)!=seq or checks!=2 or value.data is None
                or (value.data.lesson_id,value.data.revision)!=context.request.lesson.as_key()
                or value.data.domain!=context.request.application.domain
                or value.data_digest!=contract.digest(value.data.as_record())
                or context.expected_data_digest is not None and value.data_digest!=context.expected_data_digest):b.deny('cle_active_exact_result_denied')
    elif value.data is not None or value.data_digest is not None or 'return_eligible' in stages:b.deny('cle_active_exact_result_denied')
    return record


def retrieval_receipt(db, context, request_id, mission_id):
    """Fetch the anchored historical result, never a new authorization."""
    from learning_core import exact_use as X,contract
    import cle_admission_registry as registry
    if type(context) is not X.ExactUseContext or context.admission.operation!='retrieve':b.deny('cle_active_exact_context_denied')
    inv=invocation(context,request_id,mission_id)
    binding=registry.operation_binding(context.admission,context.request.handle,inv)
    receipt=b.request_record(db,request_id,'evidence',binding)
    if receipt is None or receipt.get('purpose')!='retrieve' or receipt.get('invocation_digest')!=inv:b.deny('cle_active_retrieval_unavailable')
    core=receipt.get('core_result')
    if type(core) is not dict or core.get('exact_context_digest')!=contract.digest(context.as_record()) or core.get('mission_id')!=mission_id or core.get('retrieval') is not None:b.deny('cle_active_retrieval_binding_denied')
    result=core.get('exact_result')
    if type(result) is not dict or result.get('status')!='ELIGIBLE' or type(result.get('data')) is not dict:b.deny('cle_active_retrieval_ineligible')
    data=result['data'];dg=result.get('data_digest')
    if (dg!=contract.digest(data) or data.get('trust')!=X.TRUST or (data.get('lesson_id'),data.get('revision'))!=context.request.lesson.as_key() or data.get('domain')!=context.request.application.domain or tuple(receipt.get('stages',()))!=STAGES['retrieve'] or receipt.get('checks_attempted')!=2 or receipt.get('checks_reserved')!=2 or not receipt.get('core_reservation')):b.deny('cle_active_retrieval_binding_denied')
    return {'request_id':request_id,'operation':receipt['operation'],'receipt_digest':b.digest(receipt)},dg


def deterministic_consumer(data):
    """Fixed local computation on the supplied data; not a validity oracle."""
    from learning_core import exact_use as X,contract
    if type(data) is not X.KnowledgeData:b.deny('cle_active_consumer_data_denied')
    record=data.as_record();claim=record['claim']
    if claim['kind']=='exact_arithmetic':
        n,d=claim['numerator'],claim['denominator'];unit='scalar'
    elif claim['kind']=='ideal_dc_resistor':
        n,d=claim['current_ma_numerator'],claim['current_ma_denominator'];unit='mA'
    else:b.deny('cle_active_consumer_data_denied')
    out=Fraction(n,d)+1
    return {'consumer':'rational_plus_one/1.0','payload_digest':contract.digest(record),'output':{'numerator':out.numerator,'denominator':out.denominator,'unit':unit}}


def dependent_status(db, receipt):
    """Read-time invalidation marker; historical consumption is not rewritten."""
    core=receipt.get('core_result',{})
    consumption=core.get('consumption')
    if type(consumption) is not dict or consumption.get('state')!='CONSUMED':b.deny('cle_active_consumption_receipt_required')
    row=db.execute('SELECT revoked FROM cle_observation WHERE handle=?',(core.get('handle'),)).fetchone()
    return 'REEVALUATION_REQUIRED' if row is None or row[0] else 'CONSUMED_HISTORICAL'
