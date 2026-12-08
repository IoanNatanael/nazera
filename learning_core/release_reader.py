"""Adapter for the public v0.12.3 ExperienceReader projection (Contract 1.0).

The producer's observations are not validation attestations. Preserve its exact
payload, and never manufacture a mission verdict, independent verification or
artifact permission. The old Page protocol remains an offline fixture interface.
"""
from .contract import (ContractError, digest, check_safe, fields, enum,
                       identifier, revision)

EXPERIENCE_FIELDS = frozenset('schema_version source_id mission_id experience_id revision phase started_event_seq terminal_event_seq started_at terminal_at step action_id action_fingerprint action_kind operational_status epistemic_status legacy incomplete context context_digest causes usage model_version result_summary input_evidence_ids output_evidence_id artifact_digests integrity_digest'.split())
EVIDENCE_FIELDS = frozenset('schema_version evidence_id evidence_kind semantic_origin_ids dependency_evidence_ids observed_reuse_evidence_ids provenance_status verification_records integrity_digest access_class artifact_ref legacy incomplete epistemic_status producer source_period review_context'.split())
KINDS = {'calculation':'INSTRUMENTAL','documentary':'DOCUMENTARY','observation':'INSTRUMENTAL','artifact_excerpt':'INSTRUMENTAL','simulation':'INSTRUMENTAL','agent_authored_test':'INSTRUMENTAL','ai_claim':'AI_OPINION','independent_test':'INSTRUMENTAL','mathematical_proof':'MATHEMATICAL','human_observation':'HUMAN_OBSERVATION','measurement':'EXPERIMENTAL','unknown':'UNKNOWN'}


def _ids(items):
    if not isinstance(items,list): raise ContractError('invalid journal references')
    return list(dict.fromkeys(identifier(x) for x in items))


def _safe_experience(raw):
    # The release uses a structured error *code*, not executable source code.
    # Permit this key only in the producer's cause objects, not arbitrary fields.
    copy = dict(raw)
    if not isinstance(copy['causes'],list): raise ContractError('invalid journal causes')
    copy['causes'] = []
    for cause in raw['causes']:
        fields(cause,('category','code','certainty','http_status','origin_code'))
        item = dict(cause); item['error_code'] = item.pop('code')
        copy['causes'].append(item)
    check_safe(copy)


def _raw_experience(raw,source):
    fields(raw,EXPERIENCE_FIELDS)
    _safe_experience(raw)
    if raw['schema_version']!='1.0' or raw['source_id']!=source:
        raise ContractError('incompatible journal schema or source')
    identifier(raw['mission_id']); identifier(raw['experience_id']); revision(raw['revision'])
    enum(raw['operational_status'],{'succeeded','failed','unknown','cancelled'})
    enum(raw['epistemic_status'],{'uncertain','not_assessed'})
    if type(raw['legacy']) is not bool or type(raw['incomplete']) is not bool:
        raise ContractError('invalid journal completeness')
    enum(raw['phase'],{'action','decision'})
    start,end=raw['started_event_seq'],raw['terminal_event_seq']
    if type(end) is not int or end<1 or (start is not None and (type(start) is not int or not 1<=start<end)):
        raise ContractError('invalid journal event reference')
    if raw['experience_id']!=f'{source}:experience:{start if start is not None else end}':
        raise ContractError('invalid journal experience identity')
    if raw['integrity_digest']!=digest({k:v for k,v in raw.items() if k!='integrity_digest'}):
        raise ContractError('journal experience digest mismatch')
    if raw['context'] is not None and (not isinstance(raw['context'],dict) or raw['context_digest']!=digest(raw['context'])):
        raise ContractError('journal context digest mismatch')
    if raw['context'] is None and raw['context_digest'] is not None:
        raise ContractError('journal context digest mismatch')
    if not isinstance(raw['usage'],dict): raise ContractError('invalid journal usage')
    refs=_ids(raw['input_evidence_ids'])
    output=raw['output_evidence_id']
    if output is not None:
        identifier(output)
        if raw['operational_status']!='succeeded': raise ContractError('unresolved action has output evidence')
        refs=list(dict.fromkeys([*refs,output]))
    return refs


def _evidence_key(source,eid):
    return 'journal-ev:'+digest([source,eid])


def _raw_evidence(raw,eid):
    fields(raw,EVIDENCE_FIELDS,('revision',))
    check_safe(raw)
    if raw['schema_version']!='1.0' or raw['evidence_id']!=eid or type(raw.get('revision',1)) is not int or raw.get('revision',1)!=1:
        raise ContractError('journal evidence identity or revision mismatch')
    if raw['access_class']!='metadata_only' or raw['artifact_ref'] is not None:
        raise ContractError('unsupported journal evidence access')
    enum(raw['provenance_status'],{'observed','incomplete'})
    enum(raw['epistemic_status'],{'not_assessed','uncertain'})
    enum(raw['evidence_kind'],KINDS)
    if type(raw['legacy']) is not bool or type(raw['incomplete']) is not bool:
        raise ContractError('invalid journal evidence completeness')
    value=raw['integrity_digest']
    if value is not None and (not isinstance(value,str) or not value.startswith('sha256:') or len(value)!=71 or any(x not in '0123456789abcdef' for x in value[7:])):
        raise ContractError('invalid journal evidence digest')
    _ids(raw['semantic_origin_ids']); _ids(raw['observed_reuse_evidence_ids'])
    if not isinstance(raw['verification_records'],list): raise ContractError('invalid observed checks')
    for record in raw['verification_records']:
        fields(record,('method','status')); identifier(record['method'])
        enum(record['status'],{'observed','recorded'})
    return _ids(raw['dependency_evidence_ids'])


def adapt_page(reader,source,page,limit,check_deadline):
    """Normalize one dictionary page; fetch exact evidence revision 1 separately.

    Return internal observations and original projections. Unresolved references
    remain explicit in the raw payload; no synthetic evidence is created.
    """
    fields(page,('experiences','next_cursor'))
    if not isinstance(page['experiences'],list) or len(page['experiences'])>limit:
        raise ContractError('oversized journal page')
    raw_exps=[]; records={}; missing=set(); visiting=set()
    def load(eid):
        if eid in visiting: raise ContractError('cyclic journal evidence')
        if eid in records or eid in missing: return
        if len(records)+len(missing)+len(visiting)>=2000 or len(visiting)>=100:
            raise ContractError('journal evidence closure limit')
        check_deadline()
        raw=reader.get_evidence(eid,revision=1)
        if raw is None: missing.add(eid); return
        deps=_raw_evidence(raw,eid)
        visiting.add(eid)
        for dep in deps: load(dep)
        visiting.remove(eid)
        records[eid]=raw
    for raw in page['experiences']:
        refs=_raw_experience(raw,source)
        for eid in refs: load(eid)
        raw_exps.append((raw,refs))
    def ref(eid): return {'id':_evidence_key(source,eid),'revision':1}
    evidence=[]
    for eid,raw in records.items():
        deps=_ids(raw['dependency_evidence_ids'])
        evidence.append({'id':_evidence_key(source,eid),'revision':1,
            'kind':KINDS[raw['evidence_kind']], 'access_class':'metadata_only',
            'semantic_origins':raw['semantic_origin_ids'], 'dependencies':[ref(x) for x in deps if x in records],
            'lesson_dependencies':[], 'provenance':'PARTIAL' if raw['provenance_status']=='observed' else 'UNKNOWN',
            'independence':'UNKNOWN','integrity_digest':raw['integrity_digest'][7:] if raw['integrity_digest'] else None,
            'integrity_verified':False,'claim_digest':None,'method_id':None,'criterion_id':None,
            'verification_records':[], 'release_source_id':source,'release_projection':raw,
            'unresolved_evidence_ids':[x for x in deps if x in missing]})
    experiences=[]
    for raw,refs in raw_exps:
        experiences.append({'id':raw['experience_id'],'revision':raw['revision'],'schema_version':'1.0',
            'source_id':source,'mission_id':raw['mission_id'],'started_event_seq':raw['started_event_seq'],
            'terminal_event_seq':raw['terminal_event_seq'],'action_status':raw['operational_status'].upper(),
            'mission_status':'UNKNOWN','epistemic_status':'UNVERIFIED' if raw['epistemic_status']=='not_assessed' else 'INCONCLUSIVE',
            'legacy':raw['legacy'],'complete':not raw['incomplete'],'access_class':'metadata_only',
            'causes':[],'context':raw['context'] or {},'execution':{},'resources':raw['usage'],
            'evidence_refs':[ref(x) for x in refs if x in records], 'release_projection':raw,
            'unresolved_evidence_ids':[x for x in refs if x in missing]})
    return experiences,evidence
