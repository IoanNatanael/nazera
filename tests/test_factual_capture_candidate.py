import unittest
from dataclasses import replace
from factual_record_codec import decode
from factual_capture_candidate import SourceSnapshot, capture

class CaptureTests(unittest.TestCase):
    def setUp(self):
        self.literal = 'vreau mașină roșie cu jante aurii'
        self.source = SourceSnapshot('a'*32, 1, 'personal', 'user', '🚗 '+self.literal+'!')

    def run_capture(self, source=None, **changes):
        source = self.source if source is None else source
        args = dict(source_message_id=self.source.message_id, revision=1,
                    scope='personal', start=2, end=2+len(self.literal),
                    value=self.literal, kind='pin', importance=10,
                    mode='operator_pin', enabled=True, stop=False, timestamp=100)
        args.update(changes)
        return capture(source, **args)

    def held(self, result, status):
        self.assertEqual(result.status, status)
        self.assertIsNone(result.canonical)
        self.assertIs(result.operational_authority, False)

    def test_pin(self):
        result = self.run_capture()
        self.assertEqual(result.status, 'CANDIDATE_ONLY')
        r = decode(result.canonical)
        self.assertEqual((r.value,r.kind,r.importance,r.provenance),
                         (self.literal,'pin',10,'USER_REPORTED'))
        self.assertFalse(result.operational_authority)
        self.assertFalse(r.operational_authority)

    def test_automatic(self):
        r = decode(self.run_capture(mode='automatic',kind='preference',importance=6).canonical)
        self.assertEqual(r.provenance,'INFERRED_CANDIDATE')
        self.assertEqual(r.value,self.literal)
        self.held(self.run_capture(mode='automatic'),'HOLD_MODE')

    def test_correction(self):
        value = 'vreau mașină albastră'
        current = replace(self.source,revision=2,text=value)
        self.held(self.run_capture(current),'HOLD_SOURCE')
        r = decode(self.run_capture(current,revision=2,start=0,end=len(value),value=value).canonical)
        self.assertEqual((r.revision,r.value),(2,value))

    def test_unicode_span(self):
        self.held(self.run_capture(start=3),'HOLD_SPAN')
        self.held(self.run_capture(value='am mașină roșie cu jante aurii'),'HOLD_SPAN')
        self.held(self.run_capture(start=True),'HOLD_SPAN')
        self.held(self.run_capture(end=999),'HOLD_SPAN')
        text='e\u0301 🚗'
        r=decode(self.run_capture(replace(self.source,text=text),start=0,end=2,value=text[:2]).canonical)
        self.assertEqual(r.value,'e\u0301')

    def test_scope_and_source(self):
        project='project:'+'b'*32
        current=replace(self.source,scope=project)
        self.held(self.run_capture(current),'HOLD_SCOPE')
        self.assertEqual(decode(self.run_capture(current,scope=project).canonical).scope,project)
        self.held(self.run_capture(current,scope='project:'+'c'*32),'HOLD_SCOPE')
        self.held(self.run_capture(replace(self.source,role='assistant')),'HOLD_SOURCE')
        self.held(self.run_capture(source_message_id='b'*32),'HOLD_SOURCE')
        self.held(self.run_capture(revision=True),'HOLD_SOURCE')

    def test_off_stop(self):
        self.held(self.run_capture(enabled=False),'HOLD_DISABLED')
        self.held(self.run_capture(enabled=1),'HOLD_DISABLED')
        self.held(self.run_capture(stop=True,enabled=False),'HOLD_STOP')
        self.held(self.run_capture(stop=0),'HOLD_STOP')

    def test_secret_and_limits(self):
        self.held(self.run_capture(replace(self.source,text=self.source.text+' SYNTHETIC_KNOWN_SECRET')),'HOLD_SECRET')
        self.held(self.run_capture(replace(self.source,text='x'*16385)),'HOLD_LIMIT')
        value='ș'*513
        self.held(self.run_capture(replace(self.source,text=value),start=0,end=len(value),value=value),'HOLD_INVALID')
        self.held(self.run_capture(replace(self.source,text='\ud800')),'HOLD_INVALID')

    def test_invalid_proposal(self):
        self.held(self.run_capture(kind='preference',importance=6),'HOLD_MODE')
        self.held(self.run_capture(mode='automatic',kind='noise',importance=0),'HOLD_INVALID')
        self.held(self.run_capture(timestamp=True),'HOLD_INVALID')
        self.held(self.run_capture(expiry=100),'HOLD_INVALID')
