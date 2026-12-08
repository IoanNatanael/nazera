"""PREPARED for exact combined checkout. Typed registry + real SQLite fixture;
no product LearningEngine activation, no SHADOW/ACTIVE execution.
"""
from dataclasses import replace
import unittest
import test_cle_host_components as f
import cle_budget as b
import cle_admission_registry as reg
from learning_core.authorized import AdmissionContext
from learning_core.contract import canonical
from learning_evidence_adapter import EvidenceRequest,EvidenceRef,_policy_identity
from security_control import SecurityDenied

class TypedRegistryTests(unittest.TestCase):
    setUp=f.ComponentTests.setUp
    tx=f.ComponentTests.tx
    activate=f.ComponentTests.activate
    grant=f.ComponentTests.grant
    def setup_registry(self,db):
        self.activate(db);self.grant(db,f.M)
        db.execute('DELETE FROM execution_activity');self.grant(db,'operator:test','operator')
        ctx=AdmissionContext('admit','SHADOW','fixture-baseline','fixture-budget',str(self.root/'learning'/'shadow.sqlite'),1000)
        req=EvidenceRequest(f.SRC,f.M,'fixture-exp',1,EvidenceRef(f.E,1))
        claim=canonical({'kind':'exact_arithmetic','op':'add','a':2,'b':3,'numerator':5,'denominator':1})
        # Registry fixture material, NOT an operational receipt or proof test.
        material={'policy':list(_policy_identity()),'fixture':True}
        handle=reg.register(db,'operator:test',ctx,req,claim,material,self.now)
        self.assertEqual(reg.register(db,'operator:test',ctx,req,claim,material,self.now),handle)
        return ctx,req,claim,material,handle
    def test_immutable_scope_and_material_across_reopen(self):
        with self.tx() as db:
            ctx,req,claim,material,handle=self.setup_registry(db)
            with self.assertRaises(SecurityDenied):reg.register(db,'operator:test',ctx,req,claim,{'changed':True},self.now)
        with self.tx() as db:
            self.assertEqual(reg.lookup(db,ctx,handle),(req,claim,material))
            with self.assertRaises(SecurityDenied):reg.lookup(db,replace(ctx,budget_id='other'),handle)
    def test_applicability_global_precharge_and_exhaustion(self):
        with self.tx() as db:
            ctx,_,_,_,handle=self.setup_registry(db)
            db.execute('DELETE FROM execution_activity');self.grant(db,f.OWNER,'shadow')
            ctx=replace(ctx,operation='applicability',duration_ms=None)
            ident=reg.reserve(db,f.OWNER,ctx,handle,reg.operation_binding(ctx,handle),b.vector(actions=1,checks=2,milliseconds=1000),self.now)
            self.assertEqual(b.usage(db)['charged']['learning']['checks'],2)
            db.execute("UPDATE cle_operation SET state='COMMITTED' WHERE id=?",(ident,))
            with self.assertRaises(SecurityDenied):reg.reserve(db,f.OWNER,ctx,handle,reg.operation_binding(ctx,handle),b.vector(actions=1,checks=2,milliseconds=1000),self.now)
    def test_admin_revocation_persists_without_budget(self):
        with self.tx() as db:
            ctx,_,_,_,handle=self.setup_registry(db)
            revoke=replace(ctx,operation='revoke',duration_ms=None)
            reg.tombstone(db,'operator:test',revoke,handle,self.now)
        with self.tx() as db:
            with self.assertRaises(SecurityDenied):reg.lookup(db,ctx,handle)
            self.assertIsNotNone(reg.lookup(db,revoke,handle,administrative=True))
            self.assertEqual(db.execute('SELECT propagation_pending FROM cle_observation').fetchone(),(1,))
            self.assertEqual(b.usage(db)['charged']['learning']['checks'],0)
