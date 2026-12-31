from dataclasses import replace
from pathlib import Path
import sys
import unittest

# Resolve exact checkout modules without replacing already-imported identities.
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
import factual_record_codec
import factual_retrieval
for module in (factual_record_codec, factual_retrieval):
    if Path(module.__file__).resolve() != ROOT / (module.__name__ + '.py'):
        raise ImportError('Unexpected fixture module origin')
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

    def test_unreconciled_active_revisions(self):
        a=self.record(1); b=replace(a, revision=2, value='Vreau mașină albastră cu jante aurii')
        for pair in ((a,b),(b,a)):
            with self.subTest(pair=pair):
                result=self.run_query(map(Candidate,pair))
                self.assertEqual((result.status,result.records),('HOLD_INVALID',()))

    def test_unreconciled_tombstone(self):
        a=self.record(1); b=replace(a,revision=2,status='deleted',value='')
        for pair in ((a,b),(b,a)):
            with self.subTest(pair=pair):
                result=self.run_query(map(Candidate,pair))
                self.assertEqual((result.status,result.records),('HOLD_INVALID',()))

    def test_same_source_in_other_scope_not_collision(self):
        a=self.record(1); b=replace(a,scope='project:'+'a'*32,revision=2)
        self.assertEqual(self.run_query(map(Candidate,(a,b))).records,(a,))
        self.assertEqual(self.run_query(map(Candidate,(a,b)),scope=b.scope).records,(b,))

    def test_importance_freshness(self):
        a=self.record(1); b=self.record(2,kind='pin',importance=10); c=self.record(3,timestamp=259300)
        self.assertEqual(self.run_query(map(Candidate,(a,b,c))).records,(c,b,a))
