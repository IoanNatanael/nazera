"""Actual NZ716 SQLite fixture -> presentation -> independent permit -> readback."""
from dataclasses import replace
import hashlib
import json
import sqlite3
import sys
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from factual_catalog_fixture import SCHEMA
from factual_capture_candidate import SourceSnapshot,capture
from factual_pending_fixture import put_pending,list_pending
from factual_pending_review_fixture import accept_pending
from factual_candidate_review import LiteralApproval
from factual_record_codec import FactualRecord,decode,encode
from factual_store_fixture import put,read,identity
from factual_source_correction_fixture import CorrectionOwner,CorrectionState,CorrectionSelection,CorrectionPermit,_find
from project_factual_cross_correction_ui_fixture import SelectionView,selected_correction,confirm_correction

P='project:'+'a'*32; C='c'*32; SESSION='e'*32
OLD='vreau mașină roșie cu jante aurii'; NEW='acum o vreau albastră'
sha=lambda x:hashlib.sha256(x).hexdigest()

class Owner(CorrectionOwner):
    def __init__(self,generation=3):
        self.db=sqlite3.connect(':memory:',cached_statements=0);self.db.execute(SCHEMA)
        self.old=FactualRecord('1'*32,1,P,'pin',OLD,'USER_REPORTED',10,10,None,'active')
        put(self.db,self.old,scope=P,enabled=True,stop=False)
        current=SourceSnapshot('2'*32,1,P,'user','🚗 '+NEW+'!')
        raw=capture(current,source_message_id=current.message_id,revision=1,scope=P,start=2,end=2+len(NEW),
            value=NEW,kind='preference',importance=6,mode='automatic',enabled=True,stop=False,timestamp=100,expiry=500).canonical
        self.new=decode(raw)
        assert put_pending(self.db,raw,current=current,scope=P,start=2,end=2+len(NEW),timestamp=100,expiry=500,now=100,enabled=True,stop=False).status=='STORED_PENDING'
        self.state=CorrectionState(self.db,P,('a'*32,),generation,SESSION,current,120,True,False)
        self.sel=CorrectionSelection(P,self.old.source_message_id,1,sha(encode(self.old)),self.new.source_message_id,1,sha(raw),'pending')
        self.conversation=C;self.visible=True;self.permit=None
    def observe_correction(self):return self.state
    def approved_correction(self):return self.permit
    def observe(self):return SelectionView(self,self.state,self.conversation,self.sel,2,2+len(NEW),self.visible)
    def approve(self):
        # Independent fixed fixture approval; never constructed from UI payload.
        self.permit=CorrectionPermit('d'*32,self.state,self.sel,sha(self.state.current.text.encode()),2,2+len(NEW),110,200,True)
    def projection(self):return selected_correction(self,self.observe)
    def payload(self):
        p=self.projection()['selection'];return {**{k:v for k,v in p.items() if k not in ('fixture','enabled','stop','visible')},'status':'CROSS_SOURCE_CONFIRMATION_REQUIRED','operational_authority':False}
    def confirm(self,payload):return confirm_correction(self,self.observe,payload,self.permit)
    def verified(self):
        old=_find(self.db,P,self.old.source_message_id,False)
        return old.status=='deleted' and old.revision==2 and old.value=='' and read(self.db,scope=P,enabled=True,stop=False,now=120)==(replace(self.new,provenance='USER_REPORTED'),) and not list_pending(self.db,scope=P,enabled=True,stop=False,now=120).records

class Test(unittest.TestCase):
    def setUp(self):self.o=Owner();self.addCleanup(self.o.db.close)
    def test_exact_projection_and_explicit_atomic_readback(self):
        o=self.o;p=o.projection();self.assertEqual(p['status'],'DATA_READY');self.assertEqual(p['selection']['old']['value'],OLD);self.assertEqual(p['selection']['new']['value'],NEW)
        self.assertNotIn('🚗',json.dumps(p,ensure_ascii=False));self.assertNotIn('permit',json.dumps(p))
        request=o.payload();self.assertEqual(o.confirm(request)['status'],'HOLD');o.approve()
        self.assertEqual(o.confirm(request),{'status':'CORRECTED_AND_RETIRED','operational_authority':False});self.assertTrue(o.verified())
        self.assertEqual(o.projection()['status'],'HOLD');self.assertEqual(o.confirm(request)['status'],'HOLD')
    def test_already_accepted_exact_new_source_is_preserved(self):
        o=self.o;s=o.state;raw=encode(o.new)
        permit=LiteralApproval(sha(raw),sha(s.current.text.encode()),2,2+len(NEW),110,200)
        r=accept_pending(o.db,scope=P,pending_id=identity('project:v1:factual-pending:'+'a'*32,o.new.source_message_id),
            revision=1,candidate_sha256=sha(raw),current=s.current,start=2,end=2+len(NEW),approval=permit,now=120,enabled=True,stop=False)
        self.assertEqual(r.status,'ACCEPTED_AND_RETIRED')
        accepted=replace(o.new,provenance='USER_REPORTED');o.sel=replace(o.sel,new_state='accepted',new_sha256=sha(encode(accepted)))
        request=o.payload();o.approve();self.assertEqual(o.confirm(request)['status'],'CORRECTED_ACCEPTED');self.assertTrue(o.verified())
    def test_modified_literal_digest_revision_scope_and_controls_hold(self):
        o=self.o;req=o.payload();o.approve()
        for change in ({'old':{**req['old'],'sha256':'0'*64}},{'new':{**req['new'],'value':'merged'}},{'new':{**req['new'],'revision':True}},{'conversation':'b'*32},{'generation':4}):
            self.assertEqual(o.confirm({**req,**change})['status'],'HOLD')
        o.state=replace(o.state,stop=True);self.assertEqual(o.projection()['status'],'HOLD');self.assertEqual(o.confirm(req)['status'],'HOLD')
        o.state=replace(o.state,stop=False);o.visible=False;self.assertEqual(o.confirm(req)['status'],'HOLD');self.assertFalse(o.verified())
    def test_conversation_drift_during_core_observation_blocks(self):
        o=self.o;req=o.payload();o.approve();counter=0
        def observe():
            nonlocal counter;counter+=1
            if counter>=4:o.conversation='b'*32
            return o.observe()
        result=confirm_correction(o,observe,req,o.permit)
        self.assertIn(result['status'],('HOLD','ROLLED_BACK'));self.assertFalse(o.verified())

if __name__=='__main__':
    if len(sys.argv)==3 and sys.argv[1] in ('projection','confirm'):
        o=Owner(int(sys.argv[2]))
        try:
            if sys.argv[1]=='projection':print(json.dumps(o.projection(),ensure_ascii=False))
            else:
                request=json.load(sys.stdin);o.approve();r=o.confirm(request)
                print(json.dumps({'result':r,'verified':o.verified()},ensure_ascii=False))
        finally:o.db.close()
    else:unittest.main()
