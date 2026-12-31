import json
from dataclasses import replace
from pathlib import Path
import shutil
import sqlite3
import subprocess
import tempfile
import unittest

from factual_catalog_fixture import SCHEMA, inspect_catalog
from factual_pin_fixture import (CurrentSource, FixtureAuthority, HOLD, PinConsent,
                                 PinResult, parse_ui_request, pin_from_ui)
from factual_store_fixture import put, read

ROOT = Path(__file__).resolve().parents[1]
P, C, M = 'a'*32, 'b'*32, 'c'*32
Q, D, N = 'd'*32, 'e'*32, 'f'*32
DAY = 86400
LITERAL = 'mașină roșie 🚗 cu jante aurii'
PREFIX = '😀 Notă: '


def ui_payload(source, fragment=LITERAL):
    start = len(source.text[:source.text.index(fragment)].encode('utf-16-le')) // 2
    return {'status': 'PIN_CONFIRMATION_REQUIRED', 'operational_authority': False,
            'project': source.project, 'conversation': source.conversation,
            'message': source.message, 'revision': source.revision, 'start': start,
            'end': start+len(fragment.encode('utf-16-le'))//2, 'fragment': fragment}


class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)/'fixture.sqlite'
        self.db = sqlite3.connect(self.path)
        self.addCleanup(lambda: self.db.close())
        self.db.execute(SCHEMA)
        self.source = CurrentSource(P, C, M, 1, 'user', PREFIX+LITERAL+'; altceva.')
        self.payload = ui_payload(self.source)
        self.state = self.authorize(self.payload, self.source)

    def authorize(self, payload, source, timestamp=DAY):
        request = parse_ui_request(payload)
        consent = PinConsent(request, source, timestamp, True)
        return FixtureAuthority(self.db, source.project, source.conversation, source, consent, True, False)

    def pin(self, payload=None, observer=None):
        return pin_from_ui(self.db, self.payload if payload is None else payload,
                           (lambda: self.state) if observer is None else observer)

    def records(self, project=P):
        return read(self.db, scope='project:'+project, enabled=True, stop=False, now=4*DAY)

    def reopen(self):
        self.db.close()
        self.db = sqlite3.connect(self.path)
        self.state = replace(self.state, connection=self.db)

    def refuse(self, payload=None, observer=None):
        before = self.path.read_bytes()
        changes = self.db.total_changes
        self.assertEqual(self.pin(payload, observer), HOLD)
        self.assertEqual(self.db.total_changes, changes)
        self.assertEqual(self.path.read_bytes(), before)
        self.assertFalse(self.db.in_transaction)

    @unittest.skipUnless(shutil.which('node'), 'Node is required for actual UI entry point')
    def test_actual_ui_entry_persistence_after_restart(self):
        js = """
const {selectMemoryPin} = require('./static/memory_pin_selection.js');
const current = JSON.parse(process.argv[1]);
const fragment = process.argv[2];
const start = current.text.indexOf(fragment);
process.stdout.write(JSON.stringify(selectMemoryPin({...current,start,end:start+fragment.length},current,{enabled:true,stop:false})));
"""
        current = {'project': P, 'conversation': C, 'message': M, 'revision': 1,
                   'role': 'user', 'text': self.source.text}
        payload = json.loads(subprocess.check_output(['node', '-e', js, json.dumps(current), LITERAL], cwd=ROOT, timeout=10))
        self.assertEqual(payload, self.payload)
        self.assertEqual(payload['start'], len(PREFIX)+1)
        self.assertEqual(self.pin(payload), PinResult('STORED'))
        self.reopen()
        rows = self.records()
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual((row.value, row.source_message_id, row.scope, row.revision, row.kind,
                          row.provenance, row.importance, row.timestamp, row.operational_authority),
                         (LITERAL, M, 'project:'+P, 1, 'pin', 'USER_REPORTED', 10, DAY, False))
        self.assertNotIn(PREFIX, row.value)
        self.assertEqual(self.records(Q), ())
        self.db.execute('PRAGMA query_only=1')
        self.assertEqual(inspect_catalog(self.db, (P,Q), enabled=True, stop=False).factual, 1)

    def test_duplicate_after_restart_unchanged(self):
        self.assertEqual(self.pin(), PinResult('STORED'))
        self.reopen()
        changes = self.db.total_changes
        blob = self.path.read_bytes()
        self.assertEqual(self.pin(), PinResult('UNCHANGED'))
        self.assertEqual(self.db.total_changes, changes)
        self.assertEqual(self.path.read_bytes(), blob)
        self.assertEqual(len(self.records()), 1)

    def test_correction_and_stale_replay(self):
        self.assertEqual(self.pin(), PinResult('STORED'))
        corrected = replace(self.source, revision=2, text=PREFIX+'mașină albastră')
        new_payload = ui_payload(corrected, 'mașină albastră')
        self.state = self.authorize(new_payload, corrected, 2*DAY)
        self.assertEqual(self.pin(new_payload), PinResult('STORED'))
        self.reopen()
        self.assertEqual([(r.revision,r.value) for r in self.records()], [(2,'mașină albastră')])
        self.refuse()
        self.refuse(observer=lambda: self.authorize(self.payload,self.source))

    def test_tombstone_already_in_existing_store_prevents_resurrection(self):
        self.assertEqual(self.pin(), PinResult('STORED'))
        record = self.records()[0]
        self.assertEqual(put(self.db, replace(record, revision=2, timestamp=2*DAY, value='', status='deleted'),
                             scope='project:'+P, enabled=True, stop=False), 'STORED')
        self.reopen()
        self.refuse()
        newer = replace(self.source, revision=3)
        payload = ui_payload(newer)
        self.state = self.authorize(payload,newer,3*DAY)
        self.refuse(payload)
        self.assertEqual(self.records(), ())

    def test_cross_scope_unknown_and_nonuser(self):
        for change in ({'source': None}, {'project': Q}, {'conversation': D},
                       {'source': replace(self.source, project=Q)}, {'source': replace(self.source, conversation=D)},
                       {'source': replace(self.source, message=N)}, {'source': replace(self.source, role='assistant')}):
            with self.subTest(change=change):
                self.refuse(observer=lambda: replace(self.state, **change))
        for field in ('project','conversation','message'):
            self.refuse(self.payload | {field:N})

    def test_explicit_consent_bound_to_request_and_full_source(self):
        for consent in (None, replace(self.state.consent, confirmed=False), replace(self.state.consent, confirmed=1),
                        replace(self.state.consent, timestamp=True),
                        replace(self.state.consent, source=replace(self.source,text=self.source.text+'changed')),
                        replace(self.state.consent, request=replace(self.state.consent.request, start=0))):
            self.refuse(observer=lambda: replace(self.state, consent=consent))
        self.refuse(observer=lambda: replace(self.state, source=replace(self.source,text=self.source.text+'changed')))
        self.refuse(observer=lambda: replace(self.state, source=replace(self.source,revision=2)))

    def test_stop_disabled_and_untyped(self):
        for change in ({'stop':True}, {'stop':None}, {'stop':0}, {'enabled':False}, {'enabled':1}):
            self.refuse(observer=lambda: replace(self.state,**change))
        self.refuse(observer=lambda: None)
        self.refuse(observer=lambda: (_ for _ in ()).throw(RuntimeError('not returned')))

    def test_reobservation_blocks_control_source_consent_and_connection_changes(self):
        other = sqlite3.connect(self.path)
        self.addCleanup(other.close)
        for change in ({'stop':True}, {'enabled':False}, {'conversation':D}, {'connection':other},
                       {'source':replace(self.source, text=self.source.text+'changed')},
                       {'consent':replace(self.state.consent, timestamp=2*DAY)}):
            states = iter((self.state, replace(self.state,**change)))
            self.refuse(observer=lambda: next(states))
        self.refuse(observer=lambda: replace(self.state, connection=other))

    def test_final_observer_accidental_schema_or_control_change_refused(self):
        for sql, undo in (('CREATE TEMP TABLE chunks(x)', 'DROP TABLE temp.chunks'),
                          ('PRAGMA query_only=1', 'PRAGMA query_only=0')):
            calls = 0

            def observer():
                nonlocal calls
                calls += 1
                if calls == 2:
                    self.db.execute(sql)
                return self.state

            self.refuse(observer=observer)
            self.assertEqual(calls, 2)
            self.db.execute(undo)
        self.assertEqual(self.records(), ())

    def test_malformed_payloads_and_utf16_split_refused(self):
        for change in ({'start':0,'end':1,'fragment':'😀'}, {'start':1}, {'end':9999}, {'start':True},
                       {'fragment':'fake'}, {'revision':0}, {'revision':True}, {'operational_authority':True},
                       {'status':'STORED'}, {'extra':True}, {'fragment':' '*4}):
            payload = self.payload | change
            self.refuse(payload, observer=lambda: self.authorize(payload,self.source))
        self.refuse({k:v for k,v in self.payload.items() if k != 'message'})

    def test_secret_source_and_codec_limits(self):
        for source in (replace(self.source,text=self.source.text+' synthetic_known_secret'),
                       replace(self.source,text=self.source.text+'x'*9000)):
            payload = ui_payload(source)
            self.refuse(payload, observer=lambda: self.authorize(payload,source))
        source = replace(self.source, text='x'*1025)
        payload = ui_payload(source,source.text)
        self.refuse(payload, observer=lambda: self.authorize(payload,source))

    def test_schema_refuses_extra_table_temp_shadow_and_attach(self):
        for sql in ('CREATE TEMP TABLE chunks(x)', 'CREATE TABLE extra(x)', "ATTACH ':memory:' AS other"):
            self.db.execute(sql)
            self.refuse()
            if 'TEMP' in sql: self.db.execute('DROP TABLE temp.chunks')
            elif 'extra' in sql: self.db.execute('DROP TABLE extra')
            else: self.db.execute('DETACH other')

    def test_read_only_closed_and_busy_connection(self):
        self.db.execute('PRAGMA query_only=1')
        self.refuse()
        self.db.execute('PRAGMA query_only=0')
        self.db.execute('BEGIN')
        self.assertEqual(self.pin(), HOLD)
        self.assertTrue(self.db.in_transaction)
        self.db.rollback()
        self.db.close()
        self.assertEqual(self.pin(), HOLD)

    def test_store_same_revision_conflict_no_write(self):
        self.assertEqual(self.pin(), PinResult('STORED'))
        new = ui_payload(self.source,'jante aurii')
        self.refuse(new, observer=lambda:self.authorize(new,self.source))
        self.assertEqual(self.records()[0].value,LITERAL)


if __name__ == '__main__':
    unittest.main()
