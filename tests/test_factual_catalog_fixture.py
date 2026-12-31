import sqlite3
import hashlib
import tempfile
from pathlib import Path
import unittest
from factual_catalog_fixture import inspect_catalog, SCHEMA, HOLD

P='a'*32
Q='b'*32

class Tests(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        self.db.execute(SCHEMA)
        self.i=0

    def add(self, kind, n=1, project=P, size=1):
        for _ in range(n):
            self.i+=1
            space,source,scope,vector='legacy','source','global','v'
            if kind=='vector':
                space,source,scope='fixture:project-vector:v1',P,'project:v1:'+project
            if kind=='factual':
                space,source,scope,vector='fixture:factual:v1',P,'project:v1:factual:'+project,None
            self.db.execute('INSERT INTO chunks VALUES (?,?,?,?,?,?,?)',(f'{self.i:064x}',space,source,scope,'x'*size,vector,1.0))

    def inspect(self, projects=(P,Q), **kwargs):
        self.db.commit()
        self.db.execute('PRAGMA query_only=1')
        return inspect_catalog(self.db,projects,**({'enabled':True,'stop':False}|kwargs))

    def test_mixed(self):
        self.add('legacy'); self.add('vector'); self.add('factual',project='personal'); self.add('factual')
        r=self.inspect()
        self.assertEqual((r.status,r.legacy,r.project_vector,r.factual,r.operational_authority),('READY_METADATA_ONLY',1,1,2,False))

    def test_exact_caps(self):
        self.add('vector',128,size=4096); self.add('vector',128,project=Q,size=4096); self.add('factual',512)
        r=self.inspect()
        self.assertEqual((r.project_vector,r.factual),(256,512))
        self.db.execute('PRAGMA query_only=0'); self.add('factual')
        self.assertEqual(self.inspect(),HOLD)

    def test_factual_cap(self):
        self.add('factual',513); self.assertEqual(self.inspect(),HOLD)

    def test_aggregate_cap(self):
        self.add('legacy',129); self.add('vector',128); self.assertEqual(self.inspect(),HOLD)

    def test_project_cap(self):
        self.add('vector',129); self.assertEqual(self.inspect(),HOLD)

    def test_reserved_mismatch(self):
        self.add('factual'); self.db.execute("UPDATE chunks SET vector='x'"); self.assertEqual(self.inspect(),HOLD)

    def test_unknown_project(self):
        self.add('vector',project=Q); self.assertEqual(self.inspect((P,)),HOLD)

    def test_invalid_registration_empty(self):
        for projects in ((P,P),('bad',),[P]):
            self.assertEqual(self.inspect(projects),HOLD)

    def test_schema(self):
        self.db.execute('CREATE TABLE extra(x)'); self.assertEqual(self.inspect(),HOLD)

    def test_temp(self):
        self.db.execute('CREATE TEMP TABLE extra(x)'); self.assertEqual(self.inspect(),HOLD)

    def test_attached(self):
        self.db.execute("ATTACH ':memory:' AS other"); self.assertEqual(self.inspect(),HOLD)

    def test_stop_off(self):
        self.assertEqual(inspect_catalog(self.db,(P,),enabled=True,stop=True),HOLD)
        self.assertEqual(inspect_catalog(self.db,(P,),enabled=False,stop=False),HOLD)

    def test_no_writes(self):
        self.add('legacy'); self.db.commit(); before=self.db.serialize(); changes=self.db.total_changes
        self.assertEqual(inspect_catalog(self.db,(P,),enabled=True,stop=False),HOLD)
        self.assertEqual(self.inspect().legacy,1)
        self.assertEqual(self.db.serialize(),before); self.assertEqual(self.db.total_changes,changes)
        self.assertFalse(self.db.in_transaction)
        self.assertEqual(self.db.execute('PRAGMA query_only').fetchone(),(1,))

    def test_malformed_row(self):
        self.add('legacy'); self.db.execute("UPDATE chunks SET content=zeroblob(1)"); self.assertEqual(self.inspect(),HOLD)

    def test_oversize_schema_materialization_bounded(self):
        self.db.execute('CREATE TABLE extra(x TEXT DEFAULT (\''+'x'*9000+'\'))')
        observed=[]
        self.db.set_trace_callback(observed.append)
        self.assertEqual(self.inspect(),HOLD)
        self.assertTrue(any("length(CAST(sql AS BLOB))<=8192" in sql and "__oversize__" in sql for sql in observed))

    def test_file_backed_delete_journal_no_write(self):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/'catalog.sqlite'
            db=sqlite3.connect(path)
            try:
                db.execute(SCHEMA)
                db.execute('INSERT INTO chunks VALUES (?,?,?,?,?,?,?)',('a'*64,'fixture:factual:v1',P,'project:v1:factual:personal','x',None,1.0))
                db.commit()
            finally:
                db.close()
            before=hashlib.sha256(path.read_bytes()).hexdigest()
            db=sqlite3.connect(path)
            try:
                db.execute('PRAGMA query_only=1')
                self.assertEqual(db.execute('PRAGMA journal_mode').fetchone(),('delete',))
                result=inspect_catalog(db,(),enabled=True,stop=False)
                self.assertEqual((result.status,result.factual,result.operational_authority),('READY_METADATA_ONLY',1,False))
                self.assertFalse(db.in_transaction)
                self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),before)
            finally:
                db.close()

    def test_idle(self):
        self.add('legacy'); self.db.execute('PRAGMA query_only=1')
        self.assertEqual(inspect_catalog(self.db,(P,),enabled=True,stop=False),HOLD)

if __name__=='__main__': unittest.main()
