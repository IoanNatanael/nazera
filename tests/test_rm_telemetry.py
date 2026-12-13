import unittest
from dataclasses import replace
from test_rm_i1_foundation import obs, descriptor, snapshot, AT, MID, END, BEFORE, K, RC
from test_rm_capacity import CAT, POL
from resource_management import Unit, Freshness, ContractError, AdministrativeState
from resource_management.telemetry import freshness, flag_view, availability, latency

class TelemetryTests(unittest.TestCase):
    def test_temporal_distinct_from_knowledge(self):
        o=obs(K.UNKNOWN,None)
        self.assertEqual(freshness(o,MID),Freshness.FRESH)
        self.assertEqual(flag_view(o,MID).state,K.UNKNOWN)
        self.assertEqual(freshness(o,BEFORE),Freshness.FUTURE)
        self.assertEqual(freshness(o,END),Freshness.EXPIRED)
        self.assertEqual(freshness(obs(valid_until=None),MID,max_age_ms=1000),Freshness.UNKNOWN)
        self.assertEqual(freshness(obs(),MID,max_age_ms=500),Freshness.EXPIRED)
        self.assertEqual(freshness(obs(),MID,max_age_ms=501),Freshness.FRESH)
        with self.assertRaises(ContractError): freshness(o,MID,max_age_ms=True)

    def test_availability_separate_from_permissions_and_qualification(self):
        d=descriptor(administrative_state=AdministrativeState.DISABLED,qualified=obs(value=False),permitted=obs(K.UNKNOWN,None))
        s=snapshot(availability=obs(value=False,reason_code=RC.UNAVAILABLE),qualification=obs(value=True),permission=obs(K.UNKNOWN,None))
        x=availability(d,s,as_of=MID,catalog_revision=CAT,policy_revision=POL)
        self.assertTrue(x.identity_matches); self.assertFalse(x.available.value)
        self.assertFalse(x.descriptor_qualification.value);self.assertTrue(x.snapshot_qualification.value)
        self.assertIsNone(x.descriptor_permission.value);self.assertEqual(x.administrative_state,AdministrativeState.DISABLED)
        self.assertFalse(hasattr(x,'ready'))

    def test_snapshot_and_member_freshness(self):
        d=descriptor();s=snapshot(availability=obs(valid_until='2026-01-01T00:00:00.25Z'))
        def v(x,**kw): return availability(d,x,as_of=MID,catalog_revision=CAT,policy_revision=POL,**kw)
        self.assertEqual(v(s).snapshot_freshness,Freshness.FRESH)
        self.assertEqual(v(s).available.freshness,Freshness.EXPIRED)
        self.assertIsNone(v(s).available.value)
        self.assertFalse(v(replace(s,policy_revision='other')).identity_matches)
        self.assertIsNone(v(replace(s,resource_version=K.UNKNOWN)).available.value)
        self.assertEqual(v(snapshot(),max_age_ms=500).snapshot_freshness,Freshness.EXPIRED)

    def test_latency_exact_and_dedup(self):
        values=tuple(obs(value=i,unit=Unit.MILLISECONDS,source_ref=f'sample-{i}') for i in range(1,21))
        bad=obs(K.ESTIMATED,900,Unit.MILLISECONDS,source_ref='estimated')
        x=latency(values+(values[0],bad),as_of=MID,max_age_ms=1000,min_samples=20)
        self.assertEqual((x.state,x.mean_ms,x.p95_ms,x.samples,x.excluded),(K.ESTIMATED,11,19,20,1))
        self.assertEqual(x,latency(tuple(reversed(values))+(bad,),as_of=MID,max_age_ms=1000,min_samples=20))
        self.assertEqual(latency(values,as_of=MID,max_age_ms=500,min_samples=1).state,K.UNKNOWN)
        self.assertEqual(latency(values[:2],as_of=MID,max_age_ms=1000,min_samples=3).state,K.UNKNOWN)
        with self.assertRaises(ContractError): latency(values+(replace(values[0],value=8),),as_of=MID,max_age_ms=1000,min_samples=1)
        with self.assertRaises(ContractError): latency((obs(),),as_of=MID,max_age_ms=1000,min_samples=1)

    def test_cooldown_without_availability_promotion(self):
        from resource_management.telemetry import cooldown_view, CooldownState as C
        cd=obs(value=750,unit=Unit.MILLISECONDS)
        self.assertEqual(cooldown_view(cd,as_of=MID).remaining_ms,250)
        self.assertEqual(cooldown_view(cd,as_of='2026-01-01T00:00:00.750Z').state,C.ELAPSED)
        self.assertEqual(cooldown_view(cd,as_of=END).state,C.UNKNOWN)
        self.assertEqual(cooldown_view(obs(value=0,unit=Unit.MILLISECONDS),as_of=MID).state,C.NONE)
        self.assertEqual(cooldown_view(obs(K.NOT_APPLICABLE,None,Unit.MILLISECONDS),as_of=MID).state,C.NOT_APPLICABLE)
        x=availability(descriptor(),snapshot(availability=obs(K.UNKNOWN,None)),as_of=MID,
                       catalog_revision=CAT,policy_revision=POL,cooldown=cd)
        self.assertEqual(x.cooldown.state,C.ACTIVE)
        self.assertIsNone(x.available.value)

    def test_latency_and_availability_fingerprint(self):
        from resource_management.telemetry import fingerprint
        x=(obs(value=10,unit=Unit.MILLISECONDS,source_ref='a'),obs(value=20,unit=Unit.MILLISECONDS,source_ref='b'))
        self.assertEqual(fingerprint(latency(x,as_of=MID,max_age_ms=1000,min_samples=2)),
                         fingerprint(latency(tuple(reversed(x)),as_of=MID,max_age_ms=1000,min_samples=2)))
        d=descriptor();s=snapshot()
        v=availability(d,s,as_of=MID,catalog_revision=CAT,policy_revision=POL)
        self.assertEqual(len(fingerprint(v)),64)

    def test_I2_R04_p50_nearest_rank_asymmetric_even_odd(self):
        """M029-F01 / M028-D05: P50 is neither the mean nor interpolated median."""
        from resource_management.telemetry import contract_record, fingerprint
        for values, expected in (
            ((1, 1, 1, 97), (25, 1, 97)),
            ((1, 90), (46, 1, 90)),
            ((2, 4, 99), (35, 4, 99)),
            ((7,), (7, 7, 7)),
            (tuple(range(1,21)), (11, 10, 19)),
        ):
            with self.subTest(values=values):
                samples = tuple(obs(value=v, unit=Unit.MILLISECONDS, source_ref=f'p50-{i}')
                                for i,v in enumerate(values))
                x = latency(samples, as_of=MID, max_age_ms=1000, min_samples=len(values))
                self.assertEqual(x.state, K.ESTIMATED)
                self.assertEqual((x.mean_ms,x.p50_ms,x.p95_ms), expected)
                self.assertEqual(contract_record(x)['p50_ms'], expected[1])
                y = latency(tuple(reversed(samples)), as_of=MID, max_age_ms=1000, min_samples=len(values))
                self.assertEqual(x,y)
                self.assertEqual(fingerprint(x),fingerprint(y))
                self.assertNotEqual(fingerprint(x),fingerprint(replace(x,p50_ms=x.p50_ms+1)))

    def test_I2_R05_p50_duplicate_and_conflict(self):
        a = obs(value=1,unit=Unit.MILLISECONDS,source_ref='p50-a')
        b = obs(value=97,unit=Unit.MILLISECONDS,source_ref='p50-b')
        x = latency((a,b,a,b,a),as_of=MID,max_age_ms=1000,min_samples=2)
        self.assertEqual((x.samples,x.excluded,x.mean_ms,x.p50_ms,x.p95_ms),(2,0,49,1,97))
        self.assertEqual(x,latency((a,b),as_of=MID,max_age_ms=1000,min_samples=2))
        y = latency((a,b,a,b),as_of=MID,max_age_ms=1000,min_samples=3)
        self.assertEqual((y.state,y.samples,y.mean_ms,y.p50_ms,y.p95_ms),(K.UNKNOWN,2,None,None,None))
        with self.assertRaises(ContractError):
            latency((a,replace(a,value=2)),as_of=MID,max_age_ms=1000,min_samples=1)

    def test_I2_R06_p50_freshness_and_nonknown(self):
        a = obs(value=2,unit=Unit.MILLISECONDS,source_ref='p50-fresh')
        excluded = (
            obs(value=99,unit=Unit.MILLISECONDS,source_ref='expired',valid_until=MID),
            obs(value=99,unit=Unit.MILLISECONDS,source_ref='future',observed_at='2026-01-01T00:00:00.750Z'),
            obs(value=99,unit=Unit.MILLISECONDS,source_ref='no-expiry',valid_until=None),
            obs(K.ESTIMATED,99,Unit.MILLISECONDS,source_ref='estimated'),
            obs(K.UNKNOWN,None,Unit.MILLISECONDS,source_ref='unknown'),
            obs(K.NOT_APPLICABLE,None,Unit.MILLISECONDS,source_ref='not-applicable'),
        )
        x = latency((a,)+excluded,as_of=MID,max_age_ms=1000,min_samples=1)
        self.assertEqual((x.state,x.samples,x.excluded,x.mean_ms,x.p50_ms,x.p95_ms),
                         (K.ESTIMATED,1,6,2,2,2))
        for as_of,age in ((MID,500),(END,1000)):
            with self.subTest(as_of=as_of,age=age):
                y = latency((a,),as_of=as_of,max_age_ms=age,min_samples=1)
                self.assertEqual((y.state,y.samples,y.excluded,y.mean_ms,y.p50_ms,y.p95_ms),
                                 (K.UNKNOWN,0,1,None,None,None))
        self.assertEqual(latency((a,),as_of=MID,max_age_ms=501,min_samples=1).p50_ms,2)

    def test_I2_R07_p50_unknown_insufficient_and_known_zero(self):
        from resource_management.telemetry import contract_record
        a = obs(value=0,unit=Unit.MILLISECONDS,source_ref='zero-a')
        b = obs(value=0,unit=Unit.MILLISECONDS,source_ref='zero-b')
        for samples,minimum,n in (((),1,0),((a,b),3,2)):
            with self.subTest(n=n,minimum=minimum):
                x = latency(samples,as_of=MID,max_age_ms=1000,min_samples=minimum)
                self.assertEqual((x.state,x.samples,x.mean_ms,x.p50_ms,x.p95_ms),(K.UNKNOWN,n,None,None,None))
                self.assertIsNone(contract_record(x)['p50_ms'])
        x = latency((a,b),as_of=MID,max_age_ms=1000,min_samples=2)
        self.assertEqual((x.state,x.samples,x.mean_ms,x.p50_ms,x.p95_ms),(K.ESTIMATED,2,0,0,0))

    def test_I2_R08_versioned_synthetic_telemetry_policy(self):
        import hashlib, json
        from pathlib import Path
        from resource_management import telemetry
        policy = json.loads((Path(__file__).resolve().parents[1]/'docs'/'telemetry-policy.json').read_text(encoding='utf-8'))
        self.assertEqual(policy['schema'],'rm-telemetry-qualification/1.0')
        self.assertEqual(policy['contract'],'rm/1.0')
        self.assertEqual(policy['scope'],'synthetic-qualification-only')
        self.assertFalse(policy['production_defaults'])
        t=policy['temporal']; s=policy['statistics']
        self.assertEqual((t['observed_at'],t['as_of'],t['valid_until'],t['snapshot_valid_until']),
                         (AT,MID,END,'2026-01-01T00:00:00.750Z'))
        self.assertEqual((t['boundary_ttl_ms'],t['positive_ttl_ms']),(500,501))
        self.assertEqual((s['max_age_ms'],s['min_samples'],s['expiry_control_ms']), (1000,20,500))
        self.assertEqual(s['insufficient_control'],{'available':2,'min_samples':3})
        self.assertEqual((s['mean'],s['p50'],s['p95']),('integer-ceiling','nearest-rank','nearest-rank'))
        self.assertEqual(policy['implementation']['telemetry_sha256'],hashlib.sha256(Path(telemetry.__file__).read_bytes()).hexdigest())
        values=tuple(obs(value=i,unit=Unit.MILLISECONDS,source_ref=f'policy-{i}') for i in range(1,21))
        x=latency(values,as_of=t['as_of'],max_age_ms=s['max_age_ms'],min_samples=s['min_samples'])
        self.assertEqual((x.state,x.samples,x.mean_ms,x.p50_ms,x.p95_ms),(K.ESTIMATED,20,11,10,19))
        self.assertEqual(freshness(values[0],t['as_of'],max_age_ms=t['boundary_ttl_ms']),Freshness.EXPIRED)
        self.assertEqual(freshness(values[0],t['as_of'],max_age_ms=t['positive_ttl_ms']),Freshness.FRESH)
