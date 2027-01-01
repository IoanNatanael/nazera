"""Restore compatibility is read-only and refuses lost/latest-unknown source."""
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

import factual_memory_export_fixture as export
import factual_memory_restore_gate_fixture as gate
from factual_catalog_fixture import SCHEMA
from factual_record_codec import FactualRecord
from factual_store_fixture import put

P,Q='a'*32,'b'*32
S='project:'+P


class Owner(gate.CurrentCloneOwner):
    def __init__(self,state):
        self.state=state;self.permit=None;self.clone=None
    def approved_check(self):return self.permit
    def approved_clone(self):return self.clone
    def observe_selection(self):return replace(self.state)
    def observe_current_inventory(self):
        return gate.read_current_inventory(self.state.source,self.state.checkpoint_version)


class Tests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
        self.source=sqlite3.connect(Path(temp.name)/'original.sqlite');self.addCleanup(self.source.close)
        self.target=sqlite3.connect(':memory:');self.addCleanup(self.target.close)
        for db in (self.source,self.target):db.execute(SCHEMA)
        self.active=FactualRecord('1'*32,1,S,'pin','current','USER_REPORTED',10,1,None,'active')
        self.old=replace(self.active,source_message_id='2'*32,value='removed literal')
        self.deleted=replace(self.old,value='',revision=2,timestamp=2,status='deleted')
        for r in (self.active,self.old,self.deleted,replace(self.active,scope='project:'+Q,value='foreign')):
            put(self.source,r,scope=r.scope,enabled=True,stop=False)
        self.source.execute('PRAGMA query_only=ON');self.target.execute('PRAGMA query_only=ON')
        self.state=gate.GateSelection(export.Selection(self.source,(P,Q),P,1,'c'*32,True,False,()),self.target,7)
        self.owner=Owner(self.state)
        self.raw=export._read(self.state.source)[0]
        self.witness=gate.read_current_inventory(self.state.source,7)

    def permit(self,raw=None,witness=None):
        self.owner.permit=gate.CheckPermit('1'*32,self.state,self.witness if witness is None else witness,
            sha256(self.raw if raw is None else raw).hexdigest(),True)
        return self.owner.permit

    def hold(self,p,raw=None):
        self.assertEqual(gate.check_restore(self.owner,p,self.raw if raw is None else raw),gate.HOLD)

    def test_exact_current_source_inventory_match_is_still_restore_hold_without_writes(self):
        source_before=self.source.serialize();target_before=self.target.serialize()
        result=gate.check_restore(self.owner,self.permit(),self.raw)
        self.assertEqual(result.status,gate.MATCH)
        self.assertEqual((result.active,result.tombstones,result.sha256,result.operational_authority),
                         (1,1,sha256(self.raw).hexdigest(),False))
        self.assertEqual((self.source.serialize(),self.target.serialize()),(source_before,target_before))
        self.assertEqual(self.target.execute('SELECT COUNT(*) FROM chunks').fetchone(),(0,))

    def test_omitted_tombstone_and_older_revision_and_duplicate_key_fail(self):
        obj=json.loads(self.raw)
        variants=[dict(obj,records=obj['records'][:1]),
                  dict(obj,records=[obj['records'][0],dict(obj['records'][1],status='active',value='removed literal',revision=1,timestamp=1)]),
                  dict(obj,scope='project:'+Q)]
        for o in variants:
            raw=gate._canonical(o);self.hold(self.permit(raw),raw)
        raw=self.raw.replace(b'"scope":',b'"scope":"bad","scope":',1)
        self.hold(self.permit(raw),raw)

    def test_current_source_changes_same_counts_and_stale_checkpoint_fail(self):
        p=self.permit()
        self.source.execute('PRAGMA query_only=OFF')
        put(self.source,replace(self.active,value='corrected',revision=2,timestamp=2),scope=S,enabled=True,stop=False)
        self.source.execute('PRAGMA query_only=ON')
        self.hold(p)

    def test_version_selection_stop_and_replay_fail(self):
        for state in (replace(self.state,checkpoint_version=8),
                      replace(self.state,source=replace(self.state.source,stop=True)),
                      replace(self.state,source=replace(self.state.source,generation=2)),
                      replace(self.state,source=replace(self.state.source,project=Q))):
            self.owner.state=self.state;p=self.permit();self.owner.state=state;self.hold(p)
            self.owner.state=self.state;self.hold(p)

    def test_forged_inventory_from_backup_cannot_replace_independent_source(self):
        fake=replace(self.witness,entries=self.witness.entries[:1])
        self.hold(self.permit(witness=fake))

    def test_nonempty_or_writable_target_rejected(self):
        self.target.execute('PRAGMA query_only=OFF')
        self.hold(self.permit())
        put(self.target,self.active,scope=S,enabled=True,stop=False)
        self.target.execute('PRAGMA query_only=ON')
        self.hold(self.permit())

    def test_no_original_source_no_restore(self):
        self.source.close()
        self.hold(self.permit())

    def test_independent_observation_changes_after_read(self):
        p=self.permit();actual=export._read;count=0
        def read(source):
            nonlocal count
            count+=1;r=actual(source)
            if count==3:self.owner.state=replace(self.state,checkpoint_version=8)
            return r
        with patch.object(export,'_read',side_effect=read):self.hold(p)

    def test_last_owner_callback_mutation_detected_by_final_pure_read(self):
        p=self.permit();actual=self.owner.approved_check;calls=0
        def approve():
            nonlocal calls
            calls+=1
            if calls==5:
                self.source.execute('PRAGMA query_only=OFF')
                put(self.source,replace(self.active,revision=2,timestamp=2,value='last callback change'),
                    scope=S,enabled=True,stop=False)
                self.source.execute('PRAGMA query_only=ON')
            return actual()
        with patch.object(self.owner,'approved_check',side_effect=approve):self.hold(p)
        self.assertEqual(calls,5)

    def clone_permit(self):
        p=self.permit();result=gate.check_restore(self.owner,p,self.raw)
        self.assertEqual(result.status,gate.MATCH)
        self.owner.clone=gate.ClonePermit('2'*32,p,result,True)
        return self.owner.clone

    def test_explicit_atomic_copy_exact_tombstones_and_no_replay(self):
        permit=self.clone_permit()
        before=self.source.serialize()
        result=gate.clone_current_fixture(self.owner,permit,self.raw)
        self.assertEqual((result.status,result.active,result.tombstones),('CLONED_CURRENT_FIXTURE',1,1))
        self.assertEqual(self.source.serialize(),before)
        target_selection=replace(self.state.source,connection=self.target)
        self.assertEqual(export._read(target_selection)[0],self.raw)
        self.assertEqual(gate.clone_current_fixture(self.owner,permit,self.raw),gate.HOLD)

    def test_precommit_stop_rolls_back_whole_batch(self):
        permit=self.clone_permit();real=gate._target_readback
        def stop(*a,**kw):
            real(*a,**kw);self.owner.state=replace(self.state,source=replace(self.state.source,stop=True))
        with patch.object(gate,'_target_readback',side_effect=stop):
            self.assertEqual(gate.clone_current_fixture(self.owner,permit,self.raw),gate.HOLD)
        self.assertEqual(self.target.execute('SELECT COUNT(*) FROM chunks').fetchone(),(0,))
        self.assertEqual(self.target.execute('PRAGMA query_only').fetchone(),(1,))

    def test_postcommit_control_loss_uncertain_no_replay(self):
        permit=self.clone_permit();real=gate._target_readback;calls=0
        def lose(*args,**kwargs):
            nonlocal calls
            calls+=1;real(*args,**kwargs)
            if not self.target.in_transaction:self.owner.state=replace(self.state,source=replace(self.state.source,stop=True))
        with patch.object(gate,'_target_readback',side_effect=lose):
            self.assertEqual(gate.clone_current_fixture(self.owner,permit,self.raw).status,'UNCERTAIN')
            self.assertEqual(gate.clone_current_fixture(self.owner,permit,self.raw),gate.HOLD)
        self.assertEqual(self.target.execute('SELECT COUNT(*) FROM chunks').fetchone(),(2,))

    def test_final_callback_target_query_only_drift_uncertain(self):
        permit=self.clone_permit();actual=self.owner.approved_check;post=0
        def approve():
            nonlocal post
            if (not self.target.in_transaction and
                    self.target.execute('SELECT COUNT(*) FROM chunks').fetchone()==(2,)):
                post+=1
                if post==3:self.target.execute('PRAGMA query_only=OFF')
            return actual()
        with patch.object(self.owner,'approved_check',side_effect=approve):
            self.assertEqual(gate.clone_current_fixture(self.owner,permit,self.raw).status,'UNCERTAIN')
        self.assertEqual(post,3)
        self.assertEqual(self.target.execute('PRAGMA query_only').fetchone(),(1,))
        self.assertEqual(gate.clone_current_fixture(self.owner,permit,self.raw),gate.HOLD)

    def test_source_disappears_even_if_old_connection_still_open(self):
        permit=self.clone_permit()
        name=self.source.execute('PRAGMA database_list').fetchone()[2]
        Path(name).unlink()
        self.assertEqual(gate.clone_current_fixture(self.owner,permit,self.raw),gate.HOLD)
        self.assertEqual(self.target.execute('SELECT COUNT(*) FROM chunks').fetchone(),(0,))


if __name__=='__main__':unittest.main()
