import sqlite3
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from factual_capture_candidate import SourceSnapshot, capture
from factual_catalog_fixture import inspect_catalog, SCHEMA, HOLD
from factual_pending_fixture import put_pending, list_pending, SPACE, PREFIX, MAX_TTL
from factual_query_fixture import query
from factual_record_codec import decode, encode
from factual_store_fixture import put, identity

P = 'project:'+'a'*32
Q = 'project:'+'b'*32
R = 'project:'+'c'*32
LITERAL = 'mașină roșie cu jante aurii'
NOW = 100


class PendingTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)/'pending.sqlite'
        self.db = sqlite3.connect(self.path)
        self.addCleanup(lambda: self.db.close())
        self.db.execute(SCHEMA)
        self.source = self.snapshot()
        self.raw = self.capture(self.source)

    def snapshot(self, i=1, scope=P, revision=1, literal=LITERAL):
        return SourceSnapshot(f'{i:032x}', revision, scope, 'user', '🚗 '+literal+' !')

    def capture(self, source, timestamp=NOW, expiry=NOW+1000, literal=LITERAL):
        result = capture(source, source_message_id=source.message_id,
                         revision=source.revision, scope=source.scope, start=2,
                         end=2+len(literal), value=literal, kind='preference',
                         importance=6, mode='automatic', enabled=True, stop=False,
                         timestamp=timestamp, expiry=expiry)
        self.assertEqual(result.status, 'CANDIDATE_ONLY')
        return result.canonical

    def put(self, raw=None, source=None, **kw):
        raw = self.raw if raw is None else raw
        source = self.source if source is None else source
        args = dict(current=source, scope=source.scope, start=2, end=2+len(LITERAL),
                    timestamp=NOW, expiry=NOW+1000, now=NOW, enabled=True, stop=False)
        args.update(kw)
        return put_pending(self.db, raw, **args)

    def list(self, **kw):
        args = dict(scope=P, now=NOW, enabled=True, stop=False)
        args.update(kw)
        return list_pending(self.db, **args)

    def held(self, result, status):
        self.assertEqual(result.status, status)
        self.assertEqual(result.records, ())
        self.assertIs(result.operational_authority, False)

    def reopen(self):
        self.db.close()
        self.db = sqlite3.connect(self.path)

    def accepted(self, raw=None, **changes):
        rec = replace(decode(self.raw if raw is None else raw),
                      provenance='USER_REPORTED', **changes)
        put(self.db, rec, scope=rec.scope, enabled=True, stop=False)
        return rec

    def test_persistence_restart_and_literal_only(self):
        self.held(self.put(), 'STORED_PENDING')
        self.reopen()
        result = self.list()
        self.assertEqual(result.status, 'PENDING_DATA_UNTRUSTED')
        self.assertEqual(result.records, (decode(self.raw),))
        self.assertFalse(result.operational_authority)
        self.assertFalse(result.records[0].operational_authority)
        ident, space, source, scope, content, vector, timestamp = self.db.execute(
            'SELECT * FROM chunks').fetchone()
        self.assertEqual((ident,space,source,scope,content,vector,timestamp),
                         (identity(PREFIX+'a'*32,self.source.message_id), SPACE,
                          self.source.message_id,PREFIX+'a'*32,self.raw.decode(),
                          None,float(NOW)))
        self.assertNotIn(self.source.text, content)

    def test_selected_scope_and_personal_isolation(self):
        for scope in (P,Q,'personal'):
            source = self.snapshot(scope=scope)
            self.held(self.put(self.capture(source),source), 'STORED_PENDING')
        for scope in (P,Q,'personal'):
            self.assertEqual(tuple(r.scope for r in self.list(scope=scope).records), (scope,))
        self.assertEqual(self.list(scope=R).records, ())

    def test_accepted_query_unchanged_pending_not_retrieved(self):
        self.held(self.put(), 'STORED_PENDING')
        self.assertEqual(query(self.db, scope=P, enabled=True, stop=False,
                               now=NOW, query='mașină').records, ())
        source = self.snapshot(i=2)
        accepted = self.accepted(self.capture(source))
        result = query(self.db, scope=P, enabled=True, stop=False,
                       now=NOW, query='mașină')
        self.assertEqual(result.status, 'DATA_UNTRUSTED')
        self.assertEqual(result.records, (accepted,))
        self.assertEqual(self.list().records, (decode(self.raw),))

    def test_v1_catalog_explicit_hold_pending_namespace(self):
        self.db.execute('PRAGMA query_only=1')
        self.assertEqual(inspect_catalog(self.db,('a'*32,),enabled=True,stop=False).status,
                         'READY_METADATA_ONLY')
        self.db.execute('PRAGMA query_only=0')
        self.held(self.put(), 'STORED_PENDING')
        self.db.execute('PRAGMA query_only=1')
        self.assertEqual(inspect_catalog(self.db,('a'*32,),enabled=True,stop=False), HOLD)
        self.assertEqual(self.list().records, (decode(self.raw),))
        self.assertEqual(self.db.execute('PRAGMA query_only').fetchone(), (1,))

    def test_stop_off_controls_do_not_write_or_read(self):
        for kwargs,status in ((dict(stop=True),'HOLD_STOP'),(dict(stop=0),'HOLD_STOP'),
                             (dict(enabled=False),'HOLD_DISABLED'),(dict(enabled=1),'HOLD_DISABLED')):
            self.held(self.put(**kwargs),status)
            self.held(self.list(**kwargs),status)
        self.assertEqual(self.list().records, ())

    def test_exact_snapshot_role_id_revision_scope_span(self):
        for current,status in ((replace(self.source,role='assistant'),'HOLD_SOURCE'),
                               (replace(self.source,revision=2),'HOLD_SOURCE'),
                               (replace(self.source,message_id='f'*32),'HOLD_SOURCE'),
                               (replace(self.source,scope=Q),'HOLD_SCOPE')):
            self.held(self.put(current=current), status)
        self.held(self.put(scope=Q), 'HOLD_SCOPE')
        self.held(self.put(start=3), 'HOLD_SPAN')
        self.held(self.put(start=True), 'HOLD_SPAN')
        self.held(self.put(current=replace(self.source,text='🚗 different !')), 'HOLD_SPAN')
        self.held(self.put(encode(replace(decode(self.raw),value='different'))),'HOLD_SPAN')
        self.assertEqual(self.list().records, ())

    def test_secret_source_rejected_even_outside_span(self):
        self.held(self.put(current=replace(self.source,text=self.source.text+' synthetic_known_secret')),
                  'HOLD_SECRET')

    def test_noninferred_pin_and_inactive_rejected(self):
        rec=decode(self.raw)
        for r in (replace(rec,provenance='USER_REPORTED'), replace(rec,status='conflicted'),
                  replace(rec,status='deleted',value=''), replace(rec,kind='pin',importance=10)):
            self.held(self.put(encode(r)), 'HOLD_CANDIDATE')
        self.held(self.put(self.raw+b' '), 'HOLD_INVALID')

    def test_expiry_bound_to_trusted_times(self):
        for kwargs in (dict(now=NOW-1),dict(now=NOW+1000),dict(timestamp=True),
                       dict(expiry=NOW+1001),dict(expiry=NOW+MAX_TTL+1)):
            self.held(self.put(**kwargs), 'HOLD_TIME')
        self.held(self.put(self.capture(self.source,expiry=None)), 'HOLD_TIME')
        beyond=self.capture(self.source,expiry=NOW+MAX_TTL+1)
        self.held(self.put(beyond,expiry=NOW+MAX_TTL+1), 'HOLD_TIME')
        maxed=self.capture(self.source,expiry=NOW+MAX_TTL)
        self.held(self.put(maxed,expiry=NOW+MAX_TTL),'STORED_PENDING')

    def test_expired_hidden_and_not_refreshed(self):
        self.held(self.put(), 'STORED_PENDING')
        self.assertEqual(self.list(now=NOW+1000).records, ())
        self.assertEqual(self.db.execute('SELECT count(*) FROM chunks').fetchone(), (1,))
        later=self.capture(self.source,timestamp=NOW+1000,expiry=NOW+2000)
        self.held(self.put(later,timestamp=NOW+1000,expiry=NOW+2000,now=NOW+1000), 'HOLD_TIME')

    def test_idempotent_and_same_revision_conflict(self):
        self.held(self.put(), 'STORED_PENDING')
        changes=self.db.total_changes
        self.held(self.put(now=NOW+10), 'UNCHANGED_PENDING')
        self.assertEqual(self.db.total_changes,changes)
        later=self.capture(self.source,timestamp=NOW+1)
        self.held(self.put(later,timestamp=NOW+1,now=NOW+1), 'HOLD_REVISION_CONFLICT')
        self.assertEqual(self.list().records,(decode(self.raw),))

    def test_correction_revision_and_stale_replay(self):
        self.held(self.put(), 'STORED_PENDING')
        text='mașină albastră'
        current=self.snapshot(revision=2,literal=text)
        new=self.capture(current,timestamp=NOW+1,literal=text)
        self.held(self.put(new,current,timestamp=NOW+1,now=NOW+1,end=2+len(text)),
                  'STORED_PENDING')
        self.reopen()
        self.assertEqual(self.list(now=NOW+1).records,(decode(new),))
        self.held(self.put(now=NOW+1), 'HOLD_REVISION_CONFLICT')

    def test_accepted_tombstone_blocks_put_and_list(self):
        self.held(self.put(), 'STORED_PENDING')
        self.accepted(status='deleted',value='',revision=2)
        self.held(self.list(), 'HOLD_ACCEPTED_CONFLICT')
        source=self.snapshot(revision=3)
        self.held(self.put(self.capture(source),source), 'HOLD_ACCEPTED_CONFLICT')

    def test_accepted_same_revision_no_duplicate_candidate(self):
        self.accepted()
        self.held(self.put(), 'HOLD_ACCEPTED_CONFLICT')
        self.assertEqual(self.list().records, ())

    def test_corrupt_accepted_identity_blocks_candidate(self):
        accepted=self.accepted()
        self.db.execute('UPDATE chunks SET id=? WHERE source=?',('f'*64,accepted.source_message_id))
        self.db.commit()
        self.held(self.put(),'HOLD_INVALID')

    def test_accepted_old_revision_allows_new_proposal(self):
        self.accepted()
        source=self.snapshot(revision=2)
        raw=self.capture(source)
        self.held(self.put(raw,source),'STORED_PENDING')
        self.assertEqual(self.list().records,(decode(raw),))

    def test_reads_no_writes_and_bounded_limit(self):
        for i in range(3):
            s=self.snapshot(i=i+1)
            self.held(self.put(self.capture(s),s),'STORED_PENDING')
        before=self.path.read_bytes()
        changes=self.db.total_changes
        self.assertEqual(len(self.list(limit=1).records),1)
        self.held(self.list(limit=129),'HOLD_INVALID')
        self.assertFalse(self.db.in_transaction)
        self.assertEqual(self.db.total_changes,changes)
        self.assertEqual(self.path.read_bytes(),before)

    def test_scope_and_global_capacity_include_expired_rows(self):
        for scope in (P,Q):
            for i in range(128):
                s=self.snapshot(i=i+1,scope=scope)
                self.held(self.put(self.capture(s),s),'STORED_PENDING')
            s=self.snapshot(i=129,scope=scope)
            self.held(self.put(self.capture(s),s),'HOLD_CAPACITY')
            self.assertEqual(len(self.list(scope=scope).records),128)
        s=self.snapshot(scope=R)
        self.held(self.put(self.capture(s),s),'HOLD_CAPACITY')
        self.assertEqual(self.db.execute('SELECT count(*) FROM chunks').fetchone(),(256,))
        self.assertEqual(self.list(now=NOW+1000).records, ())

    def test_corruption_fails_closed(self):
        self.held(self.put(), 'STORED_PENDING')
        self.db.execute("UPDATE chunks SET vector='[]'")
        self.db.commit()
        self.held(self.list(),'HOLD_INVALID')
        self.held(self.put(),'HOLD_INVALID')

    def test_reserved_scope_space_mismatch_fails_closed(self):
        self.held(self.put(), 'STORED_PENDING')
        self.db.execute("UPDATE chunks SET space='legacy' WHERE space=?",(SPACE,))
        self.db.commit()
        self.held(self.list(),'HOLD_INVALID')

    def test_schema_temp_attachment_and_existing_transaction(self):
        self.db.execute('CREATE TEMP TABLE chunks(x)')
        self.held(self.put(),'HOLD_INVALID')
        self.held(self.list(),'HOLD_INVALID')
        self.db.execute('DROP TABLE temp.chunks')
        self.db.execute("ATTACH ':memory:' AS other")
        self.held(self.put(),'HOLD_INVALID')
        self.db.execute('DETACH other')
        self.db.execute('BEGIN')
        self.held(self.put(),'HOLD_INVALID')
        self.assertTrue(self.db.in_transaction)
        self.db.rollback()
        self.db.execute('CREATE TABLE other(x)')
        self.held(self.list(),'HOLD_INVALID')

    def test_readonly_connection_cannot_put_but_can_list(self):
        self.held(self.put(),'STORED_PENDING')
        self.db.close()
        self.db=sqlite3.connect(self.path.as_uri()+'?mode=ro',uri=True)
        self.assertEqual(len(self.list().records),1)
        source=self.snapshot(i=2)
        self.held(self.put(self.capture(source),source),'HOLD_INVALID')
        self.assertFalse(self.db.in_transaction)
