"""No external calls. Synthetic Coordinator over loopback only."""
import json
import unittest
from unittest.mock import patch
import nexus_engineering as eng
from test_report_reconciliation import ReceiptTests as _base

class EngineeringTests(unittest.TestCase):
    setUp=_base.setUp
    post=_base.post
    response=_base.response

    def init(self):
        self.store.add_missions([dict(id='NX-DEMO',agent='OPENCODE',scope='LOCAL_AND_GIT',prompt='Inspect demo')],auto_approve=True)
        self.assertEqual(self.store.get('NX-DEMO')['state'],'PENDING_APPROVAL')
        self.assertEqual(self.store.approve_all(),0)
        with self.assertRaises(ValueError):self.store.approve('NX-DEMO')
        (self.root/'demo.py').write_text('before')
        return eng.authorize(self.store,'NX-DEMO',root=self.root,read=['demo.py'],write=['demo.py'],
            criteria='inspect',restrictions='no network',remaining=100,reserve=10,
            public_files_confirmed=True,free_confirmed=True)

    def test_change_blocked(self):
        self.init()
        (self.root/'demo.py').write_text('after')
        with patch.object(eng,'run') as call:
            self.ap.step_once()
            call.assert_not_called()
        self.assertEqual(self.store.get('NX-DEMO')['state'],'BLOCKED')

    def test_paths(self):
        for name in ('../escape','C:/x','a/.git/x','a/../x','CON','file:stream'):
            with self.assertRaises(ValueError):eng.checked(name)

    def test_verified_resume(self):
        spec=self.init()
        def fake(*args,job,cancel):
            folder=job['folder']
            folder.mkdir()
            check=json.dumps({'demo.py':eng.encode(b'progress')}).encode()
            (folder/'checkpoint.json').write_bytes(check)
            self.digest=eng.sha(check)
            rows=[dict(checkpoint=self.digest),dict(t=20,total_calls=2)]
            (folder/'audit.jsonl').write_text('\n'.join(map(json.dumps,rows)))
            return False
        with patch.object(eng,'LAB',self.root),patch.object(eng,'run',side_effect=fake):
            self.ap.step_once()
            self.assertEqual(self.store.get('NX-DEMO')['state'],'UNCERTAIN')
            with self.assertRaises(ValueError):self.store.approve('NX-DEMO')
            with self.assertRaises(ValueError):
                eng.resume_reviewed(self.store,'NX-DEMO',checkpoint_sha256='wrong',completed_and_next='done')
            eng.resume_reviewed(self.store,'NX-DEMO',checkpoint_sha256=self.digest,completed_and_next='only test')
            with patch.object(eng,'run',return_value=False) as runner:
                self.ap.step_once()
                job=runner.call_args.kwargs['job']
                self.assertEqual(job['source']['demo.py'],eng.encode(b'progress'))
                self.assertEqual(job['key'],spec['key'])
                self.assertLess(job['seconds'],spec['seconds'])

    def test_receipt(self):
        self.init()
        self.store.mark_dispatched('NX-DEMO')
        self.store.record_result('NX-DEMO','public synthetic result')
        self.ap.step_once()
        r=self.ap.pending_report
        self.assertFalse(self.ap.ack_report(r['id']))
        self.assertTrue(self.store.claim_send_intent(r['id'],self.coord))
        self.assertFalse(self.response(r,'{"missions":[]}',historical=False,conversation_url=self.worker)['ok'])
        self.assertFalse(self.ap.ack_report(r['id']))
        self.assertTrue(self.response(r,'{"missions":[]}',historical=False)['ok'])
        self.assertTrue(self.ap.ack_report(r['id']))
        self.assertTrue(self.ap.ack_report(r['id']))
        self.assertEqual(self.store.get('NX-DEMO')['state'],'REPORTED')
        self.assertEqual(self.store.get('NX-DEMO')['attempts'],1)
del _base
