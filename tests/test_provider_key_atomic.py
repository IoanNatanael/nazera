"""Synthetic POSIX provider-key transaction tests; no credential/native/network use."""
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import external_providers as xp
import security_state as host
from storage_fixtures import isolated_storage


class ProviderKeyAtomic(unittest.TestCase):
    def setUp(self):
        if xp.os.name=='nt':self.skipTest('POSIX session-only qualification')
        directory=self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(isolated_storage(directory))
        self.enterContext(patch.object(xp,'SESSION',{}))
        self.enterContext(patch.object(xp,'_UNCERTAIN_PROVIDER_KEYS',set(),create=True))
        self.enterContext(patch.object(xp,'build_opener',side_effect=AssertionError('transport forbidden')))
        self.p='nvidia';self.m='synthetic/model';self.old='dummy-old';self.new='dummy-new'
        self.setup_model()

    def setup_model(self):
        xp.configure(self.p,self.old,confirmed=True)
        row={'id':self.m,'architecture':{'input_modalities':['text'],'output_modalities':['text']},'pricing':{'prompt':'0','completion':'0','request':'0'}}
        with patch.object(xp,'request',return_value={'data':[row]}):xp._discover_impl(self.p)
        xp.authorize(self.p,self.m,True,{'rpd':10})

    def snapshot(self):
        with xp.db() as c:
            x=xp.read(c,self.p)
            if self.p in xp._UNCERTAIN_PROVIDER_KEYS:
                with self.assertRaisesRegex(ValueError,'configuration uncertain'):xp.secret(self.p,x)
                self.assertNotIn(self.p,xp.SESSION)
                key=''
            else:key=xp.secret(self.p,x)
            return x['confirmed'],x['models'][self.m]['enabled'],key,x['safety_calls']

    def assert_denied(self):
        with self.assertRaisesRegex(ValueError,'Model neautorizat|configuration uncertain'):
            xp.reserve(self.p,self.m,'synthetic',1)

    def test_successful_rotation_publishes_only_after_positive_close(self):
        before=self.snapshot();self.assertEqual(before,(True,True,self.old,300))
        original=host.HostConnection.close;observed=[]
        with xp.db() as c:previous=xp.read(c,self.p)
        def close(conn):
            observed.append(xp.SESSION.get(self.p))
            if len(observed)==1:
                with self.assertRaisesRegex(ValueError,'configuration uncertain'):xp.secret(self.p,previous)
            return original(conn)
        with patch.object(host.HostConnection,'close',close):
            xp.configure(self.p,self.new,confirmed=True,safety_calls=50)
        self.assertEqual(observed[0],self.old) # closing rotation transaction, not status read
        self.assertEqual(self.snapshot(),(True,False,self.new,50));self.assert_denied()
        xp.authorize(self.p,self.m,True,{'rpd':10});self.assertTrue(xp.reserve(self.p,self.m,'synthetic',1)['_reservation_id'])

    def test_rejected_safety_rotation_preserves_old_state(self):
        before=self.snapshot()
        with self.assertRaises(ValueError):xp.configure(self.p,self.new,confirmed=True,safety_calls=0)
        self.assertEqual(self.snapshot(),before)
        # The previous identity is still authorized, not the rejected identity.
        self.assertTrue(xp.reserve(self.p,self.m,'synthetic',1)['_reservation_id'])

    def test_rejected_shared_shape_preserves_old_state(self):
        before=self.snapshot()
        with self.assertRaises(ValueError):xp.configure(self.p,self.new,confirmed=True,shared=[])
        self.assertEqual(self.snapshot(),before)

    def test_rejected_shared_positive_quota_preserves_old_state(self):
        self.p='openrouter';self.m='synthetic/model:free';self.setup_model()
        before=self.snapshot_without_safety()
        with self.assertRaises(ValueError):xp.configure(self.p,self.new,confirmed=True,shared={'rpm':0,'rpd':1})
        self.assertEqual(self.snapshot_without_safety(),before)

    def snapshot_without_safety(self):
        with xp.db() as c:
            x=xp.read(c,self.p);return x['confirmed'],x['models'][self.m]['enabled'],xp.secret(self.p,x),x['shared']

    def test_commit_failure_rolls_back_but_revokes_volatile_key(self):
        original=host.HostConnection.commit;observed=[]
        def commit(conn):
            observed.append(xp.SESSION.get(self.p))
            if len(observed)==2:raise OSError('synthetic config commit failure')
            return original(conn)
        with patch.object(host.HostConnection,'commit',commit):
            with self.assertRaises(OSError):xp.configure(self.p,self.new,confirmed=True,safety_calls=50)
        self.assertEqual(observed,[self.old,self.old]);self.assertEqual(self.snapshot(),(True,True,'',300))
        self.assertFalse(xp.status(self.p)['configured']);self.assert_denied()

    def test_positive_commit_but_close_failure_is_not_published(self):
        original=host.HostConnection.close;observed=[]
        def close(conn):
            observed.append(xp.SESSION.get(self.p));original(conn)
            if len(observed)==1:raise OSError('synthetic lost close confirmation')
        with patch.object(host.HostConnection,'close',close):
            with self.assertRaises(OSError):xp.configure(self.p,self.new,confirmed=True,safety_calls=50)
        self.assertEqual(observed,[self.old]);self.assertEqual(self.snapshot(),(True,False,'',50))
        self.assertFalse(xp.status(self.p)['configured']);self.assert_denied()

    def test_write_fault_does_not_publish(self):
        with patch.object(xp,'write',side_effect=OSError('synthetic write failure')):
            with self.assertRaises(OSError):xp.configure(self.p,self.new,confirmed=True,safety_calls=50)
        self.assertIn(self.p,xp._UNCERTAIN_PROVIDER_KEYS)
        self.assertEqual(self.snapshot(),(True,True,'',300));self.assert_denied()

    def test_post_commit_key_publication_error_is_fail_closed(self):
        owner=self
        class LostPublication(dict):
            def __setitem__(self,p,key):
                super().__setitem__(p,key)
                if p==owner.p and key==owner.new:raise OSError('synthetic lost publication confirmation')
        xp.SESSION=LostPublication(xp.SESSION)
        with self.assertRaises(OSError):xp.configure(self.p,self.new,confirmed=True,safety_calls=50)
        self.assertEqual(self.snapshot(),(True,False,'',50));self.assert_denied()

    def fail_commit(self,fn):
        original=host.HostConnection.commit;observed=[]
        def commit(conn):
            observed.append(True)
            if len(observed)==2:raise OSError('synthetic config commit failure')
            return original(conn)
        with patch.object(host.HostConnection,'commit',commit):
            with self.assertRaises(OSError):fn()
        self.assertEqual(observed,[True,True]);self.assertIn(self.p,xp._UNCERTAIN_PROVIDER_KEYS)

    def lose_close(self,fn):
        original=host.HostConnection.close;observed=[]
        def close(conn):
            observed.append(True);original(conn)
            if len(observed)==1:raise OSError('synthetic lost close confirmation')
        with patch.object(host.HostConnection,'close',close):
            with self.assertRaises(OSError):fn()
        self.assertEqual(observed,[True]);self.assertIn(self.p,xp._UNCERTAIN_PROVIDER_KEYS)

    def test_explicit_recovery_requires_key_or_positive_forget(self):
        self.fail_commit(lambda:xp.configure(self.p,self.new,confirmed=True,safety_calls=50))
        with self.assertRaisesRegex(ValueError,'configuration uncertain'):
            xp.configure(self.p,confirmed=True,safety_calls=50)
        with self.assertRaises(ValueError):xp.configure(self.p,self.new,confirmed=True,safety_calls=0)
        xp.set_nvidia_safety(40)
        self.assertIn(self.p,xp._UNCERTAIN_PROVIDER_KEYS);self.assert_denied()
        xp.configure(self.p,self.new,confirmed=True,safety_calls=30)
        self.assertNotIn(self.p,xp._UNCERTAIN_PROVIDER_KEYS)
        self.assertEqual(self.snapshot(),(True,False,self.new,30));self.assert_denied()

    def setup_mock_windows(self):
        self.enterContext(patch.object(xp,'os',SimpleNamespace(name='nt')))
        def dpapi(value,decrypt=False):
            if decrypt:
                if not value.startswith(b'mock:'):raise ValueError('synthetic DPAPI')
                return value[5:]
            return b'mock:'+value
        fake=self.enterContext(patch.object(xp.credentials,'_dpapi',create=True,side_effect=dpapi))
        xp.configure(self.p,self.old,confirmed=True)
        xp.authorize(self.p,self.m,True,{'rpd':10})
        self.assertNotIn(self.p,xp.SESSION)
        self.assertEqual(self.snapshot(),(True,True,self.old,300))
        return fake

    def test_windows_rolled_back_key_cannot_bypass_fence(self):
        fake=self.setup_mock_windows()
        with xp.db() as c:prior=xp.read(c,self.p)
        self.fail_commit(lambda:xp.configure(self.p,self.new,confirmed=True,safety_calls=50))
        with xp.db() as c:current=xp.read(c,self.p)
        self.assertEqual(current,prior) # existing atomic Windows row retained old key and flags
        fake.reset_mock()
        self.assertEqual(self.snapshot(),(True,True,'',300));self.assert_denied()
        self.assertFalse(xp.status(self.p)['configured'])
        with self.assertRaisesRegex(ValueError,'configuration uncertain'):
            xp._request_impl(self.p,current,'/models') # request construction never reached
        self.assertFalse(fake.called)
        with self.assertRaisesRegex(ValueError,'configuration uncertain'):
            xp.configure(self.p,confirmed=True,safety_calls=50)
        xp.forget(self.p)
        self.assertNotIn(self.p,xp._UNCERTAIN_PROVIDER_KEYS)
        self.assertEqual(self.snapshot(),(False,False,'',300));self.assertFalse(fake.called)

    def test_windows_positive_commit_lost_close_requires_reentry(self):
        fake=self.setup_mock_windows()
        with xp.db() as c:prior=xp.read(c,self.p)
        self.lose_close(lambda:xp.configure(self.p,self.new,confirmed=True,safety_calls=50))
        with xp.db() as c:current=xp.read(c,self.p)
        self.assertNotEqual(current['encrypted_key'],prior['encrypted_key'])
        fake.reset_mock();self.assertEqual(self.snapshot(),(True,False,'',50));self.assertFalse(fake.called)
        self.assert_denied()
        xp.configure(self.p,self.new,confirmed=True,safety_calls=50)
        self.assertNotIn(self.p,xp._UNCERTAIN_PROVIDER_KEYS)
        self.assertEqual(self.snapshot(),(True,False,self.new,50));self.assert_denied()

    def test_windows_clean_validation_failure_preserves_prior_key(self):
        fake=self.setup_mock_windows();fake.reset_mock();before=self.snapshot()
        with self.assertRaises(ValueError):xp.configure(self.p,self.new,confirmed=True,safety_calls=0)
        self.assertNotIn(self.p,xp._UNCERTAIN_PROVIDER_KEYS)
        self.assertEqual(self.snapshot(),before)
        self.assertTrue(all(call.kwargs.get('decrypt') for call in fake.call_args_list))

    def test_forget_failure_retains_fence_and_requires_explicit_completion(self):
        fake=self.setup_mock_windows()
        self.fail_commit(lambda:xp.forget(self.p))
        fake.reset_mock();self.assertEqual(self.snapshot(),(True,True,'',300));self.assertFalse(fake.called)
        self.lose_close(lambda:xp.forget(self.p))
        self.assertEqual(self.snapshot(),(False,False,'',300));self.assertFalse(fake.called)
        xp.forget(self.p)
        self.assertNotIn(self.p,xp._UNCERTAIN_PROVIDER_KEYS)
        self.assertEqual(self.snapshot(),(False,False,'',300));self.assertFalse(fake.called)

    def setup_cloudflare(self):
        self.p='cloudflare';self.m='@cf/example/model';self.account='a'*32;self.changed='b'*32
        xp.configure(self.p,self.old,account=self.account,confirmed=True)
        with patch.object(xp,'request',return_value={'success':True,'result':[{'name':self.m,'task':{'name':'Text Generation'}}]}):
            xp._discover_impl(self.p)
        xp.authorize(self.p,self.m,True,{},10000)
        with xp.db() as c:
            c.execute('BEGIN IMMEDIATE');c.execute('INSERT INTO telemetry(provider,model,payload) VALUES(?,?,?)',(self.p,self.m,'{}'))

    def account_snapshot(self):
        with xp.db() as c:
            x=xp.read(c,self.p);count=c.execute('SELECT COUNT(*) FROM telemetry WHERE provider=?',(self.p,)).fetchone()[0]
            return x['account'],x['models'][self.m]['enabled'],count

    def test_cloudflare_account_change_revokes_old_authorization_without_new_key(self):
        self.setup_cloudflare()
        self.assertEqual(self.account_snapshot(),(self.account,True,1))
        xp.configure(self.p,account=self.account,confirmed=True)
        self.assertEqual(self.account_snapshot(),(self.account,True,1))
        xp.configure(self.p,account=self.changed,confirmed=True)
        self.assertEqual(self.account_snapshot(),(self.changed,False,0))
        self.assertEqual(xp.SESSION[self.p],self.old)
        self.assertNotIn(self.p,xp._UNCERTAIN_PROVIDER_KEYS);self.assert_denied()

    def test_cloudflare_rejected_account_change_preserves_clean_state(self):
        self.setup_cloudflare()
        with self.assertRaises(ValueError):xp.configure(self.p,account=self.changed,confirmed=True,shared={'neurons':0})
        self.assertEqual(self.account_snapshot(),(self.account,True,1))
        self.assertEqual(xp.SESSION[self.p],self.old)
        self.assertNotIn(self.p,xp._UNCERTAIN_PROVIDER_KEYS)

    def test_cloudflare_uncertain_account_change_does_not_inherit_secret(self):
        self.setup_cloudflare()
        self.fail_commit(lambda:xp.configure(self.p,account=self.changed,confirmed=True))
        self.assertEqual(self.account_snapshot(),(self.account,True,1))
        self.assertNotIn(self.p,xp.SESSION);self.assert_denied()
        with self.assertRaisesRegex(ValueError,'configuration uncertain'):
            xp.configure(self.p,account=self.changed,confirmed=True)
        xp.configure(self.p,self.old,account=self.changed,confirmed=True)
        self.assertEqual(self.account_snapshot(),(self.changed,False,0));self.assert_denied()

    def test_rotation_readback_failure_reinstates_fence(self):
        with patch.object(xp,'status',side_effect=OSError('synthetic unavailable readback')):
            with self.assertRaises(OSError):xp.configure(self.p,self.new,confirmed=True,safety_calls=50)
        self.assertIn(self.p,xp._UNCERTAIN_PROVIDER_KEYS)
        self.assertEqual(self.snapshot(),(True,False,'',50));self.assert_denied()

    def test_forget_readback_failure_reinstates_fence(self):
        with patch.object(xp,'status',side_effect=OSError('synthetic unavailable readback')):
            with self.assertRaises(OSError):xp.forget(self.p)
        self.assertIn(self.p,xp._UNCERTAIN_PROVIDER_KEYS)
        self.assertEqual(self.snapshot(),(False,False,'',300));self.assert_denied()
        xp.forget(self.p);self.assertNotIn(self.p,xp._UNCERTAIN_PROVIDER_KEYS)

    def test_actual_export_boundary_fails_closed_in_uncertain_registry(self):
        import os, sys
        import export_guard as guard
        from types import ModuleType
        self.fail_commit(lambda:xp.configure(self.p,self.new,confirmed=True,safety_calls=50))
        fake_gemini=ModuleType('gemini_api');fake_gemini.KEY=''
        # Only isolated fixture root, no ambient key/environment access.
        environment={'RSA_DATA':os.environ['RSA_DATA']}
        with patch.dict(os.environ,environment,clear=True),patch.dict(sys.modules,{'gemini_api':fake_gemini}),patch.object(guard,'_SESSION_SECRETS',set()):
            with self.assertRaisesRegex(ValueError,'configuration uncertain'):guard.known_secrets()
            self.assertFalse(guard.permitted(b'harmless synthetic report'))
            xp.configure(self.p,self.new,confirmed=True)
            self.assertTrue(guard.permitted(b'harmless synthetic report'))
            self.assertFalse(guard.permitted(self.new.encode()))

    def test_exact_row_readback_mismatch_never_publishes(self):
        with patch.object(xp,'write',return_value=None):
            with self.assertRaisesRegex(ValueError,'readback unconfirmed'):
                xp.configure(self.p,self.new,confirmed=True,safety_calls=50)
        self.assertIn(self.p,xp._UNCERTAIN_PROVIDER_KEYS)
        self.assertEqual(self.snapshot(),(True,True,'',300));self.assert_denied()

    def test_readback_close_failure_never_publishes(self):
        original=host.HostConnection.close;observed=[]
        def close(conn):
            observed.append(xp.SESSION.get(self.p));original(conn)
            if len(observed)==2:raise OSError('synthetic lost readback close confirmation')
        with patch.object(host.HostConnection,'close',close):
            with self.assertRaises(OSError):xp.configure(self.p,self.new,confirmed=True,safety_calls=50)
        self.assertEqual(observed,[self.old,self.old]);self.assertIn(self.p,xp._UNCERTAIN_PROVIDER_KEYS)
        self.assertEqual(self.snapshot(),(True,False,'',50));self.assert_denied()
