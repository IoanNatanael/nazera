"""Actual query-only SQLite fixture, synthetic bounded vectors, no inference."""
from dataclasses import replace
from hashlib import sha256
import math
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from factual_catalog_fixture import SCHEMA
from factual_capture_candidate import SourceSnapshot, capture
from factual_pending_fixture import put_pending
from factual_query_fixture import query as lexical_query
from factual_record_codec import FactualRecord, encode
from factual_store_fixture import put
import factual_semantic_query_fixture as semantic

P, Q = 'a'*32, 'b'*32
SCOPE, OTHER = 'project:'+P, 'project:'+Q
NOW = 1000000
FACT = 'mașină roșie cu jante aurii'
QUERY = 'automobil elegant'
SPACE = semantic.VectorSpace('fixture:synthetic:v1','fixture-embedding-model','d'*64,3)


def digest(raw):
    return sha256(raw).hexdigest()


class Authority(semantic.SemanticFixtureAuthority):
    def __init__(self, approval):
        self.approval = approval
        self.consumed = set()
        self.observations = 0
        self.hook = None

    def approved_search(self):
        return self.approval

    def observe_search(self):
        self.observations += 1
        return self.hook(self.observations) if self.hook else replace(self.approval)

    def claim_turn(self, approval):
        ids={approval.approval_id,approval.turn_id}
        if approval is not self.approval or self.consumed & ids:
            return False
        self.consumed.update(ids)
        return True


class Tests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/'fixture.sqlite'
        self.db=sqlite3.connect(self.path)
        self.addCleanup(self.db.close)
        self.db.execute(SCHEMA)
        self.number=100

    def accepted(self, i, value=FACT, scope=SCOPE, revision=1, **fields):
        defaults=dict(kind='pin',importance=10,timestamp=NOW,expiry=None,status='active')
        defaults.update(fields)
        self.db.execute('PRAGMA query_only=0')
        r=FactualRecord(f'{i:032x}',revision,scope,defaults['kind'],value,
                        'USER_REPORTED',defaults['importance'],defaults['timestamp'],
                        defaults['expiry'],defaults['status'])
        put(self.db,r,scope=scope,enabled=True,stop=False)
        self.db.execute('PRAGMA query_only=1')
        return r

    def pending(self,i,value=FACT,scope=SCOPE):
        source=SourceSnapshot(f'{i:032x}',1,scope,'user',value)
        candidate=capture(source,source_message_id=source.message_id,revision=1,scope=scope,
                          start=0,end=len(value),value=value,kind='context',importance=5,
                          mode='automatic',enabled=True,stop=False,timestamp=NOW,expiry=NOW+20)
        self.assertEqual(candidate.status,'CANDIDATE_ONLY')
        self.db.execute('PRAGMA query_only=0')
        result=put_pending(self.db,candidate.canonical,current=source,scope=scope,
                           start=0,end=len(value),timestamp=NOW,expiry=NOW+20,
                           now=NOW,enabled=True,stop=False)
        self.assertEqual(result.status,'STORED_PENDING')
        self.db.execute('PRAGMA query_only=1')

    def embedding(self,r,vector=(1,0,0),**changes):
        base=dict(scope=r.scope,source_message_id=r.source_message_id,revision=r.revision,
                  record_sha256=digest(encode(r)),space=SPACE,vector=vector)
        base.update(changes)
        return semantic.NoteEmbedding(**base)

    def approve(self, embeddings=(), scope=SCOPE, query=QUERY, vector=(1,0,0), **fields):
        self.db.execute('PRAGMA query_only=1')
        self.number+=2
        qhash=digest(query.encode())
        args=dict(version=semantic.VERSION,approval_id=f'{self.number:032x}',
                  turn_id=f'{self.number+1:032x}',connection=self.db,
                  registered_projects=(P,Q),scope=scope,query_sha256=qhash,
                  now=NOW,enabled=True,stop=False,
                  query_embedding=semantic.QueryEmbedding(scope,qhash,SPACE,vector),
                  note_embeddings=tuple(embeddings))
        args.update(fields)
        return Authority(semantic.SemanticApproval(**args))

    def search(self, auth, **fields):
        args=dict(scope=SCOPE,turn_id=auth.approval.turn_id,query=QUERY,
                  now=NOW,enabled=True,stop=False)
        conn=fields.pop('connection',self.db)
        approval=fields.pop('approval',auth.approval)
        args.update(fields)
        return semantic.semantic_query(auth,approval,conn,**args)

    def hold(self,result):
        self.assertEqual(result,semantic.HOLD)
        self.assertFalse(result.operational_authority)
        self.assertEqual(result.hits,())

    def test_nonlexical_analogy_real_store_and_old_reader_unchanged(self):
        car=self.accepted(1)
        unrelated=self.accepted(2,'frigider verde')
        self.accepted(3,scope=OTHER)
        self.pending(4)
        self.accepted(5,scope='personal')
        self.db.execute('PRAGMA query_only=0')
        self.db.execute('INSERT INTO chunks VALUES (?,?,?,?,?,?,?)',
                        ('c'*64,'legacy','source','global',FACT,'[]',1.0))
        self.db.execute('INSERT INTO chunks VALUES (?,?,?,?,?,?,?)',
                        ('d'*64,'fixture:project-vector:v1','e'*32,'project:v1:'+P,FACT,'[]',1.0))
        self.db.commit()
        self.db.execute('PRAGMA query_only=1')
        before=self.path.read_bytes()
        total=self.db.total_changes
        lexical=lexical_query(self.db,scope=SCOPE,enabled=True,stop=False,now=NOW,query=QUERY)
        self.assertEqual(lexical.records,())
        statements=[]
        self.db.set_trace_callback(statements.append)
        a=self.approve((self.embedding(car,(0.99,0.01,0)),self.embedding(unrelated,(0,1,0))))
        result=self.search(a)
        self.db.set_trace_callback(None)
        self.assertEqual(result.status,'DATA_UNTRUSTED')
        hit,=result.hits
        self.assertEqual(hit.record,car)
        self.assertGreater(hit.cosine,0.99)
        self.assertFalse(result.operational_authority)
        self.assertEqual(self.path.read_bytes(),before)
        self.assertEqual(self.db.total_changes,total)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM chunks WHERE space='fixture:factual:v1' AND vector IS NOT NULL").fetchone(),(0,))
        literal_reads=[s for s in statements if s.startswith('SELECT id,source,content,vector,ts')]
        self.assertEqual(len(literal_reads),3)
        self.assertTrue(all("space='fixture:factual:v1'" in s and SCOPE[8:] in s for s in literal_reads))
        self.assertFalse(self.db.in_transaction)
        self.hold(self.search(a))

    def test_fixed_threshold_no_lexical_fallback(self):
        strong=self.accepted(1)
        weak=self.accepted(2,QUERY)
        missing=self.accepted(3,QUERY)
        result=self.search(self.approve((self.embedding(strong,(0.851,math.sqrt(1-.851**2),0)),
                                         self.embedding(weak,(0.849,math.sqrt(1-.849**2),0)))))
        self.assertEqual(tuple(h.record for h in result.hits),(strong,))
        self.assertEqual(self.search(self.approve()).hits,())

    def test_strict_scope_personal_and_cross_scope_vectors(self):
        foreign=self.accepted(1,scope=OTHER)
        personal=self.accepted(1,scope='personal')
        selected=self.accepted(1)
        self.hold(self.search(self.approve((self.embedding(foreign),))))
        self.hold(self.search(self.approve((self.embedding(personal),))))
        self.hold(self.search(self.approve((self.embedding(foreign,scope=SCOPE),))))
        for r in (selected,foreign,personal):
            result=self.search(self.approve((self.embedding(r),),scope=r.scope),scope=r.scope)
            self.assertEqual(tuple(h.record for h in result.hits),(r,))

    def test_current_record_revision_and_digest_required(self):
        old=self.accepted(1)
        new=self.accepted(1,'mașină albastră',revision=2)
        self.hold(self.search(self.approve((self.embedding(old),))))
        self.hold(self.search(self.approve((self.embedding(new,record_sha256=digest(encode(old))),))))
        self.assertEqual(self.search(self.approve((self.embedding(new),))).hits[0].record,new)

    def test_expired_future_tombstone_pending_no_release(self):
        expired=self.accepted(1, timestamp=NOW-1,expiry=NOW)
        future=self.accepted(2,timestamp=NOW+1)
        live=self.accepted(3)
        deleted=self.accepted(4,'',status='deleted')
        self.pending(5)
        for r in (expired,future,deleted):
            self.hold(self.search(self.approve((self.embedding(live),self.embedding(r)))))
        fake=replace(live,source_message_id=f'{5:032x}')
        self.hold(self.search(self.approve((self.embedding(fake),))))
        self.assertEqual(self.search(self.approve((self.embedding(live),))).hits[0].record,live)

    def test_vector_space_model_digest_dimension_exact(self):
        fact=self.accepted(1)
        for field,value in (('space_id','other'),('model_id','other'),
                            ('model_sha256','a'*64),('dimension',2)):
            other=replace(SPACE,**{field:value})
            self.hold(self.search(self.approve((self.embedding(fact,space=other),))))
        for vector in ((True,0,0),(0,0,0),(float('nan'),0,0),(float('inf'),0,0),
                       (1e101,0,0),(1,2),[1,0,0]):
            self.hold(self.search(self.approve((self.embedding(fact,vector),))))
            self.hold(self.search(self.approve((self.embedding(fact),),vector=vector)))

    def test_embedding_identity_duplicate_and_query_digest_mismatch(self):
        fact=self.accepted(1)
        e=self.embedding(fact)
        self.hold(self.search(self.approve((e,e))))
        a=self.approve((e,))
        self.hold(self.search(a,query=QUERY.upper()))
        q=replace(a.approval.query_embedding,query_sha256='0'*64)
        self.hold(self.search(self.approve((e,),query_embedding=q)))
        q=replace(a.approval.query_embedding,scope=OTHER)
        self.hold(self.search(self.approve((e,),query_embedding=q)))

    def test_authority_binding_scope_control_type_and_one_use(self):
        fact=self.accepted(1)
        e=self.embedding(fact)
        for change in ({'stop':True},{'enabled':False},{'now':NOW+1},{'turn_id':'f'*32},
                       {'scope':OTHER},{'approval':object()},{'connection':object()}):
            self.hold(self.search(self.approve((e,)),**change))
        for change in ({'stop':True},{'enabled':1},{'registered_projects':(Q,)},
                       {'version':'other'},{'now':True},{'approval_id':'bad'}):
            self.hold(self.search(self.approve((e,),**change)))
        a=self.approve((e,))
        a.hook=lambda n:replace(a.approval,stop=n>=2)
        self.hold(self.search(a))
        self.assertTrue(a.consumed)
        a.hook=None
        self.hold(self.search(a))

    def test_reobservation_catches_db_change(self):
        fact=self.accepted(1)
        a=self.approve((self.embedding(fact),))
        def hook(n):
            if n==3:
                self.db.execute('PRAGMA query_only=0')
                changed=replace(fact,value='new literal',revision=2)
                put(self.db,changed,scope=SCOPE,enabled=True,stop=False)
                self.db.execute('PRAGMA query_only=1')
            return replace(a.approval)
        a.hook=hook
        self.hold(self.search(a))
        self.assertTrue(a.consumed)

    def test_final_observer_cannot_leave_stale_store_or_control(self):
        fact=self.accepted(1)
        for action in ('record','query_only'):
            a=self.approve((self.embedding(fact),))
            def hook(n):
                if n==4:
                    self.db.execute('PRAGMA query_only=0')
                    if action=='record':
                        # Change selected literal at the final authority callback.
                        self.db.execute('UPDATE chunks SET content=? WHERE source=?',
                                        (encode(replace(fact,value='new literal')).decode(),fact.source_message_id))
                        self.db.commit()
                        self.db.execute('PRAGMA query_only=1')
                return replace(a.approval)
            a.hook=hook
            self.hold(self.search(a))
            self.assertEqual(a.observations,4)
            self.db.execute('PRAGMA query_only=0')
            self.db.execute('UPDATE chunks SET content=? WHERE source=?',
                            (encode(fact).decode(),fact.source_message_id))
            self.db.commit()
            self.db.execute('PRAGMA query_only=1')

    def test_aggregate_vector_coordinates_bounded(self):
        space=replace(SPACE,dimension=semantic.MAX_DIM)
        vector=(1,)*(space.dimension)
        q=semantic.QueryEmbedding(SCOPE,digest(QUERY.encode()),space,vector)
        count=semantic.MAX_COORDINATES//space.dimension
        notes=tuple(semantic.NoteEmbedding(SCOPE,f'{i:032x}',1,'f'*64,space,vector)
                    for i in range(count))
        a=self.approve(notes,query_embedding=q)
        with patch.object(semantic,'_read') as reader:
            self.hold(self.search(a))
            reader.assert_not_called()

    def test_query_only_schema_and_null_vector_required(self):
        fact=self.accepted(1)
        a=self.approve((self.embedding(fact),))
        self.db.execute('PRAGMA query_only=0')
        self.hold(self.search(a))
        self.db.execute("UPDATE chunks SET vector='[]' WHERE space='fixture:factual:v1'")
        self.db.commit()
        self.hold(self.search(self.approve((self.embedding(fact),))))
        self.db.execute('PRAGMA query_only=0')
        self.db.execute('UPDATE chunks SET vector=NULL')
        self.db.execute('CREATE TEMP TABLE chunks (id)')
        self.db.commit()
        self.hold(self.search(self.approve((self.embedding(fact),))))

    def test_rank_deterministic_hits_byte_and_dimension_bounds(self):
        records=[self.accepted(i,'x'*200+str(i)) for i in range(1,9)]
        e=tuple(self.embedding(r) for r in reversed(records))
        hit=self.search(self.approve(e))
        self.assertGreater(len(hit.hits),0)
        self.assertLessEqual(len(hit.hits),semantic.MAX_HITS)
        self.assertLessEqual(sum(len(encode(h.record)) for h in hit.hits),semantic.MAX_BYTES)
        self.assertEqual(tuple(h.record for h in hit.hits),tuple(records[:len(hit.hits)]))
        big=replace(SPACE,dimension=semantic.MAX_DIM+1)
        q=semantic.QueryEmbedding(SCOPE,digest(QUERY.encode()),big,(1,)*big.dimension)
        self.hold(self.search(self.approve(query_embedding=q)))

    def test_malformed_selected_accepted_row_holds_even_if_unembedded(self):
        good=self.accepted(1)
        bad=self.accepted(2)
        self.db.execute('PRAGMA query_only=0')
        self.db.execute('UPDATE chunks SET content=? WHERE source=?',('malformed',bad.source_message_id))
        self.db.commit()
        self.hold(self.search(self.approve((self.embedding(good),))))


if __name__ == '__main__':
    unittest.main()
