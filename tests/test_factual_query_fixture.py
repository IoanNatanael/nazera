import sqlite3
import tempfile
import unittest
from pathlib import Path
from dataclasses import replace
from factual_record_codec import FactualRecord, encode
from factual_store_fixture import put, read, StoreHold, SPACE, scope_key
from factual_query_fixture import query

SCOPE = 'project:' + 'a'*32
OTHER = 'project:' + 'b'*32
FACT = 'mașină roșie cu jante aurii'
NOW = 1000000 + 3*86400


def record(i, value=FACT, scope=SCOPE, timestamp=1000000):
    return FactualRecord(f'{i:032x}', 1, scope, 'pin', value,
                         'USER_REPORTED', 10, timestamp, None, 'active')


class QueryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)/'fixture.sqlite'
        self.conn = sqlite3.connect(self.path)
        self.addCleanup(lambda: self.conn.close())
        self.conn.execute('CREATE TABLE chunks (id TEXT,space TEXT,source TEXT,scope TEXT,content TEXT,vector TEXT,ts REAL,PRIMARY KEY(id,space))')
        self.conn.commit()

    def put(self, r):
        return put(self.conn, r, scope=r.scope, enabled=True, stop=False)

    def find(self, **kw):
        args = dict(scope=SCOPE, enabled=True, stop=False, now=NOW, query=FACT)
        args.update(kw)
        return query(self.conn, **args)

    def reopen(self):
        self.conn.close()
        self.conn = sqlite3.connect(self.path)

    def test_old_pin_after_reopen(self):
        original = record(0)
        self.put(original)
        for i in range(1,101):
            self.put(record(i, 'calculator', timestamp=1000000+i))
        self.reopen()
        self.assertNotIn(original, read(self.conn, scope=SCOPE, enabled=True, stop=False, now=NOW))
        before = self.path.read_bytes()
        changes = self.conn.total_changes
        result = self.find()
        self.assertEqual(result.status, 'DATA_UNTRUSTED')
        self.assertEqual(result.records, (original,))
        self.assertFalse(result.operational_authority)
        self.assertEqual(self.conn.total_changes, changes)
        self.assertFalse(self.conn.in_transaction)
        self.assertEqual(self.path.read_bytes(), before)

    def test_correction_delete_replay(self):
        r = record(0)
        self.put(r)
        corrected = replace(r, revision=2, value='mașină albastră', timestamp=r.timestamp+1)
        self.put(corrected)
        self.assertEqual(self.find(query='aurii').records, ())
        self.assertEqual(self.find(query='albastră').records, (corrected,))
        self.put(replace(corrected, revision=3, value='', status='deleted'))
        self.reopen()
        with self.assertRaises(StoreHold):
            self.put(r)
        self.assertEqual(self.find(query='albastră').records, ())

    def test_scope(self):
        self.put(record(0, scope=OTHER))
        self.put(record(0, scope='personal'))
        self.assertEqual(self.find().records, ())
        self.assertEqual(self.find(scope=OTHER).records, (record(0, scope=OTHER),))

    def test_capacity(self):
        for i in range(512):
            self.put(record(i))
        result = self.find()
        self.assertEqual(result.status, 'DATA_UNTRUSTED')
        self.assertEqual(len(result.records), 5)
        self.assertLessEqual(sum(len(encode(r)) for r in result.records), 2048)
        self.put(record(512))
        result = self.find()
        self.assertEqual(result.status, 'HOLD_CAPACITY')
        self.assertEqual(result.records, ())

    def test_malformed_and_controls(self):
        self.put(record(0))
        self.put(record(1, 'calculator'))
        self.conn.execute('UPDATE chunks SET vector=? WHERE source=? AND space=? AND scope=?', ('[]', record(1).source_message_id, SPACE, scope_key(SCOPE)))
        self.conn.commit()
        self.assertEqual(self.find().status, 'HOLD_INVALID')
        self.assertEqual(self.find().records, ())
        self.assertEqual(self.find(stop=True).status, 'HOLD_STOP')
        self.assertEqual(self.find(enabled=False).status, 'HOLD_DISABLED')
        self.assertEqual(self.find(stop=None).status, 'HOLD_STOP')


if __name__ == '__main__':
    unittest.main()
