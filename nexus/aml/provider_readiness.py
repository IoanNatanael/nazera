"""Read-only qualification review for human decision makers, not an executor router."""
from collections import Counter
from aml.provider_comparison import FORMATS, compare
from aml.executor_fixture import FIXTURE_ID
from aml.provider_qualification import candidate_inventory, estimate_capacity


# The static fixture does not establish real provider identity, capability or permissions.
STATIC_PASS = {'FIXTURE_STATIC_PASS', 'CODING_FIXTURE_STATIC_PASS'}


def review(submissions, *, remaining=None, reserve=0, calls_per_mission=20,
           inventory=None):
    """Regrade explicit synthetic inputs; never accept an asserted qualification result.

    Inventory is a local presence check, not provider availability. No runtime actions,
    recommendations to dispatch, credential contents, writes, or network access.
    """
    capacity = estimate_capacity(remaining, calls_per_mission, reserve)
    observed = candidate_inventory() if inventory is None else inventory
    evaluated = compare(submissions)['results'] if submissions else []
    by_label = {r['provider_label']: r for r in evaluated}
    counts = Counter(r['input_sha256'] for r in evaluated if r['input_sha256'])
    rows = []
    for label in FORMATS:
        row = by_label.get(label)
        duplicate = bool(row and row['input_sha256'] and counts[row['input_sha256']] > 1)
        score = row['static_grade']['score'] if row and row['static_grade'] is not None else None
        state = ('NOT_SUBMITTED' if row is None else
                 'SHARED_RESPONSE' if duplicate else
                 'STATIC_PASS' if row['status'] in STATIC_PASS else 'STATIC_NOT_PASSED')
        presence = 'NOT_CHECKED'
        if label == 'gemini':
            value = observed.get('gemini_key_present')
            presence = 'KEY_PRESENT' if value is True else 'KEY_NOT_DETECTED' if value is False else 'UNKNOWN'
        elif label == 'opencode':
            value = observed.get('opencode_detected')
            presence = 'BINARY_PRESENT' if value is True else 'BINARY_NOT_DETECTED' if value is False else 'UNKNOWN'
        gaps = []
        if state != 'STATIC_PASS':
            gaps.append('INDEPENDENT_STATIC_FIXTURE_REQUIRED')
        if presence in ('KEY_NOT_DETECTED','BINARY_NOT_DETECTED'):
            gaps.append('LOCAL_PREREQUISITE_NOT_DETECTED')
        elif presence == 'UNKNOWN':
            gaps.append('LOCAL_PREREQUISITE_UNKNOWN')
        if label == 'gemini' and (capacity is None or capacity == 0):
            gaps.append('DECLARED_QUOTA_UNKNOWN_OR_RESERVED')
        gaps.extend(['PROVENANCE_UNVERIFIED', 'RUNTIME_UNTESTED', 'COST_UNVERIFIED',
                     'DATA_SCOPE_AND_PERMISSIONS_UNVERIFIED'])
        rows.append({'provider': label, 'static_state': state, 'score': score,
                     'local_presence': presence, 'runtime_availability': 'UNKNOWN',
                     'duplicate_response': duplicate,
                     'submission_sha256': row['input_sha256'] if row else None,
                     'submission_format': FORMATS[label],
                     'provenance_verified': False, 'independent_response_verified': False,
                     'gaps': gaps, 'operational_qualified': False})
    return {'schema_version':'1.3', 'fixture_id':FIXTURE_ID,
            'approval_boundary': {
                'mission_authorization': 'NOT_EVALUATED',
                'previous_executor_outcome': 'NOT_EVALUATED',
                'approval_granted_by_review': False,
                'fallback_authorized_by_review': False,
            },
            'scope':'READ_ONLY_HUMAN_REVIEW', 'gemini_declared_capacity':capacity,
            'quota_verified':False, 'runtime_verified':False, 'selected_executor':None,
            'automatic_selection':False, 'operational_qualified_count':0, 'candidates':rows}
