"""NICE 0.7 regression tests on disposable text files; no live AI or shell."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace

from nexus_batch_files import (BatchControlledFiles, BatchProposal, capture_candidate,
                               reviewed_plan, digest, MAX_FILES)
from nexus_controlled_files import _replace, capture_proposal
from nexus_protected_workspace import preview_change
from nexus_local_agent import run_ollama_local_agent
from test_interactive_budget_update import FakeOllama


class BatchTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.base=Path(tmp.name); self.root=self.base/'workspace'; self.root.mkdir()
        self.a=self.root/'a.txt'; self.b=self.root/'b.txt'; self.c=self.root/'c.txt'
        self.a.write_bytes(b'old A\r\n'); self.b.write_bytes(b'old B\n')
        self.journal=self.base/'journal'; self.engine=BatchControlledFiles(self.journal)

    def plan(self, specs=(('a.txt','new A\n'),('b.txt','new B\n'))):
        candidates=[]; records=[]
        for path, content in specs:
            preview=preview_change(self.root,path,content)
            candidates.append(capture_candidate('chat',self.root,path,content,preview))
            payload=json.dumps(preview,ensure_ascii=False)
            records.append(dict(tool='preview_file_change',ok=True,payload=payload,sha256=digest(payload.encode())))
        result=dict(state='BLOCKED',review_status='reviewed',evidence_records=records)
        return candidates,result

    def stage(self, specs=(('a.txt','new A\n'),('b.txt','new B\n'))):
        p=reviewed_plan(*self.plan(specs),'high'); self.assertIsNotNone(p); self.engine.stage(p); return p

    def apply(self,p): return self.engine.apply('chat',p.id,self.root,confirmed=True)
    def restore(self,p): return self.engine.restore('chat',p.id,self.root,confirmed=True)

    def test_batch_preview_and_explicit_apply_restore_after_restart(self):
        p=self.stage((('a.txt','new A\n'),('c.txt','new C\n')))
        self.assertIsInstance(p,BatchProposal); self.assertFalse(self.c.exists())
        view=self.engine.get('chat'); self.assertEqual(len(view['files']),2)
        self.assertEqual(view['files'][1]['operation'],'create')
        with self.assertRaises(ValueError): self.engine.apply('chat',p.id,self.root)
        self.assertFalse(self.journal.exists()); self.assertEqual(self.a.read_bytes(),b'old A\r\n')
        r=self.apply(p); self.assertEqual(r['state'],'APPLIED')
        self.assertEqual(self.a.read_bytes(),b'new A\n'); self.assertEqual(self.c.read_bytes(),b'new C\n')
        self.assertEqual((self.journal/p.id/'00-original.bin').read_bytes(),b'old A\r\n')
        self.assertEqual((self.journal/p.id/'01-proposed.bin').read_bytes(),b'new C\n')
        self.assertEqual(self.b.read_bytes(),b'old B\n')
        self.engine=BatchControlledFiles(self.journal)
        self.assertEqual(len(self.engine.records('chat')),1)
        self.assertEqual(self.restore(p)['state'],'RESTORED')
        self.assertEqual(self.a.read_bytes(),b'old A\r\n'); self.assertFalse(self.c.exists())
        self.assertEqual((self.journal/p.id/'01-proposed.bin').read_bytes(),b'new C\n')
        with self.assertRaises(ValueError): self.restore(p)

    def test_stale_second_target_prevents_first_write(self):
        p=self.stage(); self.b.write_bytes(b'external')
        with self.assertRaises(ValueError): self.apply(p)
        self.assertEqual(self.a.read_bytes(),b'old A\r\n'); self.assertFalse(self.journal.exists())

    def test_creation_conflict_prevents_entire_batch(self):
        p=self.stage((('a.txt','new A'),('c.txt','new C'))); self.c.write_bytes(b'external')
        with self.assertRaises(ValueError): self.apply(p)
        self.assertEqual(self.a.read_bytes(),b'old A\r\n'); self.assertEqual(self.c.read_bytes(),b'external')

    def test_duplicate_and_case_alias_are_rejected(self):
        c,r=self.plan((('a.txt','one'),('a.txt','two')))
        self.assertIsNone(reviewed_plan(c,r,'high'))
        with self.assertRaises(ValueError): self.plan((('A.TXT','new'),))

    def test_invalid_review_and_evidence_rejected(self):
        c,r=self.plan()
        for bad in (dict(r,review_status='uncertain'),dict(r,evidence_records=r['evidence_records'][:1]),
                    dict(r,evidence_records=[dict(r['evidence_records'][0],sha256='0'*64),r['evidence_records'][1]]),
                    dict(r,evidence_records=r['evidence_records']+[dict(ok=False)])):
            self.assertIsNone(reviewed_plan(c,bad,'high'))
        self.assertIsNone(reviewed_plan(c,r,'medium')); self.assertIsNone(reviewed_plan(c,r,'high',cancelled=True))
        self.assertIsNone(reviewed_plan(list(reversed(c)),r,'high'))
        self.assertIsNone(reviewed_plan([c[0],replace(c[1],mid='other')],r,'high'))

    def test_maximum_four_files(self):
        c,r=self.plan(tuple((f'{i}.txt',str(i)) for i in range(MAX_FILES+1)))
        self.assertIsNone(reviewed_plan(c,r,'high'))

    def test_large_review_refused(self):
        c,r=self.plan((('a.txt','a'*4000),('b.txt','b'*4000)))
        self.assertIsNone(reviewed_plan(c,r,'high'))

    def test_invalid_paths_and_missing_parent(self):
        for path in ('../outside.txt','missing/child.txt','.env','CON.txt'):
            with self.assertRaises(ValueError): self.plan(((path,'new'),))

    def test_static_syntax_validation_without_execution(self):
        for path,content in (('bad.py','def broken('),('bad.json','{"a":1,"a":2}')):
            with self.assertRaises(ValueError): self.plan(((path,content),))
        # Valid Python is only parsed, never run.
        p=self.stage((('sample.py','raise RuntimeError("never executed")'),))
        self.assertEqual(self.apply(p)['state'],'APPLIED')
        self.assertTrue((self.root/'sample.py').exists())

    def test_backup_failure_before_any_write(self):
        p=self.stage()
        from nexus_batch_files import _durable_write
        def fail(path,data):
            if path.name=='01-original.bin': raise OSError('disk error')
            return _durable_write(path,data)
        with patch('nexus_batch_files._durable_write',side_effect=fail):
            with self.assertRaises(OSError): self.apply(p)
        self.assertEqual(self.a.read_bytes(),b'old A\r\n'); self.assertEqual(self.b.read_bytes(),b'old B\n')

    def test_second_write_fails_compensates_first(self):
        p=self.stage()
        def fail(root,path,old,new,snap):
            if path=='b.txt': raise OSError('write failed')
            return _replace(root,path,old,new,snap)
        with patch('nexus_batch_files._replace',side_effect=fail):
            with self.assertRaises(RuntimeError): self.apply(p)
        self.assertEqual(self.a.read_bytes(),b'old A\r\n'); self.assertEqual(self.b.read_bytes(),b'old B\n')
        r=self.engine.records('chat')[0]; self.assertEqual(r['state'],'NEEDS_REVIEW')
        self.assertEqual(r['items'][0]['state'],'RESTORED'); self.assertEqual(r['items'][1]['state'],'WRITING')
        with self.assertRaises(ValueError): self.restore(p)

    def test_first_creation_is_compensated_if_second_fails(self):
        p=self.stage((('c.txt','new C'),('b.txt','new B')))
        with patch('nexus_batch_files._replace',side_effect=OSError('failure')):
            with self.assertRaises(RuntimeError): self.apply(p)
        self.assertFalse(self.c.exists()); self.assertEqual(self.b.read_bytes(),b'old B\n')
        self.assertEqual((self.journal/p.id/'00-proposed.bin').read_bytes(),b'new C')

    def test_unknown_write_is_not_blindly_undone(self):
        p=self.stage()
        def fail(root,path,old,new,snap):
            result=_replace(root,path,old,new,snap)
            if path=='b.txt': raise RuntimeError('post-write failure')
            return result
        with patch('nexus_batch_files._replace',side_effect=fail):
            with self.assertRaises(RuntimeError): self.apply(p)
        self.assertEqual(self.a.read_bytes(),b'old A\r\n'); self.assertEqual(self.b.read_bytes(),b'new B\n')
        self.assertEqual(self.engine.records('chat')[0]['state'],'NEEDS_REVIEW')
        self.assertEqual((self.journal/p.id/'01-original.bin').read_bytes(),b'old B\n')

    def test_restore_preflight_no_partial_restore_on_stale_target(self):
        p=self.stage(); self.apply(p); self.a.write_bytes(b'external')
        with self.assertRaises(ValueError): self.restore(p)
        self.assertEqual(self.b.read_bytes(),b'new B\n'); self.assertEqual(self.a.read_bytes(),b'external')

    def test_corrupted_backup_refuses_all_restore(self):
        p=self.stage(); self.apply(p); (self.journal/p.id/'00-original.bin').write_bytes(b'corrupt')
        with self.assertRaises(ValueError): self.restore(p)
        self.assertEqual(self.a.read_bytes(),b'new A\n'); self.assertEqual(self.b.read_bytes(),b'new B\n')

    def test_restore_failure_preserves_per_file_recovery_state(self):
        p=self.stage(); self.apply(p)
        def fail(root,path,old,new,snap):
            if path=='a.txt': raise OSError('restore failure')
            return _replace(root,path,old,new,snap)
        with patch('nexus_batch_files._replace',side_effect=fail):
            with self.assertRaises(RuntimeError): self.restore(p)
        self.assertEqual(self.b.read_bytes(),b'old B\n')
        self.assertEqual(self.a.read_bytes(),b'new A\n')
        r=self.engine.records('chat')[0]
        self.assertEqual(r['state'],'NEEDS_REVIEW')
        self.assertEqual(r['items'][1]['state'],'RESTORED')
        self.assertEqual(r['items'][0]['state'],'RESTORING')
        self.assertEqual((self.journal/p.id/'00-original.bin').read_bytes(),b'old A\r\n')
        with self.assertRaises(ValueError): self.restore(p)

    def test_corrupted_batch_manifest_never_restores(self):
        p=self.stage(); self.apply(p)
        f=self.journal/p.id/'manifest.json'
        meta=json.loads(f.read_text(encoding='utf-8'))
        meta['items'][1]['path']=meta['items'][0]['path']
        f.write_text(json.dumps(meta),encoding='utf-8')
        with self.assertRaises(ValueError): self.restore(p)
        self.assertEqual(self.a.read_bytes(),b'new A\n')
        self.assertEqual(self.b.read_bytes(),b'new B\n')

    def test_create_never_overwrites_if_publish_fails(self):
        p=self.stage((('c.txt','new C'),))
        def collision(src,dst):
            Path(dst).write_bytes(b'outside edit'); raise FileExistsError('collision')
        with patch('nexus_batch_files.os.link',side_effect=collision):
            with self.assertRaises(RuntimeError): self.apply(p)
        self.assertEqual(self.c.read_bytes(),b'outside edit'); self.assertEqual(self.engine.records('chat')[0]['state'],'NEEDS_REVIEW')

    def test_wrong_conversation_and_repeated_approval(self):
        p=self.stage()
        with self.assertRaises(ValueError): self.engine.apply('other',p.id,self.root,confirmed=True)
        def attempt(_):
            try: return self.apply(p)['state']
            except ValueError: return 'REFUSED'
        with ThreadPoolExecutor(2) as pool: self.assertCountEqual(list(pool.map(attempt,range(2))),['APPLIED','REFUSED'])

    def test_old_single_file_record_compatible(self):
        p=capture_proposal('chat',self.root,'a.txt','new',preview_change(self.root,'a.txt','new'))
        self.engine.stage(p); self.apply(p)
        self.assertEqual(len(self.engine.records('chat')),1)
        self.assertEqual(self.restore(p)['state'],'RESTORED')

    def test_mock_agent_produces_multiple_previews_not_writes(self):
        captured=[]
        fake=FakeOllama([{'tool':'preview_file_change','path':'a.txt','content':'new A\n'},
                        {'tool':'preview_file_change','path':'c.txt','content':'new C\n'},
                        {'tool':'done','summary':'Proposed','status':'BLOCKED'},
                        {'verdict':'pass','answer':'ok'}])
        r=run_ollama_local_agent('Propune modificare',workspace=self.root,protected_review=True,preview_allowed=True,
            reasoning='high',review_final=True,opener=fake,
            on_file_preview=lambda path,content,preview: captured.append(capture_candidate('chat',self.root,path,content,preview)))
        self.assertEqual(r['review_status'],'reviewed'); self.assertEqual(len(captured),2)
        self.assertIsInstance(reviewed_plan(captured,r,'high'),BatchProposal)
        self.assertEqual(self.a.read_bytes(),b'old A\r\n'); self.assertFalse(self.c.exists()); self.assertFalse(self.journal.exists())

if __name__=='__main__': unittest.main()
