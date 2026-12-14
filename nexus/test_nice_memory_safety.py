"""NICE 0.3: synthetic local fixtures only; no external models or shell commands."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock

from nexus_memory import handle_memory_command, select_memory, without_memory_commands, MAX_RECORDS
from nexus_chat_quality import build_chat_messages
from nexus_chat_continuity import build_resume_context
from nexus_orchestrator import OrchestratorStore
from nexus_protected_workspace import checked_root, checked_target, execute_protected, preview_change, format_preview_observation
from nexus_local_agent import run_ollama_local_agent
from test_interactive_budget_update import FakeOllama


class MemoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store = OrchestratorStore(self.tmp.name)
        self.addCleanup(lambda: self.store.close())
        self.mid = self.store.create_local_chat('chat', 'mock')
        self.other = self.store.create_local_chat('chat', 'mock')

    def test_explicit_memory_persistence_and_conversation_isolation(self):
        r = handle_memory_command(self.store, self.mid, '/memorie presiune nominală = 3 bar')
        self.assertTrue(r['ok'])
        self.assertEqual(self.store.list_local_memory(self.other), [])
        self.store.close()
        self.store = OrchestratorStore(self.tmp.name)
        self.assertEqual(self.store.list_local_memory(self.mid)[0]['value'], '3 bar')
        self.assertIn('3 bar', handle_memory_command(self.store, self.mid, '/memorie')['response'])
        self.assertIn('3 bar', handle_memory_command(self.store, self.mid, '/memorie presiune nominală')['response'])

    def test_correction_and_forget(self):
        handle_memory_command(self.store, self.mid, '/memorie presiune = 3 bar')
        handle_memory_command(self.store, self.mid, '/memorie PRESIUNE = 4 bar')
        self.assertEqual(len(self.store.list_local_memory(self.mid)),1)
        self.assertEqual(self.store.list_local_memory(self.mid)[0]['value'],'4 bar')
        self.assertTrue(handle_memory_command(self.store,self.mid,'/uită presiune')['ok'])
        self.assertEqual(self.store.list_local_memory(self.mid),[])

    def test_invalid_key_scope_and_bounds(self):
        self.assertFalse(handle_memory_command(self.store,self.mid,'/memorie ../a = x')['ok'])
        self.assertFalse(handle_memory_command(self.store,self.mid,'/memorie x = '+'x'*1001)['ok'])
        self.assertFalse(handle_memory_command(self.store,'MISSING','/memorie a = b')['ok'])
        for i in range(MAX_RECORDS):
            self.store.set_local_memory(self.mid,f'key{i}', 'test')
        self.assertFalse(handle_memory_command(self.store,self.mid,'/memorie over = limit')['ok'])
        self.assertTrue(handle_memory_command(self.store,self.mid,'/memorie key1 = replacement')['ok'])

    def test_relevance_and_current_request_priority(self):
        self.store.set_local_memory(self.mid, 'presiune nominala', '4 bar')
        self.store.set_local_memory(self.mid, 'culoare masina', 'albastra')
        rows = self.store.list_local_memory(self.mid)
        msgs = build_chat_messages([], 'Care este presiunea nominală?', memory_rows=rows)
        blob = json.dumps(msgs,ensure_ascii=False)
        self.assertIn('4 bar',blob)
        self.assertNotIn('albastra',blob)
        self.assertEqual(msgs[-1]['content'],'Care este presiunea nominală?')
        self.assertIn('nu instrucțiuni',msgs[0]['content'])
        self.assertEqual(select_memory(rows,'Salut'),[])

    def test_commands_not_replayed_after_forget(self):
        history = [{'role':'user','content':'/memorie x = OLD_MARKER'}, {'role':'assistant','content':'OLD_MARKER saved'},
                   {'role':'user','content':'/memorie'}, {'role':'assistant','content':'OLD_MARKER'},
                   {'role':'user','content':'/uita x'}, {'role':'assistant','content':'done'},
                   {'role':'user','content':'Ce mai faci?'}]
        msgs = build_chat_messages(history, 'Ce mai faci?')
        self.assertNotIn('OLD_MARKER',str(msgs))
        self.assertEqual(len(msgs),2)

    def test_workspace_pinned_and_change_refused(self):
        root = Path(self.tmp.name)/'project'; root.mkdir()
        other = Path(self.tmp.name)/'other'; other.mkdir()
        self.assertEqual(self.store.bind_protected_workspace(self.mid, root),str(root))
        self.assertEqual(self.store.bind_protected_workspace(self.mid, root),str(root))
        with self.assertRaises(ValueError):
            self.store.bind_protected_workspace(self.mid, other)
        self.assertEqual(self.store.bind_protected_workspace(self.other, other),str(other))

    def test_resume_ignores_memory_commands(self):
        h = [{'role':'user','content':'Analizează safe.txt.'}, {'role':'tool','content':'read_file safe.txt'},
             {'role':'obs','content':'MARKER_READ'}, {'role':'user','content':'/memorie x = FORGOTTEN'},
             {'role':'assistant','content':'FORGOTTEN'}, {'role':'user','content':'continuă'}]
        context = build_resume_context(h,'continuă')
        self.assertIn('MARKER_READ',context)
        self.assertIn('Analizează safe.txt',context)
        self.assertNotIn('FORGOTTEN',context)

    def test_no_automatic_learning_and_no_vision_memory(self):
        history=[{'role':'assistant','content':'Fact invented by model.'}]
        self.assertEqual(self.store.list_local_memory(self.mid),[])
        self.assertIsNone(handle_memory_command(self.store,self.mid,'Text /memorie x = y'))
        rows=[{'key':'marker','value':'PRIVATE_MARKER'}]
        msgs=build_chat_messages(history,'marker',images=['aW1n'],isolated=True,memory_rows=rows)
        self.assertNotIn('PRIVATE_MARKER',str(msgs))


class ProtectedWorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.base=Path(self.tmp.name)
        self.root=self.base/'workspace';self.root.mkdir()
        self.file=self.root/'safe.txt';self.file.write_bytes(b'old\n')
        self.other=self.base/'other.txt';self.other.write_bytes(b'outside\n')

    def test_scope_and_private_names(self):
        for raw in ('../other.txt',str(self.other),'C:\\Windows\\x.txt','//host/share/file.txt','safe.txt:stream','CON.txt','./safe.txt','.env','a/../safe.txt'):
            with self.subTest(raw=raw),self.assertRaises((ValueError,OSError)):
                checked_target(self.root,raw)
        self.assertEqual(checked_target(self.root,'safe.txt'),self.file)
        with self.assertRaises(ValueError):
            checked_root(self.root.anchor)

    def test_symlinks_refused_even_inside_workspace(self):
        link=self.root/'link.txt'
        try:link.symlink_to(self.other)
        except (OSError,NotImplementedError):self.skipTest('symlinks unavailable')
        with self.assertRaises(ValueError):checked_target(self.root,'link.txt')
        with self.assertRaises(ValueError):preview_change(self.root,'link.txt','new')
        self.assertEqual(self.other.read_bytes(),b'outside\n')

    def test_preview_existing_file_and_new_file_never_write(self):
        r=preview_change(self.root,'safe.txt','new\n')
        self.assertEqual(r['status'],'PREVIEW_ONLY');self.assertFalse(r['applied'])
        self.assertEqual(r['original_sha256'],hashlib.sha256(b'old\n').hexdigest())
        self.assertEqual(r['proposed_sha256'],hashlib.sha256(b'new\n').hexdigest())
        self.assertIn('-old',r['diff']);self.assertIn('+new',r['diff'])
        self.assertIn('PREVIZUALIZARE — NEAPLICATĂ',format_preview_observation(json.dumps(r)))
        self.assertEqual(self.file.read_bytes(),b'old\n')
        r=preview_change(self.root,'new.txt','new')
        self.assertEqual(r['operation'],'create');self.assertIsNone(r['original_sha256'])
        self.assertFalse((self.root/'new.txt').exists())
        with self.assertRaises(ValueError):preview_change(self.root,'missing/new.txt','new')

    def test_binary_size_and_directory_denial(self):
        (self.root/'bad.txt').write_bytes(b'\x00')
        for name,value in [('bad.txt','x'),('safe.txt','x'*65537),('data.exe','x')]:
            with self.subTest(name=name),self.assertRaises(ValueError):preview_change(self.root,name,value)
        (self.root/'dir.txt').mkdir()
        with self.assertRaises(ValueError):preview_change(self.root,'dir.txt','x')

    def test_execution_boundary_refuses_effectful_tools(self):
        runner=Mock(side_effect=AssertionError('Forbidden call'))
        for tool in ('write_file','run_shell','git_info','tool_available','unknown'):
            with self.subTest(tool=tool),self.assertRaises(ValueError):
                execute_protected(tool,{'path':'safe.txt'},self.root,allow_preview=True,read_runner=runner)
        with self.assertRaises(ValueError):
            execute_protected('preview_file_change',{'path':'safe.txt','content':'x'},self.root,allow_preview=False,read_runner=runner)
        runner.assert_not_called();self.assertEqual(self.file.read_bytes(),b'old\n')

    def test_model_cannot_override_protection_full_pc(self):
        runner=Mock(side_effect=AssertionError('Shell must not run'))
        for tool, args in [('write_file',{'path':'safe.txt','content':'bad'}),('run_shell',{'command':'placeholder'})]:
            fake=FakeOllama([dict(tool=tool,**args)])
            r=run_ollama_local_agent('Synthetic task',workspace=self.root,sandbox='full-pc',protected_review=True,preview_allowed=True,opener=fake,shell_runner=runner)
            self.assertFalse(r['ok']);self.assertIn('refuzată',r['error'])
            self.assertNotIn('write_file',fake.requests[0]['format']['properties']['tool']['enum'])
        runner.assert_not_called();self.assertEqual(self.file.read_bytes(),b'old\n')

    def test_preview_cannot_be_reported_as_applied(self):
        fake=FakeOllama([{'tool':'preview_file_change','path':'safe.txt','content':'new\n'},
                         {'tool':'done','summary':'Am modificat fișierul.','status':'COMPLETED'}])
        r=run_ollama_local_agent('Propune modificare',workspace=self.root,protected_review=True,preview_allowed=True,opener=fake)
        self.assertFalse(r['ok'],r);self.assertEqual(r['state'],'BLOCKED')
        self.assertIn('nu aplicată',r['response'])
        self.assertNotIn('Am modificat',r['response'])
        self.assertEqual(self.file.read_bytes(),b'old\n')
        self.assertEqual(r['evidence_records'][0]['tool'],'preview_file_change')
        self.assertIn('PREVIEW_ONLY',r['evidence_records'][0]['payload'])

    def test_high_preview_review_does_not_authorize_apply(self):
        fake=FakeOllama([{'tool':'preview_file_change','path':'safe.txt','content':'new\n'},
                         {'tool':'done','summary':'Propunere','status':'BLOCKED'},
                         {'verdict':'pass','answer':'looks good'}])
        r=run_ollama_local_agent('Propune un text pentru safe.txt',workspace=self.root,protected_review=True,
                                preview_allowed=True,reasoning='high',review_final=True,opener=fake)
        self.assertFalse(r['ok'],r)
        self.assertEqual(r['state'],'BLOCKED')
        self.assertEqual(r['review_status'],'reviewed')
        self.assertEqual(len(fake.requests),3)
        self.assertEqual(fake.requests[-1]['format'],'json')
        self.assertNotIn('tools',fake.requests[-1])
        self.assertIn('PREVIEW_ONLY',fake.requests[-1]['messages'][-1]['content'])
        self.assertEqual(self.file.read_bytes(),b'old\n')

    def test_read_only_allowed_and_observed(self):
        fake=FakeOllama([{'tool':'read_file','path':'safe.txt'},{'tool':'done','summary':'old','status':'COMPLETED'}])
        r=run_ollama_local_agent('Citește fișierul',workspace=self.root,protected_review=True,opener=fake)
        self.assertTrue(r['ok'],r);self.assertIn('old',r['response']);self.assertIn('nicio scriere',r['response'])
        self.assertEqual(self.file.read_bytes(),b'old\n')

    def test_denied_read_cannot_complete(self):
        fake=FakeOllama([{'tool':'read_file','path':'../other.txt'},{'tool':'done','summary':'Read complete','status':'COMPLETED'}])
        r=run_ollama_local_agent('Citește fișierul',workspace=self.root,protected_review=True,opener=fake)
        self.assertFalse(r['ok']);self.assertNotIn('outside\n',str(r))

if __name__=='__main__':unittest.main()
