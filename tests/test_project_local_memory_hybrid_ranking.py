"""Selected local combined packet: saturated lexical lane must not mask analogies."""
from dataclasses import fields,replace
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

import project_local_memory_context_packet as packet
import test_project_local_memory_context_packet as prior
import factual_preview_v2_fixture as lexical
import factual_semantic_query_fixture as semantic
import project_local_bundle_prompt as base
from factual_catalog_fixture import SCHEMA
from factual_store_fixture import put


class Tests(unittest.TestCase):
    setUp=prior.Tests.setUp
    fixture=prior.Tests.fixture
    issue=prior.Tests.issue
    prepare_bundle=prior.Tests.prepare_bundle
    accepted=prior.Tests.accepted
    proposed=prior.Tests.proposed
    embed=prior.Tests.embed
    projection=prior.Tests.projection

    def scenario(self,owner,*,window=8192,reserve=3072):
        args,original=self.issue(owner,F=663,window=window)
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        path=Path(tmp.name)/'factual.sqlite'
        db=sqlite3.connect(path);self.addCleanup(db.close);db.execute(SCHEMA)
        scope='project:'+owner.p
        rows=tuple(self.accepted(db,scope,i,'lookup '+str(i),kind='context',importance=5)
                   for i in range(1,6))
        analogy=self.accepted(db,scope,6,'mașină roșie cu jante aurii',kind='preference',importance=6)
        star=self.accepted(db,scope,7,'vehicul rubiniu, roți aurii')
        irrelevant=self.accepted(db,scope,8,'unrelated starred item')
        self.accepted(db,'project:'+owner.q,9,'lookup FOREIGN')
        self.accepted(db,scope,10,'lookup EXPIRED',timestamp=prior.NOW-1,expiry=prior.NOW)
        pending=self.proposed(db,scope,11,'lookup candidate')
        omitted_lexical=self.accepted(db,scope,12,'lookup omitted lexical',kind='context',importance=5)
        db.execute('PRAGMA query_only=1')
        digest=prior.sha(args[3].encode());turn='9'*32
        l=lexical.PreviewV2Approval(lexical.VERSION,'7'*32,turn,db,(owner.p,owner.q),scope,digest,
                                   prior.sha(prior.fact_prior.expected(rows,(pending,))),prior.NOW,True,False)
        s=semantic.SemanticApproval(semantic.VERSION,'8'*32,turn,db,(owner.p,owner.q),scope,digest,prior.NOW,
            True,False,semantic.QueryEmbedding(scope,digest,prior.SPACE,(1,0,0)),
            (self.embed(analogy,(0.99,0.14,0)),self.embed(star,(0.95,0.31,0)),self.embed(rows[0]),
             self.embed(omitted_lexical),self.embed(irrelevant,(0,1,0))))
        expected=json.loads(original)
        expected['factual_memory']={'accepted':{'kind':lexical.ACCEPTED_LABEL,'records':[
            self.projection(r,'lexical_and_semantic' if i==0 else 'lexical') for i,r in enumerate(rows)]},
            'pending':{'kind':lexical.PENDING_LABEL,'records':[self.projection(pending,'lexical')]}}
        raw=prior.canonical(expected)
        a=packet.MemoryContextApproval(packet.VERSION,'6'*32,turn,args[0],args[1],
            prior.fact_prior.Authority(l),l,prior.semantic_prior.Authority(s),s,db,reserve,prior.sha(raw.encode('ascii')))
        return prior.Authority(a),args,raw,path,(rows,analogy,star,pending,omitted_lexical)

    def test_existing_v1_saturated_actual_compose_documents_starvation(self):
        with self.fixture() as owner:
            auth,args,raw,path,records=self.scenario(owner)
            with patch.object(semantic,'semantic_query',wraps=semantic.semantic_query) as sem:
                result=packet.compose(auth,auth.approval,*args[2:])
            self.assertEqual(sem.call_count,1)
            self.assertIs(type(result),packet.MemoryContextPacket)
            self.assertEqual(result.prompt,raw)
            got=json.loads(result.prompt)['factual_memory']['accepted']['records']
            self.assertEqual(len(got),5)
            self.assertFalse(any(row['match']=='semantic' for row in got))
            self.assertNotIn(records[1].value,result.prompt)
            self.assertNotIn(records[2].value,result.prompt)

    def hybrid(self,auth,raw,records,*,empty=False):
        old=auth.approval
        rows,analogy,star,pending,_=records
        payload=json.loads(raw)
        fact=payload['factual_memory']
        if empty:
            fact['accepted']['records']=[self.projection(r,'lexical') for r in rows]
            s=replace(old.semantic_approval,note_embeddings=())
            old=replace(old,semantic_approval=s,semantic_issuer=prior.semantic_prior.Authority(s))
        else:
            # Independent explicit expected selection, not the production merge.
            # Strongest genuine nonlexical hit has a seat even though an omitted
            # lexical row scores higher; relevant star wins a remaining seat.
            fact['accepted']['records']=[self.projection(star,'semantic'),
                self.projection(rows[0],'lexical_and_semantic'),self.projection(rows[1],'lexical'),
                self.projection(rows[2],'lexical'),self.projection(analogy,'semantic')]
        fact['selection_policy']='strongest_nonlexical_reserve_one_relevant_pin_priority_v1'
        expected=prior.canonical(payload)
        data={f.name:getattr(old,f.name) for f in fields(packet.MemoryContextApproval)}
        data.update(version='project_local_memory_context_packet_v2_hybrid',
                    expected_prompt_sha256=prior.sha(expected.encode('ascii')))
        return prior.Authority(packet.HybridMemoryContextApproval(**data)),expected

    def test_explicit_hybrid_actual_compose_keeps_analogy_and_relevant_star(self):
        with self.fixture() as owner:
            orig,args,raw,path,records=self.scenario(owner)
            auth,expected=self.hybrid(orig,raw,records)
            state=owner.state();before=path.read_bytes()
            with patch.object(base,'preview_v2',wraps=base.preview_v2) as old,                  patch.object(lexical,'preview_v2',wraps=lexical.preview_v2) as lex,                  patch.object(semantic,'semantic_query',wraps=semantic.semantic_query) as sem:
                result=packet.compose_hybrid(auth,auth.approval,*args[2:])
                self.assertIs(type(result),packet.MemoryContextPacket)
                self.assertEqual((result.version,result.prompt,result.prompt_sha256),
                                 (packet.VERSION_HYBRID,expected,prior.sha(expected.encode('ascii'))))
                self.assertEqual((old.call_count,lex.call_count,sem.call_count),(1,1,1))
                self.assertEqual(packet.compose_hybrid(auth,auth.approval,*args[2:]),packet.HOLD)
                self.assertEqual((old.call_count,lex.call_count,sem.call_count),(1,1,1))
            self.assertEqual(owner.state(),state);self.assertEqual(path.read_bytes(),before)
            fact=json.loads(result.prompt)['factual_memory']
            accepted=fact['accepted']['records']
            self.assertEqual((len(accepted),len({r['source_ref'] for r in accepted})),(5,5))
            self.assertEqual(fact['pending']['records'],[self.projection(records[3],'lexical')])
            self.assertEqual(accepted[0]['importance'],10)
            self.assertEqual(accepted[-1]['value'],records[1].value)
            self.assertFalse(lexical._tokens(args[3]) & lexical._tokens(records[1].value))
            for hidden in ('FOREIGN','EXPIRED','unrelated starred item',records[4].value,owner.p,owner.q,owner.c,str(owner.path)):
                self.assertNotIn(hidden,result.prompt)
            self.assertLessEqual(result.factual_added_bytes,result.factual_reserve)
            self.assertLessEqual(len(result.prompt.encode('ascii')),packet.MAX_BYTES)
            self.assertEqual((result.operational_status,result.admission,result.operational_authority,result.cloud_export),
                             ('HOLD','NOT_AUTHORIZED',False,False))

    def test_no_default_upgrade_or_digest_reuse(self):
        with self.fixture() as owner:
            orig,args,raw,path,records=self.scenario(owner)
            auth,expected=self.hybrid(orig,raw,records)
            with patch.object(base,'preview_v2') as old:
                self.assertEqual(packet.compose(auth,auth.approval,*args[2:]),packet.HOLD)
                self.assertEqual(packet.compose_hybrid(orig,orig.approval,*args[2:]),packet.HOLD)
                self.assertFalse(orig.claimed);self.assertFalse(auth.claimed);old.assert_not_called()
            auth.approval=replace(auth.approval,expected_prompt_sha256=orig.approval.expected_prompt_sha256)
            self.assertEqual(packet.compose_hybrid(auth,auth.approval,*args[2:]),packet.HOLD)
            self.assertTrue(auth.claimed)

    def test_empty_semantic_result_is_success_but_failed_search_never_falls_back(self):
        with self.fixture() as owner:
            orig,args,raw,path,records=self.scenario(owner)
            auth,expected=self.hybrid(orig,raw,records,empty=True)
            result=packet.compose_hybrid(auth,auth.approval,*args[2:])
            self.assertIs(type(result),packet.MemoryContextPacket)
            self.assertEqual(result.prompt,expected)
        with self.fixture() as owner:
            orig,args,raw,path,records=self.scenario(owner)
            auth,expected=self.hybrid(orig,raw,records,empty=True)
            with patch.object(semantic,'semantic_query',return_value=semantic.HOLD):
                self.assertEqual(packet.compose_hybrid(auth,auth.approval,*args[2:]),packet.HOLD)

    def test_stop_wrong_query_scope_and_reserve(self):
        with self.fixture() as owner:
            orig,args,raw,path,records=self.scenario(owner)
            auth,expected=self.hybrid(orig,raw,records)
            altered=list(args);altered[3]='other query'
            self.assertEqual(packet.compose_hybrid(auth,auth.approval,*altered[2:]),packet.HOLD)
            altered=list(args);altered[2]=replace(args[2],conversation_id=owner.d)
            self.assertEqual(packet.compose_hybrid(auth,auth.approval,*altered[2:]),packet.HOLD)
            owner.f.latch.set()
            self.assertEqual(packet.compose_hybrid(auth,auth.approval,*args[2:]),packet.HOLD)
            self.assertFalse(auth.claimed)
        with self.fixture() as owner:
            orig,args,raw,path,records=self.scenario(owner)
            auth,expected=self.hybrid(orig,raw,records)
            auth.approval=replace(auth.approval,factual_reserve=1)
            self.assertEqual(packet.compose_hybrid(auth,auth.approval,*args[2:]),packet.HOLD)
            self.assertTrue(auth.claimed)

    def test_stale_source_or_final_callback_drift_never_leaks(self):
        for late in (False,True):
            with self.subTest(late=late),self.fixture() as owner:
                orig,args,raw,path,records=self.scenario(owner)
                auth,expected=self.hybrid(orig,raw,records)
                def change():
                    db=auth.approval.connection
                    db.execute('PRAGMA query_only=0')
                    changed=replace(records[1],revision=2,value='mașină albastră')
                    put(db,changed,scope=changed.scope,enabled=True,stop=False)
                    db.execute('PRAGMA query_only=1')
                if late:
                    def hook(n):
                        if n==5:change()
                        return replace(auth.approval)
                    auth.hook=hook
                else:change()
                self.assertEqual(packet.compose_hybrid(auth,auth.approval,*args[2:]),packet.HOLD)
                self.assertTrue(auth.claimed)
                if late:self.assertEqual(auth.n,5)

    def test_exact_byte_reserve_boundary(self):
        for delta in (0,-1):
            with self.subTest(delta=delta),self.fixture() as owner:
                orig,args,raw,path,records=self.scenario(owner)
                auth,expected=self.hybrid(orig,raw,records)
                original=json.loads(raw);del original['factual_memory']
                extra=len(expected.encode('ascii'))-len(prior.canonical(original).encode('ascii'))
                auth.approval=replace(auth.approval,factual_reserve=extra+delta)
                result=packet.compose_hybrid(auth,auth.approval,*args[2:])
                if delta:
                    self.assertEqual(result,packet.HOLD)
                else:
                    self.assertIs(type(result),packet.MemoryContextPacket)
                    self.assertEqual(result.factual_added_bytes,extra)

    def test_pending_or_expired_semantic_note_is_not_a_fallback(self):
        for kind in ('pending','expired'):
            with self.subTest(kind=kind),self.fixture() as owner:
                orig,args,raw,path,records=self.scenario(owner)
                auth,expected=self.hybrid(orig,raw,records)
                old=auth.approval.semantic_approval
                if kind=='pending':
                    extra=self.embed(records[3])
                else:
                    # Match the actual expired record's bytes; staleness alone denies it.
                    from factual_record_codec import FactualRecord
                    expired=FactualRecord(f'{10:032x}',1,old.scope,'pin','lookup EXPIRED',
                                          'USER_REPORTED',10,prior.NOW-1,prior.NOW,'active')
                    extra=self.embed(expired)
                changed=replace(old,note_embeddings=old.note_embeddings+(extra,))
                auth.approval=replace(auth.approval,semantic_approval=changed,
                                      semantic_issuer=prior.semantic_prior.Authority(changed))
                self.assertEqual(packet.compose_hybrid(auth,auth.approval,*args[2:]),packet.HOLD)
                self.assertTrue(auth.claimed)

    def test_existing_proof_adapter_refuses_new_policy_before_acquisition(self):
        import project_local_proof_context_packet as proof
        import test_project_local_proof_context_packet as proof_prior
        h=proof_prior.Tests('test_persisted_two_observations_third_context_reuses_exact_metadata')
        self.addCleanup(h.doCleanups);h.setUp()
        with h.fixture() as owner:
            outer,args,wire,expected,*_=h.setup_combined(owner)
            old=outer.approval.context_approval
            # Existing small three-note context already fits. Pin the new
            # exact policy bytes independently, but keep old outer contract.
            payload=json.loads(expected)
            payload['factual_memory']['selection_policy']=packet.HYBRID_POLICY
            desired=prior.canonical(payload)
            fields_={f.name:getattr(old,f.name) for f in fields(packet.MemoryContextApproval)}
            fields_.update(version=packet.VERSION_HYBRID,expected_prompt_sha256=prior.sha(desired.encode('ascii')))
            hybrid=prior.Authority(packet.HybridMemoryContextApproval(**fields_))
            outer.approval=replace(outer.approval,context_issuer=hybrid,context_approval=hybrid.approval)
            with patch.object(packet,'compose') as legacy,patch.object(packet,'compose_hybrid') as new:
                self.assertEqual(proof.compose(outer,outer.approval,*args[2:]),proof.HOLD)
                legacy.assert_not_called();new.assert_not_called()
            self.assertFalse(outer.spent);self.assertFalse(hybrid.claimed)


if __name__=='__main__':
    unittest.main()
