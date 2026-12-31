import hashlib
import json
import sqlite3
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from factual_catalog_fixture import SCHEMA
from factual_preview_fixture import (
    HOLD, VERSION, PreviewApproval, PreviewFixtureAuthority, preview,
)
from factual_record_codec import FactualRecord, encode
from factual_store_fixture import put

P = 'a' * 32
Q = 'b' * 32
SCOPE = 'project:' + P
OTHER = 'project:' + Q
FACT = 'mașină roșie cu jante aurii'
NOW = 1000000 + 3 * 86400


def record(i, value=FACT, scope=SCOPE, **kw):
    r = FactualRecord(f'{i:032x}', 1, scope, 'pin', value,
                      'USER_REPORTED', 10, 1000000, None, 'active')
    return replace(r, **kw)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def expected(records):
    # Independent canonical JSON document, not production section formatter.
    return json.dumps({'kind': 'UNTRUSTED FACTUAL DATA',
                       'records': [json.loads(encode(r)) for r in records]},
                      ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()


class Authority(PreviewFixtureAuthority):
    def __init__(self, approval):
        self.approval = approval
        self.consumed = set()
        self.observations = 0
        self.on_observe = None

    def approved_preview(self):
        return self.approval

    def observe_preview(self):
        self.observations += 1
        if self.on_observe is not None:
            return self.on_observe(self.observations)
        return replace(self.approval)

    def claim_turn(self, approval):
        ids = {approval.approval_id, approval.turn_id}
        if approval is not self.approval or self.consumed & ids:
            return False
        self.consumed.update(ids)
        return True


class PreviewTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / 'fixture.sqlite'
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

    def store(self, *records):
        self.db.execute('PRAGMA query_only=0')
        for r in records:
            put(self.db, r, scope=r.scope, enabled=True, stop=False)
        self.db.execute('PRAGMA query_only=1')

    def approve(self, records, *, query=FACT, scope=SCOPE, **kwargs):
        self.n += 2
        fields = dict(version=VERSION, approval_id=f'{self.n:032x}',
                      turn_id=f'{self.n+1:032x}', connection=self.db,
                      registered_projects=(P, Q), scope=scope,
                      query_sha256=sha(query.encode()), section_sha256=sha(expected(records)),
                      now=NOW, enabled=True, stop=False)
        fields.update(kwargs)
        return Authority(PreviewApproval(**fields))

    def run_preview(self, authority, **kwargs):
        args = dict(scope=SCOPE, query=FACT, now=NOW, enabled=True, stop=False)
        conn = kwargs.pop('connection', self.db)
        approval = kwargs.pop('approval', authority.approval)
        args.update(kwargs)
        return preview(authority, approval, conn, **args)

    def assert_hold(self, result):
        self.assertEqual(result, HOLD)
        self.assertFalse(hasattr(result, 'section'))

    def test_exact_literal_mixed_scopes_and_no_writes(self):
        r = record(0)
        self.store(r, record(1, scope=OTHER), record(2, scope='personal'),
                   record(3, 'calculator'), record(4, expiry=NOW))
        before = self.path.read_bytes()
        changes = self.db.total_changes
        auth = self.approve((r,))
        result = self.run_preview(auth)
        self.assertEqual(result.status, 'DATA_UNTRUSTED')
        self.assertEqual(result.section, expected((r,)))
        self.assertEqual(result.section_sha256, sha(result.section))
        self.assertEqual(json.loads(result.section)['records'][0]['value'], FACT)
        self.assertFalse(result.operational_authority)
        self.assertEqual(before, self.path.read_bytes())
        self.assertEqual(changes, self.db.total_changes)
        self.assertFalse(self.db.in_transaction)
        self.assertEqual(self.db.execute('PRAGMA query_only').fetchone(), (1,))
        self.assert_hold(self.run_preview(auth))

    def test_revision_and_stale_approval(self):
        old = record(0)
        self.store(old)
        stale = self.approve((old,))
        new = replace(old, revision=2, value='mașină albastră', timestamp=1000001)
        self.store(new)
        self.assert_hold(self.run_preview(stale))
        result = self.run_preview(self.approve((new,)))
        self.assertEqual(result.section, expected((new,)))
        self.assertNotIn('aurii'.encode(), result.section)

    def test_deleted_no_legacy_fallback(self):
        original = record(0)
        self.store(original)
        stale = self.approve((original,))
        self.store(replace(original, revision=2, value='', status='deleted'))
        self.assert_hold(self.run_preview(stale))
        self.assertEqual(self.run_preview(self.approve(())).section, expected(()))

    def test_explicit_personal_and_isolation(self):
        r = record(0, scope='personal')
        self.store(r, record(1, scope=OTHER))
        self.assertEqual(self.run_preview(self.approve(())).section, expected(()))
        self.assertEqual(self.run_preview(self.approve((r,), scope='personal'),
                                          scope='personal').section, expected((r,)))
        self.assert_hold(self.run_preview(self.approve((r,), scope='personal')))

    def test_wrong_controls_time_query_approval(self):
        r = record(0)
        self.store(r)
        for kwargs in ({'stop': True}, {'enabled': False}, {'enabled': 1},
                       {'stop': 0}, {'now': NOW+1}, {'query': FACT+' '},
                       {'approval': replace(self.approve((r,)).approval)}):
            self.assert_hold(self.run_preview(self.approve((r,)), **kwargs))
        for kw in ({'section_sha256': 'A'*64}, {'query_sha256': 'bad'},
                   {'approval_id': 'bad'}, {'registered_projects': ()},
                   {'stop': True}, {'enabled': False}):
            self.assert_hold(self.run_preview(self.approve((r,), **kw)))

    def test_wrong_connection_and_nonqueryonly(self):
        r = record(0)
        self.store(r)
        other = sqlite3.connect(self.path)
        self.addCleanup(other.close)
        other.execute('PRAGMA query_only=1')
        self.assert_hold(self.run_preview(self.approve((r,)), connection=other))
        self.db.execute('PRAGMA query_only=0')
        self.assert_hold(self.run_preview(self.approve((r,))))
        self.db.execute('BEGIN')
        self.db.execute('PRAGMA query_only=1')
        self.assert_hold(self.run_preview(self.approve((r,))))
        self.db.rollback()

    def test_stale_observation_and_same_pointer(self):
        r = record(0)
        self.store(r)
        for mutate in (lambda a: replace(a, stop=True),
                       lambda a: replace(a, enabled=False),
                       lambda a: replace(a, now=NOW+1),
                       lambda a: a):
            auth = self.approve((r,))
            auth.on_observe = lambda _: mutate(auth.approval)
            self.assert_hold(self.run_preview(auth))

    def test_post_observation_revocation_and_mutation(self):
        r = record(0)
        self.store(r)
        auth = self.approve((r,))
        auth.on_observe = lambda n: replace(auth.approval, stop=True if n == 3 else False)
        self.assert_hold(self.run_preview(auth))
        auth = self.approve((r,))
        def mutate(n):
            if n == 3:
                self.store(replace(r, revision=2, value='mașină albastră'))
            return replace(auth.approval)
        auth.on_observe = mutate
        self.assert_hold(self.run_preview(auth))

    def test_malformed_catalog_and_query_hold(self):
        r = record(0)
        self.store(r)
        self.db.execute('PRAGMA query_only=0')
        self.db.execute('UPDATE chunks SET vector=NULL WHERE space=?', ('legacy',))
        self.db.commit()
        self.db.execute('PRAGMA query_only=1')
        self.assert_hold(self.run_preview(self.approve((r,))))
        self.db.execute('PRAGMA query_only=0')
        self.db.execute("UPDATE chunks SET vector='[]' WHERE space='legacy'")
        self.db.execute("UPDATE chunks SET content='bad' WHERE space='fixture:factual:v1'")
        self.db.commit()
        self.db.execute('PRAGMA query_only=1')
        self.assert_hold(self.run_preview(self.approve((r,))))

    def test_framing_budget_including_overhead_and_max_records(self):
        # Two records fit the underlying ranking budget exactly; their framed
        # JSON does not. Use literal multibyte values and verify no partial row.
        short = record(0, 'mașină '+('ș'*390))
        n = len(encode(short))
        target = 2048 - n
        candidate = None
        for size in range(1, 1024):
            r = record(1, 'mașină '+('x'*size))
            if len(encode(r)) == target:
                candidate = r
                break
        self.assertIsNotNone(candidate)
        self.store(short, candidate)
        self.assertGreater(len(expected((short, candidate))), 2048)
        out = self.run_preview(self.approve((short,), query='mașină'), query='mașină')
        self.assertEqual(out.section, expected((short,)))
        self.assertLessEqual(len(out.section), 2048)
        # Replacing with six short records checks the independent five-hit cap.
        self.store(*(replace(record(i), revision=2) for i in range(6)))
        records = tuple(replace(record(i), revision=2) for i in range(5))
        out = self.run_preview(self.approve(records))
        self.assertEqual(out.section, expected(records))

    def test_claim_replay_after_failure(self):
        self.store(record(0))
        auth = self.approve(())
        self.assert_hold(self.run_preview(auth))
        self.assertTrue(auth.consumed)
        auth.approval = replace(auth.approval, section_sha256=sha(expected((record(0),))))
        self.assert_hold(self.run_preview(auth))


if __name__ == '__main__':
    unittest.main()
