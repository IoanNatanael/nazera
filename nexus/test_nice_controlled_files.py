"""Synthetic local regression tests: no network or external model."""
import json
import os
from pathlib import Path
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
import unittest
from unittest.mock import patch
from nexus_controlled_files import ControlledFiles, capture_proposal, digest, eligible_for_approval
from nexus_protected_workspace import preview_change
from nexus_local_agent import run_ollama_local_agent
from test_interactive_budget_update import FakeOllama


class ControlledFileTests(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup)
        self.base = Path(t.name)
        self.root = self.base/'work'; self.root.mkdir()
        self.file = self.root/'note.txt'; self.file.write_bytes(b'old\r\n')
        self.journal = self.base/'.nice-file-journal'
        self.engine = ControlledFiles(self.journal)

    def proposal(self, content='new\n', mid='one'):
        p = capture_proposal(mid, self.root, 'note.txt', content, preview_change(self.root,'note.txt',content))
        self.engine.stage(p)
        return p

    def apply(self, p):
        return self.engine.apply(p.mid,p.id,self.root,confirmed=True)

    def test_preview_approval_backup_and_restart_restore(self):
        p=self.proposal()
        self.assertEqual(self.file.read_bytes(),b'old\r\n')
        with self.assertRaises(ValueError): self.engine.apply('one',p.id,self.root)
        self.assertFalse(self.journal.exists())
        r=self.apply(p)
        self.assertEqual(r['state'],'APPLIED'); self.assertEqual(self.file.read_bytes(),b'new\n')
        self.assertEqual(Path(r['backup']).read_bytes(),b'old\r\n')
        self.assertEqual(r['before'],digest(b'old\r\n'))
        self.assertIsNone(self.engine.get('one'))
        reopened=ControlledFiles(self.journal)
        self.assertEqual(reopened.records('one')[0]['id'],p.id)
        with self.assertRaises(ValueError): reopened.restore('one',p.id,self.root)
        r=reopened.restore('one',p.id,self.root,confirmed=True)
        self.assertEqual(r['state'],'RESTORED'); self.assertEqual(self.file.read_bytes(),b'old\r\n')
        with self.assertRaises(ValueError): reopened.restore('one',p.id,self.root,confirmed=True)

    def test_wrong_conversation_and_replay(self):
        p=self.proposal()
        with self.assertRaises(ValueError): self.engine.apply('two',p.id,self.root,confirmed=True)
        self.apply(p)
        with self.assertRaises(ValueError): self.apply(p)
        self.assertEqual(self.engine.records('two'),[])
        with self.assertRaises(ValueError): self.engine.restore('two',p.id,self.root,confirmed=True)

    def test_content_changed_since_preview(self):
        p=self.proposal(); self.file.write_text('external change')
        with self.assertRaises(ValueError): self.apply(p)
        self.assertEqual(self.file.read_text(),'external change'); self.assertFalse(self.journal.exists())

    def test_same_content_different_file_identity(self):
        p=self.proposal(); replacement=self.root/'temp.txt'; replacement.write_bytes(p.original)
        os.replace(replacement,self.file)
        with self.assertRaises(ValueError): self.apply(p)
        self.assertEqual(self.file.read_bytes(),p.original)

    def test_workspace_changed(self):
        p=self.proposal(); other=self.base/'other'; other.mkdir()
        (other/'note.txt').write_bytes(p.original)
        with self.assertRaises(ValueError): self.engine.apply('one',p.id,other,confirmed=True)
        self.assertEqual((other/'note.txt').read_bytes(),p.original)

    def test_no_create_or_noop_or_truncated(self):
        for path, content in [('new.txt','new'),('note.txt','old\r\n'),('note.txt','x'*20000)]:
            with self.subTest(path=path, n=len(content)), self.assertRaises(ValueError):
                capture_proposal('one',self.root,path,content,preview_change(self.root,path,content))
        self.assertFalse((self.root/'new.txt').exists())

    def test_proposal_forged_hash(self):
        preview=preview_change(self.root,'note.txt','new'); preview['original_sha256']='0'*64
        with self.assertRaises(ValueError): capture_proposal('one',self.root,'note.txt','new',preview)

    def test_hardlink_rejected(self):
        try: os.link(self.file,self.root/'second.txt')
        except OSError: self.skipTest('hardlinks unavailable')
        with self.assertRaises(ValueError): self.proposal()

    def test_symlink_swap_refused(self):
        p=self.proposal(); outside=self.base/'outside.txt'; outside.write_bytes(p.original)
        self.file.unlink()
        try: self.file.symlink_to(outside)
        except OSError: self.skipTest('symlinks unavailable')
        with self.assertRaises(ValueError): self.apply(p)
        self.assertEqual(outside.read_bytes(),p.original)

    def test_external_change_blocks_restore(self):
        p=self.proposal(); self.apply(p); self.file.write_bytes(b'external')
        with self.assertRaises(ValueError): self.engine.restore('one',p.id,self.root,confirmed=True)
        self.assertEqual(self.file.read_bytes(),b'external')
        self.assertEqual(self.engine.records('one')[0]['state'],'APPLIED')

    def test_corrupt_backup_blocks_restore(self):
        p=self.proposal(); r=self.apply(p); Path(r['backup']).write_bytes(b'corrupt')
        with self.assertRaises(ValueError): self.engine.restore('one',p.id,self.root,confirmed=True)
        self.assertEqual(self.file.read_bytes(),p.proposed)

    def test_corrupt_manifest_refuses_restore(self):
        p=self.proposal(); self.apply(p)
        (self.journal/p.id/'manifest.json').write_text('{}',encoding='utf-8')
        with self.assertRaises(ValueError): self.engine.restore('one',p.id,self.root,confirmed=True)
        self.assertEqual(self.file.read_bytes(),p.proposed)
        self.assertEqual(self.engine.records('one'),[])

    def test_backup_failure_prevents_write(self):
        p=self.proposal()
        with patch('nexus_controlled_files._durable_write',side_effect=OSError('synthetic disk failure')):
            with self.assertRaises(OSError): self.apply(p)
        self.assertEqual(self.file.read_bytes(),p.original)

    def test_replace_failure_preserves_backup_and_never_replays(self):
        p=self.proposal()
        with patch('nexus_controlled_files._replace',side_effect=OSError('synthetic replace failure')):
            with self.assertRaises(RuntimeError): self.apply(p)
        self.assertEqual(self.file.read_bytes(),p.original)
        r=ControlledFiles(self.journal).records('one')[0]
        self.assertEqual(r['state'],'PREPARED'); self.assertEqual(Path(r['backup']).read_bytes(),p.original)
        with self.assertRaises(ValueError): self.engine.restore('one',p.id,self.root,confirmed=True)

    def test_journal_inside_workspace_refused(self):
        self.engine=ControlledFiles(self.root/'.nice-file-journal'); p=self.proposal()
        with self.assertRaises(ValueError): self.apply(p)
        self.assertEqual(self.file.read_bytes(),p.original)

    def test_agent_callback_stages_preview_only(self):
        captured=[]
        fake=FakeOllama([{'tool':'preview_file_change','path':'note.txt','content':'new'},
                        {'tool':'done','summary':'Proposed','status':'BLOCKED'},
                        {'verdict':'pass','answer':'ok'}])
        result=run_ollama_local_agent('Propune modificare',workspace=self.root,protected_review=True,preview_allowed=True,
            reasoning='high',review_final=True,opener=fake,
            on_file_preview=lambda path,content,preview: captured.append(capture_proposal('one',self.root,path,content,preview)))
        self.assertEqual(result['review_status'],'reviewed'); self.assertEqual(len(captured),1)
        self.assertTrue(eligible_for_approval(captured,result,'high'))
        self.assertEqual(self.file.read_bytes(),b'old\r\n')
        self.assertNotIn('apply_file_proposal',str(fake.requests)); self.assertFalse(self.journal.exists())

    def test_review_eligibility_exact_evidence(self):
        p=self.proposal()
        payload=json.dumps(preview_change(self.root,'note.txt','new\n'),ensure_ascii=False)
        record={'tool':'preview_file_change','ok':True,'payload':payload,'sha256':digest(payload.encode('utf-8'))}
        r={'state':'BLOCKED','review_status':'reviewed','evidence_records':[record]}
        self.assertTrue(eligible_for_approval([p],r,'high'))
        self.assertFalse(eligible_for_approval([p],r,'medium'))
        self.assertFalse(eligible_for_approval([p],r,'high',cancelled=True))
        self.assertFalse(eligible_for_approval([p,p],r,'high'))
        self.assertFalse(eligible_for_approval([p],dict(r,review_status='uncertain'),'high'))
        self.assertFalse(eligible_for_approval([p],dict(r,evidence_records=[record,{'ok':False}]),'high'))
        self.assertFalse(eligible_for_approval([p],dict(r,evidence_records=[dict(record,sha256='0'*64)]),'high'))
        fake=json.loads(payload);fake['proposed_sha256']='0'*64
        fake_payload=json.dumps(fake)
        self.assertFalse(eligible_for_approval([p],dict(r,evidence_records=[dict(record,payload=fake_payload,sha256=digest(fake_payload.encode()))]),'high'))

    def test_expired_proposal_refused(self):
        p=replace(self.proposal(),created=time.time()-1900); self.engine.stage(p)
        with self.assertRaises(ValueError): self.apply(p)
        self.assertEqual(self.file.read_bytes(),p.original)

    def test_one_concurrent_approval_wins(self):
        p=self.proposal()
        def attempt(_):
            try: self.apply(p); return True
            except ValueError: return False
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sum(pool.map(attempt,range(2))),1)
        self.assertEqual(len(self.engine.records('one')),1)
        self.assertEqual(self.file.read_bytes(),p.proposed)

    def test_metadata_change_after_apply_refuses_restore(self):
        p=self.proposal(); self.apply(p)
        st=self.file.stat(); os.utime(self.file,ns=(st.st_atime_ns,st.st_mtime_ns+2_000_000_000))
        with self.assertRaises(ValueError): self.engine.restore('one',p.id,self.root,confirmed=True)
        self.assertEqual(self.file.read_bytes(),p.proposed)

    def test_journal_write_after_replace_failure_preserves_backup(self):
        p=self.proposal()
        from nexus_controlled_files import _record
        def fail_final(folder, meta):
            if meta['state']=='APPLIED': raise OSError('synthetic final journal failure')
            return _record(folder,meta)
        with patch('nexus_controlled_files._record',side_effect=fail_final):
            with self.assertRaises(RuntimeError): self.apply(p)
        self.assertEqual(self.file.read_bytes(),p.proposed)
        r=ControlledFiles(self.journal).records('one')[0]
        self.assertEqual(r['state'],'PREPARED');self.assertEqual(Path(r['backup']).read_bytes(),p.original)
        with self.assertRaises(ValueError):self.engine.restore('one',p.id,self.root,confirmed=True)

    def test_pending_not_persistent_and_new_turn_invalidates(self):
        p=self.proposal(); self.assertIsNone(ControlledFiles(self.journal).get('one'))
        self.engine.clear('one')
        with self.assertRaises(ValueError): self.apply(p)

if __name__=='__main__': unittest.main()
