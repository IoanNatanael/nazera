import json, tempfile, unittest, os
from pathlib import Path
from unittest.mock import patch
import credentials as c
import gemini_api as g


class CredentialTests(unittest.TestCase):
    def test_roundtrip_and_forget(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'settings'/'gemini.json'
            def fake_dpapi(data, decrypt=False):
                # Simulated DPAPI, intentionally not a real encryption test.
                return bytes(b ^ 0xA7 for b in data)
            with patch.object(c,'location',return_value=p),patch.object(c,'_dpapi',side_effect=fake_dpapi):
                key='fake-private-key'
                self.assertTrue(c.save(key,'gemma-4-31b-it',['gemma-4-31b-it','gemini-4-hydrogen']))
                self.assertNotIn(key,p.read_text())
                self.assertEqual(c.load(),(key,'gemma-4-31b-it',['gemini-4-hydrogen','gemma-4-31b-it']))
                c.forget();self.assertIsNone(c.load())

    def test_restore_and_no_secret_in_status(self):
        with patch.object(c,'load',return_value=('fake-secret','gemma-4-31b-it',['gemma-4-31b-it'])),patch.multiple(g,KEY='',MODEL='gemini-4-hydrogen',FREE=False,ENABLED=set(),PERSISTED=False,STORAGE_WARNING='',VERIFIED=set(),TESTED=False):
            g.restore();s=g.status();self.assertTrue(s['configured']);self.assertTrue(s['persisted']);self.assertEqual(s['enabled'],['gemma-4-31b-it']);self.assertNotIn('fake-secret',json.dumps(s));self.assertFalse(s['tested'])

    def test_config_preserves_key_with_blank_input(self):
        with patch.object(c,'save',return_value=True) as save,patch.multiple(g,KEY='fake-existing',MODEL='gemini-4-hydrogen',FREE=True,ENABLED={'gemini-4-hydrogen'},PERSISTED=True,STORAGE_WARNING='',VERIFIED=set(),TESTED=False):
            s=g.configure('','gemma-4-31b-it',['gemma-4-31b-it'],True);save.assert_called_once_with('fake-existing','gemma-4-31b-it',['gemma-4-31b-it']);self.assertTrue(s['configured'])

    def test_save_failure_keeps_previous_config(self):
        with patch.object(c,'save',side_effect=OSError('disk')),patch.multiple(g,KEY='old',MODEL='gemini-4-hydrogen',FREE=True,ENABLED={'gemini-4-hydrogen'},PERSISTED=True):
            with self.assertRaises(RuntimeError):g.configure('new','gemma-4-31b-it',['gemma-4-31b-it'],True)
            self.assertEqual(g.KEY,'old');self.assertEqual(g.MODEL,'gemini-4-hydrogen')

    def test_corrupt_storage_warns(self):
        with patch.object(c,'load',side_effect=ValueError('bad')),patch.multiple(g,KEY='',FREE=False,PERSISTED=False,STORAGE_WARNING=''):
            g.restore();self.assertFalse(g.status()['configured']);self.assertTrue(g.status()['storage_warning'])

    @unittest.skipUnless(os.name=='nt','Windows DPAPI only')
    def test_real_windows_dpapi(self):
        with tempfile.TemporaryDirectory() as d,patch.object(c,'location',return_value=Path(d)/'gemini.json'):
            c.save('dummy-key','gemma-4-31b-it',['gemma-4-31b-it']);self.assertEqual(c.load()[0],'dummy-key');c.forget()
