import io
import json
from pathlib import Path
import tempfile
import unittest
from nexus_chat_continuity import build_resume_context, is_resume_request, operation_stats, progress_label
from nexus_local_agent import run_ollama_local_agent


def row(role, content):
    return {'role': role, 'content': content}

class FakeOllama:
    def __init__(self, actions):
        self.actions = iter(actions)
        self.requests = []
    def open(self, request, timeout=0):
        self.requests.append(json.loads(request.data))
        return io.BytesIO(json.dumps({'message': {'content': json.dumps(next(self.actions))}}).encode())

class TestContinuity(unittest.TestCase):
    def test_exact_resume_requests(self):
        for text in ['continuă', 'Continuă de unde ai rămas!', 'te rog continua', 'resume']:
            self.assertTrue(is_resume_request(text))
        for text in ['continuă modificarea fișierului X', 'Ce înseamnă continuă?', '']:
            self.assertFalse(is_resume_request(text))

    def test_counter_not_message_count(self):
        events = [row('thought','plan'), row('tool','Pas 2: read_file x'), row('obs','x'), row('thought','next'), row('tool','Pas 3: read_file missing'), row('obs','Fișier inexistent: missing'), row('tool','Pas 5: write_file y')]
        stats = operation_stats(events)
        self.assertEqual(stats, {'started':3,'observed':2,'failed':1,'unconfirmed':1})
        self.assertIn('Pas model 5/50', progress_label(5,50,stats))
        self.assertIn('2/3', progress_label(5,50,stats))

    def test_chained_resume_retains_original_task(self):
        events=[row('user','Old unrelated task'),row('obs','ignoreme'),row('user','Find original bug'),row('thought','private thought'),row('tool','Pas 1: read_file main.py'),row('obs','bug marker'),row('system','Stopped'),row('user','continua'),row('tool','Pas 1: read_file helper.py'),row('obs','helper marker'),row('user','continuă')]
        ctx=build_resume_context(events,'continuă')
        for marker in ['Find original bug','bug marker','helper marker','main.py','helper.py','Stopped']:
            self.assertIn(marker,ctx)
        for marker in ['Old unrelated task','ignoreme','private thought']:
            self.assertNotIn(marker,ctx)
        self.assertIn('read-only',ctx)

    def test_no_task_no_recovery(self):
        self.assertIsNone(build_resume_context([row('user','continua')],'continua'))
        self.assertIsNone(build_resume_context([row('obs','old')],'continua'))

    def test_context_is_bounded_and_redacted(self):
        events=[row('user','Find bug')]+[row('tool','read X'),row('obs','SECRET '+ 'A'*12000)]*30+[row('user','continua')]
        ctx=build_resume_context(events,'continua',redact=lambda s:s.replace('SECRET','[redacted]'))
        self.assertLessEqual(len(ctx),10500)
        self.assertNotIn('SECRET',ctx)
        self.assertIn('[redacted]',ctx)

    def test_journal_recovers_after_store_reopen(self):
        from nexus_orchestrator import OrchestratorStore
        with tempfile.TemporaryDirectory() as tmp:
            store = OrchestratorStore(tmp)
            mid = store.create_local_chat('agent', 'test-model', workspace=tmp, sandbox='read-only')
            for role, content in [('user','Find issue'),('tool','Pas 1: read_file app.py'),('obs','persisted observation'),('system','Stopped')]:
                store.add_chat_msg(mid,role,content)
            store.close()
            store=OrchestratorStore(tmp)
            try:
                store.add_chat_msg(mid,'user','continua')
                ctx=build_resume_context(store.get_chat(mid,limit=1000),'continua')
                self.assertIn('persisted observation',ctx)
                self.assertIn('Find issue',ctx)
            finally:
                store.close()

    def test_resume_disallows_writes_even_when_full_pc_requested(self):
        with tempfile.TemporaryDirectory() as tmp:
            action={'tool':'write_file','path':'not-created.txt','content':'no'}
            fake=FakeOllama([action]*3)
            result=run_ollama_local_agent('Continue review',workspace=tmp,sandbox='full-pc',continuity_review=True,max_steps=5,opener=fake)
            self.assertFalse(result['ok'])
            self.assertFalse(Path(tmp,'not-created.txt').exists())
            self.assertNotIn('write_file',fake.requests[0]['format']['properties']['tool']['enum'])
            self.assertNotIn('run_shell',fake.requests[0]['format']['properties']['tool']['enum'])

    def test_resume_can_read_workspace_and_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp,'source.txt').write_text('one\ntwo\nthree')
            events=[]
            fake=FakeOllama([{'tool':'read_file','path':'source.txt','start_line':2,'end_line':2},{'tool':'done','summary':'two','status':'COMPLETED'}])
            result=run_ollama_local_agent('Continue review',workspace=tmp,continuity_review=True,max_steps=3,opener=fake,on_trace=lambda r,c:events.append(row(r,c)))
            self.assertTrue(result['ok'],result)
            self.assertEqual(operation_stats(events)['observed'],1)
            self.assertIn('linii 2–2',next(x['content'] for x in events if x['role']=='tool'))

    def test_resume_cannot_read_outside_workspace(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp,'work');root.mkdir();Path(tmp,'outside.txt').write_text('outside marker')
            fake=FakeOllama([{'tool':'read_file','path':'../outside.txt'},{'tool':'done','summary':'Blocked','status':'BLOCKED'}])
            result=run_ollama_local_agent('Continue review',workspace=str(root),sandbox='full-pc',continuity_review=True,max_steps=3,opener=fake)
            self.assertFalse(result['ok'])
            self.assertNotIn('outside marker',json.dumps(fake.requests))

if __name__=='__main__': unittest.main()
