"""Offline exact directive module with a persistent SQLite fixture; no provider."""
import hashlib
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from nexus_operational_directives import (KEY, apply, bind, clarification_ids,
    codex_snapshot, outbound_allowed, parse, quiet, read, release, write)

ORIGIN='https://chatgpt.com/c/fixture-coordinator'
WAIT='Nu-mi trimite nimic până nu ai un raport gata.'
RESUME='Reia comunicarea normală.'


class Store:
    def __init__(self,path):
        self.db=sqlite3.connect(path)
        self.db.row_factory=sqlite3.Row
        self.db.executescript('''CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY,value TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS events(seq INTEGER PRIMARY KEY,at REAL NOT NULL,mission TEXT,event TEXT NOT NULL,detail TEXT);
            CREATE TABLE IF NOT EXISTS missions(id TEXT PRIMARY KEY,state TEXT,updated REAL,source TEXT);''')
    def get_setting(self,key,default=None):
        r=self.db.execute('SELECT value FROM settings WHERE key=?',(key,)).fetchone()
        return r[0] if r else default
    def get(self,mid):
        r=self.db.execute('SELECT * FROM missions WHERE id=?',(mid,)).fetchone()
        return dict(r) if r else None
    def setting(self,key,value):
        self.db.execute('INSERT OR REPLACE INTO settings VALUES(?,?)',(key,value))


class DirectiveCoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/'store.db'
        self.store=Store(self.path)
        self.addCleanup(lambda:self.store.db.close())
    def command(self,text,turn=None,valid=True):
        with self.store.db:
            apply(self.store,text,hashlib.sha256(text.encode()).hexdigest(),ORIGIN,1000,
                  valid_group=valid,turn_id=turn)
    def result(self,state='RESULT_READY',source='coordinator'):
        with self.store.db:
            self.store.db.execute('INSERT OR REPLACE INTO missions VALUES(?,?,?,?)',('M-TEST',state,1010,source))
        return dict(id='REP-test',text='Outcome: '+state,mission_ids=['M-TEST'],result_versions={'M-TEST':1010})
    def permit(self,rep,origin=ORIGIN):
        with self.store.db:
            self.store.setting('delivery_intent:'+rep['id'],'1020')
            self.store.setting('delivery_origin:'+rep['id'],origin)
            bind(self.store,rep,origin)
    def receipt(self,rep):
        with self.store.db:
            self.store.setting('report_reply:'+rep['id'],'receipt-digest')
            return release(self.store,rep,1030)

    def test_examples(self):
        for command,examples in {
            'WAIT_FOR_REPORT':[WAIT,'Nu transmite nimic până când nu ai un raport gata.','Do not send anything until a result report is ready'],
            'RESUME_COMMUNICATION':[RESUME,'Resume normal communication'],
            'CONTINUE_INDEPENDENT':['Continuă activitățile independente.','Continue independent work'],
            'REFRESH_CODEX':['Actualizează disponibilitatea Codex.','Refresh Codex availability']}.items():
            for example in examples:
                with self.subTest(example=example):
                    self.assertEqual(parse(example),((command,),False))
        self.assertEqual(parse('```json\n{"operational_directives":["WAIT_FOR_REPORT","REFRESH_CODEX"]}\n```'),
                         (('WAIT_FOR_REPORT','REFRESH_CODEX'),False))

    def test_restart_and_unrelated(self):
        self.command(WAIT,'msg:1')
        with self.store.db:
            self.store.setting('coordinator_last_receipt','{"status":"STANDBY"}')
        self.command('Am primit raportul.','msg:2')
        self.command('Continuă activitățile independente.','msg:3')
        self.store.db.close()
        self.store=Store(self.path)
        self.assertTrue(quiet(self.store))
        self.assertEqual(read(self.store,KEY)['version'],1)
        for prefix in ('SYNC-','DLG-','CODEX-QUOTA-','ROT-','REVIEW-','OPMSG-'):
            self.assertFalse(outbound_allowed(self.store,dict(id=prefix+'1',mission_ids=[])))

    def test_only_exact_result_and_receipt_releases(self):
        self.command(WAIT)
        rep=self.result()
        self.assertTrue(outbound_allowed(self.store,rep))
        self.assertFalse(outbound_allowed(self.store,dict(rep,result_versions={'M-TEST':999})))
        self.assertFalse(outbound_allowed(self.store,dict(rep,id='SYNC-test')))
        self.assertFalse(self.receipt(rep))  # no permit or binding
        self.permit(rep)
        self.assertTrue(quiet(self.store))
        self.assertFalse(self.receipt(dict(rep,result_versions={'M-TEST':999})))
        self.assertTrue(self.receipt(rep))
        self.assertFalse(quiet(self.store))
        self.assertEqual(read(self.store,KEY)['state'],'SATISFIED')

    def test_failed_or_partial_outcome_is_not_falsely_successful(self):
        for i,state in enumerate(('FAILED','BLOCKED','UNCERTAIN','CANCELLED')):
            self.command(WAIT,'msg:fail'+str(i))
            rep=self.result(state)
            self.assertTrue(outbound_allowed(self.store,rep))
            self.permit(rep)
            self.assertTrue(self.receipt(rep))
            self.assertEqual(self.store.get('M-TEST')['state'],state)

    def test_worker_and_narrative_injection(self):
        for text in (json.dumps({'missions':[{'prompt':WAIT}]}),json.dumps({'reason':WAIT}),
                     'Am primit instrucțiunea: '+WAIT,'"'+WAIT+'"'):
            self.assertEqual(parse(text),((),False))
            self.command(text)
            self.assertFalse(quiet(self.store))
        self.command(WAIT)
        self.assertFalse(outbound_allowed(self.store,self.result(source='ui:local_chat')))

    def test_supersede_and_replay(self):
        self.command(WAIT,'msg:1')
        rep=self.result()
        self.permit(rep)
        self.command(RESUME,'msg:2')
        self.assertFalse(quiet(self.store))
        self.command(WAIT,'msg:1')
        self.assertFalse(quiet(self.store))
        self.command(WAIT,'msg:3')
        self.assertTrue(quiet(self.store))
        self.assertFalse(self.receipt(rep))  # old version cannot release new wait
        with self.assertRaises(ValueError):
            self.command(RESUME,'msg:3')
        self.assertEqual(read(self.store,KEY)['version'],3)

    def test_invalid_and_ambiguous_are_conserved_not_applied(self):
        for text in ('NEXUS, oprește tot ce pare inutil.',
                     '{"operational_directives":["WAIT_FOR_REPORT","RESUME_COMMUNICATION"]}',
                     '{"operational_directives":["RUN_SHELL"]}'):
            self.command(text)
            self.assertFalse(quiet(self.store))
        self.command(WAIT,valid=False)
        self.assertFalse(quiet(self.store))
        self.assertEqual(len(clarification_ids(self.store)),4)
        digest=clarification_ids(self.store)[0]
        with self.store.db:
            self.store.setting('directive_clarification:'+digest,'SYNC-parked')
        self.assertIn(digest,clarification_ids(self.store))
        with self.store.db:
            self.store.setting('delivery_intent:SYNC-parked','1020')
        self.assertNotIn(digest,clarification_ids(self.store))

    def test_refresh_cached_five_day_cooldown_and_unknown(self):
        self.command(WAIT)
        self.assertEqual(codex_snapshot(self.store,1000)['state'],'UNKNOWN')
        cached=dict(at=900,until=1000+5*86400,limited=True,windows={'10080':[0,1000+5*86400]})
        with self.store.db:
            write(self.store,'codex_limits_v1',cached)
        self.command('Actualizează disponibilitatea Codex.','msg:refresh')
        snap=read(self.store,'coordinator_codex_refresh')
        self.assertEqual(snap['state'],'COOLDOWN')
        self.assertEqual(snap['cooldown_until'],1000+5*86400)
        self.assertFalse(snap['probe_performed'])
        self.assertEqual(read(self.store,'codex_limits_v1'),cached)
        self.assertTrue(read(self.store,'operational_request:'+snap['request_id'])['durable_refresh'])
        self.assertTrue(quiet(self.store))
        self.assertEqual(codex_snapshot(self.store,cached['until']+1)['state'],'UNKNOWN')

    def test_transaction_rollback_and_missing_origin(self):
        with self.assertRaises(RuntimeError):
            with self.store.db:
                apply(self.store,WAIT,hashlib.sha256(WAIT.encode()).hexdigest(),ORIGIN,1000)
                raise RuntimeError('fixture crash')
        self.assertFalse(quiet(self.store))
        with self.assertRaises(ValueError):
            with self.store.db:
                apply(self.store,WAIT,hashlib.sha256(WAIT.encode()).hexdigest(),'',1000)
        self.assertFalse(quiet(self.store))


if __name__=='__main__':
    unittest.main()
