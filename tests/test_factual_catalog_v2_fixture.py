import hashlib
from pathlib import Path
import sqlite3
import tempfile
import unittest

from factual_catalog_fixture import SCHEMA, HOLD as V1_HOLD, inspect_catalog
from factual_catalog_v2_fixture import HOLD, CatalogV2Result, inspect_catalog_v2
from factual_record_codec import FactualRecord, encode
from factual_store_fixture import SPACE as ACCEPTED, identity, put, scope_key

P = 'a' * 32
Q = 'b' * 32
R = 'c' * 32
PENDING = 'fixture:factual-pending:v1'
PREFIX = 'project:v1:factual-pending:'


class Tests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        self.db.execute(SCHEMA)
        self.i = 0

    def add(self, kind, n=1, project=P, size=1, **overrides):
        for _ in range(n):
            self.i += 1
            source = f'{self.i:032x}'
            cid = f'{self.i:064x}'
            space, scope, vector = 'legacy', 'global', 'v'
            if kind == 'vector':
                space, scope = 'fixture:project-vector:v1', 'project:v1:'+project
            elif kind == 'accepted':
                space, scope, vector = ACCEPTED, 'project:v1:factual:'+project, None
                cid = identity(scope, source)
            elif kind == 'pending':
                space, scope, vector = PENDING, PREFIX+project, None
                cid = identity(scope, source)
            row = dict(id=cid, space=space, source=source, scope=scope,
                       content='x'*size, vector=vector, ts=1.0)
            row.update(overrides)
            self.db.execute('INSERT INTO chunks VALUES (?,?,?,?,?,?,?)', tuple(row.values()))

    def inspect(self, projects=(P, Q, R), **controls):
        self.db.commit()
        self.db.execute('PRAGMA query_only=1')
        return inspect_catalog_v2(self.db, projects, **({'enabled': True, 'stop': False}|controls))

    def test_actual_mixed_accepted_inferred_v1_holds(self):
        accepted = FactualRecord('1'*32, 1, 'project:'+P, 'pin', 'literal accepted',
                                 'USER_REPORTED', 10, 1, None, 'active')
        proposed = FactualRecord('1'*32, 2, 'project:'+P, 'context', 'literal proposed',
                                 'INFERRED_CANDIDATE', 5, 2, 20, 'active')
        personal = FactualRecord('2'*32, 1, 'personal', 'context', 'other personal',
                                 'INFERRED_CANDIDATE', 5, 2, 20, 'active')
        put(self.db, accepted, scope=accepted.scope, enabled=True, stop=False)
        for record, suffix in ((proposed, P), (personal, 'personal')):
            pending_scope = PREFIX + suffix
            self.db.execute('INSERT INTO chunks VALUES (?,?,?,?,?,NULL,?)',
                (identity(pending_scope, record.source_message_id), PENDING, record.source_message_id,
                 pending_scope, encode(record).decode(), record.timestamp))
        self.add('vector'); self.add('legacy')
        result = self.inspect((P,))
        self.assertEqual(result, CatalogV2Result('READY_METADATA_ONLY', 1, 1, 1, 2))
        self.assertEqual(inspect_catalog(self.db, (P,), enabled=True, stop=False), V1_HOLD)
        self.assertFalse(result.operational_authority)
        self.assertNotIn('literal', repr(result))
        self.assertNotIn('personal', repr(result))

    def test_exact_caps_and_overall_guard(self):
        self.add('vector', 128, project=P, size=4096)
        self.add('vector', 128, project=Q, size=4096)
        self.add('accepted', 512)
        self.add('pending', 128, project=P)
        self.add('pending', 128, project='personal')
        self.assertEqual(self.inspect(), CatalogV2Result('READY_METADATA_ONLY', 0, 256, 512, 256))
        self.db.execute('PRAGMA query_only=0')
        self.add('legacy')
        self.assertEqual(self.inspect(), HOLD)

    def test_independent_caps(self):
        for kind, count, project in [('legacy', 257, P), ('vector', 129, P),
            ('accepted', 513, P), ('pending', 129, P)]:
            with self.subTest(kind=kind):
                self.db.execute('PRAGMA query_only=0')
                self.db.execute('DELETE FROM chunks')
                self.add(kind, count, project)
                self.assertEqual(self.inspect(), HOLD)

    def test_pending_global_cap_across_three_scopes(self):
        self.add('pending', 128, P); self.add('pending', 128, Q)
        self.assertEqual(self.inspect(), CatalogV2Result('READY_METADATA_ONLY', pending=256))
        self.db.execute('PRAGMA query_only=0')
        self.add('pending', 1, R)
        self.assertEqual(self.inspect(), HOLD)

    def test_personal_and_unregistered_project(self):
        self.add('pending', project='personal')
        self.assertEqual(self.inspect(()), CatalogV2Result('READY_METADATA_ONLY', pending=1))
        self.db.execute('PRAGMA query_only=0')
        self.add('pending', project=Q)
        self.assertEqual(self.inspect((P,)), HOLD)
        self.assertEqual(self.inspect((P,Q)), CatalogV2Result('READY_METADATA_ONLY', pending=2))

    def test_pending_bad_shape_and_reserved_pairings(self):
        for fields in (
            {'scope': 'global'}, {'space': 'legacy'}, {'space': ACCEPTED},
            {'id': '0'*64}, {'source': 'bad'},
            {'vector': ''}, {'vector': '[]'}, {'content': ''},
            {'content': 'x'*4097}, {'content': b'blob'},
            {'ts': 0.1}, {'ts': -1}, {'ts': 2**53}, {'ts': 'invalid'},
            {'ts': float('inf')}, {'scope': PREFIX+'A'*32},
            {'scope': PREFIX+'x'*5000}, {'space': 'x'*5000}):
            with self.subTest(fields={k: type(v).__name__ for k,v in fields.items()}):
                self.db.execute('PRAGMA query_only=0')
                self.db.execute('DELETE FROM chunks')
                self.add('pending', **fields)
                self.assertEqual(self.inspect(), HOLD)

    def test_duplicate_sources_hold(self):
        source = 'd'*32
        self.add('pending', source=source, id=identity(PREFIX+P, source))
        self.add('pending', source=source, id='e'*64)
        self.assertEqual(self.inspect(), HOLD)
        self.db.execute('PRAGMA query_only=0')
        self.db.execute('DELETE FROM chunks')
        key = scope_key('project:'+P)
        self.add('accepted', source=source, id=identity(key, source))
        self.add('accepted', source=source, id='e'*64)
        self.assertEqual(self.inspect(), HOLD)

    def test_no_writes_file_backed(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td)/'catalog.sqlite'
            db = sqlite3.connect(path)
            try:
                db.execute(SCHEMA)
                key = PREFIX+'personal'
                src = 'f'*32
                db.execute('INSERT INTO chunks VALUES (?,?,?,?,?,NULL,?)',
                           (identity(key, src), PENDING, src, key, 'metadata only', 1))
                db.commit()
                before = path.read_bytes()
                changes = db.total_changes
                db.execute('PRAGMA query_only=1')
                result = inspect_catalog_v2(db, (), enabled=True, stop=False)
                self.assertEqual(result, CatalogV2Result('READY_METADATA_ONLY', pending=1))
                self.assertFalse(db.in_transaction)
                self.assertEqual(db.execute('PRAGMA query_only').fetchone(), (1,))
                self.assertEqual(db.total_changes, changes)
                self.assertEqual(hashlib.sha256(path.read_bytes()).digest(),
                                 hashlib.sha256(before).digest())
            finally:
                db.close()

    def test_control_and_connection_contract(self):
        self.add('pending')
        self.db.commit()
        self.assertEqual(inspect_catalog_v2(self.db, (P,), enabled=True, stop=False), HOLD)
        self.assertEqual(self.inspect(enabled=False), HOLD)
        self.assertEqual(self.inspect(stop=True), HOLD)
        self.assertEqual(self.inspect(enabled=1), HOLD)
        self.assertEqual(self.inspect(stop=0), HOLD)
        self.assertEqual(self.inspect((P,P)), HOLD)
        self.assertEqual(self.inspect([P]), HOLD)
        self.db.execute('BEGIN')
        self.assertEqual(inspect_catalog_v2(self.db,(P,),enabled=True,stop=False), HOLD)
        self.db.rollback()
        self.db.row_factory = sqlite3.Row
        self.assertEqual(inspect_catalog_v2(self.db,(P,),enabled=True,stop=False), HOLD)
        self.db.row_factory = None
        self.db.text_factory = bytes
        self.assertEqual(inspect_catalog_v2(self.db,(P,),enabled=True,stop=False), HOLD)

    def test_schema_temp_attached_and_bounded_sql_projection(self):
        self.db.execute('CREATE TABLE extra(x TEXT DEFAULT (\''+'x'*9000+'\'))')
        trace=[]
        self.db.set_trace_callback(trace.append)
        self.assertEqual(self.inspect(), HOLD)
        self.assertTrue(any("length(CAST(sql AS BLOB))<=8192" in s and "__oversize__" in s for s in trace))
        self.db.execute('PRAGMA query_only=0')
        self.db.execute('DROP TABLE extra')
        self.db.execute('CREATE TEMP TABLE extra(x)')
        self.assertEqual(self.inspect(), HOLD)
        self.db.execute('PRAGMA query_only=0')
        self.db.execute('DROP TABLE temp.extra')
        self.db.execute("ATTACH ':memory:' AS other")
        self.assertEqual(self.inspect(), HOLD)

    def test_metadata_only_sql_bounded_timestamp(self):
        self.add('pending')
        trace=[]
        self.db.set_trace_callback(trace.append)
        self.assertEqual(self.inspect(), CatalogV2Result('READY_METADATA_ONLY', pending=1))
        q = next(s for s in trace if 'FROM main.chunks ORDER BY' in s)
        self.assertIn('LIMIT 1025', q)
        self.assertIn('typeof(content),length(CAST(content AS BLOB))', q)
        self.assertIn('typeof(vector),length(CAST(vector AS BLOB))', q)
        self.assertIn("CASE WHEN typeof(ts)='real' THEN ts END", q)
        self.assertNotIn(',content,', q)
        self.assertNotIn(',vector,', q)


if __name__ == '__main__':
    unittest.main()
