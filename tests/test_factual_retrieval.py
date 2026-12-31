from dataclasses import replace
import importlib.util
from pathlib import Path
import sys
import unittest

# Isolated -I discovery: load only the two exact local modules.
ROOT = Path(__file__).resolve().parents[1]
for name in ('factual_record_codec', 'factual_retrieval'):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
from factual_record_codec import FactualRecord, encode
from factual_retrieval import Candidate, retrieve

class Tests(unittest.TestCase):
    def record(self, i=1, **kw):
        r = FactualRecord(f'{i:032x}', 1, 'personal', 'preference',
                          'Vreau mașină roșie cu jante aurii', 'USER_REPORTED', 6, 100, None, 'active')
        return replace(r, **kw)

    def run_query(self, rows, **kw):
        args = dict(scope='personal', now=259300, enabled=True, stop=False, query='mașină roșie jante aurii')
        args.update(kw)
        result = retrieve(tuple(rows), **args)
        self.assertFalse(result.operational_authority)
        return result

    def test_literal_distractors(self):
        r = self.record()
        rows = [Candidate(self.record(i, value='calculator rapid', kind='pin', importance=10)) for i in range(2, 102)]
        self.assertEqual(self.run_query(rows+[Candidate(r)]).records, (r,))

    def test_vectors(self):
        a,b = self.record(1),self.record(2)
        rows = [Candidate(a,(0,1)), Candidate(b,(1,0)), Candidate(self.record(3,value='calculator'),(1,0))]
        self.assertEqual(self.run_query(rows,query_vector=(1,0)).records,(b,a))
        self.assertEqual(self.run_query(rows,query_vector=(1,)).status,'HOLD_INVALID')

    def test_ties(self):
        a,b = self.record(1),self.record(2)
        self.assertEqual(self.run_query([Candidate(b),Candidate(a)]).records,(a,b))

    def test_validity(self):
        rows = [self.record(1,expiry=200),self.record(2,status='conflicted'),self.record(3,status='deleted',value=''),self.record(4,status='superseded'),self.record(5,provenance='INFERRED_CANDIDATE'),self.record(6,timestamp=999999)]
        self.assertEqual(self.run_query(map(Candidate,rows)).records,())

    def test_scope(self):
        p = 'project:'+'a'*32
        a,b,c = self.record(1),self.record(2,scope=p),self.record(3,scope='project:'+'b'*32)
        rows = list(map(Candidate,(a,b,c)))
        self.assertEqual(self.run_query(rows,scope=p).records,(b,))
        self.assertEqual(self.run_query(rows).records,(a,))

    def test_controls(self):
        self.assertEqual(self.run_query([],enabled=False).status,'HOLD_DISABLED')
        self.assertEqual(self.run_query([],stop=True).status,'HOLD_STOP')
        self.assertEqual(self.run_query([],enabled=1).status,'HOLD_DISABLED')

    def test_caps(self):
        rows = [self.record(i,value='jante '+ 'ă'*480) for i in range(1,8)]
        hits = self.run_query(map(Candidate,rows)).records
        self.assertTrue(hits)
        self.assertLessEqual(sum(len(encode(r)) for r in hits),2048)
        self.assertTrue(all(r in rows for r in hits))
        rows = [self.record(i,value='jante') for i in range(1,9)]
        self.assertEqual(len(self.run_query(map(Candidate,rows)).records),5)

    def test_invalid(self):
        self.assertEqual(self.run_query([Candidate(self.record(value='password: dummy'))]).status,'HOLD_INVALID')
        self.assertEqual(self.run_query([],now=True).status,'HOLD_INVALID')
        self.assertEqual(self.run_query([],scope='global').status,'HOLD_INVALID')
        self.assertEqual(self.run_query([Candidate(self.record())]*2).status,'HOLD_INVALID')

    def test_importance_freshness(self):
        a=self.record(1); b=self.record(2,kind='pin',importance=10); c=self.record(3,timestamp=259300)
        self.assertEqual(self.run_query(map(Candidate,(a,b,c))).records,(c,b,a))
