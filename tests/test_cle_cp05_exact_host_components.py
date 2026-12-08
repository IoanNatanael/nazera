"""Focused host binding/ledger tests, not integrated LearningEngine acceptance.

Detached runner uses actual CP05 exact-use value objects with explicit stubs.
Run in a checkout with the real Worker I delta to remove those stubs.
"""
from contextlib import closing
from dataclasses import replace,asdict
from pathlib import Path
import json, os, sqlite3, time, unittest
from types import SimpleNamespace
from unittest.mock import patch

import cle_active_manifest as m
import cle_active_profile as active
import cle_exact_host as exact
import cle_admission_registry as registry
import cle_budget as b
import learning_admission_port as port
import learning_host as host
from learning_core import exact_use as X,authorized,contract,budget as cb
from security_control import SecurityDenied
import test_cle_cp05_manifest_components as previous
OWNER=previous.OWNER
REQUEST=previous.REQUEST

HANDLE='obs-ref:'+'a'*64
RID='1'*32
CID='2'*32
OP='3'*32
MISSION='synthetic-consumer-1'

class ExactHostComponents(unittest.TestCase):
    # Use the previous fixture setup without inheriting or rerunning its 35 tests.
    tx=previous.ManifestComponents.tx
    start=previous.ManifestComponents.start
    fresh=previous.ManifestComponents.fresh
    seal=previous.ManifestComponents.seal
    create=previous.ManifestComponents.create
    def setUp(self):
        previous.ManifestComponents.setUp(self)
        self.enterContext(patch.dict(os.environ,{'RSA_DATA':str(self.root)}))
        self.request=X.ExactUseRequest(HANDLE,X.LessonKey('lesson:test',1),X.ApplicationContext('mathematics',contract.canonical({'kind':'exact_arithmetic','op':'mul','a':17,'b':23}),contract.canonical({'arithmetic':'exact_rational'})))
        self.context=authorized.AdmissionContext('retrieve','ACTIVE',self.ident['baseline_id'],self.ident['budget_id'],str(self.core),1000,1)
        self.exact=X.ExactUseContext(self.context,self.request)
        self.data=X.KnowledgeData('lesson:test',1,'semantic:'+'b'*64,'reference-family:'+'c'*64,'mathematics','semantic',contract.canonical({'kind':'exact_arithmetic','op':'mul','a':17,'b':23,'numerator':391,'denominator':1}))
        self.result=X.ExactUseResult(X.ExactUseStatus.ELIGIBLE,self.data,contract.digest(self.data.as_record()))
        self.config={'consumer_missions':{MISSION:{'application':asdict(self.request.application),'consumer':'rational_plus_one/1.0'}}}
        # Explicit fixture approval; real runtime-pin checking is a separate test.
        self.ident['configuration_digest']=b.digest(self.config)
        token=active._APPROVAL.set((b.canonical(self.ident),self.root,'{}',b.canonical(self.config)))
        self.addCleanup(active._APPROVAL.reset,token)
        self.paths=SimpleNamespace(profile=self.root,workspace=self.root)

    def setup_profile(self):
        self.start();self.fresh()
        with closing(sqlite3.connect(self.core)) as db,db:
            db.execute('DROP TABLE reservation')
            db.execute('CREATE TABLE reservation(id TEXT PRIMARY KEY,budget_id TEXT,amounts TEXT,purpose TEXT,created REAL)')
        return self.seal()

    def operation(self,db,ctx=None):
        ctx=ctx or self.exact
        inv=exact.invocation(ctx,RID,MISSION)
        binding=registry.operation_binding(ctx.admission,HANDLE,inv)
        b.reserve(db,OP,'learning',b.vector(actions=1,checks=2,milliseconds=4000),time.time())
        db.execute("INSERT INTO cle_operation VALUES(?,?, 'evidence',?,'ADMITTED',NULL,NULL)",(OP,OWNER,binding))
        b.bind_request(db,RID,OP)
        return inv,binding

    def receipt(self,db,*,stages=None):
        inv,binding=self.operation(db)
        raw=exact.checked_result(self.exact,self.result,exact.STAGES['retrieve'],2)
        result={'operation':OP,'request_id':RID,'mode':'OFF','purpose':'retrieve','stages':list(exact.STAGES['retrieve'] if stages is None else stages),'checks_reserved':2,'checks_attempted':2,'core_reservation':'reservation:fixture','core_reservation_required':True,'core_result':{'exact_context_digest':contract.digest(self.exact.as_record()),'mission_id':MISSION,'handle':HANDLE,'retrieval':None,'exact_result':raw,'consumption':None},'invocation_digest':inv,'profile_generation':0}
        db.execute('UPDATE cle_operation SET core_reservation=? WHERE id=?',('reservation:fixture',OP))
        b.commit_request(db,OP,result)
        return result

    def test_exact_context_and_scope(self):
        self.assertEqual(json.loads(registry.scope(self.context))['mode'],'ACTIVE')
        for c in (replace(self.context,limit=None),replace(self.context,mode='SHADOW'),replace(self.context,operation='applicability',limit=None)):
            with self.assertRaises(SecurityDenied):registry.scope(c)
        self.assertEqual(registry.CHECKS['admit'],1)
        self.assertEqual([registry.CHECKS[k] for k in ('validate','retrieve','consume_recheck')],[2,2,2])

    def test_binding_changes_with_context_and_request_id(self):
        x=exact.invocation(self.exact,RID,MISSION)
        self.assertNotEqual(x,exact.invocation(self.exact,CID,MISSION))
        self.assertNotEqual(x,exact.invocation(replace(self.exact,admission=replace(self.context,duration_ms=2000)),RID,MISSION))
        with self.assertRaises(SecurityDenied):exact.invocation(self.exact,RID,'unapproved-mission')
        with self.assertRaises(SecurityDenied):exact.invocation(self.context,RID,MISSION)

    def test_unapproved_context_denied(self):
        application=replace(self.request.application,task_json=contract.canonical({'kind':'exact_arithmetic','op':'mul','a':23,'b':17}))
        with self.assertRaises(SecurityDenied):exact.invocation(replace(self.exact,request=replace(self.request,application=application)),RID,MISSION)

    def test_eligible_requires_complete_stages(self):
        stages=exact.STAGES['retrieve']
        self.assertEqual(exact.checked_result(self.exact,self.result,stages,2),self.result.as_record())
        for prefix,checks in ((stages[:-1],2),(stages,1),(('retrieve','evaluate_gate'),1)):
            with self.assertRaises(SecurityDenied):exact.checked_result(self.exact,self.result,prefix,checks)

    def test_negative_prefix_and_no_data(self):
        negative=X.ExactUseResult(X.ExactUseStatus.NOT_ELIGIBLE,None,None)
        self.assertEqual(exact.checked_result(self.exact,negative,('retrieve',),0)['status'],'NOT_ELIGIBLE')
        with self.assertRaises(SecurityDenied):exact.checked_result(self.exact,negative,exact.STAGES['retrieve'],2)

    def test_wrong_lesson_and_expected_digest_rejected(self):
        with self.assertRaises(SecurityDenied):exact.checked_result(replace(self.exact,request=replace(self.request,lesson=X.LessonKey('lesson:other',1))),self.result,exact.STAGES['retrieve'],2)
        ctx=X.ExactUseContext(replace(self.context,operation='consume_recheck'),self.request,'0'*64)
        with self.assertRaises(SecurityDenied):exact.checked_result(ctx,self.result,exact.STAGES['consume_recheck'],2)

    def test_deterministic_consumer_uses_payload(self):
        actual=exact.deterministic_consumer(self.data)
        self.assertEqual(actual['output'],{'numerator':392,'denominator':1,'unit':'scalar'})
        self.assertEqual(actual['payload_digest'],self.result.data_digest)
        data=replace(self.data,claim_json=contract.canonical({'kind':'exact_arithmetic','op':'mul','a':17,'b':23,'numerator':400,'denominator':1}))
        # Test data dependency only, not epistemic validation or authorization.
        self.assertEqual(exact.deterministic_consumer(data)['output']['numerator'],401)
        with self.assertRaises(SecurityDenied):exact.deterministic_consumer(self.data.as_record())

    def test_historical_retrieval_exact_receipt(self):
        self.setup_profile()
        with self.tx() as db:self.receipt(db)
        with self.tx() as db:
            old,digest=exact.retrieval_receipt(db,self.exact,RID,MISSION)
            self.assertEqual(digest,self.result.data_digest)
            self.assertEqual(old['operation'],OP)
            recheck=X.ExactUseContext(replace(self.context,operation='consume_recheck'),self.request,digest)
            self.assertNotEqual(exact.invocation(recheck,CID,MISSION,retrieval=old),exact.invocation(self.exact,RID,MISSION))
            with self.assertRaises(SecurityDenied):exact.invocation(recheck,RID,MISSION,retrieval=old)
            with self.assertRaises(SecurityDenied):exact.retrieval_receipt(db,replace(self.exact,admission=replace(self.context,duration_ms=2000)),RID,MISSION)

    def test_truncated_retrieval_receipt_rejected(self):
        self.setup_profile()
        with self.tx() as db:self.receipt(db,stages=('retrieve',))
        with self.tx() as db:
            with self.assertRaises(SecurityDenied):exact.retrieval_receipt(db,self.exact,RID,MISSION)

    def test_exact_session_wrapper_not_flattened_or_reborrowed(self):
        p=port.AdmissionPort(self.context,HANDLE)
        state=SimpleNamespace(_context=self.context,_exact_context=self.exact,_borrowed=False,guard=lambda:None)
        token=p._active.set(state)
        try:
            with self.assertRaises(SecurityDenied):
                with p.session(self.context):pass
            with self.assertRaises(SecurityDenied):
                with p.session(replace(self.exact,request=replace(self.request,lesson=X.LessonKey('other',1)))):pass
            with p.session(self.exact) as s:self.assertIs(s,state)
            with self.assertRaises(SecurityDenied):
                with p.session(self.exact):pass
        finally:p._active.reset(token)

    def test_reservation_exact_link_no_double_charge(self):
        self.setup_profile()
        with self.tx() as db:
            self.operation(db)
            before=b.usage(db)['charged']['learning'].copy()
            expected=active.expected_reservation(self.context)
            self.assertEqual(expected,(cb.amounts({'checks':2,'milliseconds':1000}),'authorized_retrieve'))
            local={'reservation:fixture':expected}
            self.assertEqual(active.reconcile_reservation(db,OP,self.context,{},local),'reservation:fixture')
            self.assertEqual(active.reconcile_reservation(db,OP,self.context,{},local,final=True),'reservation:fixture')
            self.assertEqual(before,b.usage(db)['charged']['learning'])
            active._verify_links(db,local)

    def test_wrong_reservation_purpose_and_count_refused(self):
        self.setup_profile()
        with self.tx() as db:
            self.operation(db)
            expected=active.expected_reservation(self.context)
            for rows in ({'a':(expected[0],'validate')},{'a':expected,'b':expected},{}):
                with self.assertRaises(SecurityDenied):active.reconcile_reservation(db,OP,self.context,{},rows,final=True)
            self.assertIsNone(db.execute('SELECT core_reservation FROM cle_operation').fetchone()[0])

    def test_active_verify_and_advance_real_sqlite(self):
        prior=self.setup_profile()
        scope=json.loads(registry.scope(self.context))
        with self.tx() as db:
            found,inv,cp=active.verify(db,self.paths,scope,lambda:None)
            self.assertEqual(found['generation'],prior['generation'])
            self.assertEqual(inv['reservations'],{})
            updated,_=active.advance(db,self.paths,scope,found,lambda:None)
            self.assertEqual(updated['generation'],1)
        with self.tx() as db:self.assertEqual(active.verify(db,self.paths,scope,lambda:None)[0]['generation'],1)

    def test_active_unknown_operation_blocks_adoption(self):
        self.setup_profile()
        with self.tx() as db:
            self.operation(db);db.execute("UPDATE cle_operation SET state='UNCERTAIN' WHERE id=?",(OP,))
        with self.tx() as db:
            with self.assertRaises(SecurityDenied):active.verify(db,self.paths,json.loads(registry.scope(self.context)),lambda:None)

    def test_propagation_intent_cannot_be_reused_after_fence(self):
        self.setup_profile()
        body={'handle':HANDLE}
        with self.tx() as db:
            binding,raw=m._record(db,'prop-1','propagate',body)
            db.execute("INSERT INTO cle_active_admin VALUES('prop-1','propagate',?,?,'INTENT',NULL)",(binding,raw))
        with self.tx() as db:
            with self.assertRaises(SecurityDenied):active.load(db)
            tok=active._PROPAGATION.set(('prop-1','propagate',binding,'INTENT'))
            try:self.assertEqual(active.load(db)['scope'],'ACTIVE')
            finally:active._PROPAGATION.reset(tok)
            with self.assertRaises(SecurityDenied):active.load(db)

    def test_consumed_dependency_revocation(self):
        self.setup_profile()
        receipt={'core_result':{'handle':HANDLE,'consumption':{'state':'CONSUMED'}}}
        with self.tx() as db:
            db.execute('INSERT INTO cle_observation(handle,proof,mission,scope,request,claim,material) VALUES(?,?,?,?,?,?,?)',(HANDLE,'a'*64,OWNER,registry.scope(self.context),'{}','{}','{}'))
            self.assertEqual(exact.dependent_status(db,receipt),'CONSUMED_HISTORICAL')
            db.execute('UPDATE cle_observation SET revoked=1,propagation_pending=1 WHERE handle=?',(HANDLE,))
            self.assertEqual(exact.dependent_status(db,receipt),'REEVALUATION_REQUIRED')
        with self.tx() as db:self.assertEqual(exact.dependent_status(db,receipt),'REEVALUATION_REQUIRED')

    def test_runtime_minimum_inventory_is_mandatory(self):
        with self.assertRaisesRegex(SecurityDenied,'inventory_incomplete'):active._measure()

    def test_administrative_only_scope_cannot_adopt(self):
        token=active._ADMIN_ONLY.set(True)
        try:
            self.assertEqual(active.require_active_harness(administrative=True),self.root)
            with self.assertRaises(SecurityDenied):active.require_active_harness()
            with self.assertRaises(SecurityDenied):port.AdmissionPort(self.context,HANDLE)
        finally:active._ADMIN_ONLY.reset(token)

    def test_active_admin_identity_anchored(self):
        self.setup_profile()
        with self.tx() as db:
            self.assertEqual(active._verify_admin_identity(db,self.root,self.ident),self.ident)
            with self.assertRaises(SecurityDenied):
                active._verify_admin_identity(db,self.root,{**self.ident,'experiment_id':'different'})

    def test_operator_slot_requires_live_active_harness(self):
        self.setup_profile()
        with self.tx() as db:
            _,binding=self.operation(db)
            self.assertEqual(b.check_operation(db,OP,OWNER,'evidence',binding,time.time(),slot_kind='operator')['checks'],2)
            with self.assertRaises(SecurityDenied):b.check_operation(db,OP,OWNER,'evidence',binding,time.time())
            mark=active._ADMIN_ONLY.set(True)
            try:
                with self.assertRaises(SecurityDenied):b.check_operation(db,OP,OWNER,'evidence',binding,time.time(),slot_kind='operator')
            finally:active._ADMIN_ONLY.reset(mark)

    def test_wrong_profile_path_and_no_harness(self):
        with self.assertRaises(SecurityDenied):active.require_harness(SimpleNamespace(profile=self.root.parent,workspace=self.root.parent))
        with patch.dict(os.environ,{'RSA_DATA':str(self.root.parent)}):
            with self.assertRaises(SecurityDenied):active.require_active_harness()

if __name__=='__main__':unittest.main()
