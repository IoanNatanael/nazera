"""Local disposable files only; no live AI, external actions, or UI permissions."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock

from nexus_orchestrator import OrchestratorStore
from nexus_protected_workspace import checked_root, execute_protected, search_visible, preview_change
from nexus_batch_files import BatchControlledFiles, capture_candidate, reviewed_plan, digest
from nexus_local_agent import run_ollama_local_agent
from test_interactive_budget_update import FakeOllama


class PCChatAccess(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.project = self.base/'project'; self.project.mkdir()
        self.pc = self.base/'Documents'; self.pc.mkdir()
        self.sub = self.pc/'sub'; self.sub.mkdir()
        self.target = self.sub/'report.txt'; self.target.write_text('old', encoding='utf-8')
        self.other = self.project/'report.txt'; self.other.write_text('untouched', encoding='utf-8')
        self.store = OrchestratorStore(self.base/'state')
        self.addCleanup(lambda: self.store.close())
        self.mid = self.store.create_local_chat('agent','mock',str(self.project),'read-only')

    def select(self):
        return self.store.select_chat_pc_root(self.mid, self.pc)

    def test_scope_explicit_selection_and_no_legacy_expansion(self):
        with self.assertRaises(ValueError):
            self.store.chat_file_scope(self.mid,'pc-files',self.pc)
        self.assertEqual(self.store.chat_file_scope(self.mid,'full-pc',self.project),str(self.project))
        self.assertEqual(self.select(),str(self.pc))
        self.assertEqual(self.store.chat_file_scope(self.mid,'pc-files',self.project),str(self.pc))
        self.assertEqual(self.store.get(self.mid)['chat_workspace'],str(self.project))
        other = self.store.create_local_chat('chat','mock')
        with self.assertRaises(ValueError):
            self.store.chat_file_scope(other,'pc-files',self.pc)
        self.store.set_mission_meta(self.mid,chat_mode='read-only')
        with self.assertRaises(ValueError):
            self.store.chat_file_scope(self.mid,'pc-files',self.pc)
        self.assertEqual(self.store.chat_file_scope(self.mid,'read-only',self.project),str(self.project))

    def test_scope_persists_without_changing_original_workspace(self):
        self.select()
        self.store.close()
        self.store = OrchestratorStore(self.base/'state')
        self.assertEqual(self.store.chat_file_scope(self.mid,'pc-files',self.project),str(self.pc))
        self.assertEqual(self.store.get(self.mid)['chat_workspace'],str(self.project))

    def test_cannot_grant_scope_to_coordinator_mission_or_archive(self):
        self.store.add_missions([{'id':'M-T','agent':'OLLAMA_LOCAL','scope':'LOCAL_AND_GIT','prompt':'synthetic'}],auto_approve=True)
        with self.assertRaises(ValueError): self.store.select_chat_pc_root('M-T',self.pc)
        self.store.set_mission_meta(self.mid,archived=True)
        with self.assertRaises(ValueError): self.select()

    def test_search_recursive_and_exclusions(self):
        secret = self.pc/'.ssh'; secret.mkdir(); (secret/'report.txt').write_text('private')
        (self.sub/'report.db').write_text('private')
        try: (self.pc/'other').symlink_to(self.project,target_is_directory=True)
        except (OSError,NotImplementedError): pass
        result = json.loads(search_visible(self.pc,'.','REPORT'))
        self.assertEqual(result['matches'],['sub/report.txt'])
        self.assertFalse(result['partial'])
        self.assertNotIn('private',str(result))
        for path in ('../project',str(self.project),'.ssh'):
            with self.assertRaises(ValueError): search_visible(self.pc,path,'report')
        for root in (Path.home(),Path(self.pc.anchor),secret):
            with self.assertRaises(ValueError): checked_root(root)

    def test_search_bounded_and_not_content_search(self):
        for i in range(65): (self.sub/f'test{i}.txt').write_text('needle')
        r=json.loads(search_visible(self.pc,'sub','test'))
        self.assertEqual(len(r['matches']),60); self.assertTrue(r['partial'])
        self.assertEqual(json.loads(search_visible(self.pc,'.','needle'))['matches'],[])

    def test_agent_search_then_read_no_shell(self):
        fake = FakeOllama([{'tool':'search_files','name':'report','path':'.'},
                           {'tool':'read_file','path':'sub/report.txt'},
                           {'tool':'done','summary':'found report.txt','status':'COMPLETED'}])
        runner = Mock(side_effect=AssertionError('no shell'))
        result = run_ollama_local_agent('Find report.txt',workspace=self.select(),protected_review=True,opener=fake,shell_runner=runner,max_steps=5)
        self.assertTrue(result['ok'],result)
        self.assertEqual(result['completed_steps'],['search_files','read_file'])
        self.assertIn('sub/report.txt',result['evidence_records'][0]['payload'])
        runner.assert_not_called()
        with self.assertRaises(ValueError): execute_protected('run_shell',{'command':'x'},self.pc,allow_preview=True,read_runner=runner)

    def test_real_approved_edit_backup_and_restore(self):
        root=self.select(); rel='sub/report.txt'; content='new text'
        preview=preview_change(root,rel,content)
        candidate=capture_candidate(self.mid,root,rel,content,preview)
        payload=json.dumps(preview,ensure_ascii=False)
        result={'state':'BLOCKED','review_status':'reviewed','evidence_records':[{'tool':'preview_file_change','ok':True,'payload':payload,'sha256':digest(payload.encode())}]}
        p=reviewed_plan([candidate],result,'high'); self.assertIsNotNone(p)
        engine=BatchControlledFiles(self.base/'journal'); engine.stage(p)
        self.assertEqual(self.target.read_text(),'old')
        with self.assertRaises(ValueError): engine.apply(self.mid,p.id,root)
        engine.apply(self.mid,p.id,self.store.chat_file_scope(self.mid,'pc-files',self.project),confirmed=True)
        self.assertEqual(self.target.read_text(),'new text'); self.assertEqual(self.other.read_text(),'untouched')
        engine.restore(self.mid,p.id,root,confirmed=True)
        self.assertEqual(self.target.read_text(),'old')

    def test_scope_change_blocks_old_proposal(self):
        root=self.select(); rel='sub/report.txt'; preview=preview_change(root,rel,'new')
        p=capture_candidate(self.mid,root,rel,'new',preview)
        engine=BatchControlledFiles(self.base/'journal'); engine.stage(p)
        self.store.select_chat_pc_root(self.mid,self.project)
        with self.assertRaises(ValueError): engine.apply(self.mid,p.id,self.store.chat_file_scope(self.mid,'pc-files',self.pc),confirmed=True)
        self.assertEqual(self.target.read_text(),'old'); self.assertEqual(self.other.read_text(),'untouched')

if __name__=='__main__': unittest.main()
