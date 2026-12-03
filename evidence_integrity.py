"""Observed evidence metadata and the read-only, content-free learning projection."""
import hashlib
import re
from datetime import date
from itertools import combinations

SCHEMA_VERSION = '1.0'
NASA_ORIGIN = 'nasa-power:hourly-point:re'
EVIDENCE_ID = re.compile(r'[0-9a-f]{32}')
DIGEST = re.compile(r'sha256:[0-9a-f]{64}')
ORIGIN = re.compile(r'nasa-power:hourly-point:re|crossref:doi:[0-9a-f]{64}')
DOI = re.compile(r'10\.\d{4,9}/[a-z0-9./;_():+-]{1,180}', re.ASCII)
# These identifiers have public, constrained namespaces. Arbitrary configured
# names and provider-supplied version text stay in the local operational data.
PUBLIC_MODEL = re.compile(
    r'qwen3:4b|openai/gpt-oss-(?:20b|120b)|gemini-\d\.\d-(?:pro|flash|flash-lite)(?:-\d{3})?'
)
TEMPLATE_VERSION = re.compile(r'engineering-templates-\d{1,3}\.\d{1,3}')
PROVIDERS = {'ollama', 'gemini', 'groq', 'nvidia', 'openrouter', 'cohere', 'cloudflare'}

# Each verification names the procedure and the limited scope it actually checks.
# Capturing an artifact digest is different from checking a scientific claim.
PROFILES = {
    'calculate': ('calculation', 'bounded_arithmetic', 'evaluated_numeric_expression'),
    'isa': ('calculation', 'standard_atmosphere', 'evaluated_isa_assumptions'),
    'research': ('documentary', 'crossref', 'retrieved_bibliographic_metadata'),
    'data': ('observation', 'nasa_power', 'verified_dataset_integrity'),
    'inspect': ('artifact_excerpt', 'artifact_inspector', 'verified_source_artifact'),
    'simulate': ('simulation', 'engineering_template', 'passed_template_references'),
    'lab': ('agent_authored_test', 'python_lab', 'passed_agent_authored_tests'),
    'delegate': ('ai_claim', 'model_adapter', 'received_model_response'),
    'review': ('ai_claim', 'model_adapter', 'received_structured_review'),
}
CHECKS = {profile[2] for profile in PROFILES.values()} | {'recorded_artifact_digest'}
EVIDENCE_KINDS = {profile[0] for profile in PROFILES.values()} | {
    'independent_test', 'mathematical_proof', 'human_observation', 'measurement', 'unknown',
}
TOOLS = {profile[1] for profile in PROFILES.values()}


def _matching(pattern, value):
    return value if isinstance(value, str) and pattern.fullmatch(value) else None


def _member(value, choices, default=None):
    return value if isinstance(value, str) and value in choices else default


def _matches(pattern, values):
    if not isinstance(values, list):
        return []
    return sorted({match for value in values if (match := _matching(pattern, value))})


def _day(value):
    if not isinstance(value, str):
        return None
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError:
        return None


def evidence_dependencies(item):
    """Include older declared references and captured dependencies from the adapter."""
    meta = item.get('evidence_metadata')
    captured = meta.get('dependency_evidence_ids') if isinstance(meta, dict) else None
    return sorted(set(_matches(EVIDENCE_ID, item.get('evidence'))) | set(_matches(EVIDENCE_ID, captured)))


def copied_evidence_ids(items, text):
    """Identify verbatim reuse of a sufficiently long preview in a routed request."""
    normalized = ' '.join(text.casefold().split())
    matched = []
    for item in items:
        summary = item.get('summary')
        if not isinstance(summary, str):
            continue
        preview = ' '.join(summary[:200].casefold().split())
        if len(preview) >= 40 and preview in normalized:
            matched.append(item['id'])
    return _matches(EVIDENCE_ID, matched)


def document_origins(records):
    ids = set()
    for record in records:
        raw = record.get('doi') if isinstance(record, dict) else None
        doi = _matching(DOI, raw.strip().lower()) if isinstance(raw, str) else None
        if doi:
            ids.add('crossref:doi:' + hashlib.sha256(doi.encode('ascii')).hexdigest())
    return sorted(ids)


def review_context(items, views):
    """Describe the delivered material and positive lineage signals, without its text."""
    by_id = {item['id']:item for item in items}
    pairs = list(combinations(views, 2))
    metadata = {view['evidence_id']:export_evidence(by_id[view['evidence_id']]) for view in views}

    def ancestry(ident):
        pending = [ident]
        seen = set()
        while pending:
            current = pending.pop()
            if current in seen or current not in by_id:
                continue
            seen.add(current)
            pending.extend(evidence_dependencies(by_id[current]))
        return seen

    paths = {ident:ancestry(ident) for ident in metadata}
    shared_origin = False
    shared_dependency = False
    duplicate_result = False
    for left,right in pairs:
        a,b = left['evidence_id'],right['evidence_id']
        shared_origin |= bool(set(metadata[a]['semantic_origin_ids']) & set(metadata[b]['semantic_origin_ids']))
        shared_dependency |= bool(paths[a] & paths[b])
        duplicate_result |= left['integrity_digest'] == right['integrity_digest']
    return {
        'claim_supplied':True,
        'goal_supplied':True,
        'source_artifacts_supplied':False,
        'views':views,
        'shared_semantic_origin':shared_origin,
        'shared_dependency':shared_dependency,
        'duplicate_result':duplicate_result,
        'independence':'dependent' if shared_origin or shared_dependency or duplicate_result else 'unknown',
    }


def _verification_records(codes):
    return [{'method':code,'status':'recorded' if code == 'recorded_artifact_digest' else 'observed'}
            for code in codes]


def build_evidence(kind, ident, items, declared, copied, result_digest, *,
                   route=None, local_model=None, model_version=None, origins=(),
                   period=None, tool_version=None, runtime_id=None, context=None):
    evidence_kind, tool, check = PROFILES[kind]
    deps = sorted(set(declared) | set(copied))
    inherited = set(origins)
    for item in items:
        if item['id'] in deps:
            inherited.update(export_evidence(item)['semantic_origin_ids'])
    provider, _, model = route.partition(':') if isinstance(route, str) else (None, '', None)
    if provider == 'local':
        provider, model = 'ollama', local_model
    epistemic = 'uncertain' if evidence_kind == 'ai_claim' else 'not_assessed'
    checks = [check,'recorded_artifact_digest']
    observed_record = {
        'schema_version':SCHEMA_VERSION,
        'evidence_id':ident,
        'evidence_kind':evidence_kind,
        'semantic_origin_ids':sorted(inherited),
        'dependency_evidence_ids':deps,
        'observed_reuse_evidence_ids':list(copied),
        'provenance_status':'observed' if kind in ('calculate','isa','simulate','lab') or origins else 'incomplete',
        'verification_records':_verification_records(checks),
        'integrity_digest':result_digest,
        'producer':{'provider':provider,'model':model,'model_version':model_version,
                    'tool':tool,'tool_version':tool_version,'runtime_id':runtime_id},
        'source_period':period,
        'review_context':context,
        'epistemic_status':epistemic,
    }
    return export_evidence({'id':ident,'evidence_metadata':observed_record})


def _safe_review(value):
    if not isinstance(value, dict) or not isinstance(value.get('views'), list):
        return None
    views = []
    for view in value['views'][:6]:
        if not isinstance(view, dict):
            continue
        ident = _matching(EVIDENCE_ID, view.get('evidence_id'))
        digest = _matching(DIGEST, view.get('integrity_digest'))
        total, included, checked = (view.get(key) for key in ('result_chars','included_chars','verified_files'))
        if (ident and digest and all(type(n) is int for n in (total,included,checked))
                and 0 <= included <= total <= 16*1024*1024 and 1 <= checked <= 40):
            views.append({'evidence_id':ident,'integrity_digest':digest,'result_chars':total,
                          'included_chars':included,'truncated':included < total,'verified_files':checked})
    signals = {key:value.get(key) is True for key in ('shared_semantic_origin','shared_dependency','duplicate_result')}
    return {
        'claim_supplied':value.get('claim_supplied') is True,
        'goal_supplied':value.get('goal_supplied') is True,
        'source_artifacts_supplied':False,
        'views':views,
        **signals,
        'independence':'dependent' if any(signals.values()) else 'unknown',
    }


def export_evidence(item):
    """Project a persisted item to Contract 1.0 using only allowlisted metadata.

    Legacy items preserve their references but acquire no inferred provenance or
    verification. Artifact paths, free text and adapter payloads stay local.
    """
    meta = item.get('evidence_metadata')
    version = meta.get('schema_version') if isinstance(meta, dict) else None
    if version is not None and not (
        isinstance(version, str) and re.fullmatch(r'1\.\d{1,3}', version)
    ):
        raise ValueError('Versiune incompatibilă pentru metadatele dovezii')
    legacy = version is None
    if legacy:
        meta = {}
    ident = _matching(EVIDENCE_ID, item.get('id'))
    record_has_matching_id = ident is not None and ident == meta.get('evidence_id')
    if not legacy and not record_has_matching_id:
        # A detached record cannot confer provenance on another item.
        meta = {}
    producer = meta.get('producer')
    if not isinstance(producer, dict):
        producer = {}
    checks = meta.get('verification_records')
    codes = [item['method'] for item in checks if isinstance(item, dict)
             and _member(item.get('method'), CHECKS)] if isinstance(checks, list) else []
    period = meta.get('source_period')
    start,end = (_day(period.get(k)) for k in ('start','end')) if isinstance(period, dict) else (None,None)
    origins = _matches(ORIGIN,meta.get('semantic_origin_ids'))
    return {
        'schema_version':SCHEMA_VERSION,
        'evidence_id':ident,
        'evidence_kind':_member(meta.get('evidence_kind'),EVIDENCE_KINDS,'unknown'),
        'semantic_origin_ids':origins,
        'dependency_evidence_ids':evidence_dependencies({**item,'evidence_metadata':meta}),
        'observed_reuse_evidence_ids':_matches(EVIDENCE_ID,meta.get('observed_reuse_evidence_ids')),
        'provenance_status':_member(meta.get('provenance_status'),{'observed','incomplete'},'incomplete'),
        'verification_records':_verification_records(list(dict.fromkeys(codes))),
        'integrity_digest':_matching(DIGEST,meta.get('integrity_digest')),
        'access_class':'metadata_only',
        'artifact_ref':None,
        'legacy':legacy,
        'epistemic_status':_member(meta.get('epistemic_status'),{'uncertain','not_assessed'},'not_assessed'),
        'producer':{
            'provider':_member(producer.get('provider'),PROVIDERS),
            'model':_matching(PUBLIC_MODEL,producer.get('model')),
            'model_version':_matching(PUBLIC_MODEL,producer.get('model_version')),
            'tool':_member(producer.get('tool'),TOOLS),
            'tool_version':_matching(TEMPLATE_VERSION,producer.get('tool_version')),
            'runtime_id':_matching(DIGEST,producer.get('runtime_id')),
        },
        'source_period':{'start':start,'end':end} if NASA_ORIGIN in origins and start and end and start <= end else None,
        'review_context':_safe_review(meta.get('review_context')),
    }
