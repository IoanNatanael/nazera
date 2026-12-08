"""Continuous learning core. No production hooks or model calls on import.

Only trusted host code constructs LearningEngine, reader and provider adapters.
Model output is data for `propose`, never a policy, state or permission change.
"""
from __future__ import annotations

from enum import Enum
import json
import time
from typing import Protocol

from . import budget, policy, authorized, semantic, exact_use
from .budget import BudgetExhausted
from .contract import (Page, ContractError, canonical, digest, check_safe, fields,
                       identifier, ref, list_refs, _validate_fixture_evidence,
                       _validate_fixture_experience, MEMORY_TYPES)
from .store import LearningStore
from .release_reader import adapt_page


# Filter to potential trusted, independent, negative attestations before the
# bounded scan. Ordinary reviews and unsupported AI claims cannot flood it.
_COUNTER_FILTER = """AND json_extract(e.body,'$.provenance')='KNOWN'
    AND json_extract(e.body,'$.independence')='CONFIRMED'
    AND json_extract(e.body,'$.integrity_verified')=1
    AND EXISTS(SELECT 1 FROM json_each(e.body,'$.verification_records') AS v
        WHERE json_extract(v.value,'$.verifier_id')=? AND json_extract(v.value,'$.method_id')=?
        AND json_extract(v.value,'$.criterion_id')=? AND json_extract(v.value,'$.policy_version')=?
        AND json_extract(v.value,'$.outcome')='FAIL' AND json_extract(v.value,'$.independence')='CONFIRMED')"""


def _counter_parameters():
    return (policy.VERIFIER_ID,policy.METHOD_ID,policy.CRITERION_ID,policy.POLICY_VERSION)


class Mode(str, Enum):
    OFF='OFF'
    OBSERVE='OBSERVE'
    SHADOW='SHADOW'
    ACTIVE='ACTIVE'


class CandidateProvider(Protocol):
    live: bool
    def propose(self, episode: dict, evidence: list[dict], opportunity: dict,
                reservation: dict) -> list[dict]: ...


def _reference(key): return {'id':key[0],'revision':key[1]}


def validate_proposal(p):
    check_safe(p)
    fields(p,('memory_type','domain','claim','applicability','evidence_refs','dependencies'),('signals',))
    if p['memory_type'] not in MEMORY_TYPES: raise ContractError('invalid memory type')
    identifier(p['domain'])
    if not isinstance(p['claim'],(str,dict)) or not p['claim']: raise ContractError('invalid claim')
    scope=p['applicability']
    fields(scope,('assumptions','fixed','varied','validated_points','unknown','exclusions','coverage','limits'))
    if not isinstance(scope['assumptions'],dict) or not isinstance(scope['fixed'],dict): raise ContractError('invalid scope conditions')
    if set(scope['assumptions']) & set(scope['fixed']): raise ContractError('duplicate scope condition')
    for key in ('varied','unknown','limits'):
        if not isinstance(scope[key],list) or any(not isinstance(x,str) or not x for x in scope[key]): raise ContractError('invalid scope list')
    for key in ('varied','unknown'):
        if len(set(scope[key]))!=len(scope[key]): raise ContractError('duplicate scope field')
        if set(scope[key]) & (set(scope['assumptions'])|set(scope['fixed'])): raise ContractError('overlapping scope field')
    if set(scope['varied']) & set(scope['unknown']): raise ContractError('overlapping unknown field')
    if scope['coverage'] not in {'exact_proposition','sampled_points','unknown'}: raise ContractError('unsupported coverage')
    if not isinstance(scope['validated_points'],list) or any(not isinstance(pt,dict) or set(pt)!=set(scope['varied']) or any(v is None for v in pt.values()) for pt in scope['validated_points']): raise ContractError('invalid sampled points')
    if scope['varied'] and scope['coverage']=='exact_proposition': raise ContractError('sampled conditions are not a ground proposition')
    if scope['varied'] and not scope['validated_points'] and scope['coverage']!='unknown': raise ContractError('missing sampled points')
    if not isinstance(scope['exclusions'],list): raise ContractError('invalid exclusions')
    for x in scope['exclusions']:
        fields(x,('key','value')); identifier(x['key'])
    list_refs(p['evidence_refs'])
    if not isinstance(p['dependencies'],list): raise ContractError('invalid dependencies')
    deps=[]
    for dep in p['dependencies']:
        fields(dep,('id','revision','critical'))
        if type(dep['critical']) is not bool: raise ContractError('invalid dependency type')
        deps.append(ref({k:dep[k] for k in ('id','revision')}))
    if len(set(deps))!=len(deps): raise ContractError('duplicate lesson dependencies')
    if 'signals' in p:
        fields(p['signals'],(),('novelty','reusability','contradiction','surprise','generalization','impact','uncertainty'))
        if any(v not in ('low','medium','high','unknown') for v in p['signals'].values()): raise ContractError('invalid opportunity signal')
    return p


class LearningEngine:
    def __init__(self, store: LearningStore, *, mode=Mode.OFF, budget_id=None,
                 baseline_id=None, isolated_experiment=False, active_authorized=False, admission_port=None):
        self.store=store; self._mode=Mode(mode); self.budget_id=budget_id
        self._admission_port=admission_port
        self.baseline_id=baseline_id; self.isolated_experiment=isolated_experiment is True
        if self._mode in (Mode.SHADOW,Mode.ACTIVE):
            if not baseline_id: raise ContractError('record baseline before learning')
            with store.read() as c:
                baseline=c.execute('SELECT body,digest FROM baseline WHERE id=?',(baseline_id,)).fetchone()
                if baseline is None: raise ContractError('baseline not found')
                b=json.loads(baseline[0])
                if digest(b)!=baseline[1]: raise ContractError('baseline integrity mismatch')
                if self._mode is Mode.ACTIVE and admission_port is not None and b['environment']!='synthetic':
                    raise ContractError('authorized ACTIVE requires a synthetic OFF baseline')
                if b['environment']=='synthetic' and not self.isolated_experiment:
                    raise ContractError('synthetic baseline is experimental only')
        if self._mode is Mode.ACTIVE and not (self.isolated_experiment and active_authorized is True):
            raise PermissionError('ACTIVE is restricted to explicitly authorized isolated experiments')
        if self._mode in (Mode.SHADOW,Mode.ACTIVE):
            store.bind_learning_scope(self._mode.value,baseline_id)

    @property
    def mode(self): return self._mode

    @staticmethod
    def record_baseline(store, body):
        """Store pre-learning metadata/results, not a claim that a benchmark ran."""
        check_safe(body)
        fields(body,('id','environment','commit','suite_id','suite_digest','model_versions','settings_digest','instrument_versions','budget','metrics','learning_mode'),('seed','task_manifest_digest','reference_release','run_id'))
        identifier(body['id']); identifier(body['commit']); identifier(body['suite_id'])
        if body['environment'] not in {'synthetic','real'} or body['learning_mode']!='OFF': raise ContractError('baseline must be OFF')
        for k in ('suite_digest','settings_digest'):
            if not isinstance(body[k],str) or len(body[k])!=64 or any(ch not in '0123456789abcdef' for ch in body[k]): raise ContractError('invalid baseline digest')
        if not isinstance(body['metrics'],dict): raise ContractError('invalid metrics')
        for key in ('correctness','completeness','evidence_quality','by_domain','tokens','cost_micros','duration_ms'):
            if key not in body['metrics']: raise ContractError('missing baseline metric')
        with store.transaction() as c:
            old=c.execute('SELECT digest FROM baseline WHERE id=?',(body['id'],)).fetchone()
            if old:
                if old[0]!=digest(body): raise ContractError('baseline identity conflict')
                return body['id']
            if c.execute("SELECT 1 FROM decision WHERE state!='candidate' LIMIT 1").fetchone():
                raise ContractError('baseline must precede validation in this database')
            c.execute('INSERT INTO baseline VALUES (?,?,?,?)',(body['id'],canonical(body),digest(body),time.time()))
        return body['id']

    def _scope_matches(self,c):
        return c.execute('SELECT mode,baseline_id FROM learning_scope WHERE singleton=1').fetchone()==(self.mode.value,self.baseline_id)

    def _learning_allowed(self):
        if self.mode not in (Mode.SHADOW,Mode.ACTIVE): return False
        with self.store.read() as c:
            if not self._scope_matches(c): raise ContractError('learning database scope mismatch')
        return True

    def _reserve(self, purpose, request):
        if self.budget_id is None: raise BudgetExhausted('no learning allocation')
        return budget.reserve(self.store,self.budget_id,request,purpose=purpose)

    @staticmethod
    def _check_deadline(reservation):
        if time.time()>reservation['deadline']: raise BudgetExhausted('learning operation expired')

    def ingest(self, reader, *, limit=100, duration_ms):
        if self.mode is Mode.OFF: return 0
        source=identifier(reader.source_id)
        if type(limit) is not int or not 1<=limit<=500: raise ContractError('invalid page limit')
        with self.store.read() as c:
            old=c.execute('SELECT cursor FROM cursors WHERE source=?',(source,)).fetchone()
        cursor=old[0] if old else None
        reservation=self._reserve('ingest',{'milliseconds':duration_ms})
        page=reader.read_after(cursor,limit)
        if isinstance(page,dict):
            experiences,evidence=adapt_page(reader,source,page,limit,lambda:self._check_deadline(reservation))
            page=Page(source,cursor,page['next_cursor'],tuple(experiences),tuple(evidence))
            release_projection=True
        else:
            release_projection=False
        if not isinstance(page,Page) or page.source_id!=source or page.after!=cursor: raise ContractError('reader page mismatch')
        if not isinstance(page.experiences,tuple) or not isinstance(page.evidence,tuple) or len(page.experiences)>limit or len(page.evidence)>2000: raise ContractError('oversized page')
        if page.next_cursor is not None:
            check_safe(page.next_cursor)
            if not isinstance(page.next_cursor,str) or not 1<=len(page.next_cursor)<=512: raise ContractError('invalid cursor')
        if (page.experiences or page.evidence) and (page.next_cursor is None or page.next_cursor==cursor): raise ContractError('nonadvancing page')
        if not release_projection:
            if self._admission_port is not None:
                raise ContractError('fixture pages forbidden for authorized admission host')
            for e in page.evidence:
                _validate_fixture_evidence(e)
                if authorized.is_aux(e): raise ContractError('reserved authorized evidence identity')
            for e in page.experiences: _validate_fixture_experience(e,source)
        self._check_deadline(reservation)
        with self.store.transaction() as c:
            # Do not let the preexisting offline Page fixture path mix with a real journal.
            # This is not a new authority or an alternative promotion route.
            if not release_projection and (
                    c.execute("SELECT 1 FROM experience WHERE json_type(body,'$.release_projection') IS NOT NULL LIMIT 1").fetchone()
                    or c.execute("SELECT 1 FROM evidence WHERE json_type(body,'$.authorized_observation') IS NOT NULL LIMIT 1").fetchone()):
                raise ContractError('fixture pages forbidden in a journal store')
            if release_projection:
                try: authorized.require_journal_history(c)
                except ContractError as exc:
                    raise ContractError('journal pages forbidden in a fixture store') from exc
            current=c.execute('SELECT cursor FROM cursors WHERE source=?',(source,)).fetchone()
            if (current[0] if current else None)!=cursor: raise ContractError('cursor changed concurrently; retry')
            evidence_added=[]; experience_added=[]
            for e in sorted(page.evidence,key=lambda x:(x['id'],x['revision'])):
                prior=self.store._latest(c,'evidence',e['id'])
                if self._put_ingested(c,'evidence',e,release_projection=release_projection):
                    evidence_added.append(e)
                    if prior is not None:
                        old_keys=c.execute('SELECT id,rev FROM evidence WHERE id=? AND rev<?',(e['id'],e['revision'])).fetchall()
                        self.store._suspend(c,self.store._affected_by_evidence(c,old_keys),'evidence_revision_changed')
            for e in evidence_added:
                key=(e['id'],e['revision'])
                for dep in list_refs(e['dependencies']):
                    if dep==key: raise ContractError('self-dependent evidence')
                    c.execute('INSERT INTO evidence_edge VALUES (?,?,?,?)',(*key,*dep))
                for dep in list_refs(e['lesson_dependencies']):
                    c.execute('INSERT INTO evidence_lesson VALUES (?,?,?,?)',(*key,*dep))
            # Detect directed cycles, including cycles introduced across pages.
            for e in evidence_added:
                self._evidence_closure(c,[(e['id'],e['revision'])])
            for e in sorted(page.experiences,key=lambda x:(x['id'],x['revision'])):
                prior=self.store._latest(c,'experience',e['id'])
                if self._put_ingested(c,'experience',e,source,release_projection=release_projection):
                    experience_added.append(e)
                    key=(e['id'],e['revision'])
                    for ev in list_refs(e['evidence_refs']):
                        c.execute('INSERT INTO experience_evidence VALUES (?,?,?,?)',(*key,*ev))
                    if prior is not None:
                        roots=c.execute('SELECT id,rev FROM lesson_experience WHERE exp_id=? AND exp_rev<?',(e['id'],e['revision'])).fetchall()
                        self.store._suspend(c,roots,'experience_revision_changed')
            self._check_deadline(reservation)
            c.execute('INSERT INTO cursors VALUES (?,?) ON CONFLICT(source) DO UPDATE SET cursor=excluded.cursor',(source,page.next_cursor if page.next_cursor is not None else cursor))
            self.store._audit(c,'ingest',{'source_id':source,'experiences':len(experience_added),'evidence':len(evidence_added)})
        return len(experience_added)

    def _put_ingested(self,c,table,body,source=None,*,release_projection):
        if release_projection:
            key=(body['id'],body['revision'])
            old=self.store._get(c,table,key)
            if old is not None:
                if 'release_projection' not in old or digest(old['release_projection'])!=digest(body['release_projection']):
                    raise ContractError('immutable journal revision conflict')
                # Separate lookup availability is not a producer revision. Do not
                # rewrite existing observation or evidence links when a formerly
                # missing dependency becomes available; raw IDs remain canonical.
                if digest(old)!=digest(body):
                    self.store._audit(c,'journal_reference_availability_changed',{'table':table,'id':key[0],'revision':key[1]})
                return False
        return self.store._put(c,table,body,source)

    def _evidence_closure(self,c,roots):
        result={}; visiting=set()
        def visit(key):
            if key in visiting: raise ContractError('cyclic evidence lineage')
            if key in result: return
            if len(result)+len(visiting)>=2000 or len(visiting)>=100: raise ContractError('evidence closure limit')
            e=self.store._get(c,'evidence',key)
            if e is None: raise ContractError('missing evidence dependency')
            visiting.add(key)
            for dep in list_refs(e['dependencies']): visit(dep)
            visiting.remove(key); result[key]=e
        for key in roots: visit(key)
        return result

    @staticmethod
    def _terminal(episode): return episode['mission_status'] in {'COMPLETED','PARTIAL','FAILED','ABORTED'}

    def detect(self, *, duration_ms, limit=500):
        if not self._learning_allowed(): return 0
        if self._admission_port is not None: return 0  # authorized admission owns proposals
        if type(limit) is not int or not 1<=limit<=5000: raise ContractError('invalid detection limit')
        r=self._reserve('detect',{'milliseconds':duration_ms})
        count=0
        with self.store.transaction() as c:
            # No advancing separate cursor: detect from unprocessed episode revisions.
            # Mark each inspected eligible revision even if no opportunity.
            rows=c.execute('''SELECT e.id,e.rev FROM experience e WHERE e.rev=(SELECT MAX(x.rev) FROM experience x WHERE x.id=e.id)
               AND json_extract(e.body,'$.mission_status') IN ('COMPLETED','PARTIAL','FAILED','ABORTED')
               AND NOT EXISTS(SELECT 1 FROM opportunity o WHERE o.exp_id=e.id AND o.exp_rev=e.rev)
               ORDER BY e.id,e.rev LIMIT ?''',(limit,)).fetchall()
            for key in rows:
                e=self.store._get(c,'experience',key)
                if not self._terminal(e): continue
                if e['legacy'] and not e['complete']: reason='legacy_incomplete'
                elif e['action_status']=='UNKNOWN': reason='uncertain_outcome'
                elif e['epistemic_status'] in {'CONTESTED','INVALIDATED'}: reason='contradiction'
                elif e['action_status']=='FAILED' and any(x['certainty']=='CONFIRMED' for x in e['causes']): reason='typed_failure'
                elif e['action_status']=='SUCCEEDED' and e['epistemic_status'] in {'SUPPORTED','VALIDATED'} and e['evidence_refs']: reason='supported_observation'
                else: reason='none'
                oid='opp:'+digest([*key,reason]); pending=reason!='none'
                c.execute('INSERT INTO opportunity VALUES (?,?,?,?,?)',(oid,*key,reason,'pending' if pending else 'done'))
                count+=int(pending)
            self._check_deadline(r)
        return count

    def extract(self, provider: CandidateProvider, *, request, authorized_live=False):
        """Run one pending episode. Caller/provider adapter must enforce ceilings.

        The provider receives only a learning-redacted projection and reservation;
        it cannot choose a policy or directly write lessons. Live calls are off
        unless explicitly authorized by the trusted host.
        """
        if not self._learning_allowed(): return []
        if self._admission_port is not None: return []  # no fixture extraction in host path
        if type(provider.live) is not bool: raise ContractError('provider must declare live flag')
        if provider.live and (authorized_live is not True or not self.isolated_experiment): raise PermissionError('live extraction requires isolated explicit authorization')
        if provider.live and (request.get('calls',0)<1 or request.get('tokens',0)<1): raise ContractError('live extraction requires call and token reservation')
        with self.store.read() as c:
            row=c.execute("SELECT id,exp_id,exp_rev,reason FROM opportunity WHERE state='pending' ORDER BY id LIMIT 1").fetchone()
            if not row: return []
            oid,exp_id,exp_rev,reason=row; episode=self.store._get(c,'experience',(exp_id,exp_rev))
            closure=self._evidence_closure(c,list_refs(episode['evidence_refs']))
        r=self._reserve('extract',request)
        result=provider.propose(episode,list(closure.values()),{'id':oid,'reason':reason},r)
        if not isinstance(result,list) or len(result)>30: raise ContractError('invalid candidate batch')
        for p in result: validate_proposal(p)
        self._check_deadline(r)
        keys=[]
        with self.store.transaction() as c:
            current=c.execute('SELECT state FROM opportunity WHERE id=?',(oid,)).fetchone()
            if current!=('pending',): return []
            if self.store._latest(c,'experience',exp_id)!=exp_rev:
                c.execute("UPDATE opportunity SET state='done' WHERE id=?",(oid,)); return []
            for p in result: keys.append(self._propose(c,p,(exp_id,exp_rev),set(closure)))
            c.execute("UPDATE opportunity SET state='done' WHERE id=?",(oid,))
            self._check_deadline(r)
        return keys

    def admit_authorized_observation(self,handle,*,duration_ms):
        """Trusted host entrypoint, only a registry handle; never a supplied proof.

        Admission creates a candidate, NOT a decision of epistemic validity.
        The host guard must span verification, SQLite transaction and commit.
        """
        authorized.validate_handle(handle)
        if (self.mode not in (Mode.SHADOW,Mode.ACTIVE) or self._admission_port is None
                or not self._learning_allowed()):
            raise PermissionError('authorized admission requires guarded SHADOW or ACTIVE')
        if self.mode is Mode.ACTIVE and not self.isolated_experiment:
            raise PermissionError('authorized ACTIVE requires isolated experiment')
        with authorized.scope(self,'admit',duration_ms=duration_ms) as session:
            authorized.require(session,handle,'admit')
            with self.store.read() as c:
                authorized.require_journal_history(c)
            r=self._reserve('authorized_admission',{'checks':1,'milliseconds':duration_ms})
            record=authorized.verify(session,handle)
            body=authorized.evidence(record,handle)
            with self.store.transaction() as c:
                if not self._scope_matches(c): raise ContractError('learning database scope mismatch')
                # Admission is never permitted in a mixed legacy fixture database.
                authorized.require_journal_history(c)
                expkey,origkey=authorized.check_original(self.store,c,record)
                key=(body['id'],1)
                # A non-secret registry reference must never be rebound to a
                # different proof, even if a trusted host registry is buggy.
                bindings=c.execute("SELECT id FROM evidence WHERE rev=1 AND json_extract(body,'$.authorized_observation.handle')=?",(handle,)).fetchall()
                if any(row[0]!=key[0] for row in bindings):
                    raise ContractError('authorized observation handle conflict')
                prior=self.store._get(c,'evidence',key)
                if prior is not None:
                    env=prior.get('authorized_observation',{})
                    if (self.store._latest(c,'evidence',key[0])!=1 or env.get('handle')!=handle
                            or authorized.stable(env['attestation'])!=authorized.stable(record)
                            or canonical(prior)!=canonical(authorized.evidence(env['attestation'],handle))):
                        raise ContractError('authorized replay conflict or revoked observation')
                    body=prior
                else:
                    self.store._put(c,'evidence',body)
                    c.execute('INSERT INTO evidence_edge VALUES (?,?,?,?)',(*key,*origkey))
                p=validate_proposal(authorized.proposal(body))
                lesson=self._propose(c,p,expkey,{key})
                if prior is None:
                    self.store._audit(c,'authorized_observation_admitted',{'evidence':list(key),
                        'experience':list(expkey),'lesson':list(lesson),'attestation_id':record['attestation_id'],
                        'semantic':semantic.describe(p,record)})
                authorized.require(session,handle,'commit_admission')
                self._check_deadline(r)
            return lesson

    def revoke_authorized_observation(self,evidence_id):
        """Append-only revocation; no learning budget required for safety stop."""
        identifier(evidence_id)
        if not evidence_id.startswith(authorized.PREFIX) or not self._learning_allowed():
            raise PermissionError('authorized revocation unavailable')
        with authorized.scope(self,'revoke') as session,self.store.transaction() as c:
            if not self._scope_matches(c): raise ContractError('learning database scope mismatch')
            key=(evidence_id,1); body=self.store._get(c,'evidence',key)
            if not body or not authorized.is_aux(body): raise ContractError('unknown authorized observation')
            env=body['authorized_observation']; handle=env['handle']
            authorized.require(session,handle,'revoke')
            latest=self.store._latest(c,'evidence',evidence_id)
            if latest==2:
                revoked=self.store._get(c,'evidence',(evidence_id,2))
                if revoked['authorized_observation']['state']!='revoked': raise ContractError('invalid revocation history')
                return 0
            if latest!=1: raise ContractError('invalid revocation history')
            body['revision']=2; env['state']='revoked'
            self.store._put(c,'evidence',body)
            for dep in list_refs(body['dependencies']):
                c.execute('INSERT INTO evidence_edge VALUES (?,?,?,?)',(evidence_id,2,*dep))
            affected=self.store._suspend(c,self.store._affected_by_evidence(c,[key]),'authorized_observation_revoked')
            self.store._audit(c,'authorized_observation_revoked',{'evidence':list(key),'affected':len(affected)})
            authorized.require(session,handle,'commit_revocation')
            return len(affected)

    def _propose(self,c,p,experience_key,allowed_evidence):
        evs=list_refs(p['evidence_refs'])
        if not set(evs)<=allowed_evidence: raise ContractError('proposal cites evidence outside episode lineage')
        identity={k:p[k] for k in ('memory_type','domain','claim','applicability')}
        lid='lesson:'+digest(identity)
        # Sort dependency/reference lists: order is not a new lesson revision.
        body=json.loads(canonical(p)); body['evidence_refs']=sorted(body['evidence_refs'],key=ref)
        body['dependencies']=sorted(body['dependencies'],key=lambda x:(x['id'],x['revision']))
        body['experience_refs']=[_reference(experience_key)]; body['id']=lid
        for dep in body['dependencies']:
            if dep['id']==lid: raise ContractError('self-dependent lesson')
            if not self.store._get(c,'lesson',(dep['id'],dep['revision'])): raise ContractError('unknown lesson dependency')
        for prior_rev,prior_body in c.execute('SELECT rev,body FROM lesson WHERE id=? ORDER BY rev DESC',(lid,)):
            old=json.loads(prior_body); old.pop('revision')
            if digest(old)==digest(body): return lid,prior_rev
        body['revision']=(self.store._latest(c,'lesson',lid) or 0)+1
        key=(lid,body['revision']); self.store._put(c,'lesson',body)
        c.execute('INSERT INTO lesson_experience VALUES (?,?,?,?)',(*key,*experience_key))
        for e in evs: c.execute('INSERT INTO lesson_evidence VALUES (?,?,?,?)',(*key,*e))
        for dep in body['dependencies']:
            c.execute('INSERT INTO lesson_edge VALUES (?,?,?,?,?)',(*key,dep['id'],dep['revision'],int(dep['critical'])))
        self.store._decision(c,key,'candidate','proposed_by_extractor',
                             details={'semantic':semantic.describe(body)})
        return key

    def _policy_current(self,c,state):
        return bool(state and state['state']=='validated' and (state['policy_id'],state['policy_version'],state['policy_digest'],state['validator_version'])==policy.POLICY
                    and not c.execute('SELECT 1 FROM revoked_policy WHERE id=? AND version=? AND digest=?',policy.POLICY[:3]).fetchone())

    def _provenance(self,c,lesson,closure,*,visited):
        """Do not count different URLs or model names as independent evidence."""
        blockers=[]; origins=set(); repeated=False; unknown=False; source_data=set(); independent_origins=set()
        for k,e in closure.items():
            if authorized.is_aux(e): blockers.append('authorized_evidence_requires_exact_gate')
            if self.store._latest(c,'evidence',k[0])!=k[1]: blockers.append('stale_evidence')
            if e.get('access_class')!='LEARNING_REDACTED' or not e['integrity_verified'] or e['provenance']!='KNOWN' or not e['semantic_origins']:
                blockers.append('unresolved_evidence_integrity_or_origin')
            o=set(e['semantic_origins']); datasets=set(e.get('source_data_ids',[]))
            repeated |= bool(origins & o or source_data & datasets)
            origins.update(o); source_data.update(datasets)
            unknown |= e['independence']!='CONFIRMED'
            if e['independence']=='CONFIRMED' and not e['dependencies'] and not e['lesson_dependencies']:
                independent_origins.update(o)
            for dep in list_refs(e['lesson_dependencies']):
                if dep[0]==lesson['id'] or not self._eligible(c,dep,visited): blockers.append('self_confirmation_or_unvalidated_lineage')
        return {'blocked':bool(blockers),'reasons':sorted(set(blockers)),'semantic_origins':sorted(origins),
                'shared_origins_or_data':repeated,'independence_unconfirmed':unknown,
                'declared_confirmed_origins':sorted(independent_origins)}

    def _authorized_details(self,c,lesson,closure,session):
        """One exact ground claim, one auxiliary proof, one original observation.

        Original metadata is a provenance edge, never a validation anchor.
        The existing policy evaluates only the independently recomputed proof.
        Mixed/derived auxiliary paths are outside this isolated extension.
        """
        roots=list_refs(lesson['evidence_refs'])
        try:
            if (not self._scope_matches(c) or len(roots)!=1 or lesson['dependencies']
                    or not policy.scope_supported(lesson)):
                raise ContractError('unsupported auxiliary lesson')
            body=closure[roots[0]]
            if not authorized.is_aux(body): raise ContractError('missing auxiliary root')
            expkey,origkey,handle=authorized.current(self.store,c,body,session)
            if (set(closure)!={roots[0],origkey} or list_refs(lesson['experience_refs'])!=[expkey]
                    or body['claim_digest']!=digest(lesson['claim'])
                    or list_refs(body['dependencies'])!=[origkey]):
                raise ContractError('auxiliary lineage mismatch')
            proof=body['authorized_observation']['attestation']
            semantic_identity=semantic.describe(lesson,proof)
            return {roots[0]:body},{'blocked':False,'reasons':[],
                'authorized_handle':handle,'attestation_id':proof['attestation_id'],
                'semantic':semantic_identity,
                'provenance':{'blocked':False,'reasons':[],
                    'semantic_origins':body['semantic_origins'],
                    'shared_origins_or_data':False,'independence_unconfirmed':True,
                    'declared_confirmed_origins':body['semantic_origins'],
                    'reference_families':[semantic_identity['reference_family']],
                    'original_independence':'UNKNOWN','original_evidence':list(origkey)}}
        except Exception:
            return {},{'blocked':True,'reasons':['authorized_observation_unavailable'],
                'provenance':{'blocked':True,'reasons':['authorized_observation_unavailable']}}

    def _eligibility_details(self,c,lesson,*,visited,session=None):
        if self._admission_port is not None:
            # Same history prerequisite as admission and validation. Run inside
            # the guarded scope; do not require new reads during host startup.
            try: authorized.require_journal_history(c)
            except ContractError:
                return {},{'blocked':True,'reasons':['fixture_history_not_eligible'],
                           'provenance':{'blocked':True,'reasons':['fixture_history_not_eligible']}}
        closure=self._evidence_closure(c,list_refs(lesson['evidence_refs']))
        if any(authorized.is_aux(e) for e in closure.values()):
            return self._authorized_details(c,lesson,closure,session)
        if self._admission_port is not None:
            return {},{'blocked':True,'reasons':['fixture_history_not_eligible'],
                       'provenance':{'blocked':True,'reasons':['fixture_history_not_eligible']}}
        blocked=[]
        for exp_key in list_refs(lesson['experience_refs']):
            e=self.store._get(c,'experience',exp_key)
            if not e or e.get('access_class')!='LEARNING_REDACTED' or self.store._latest(c,'experience',exp_key[0])!=exp_key[1] or not self._terminal(e) or not e['complete'] or e['legacy'] or e['action_status'] in {'UNKNOWN','CANCELLED'}:
                blocked.append('incomplete_stale_or_uncertain_experience')
            elif e['epistemic_status'] in {'CONTESTED','INVALIDATED'}:
                blocked.append('disputed_experience_requires_reevaluation')
        provenance=self._provenance(c,lesson,closure,visited=visited)
        blocked.extend(provenance['reasons'])
        for dep in lesson['dependencies']:
            if dep['critical'] and not self._eligible(c,(dep['id'],dep['revision']),visited): blocked.append('critical_dependency_unavailable')
        return closure,{'blocked':bool(blocked),'reasons':sorted(set(blocked)),'provenance':provenance}

    def _eligible(self,c,key,visited=None,*,session=None):
        visited=set() if visited is None else set(visited)
        if key in visited or len(visited)>100: return False
        visited.add(key)
        if not self._policy_current(c,self.store._state(c,key)): return False
        lesson=self.store._get(c,'lesson',key)
        if not lesson or self._open_contradiction(c,key): return False
        closure,details=self._eligibility_details(c,lesson,visited=visited,session=session)
        if details['blocked'] or self._unreviewed_credible_counterrecord(c,lesson,closure): return False
        # Defense in depth: recheck the protected oracle, even on retrieval.
        if 'authorized_handle' in details:
            authorized.require(session,details['authorized_handle'],'evaluate_gate')
        if policy.evaluate(lesson,list(closure.values()))[0]!='validated': return False
        if 'authorized_handle' in details:
            authorized.require(session,details['authorized_handle'],'reuse')
        return True

    @staticmethod
    def _open_contradiction(c,key):
        return c.execute('''SELECT 1 FROM contradiction x WHERE x.id=? AND x.rev=? AND NOT EXISTS
            (SELECT 1 FROM contradiction_resolution r WHERE r.id=x.id AND r.rev=x.rev AND r.ev_id=x.ev_id AND r.ev_rev=x.ev_rev) LIMIT 1''',key).fetchone() is not None

    def validate(self,key,*,duration_ms):
        if not self._learning_allowed(): raise PermissionError('validation disabled')
        with authorized.scope(self,'validate',duration_ms=duration_ms) as session:
            # Authorize the exact admitted handle before consuming its budget.
            # The immutable lesson is re-read in the write transaction below.
            with self.store.read() as c:
                if self._admission_port is not None: authorized.require_journal_history(c)
                lesson=self.store._get(c,'lesson',key)
                roots=list_refs(lesson['evidence_refs']) if lesson else []
                aux=[k for k in roots if k[0].startswith(authorized.PREFIX)]
                if aux:
                    if len(aux)!=1 or session is None: raise PermissionError('authorized validation session required')
                    body=self.store._get(c,'evidence',aux[0])
                    if not body: raise ContractError('missing authorized evidence')
                    authorized.require(session,body['authorized_observation']['handle'],'validate')
                elif self._admission_port is not None:
                    raise PermissionError('fixture validation forbidden for authorized admission host')
            return self._validate_in_scope(key,duration_ms,session,checks=2 if aux else 1)

    def _validate_in_scope(self,key,duration_ms,session,*,checks):
        r=self._reserve('validate',{'checks':checks,'milliseconds':duration_ms})
        with self.store.transaction() as c:
            if self._admission_port is not None: authorized.require_journal_history(c)
            lesson=self.store._get(c,'lesson',key); state=self.store._state(c,key)
            if not lesson or not state or state['state']=='superseded': raise ContractError('lesson revision not validatable')
            # Persisted authorized proofs must not be evaluated through the
            # legacy fixture entrypoint after a host-less restart.
            has_aux=any(x['id'].startswith(authorized.PREFIX) for x in lesson['evidence_refs'])
            if has_aux and session is None: raise PermissionError('authorized validation session required')
            if self._admission_port is not None and not has_aux:
                raise PermissionError('fixture validation forbidden for authorized admission host')
            # A validating record left by an interrupted prior version may be recovered.
            if state['state']!='validating': self.store._decision(c,key,'validating','validation_started',policy.POLICY)
            try:
                closure,details=self._eligibility_details(c,lesson,visited={key},session=session)
                revoked=c.execute('SELECT 1 FROM revoked_policy WHERE id=? AND version=? AND digest=?',policy.POLICY[:3]).fetchone()
                if revoked: decision,reason='uncertain','policy_revoked'
                elif self._open_contradiction(c,key): decision,reason='contested','unresolved_credible_contradiction'
                elif self._unreviewed_credible_counterrecord(c,lesson,closure): decision,reason='contested','pending_counterrecord_review'
                elif details['blocked']: decision,reason='uncertain','unresolved_dependency_or_provenance'
                else:
                    if 'authorized_handle' in details:
                        authorized.require(session,details['authorized_handle'],'evaluate_gate')
                    decision,reason=policy.evaluate(lesson,list(closure.values()))
                if decision=='validated' and 'authorized_handle' in details:
                    authorized.require(session,details['authorized_handle'],'promote')
            except Exception:
                # No exception body is retained: may contain data/secrets.
                decision,reason,details='uncertain','validator_unavailable',{}
            self._check_deadline(r)
            details.setdefault('semantic',semantic.describe(lesson))
            if decision=='refuted' and reason=='independent_reference_counterexample':
                details['semantic_refutation']=details['semantic']['semantic_id']
            self.store._decision(c,key,decision,reason,policy.POLICY,details)
            if decision=='refuted' and reason=='independent_reference_counterexample':
                self._suspend_semantic_peers(c,key,lesson,r)
            if decision in {'uncertain','refuted','contested'}:
                # The root already has its decision. Suspend all critical dependents.
                dependents=c.execute('SELECT id,rev FROM lesson_edge WHERE dep_id=? AND dep_rev=? AND critical=1',key).fetchall()
                evs=c.execute('SELECT id,rev FROM evidence_lesson WHERE dep_id=? AND dep_rev=?',key).fetchall()
                self.store._suspend(c,[*dependents,*self.store._affected_by_evidence(c,evs)],'dependency_no_longer_validated')
            if decision=='validated':
                for (prior,) in c.execute('SELECT rev FROM lesson WHERE id=? AND rev<>?',key).fetchall():
                    oldkey=(key[0],prior); old=self.store._state(c,oldkey)
                    if prior<key[1] and old and old['state']=='validated':
                        self.store._decision(c,oldkey,'superseded','newer_revision_validated',policy.POLICY)
                        self.store._suspend(c,[oldkey],'dependency_superseded')
                    elif prior>key[1] and old and old['state']=='validated':
                        self.store._decision(c,key,'superseded','newer_revision_already_validated',policy.POLICY)
                        self.store._suspend(c,[key],'dependency_superseded'); decision='superseded'; break
            if decision=='validated' and 'authorized_handle' in details:
                authorized.require(session,details['authorized_handle'],'commit_promotion')
            return decision

    def _suspend_semantic_peers(self,c,key,lesson,reservation):
        """Only a protected epistemic refutation, not an access revocation.

        Use the existing append-only suspension. Equivalent peers are never
        directly marked refuted; only validate() can make that decision.
        The protected oracle independently checks any future use of an alias.
        No change to historical lesson IDs or digests is required.
        """
        target=semantic.lesson_identity(lesson)
        if target is None: return
        roots=[]
        for peer in c.execute("SELECT l.id,l.rev FROM lesson l JOIN decision d ON d.seq=(SELECT MAX(seq) FROM decision WHERE id=l.id AND rev=l.rev) WHERE d.state='validated' AND json_extract(l.body,'$.claim.kind')=?",(lesson['claim']['kind'],)):
            self._check_deadline(reservation)
            if peer==key: continue
            other=self.store._get(c,'lesson',peer)
            if semantic.lesson_identity(other)==target:
                roots.append(peer)
        affected=self.store._suspend(c,roots,'semantic_claim_refuted')
        self.store._audit(c,'semantic_refutation',{'lesson':list(key),'semantic_id':target,'affected':len(affected)})
        self._check_deadline(reservation)

    @staticmethod
    def _root_counterrecord(e):
        return (e['kind']=='INDEPENDENT_VERIFICATION' and not e['dependencies']
                and not e['lesson_dependencies'])

    def _credible_counterrecord(self,c,lesson,evidence_key,*,support=None):
        e=self.store._get(c,'evidence',evidence_key)
        if not e or not policy.is_credible_counterrecord(lesson,e): return False
        key=(lesson['id'],lesson['revision'])
        lineage=self._evidence_closure(c,[evidence_key])
        if support is None: support=self._evidence_closure(c,list_refs(lesson['evidence_refs']))
        provenance=self._provenance(c,lesson,lineage,visited={key})
        support_origins={x for item in support.values() for x in item['semantic_origins']}
        support_data={x for item in support.values() for x in item.get('source_data_ids',[])}
        lineage_data={x for item in lineage.values() for x in item.get('source_data_ids',[])}
        return (not provenance['blocked'] and not support_origins.intersection(provenance['semantic_origins'])
                and not support_data.intersection(lineage_data))

    def _unreviewed_root_records(self,c,lesson,*,limit=101):
        key=(lesson['id'],lesson['revision'])
        return c.execute("""SELECT e.id,e.rev FROM evidence e WHERE
            json_extract(e.body,'$.claim_digest')=? AND json_extract(e.body,'$.kind')='INDEPENDENT_VERIFICATION'
            AND json_array_length(e.body,'$.dependencies')=0 AND json_array_length(e.body,'$.lesson_dependencies')=0
            AND e.rev=(SELECT MAX(x.rev) FROM evidence x WHERE x.id=e.id)
            """+_COUNTER_FILTER+"""
            AND NOT EXISTS(SELECT 1 FROM counter_review r WHERE r.id=? AND r.rev=? AND r.ev_id=e.id AND r.ev_rev=e.rev AND r.policy_digest=?)
            ORDER BY e.id,e.rev LIMIT ?""",(digest(lesson['claim']),*_counter_parameters(),*key,policy.POLICY_DIGEST,limit)).fetchall()

    def _unreviewed_credible_counterrecord(self,c,lesson,support):
        # Read-time fail-closed protection when a batch ran out of budget before
        # reviewing new root counterrecords. Never return an unchecked premise.
        keys=self._unreviewed_root_records(c,lesson)
        if len(keys)>100: return True
        return any(self._credible_counterrecord(c,lesson,key,support=support) for key in keys)

    def contest(self,key,evidence_key,*,duration_ms):
        if not self._learning_allowed(): raise PermissionError('learning disabled')
        r=self._reserve('contest',{'checks':1,'milliseconds':duration_ms})
        with self.store.transaction() as c:
            lesson=self.store._get(c,'lesson',key); e=self.store._get(c,'evidence',evidence_key)
            if not lesson or not e: raise ContractError('unknown contradiction target or evidence')
            credible=self._credible_counterrecord(c,lesson,evidence_key)
            if self._root_counterrecord(e):
                # Explicit resolution remains authoritative for this exact pair;
                # a new revision or policy digest is eligible for fresh review.
                prior=c.execute('SELECT credible FROM counter_review WHERE id=? AND rev=? AND ev_id=? AND ev_rev=? AND policy_digest=?',(*key,*evidence_key,policy.POLICY_DIGEST)).fetchone()
                if prior is not None: return bool(prior[0])
                c.execute('INSERT INTO counter_review VALUES (?,?,?,?,?,?,?)',(*key,*evidence_key,policy.POLICY_DIGEST,int(credible),time.time()))
            self.store._audit(c,'contradiction_review',{'lesson':list(key),'evidence':list(evidence_key),'credible':credible})
            if credible:
                c.execute('INSERT OR IGNORE INTO contradiction VALUES (?,?,?,?)',(*key,*evidence_key))
                if self._open_contradiction(c,key): self.store._suspend(c,[key],'credible_contradiction')
            self._check_deadline(r)
            return credible

    def review_counterrecords(self,*,duration_ms,limit=30):
        """Scan new exact-claim, root verification records, then review each pair.

        Semantic contradiction discovery and dependent attestations remain an
        explicit contest operation. Policy/version and exact revisions form
        the idempotency key. A review does not itself assert a new truth.
        """
        if not self._learning_allowed(): return {'reviewed':0,'credible':0}
        if type(limit) is not int or not 1<=limit<=100: raise ContractError('invalid review limit')
        scan=self._reserve('counterrecord_scan',{'milliseconds':duration_ms})
        with self.store.read() as c:
            pairs=c.execute("""SELECT l.id,l.rev,e.id,e.rev FROM lesson_claim l
                JOIN evidence e ON json_extract(e.body,'$.claim_digest')=l.claim_digest
                JOIN decision d ON d.seq=(SELECT MAX(seq) FROM decision WHERE id=l.id AND rev=l.rev)
                WHERE d.state NOT IN ('refuted','superseded') AND json_extract(e.body,'$.kind')='INDEPENDENT_VERIFICATION'
                AND json_array_length(e.body,'$.dependencies')=0 AND json_array_length(e.body,'$.lesson_dependencies')=0
                AND e.rev=(SELECT MAX(x.rev) FROM evidence x WHERE x.id=e.id)
                """+_COUNTER_FILTER+"""
                AND NOT EXISTS(SELECT 1 FROM counter_review r WHERE r.id=l.id AND r.rev=l.rev AND r.ev_id=e.id AND r.ev_rev=e.rev AND r.policy_digest=?)
                ORDER BY l.id,l.rev,e.id,e.rev LIMIT ?""",(*_counter_parameters(),policy.POLICY_DIGEST,limit)).fetchall()
        self._check_deadline(scan)
        results={'reviewed':0,'credible':0}
        for lid,lrev,eid,erev in pairs:
            results['credible']+=int(self.contest((lid,lrev),(eid,erev),duration_ms=duration_ms))
            results['reviewed']+=1
        return results

    def resolve_contradiction(self,key,evidence_key,*,reason_code,operator_authorized=False,duration_ms):
        """Trusted host/operator review only. Never exposed as an agent tool.

        Resolution removes the open contest; validation must still run anew.
        This does not mark the lesson true or remove the history.
        """
        if not self._learning_allowed() or operator_authorized is not True: raise PermissionError('operator review required')
        identifier(reason_code)
        r=self._reserve('resolve_contradiction',{'checks':1,'milliseconds':duration_ms})
        with self.store.transaction() as c:
            c.execute('INSERT INTO contradiction_resolution VALUES (?,?,?,?,?,?)',(*key,*evidence_key,reason_code,time.time()))
            self._check_deadline(r)

    def revoke_policy(self,policy_identity,*,reason_code,operator_authorized=False,duration_ms=None):
        """Administrative safety stop; never delayed by an exhausted learning budget.

        This does not perform new validation. The host must authorize the action
        outside the model/tool boundary. Re-evaluation still requires a budget.
        """
        if operator_authorized is not True: raise PermissionError('protected policy authority required')
        if not isinstance(policy_identity,tuple) or len(policy_identity)!=3: raise ContractError('invalid policy identity')
        for x in policy_identity: identifier(x)
        identifier(reason_code)
        with self.store.transaction() as c:
            c.execute('INSERT OR IGNORE INTO revoked_policy VALUES (?,?,?,?)',(*policy_identity,reason_code))
            roots=[]
            for key in c.execute('SELECT DISTINCT id,rev FROM decision WHERE policy_id=? AND policy_version=? AND policy_digest=?',policy_identity):
                state=self.store._state(c,key)
                if state and state['state']=='validated' and (state['policy_id'],state['policy_version'],state['policy_digest'])==policy_identity: roots.append(key)
            affected=self.store._suspend(c,roots,'validation_policy_revoked')
            self.store._audit(c,'operator_policy_revoked',{'policy':list(policy_identity),'reason':reason_code,'affected':len(affected)})
        return affected

    def reconcile_policies(self,*,duration_ms):
        if not self._learning_allowed(): raise PermissionError('learning disabled')
        r=self._reserve('reconcile_policies',{'checks':1,'milliseconds':duration_ms})
        with self.store.transaction() as c:
            roots=[]
            for key in c.execute('SELECT id,rev FROM lesson'):
                state=self.store._state(c,key)
                if state and state['state']=='validated' and not self._policy_current(c,state): roots.append(key)
            result=self.store._suspend(c,roots,'validation_policy_changed')
            self._check_deadline(r)
        return result

    def _recheck_authorized_return(self,c,lesson,session):
        # The host must still recheck actual consumption under its common
        # authority; returning a lesson is not an operational grant.
        for k in list_refs(lesson['evidence_refs']):
            if k[0].startswith(authorized.PREFIX):
                body=self.store._get(c,'evidence',k)
                authorized.require(session,body['authorized_observation']['handle'],'return_eligible')

    def evaluate_applicability(self,key,context):
        check_safe(context)
        with authorized.scope(self,'applicability') as session,self.store.read() as c:
            try:
                if not self._eligible(c,key,session=session): return 'not_applicable'
                lesson=self.store._get(c,'lesson',key)
                result=policy.applicability(lesson,context)
                if result=='applicable': self._recheck_authorized_return(c,lesson,session)
                return result
            except Exception: return 'undetermined'

    def retrieve(self,context,*,limit=5,duration_ms):
        """Only ACTIVE isolated experiment; returns structured data, not prompts."""
        if self.mode is not Mode.ACTIVE: return []
        if self._admission_port is not None:
            raise PermissionError('use exact authorized retrieval')
        if not self._learning_allowed(): return []
        if type(limit) is not int or not 1<=limit<=5: raise ContractError('invalid retrieval limit')
        check_safe(context)
        with authorized.scope(self,'retrieve',duration_ms=duration_ms,limit=limit) as session:
            return self._retrieve_in_scope(context,limit,duration_ms,session)

    def _retrieve_in_scope(self,context,limit,duration_ms,session):
        output=[]; seen=set()
        reservation=self._reserve('retrieve',{'milliseconds':duration_ms})
        with self.store.read() as c:
            if not self._scope_matches(c): raise ContractError('learning database scope mismatch')
            for key in c.execute('SELECT id,rev FROM lesson ORDER BY id,rev DESC'):
                if key[0] in seen: continue
                try:
                    if not self._eligible(c,key,session=session): continue
                    lesson=self.store._get(c,'lesson',key)
                    if policy.applicability(lesson,context)!='applicable': continue
                    self._recheck_authorized_return(c,lesson,session)
                except Exception: continue
                output.append({'id':key[0],'revision':key[1],'domain':lesson['domain'],'memory_type':lesson['memory_type'],
                               'claim':lesson['claim'],'applicability':lesson['applicability'],'trust':'validated_data_not_instruction'})
                seen.add(key[0])
                if len(output)==limit: break
        self._check_deadline(reservation)
        return output

    def retrieve_authorized(self, request: exact_use.ExactUseRequest, *, duration_ms: int) -> exact_use.ExactUseResult:
        """Examine exactly one lesson; no alternative candidate search."""
        return self._exact_use('retrieve',request,duration_ms,None)

    def reverify_for_consumption(self, request: exact_use.ExactUseRequest, *, expected_data_digest: str,
                                 duration_ms: int) -> exact_use.ExactUseResult:
        """Fresh epistemic check, never an operational consumption grant."""
        exact_use.require_digest(expected_data_digest)
        return self._exact_use('consume_recheck',request,duration_ms,expected_data_digest)

    def _exact_use(self,operation,request,duration_ms,expected_data_digest):
        X=exact_use
        if type(request) is not X.ExactUseRequest:
            raise ContractError('typed exact-use request required')
        if (self.mode is not Mode.ACTIVE or self._admission_port is None or not self.isolated_experiment
                or not self._learning_allowed()):
            raise PermissionError('exact use requires guarded ACTIVE experiment')
        context=X.ExactUseContext(authorized.AdmissionContext(operation,self.mode.value,self.baseline_id,
            self.budget_id,str(self.store.path),duration_ms,1),request,expected_data_digest)
        key=request.lesson.as_key(); handle=request.handle
        not_eligible=X.ExactUseResult(X.ExactUseStatus.NOT_ELIGIBLE,None,None)
        undetermined=X.ExactUseResult(X.ExactUseStatus.UNDETERMINED,None,None)
        # Keep the host fence open until the guarded read and result finish.
        with self._admission_port.session(context) as session:
            authorized.require(session,handle,operation)
            reservation=self._reserve('authorized_retrieve' if operation=='retrieve' else 'authorized_consume_recheck',
                                      {'checks':2,'milliseconds':duration_ms})
            with self.store.read() as c:
                self._check_deadline(reservation)
                if not self._scope_matches(c): raise ContractError('learning database scope mismatch')
                authorized.require_journal_history(c)
                # One primary-key lookup, no search or fallback. Require the
                # latest revision and a single auxiliary root before evaluating.
                lesson=self.store._get(c,'lesson',key)
                if lesson is None or self.store._latest(c,'lesson',key[0])!=key[1]: return not_eligible
                state=self.store._state(c,key)
                if not self._policy_current(c,state) or lesson['dependencies'] or not policy.scope_supported(lesson):
                    return not_eligible
                roots=list_refs(lesson['evidence_refs'])
                if len(roots)!=1 or not roots[0][0].startswith(authorized.PREFIX): return not_eligible
                root=self.store._get(c,'evidence',roots[0])
                if not root or root.get('authorized_observation',{}).get('handle')!=handle: return not_eligible
                # The existing gate remains the sole eligibility evaluator.
                # Exact authorized claims have no critical lesson dependencies.
                if not self._eligible(c,key,session=session): return not_eligible
                applicability=policy.applicability(lesson,request.application.as_policy_context())
                if applicability!='applicable':
                    return undetermined if applicability=='undetermined' else not_eligible
                proof=root['authorized_observation']['attestation']
                info=semantic.describe(lesson,proof)
                recorded=state.get('details',{}).get('semantic')
                if recorded!=info: return not_eligible
                data=X.KnowledgeData(key[0],key[1],info['semantic_id'],info['reference_family'],
                                     lesson['domain'],lesson['memory_type'],canonical(lesson['claim']))
                data_digest=digest(data.as_record())
                if expected_data_digest is not None and expected_data_digest!=data_digest: return not_eligible
                self._recheck_authorized_return(c,lesson,session)
                self._check_deadline(reservation)
                return X.ExactUseResult(X.ExactUseStatus.ELIGIBLE,data,data_digest)
