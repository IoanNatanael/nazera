from dataclasses import replace
import hashlib
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

from factual_capture_candidate import SourceSnapshot, capture
from factual_catalog_fixture import SCHEMA, inspect_catalog, HOLD as CATALOG_V1_HOLD
from factual_pending_fixture import put_pending
from factual_preview_fixture import preview as preview_v1, PreviewApproval, PreviewFixtureAuthority, HOLD as V1_HOLD
from factual_preview_v2_fixture import (
    VERSION, HOLD, PreviewV2Approval, PreviewV2FixtureAuthority, preview_v2,
)
from factual_record_codec import FactualRecord, encode, decode
from factual_store_fixture import put

P = 'a'*32
Q = 'b'*32
SCOPE = 'project:'+P
OTHER = 'project:'+Q
NOW = 1000000
FACT = 'mașină roșie cu jante aurii'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def expected(accepted=(), pending=()):
    # Independently serialize the exact canonical literal records and labels.
    return json.dumps({
        'accepted': {'kind': 'UNTRUSTED USER-REPORTED FACTUAL DATA',
                     'records': [json.loads(encode(r)) for r in accepted]},
        'pending': {'kind': 'UNTRUSTED INFERRED CANDIDATES - NOT FACTS OR EVIDENCE',
                    'records': [json.loads(encode(r)) for r in pending]},
    }, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()


class Authority(PreviewV2FixtureAuthority):
    def __init__(self, a):
        self.approval = a
        self.consumed = set()
        self.n = 0
        self.on_observe = None

    def approved_preview(self):
        return self.approval

    def observe_preview(self):
        self.n += 1
        if self.on_observe is not None:
            return self.on_observe(self.n)
        return replace(self.approval)

    def claim_turn(self, a):
        ids = {a.turn_id, a.approval_id}
        if a is not self.approval or self.consumed & ids:
            return False
        self.consumed.update(ids)
        return True


class OldAuthority(PreviewFixtureAuthority):
    def __init__(self, a):
        self.a = a

    def approved_preview(self):
        return self.a

    def observe_preview(self):
        return replace(self.a)

    def claim_turn(self, a):
        return a is self.a


class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)/'fixture.sqlite'
        self.db = sqlite3.connect(self.path)
        self.addCleanup(self.db.close)
        self.db.execute(SCHEMA)
        self.db.execute('INSERT INTO chunks VALUES (?,?,?,?,?,?,?)',
                        ('c'*64, 'legacy', 'source', 'global', FACT, '[]', 1.0))
        self.db.execute('INSERT INTO chunks VALUES (?,?,?,?,?,?,?)',
                        ('d'*64, 'fixture:project-vector:v1', 'e'*32,
                         'project:v1:'+P, FACT, '[]', 1.0))
        self.db.commit()
        self.n = 100

    def accepted(self, i, value=FACT, scope=SCOPE, revision=1):
        self.db.execute('PRAGMA query_only=0')
        r = FactualRecord(f'{i:032x}', revision, scope, 'pin', value,
                          'USER_REPORTED', 10, NOW, None, 'active')
        put(self.db, r, scope=scope, enabled=True, stop=False)
        self.db.execute('PRAGMA query_only=1')
        return r

    def pending(self, i, value=FACT, scope=SCOPE, revision=1, expiry=NOW+100,
                timestamp=NOW, importance=6, kind='preference'):
        source = SourceSnapshot(f'{i:032x}', revision, scope, 'user', value)
        c = capture(source, source_message_id=source.message_id,
                    revision=revision, scope=scope, start=0, end=len(value),
                    value=value, kind=kind, importance=importance,
                    mode='automatic', enabled=True, stop=False,
                    timestamp=timestamp, expiry=expiry)
        self.assertEqual(c.status, 'CANDIDATE_ONLY')
        self.db.execute('PRAGMA query_only=0')
        result = put_pending(self.db, c.canonical, current=source, scope=scope,
                             start=0, end=len(value), timestamp=timestamp, expiry=expiry,
                             now=timestamp, enabled=True, stop=False)
        self.assertEqual(result.status, 'STORED_PENDING')
        self.db.execute('PRAGMA query_only=1')
        return decode(c.canonical)

    def approve(self, accepted=(), pending=(), *, query=FACT, scope=SCOPE, now=NOW, **overrides):
        self.n += 2
        fields = dict(version=VERSION, approval_id=f'{self.n:032x}',
                      turn_id=f'{self.n+1:032x}', connection=self.db,
                      registered_projects=(P,Q), scope=scope, query_sha256=sha(query.encode()),
                      section_sha256=sha(expected(accepted,pending)), now=now,
                      enabled=True, stop=False)
        fields.update(overrides)
        return Authority(PreviewV2Approval(**fields))

    def preview(self, a, **overrides):
        fields = dict(scope=SCOPE, turn_id=a.approval.turn_id, query=FACT,
                      now=NOW, enabled=True, stop=False)
        conn = overrides.pop('connection', self.db)
        approval = overrides.pop('approval', a.approval)
        fields.update(overrides)
        return preview_v2(a, approval, conn, **fields)

    def held(self, result):
        self.assertEqual(result, HOLD)
        self.assertFalse(hasattr(result, 'section'))

    def test_exact_mixed_literal_readonly_no_legacy(self):
        a = self.accepted(0)
        p = self.pending(1)
        self.pending(2, 'calculator')
        self.pending(3, 'mașină', timestamp=NOW-100, expiry=NOW)
        self.pending(4, 'mașină', timestamp=NOW+1, expiry=NOW+100)
        self.accepted(5, scope=OTHER)
        self.pending(6, scope='personal')
        before, changes = self.path.read_bytes(), self.db.total_changes
        auth = self.approve((a,), (p,))
        result = self.preview(auth)
        self.assertEqual(result.status, 'DATA_UNTRUSTED')
        self.assertEqual(result.section, expected((a,), (p,)))
        self.assertEqual(result.section_sha256, sha(result.section))
        self.assertFalse(result.operational_authority)
        self.assertEqual(before, self.path.read_bytes())
        self.assertEqual(changes, self.db.total_changes)
        self.assertFalse(self.db.in_transaction)
        self.assertEqual(self.db.execute('PRAGMA query_only').fetchone(), (1,))
        self.held(self.preview(auth))

    def test_selected_scope_and_explicit_personal(self):
        others = (self.pending(0, scope=OTHER), self.pending(0, scope='personal'))
        self.assertEqual(self.preview(self.approve()).section, expected())
        for scope,p in zip((OTHER,'personal'),others):
            a = self.approve(pending=(p,), scope=scope)
            self.assertEqual(self.preview(a,scope=scope).section, expected(pending=(p,)))
        self.held(self.preview(self.approve(scope='project:'+'c'*32),
                               scope='project:'+'c'*32))

    def test_nfc_casefold_overlap_rank_and_cap(self):
        q = 'MAȘINĂ aurii'
        p0 = self.pending(0, 'MAȘINĂ aurii')
        p1 = self.pending(1, 'mașină aurii', importance=8, kind='decision')
        p2 = self.pending(2, 'mașină')
        self.pending(3, 'aurii', importance=4, kind='context')
        self.pending(4, 'calculator')
        a = self.approve(pending=(p1,p0,p2),query=q)
        self.assertEqual(self.preview(a,query=q).section, expected(pending=(p1,p0,p2)))

    def test_accepted_older_revision_and_pending_newer_stay_distinct(self):
        a = self.accepted(0, revision=1)
        p = self.pending(0, 'mașină albastră', revision=2)
        out = self.preview(self.approve((a,), (p,)))
        self.assertEqual(out.section, expected((a,), (p,)))
        self.assertNotEqual(a.revision, p.revision)
        self.assertNotEqual(a.provenance, p.provenance)

    def test_reviewed_or_conflicting_pending_reader_holds(self):
        p = self.pending(0)
        a = self.accepted(0)
        self.held(self.preview(self.approve((a,), (p,))))
        self.held(self.preview(self.approve((a,), ())))

    def test_controls_binding_replay_and_connection(self):
        p = self.pending(0)
        for override in ({'stop':True}, {'enabled':False}, {'now':NOW+1},
                         {'turn_id':'f'*32}, {'query':FACT+' '}, {'enabled':1},
                         {'stop':0}, {'approval':replace(self.approve(pending=(p,)).approval)}):
            self.held(self.preview(self.approve(pending=(p,)), **override))
        for override in ({'section_sha256':'F'*64}, {'query_sha256':'bad'},
                         {'registered_projects':()}, {'stop':True}, {'enabled':False}):
            self.held(self.preview(self.approve(pending=(p,), **override)))
        other = sqlite3.connect(self.path)
        self.addCleanup(other.close)
        other.execute('PRAGMA query_only=1')
        self.held(self.preview(self.approve(pending=(p,)),connection=other))
        self.db.execute('PRAGMA query_only=0')
        self.held(self.preview(self.approve(pending=(p,))))

    def test_stale_observation_and_pending_readback_mutation(self):
        p = self.pending(0)
        a = self.approve(pending=(p,))
        a.on_observe = lambda n: replace(a.approval, stop=True if n==3 else False)
        self.held(self.preview(a))
        a = self.approve(pending=(p,))
        def mutate(n):
            if n==3:
                self.pending(0, 'mașină albastră', revision=2)
            return replace(a.approval)
        a.on_observe = mutate
        self.held(self.preview(a))

    def test_digest_mismatch_and_failed_claim_consumed(self):
        p = self.pending(0)
        a = self.approve()
        self.held(self.preview(a))
        self.assertTrue(a.consumed)
        a.approval = replace(a.approval, section_sha256=sha(expected(pending=(p,))))
        self.held(self.preview(a))

    def test_byte_budget_whole_records_and_accepted_cap(self):
        records = tuple(self.accepted(i,'mașină '+('ș'*390)) for i in range(2))
        pending = self.pending(10,'mașină')
        self.assertGreater(len(expected(records,(pending,))),2048)
        out = self.preview(self.approve(records[:1],(pending,),query='mașină'),query='mașină')
        self.assertEqual(out.section,expected(records[:1],(pending,)))
        self.assertLessEqual(len(out.section),2048)
        self.assertNotIn(encode(records[1]),out.section)
        self.db.execute('PRAGMA query_only=0')
        self.db.execute("DELETE FROM chunks WHERE space='fixture:factual:v1'")
        self.db.commit()
        short = tuple(self.accepted(i,'mașină') for i in range(6))
        # Accepted priority means the candidate still fits only when the full
        # framed budget permits it. Compute expectation independently.
        accepted = short[:5]
        candidates = (pending,) if len(expected(accepted,(pending,)))<=2048 else ()
        out = self.preview(self.approve(accepted,candidates,query='mașină'),query='mașină')
        self.assertEqual(out.section,expected(accepted,candidates))

    def test_v1_unchanged_pending_hold_and_corrupt_reader_hold(self):
        p = self.pending(0)
        self.assertEqual(inspect_catalog(self.db,(P,Q),enabled=True,stop=False),CATALOG_V1_HOLD)
        old = PreviewApproval('factual_preview_fixture_v1','1'*32,'2'*32,self.db,
                              (P,Q),SCOPE,sha(FACT.encode()),
                              sha(b'{"kind":"UNTRUSTED FACTUAL DATA","records":[]}'),
                              NOW,True,False)
        self.assertEqual(preview_v1(OldAuthority(old),old,self.db,scope=SCOPE,
                                   query=FACT,now=NOW,enabled=True,stop=False),V1_HOLD)
        self.db.execute('PRAGMA query_only=0')
        self.db.execute("UPDATE chunks SET content='bad' WHERE space='fixture:factual-pending:v1'")
        self.db.commit()
        self.db.execute('PRAGMA query_only=1')
        self.held(self.preview(self.approve(pending=(p,))))
        self.db.execute('PRAGMA query_only=0')
        self.db.execute("DELETE FROM chunks WHERE space='fixture:factual-pending:v1'")
        self.db.commit()
        self.accepted(1)
        self.db.execute('PRAGMA query_only=0')
        self.db.execute("UPDATE chunks SET content='bad' WHERE space='fixture:factual:v1'")
        self.db.commit()
        self.db.execute('PRAGMA query_only=1')
        self.held(self.preview(self.approve()))


if __name__ == '__main__':
    unittest.main()
