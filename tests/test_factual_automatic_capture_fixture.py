"""Actual protected append and disposable SQLite pending store, no live app."""
from dataclasses import replace
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from factual_catalog_fixture import SCHEMA
from factual_pending_fixture import list_pending, PendingResult, MAX_PER_SCOPE, SPACE, PREFIX
from factual_record_codec import FactualRecord, encode
from factual_store_fixture import identity
from factual_store_fixture import read as read_facts
import factual_automatic_capture_fixture as auto
import project_factual_append_receipt_fixture as appended
from http_routes import parse
import test_project_factual_append_receipt_fixture as previous

NOTE = 'Prefer o mașină roșie cu jante aurii.'
TIME = 1000


class Tests(unittest.TestCase):
    url = previous.Tests.url
    snapshot = previous.Tests.snapshot
    run_append = previous.Tests.run_append

    def setUp(self):
        previous.Tests.setUp(self)
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)/'facts.sqlite'
        self.db = sqlite3.connect(self.path)
        self.addCleanup(self.db.close)
        self.db.execute(SCHEMA)

    def prepare(self, note=NOTE):
        raw = json.dumps({'expected_revision':3, 'text':note}).encode()
        intent = appended.UserNoteIntent(self.route,raw,'EXPLICIT_LOCAL_USER_NOTE',True)
        state = replace(self.state,intent=intent)
        result = self.run_append(raw=raw,intent=intent,observer=lambda:state)
        self.assertEqual(result.status,'RECEIPT_READY')
        self.auto = auto.bind_fixture(self.binding,result,self.db)
        self.consent = auto.AutomaticIntent(self.auto,TIME,True)
        self.authority = auto.AutomaticAuthority(self.auto,self.read,self.db,self.p,self.c,
                                                 self.consent,True,False,TIME)

    def run_capture(self, intent=None, observer=None):
        return auto.automatic_capture(self.auto,self.consent if intent is None else intent,
                                      (lambda:self.authority) if observer is None else observer)

    def pending(self, now=TIME, scope=None):
        result = list_pending(self.db,scope=scope or 'project:'+self.p,now=now,enabled=True,stop=False)
        self.assertEqual(result.status,'PENDING_DATA_UNTRUSTED')
        return result.records

    def accepted(self):
        return read_facts(self.db,scope='project:'+self.p,enabled=True,stop=False,now=TIME)

    def test_exact_literal_persisted_after_reopen_no_accepted(self):
        self.prepare()
        result = self.run_capture()
        self.assertEqual(result,auto.AutomaticResult('STORED_PENDING'))
        self.assertNotIn(NOTE,repr(result))
        row, = self.pending()
        self.assertEqual((row.value,row.kind,row.importance,row.provenance,row.timestamp,row.expiry),
                         (NOTE,'preference',6,'INFERRED_CANDIDATE',TIME,TIME+auto.TTL_SECONDS))
        self.assertFalse(row.operational_authority)
        self.assertEqual(self.accepted(),())
        with sqlite3.connect(self.path) as reopened:
            reread = list_pending(reopened,scope='project:'+self.p,now=TIME+3*86400,
                                  enabled=True,stop=False)
            self.assertEqual(reread.records,(row,))
            self.assertEqual(read_facts(reopened,scope='project:'+self.p,enabled=True,
                                       stop=False,now=TIME+3*86400),())
        self.assertEqual(self.pending(scope='project:'+self.q),())
        self.assertEqual(self.pending(now=TIME+auto.TTL_SECONDS),())

    def test_regex_positive_weight_and_exact_language(self):
        for text, expected in (
                ('I prefer a red car with golden rims.',('preference',6)),
                ('Vreau o mașină roșie cu jante aurii',('preference',6)),
                ('I need complete offline operation',('requirement',9)),
                ('Trebuie să păstrăm memoria locală.',('requirement',9)),
                ('I decided to retain project history',('decision',8)),
                ('Am decis să folosim stocare locală',('decision',8))):
            with self.subTest(text=text):
                self.assertEqual(auto._literal(text),expected)

    def test_persistence_requirement(self):
        self.prepare('I require local project memory.')
        self.assertEqual(self.run_capture().status,'STORED_PENDING')
        row,=self.pending()
        self.assertEqual((row.kind,row.importance,row.value),('requirement',9,'I require local project memory.'))

    def test_persistence_decision(self):
        self.prepare('Am decis să păstrăm memoria locală.')
        self.assertEqual(self.run_capture().status,'STORED_PENDING')
        row,=self.pending()
        self.assertEqual((row.kind,row.importance,row.value),('decision',8,'Am decis să păstrăm memoria locală.'))

    def test_ambiguity_quotes_negation_and_secrets_rejected(self):
        for text in ('mașină roșie cu jante aurii','Prefer red or blue','I prefer no red car',
                     'Prefer o mașină dacă merge','I prefer "red"','I prefer red. I need blue.',
                     'I prefer red and I need blue','I prefer red\nI prefer blue','I prefer password 1234',
                     'Vreau parola mea','I prefer sk-abcdefghijk','I prefer synthetic_known_secret',
                     'I prefer aaaaaaaaaaaaaaaaaaaa1234','I prefer maybe red',
                     'I prefer red?','I prefer red\u200b','I prefer red https://example.test',
                     'I prefer', 'I prefer red; blue',' I prefer red','I prefer redddddd'+1024*'x'):
            with self.subTest(text=text[:40]):
                self.assertIsNone(auto._literal(text))

    def test_no_candidate_no_storage_consumed(self):
        self.prepare('Prefer roșu sau albastru')
        with patch.object(auto,'put_pending',wraps=auto.put_pending) as writer:
            self.assertEqual(self.run_capture().status,'NO_CANDIDATE')
            self.assertEqual(self.run_capture().status,'HOLD')
            writer.assert_not_called()
        self.assertEqual(self.pending(),())

    def test_same_intent_and_duplicate_intent_cannot_replay_pending(self):
        self.prepare()
        with patch.object(auto,'put_pending',wraps=auto.put_pending) as writer:
            self.assertEqual(self.run_capture().status,'STORED_PENDING')
            self.assertEqual(self.run_capture().status,'HOLD')
            other=replace(self.consent)
            self.authority=replace(self.authority,intent=other)
            self.assertEqual(self.run_capture(intent=other).status,'HOLD_REPLAY')
            self.assertEqual(writer.call_count,1)
        self.assertEqual(len(self.pending()),1)

    def test_expired_pending_replay_not_refreshed(self):
        self.prepare()
        self.assertEqual(self.run_capture().status,'STORED_PENDING')
        raw_before=self.db.execute('SELECT content FROM chunks').fetchone()
        later=TIME+auto.TTL_SECONDS
        other=replace(self.consent,issued_at=later)
        self.authority=replace(self.authority,intent=other,now=later)
        self.assertEqual(self.run_capture(other).status,'HOLD_TIME')
        self.assertEqual(self.db.execute('SELECT content FROM chunks').fetchone(),raw_before)
        self.assertEqual(self.pending(now=later),())

    def test_scope_capacity_cannot_evict(self):
        self.prepare()
        scope='project:'+self.p
        key=PREFIX+self.p
        rows=[]
        for i in range(MAX_PER_SCOPE):
            ident=f'{i:032x}'
            rec=FactualRecord(ident,1,scope,'requirement','I need local memory',
                              'INFERRED_CANDIDATE',9,TIME,TIME+auto.TTL_SECONDS,'active')
            rows.append((identity(key,ident),SPACE,ident,key,encode(rec).decode(),None,TIME))
        self.db.executemany('INSERT INTO chunks VALUES (?,?,?,?,?,?,?)',rows)
        self.db.commit()
        self.assertEqual(self.run_capture().status,'HOLD_CAPACITY')
        self.assertEqual(len(self.pending()),MAX_PER_SCOPE)
        self.assertEqual(self.accepted(),())

    def test_opt_out_and_control_identity_strict(self):
        self.prepare()
        with patch.object(auto,'put_pending') as writer:
            for changes in ({'opted_in':False},{'opted_in':1},{'stop':True},{'stop':0},
                            {'owner':object()},{'connection':object()},{'project':self.q},
                            {'conversation':self.d},{'now':TIME-1},{'now':TIME+auto.LEASE_SECONDS},
                            {'now':True},{'binding':replace(self.auto)}):
                intent=replace(self.consent)
                state=replace(self.authority,intent=intent,**changes)
                self.assertEqual(self.run_capture(intent,lambda:state).status,'HOLD')
            intent=replace(self.consent,opted_in=False)
            self.assertEqual(self.run_capture(intent,lambda:self.authority).status,'HOLD')
            writer.assert_not_called()
        self.assertEqual(self.pending(),())

    def test_actual_stop_before_write(self):
        self.prepare()
        self.f.latch.set()
        with patch.object(auto,'put_pending') as writer:
            self.assertEqual(self.run_capture().status,'HOLD')
            writer.assert_not_called()
        self.assertEqual(self.pending(),())

    def test_newer_note_makes_old_receipt_stale(self):
        self.prepare()
        raw=json.dumps({'expected_revision':4,'text':'another note'}).encode()
        intent=appended.UserNoteIntent(self.route,raw,'EXPLICIT_LOCAL_USER_NOTE',True)
        state=replace(self.state,intent=intent)
        self.assertEqual(self.run_append(raw=raw,intent=intent,observer=lambda:state).status,'RECEIPT_READY')
        with patch.object(auto,'put_pending') as writer:
            self.assertEqual(self.run_capture().status,'HOLD')
            writer.assert_not_called()
        self.assertEqual(self.pending(),())

    def test_failed_or_wrong_owner_receipt_cannot_bind(self):
        self.prepare()
        for result in (appended.HOLD,appended.UNCERTAIN,replace(self.auto.retained,
                       receipt=replace(self.auto.retained.receipt,owner=object()))):
            with self.assertRaises(ValueError):
                auto.bind_fixture(self.binding,result,self.db)

    def test_postcommit_stop_is_uncertain_no_replay(self):
        self.prepare()
        original=auto.put_pending
        def writer(*args,**kw):
            result=original(*args,**kw)
            self.assertEqual(result.status,'STORED_PENDING')
            self.f.latch.set()
            return result
        with patch.object(auto,'put_pending',side_effect=writer) as wrapped:
            self.assertEqual(self.run_capture().status,'UNCERTAIN')
            self.assertEqual(self.run_capture().status,'HOLD')
            self.assertEqual(wrapped.call_count,1)
        self.assertEqual(len(self.pending()),1)
        self.assertEqual(self.accepted(),())

    def test_claimed_store_no_actual_commit_uncertain(self):
        self.prepare()
        with patch.object(auto,'put_pending',return_value=PendingResult('STORED_PENDING')):
            self.assertEqual(self.run_capture().status,'UNCERTAIN')
        self.assertEqual(self.pending(),())

    def test_clock_regression_refuses_before_write(self):
        self.prepare()
        times=iter([TIME+1,TIME,TIME,TIME])
        with patch.object(auto,'put_pending') as writer:
            self.assertEqual(self.run_capture(observer=lambda:replace(self.authority,now=next(times))).status,'HOLD')
            writer.assert_not_called()


if __name__ == '__main__':
    unittest.main()
