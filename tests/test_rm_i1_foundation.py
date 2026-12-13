"""M-022: cumulative functional coverage of the original M-012 §18.3 families.

All values are synthetic. I1-T15 additionally requires the external B2 Git-tree
additivity proof in the qualification evidence; this suite alone is not that proof.
"""
import ast
from dataclasses import FrozenInstanceError, replace
from fractions import Fraction
import hashlib
import itertools
from pathlib import Path
import unittest

from resource_management import (
    VERSION, REASON_CODE_VERSION, Catalog, CompetencyProfile, ContractError,
    CostEstimate, KnowledgeState as K, Observation, QuotaScope, ResourceDescriptor,
    ResourceKey, ResourceKind as R, ResourceSnapshot, ScopeKind, Unit, WeightedScore,
    SourceKind, ReasonCode as RC, Freshness, AdministrativeState, ResourceVersion,
    ModelFamily, RouteMapping, QuotaObservation, Tariff, EvaluationSuite,
    ApprovalStatus, Compatibility, compatibility, canonical, digest, weighted_score,
)
from resource_management.contracts import MAX_INT

CFG = 'a' * 64
SETTINGS = 'b' * 64
AT = '2026-01-01T00:00:00Z'
BEFORE = '2025-12-31T23:59:59Z'
END = '2026-01-01T00:00:01Z'
MID = '2026-01-01T00:00:00.500Z'
SUITE = EvaluationSuite('synthetic-suite', 'suite-r1')
ROOT = Path(__file__).resolve().parents[1]


def key(provider='synthetic', native='model-A', kind=R.MODEL_CLOUD):
    return ResourceKey(kind, provider, native)


def obs(state=K.KNOWN, value=True, unit=Unit.BOOLEAN, **kw):
    reason = RC.UNKNOWN_VALUE if state is K.UNKNOWN else RC.NOT_APPLICABLE if state is K.NOT_APPLICABLE else RC.NONE
    data = dict(value=value, unit=unit, knowledge_state=state,
                source_kind=SourceKind.CATALOG, source_ref='fixture', observed_at=AT,
                valid_until=END, method_revision='method-r1' if state is K.ESTIMATED else None,
                reason_code=reason)
    data.update(kw)
    return Observation(**data)


def descriptor(k=None, **kw):
    k = k or key()
    model = k.kind in (R.MODEL_LOCAL, R.MODEL_CLOUD, R.SPECIALIST)
    config = kw.pop('config_digest', CFG)
    version = kw.pop('resource_version', ResourceVersion('r1', config, 'adapter-r1') if type(config) is str else K.UNKNOWN)
    data = dict(key=k, resource_version=version, config_digest=config, detected=obs(),
                qualified=obs(), permitted=obs(), quota_scopes=(), capabilities=('math', 'text'),
                input_modalities=('text',), output_modalities=('text',), adapter_ref='fixture-adapter',
                qualification_ref='fixture-qualification', administrative_state=AdministrativeState.ENABLED,
                model_family=K.UNKNOWN if model else K.NOT_APPLICABLE,
                context_limit=obs(K.UNKNOWN if model else K.NOT_APPLICABLE, None, Unit.TOKENS),
                output_limit=obs(K.UNKNOWN if model else K.NOT_APPLICABLE, None, Unit.TOKENS),
                settings_revision='settings-r1', settings_digest=SETTINGS,
                route_mapping=K.UNKNOWN)
    data.update(kw)
    return ResourceDescriptor(**data)


def profile(**kw):
    scores = kw.pop('scores', (('math', 8000), ('coding', 6000)))
    data = dict(model=key(), resource_version=ResourceVersion('r1', CFG, 'adapter-r1'),
                evaluation_suite=SUITE, settings_digest=SETTINGS, profile_id='profile-1', scores=scores,
                sample_counts=tuple((name, 2) for name, _ in scores),
                uncertainty=tuple((name, obs(K.UNKNOWN, None, Unit.BASIS_POINTS)) for name, _ in scores),
                approval_status=ApprovalStatus.APPROVED, approval_ref='approval-1',
                evidence_references=('evaluation-1', 'evaluation-2'))
    data.update(kw)
    return CompetencyProfile(**data)


def score(p, d=None, w=(('math', 7500), ('coding', 2500)), approved=None, suite=SUITE):
    return weighted_score(p, d or descriptor(), w, required_suite=suite,
                          approved_profile_digests=(p.fingerprint(),) if approved is None else approved)


def quota(scope=None, unit=Unit.RPM):
    scope = scope or QuotaScope('synthetic', ScopeKind.SHARED, 'account')
    return QuotaObservation(scope, obs(value=30, unit=unit), obs(value=2, unit=unit), obs(value=28, unit=unit))


def snapshot(**kw):
    data = dict(snapshot_id='snapshot-1', resource=key(), resource_version=ResourceVersion('r1', CFG, 'adapter-r1'),
                catalog_revision='catalog-r1', policy_revision='policy-r1', availability=obs(),
                qualification=obs(), permission=obs(K.UNKNOWN, None), quotas=(quota(),),
                ram=obs(K.UNKNOWN, None, Unit.BYTES), vram=obs(K.NOT_APPLICABLE, None, Unit.BYTES),
                concurrency=obs(K.UNKNOWN, None, Unit.COUNT), tariff=K.UNKNOWN, cost_estimate=K.UNKNOWN,
                latency_observations=(), latency_estimate=obs(K.UNKNOWN, None, Unit.MILLISECONDS),
                approved_profile_ref='profile-1', observed_at=AT, valid_until=END)
    data.update(kw)
    return ResourceSnapshot(**data)


class RMFoundationTests(unittest.TestCase):
    def test_I1_T01_import_isolation(self):
        allowed = {'dataclasses', 'enum', 'hashlib', 'json', 're', 'fractions', 'datetime'}
        local = {'contracts', 'catalog', 'competency'}
        router_package_imports = (('contracts', 'rm'), ('capacity', 'cap'),
                                  ('telemetry', 'tel'), ('competency', 'comp'))
        router_path = ROOT/'resource_management'/'router.py'

        def import_from_allowed(path, node):
            if node.level == 1:
                if node.module is None:
                    imports = tuple((alias.name, alias.asname) for alias in node.names)
                    return (path == router_path
                            and imports == router_package_imports)
                return node.module in local
            return node.module in allowed

        self.assertTrue(import_from_allowed(router_path, ast.ImportFrom(
            module=None, names=[ast.alias(name=name, asname=alias)
                                for name, alias in router_package_imports], level=1)))
        negative_imports = (
            (router_path, ast.ImportFrom(module=None,
                names=[ast.alias(name='contracts', asname='rm'), ast.alias(name='os', asname='os')], level=1)),
            (router_path, ast.ImportFrom(module=None,
                names=[ast.alias(name='contracts', asname=None)], level=1)),
            (router_path, ast.ImportFrom(module='router', names=[ast.alias(name='plan')], level=1)),
            (ROOT/'resource_management'/'capacity.py', ast.ImportFrom(module=None,
                names=[ast.alias(name='contracts', asname='rm')], level=1)),
            (router_path, ast.ImportFrom(module=None,
                names=[ast.alias(name='contracts', asname='rm')], level=2)),
        )
        for path, node in negative_imports:
            with self.subTest(path=path.name, node=ast.dump(node)):
                self.assertFalse(import_from_allowed(path, node))

        for path in (ROOT / 'resource_management').glob('*.py'):
            tree = ast.parse(path.read_text(encoding='utf-8'))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    self.assertTrue(all(n.name in allowed for n in node.names))
                elif isinstance(node, ast.ImportFrom):
                    self.assertTrue(import_from_allowed(path, node), ast.dump(node))
                elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                    self.assertNotIn(node.func.id, {'open', 'exec', 'eval', '__import__', 'compile'})
                elif isinstance(node, ast.Attribute):
                    self.assertNotIn(node.attr, {'now', 'utcnow', 'today', 'getenv', 'environ'})
        self.assertEqual(VERSION, 'rm/1.0')

    def test_I1_T02_strict_types_units_and_limits(self):
        self.assertEqual(REASON_CODE_VERSION, 'rm/1.0')
        for unit in (Unit.COUNT, Unit.REQUESTS, Unit.TOKENS, Unit.BYTES, Unit.MILLISECONDS,
                     Unit.NEURONS, Unit.MILLIWATT_HOURS, Unit.COST_MICROS, Unit.RPM, Unit.TPM,
                     Unit.RPD, Unit.TPD, Unit.MONTHLY_CALLS):
            for value in (True, -1, MAX_INT+1, 1.0, float('nan'), float('inf'), '1'):
                with self.subTest(unit=unit, value=value), self.assertRaises(ContractError):
                    obs(value=value, unit=unit)
            self.assertEqual(obs(value=MAX_INT, unit=unit).value, MAX_INT)
            self.assertEqual(obs(value=0, unit=unit).value, 0)
        self.assertEqual(Unit.MILLIWATT_HOURS.value, 'mWh')
        for kwargs in ({'value':10001, 'unit':Unit.BASIS_POINTS}, {'value':1},
                       {'unit':'bytes','value':1}, {'state':'KNOWN'}, {'reason_code':'NONE'},
                       {'reason_code_version':'rm/2.0'}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ContractError): obs(**kwargs)
        with self.assertRaises(ContractError): descriptor(detected=obs(value=1, unit=Unit.COUNT))
        with self.assertRaises(ContractError): CostEstimate(obs(value=0, unit=Unit.COUNT), 'USD')
        with self.assertRaises(ContractError): CostEstimate(obs(value=0, unit=Unit.COST_MICROS), 'usd')
        with self.assertRaises(ContractError): score(profile(), w=(('math',9999),))
        with self.assertRaises(ContractError): score(profile(), w=(('math',True),('coding',9999)))
        with self.assertRaises(ContractError): profile(scores=(('math',10001),))
        with self.assertRaises(ContractError): ResourceVersion('r1','a'*63,'adapter-r1')
        with self.assertRaises(ContractError): ResourceVersion('','a'*64,'adapter-r1')

    def test_I1_T03_zero_unknown_not_applicable(self):
        known = obs(value=0, unit=Unit.COST_MICROS)
        self.assertTrue(CostEstimate(known, 'USD').confirmed_free_at(AT))
        for state in (K.UNKNOWN, K.NOT_APPLICABLE):
            missing = obs(state, None, Unit.COST_MICROS)
            self.assertNotEqual(canonical(known), canonical(missing))
            self.assertFalse(CostEstimate(missing, 'USD').confirmed_free_at(AT))
            with self.assertRaises(ContractError): obs(state, 0, Unit.COST_MICROS)
        for cost in (obs(K.ESTIMATED,0,Unit.COST_MICROS), obs(value=1,unit=Unit.COST_MICROS),
                     obs(value=0,unit=Unit.COST_MICROS,valid_until=None)):
            self.assertFalse(CostEstimate(cost,'USD').confirmed_free_at(AT))
        self.assertFalse(CostEstimate(known,'USD').confirmed_free_at(END))
        self.assertFalse(CostEstimate(known,'USD').confirmed_free_at(BEFORE))

    def test_I1_T04_canonical_determinism(self):
        k = key('synthetic','x:y/z:free')
        expected = '{"kind":"MODEL_CLOUD","native_id":"x:y/z:free","provider_id":"synthetic"}'
        self.assertEqual(canonical(k), expected)
        self.assertEqual(digest(k),hashlib.sha256(expected.encode('ascii')).hexdigest())
        self.assertEqual(canonical({'b':1,'a':2}),canonical({'a':2,'b':1}))
        self.assertEqual(canonical(obs()), canonical(obs(observed_at='2026-01-01T00:00:00+00:00')))
        for value in ({'a':float('nan')},{1:'x'},MAX_INT+1):
            with self.assertRaises(ContractError): canonical(value)

    def test_I1_T05_exact_provider_variant_kind_identity(self):
        keys = (key(),key('other'),key(native='model-a'),key(native='model-A:free'),key(kind=R.TOOL),
                key(kind=R.MODEL_LOCAL),key(kind=R.SPECIALIST))
        self.assertEqual(len(set(keys)),7)
        self.assertEqual(len(set(map(digest,keys))),7)
        for bad in (' model-A','model-A ','','m\n','m\u00e9','m'*201):
            with self.subTest(bad=bad), self.assertRaises(ContractError): key(native=bad)
        with self.assertRaises(ContractError): key('SYNTHETIC')
        with self.assertRaises(ContractError): ResourceKey('MODEL_CLOUD','synthetic','model-A')
        f=ModelFamily('family-1','family-r1','fixture')
        a=descriptor(model_family=f); b=descriptor(key('other'),model_family=f)
        self.assertEqual(a.model_family,b.model_family)
        self.assertNotEqual(a.key,b.key)
        self.assertNotEqual(a.resource_version, ResourceVersion('r2',CFG,'adapter-r1'))
        self.assertEqual(a.key, replace(a,resource_version=ResourceVersion('r2',CFG,'adapter-r1')).key)

    def test_I1_T06_conflicting_identity_rejected(self):
        d=descriptor()
        for other in (replace(d,resource_version=ResourceVersion('r2',CFG,'adapter-r1')),
                      replace(d,permitted=obs(value=False)),replace(d,route_mapping=RouteMapping('synthetic:other','map-r1'))):
            with self.assertRaises(ContractError): Catalog((d,other))
        self.assertEqual(Catalog((d,d)).resources,(d,))
        with self.assertRaises(ContractError): Catalog([d])
        mapped=descriptor(route_mapping=RouteMapping('synthetic:model-A','map-r1'))
        with self.assertRaises(ContractError): Catalog((mapped,replace(mapped,key=key(native='model-B'))))
        local=(descriptor(key('ollama','local-A',R.MODEL_LOCAL),route_mapping=RouteMapping('local','map-r1')),
               descriptor(key('ollama','local-B',R.MODEL_LOCAL),route_mapping=RouteMapping('local','map-r1')))
        self.assertEqual(len(Catalog(local).resources),2)
        with self.assertRaises(ContractError): Catalog((local[0],replace(local[1],route_mapping=RouteMapping('local','map-r2'))))
        with self.assertRaises(ContractError): Catalog((local[0],descriptor(key('other','local-B',R.MODEL_LOCAL),route_mapping=RouteMapping('local','map-r1'))))

    def test_I1_T07_synthetic_catalog(self):
        ds=(descriptor(key(kind=R.TOOL)),descriptor(),descriptor(key(kind=R.SPECIALIST)),descriptor(key(kind=R.MODEL_LOCAL)))
        c=Catalog(ds)
        self.assertEqual(len(c.resources),4)
        self.assertEqual(c.get(key()),ds[1]); self.assertIsNone(c.get(key(native='missing')))
        with self.assertRaises(FrozenInstanceError): c.resources=()
        with self.assertRaises(FrozenInstanceError): ds[0].resource_version=K.UNKNOWN
        self.assertEqual(Catalog(()).resources,())
        for kwargs in ({'resource_version':None}, {'config_digest':K.UNKNOWN,'resource_version':ResourceVersion('r1',CFG,'adapter-r1')},
                       {'model_family':None}, {'administrative_state':'ENABLED'}, {'adapter_ref':''},
                       {'qualification_ref':K.UNKNOWN}, {'input_modalities':('text','text')},
                       {'context_limit':obs(value=1,unit=Unit.BYTES)}, {'output_limit':obs(K.NOT_APPLICABLE,None,Unit.TOKENS)},
                       {'route_mapping':RouteMapping('local','r1')}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ContractError): descriptor(**kwargs)
        self.assertEqual(descriptor(resource_version=K.UNKNOWN).resource_version,K.UNKNOWN)
        s=snapshot()
        self.assertEqual(s.quotas[0].scope,quota().scope)
        self.assertEqual(s.ram.unit,Unit.BYTES)
        self.assertEqual(s.latency_estimate.unit,Unit.MILLISECONDS)
        self.assertEqual(s.cost_estimate,K.UNKNOWN)
        for kwargs in ({'ram':obs(value=1,unit=Unit.TOKENS)}, {'vram':obs(value=1,unit=Unit.MILLIWATT_HOURS)},
                       {'concurrency':obs(value=1,unit=Unit.BYTES)}, {'latency_estimate':obs(value=1,unit=Unit.COUNT)},
                       {'latency_observations':(obs(value=1,unit=Unit.BYTES),)},
                       {'tariff':obs(value=0,unit=Unit.COST_MICROS)}, {'cost_estimate':None},
                       {'catalog_revision':''}, {'policy_revision':''}, {'snapshot_id':''},
                       {'resource_version':None}, {'quotas':(quota(),quota())},
                       {'quotas':(quota(QuotaScope('other',ScopeKind.SHARED,'account')),)},
                       {'availability':obs(value=1,unit=Unit.COUNT)}, {'availability':obs(value=False)}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ContractError): snapshot(**kwargs)
        with self.assertRaises(ContractError): QuotaObservation(quota().scope,quota().limit,quota().consumed,obs(value=0,unit=Unit.BYTES))
        price=CostEstimate(obs(value=0,unit=Unit.COST_MICROS),'USD')
        self.assertEqual(snapshot(tariff=Tariff(price,Unit.TOKENS,1000),cost_estimate=price).cost_estimate,price)
        with self.assertRaises(ContractError): Tariff(price,Unit.BYTES,1)
        with self.assertRaises(ContractError): Tariff(price,Unit.TOKENS,0)

    def test_I1_T08_detection_qualification_permission_separate(self):
        d=descriptor(detected=obs(),qualified=obs(value=False),permitted=obs(K.UNKNOWN,None),
                     administrative_state=AdministrativeState.DISABLED)
        self.assertTrue(d.detected.value); self.assertFalse(d.qualified.value); self.assertIsNone(d.permitted.value)
        self.assertEqual(d.administrative_state,AdministrativeState.DISABLED)
        self.assertEqual(score(profile(),d),score(profile()))
        s=snapshot(availability=obs(value=False,reason_code=RC.UNAVAILABLE),qualification=obs(),permission=obs(K.UNKNOWN,None))
        self.assertFalse(s.availability.value); self.assertTrue(s.qualification.value); self.assertIsNone(s.permission.value)

    def test_I1_T09_shared_scope_identity(self):
        shared=QuotaScope('synthetic',ScopeKind.SHARED,'account')
        a,b=descriptor(quota_scopes=(shared,)),descriptor(key(native='model-B'),quota_scopes=(shared,))
        self.assertEqual(a.quota_scopes[0],b.quota_scopes[0])
        self.assertNotEqual(shared,QuotaScope('other',ScopeKind.SHARED,'account'))
        with self.assertRaises(ContractError): descriptor(quota_scopes=(shared,shared))
        with self.assertRaises(ContractError): descriptor(key('other'),quota_scopes=(shared,))
        with self.assertRaises(ContractError): QuotaScope('synthetic',ScopeKind.SHARED,'account',key())
        with self.assertRaises(ContractError): descriptor(key(native='model-B'),quota_scopes=(QuotaScope('synthetic',ScopeKind.MODEL,'model',key()),))
        self.assertEqual(snapshot(quotas=(quota(shared,Unit.RPM),quota(shared,Unit.TPM))).quotas[0].scope,shared)

    def test_I1_T10_observation_time_and_metadata(self):
        a=obs(value=0,unit=Unit.RPM,source_kind=SourceKind.LEDGER)
        self.assertEqual(a.source_kind,SourceKind.LEDGER); self.assertEqual(a.source_ref,'fixture')
        self.assertEqual(a.freshness_at(BEFORE),Freshness.FUTURE)
        self.assertTrue(a.current_at(AT)); self.assertTrue(a.current_at(MID)); self.assertEqual(a.freshness_at(END),Freshness.EXPIRED)
        self.assertEqual(obs(K.UNKNOWN,None).freshness_at(AT),Freshness.FRESH)
        self.assertEqual(obs(valid_until=None).freshness_at(AT),Freshness.UNKNOWN)
        for value in (True,100,'2026-01-01T00:00:00','2026-01-01T01:00:00+01:00','2026-02-30T00:00:00Z','2026-01-01T00:00:60Z'):
            with self.subTest(value=value), self.assertRaises(ContractError): obs(observed_at=value)
            with self.assertRaises(ContractError): a.freshness_at(value)
        for kwargs in ({'valid_until':AT},{'source_ref':''},{'source_kind':'LEDGER'},
                       {'reason_code':RC.UNKNOWN_VALUE},{'method_revision':''}):
            with self.assertRaises(ContractError): obs(**kwargs)
        with self.assertRaises(ContractError): obs(K.ESTIMATED,1,Unit.COUNT,method_revision=None)
        with self.assertRaises(ContractError): obs(K.UNKNOWN,None,reason_code=RC.NONE)
        with self.assertRaises(ContractError): obs(K.NOT_APPLICABLE,None,reason_code=RC.UNKNOWN_VALUE)
        self.assertEqual(obs(K.ESTIMATED,1,Unit.COUNT).method_revision,'method-r1')
        self.assertEqual(snapshot().freshness_at(AT),Freshness.FRESH)
        with self.assertRaises(ContractError): snapshot(observed_at=BEFORE)
        with self.assertRaises(ContractError): snapshot(valid_until=AT)
        with self.assertRaises(ContractError): snapshot(latency_observations=(obs(value=1,unit=Unit.MILLISECONDS,observed_at=MID),))

    def test_I1_T11_approved_profile_only(self):
        p=profile(); self.assertEqual(score(p).state,K.KNOWN)
        self.assertEqual(score(p,approved=()).state,K.UNKNOWN)
        for status in (ApprovalStatus.UNAPPROVED,ApprovalStatus.REVOKED,ApprovalStatus.UNKNOWN):
            self.assertEqual(score(profile(approval_status=status)).state,K.UNKNOWN)
        changed=replace(p,scores=(('math',9999),('coding',6000)))
        self.assertEqual(score(changed,approved=(p.fingerprint(),)).state,K.UNKNOWN)
        with self.assertRaises(FrozenInstanceError): p.scores=()
        self.assertEqual(dict(p.sample_counts),{'coding':2,'math':2})
        self.assertTrue(all(u.knowledge_state is K.UNKNOWN for _,u in p.uncertainty))
        known=replace(p,uncertainty=(('math',obs(value=125,unit=Unit.BASIS_POINTS)),('coding',obs(K.UNKNOWN,None,Unit.BASIS_POINTS))))
        self.assertEqual(dict(known.uncertainty)['math'].value,125)
        self.assertNotEqual(known.fingerprint(),p.fingerprint())
        self.assertEqual(p.evidence_references,('evaluation-1','evaluation-2'))
        for kwargs in ({'approval_ref':None},{'approval_status':'APPROVED'},{'sample_counts':()},
                       {'sample_counts':(('math',0),('coding',2))},{'sample_counts':(('math',True),('coding',2))},
                       {'uncertainty':()},{'uncertainty':(('math',obs(value=1,unit=Unit.BYTES)),('coding',obs(K.UNKNOWN,None,Unit.BASIS_POINTS)))},
                       {'evidence_references':()},{'evidence_references':('evaluation-1','evaluation-1')}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ContractError): profile(**kwargs)
        self.assertNotEqual(replace(p,sample_counts=(('math',3),('coding',2))).fingerprint(),p.fingerprint())
        self.assertNotEqual(replace(p,evidence_references=('evaluation-3',)).fingerprint(),p.fingerprint())

    def test_I1_T12_exact_model_revision_config_compatibility(self):
        p=profile()
        self.assertEqual(compatibility(p,descriptor(),SUITE),Compatibility.COMPATIBLE)
        for d in (descriptor(key('other')),descriptor(key(native='model-A:free')),
                  descriptor(resource_version=ResourceVersion('r2',CFG,'adapter-r1')),
                  descriptor(resource_version=ResourceVersion('r1',CFG,'adapter-r2')),
                  descriptor(config_digest='c'*64),descriptor(settings_digest='c'*64)):
            self.assertEqual(compatibility(p,d,SUITE),Compatibility.INCOMPATIBLE)
            self.assertEqual(score(p,d).state,K.UNKNOWN)
        for d in (descriptor(resource_version=K.UNKNOWN),descriptor(config_digest=K.UNKNOWN),descriptor(settings_digest=K.UNKNOWN),descriptor(settings_revision=K.UNKNOWN)):
            self.assertEqual(compatibility(p,d,SUITE),Compatibility.UNKNOWN)
            self.assertEqual(score(p,d).state,K.UNKNOWN)
        for s in (EvaluationSuite('other-suite','suite-r1'),EvaluationSuite('synthetic-suite','suite-r2')):
            self.assertEqual(compatibility(p,descriptor(),s),Compatibility.INCOMPATIBLE)
            self.assertEqual(score(p,suite=s).reason,RC.SUITE_MISMATCH)
        self.assertEqual(score(p,suite=K.UNKNOWN).state,K.UNKNOWN)
        with self.assertRaises(ContractError): score(p,suite='suite-r1')
        with self.assertRaises(ContractError): profile(model=key(kind=R.TOOL))
        with self.assertRaises(ContractError): EvaluationSuite('synthetic-suite','')

    def test_I1_T13_missing_dimensions_and_exact_score(self):
        self.assertEqual(score(profile(scores=(('math',8000),))),WeightedScore(K.UNKNOWN,None,None,RC.MISSING_DIMENSION))
        self.assertEqual(score(profile()),WeightedScore(K.KNOWN,7500,1,RC.APPROVED_EXACT_PROFILE))
        self.assertEqual(score(profile(scores=(('math',0),('coding',0)))).numerator,0)
        self.assertEqual(score(profile(scores=(('math',10000),('coding',10000)))).numerator,10000)
        x=score(profile(scores=(('math',1),('coding',0))),w=(('math',1),('coding',9999)))
        self.assertEqual(Fraction(x.numerator,x.denominator),Fraction(1,10000))
        self.assertEqual(score(profile(),w=(('debugging',10000),)).state,K.UNKNOWN)
        with self.assertRaises(ContractError): WeightedScore(K.UNKNOWN,0,1,RC.MISSING_DIMENSION)
        with self.assertRaises(ContractError): score(profile(),w=(('math',5000),('math',5000)))

    def test_I1_T14_input_order_independent(self):
        entries=(descriptor(),descriptor(key('other')),descriptor(key(native='model-Z')))
        self.assertEqual(len({Catalog(p).fingerprint() for p in itertools.permutations(entries)}),1)
        p=profile(); q=replace(p,scores=tuple(reversed(p.scores)),sample_counts=tuple(reversed(p.sample_counts)),
                              uncertainty=tuple(reversed(p.uncertainty)),evidence_references=tuple(reversed(p.evidence_references)))
        self.assertEqual(p.fingerprint(),q.fingerprint())
        self.assertEqual(score(p),score(q,w=(('coding',2500),('math',7500))))
        self.assertEqual(descriptor(capabilities=('text','math')),descriptor())
        s=snapshot(quotas=(quota(unit=Unit.RPM),quota(unit=Unit.TPM)),latency_observations=(obs(value=2,unit=Unit.MILLISECONDS),obs(value=1,unit=Unit.MILLISECONDS)))
        self.assertEqual(digest(s),digest(replace(s,quotas=tuple(reversed(s.quotas)),latency_observations=tuple(reversed(s.latency_observations)))))

    def test_I1_T15_package_boundary_and_baseline_pins(self):
        self.assertEqual({p.name for p in (ROOT/'resource_management').glob('*.py')},
                         {'__init__.py','contracts.py','catalog.py','competency.py','capacity.py','telemetry.py','router.py'})
        pins={'identity.py':'e0293de7b9f44ac65fd6b5ebb2701997e57a60b6',
              'execution_authority.py':'0e6b8419def015aaee69cad9a9347a7d7b03e6b2',
              'security_control.py':'0c3624d6b99efd90faf814e99443aae19e2c6f8e',
              'restricted_policy.py':'f4ed54456b37e55617612e89a9b03c0a4590f230',
              'learning_core/engine.py':'e1ddb7a8d4bc5fdc387d26c53e3b506c743dce30',
              'experience_journal.py':'43cc47b7922d65d7b5b3582b5ed3440cce0f7055'}
        present={name for name in pins if (ROOT/name).exists()}
        if present:
            self.assertEqual(present,set(pins))
            for name,sha in pins.items():
                raw=(ROOT/name).read_bytes().replace(b'\r\n',b'\n')
                self.assertEqual(hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest(),sha,name)
        # Detached run checks the package boundary; external Git-tree proof is
        # mandatory for full T15 qualification. Never equate this branch to that proof.


if __name__ == '__main__':
    unittest.main()
