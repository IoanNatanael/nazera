"""Detached backup export, independent fixture consent and exact row parity."""
from dataclasses import replace
from hashlib import sha256
import json
import sqlite3
import subprocess
import sys
from pathlib import Path
import unittest
from unittest.mock import patch

import factual_memory_export_fixture as x
from factual_catalog_fixture import SCHEMA
from factual_record_codec import FactualRecord, encode
from factual_store_fixture import put, identity, scope_key, SPACE
from factual_pending_fixture import put_pending, list_pending
from factual_source_correction_fixture import (CorrectionOwner, CorrectionPermit,
    CorrectionSelection, CorrectionState, correct_source)
from factual_capture_candidate import SourceSnapshot,capture

P,Q='a'*32,'b'*32
S,T='project:'+P,'project:'+Q
NOTE='mașină roșie cu jante aurii'
DELETED='deleted old literal'
PEER='FOREIGN_LITERAL'
PENDING='PENDING_LITERAL'


class Owner(x.ExportFixtureOwner):
    def __init__(self,s):
        self.s=s;self.preview=x.PreviewPermit('1'*32,s,True);self.approval=None
    def observe_selection(self): return replace(self.s)
    def approved_preview(self): return self.preview
    def approved_export(self): return self.approval


def record(source,scope,value,revision=1,status='active'):
    return FactualRecord(source,revision,scope,'pin',value,'USER_REPORTED',10,revision,None,status)


class Tests(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:');self.addCleanup(self.db.close)
        self.db.execute(SCHEMA)
        self.active=record('1'*32,S,NOTE)
        self.old=record('2'*32,S,DELETED)
        self.tomb=replace(self.old,value='',revision=2,timestamp=2,status='deleted')
        for r in (self.active,self.old,self.tomb,record('1'*32,T,PEER),record('3'*32,'personal','PERSONAL_LITERAL')):
            put(self.db,r,scope=r.scope,enabled=True,stop=False)
        note=SourceSnapshot('4'*32,1,S,'user',PENDING)
        candidate=capture(note,source_message_id=note.message_id,revision=1,scope=S,start=0,end=len(PENDING),
            value=PENDING,kind='preference',importance=6,mode='automatic',enabled=True,stop=False,timestamp=1,expiry=60)
        result=put_pending(self.db,candidate.canonical,current=note,scope=S,start=0,end=len(PENDING),
                           timestamp=1,expiry=60,now=1,enabled=True,stop=False)
        self.assertEqual(result.status,'STORED_PENDING')
        self.db.execute('PRAGMA query_only=ON')
        self.state=x.Selection(self.db,(P,Q),P,1,'c'*32,True,False,('FIXTURE_DUMMY_GUARD',))
        self.owner=Owner(self.state)

    def prepare(self): return x.prepare_export(self.owner,self.owner.preview)
    def approve(self,preview):
        self.owner.approval=x.ExportPermit('2'*32,self.owner.preview,preview,True)
        return self.owner.approval
    def hold(self,result):
        self.assertEqual(result,x.HOLD)
        self.assertEqual(result.raw,b'')

    def test_exact_canonical_selected_current_records_and_tombstones_readonly(self):
        changes=self.db.total_changes;before=self.db.serialize()
        with patch('export_guard.known_secrets',side_effect=AssertionError('no live secret discovery')):
            preview=self.prepare()
            self.assertEqual((preview.active,preview.tombstones,preview.filename),(1,1,'factual-memory.json'))
            self.assertFalse(hasattr(preview,'raw'));self.assertNotIn(NOTE,repr(preview))
            self.hold(x.confirm_export(self.owner,x.ExportPermit('2'*32,self.owner.preview,preview,True)))
            result=x.confirm_export(self.owner,self.approve(preview))
        expected=json.dumps({'version':x.VERSION,'scope':S,'records':[json.loads(encode(r)) for r in (self.active,self.tomb)]},
            ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
        self.assertEqual(result.raw,expected)
        self.assertEqual((result.status,result.sha256,result.operational_authority),('EXPORTED_BYTES',sha256(expected).hexdigest(),False))
        self.assertEqual((preview.size,preview.sha256),(len(expected),result.sha256))
        for forbidden in (DELETED,PEER,PENDING,'PERSONAL_LITERAL','FIXTURE_DUMMY_GUARD'):
            self.assertNotIn(forbidden,result.raw.decode())
        self.assertEqual(self.db.total_changes,changes);self.assertEqual(self.db.serialize(),before)

    def test_scope_and_current_gate_changes_no_bytes(self):
        for change in ({'project':Q},{'generation':2},{'session':'d'*32},{'stop':True},{'enabled':False}):
            self.owner=Owner(self.state);p=self.prepare();a=self.approve(p)
            self.owner.s=replace(self.state,**change)
            self.hold(x.confirm_export(self.owner,a))
            self.owner.s=self.state
            self.hold(x.confirm_export(self.owner,a))

    def test_failed_preview_cannot_replay_after_stop_clears(self):
        self.owner.s=replace(self.state,stop=True)
        self.hold(self.prepare())
        self.owner.s=self.state
        self.hold(self.prepare())

    def test_same_count_changed_content_rejected_and_no_replay(self):
        p=self.prepare();a=self.approve(p)
        self.db.execute('PRAGMA query_only=OFF')
        put(self.db,replace(self.active,revision=2,timestamp=2,value='new explicit'),scope=S,enabled=True,stop=False)
        self.db.execute('PRAGMA query_only=ON')
        self.hold(x.confirm_export(self.owner,a))
        self.hold(x.confirm_export(self.owner,a))

    def test_preview_identity_and_one_shot(self):
        p=self.prepare()
        self.hold(self.prepare())
        self.hold(x.confirm_export(self.owner,self.approve(replace(p))))
        # Invalid copied preview does not consume issued original permit.
        a=self.approve(p)
        self.assertEqual(x.confirm_export(self.owner,a).status,'EXPORTED_BYTES')
        self.hold(x.confirm_export(self.owner,a))
        self.hold(x.confirm_export(self.owner,self.approve(p)))

    def test_secret_recognized_from_independent_fixture_guard(self):
        self.db.execute('PRAGMA query_only=OFF')
        put(self.db,replace(self.active,revision=2,timestamp=2,value='FIXTURE_DUMMY_GUARD'),scope=S,enabled=True,stop=False)
        self.db.execute('PRAGMA query_only=ON')
        self.hold(self.prepare())

    def test_write_enabled_connection_and_wrong_registry_fail_closed(self):
        self.db.execute('PRAGMA query_only=OFF')
        self.hold(self.prepare())
        self.db.execute('PRAGMA query_only=ON')
        self.owner=Owner(replace(self.state,registered_projects=(P,)))
        self.hold(self.prepare())

    def test_changed_observation_after_second_read_discards_result(self):
        p=self.prepare();a=self.approve(p)
        actual=x._read;calls=0
        def read(s):
            nonlocal calls
            calls+=1
            r=actual(s)
            if calls==2:self.owner.s=replace(self.state,stop=True)
            return r
        with patch.object(x,'_read',side_effect=read):
            self.hold(x.confirm_export(self.owner,a))
        self.assertEqual(calls,2)

    def _forget_current_note(self):
        # Actual accepted-store logical deletion; no raw SQL edits or mock data.
        self.db.execute('PRAGMA query_only=OFF')
        try:
            self.assertEqual(put(self.db,replace(self.active,revision=2,timestamp=2,
                value='',status='deleted'),scope=S,enabled=True,stop=False),'STORED')
        finally:
            self.db.execute('PRAGMA query_only=ON')

    def test_final_confirmation_observation_forgets_note_no_old_export(self):
        p=self.prepare();a=self.approve(p)
        actual=self.owner.observe_selection;calls=0
        def observe():
            nonlocal calls
            calls+=1
            if calls==3:self._forget_current_note()
            return actual()
        with patch.object(self.owner,'observe_selection',side_effect=observe):
            self.hold(x.confirm_export(self.owner,a))
        self.assertEqual(calls,3)
        latest,active,deleted=x._read(self.state)
        self.assertEqual((active,deleted),(0,2))
        self.assertNotIn(NOTE,latest.decode())
        self.hold(x.confirm_export(self.owner,a))  # failed attempt stays spent

    def test_final_confirmation_observation_corrects_cross_source_no_old_export(self):
        p=self.prepare();a=self.approve(p)
        pending=list_pending(self.db,scope=S,enabled=True,stop=False,now=5).records
        self.assertEqual(len(pending),1)
        new=pending[0]
        source=SourceSnapshot(new.source_message_id,new.revision,S,'user',PENDING)
        selected=CorrectionSelection(S,self.active.source_message_id,self.active.revision,
            sha256(encode(self.active)).hexdigest(),new.source_message_id,new.revision,
            sha256(encode(new)).hexdigest(),'pending')
        state=CorrectionState(self.db,S,(P,Q),1,'c'*32,source,5,True,False)
        permit=CorrectionPermit('5'*32,state,selected,sha256(PENDING.encode()).hexdigest(),
                                0,len(PENDING),2,10,True)
        class Correction(CorrectionOwner):
            def observe_correction(self):return state
            def approved_correction(self):return permit
        actual=self.owner.observe_selection;calls=0
        def observe():
            nonlocal calls
            calls+=1
            if calls==3:
                self.db.execute('PRAGMA query_only=OFF')
                try:
                    self.assertEqual(correct_source(Correction(),permit).status,
                                     'CORRECTED_AND_RETIRED')
                finally:self.db.execute('PRAGMA query_only=ON')
            return actual()
        with patch.object(self.owner,'observe_selection',side_effect=observe):
            self.hold(x.confirm_export(self.owner,a))
        self.assertEqual(calls,3)
        self.hold(x.confirm_export(self.owner,a))
        self.assertEqual(list_pending(self.db,scope=S,enabled=True,stop=False,now=5).records,())
        # Fresh independent approval exports only the current replacement and tombstones.
        self.owner=Owner(self.state)
        fresh=x.confirm_export(self.owner,self.approve(self.prepare()))
        self.assertEqual(fresh.status,'EXPORTED_BYTES')
        self.assertNotIn(NOTE,fresh.raw.decode())
        active=[r for r in json.loads(fresh.raw)['records'] if r['status']=='active']
        self.assertEqual([(r['source_message_id'],r['value'],r['provenance']) for r in active],
                         [(new.source_message_id,PENDING,'USER_REPORTED')])

    def test_final_preview_observation_forgets_note_no_stale_summary(self):
        actual=self.owner.observe_selection;calls=0
        def observe():
            nonlocal calls
            calls+=1
            if calls==2:self._forget_current_note()
            return actual()
        with patch.object(self.owner,'observe_selection',side_effect=observe):
            self.hold(self.prepare())
        self.assertEqual(calls,2)
        self.assertEqual(x._read(self.state)[1:],(0,2))
        self.hold(self.prepare())

    def test_corrupt_selected_record_rejected(self):
        self.db.execute('PRAGMA query_only=OFF')
        self.db.execute('UPDATE chunks SET content=? WHERE id=? AND space=?',
            ('{}',identity(scope_key(S),self.active.source_message_id),SPACE));self.db.commit()
        self.db.execute('PRAGMA query_only=ON')
        self.hold(self.prepare())

    def test_demo_actual_json_output_matches_preview_digest(self):
        root=Path(__file__).resolve().parents[1]
        entry=[sys.executable,'-I','-S','-B','tools/operator_rehearsal/factual_memory_export_demo.py']
        p=subprocess.run(entry+['--preview'],cwd=root,capture_output=True,timeout=10)
        r=subprocess.run(entry+['--confirm-fixture-export'],cwd=root,capture_output=True,timeout=10)
        self.assertEqual((p.returncode,r.returncode,p.stderr,r.stderr),(0,0,b'',b''))
        preview=json.loads(p.stdout);data=json.loads(r.stdout)
        self.assertEqual((preview['sha256'],preview['size']),(sha256(r.stdout).hexdigest(),len(r.stdout)))
        self.assertEqual((preview['active'],preview['tombstones']),(1,1))
        self.assertEqual([x['status'] for x in data['records']],['active','deleted'])
        self.assertNotIn('exemplu de uitat',r.stdout.decode())
        self.assertNotIn('mașină verde',r.stdout.decode())

    def test_no_truncation_on_byte_cap(self):
        with patch.object(x,'MAX_BYTES',100):
            self.hold(self.prepare())


if __name__=='__main__':unittest.main()
