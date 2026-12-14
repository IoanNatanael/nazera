"""Offline NICE 0.8 tests: only synthetic data and fake inference."""
import copy
import functools
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import Mock

from nexus_task_planning import (planning_command, criteria_for, parse_plan, planning_messages,
    handle_planning, inspect_selected_imports, last_task_was_planning)
from nexus_orchestrator import OrchestratorStore
from nexus_ollama import chat_only_reply
from test_nice_adaptive import MetadataFake, metadata

REQUEST = 'Pregătește documentul.\n- Include rezumatul.\n- Verifică structura.'
BASE = {'steps': [
    {'id':'P2','action':'Revizuiește documentul','depends_on':['P1'],'criteria':['C2'],'verification':'Structura este comparată cu cererea'},
    {'id':'P1','action':'Pregătește rezumatul','depends_on':[],'criteria':['C1'],'verification':'Rezumatul este prezent'}],
    'assumptions':['Documentul va fi selectat explicit.'],'questions':['Ce format trebuie folosit?']}

def raw(obj=BASE):
    return json.dumps(obj, ensure_ascii=False)

class PlanTests(unittest.TestCase):
    def test_literal_commands(self):
        self.assertEqual(planning_command('/planifica\n'+REQUEST),('/planifica',REQUEST))
        self.assertIsNone(planning_command('Explică /planifica'))
        self.assertIsNone(planning_command('/planificare'))
    def test_criteria_preserve_explicit_source(self):
        self.assertEqual(criteria_for(REQUEST),(('C1','Include rezumatul.'),('C2','Verifică structura.')))
        self.assertEqual(criteria_for('Simplu'),(('C1','Simplu'),))
        self.assertEqual(json.loads(planning_messages(REQUEST)[-1]['content'])['obiectiv_integral'],REQUEST)
    def test_bounds_no_silent_truncation(self):
        for req in ('','x'*4001,'\n'.join('- x' for _ in range(9)),'- '+'a'*601):
            with self.subTest(req=req[:20]),self.assertRaises(ValueError): criteria_for(req)
    def test_topological_order(self):
        p=parse_plan(raw(),REQUEST)
        self.assertEqual([x.id for x in p.steps],['P1','P2'])
        self.assertEqual(parse_plan(raw(p.as_object()),REQUEST),p)
    def test_cycle_self_and_unknown_dependency(self):
        for deps in (['P2'],['P1'],['P9'],['P2','P2']):
            obj=copy.deepcopy(BASE); obj['steps'][1]['depends_on']=deps
            with self.subTest(deps=deps),self.assertRaises(ValueError): parse_plan(raw(obj),REQUEST)
    def test_missing_and_invented_criteria(self):
        for checks in (['C1'],['C9'],[],['C2','C2']):
            obj=copy.deepcopy(BASE);obj['steps'][0]['criteria']=checks
            with self.subTest(checks=checks),self.assertRaises(ValueError): parse_plan(raw(obj),REQUEST)
    def test_duplicate_steps_and_schema(self):
        obj=copy.deepcopy(BASE);obj['steps'][0]['id']='P1'
        with self.assertRaises(ValueError): parse_plan(raw(obj),REQUEST)
        obj=copy.deepcopy(BASE);obj['steps'][0]['tool']='unexpected'
        with self.assertRaises(ValueError): parse_plan(raw(obj),REQUEST)
        with self.assertRaises(ValueError): parse_plan('{"steps":[],"steps":[],"assumptions":[],"questions":[]}',REQUEST)
    def test_resume_not_a_plan_execution(self):
        self.assertTrue(last_task_was_planning([{'role':'user','content':'/planifica test'},{'role':'assistant','content':'plan'},{'role':'user','content':'continuă'}]))
        self.assertFalse(last_task_was_planning([{'role':'user','content':'/planifica test'},{'role':'user','content':'Citește fișierul'},{'role':'user','content':'continuă'}]))
        self.assertTrue(last_task_was_planning([{'role':'user','content':'/planifica test'},{'role':'user','content':'/memorie x = 1'},{'role':'assistant','content':'saved'},{'role':'user','content':'continuă'}]))

class NotebookTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.store=OrchestratorStore(self.root/'data')
        self.addCleanup(lambda:self.store.close())
        self.mid=self.store.create_local_chat('chat','mock')
        self.infer=Mock(return_value={'ok':True,'response':raw(),'review_status':'reviewed'})
    def call(self, cmd, arg='', **kwargs):
        return handle_planning(self.store,self.mid,cmd,arg,infer=self.infer,model='mock',**kwargs)
    def make(self):
        result=self.call('/planifica',REQUEST)
        self.assertTrue(result['ok'])
        self.assertIn('Nicio sarcină executată',result['response'])
        return json.loads(self.store.get_setting('nice08_advisory_plan:'+self.mid))['id']
    def test_generation_is_tool_free_and_high(self):
        self.make()
        self.assertTrue(self.infer.call_args.kwargs['json_output'])
        self.assertEqual(self.infer.call_args.kwargs['reasoning'],'high')
        self.assertNotIn('workspace',self.infer.call_args.kwargs)
    def test_progress_order_and_persistence(self):
        pid=self.make()
        with self.assertRaises(ValueError):self.call('/pas-plan',pid+' P2 | notă')
        r=self.call('/pas-plan',pid+' P1 | am verificat rezumatul')
        self.assertIn('Progres declarat: 1/2',r['response'])
        self.assertIn('neverificată independent',r['response'])
        self.store.close();self.store=OrchestratorStore(self.root/'data')
        self.assertIn('Progres declarat: 1/2',self.call('/stadiu-plan')['response'])
        self.assertIn('Progres declarat: 2/2',self.call('/pas-plan',pid+' P2 | verificare proprie')['response'])
        self.infer.assert_called_once()
    def test_wrong_id_duplicate_and_blank_note(self):
        pid=self.make()
        for arg in ('PL-wrong P1 | x',pid+' P9 | x',pid+' P1 | '):
            with self.assertRaises(ValueError):self.call('/pas-plan',arg)
        self.call('/pas-plan',pid+' P1 | x')
        with self.assertRaises(ValueError): self.call('/pas-plan',pid+' P1 | y')
    def test_reopen_invalidates_dependent_notes(self):
        pid=self.make()
        self.call('/pas-plan',pid+' P1 | first')
        self.call('/pas-plan',pid+' P2 | second')
        r=self.call('/redeschide-pas',pid+' P1')
        self.assertIn('Progres declarat: 0/2',r['response'])
        with self.assertRaises(ValueError):self.call('/pas-plan',pid+' P2 | second')
        self.infer.assert_called_once()
    def test_conversation_isolation(self):
        self.make();self.mid=self.store.create_local_chat('chat','mock')
        with self.assertRaises(ValueError):self.call('/stadiu-plan')
    def test_invalid_or_uncertain_never_replaces_plan(self):
        pid=self.make()
        for result in ({'ok':True,'response':'bad','review_status':'reviewed'}, {'ok':True,'response':raw(),'review_status':'uncertain'}, {'ok':False,'response':raw(),'error':'truncated'}):
            self.infer.return_value=result
            self.assertFalse(self.call('/planifica',REQUEST)['ok'])
            self.assertIn(pid,self.call('/stadiu-plan')['response'])
    def test_cancellation(self):
        event=threading.Event();event.set()
        self.assertTrue(self.call('/planifica',REQUEST,cancel=event)['cancelled']);self.infer.assert_not_called()
        event.clear()
        def cancel(*args,**kw):event.set();return {'ok':True,'response':raw(),'review_status':'reviewed'}
        self.infer.side_effect=cancel
        self.assertTrue(self.call('/planifica',REQUEST,cancel=event)['cancelled'])
        self.assertIsNone(self.store.get_setting('nice08_advisory_plan:'+self.mid))
    def test_actual_fake_transport(self):
        fake=MetadataFake([raw(),{'verdict':'pass','answer':raw()}],metadata(8192))
        self.infer=functools.partial(chat_only_reply,opener=fake)
        self.make()
        self.assertEqual(len(fake.chats),2)
        for payload in fake.chats:
            self.assertEqual(payload['format'],'json');self.assertNotIn('tools',payload)
    def test_static_command_requires_explicit_scope(self):
        (self.root/'a.py').write_text('import math')
        with self.assertRaises(ValueError): self.call('/dependente','["a.py"]',workspace=str(self.root))
        r=self.call('/dependente','["a.py"]',workspace=str(self.root),mode='read-only')
        self.assertTrue(r['ok']);self.assertIn('math',r['response']);self.infer.assert_not_called()

class ImportTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.root=Path(t.name)
        (self.root/'a.py').write_text('import b\nfrom . import sibling\nfrom pathlib import Path\nPath("unexpected.txt").write_text("no")\n',encoding='utf-8')
        (self.root/'b.py').write_text('from a import x\n',encoding='utf-8')
    def test_selected_imports_only_no_execution(self):
        before={x.name:x.read_bytes() for x in self.root.iterdir()}
        r=inspect_selected_imports(self.root,['a.py','b.py'])
        self.assertIn('candidat în selecție: b.py',r);self.assertIn('candidat în selecție: a.py',r)
        self.assertIn('nerezolvat în selecție',r);self.assertIn('SHA-256',r)
        self.assertEqual(before,{x.name:x.read_bytes() for x in self.root.iterdir()})
    def test_reject_outside_and_duplicate(self):
        for paths in (['../a.py'],[str(self.root/'a.py')],['a.py','a.py'],['missing.py'],['a.py']*9,'a.py'):
            with self.subTest(paths=paths),self.assertRaises(ValueError):inspect_selected_imports(self.root,paths)
    def test_reject_invalid_or_large_source(self):
        (self.root/'bad.py').write_text('def broken(')
        (self.root/'big.py').write_bytes(b'#'+b'x'*65536)
        for name in ('bad.py','big.py'):
            with self.assertRaises(ValueError):inspect_selected_imports(self.root,[name])
    def test_reject_symbolic_link(self):
        try:(self.root/'alias.py').symlink_to(self.root/'a.py')
        except OSError:self.skipTest('symlink unavailable')
        with self.assertRaises(ValueError):inspect_selected_imports(self.root,['alias.py'])

if __name__=='__main__':unittest.main()
