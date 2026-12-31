import sqlite3
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factual_record_codec import FactualRecord
import factual_store_fixture as store

SCHEMA = 'CREATE TABLE chunks (id TEXT,space TEXT,source TEXT,scope TEXT,content TEXT,vector TEXT,ts REAL,PRIMARY KEY(id,space))'
P = 'project:' + 'a'*32
Q = 'project:' + 'b'*32
DAY = 86400


class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)/'fixture.sqlite'
        self.c = sqlite3.connect(self.path)
        self.addCleanup(lambda: self.c.close())
        self.c.execute(SCHEMA)
        self.r = FactualRecord('1'*32, 1, P, 'pin', 'mașină roșie, jante aurii', 'USER_REPORTED', 10, DAY, None, 'active')

    def put(self, r=None, **kw):
        return store.put(self.c, self.r if r is None else r, **({'scope': P, 'enabled': True, 'stop': False} | kw))

    def read(self, **kw):
        return store.read(self.c, **({'scope': P, 'enabled': True, 'stop': False, 'now': 4*DAY} | kw))

    def reopen(self):
        self.c.close()
        self.c = sqlite3.connect(self.path)

    def test_restart_three_days_distractors(self):
        self.put()
        self.put(replace(self.r, source_message_id='2'*32, value='distractor', timestamp=2*DAY))
        self.c.execute('INSERT INTO chunks VALUES (?,?,?,?,?,?,?)', ('legacy','ollama:embeddinggemma','legacy','global','wrong','[]',3*DAY))
        self.c.commit()
        self.reopen()
        self.assertIn(self.r, self.read())
        self.assertEqual(len(self.read()), 2)

    def test_correction(self):
        self.put()
        new = replace(self.r, revision=2, value='mașină albastră', timestamp=2*DAY)
        self.put(new)
        self.reopen()
        self.assertEqual(self.read(), (new,))
        with self.assertRaises(store.StoreHold): self.put()
        self.assertEqual(self.put(new), 'UNCHANGED')

    def test_delete_replay(self):
        self.put()
        tomb = replace(self.r, revision=2, value='', status='deleted', timestamp=2*DAY)
        self.put(tomb)
        self.reopen()
        self.assertEqual(self.read(), ())
        row = self.c.execute('SELECT content,vector FROM chunks').fetchone()
        self.assertNotIn(self.r.value, row[0])
        self.assertIsNone(row[1])
        for r in (self.r, replace(self.r, revision=3)):
            with self.assertRaises(store.StoreHold): self.put(r)

    def test_scope(self):
        self.put()
        self.assertEqual(self.read(scope=Q), ())
        self.assertEqual(self.read(scope='personal'), ())
        with self.assertRaises(store.StoreHold): self.put(scope=Q)
        other = replace(self.r, scope=Q, value='other')
        self.put(other, scope=Q)
        self.assertEqual(self.read(), (self.r,))
        self.assertEqual(self.read(scope=Q), (other,))

    def test_controls(self):
        for kw in ({'enabled': False}, {'stop': True}, {'stop': None}, {'enabled': 1}):
            with self.assertRaises(store.StoreHold): self.put(**kw)
            with self.assertRaises(store.StoreHold): self.read(**kw)
        self.assertEqual(self.read(), ())

    def test_limit_expiry(self):
        for i in range(7):
            self.put(replace(self.r, source_message_id=f'{i:032x}', timestamp=DAY+i))
        self.assertEqual(len(self.read()), 5)
        self.assertEqual(len(self.read(limit=1)), 1)
        with self.assertRaises(store.StoreHold): self.read(limit=6)
        self.put(replace(self.r, expiry=2*DAY))
        self.assertNotIn(self.r, self.read())

    def test_same_revision_conflict(self):
        self.put()
        with self.assertRaises(store.StoreHold): self.put(replace(self.r, value='changed'))
        self.assertEqual(self.read(), (self.r,))

    def test_reserved_scope(self):
        self.put()
        self.assertEqual(self.c.execute('SELECT space,scope FROM chunks').fetchone(), (store.SPACE, 'project:v1:factual:'+'a'*32))
        self.assertEqual(self.c.execute('SELECT count(*) FROM chunks WHERE (scope IS NULL OR substr(CAST(scope AS BLOB),1,11)<>CAST(? AS BLOB))', ('project:v1:',)).fetchone(), (0,))


if __name__ == '__main__': unittest.main()
