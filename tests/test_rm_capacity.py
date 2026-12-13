"""M-025 functional probes; synthetic projections, no actual reservations."""
import unittest
from dataclasses import replace
from test_rm_i1_foundation import obs, descriptor, key, snapshot, AT, BEFORE, MID, END, CFG, SETTINGS, K, R
from resource_management import Unit, ScopeKind, QuotaScope, ContractError, ResourceVersion, QuotaObservation
from resource_management.capacity import (ResourceDemand, Metric, Layer, AccountingBasis as B,
    CapacityStatus as S, CounterKey, Requirement, QuotaProjection, CapacityRequest,
    estimate_demand, estimate_capacity, projection_from_snapshot)
from resource_management.contracts import MAX_INT

CAT='catalog-r1'; POL='policy-r1'; V=ResourceVersion('r1',CFG,'adapter-r1')
SH=QuotaScope('synthetic',ScopeKind.SHARED,'shared-account')
G=CounterKey(Layer.GRANT,'grant-calls',Unit.REQUESTS,AT,END)
L=CounterKey(Layer.LOCAL,'mission-calls',Unit.REQUESTS,AT,END)
P=CounterKey(Layer.SHARED,'provider-account',Unit.RPM,AT,END,SH)
T=CounterKey(Layer.SHARED,'provider-account',Unit.TPM,AT,END,SH)

def demand(k=None,**kw):
    data=dict(resource=k or key(),version=V,settings_digest=SETTINGS,requests=1,actions=1,calls=1,input_tokens=10,output_tokens=20,
              neurons=K.NOT_APPLICABLE,duration_ms=K.UNKNOWN,energy_mwh=K.UNKNOWN,
              ram_bytes=K.UNKNOWN,vram_bytes=K.UNKNOWN,concurrency=K.UNKNOWN)
    data.update(kw); return ResourceDemand(**data)

def desc(k=None,**kw):
    data=dict(quota_scopes=(SH,) if k is None or k.provider_id=='synthetic' else (),context_limit=obs(value=100,unit=Unit.TOKENS),
              output_limit=obs(value=50,unit=Unit.TOKENS))
    data.update(kw); return descriptor(k,**data)

def projection(c,limit=10,used=1,remaining=9,outstanding=0,basis=B.INCLUDES_RESERVED_UNCERTAIN,**kw):
    def o(v): return obs(v,None,c.unit) if type(v) is K else obs(value=v,unit=c.unit)
    data=dict(counter=c,limit=o(limit),consumed=o(used),remaining=o(remaining),outstanding=o(outstanding),basis=basis,policy_revision=POL)
    data.update(kw); return QuotaProjection(**data)

def req(k=None,**kw):
    k=k or key(); data=dict(descriptor=desc(k),demand=demand(k),
        requirements=(Requirement(G,Metric.REQUESTS,True),Requirement(L,Metric.REQUESTS,True),
                      Requirement(P,Metric.REQUESTS,True)),catalog_revision=CAT,policy_revision=POL,scope_inventory_complete=True)
    data.update(kw); return CapacityRequest(**data)

def assess(rs=None,ps=None,**kw):
    return estimate_capacity(rs if rs is not None else (req(),), ps if ps is not None else (projection(G),projection(L),projection(P)),
                             as_of=kw.pop('as_of',MID),catalog_revision=CAT,policy_revision=POL,**kw)

class CapacityTests(unittest.TestCase):
    def test_intersection(self):
        x=assess(ps=(projection(G,10,1,9),projection(L,5,1,4),projection(P,9,1,2)))
        self.assertEqual((x.status,x.repetitions),(S.SUFFICIENT,2))
        self.assertEqual(assess(ps=(projection(G),projection(L,0,0,0),projection(P))).status,S.INSUFFICIENT)

    def test_shared_batch_not_duplicated(self):
        a,b=req(),req(key(native='model-B'))
        ps=(projection(G),projection(L),projection(P,3,1,2))
        x=assess((a,b),ps); self.assertEqual(x.repetitions,1)
        self.assertEqual(next(c for c in x.counters if c.counter==P).demand,2)
        self.assertEqual(assess((a,b),ps[:-1]+(projection(P,2,1,1),)).status,S.INSUFFICIENT)
        self.assertEqual(x,assess((b,a),tuple(reversed(ps))+(ps[-1],)))

    def test_conflicting_projection_or_scope_alias(self):
        with self.assertRaises(ContractError): assess(ps=(projection(G),projection(L),projection(P),projection(P,9)))
        alias=replace(P,counter_ref='alias')
        b=req(key(native='model-B'),requirements=(Requirement(G,Metric.REQUESTS,True),Requirement(L,Metric.REQUESTS,True),Requirement(alias,Metric.REQUESTS,True)))
        with self.assertRaises(ContractError): assess((req(),b))
        with self.assertRaises(ContractError): req(requirements=(Requirement(G,Metric.REQUESTS,True),Requirement(L,Metric.REQUESTS,True)))
        with self.assertRaises(ContractError): req(requirements=(Requirement(G,Metric.REQUESTS,True),Requirement(P,Metric.REQUESTS,True)))

    def test_unknown_not_unlimited(self):
        for p in (projection(P,limit=K.UNKNOWN),projection(P,remaining=K.UNKNOWN),projection(P,used=K.UNKNOWN),projection(P,basis=B.UNKNOWN),projection(P,limit=K.NOT_APPLICABLE)):
            x=assess(ps=(projection(G),projection(L),p)); self.assertEqual((x.status,x.repetitions),(S.UNKNOWN,None))
        self.assertEqual(assess(ps=(projection(G),projection(L))).status,S.UNKNOWN)
        self.assertEqual(assess((req(scope_inventory_complete=False),)).status,S.UNKNOWN)
        self.assertEqual(assess((req(policy_revision='old'),)).status,S.UNKNOWN)
        self.assertEqual(assess(ps=(projection(G),projection(L),projection(P,policy_revision='old'))).status,S.UNKNOWN)

    def test_zero_dominates_unknown_when_definite(self):
        x=assess(ps=(projection(G),projection(L,0,K.UNKNOWN,K.UNKNOWN),projection(P,limit=K.UNKNOWN)))
        self.assertEqual((x.status,x.repetitions),(S.INSUFFICIENT,0))

    def test_not_applicable_explicit(self):
        r=req(requirements=(Requirement(G,Metric.REQUESTS,True),Requirement(L,Metric.REQUESTS,False),Requirement(P,Metric.REQUESTS,True)))
        na=projection(L,K.NOT_APPLICABLE,K.NOT_APPLICABLE,K.NOT_APPLICABLE,K.NOT_APPLICABLE)
        x=assess((r,),(projection(G),na,projection(P))); self.assertEqual(x.status,S.SUFFICIENT)
        self.assertEqual(next(c for c in x.counters if c.counter==L).status,S.NOT_APPLICABLE)
        self.assertEqual(assess((r,),(projection(G),projection(L),projection(P))).status,S.UNKNOWN)
        self.assertEqual(assess(ps=(projection(G),na,projection(P))).status,S.UNKNOWN)

    def test_reserved_and_uncertain_conserved(self):
        included=projection(P,10,6,4,4,B.INCLUDES_RESERVED_UNCERTAIN)
        excluded=projection(P,10,2,8,4,B.EXCLUDES_RESERVED_UNCERTAIN)
        self.assertEqual(assess(ps=(projection(G),projection(L),included)).repetitions,4)
        self.assertEqual(assess(ps=(projection(G),projection(L),excluded)).repetitions,4)
        self.assertEqual(assess(ps=(projection(G),projection(L),replace(excluded,outstanding=obs(K.UNKNOWN,None,Unit.RPM)))).status,S.UNKNOWN)
        self.assertEqual(assess(ps=(projection(G),projection(L),projection(P,1,3,9))).status,S.INSUFFICIENT)

    def test_stale_future_window(self):
        self.assertEqual(assess(as_of=END).status,S.UNKNOWN)
        p=projection(P,consumed=obs(value=1,unit=Unit.RPM,observed_at=END,valid_until='2026-01-01T00:00:02Z'))
        self.assertEqual(assess(ps=(projection(G),projection(L),p)).status,S.UNKNOWN)
        self.assertEqual(assess(ps=(projection(G),projection(L),projection(P,limit=10,remaining=9,consumed=obs(value=1,unit=Unit.RPM,observed_at=BEFORE)))).status,S.UNKNOWN)

    def test_context_and_tokens(self):
        self.assertEqual(estimate_demand(desc(),demand(output_tokens=51),as_of=MID),S.INSUFFICIENT)
        self.assertEqual(estimate_demand(desc(),demand(input_tokens=90),as_of=MID),S.INSUFFICIENT)
        self.assertEqual(estimate_demand(desc(),demand(input_tokens=K.UNKNOWN),as_of=MID),S.UNKNOWN)
        r=req(requirements=req().requirements+(Requirement(T,Metric.TOTAL_TOKENS,True),))
        x=assess((r,),(projection(G),projection(L),projection(P),projection(T,100,10,90)))
        self.assertEqual(x.repetitions,3)
        self.assertEqual(next(c for c in x.counters if c.counter==T).demand,30)
        with self.assertRaises(ContractError): Requirement(T,Metric.INPUT_TOKENS,True)
        with self.assertRaises(ContractError): demand(input_tokens=MAX_INT,output_tokens=1)
        with self.assertRaises(ContractError): demand(requests=True)

    def test_local_model_and_missing_cloud_inventory(self):
        k=key('ollama','model-local',R.MODEL_LOCAL)
        d=desc(k,quota_scopes=())
        r=req(k,descriptor=d,requirements=(Requirement(G,Metric.REQUESTS,True),Requirement(L,Metric.REQUESTS,True)))
        self.assertEqual(assess((r,),(projection(G),projection(L))).status,S.SUFFICIENT)
        cloud=req(descriptor=desc(quota_scopes=()),requirements=r.requirements)
        self.assertEqual(assess((cloud,),(projection(G),projection(L))).status,S.UNKNOWN)

    def test_model_scope_and_neurons(self):
        s=QuotaScope('synthetic',ScopeKind.MODEL,'model-counter',key())
        c=CounterKey(Layer.PROVIDER,'model-counter',Unit.NEURONS,AT,END,s)
        r=req(descriptor=desc(quota_scopes=(SH,s)),demand=demand(neurons=12),requirements=req().requirements+(Requirement(c,Metric.NEURONS,True),))
        ps=(projection(G),projection(L),projection(P),projection(c,25,2,23))
        self.assertEqual(assess((r,),ps).repetitions,1)
        self.assertEqual(assess((replace(r,demand=demand(neurons=K.UNKNOWN)),),ps).status,S.UNKNOWN)

    def test_hardware_counter_semantic_units(self):
        c=CounterKey(Layer.LOCAL,'ram-cap',Unit.BYTES,AT,END)
        r=req(demand=demand(ram_bytes=1024),requirements=req().requirements+(Requirement(c,Metric.RAM,True),))
        self.assertEqual(assess((r,),(projection(G),projection(L),projection(P),projection(c,2048,1024,1024))).repetitions,1)
        with self.assertRaises(ContractError): Requirement(c,Metric.CONCURRENCY,True)
        with self.assertRaises(ContractError): projection(P,limit=1,remaining=1,consumed=obs(value=1,unit=Unit.BYTES))

    def test_snapshot_identity_and_freshness(self):
        q=QuotaObservation(SH,obs(value=9,unit=Unit.RPM),obs(value=1,unit=Unit.RPM),obs(value=8,unit=Unit.RPM))
        s=snapshot(quotas=(q,))
        def extract(x): return projection_from_snapshot(desc(),x,P,outstanding=obs(value=0,unit=Unit.RPM),basis=B.INCLUDES_RESERVED_UNCERTAIN,as_of=MID,catalog_revision=CAT,policy_revision=POL)
        self.assertEqual(extract(s).remaining.value,8)
        self.assertIsNone(extract(replace(s,policy_revision='old')))
        self.assertIsNone(extract(replace(s,resource_version=K.UNKNOWN)))
        self.assertIsNone(extract(replace(s,valid_until='2026-01-01T00:00:00.25Z')))

    def test_window_alias_and_batch_overflow(self):
        c=replace(P,window_start=BEFORE)
        r=req(key(native='model-B'),requirements=(Requirement(G,Metric.REQUESTS,True),Requirement(L,Metric.REQUESTS,True),Requirement(c,Metric.REQUESTS,True)))
        with self.assertRaises(ContractError): assess((req(),r))
        a=req(demand=demand(requests=MAX_INT))
        with self.assertRaises(ContractError): assess((a,req()))

    def test_existing_ledger_zero_conventions(self):
        from resource_management.capacity import normalize_limit, LimitSemantics as LS
        from resource_management import SourceKind
        def norm(value, semantics, source=SourceKind.CONFIGURATION):
            return normalize_limit(value, Unit.RPM, semantics=semantics, source_ref='config-fixture',
                                   observed_at=AT, valid_until=END, source_kind=source)
        self.assertEqual(norm(0,LS.GEMINI_CONFIGURED).value,0)
        self.assertEqual(norm(0,LS.GEMINI_CONFIGURED).knowledge_state,K.KNOWN)
        self.assertEqual(norm(0,LS.EXTERNAL_CONFIGURED).knowledge_state,K.UNKNOWN)
        self.assertIsNone(norm(0,LS.EXTERNAL_CONFIGURED).value)
        self.assertEqual(norm(0,LS.EXPLICIT,SourceKind.API).value,0)
        self.assertEqual(norm(None,LS.EXPLICIT,SourceKind.API).knowledge_state,K.UNKNOWN)
        self.assertEqual(norm(10,LS.EXTERNAL_CONFIGURED).value,10)
        with self.assertRaises(ContractError): norm(True,LS.EXPLICIT)
        with self.assertRaises(ContractError): norm(0,LS.GEMINI_CONFIGURED,SourceKind.API)

    def test_settings_binding(self):
        self.assertEqual(estimate_demand(desc(),demand(settings_digest='c'*64),as_of=MID),S.UNKNOWN)
        with self.assertRaises(ContractError): req(demand=demand(settings_digest='c'*64))

    def test_authority_count_dimensions_independent(self):
        a=CounterKey(Layer.GRANT,'action-cap',Unit.COUNT,AT,END)
        c=CounterKey(Layer.GRANT,'call-cap',Unit.COUNT,AT,END)
        r=req(demand=demand(actions=3,calls=1),requirements=req().requirements+(
              Requirement(a,Metric.ACTIONS,True),Requirement(c,Metric.CALLS,True)))
        x=assess((r,),(projection(G),projection(L),projection(P),projection(a,3,1,2),projection(c,3,1,2)))
        self.assertEqual(x.status,S.INSUFFICIENT)
        self.assertEqual(next(z for z in x.counters if z.counter==a).demand,3)
        self.assertEqual(next(z for z in x.counters if z.counter==c).demand,1)

    def test_canonical_capacity_fingerprint(self):
        from resource_management.capacity import fingerprint
        p=(projection(G),projection(L),projection(P))
        a,b=req(),req(key(native='model-B'))
        self.assertEqual(fingerprint(assess((a,b),p)),fingerprint(assess((b,a),tuple(reversed(p)))))
        self.assertNotEqual(fingerprint(assess((a,b),p)),fingerprint(assess((a,),p)))

    def test_capacity_expiry_is_earliest_input(self):
        cutoff='2026-01-01T00:00:00.75Z'
        p=replace(projection(P),remaining=obs(value=9,unit=Unit.RPM,valid_until=cutoff))
        x=assess(ps=(projection(G),projection(L),p))
        self.assertEqual(x.valid_until,'2026-01-01T00:00:00.750000Z')
        self.assertEqual(assess(ps=(projection(G),projection(L),p),as_of=cutoff).status,S.UNKNOWN)

    def test_I2_R01_snapshot_context_and_expiry(self):
        cutoff='2026-01-01T00:00:00.750Z'
        q=QuotaObservation(SH,obs(value=9,unit=Unit.RPM),obs(value=1,unit=Unit.RPM),obs(value=8,unit=Unit.RPM))
        s=snapshot(quotas=(q,),valid_until=cutoff)
        p=projection_from_snapshot(desc(),s,P,outstanding=obs(value=0,unit=Unit.RPM),basis=B.INCLUDES_RESERVED_UNCERTAIN,as_of=MID,catalog_revision=CAT,policy_revision=POL)
        ps=(projection(G),projection(L),p)
        x=assess(ps=ps)
        self.assertEqual((x.status,x.repetitions),(S.SUFFICIENT,8))
        self.assertEqual(x.valid_until,'2026-01-01T00:00:00.750000Z')
        self.assertEqual(assess(ps=ps,as_of=cutoff).status,S.UNKNOWN)
        from resource_management.capacity import fingerprint
        from resource_management import digest
        ctx=p.snapshot_context
        self.assertEqual((ctx.snapshot_id,ctx.snapshot_digest,ctx.resource,ctx.resource_version,ctx.settings_digest),
                         (s.snapshot_id,digest(s),s.resource,s.resource_version,SETTINGS))
        self.assertEqual((ctx.catalog_revision,ctx.policy_revision,ctx.valid_until),(CAT,POL,x.valid_until))
        self.assertEqual(next(c for c in x.counters if c.counter==P).snapshot_context,ctx)
        self.assertEqual(assess((req(key(native='model-B')),),ps).status,S.UNKNOWN)
        self.assertEqual(assess((req(),req(key(native='model-B'))),ps).status,S.UNKNOWN)
        other=replace(req(),catalog_revision='other-catalog')
        self.assertEqual(estimate_capacity((other,),ps,as_of=MID,catalog_revision='other-catalog',policy_revision=POL).status,S.UNKNOWN)
        newer=ResourceVersion('new-revision',CFG,'adapter-r1')
        r=req(descriptor=desc(resource_version=newer),demand=demand(version=newer))
        self.assertEqual(assess((r,),ps).status,S.UNKNOWN)
        r=req(descriptor=desc(settings_digest='c'*64),demand=demand(settings_digest='c'*64))
        self.assertEqual(assess((r,),ps).status,S.UNKNOWN)
        late_snapshot=replace(s,observed_at=MID)
        late=projection_from_snapshot(desc(),late_snapshot,P,outstanding=p.outstanding,basis=p.basis,as_of=MID,catalog_revision=CAT,policy_revision=POL)
        self.assertEqual(assess(ps=(projection(G),projection(L),late),as_of='2026-01-01T00:00:00.25Z').status,S.UNKNOWN)
        self.assertNotEqual(fingerprint(p),fingerprint(late))
        self.assertEqual(fingerprint(x),fingerprint(assess(ps=tuple(reversed(ps)))))

    def test_I2_R02_accounting_basis_contradiction(self):
        prefix=(projection(G),projection(L))
        p=projection(P,10,1,9,9,B.INCLUDES_RESERVED_UNCERTAIN)
        x=assess(ps=prefix+(p,))
        self.assertEqual((x.status,x.repetitions),(S.UNKNOWN,None))
        # Coherent projections remain equivalent, with no second deduction.
        inc=projection(P,10,6,4,4,B.INCLUDES_RESERVED_UNCERTAIN)
        exc=projection(P,10,2,8,4,B.EXCLUDES_RESERVED_UNCERTAIN)
        self.assertEqual(assess(ps=prefix+(inc,)).repetitions,4)
        self.assertEqual(assess(ps=prefix+(exc,)).repetitions,4)
        self.assertEqual(next(c for c in x.counters if c.counter==P).reason,'ACCOUNTING_BASIS_CONTRADICTION')
        self.assertEqual(assess(ps=prefix+(projection(P,0,1,0,9),)).status,S.UNKNOWN)
        aged=replace(p,outstanding=replace(p.outstanding,valid_until='2026-01-01T00:00:00.25Z'))
        self.assertEqual(assess(ps=prefix+(aged,)).status,S.UNKNOWN)
        self.assertEqual(assess(ps=prefix+(projection(P,10,4,6,4),)).repetitions,6)
        self.assertEqual(assess(ps=prefix+(projection(P,10,1,9,K.UNKNOWN),)).repetitions,9)
        cutoff='2026-01-01T00:00:00.75Z'
        bound=replace(inc,outstanding=replace(inc.outstanding,valid_until=cutoff))
        self.assertEqual(assess(ps=prefix+(bound,)).valid_until,'2026-01-01T00:00:00.750000Z')

    def test_I2_R03_gemini_disabled_zero(self):
        from resource_management.capacity import normalize_limit, LimitSemantics as LS
        from resource_management import SourceKind
        k=key('gemini','model-A')
        scope=QuotaScope('gemini',ScopeKind.MODEL,'gemini-model',k)
        t=CounterKey(Layer.PROVIDER,'gemini-model',Unit.TPM,AT,END,scope)
        r=req(k,descriptor=desc(k,quota_scopes=(scope,)),demand=demand(k,input_tokens=0,output_tokens=0),
              requirements=(Requirement(G,Metric.REQUESTS,True),Requirement(L,Metric.REQUESTS,True),Requirement(t,Metric.TOTAL_TOKENS,True)))
        def norm(semantics):
            return normalize_limit(0,Unit.TPM,semantics=semantics,source_kind=SourceKind.CONFIGURATION,
                                   source_ref='config-fixture',observed_at=AT,valid_until=END)
        prefix=(projection(G),projection(L))
        disabled=replace(projection(t,0,0,0),limit=norm(LS.GEMINI_CONFIGURED))
        self.assertEqual((assess((r,),prefix+(disabled,)).status,assess((r,),prefix+(disabled,)).repetitions),(S.INSUFFICIENT,0))
        explicit=replace(disabled,limit=norm(LS.EXPLICIT))
        self.assertEqual(assess((r,),prefix+(explicit,)).status,S.SUFFICIENT)
        self.assertEqual(assess((r,),prefix+(replace(disabled,limit=norm(LS.EXTERNAL_CONFIGURED),remaining=obs(value=9,unit=Unit.TPM)),)).status,S.UNKNOWN)

        # The semantic marker survives snapshot extraction and remains model-specific.
        q=QuotaObservation(scope,disabled.limit,disabled.consumed,disabled.remaining)
        snap=snapshot(resource=k,quotas=(q,))
        derived=projection_from_snapshot(r.descriptor,snap,t,outstanding=disabled.outstanding,
            basis=disabled.basis,as_of=MID,catalog_revision=CAT,policy_revision=POL)
        self.assertEqual(derived.limit,disabled.limit)
        self.assertEqual(assess((r,),prefix+(derived,)).status,S.INSUFFICIENT)
        self.assertEqual(assess((r,),prefix+(replace(disabled,limit=replace(disabled.limit,valid_until='2026-01-01T00:00:00.25Z')),)).status,S.UNKNOWN)
        not_applicable=replace(r,requirements=r.requirements[:2]+(Requirement(t,Metric.TOTAL_TOKENS,False),))
        self.assertEqual(assess((not_applicable,),prefix+(disabled,)).status,S.INSUFFICIENT)
        for unit in (Unit.RPM,Unit.RPD):
            with self.subTest(unit=unit):
                c=replace(t,unit=unit)
                limit=normalize_limit(0,unit,semantics=LS.GEMINI_CONFIGURED,source_kind=SourceKind.CONFIGURATION,
                                      source_ref='config-fixture',observed_at=AT,valid_until=END)
                pp=replace(projection(c,0,0,0),limit=limit)
                rr=replace(r,requirements=(Requirement(G,Metric.REQUESTS,True),Requirement(L,Metric.REQUESTS,True),Requirement(c,Metric.REQUESTS,True)))
                self.assertEqual(assess((rr,),prefix+(pp,)).status,S.INSUFFICIENT)
        with self.assertRaises(ContractError):
            replace(projection(T,0,0,0),limit=disabled.limit)
