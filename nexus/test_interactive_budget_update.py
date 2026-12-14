"""Offline regression tests for the manual chat update. No live Ollama or shell execution."""
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from nexus_local_agent import interactive_step_budget, run_ollama_local_agent


class FakeOllama:
    def __init__(self, actions):
        self.actions = iter(actions)
        self.requests = []

    def open(self, request, timeout=0):
        self.requests.append(json.loads(request.data))
        action = next(self.actions)
        return io.BytesIO(json.dumps({'message': {'content': json.dumps(action)}}).encode())


class TestInteractiveBudget(unittest.TestCase):
    def test_budget_mapping_and_default_automation_unchanged(self):
        self.assertEqual([interactive_step_budget(x) for x in ('off','low','medium','high')], [10,15,30,50])
        import inspect
        self.assertEqual(inspect.signature(run_ollama_local_agent).parameters['max_steps'].default, 15)

    def test_high_full_pc_keeps_write_and_allows_more_workspace_reads(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for i in range(20):
                (root / f'part{i}.txt').write_text(f'probe {i}')
            acts = [{'tool':'read_file', 'path':f'part{i}.txt'} for i in range(20)]
            acts += [{'tool':'write_file','path':'result.txt','content':'local result'}, {'tool':'done','summary':'Local result saved','status':'COMPLETED'}]
            fake = FakeOllama(acts)
            result = run_ollama_local_agent('Test local files', workspace=tmp, sandbox='full-pc', reasoning='high', max_steps=50, opener=fake)
            self.assertTrue(result['ok'], result)
            self.assertEqual(len(result['completed_steps']),21)
            self.assertEqual((root/'result.txt').read_text(),'local result')
            self.assertIn('22/50', fake.requests[-1]['messages'][0]['content'])

    def test_final_step_only_and_partial_result(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp,'source.txt').write_text('observed marker')
            bad={'tool':'write_file','path':'not-created.txt','content':'x'}
            fake = FakeOllama([{'tool':'read_file','path':'source.txt'},bad,bad,bad])
            result=run_ollama_local_agent('Read only example',workspace=tmp,sandbox='workspace-write',max_steps=2,opener=fake)
            self.assertFalse(result['ok'])
            self.assertEqual(result['state'],'BLOCKED')
            self.assertIn('observed marker',result['response'])
            self.assertFalse(Path(tmp,'not-created.txt').exists())
            self.assertEqual(fake.requests[-1]['format']['properties']['tool']['enum'],['done'])

    def test_last_step_success_with_explicit_status(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp,'source.txt').write_text('marker')
            fake = FakeOllama([{'tool':'read_file','path':'source.txt'},{'tool':'done','summary':'marker','status':'COMPLETED'}])
            result=run_ollama_local_agent('Read marker',workspace=tmp,max_steps=2,opener=fake,require_evidence=True)
            self.assertTrue(result['ok'],result)

    def test_extended_budget_does_not_increase_effectful_call_ceiling(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake=FakeOllama([{'tool':'write_file','path':f'probe{i}.txt','content':'x'} for i in range(15)])
            result=run_ollama_local_agent('Bounded local write test',workspace=tmp,sandbox='full-pc',max_steps=50,opener=fake)
            self.assertFalse(result['ok'])
            self.assertEqual(len(list(Path(tmp).glob('probe*.txt'))),14)
            self.assertIn('Bugetul operațiilor',result['error'])

    def test_vision_payload_is_attached_to_current_user_message(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake=FakeOllama([{'tool':'done','summary':'Test','status':'COMPLETED'}])
            result=run_ollama_local_agent('Inspect attached image',workspace=tmp,max_steps=3,opener=fake,images=['ZmFrZQ=='])
            self.assertTrue(result['ok'])
            self.assertEqual(fake.requests[0]['messages'][1]['images'],['ZmFrZQ=='])

    def test_evidence_requirement_cannot_be_bypassed_by_second_done(self):
        with tempfile.TemporaryDirectory() as tmp:
            done={'tool':'done','summary':'Claim without evidence','status':'COMPLETED'}
            fake=FakeOllama([done,done])
            result=run_ollama_local_agent('Inspect source',workspace=tmp,max_steps=5,opener=fake,require_evidence=True)
            self.assertFalse(result['ok'])
            self.assertIn('fără dovezi',result['error'])

if __name__ == '__main__':
    unittest.main()
