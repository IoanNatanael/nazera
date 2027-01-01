"""Actual disposable dedicated proof fixture, restart, exact typed observations."""
from dataclasses import replace
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

import memory_proof_store_fixture as store

SCOPE=('fixture-api-primary','fixture-project-a','free-tier-eligibility')
OTHER=('fixture-api-secondary',SCOPE[1],SCOPE[2])


class Authority(store.FixtureAuthority):
    def __init__(self,a):
        self.approval=a
        self.used=set()
        self.n=0
        self.hook=None

    def approved(self):
        return self.approval

    def observe(self):
        self.n+=1
        return replace(self.approval) if self.hook is None else self.hook(self.n)

    def claim(self,a):
        if a is not self.approval or a.approval_id in self.used:
            return False
        self.used.add(a.approval_id)
        return True


class Tests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)/'proof.sqlite'
        self.db=sqlite3.connect(self.path)
        self.addCleanup(lambda:self.db.close())
        self.db.execute(store.SCHEMA)
        self.counter=0

    def evidence(self,i,checked=10,expiry=100,result='CONFIRMED',scope=SCOPE,**changes):
        args=dict(event_id=f'evidence-{i}',account=scope[0],project=scope[1],proposition=scope[2],
                  source=f'fixture-observation-{i}',checked=checked,expiry=expiry,
                  result=result,provenance=store.VERIFIED)
        args.update(changes)
        return store.Evidence(**args)

    def invalidation(self,i,target,checked=20,scope=SCOPE):
        return store.Invalidation(f'invalidation-{i}',*scope,f'fixture-invalidation-{i}',checked,
                                  target.event_id,store.VERIFIED)

    def approve(self,event=None,scope=SCOPE,now=30,**changes):
        self.counter+=1
        action='REUSE' if event is None else 'RECORD' if type(event) is store.Evidence else 'INVALIDATE'
        self.db.execute('PRAGMA query_only='+('1' if event is None else '0'))
        args=dict(version=store.VERSION,approval_id=f'approval-{self.counter}',connection=self.db,
                  account=scope[0],project=scope[1],proposition=scope[2],action=action,event=event,
                  now=now,enabled=True,stop=False,confirmed=True)
        args.update(changes)
        return Authority(store.Approval(**args))

    def append(self,event,a=None,scope=SCOPE,now=30,**changes):
        if a is None:
            a=self.approve(event,scope,now)
        args=dict(account=scope[0],project=scope[1],proposition=scope[2],now=now,enabled=True,stop=False)
        args.update(changes)
        return store.append_event(a,a.approval,self.db,event,**args)

    def reuse(self,a=None,scope=SCOPE,now=30,**changes):
        if a is None:
            a=self.approve(None,scope,now)
        args=dict(account=scope[0],project=scope[1],proposition=scope[2],now=now,enabled=True,stop=False)
        args.update(changes)
        return store.reuse(a,a.approval,self.db,**args)

    def rows(self):
        return self.db.execute('SELECT * FROM proof_events ORDER BY event_id').fetchall()

    def status(self,r,s):
        self.assertEqual(r,store.WriteResult(s))

    def recheck(self,r,reason):
        self.assertEqual(r,store.ReuseProjection('REVERIFY_SPECIFIC',reason))

    def pair(self,scope=SCOPE,checked=10,expiry=100,ids=(1,2),now=30):
        pair=tuple(self.evidence(i,checked+n,expiry,scope=scope) for n,i in enumerate(ids))
        for e in pair:
            self.status(self.append(e,scope=scope,now=now),'STORED')
        return pair

    def test_two_independent_proofs_persist_restart_third_turn_reuse(self):
        one,two=self.pair()
        self.db.close()
        self.db=sqlite3.connect(self.path)
        before=self.path.read_bytes()
        a=self.approve()
        result=self.reuse(a)
        self.assertEqual((result.state,result.reason,result.independent_count),
                         ('REUSE_FACT','EXACT_VERIFIED_PROOFS',2))
        self.assertEqual(tuple(e.evidence_id for e in result.evidence),(two.event_id,one.event_id))
        self.assertEqual(tuple(e.source for e in result.evidence),(two.source,one.source))
        self.assertFalse(result.operational_authority);self.assertFalse(result.billing_inference)
        self.assertNotIn(SCOPE[0],repr(result))
        self.assertEqual(before,self.path.read_bytes())
        self.recheck(self.reuse(a),'INVALID_APPROVAL_OR_STORE')
        self.assertEqual(len(self.rows()),2)

    def test_exact_other_account_project_proposition_rechecks(self):
        self.pair()
        for scope in (OTHER,(SCOPE[0],'fixture-project-b',SCOPE[2]),
                      (SCOPE[0],SCOPE[1],'different-proposition')):
            self.recheck(self.reuse(scope=scope),'MISSING_OR_INVALID_EVIDENCE')
        self.pair(OTHER,ids=(3,4))
        self.assertEqual(self.reuse(scope=OTHER).state,'REUSE_FACT')
        self.assertEqual(self.reuse().state,'REUSE_FACT')
        self.assertEqual(len(self.rows()),4)

    def test_dedup_never_overwrite_id_or_source_conflict(self):
        e=self.evidence(1)
        a=self.approve(e)
        self.status(self.append(e,a),'STORED')
        self.assertEqual(self.append(e,a),store.HOLD)
        before=self.rows()
        self.status(self.append(e),'UNCHANGED')
        self.assertEqual(self.append(replace(e,result='CONTRADICTED')),store.HOLD)
        self.assertEqual(self.append(replace(e,event_id='evidence-different-id')),store.HOLD)
        self.assertEqual(self.append(replace(e,account=OTHER[0]),scope=OTHER),store.HOLD)
        self.assertEqual(before,self.rows())
        self.recheck(self.reuse(),'INSUFFICIENT_INDEPENDENT_EVIDENCE')

    def test_expiry_specific_recheck_then_new_pair_not_poisoned(self):
        self.pair(expiry=31)
        self.recheck(self.reuse(now=31),'EXPIRED_OR_FUTURE_PROOF')
        self.pair(checked=32,expiry=130,ids=(3,4),now=40)
        r=self.reuse(now=40)
        self.assertEqual(r.state,'REUSE_FACT')
        self.assertEqual({e.evidence_id for e in r.evidence},{'evidence-3','evidence-4'})
        self.assertEqual(len(self.rows()),4)

    def test_contradiction_retained_and_requires_two_later_confirmations(self):
        self.pair()
        bad=self.evidence(3,checked=20,result='CONTRADICTED')
        self.status(self.append(bad),'STORED')
        self.recheck(self.reuse(),'CONFLICT_OR_INVALIDATION')
        self.status(self.append(self.evidence(4,checked=21)),'STORED')
        self.recheck(self.reuse(),'CONFLICT_OR_INVALIDATION')
        self.status(self.append(self.evidence(5,checked=22)),'STORED')
        r=self.reuse()
        self.assertEqual(r.state,'REUSE_FACT')
        self.assertEqual(r.independent_count,2)
        self.assertEqual(len(self.rows()),5)
        self.assertIn('CONTRADICTED',repr(self.rows()))

    def test_explicit_invalidation_scope_target_and_requalification(self):
        first,second=self.pair()
        invalid=self.invalidation(3,first)
        self.assertEqual(self.append(replace(invalid,account=OTHER[0]),scope=OTHER),store.HOLD)
        self.assertEqual(self.append(replace(invalid,target_evidence_id='nonexistent')),store.HOLD)
        self.status(self.append(invalid),'STORED')
        self.status(self.append(invalid),'UNCHANGED')
        self.recheck(self.reuse(),'CONFLICT_OR_INVALIDATION')
        self.pair(checked=21,ids=(4,5))
        self.assertEqual(self.reuse().state,'REUSE_FACT')
        self.assertEqual(len(self.rows()),5)

    def test_unknown_and_future_proof_requires_specific_recheck(self):
        self.pair()
        self.status(self.append(self.evidence(3,checked=20,result='UNKNOWN')),'STORED')
        self.recheck(self.reuse(),'UNVERIFIED_PROOF')
        self.recheck(self.reuse(now=19),'EXPIRED_OR_FUTURE_PROOF')
        self.assertEqual(self.append(self.evidence(4,checked=31)),store.HOLD)

    def test_stop_consent_owner_alias_shape_and_control(self):
        e=self.evidence(1)
        self.recheck(self.reuse(stop=True),'STOP_OR_OFF')
        for change in ({'confirmed':False},{'stop':True},{'enabled':1},{'connection':object()},
                       {'account':OTHER[0]},{'version':'bad'},{'action':'REUSE'}):
            a=self.approve(e,**change)
            self.assertEqual(self.append(e,a),store.HOLD)
        for change in ({'source':'sk-fixture123456789'},{'account':'name@example.com'},
                       {'expiry':True},{'provenance':'USER_REPORTED'},
                       {'result':'confirmed'}):
            bad=replace(e,**change)
            a=self.approve(bad)
            self.assertEqual(self.append(bad,a),store.HOLD)
        a=self.approve(e)
        a.hook=lambda n:replace(a.approval,stop=n>=2)
        self.assertEqual(self.append(e,a),store.HOLD)
        a.hook=None
        self.assertEqual(self.append(e,a),store.HOLD)
        self.assertEqual(self.rows(),[])

    def test_postcommit_control_loss_uncertain_no_replay(self):
        e=self.evidence(1)
        a=self.approve(e)
        a.hook=lambda n:replace(a.approval,stop=n>=4)
        self.assertEqual(self.append(e,a),store.UNCERTAIN)
        self.assertEqual(len(self.rows()),1)
        self.assertEqual(self.append(e,a),store.HOLD)
        self.assertEqual(len(self.rows()),1)

    def test_final_reuse_observation_actual_db_change_refused(self):
        self.pair()
        a=self.approve()
        def hook(n):
            if n==3:
                self.db.execute('PRAGMA query_only=0')
                e=self.evidence(3,checked=20,result='CONTRADICTED')
                self.db.execute('INSERT INTO proof_events VALUES (?,?,?,?,?,?)',
                                (e.event_id,*SCOPE,e.source,store._encode(e)))
                self.db.commit()
                self.db.execute('PRAGMA query_only=1')
            return replace(a.approval)
        a.hook=hook
        self.recheck(self.reuse(a),'INVALID_APPROVAL_OR_STORE')
        self.assertEqual(len(self.rows()),3)

    def test_context_projection_only_two_recent_witnesses(self):
        self.pair()
        self.pair(checked=20,ids=(3,4))
        r=self.reuse()
        self.assertEqual(r.independent_count,4)
        self.assertEqual(len(r.evidence),2)
        self.assertEqual(tuple(e.evidence_id for e in r.evidence),('evidence-4','evidence-3'))

    def test_old_schema_and_shadowed_fixture_rejected(self):
        from factual_catalog_fixture import SCHEMA
        other=sqlite3.connect(':memory:')
        self.addCleanup(other.close)
        other.execute(SCHEMA)
        other.execute('PRAGMA query_only=1')
        a=self.approve(connection=other)
        self.recheck(store.reuse(a,a.approval,other,account=SCOPE[0],project=SCOPE[1],
                        proposition=SCOPE[2],now=30,enabled=True,stop=False),'INVALID_APPROVAL_OR_STORE')
        self.db.execute('PRAGMA query_only=0')
        self.db.execute('CREATE TEMP TABLE proof_events (event_id TEXT)')
        self.recheck(self.reuse(),'INVALID_APPROVAL_OR_STORE')


if __name__=='__main__':
    unittest.main()
