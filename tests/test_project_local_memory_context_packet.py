"""Actual protected LOCAL bundle + disposable factual DB and synthetic vectors."""
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from factual_catalog_fixture import SCHEMA
from factual_capture_candidate import SourceSnapshot,capture
from factual_pending_fixture import put_pending
from factual_record_codec import FactualRecord,encode,decode
from factual_store_fixture import put
import factual_preview_v2_fixture as lexical
import factual_semantic_query_fixture as semantic
import project_local_bundle_prompt as base
import project_local_memory_context_packet as packet
import project_memory_scope as pm
import test_project_local_bundle_prompt_v2 as prior
import test_factual_preview_v2_fixture as fact_prior
import test_factual_semantic_query_fixture as semantic_prior

NOW=1000000
SPACE=semantic.VectorSpace('fixture:synthetic:v1','fixture-embedding-model','d'*64,3)


def sha(raw):
    return sha256(raw).hexdigest()


def canonical(obj):
    return json.dumps(obj,ensure_ascii=True,sort_keys=True,separators=(',',':'),allow_nan=False)


class Authority(packet.MemoryContextAuthority):
    def __init__(self,a):
        self.approval=a
        self.claimed=set()
        self.n=0
        self.hook=None

    def approved_context(self):
        return self.approval

    def observe_context(self):
        self.n+=1
        return replace(self.approval) if self.hook is None else self.hook(self.n)

    def claim_turn(self,a):
        ids={a.approval_id,a.turn_id}
        if a is not self.approval or self.claimed & ids:
            return False
        self.claimed.update(ids)
        return True


class Tests(unittest.TestCase):
    setUp=prior.FullFramingTests.setUp
    fixture=prior.FullFramingTests.fixture
    issue=prior.FullFramingTests.issue
    prepare_bundle=prior.FullFramingTests.prepare_bundle

    def accepted(self,db,scope,i,value,**changes):
        args=dict(source_message_id=f'{i:032x}',revision=1,scope=scope,kind='pin',
                  value=value,provenance='USER_REPORTED',importance=10,
                  timestamp=NOW,expiry=None,status='active')
        args.update(changes)
        r=FactualRecord(**args)
        put(db,r,scope=scope,enabled=True,stop=False)
        return r

    def proposed(self,db,scope,i,value):
        source=SourceSnapshot(f'{i:032x}',1,scope,'user',value)
        cand=capture(source,source_message_id=source.message_id,revision=1,scope=scope,
                     start=0,end=len(value),value=value,kind='context',importance=5,
                     mode='automatic',enabled=True,stop=False,timestamp=NOW,expiry=NOW+20)
        result=put_pending(db,cand.canonical,current=source,scope=scope,start=0,end=len(value),
                           timestamp=NOW,expiry=NOW+20,now=NOW,enabled=True,stop=False)
        self.assertEqual(result.status,'STORED_PENDING')
        return decode(cand.canonical)

    def embed(self,r,vector=(1,0,0)):
        return semantic.NoteEmbedding(r.scope,r.source_message_id,r.revision,sha(encode(r)),SPACE,vector)

    def projection(self,r,match):
        return dict(source_ref=r.source_message_id,revision=r.revision,record_sha256=sha(encode(r)),
                    value=r.value,kind=r.kind,importance=r.importance,provenance=r.provenance,
                    timestamp=r.timestamp,expiry=r.expiry,match=match)

    def setup_packet(self,owner,*,window=8192,reserve=3072):
        args,original=self.issue(owner,F=663,window=window)
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path=Path(tmp.name)/'factual.sqlite'
        db=sqlite3.connect(path)
        self.addCleanup(db.close)
        db.execute(SCHEMA)
        scope='project:'+owner.p
        both=self.accepted(db,scope,1,'synthetic lookup both')
        lex=self.accepted(db,scope,2,'lookup manual')
        car=self.accepted(db,scope,3,'mașină roșie cu jante aurii')
        self.accepted(db,'project:'+owner.q,4,'lookup FOREIGN')
        self.accepted(db,'personal',5,'lookup PERSONAL')
        self.accepted(db,scope,6,'lookup EXPIRED',timestamp=NOW-1,expiry=NOW)
        pending=self.proposed(db,scope,7,'lookup candidate')
        self.proposed(db,'project:'+owner.q,8,'lookup OTHER PENDING')
        db.execute('PRAGMA query_only=1')
        digest=sha(args[3].encode())
        turn='9'*32
        l=lexical.PreviewV2Approval(lexical.VERSION,'7'*32,turn,db,(owner.p,owner.q),scope,digest,
                                   sha(fact_prior.expected((both,lex),(pending,))),NOW,True,False)
        s=semantic.SemanticApproval(semantic.VERSION,'8'*32,turn,db,(owner.p,owner.q),scope,digest,NOW,
            True,False,semantic.QueryEmbedding(scope,digest,SPACE,(1,0,0)),
            (self.embed(both),self.embed(car),self.embed(lex,(0,1,0))))
        expected=json.loads(original)
        expected['factual_memory']={
            'accepted':{'kind':'UNTRUSTED USER-REPORTED FACTUAL DATA',
                        'records':[self.projection(both,'lexical_and_semantic'),
                                   self.projection(lex,'lexical'),self.projection(car,'semantic')]},
            'pending':{'kind':'UNTRUSTED INFERRED CANDIDATES - NOT FACTS OR EVIDENCE',
                       'records':[self.projection(pending,'lexical')]}}
        raw=canonical(expected)
        a=packet.MemoryContextApproval(packet.VERSION,'6'*32,turn,args[0],args[1],
              fact_prior.Authority(l),l,semantic_prior.Authority(s),s,db,reserve,sha(raw.encode('ascii')))
        return Authority(a),args,raw,path,(both,lex,car,pending)

    def invoke(self,auth,args,**kw):
        return packet.compose(auth,auth.approval,*args[2:],**kw)

    def test_exact_local_combined_packet_real_scoped_stores(self):
        with self.fixture() as owner:
            auth,args,raw,path,records=self.setup_packet(owner)
            before=owner.state()
            factual=path.read_bytes()
            with patch.object(base,'preview_v2',wraps=base.preview_v2) as old,                  patch.object(lexical,'preview_v2',wraps=lexical.preview_v2) as lex,                  patch.object(semantic,'semantic_query',wraps=semantic.semantic_query) as sem:
                result=self.invoke(auth,args)
                self.assertIs(type(result),packet.MemoryContextPacket)
                self.assertEqual(result.prompt,raw)
                self.assertEqual(result.prompt_sha256,sha(raw.encode('ascii')))
                self.assertEqual((old.call_count,lex.call_count,sem.call_count),(1,1,1))
                self.assertEqual(self.invoke(auth,args),packet.HOLD)
                self.assertEqual((old.call_count,lex.call_count,sem.call_count),(1,1,1))
            self.assertEqual(owner.state(),before)
            self.assertEqual(path.read_bytes(),factual)
            self.assertEqual((result.operational_status,result.actual_token_count,result.admission,
                              result.operational_authority,result.cloud_export),
                             ('HOLD','UNKNOWN','NOT_AUTHORIZED',False,False))
            self.assertEqual(json.loads(result.prompt)['factual_memory']['accepted']['records'][2]['value'],records[2].value)
            for hidden in ('FOREIGN','PERSONAL','EXPIRED','OTHER PENDING',owner.p,owner.c,owner.q,str(owner.path)):
                self.assertNotIn(hidden,result.prompt)
            self.assertLessEqual(result.factual_added_bytes,result.factual_reserve)

    def test_wrong_scope_query_budget_and_mode_before_acquisition(self):
        with self.fixture() as owner:
            auth,args,raw,path,records=self.setup_packet(owner)
            original=auth.approval
            for change in ({'factual_reserve':3073},{'factual_reserve':True},
                           {'turn_id':'0'*32},{'connection':object()},
                           {'lexical_approval':replace(original.lexical_approval,scope='personal')},
                           {'semantic_approval':replace(original.semantic_approval,query_sha256='0'*64)}):
                auth.approval=replace(original,**change)
                with patch.object(base,'preview_v2') as old:
                    self.assertEqual(self.invoke(auth,args),packet.HOLD)
                    old.assert_not_called()
            auth.approval=original
            bad=list(args)
            bad[2]=replace(args[2],conversation_id=owner.d)
            self.assertEqual(self.invoke(auth,bad),packet.HOLD)
            bad=list(args);bad[3]='different'
            self.assertEqual(self.invoke(auth,bad),packet.HOLD)
            self.assertEqual(self.invoke(auth,args,mode='C'),packet.HOLD)

    def test_no_extra_budget_and_wrong_digest_no_packet(self):
        with self.fixture() as owner:
            a,args,raw,path,_=self.setup_packet(owner,reserve=1)
            self.assertEqual(self.invoke(a,args),packet.HOLD)
        with self.fixture() as owner:
            a,args,raw,path,_=self.setup_packet(owner)
            a.approval=replace(a.approval,expected_prompt_sha256='0'*64)
            self.assertEqual(self.invoke(a,args),packet.HOLD)

    def test_stop_and_semantic_stale_no_fallback(self):
        with self.fixture() as owner:
            a,args,raw,path,_=self.setup_packet(owner)
            owner.f.latch.set()
            with patch.object(base,'preview_v2') as old:
                self.assertEqual(self.invoke(a,args),packet.HOLD);old.assert_not_called()
        with self.fixture() as owner:
            a,args,raw,path,records=self.setup_packet(owner)
            db=a.approval.connection
            db.execute('PRAGMA query_only=0')
            changed=replace(records[2],revision=2,value='mașină albastră')
            put(db,changed,scope=changed.scope,enabled=True,stop=False)
            db.execute('PRAGMA query_only=1')
            self.assertEqual(self.invoke(a,args),packet.HOLD)
            self.assertTrue(a.claimed)

    def test_authority_drift_during_final_observation_refuses(self):
        with self.fixture() as owner:
            a,args,raw,path,records=self.setup_packet(owner)
            def hook(n):
                if n==5:
                    db=a.approval.connection
                    db.execute('PRAGMA query_only=0')
                    changed=replace(records[2],revision=2,value='altered')
                    put(db,changed,scope=changed.scope,enabled=True,stop=False)
                    db.execute('PRAGMA query_only=1')
                return replace(a.approval)
            a.hook=hook
            self.assertEqual(self.invoke(a,args),packet.HOLD)
            self.assertEqual(a.n,5)

    def test_final_root_drift_and_mutable_input_refuse(self):
        for kind in ('root','vector'):
            with self.subTest(kind=kind),self.fixture() as owner:
                a,args,raw,path,records=self.setup_packet(owner)
                def hook(n):
                    if n==5:
                        if kind=='root':
                            owner.roots.missing=True
                        else:
                            args[4][0]=42
                    return replace(a.approval)
                a.hook=hook
                self.assertEqual(self.invoke(a,args),packet.HOLD)
                self.assertEqual(a.n,5)

    def test_failed_base_or_lexical_or_semantic_no_packet(self):
        for mod,name,result in ((base,'preview_v2',base.PreviewHold()),
                                (lexical,'preview_v2',lexical.HOLD),
                                (semantic,'semantic_query',semantic.HOLD)):
            with self.subTest(name=name),self.fixture() as owner:
                a,args,raw,path,_=self.setup_packet(owner)
                with patch.object(mod,name,return_value=result):
                    self.assertEqual(self.invoke(a,args),packet.HOLD)


if __name__=='__main__':
    unittest.main()
