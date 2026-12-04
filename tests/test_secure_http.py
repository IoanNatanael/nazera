"""Deterministic transport tests; no Internet or real inference."""
import threading
import tempfile
import unittest
from unittest.mock import patch, Mock
from urllib.request import Request
from storage_fixtures import isolated_storage
import execution_authority as auth
import secure_http as net
from security_control import SecurityDenied

class FencedTransportTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(isolated_storage(self.enterContext(tempfile.TemporaryDirectory())))

    def test_revocation_after_connect_prevents_first_write(self):
        fake=Mock();fake.gettimeout.return_value=5
        def effect():
            auth.provider_sink('local','synthetic',{'model':'fixture'})
            c=net._HTTP('127.0.0.1',11434);c._metadata=False
            def connect():
                c.sock=fake
                auth.revoke_mission(auth.current().mission_id)
            with patch.object(c,'connect',side_effect=connect):
                with self.assertRaises(SecurityDenied):
                    c.send(b'synthetic request')
            c.sock=None
        with self.assertRaises(auth.UncertainExecution):
            auth.operator_call('local_model',{'prompt':'synthetic','model':'fixture'},effect,route='local')
        fake.sendall.assert_not_called()

    def test_send_fence_and_second_request_rejected(self):
        fake=Mock();fake.gettimeout.return_value=5
        def effect():
            auth.provider_sink('local','synthetic',{'model':'fixture'})
            c=net._HTTP('127.0.0.1',11434);c._metadata=False;c.sock=fake
            c.send(b'headers');c.send(b'body')
            again=net._HTTP('127.0.0.1',11434);again._metadata=False;again.sock=fake
            with self.assertRaises(SecurityDenied):again.send(b'replay')
            c.sock=None;again.sock=None
            return 'ok'
        self.assertEqual(auth.operator_call('local_model',{'prompt':'synthetic','model':'fixture'},effect,route='local'),'ok')
        self.assertEqual(fake.sendall.call_count,2)

    def test_wrong_host_and_secret_block_before_connect(self):
        def effect():
            auth.provider_sink('local','synthetic',{'model':'fixture'})
            with patch.object(net,'_build_opener') as opener:
                with self.assertRaises(SecurityDenied):
                    net.urlopen(Request('https://example.invalid/',data=b'x'))
                with patch('export_guard.known_secrets',return_value={'fixture-secret'}):
                    with self.assertRaises(SecurityDenied):
                        net.urlopen(Request('http://127.0.0.1:11434/api/chat',data=b'fixture-secret'))
                opener.assert_not_called()
            return 'blocked'
        self.assertEqual(auth.operator_call('local_model',{'prompt':'synthetic','model':'fixture'},effect,route='local'),'blocked')

    def test_wire_payload_and_model_must_match_bound_effect(self):
        import json
        def operation():
            auth.provider_sink('local','synthetic',{'model':'fixture'})
            body={'model':'fixture','messages':[{'role':'user','content':'synthetic'}],
                  'stream':False,'options':{'temperature':.2,'num_ctx':8192,'num_predict':3000}}
            def req(obj):return Request('http://127.0.0.1:11434/api/chat',data=json.dumps(obj).encode())
            self.assertEqual(net._admit(req(body))[1],'POST')
            for changed in ({**body,'model':'other'},{**body,'messages':[{'role':'user','content':'changed'}]},
                            {**body,'options':{'temperature':2}}, {**body,'tools':[]}):
                with self.assertRaises(SecurityDenied):net._admit(req(changed))
            auth.current().effect_payload['settings']['model']='other'
            with self.assertRaises(SecurityDenied):net._admit(req(body))
            return 'ok'
        self.assertEqual(auth.operator_call('local_model',{'prompt':'synthetic','model':'fixture'},operation,route='local'),'ok')

    def test_nondefault_local_settings_are_bound_to_actual_payload(self):
        import json
        def effect():
            auth.provider_sink('local','synthetic',{'model':'fixture','temperature':.1,'max_output_tokens':4096})
            body={'model':'fixture','messages':[{'role':'user','content':'synthetic'}],
                  'stream':False,'options':{'temperature':.1,'num_ctx':8192,'num_predict':4096}}
            def req():return Request('http://127.0.0.1:11434/api/chat',data=json.dumps(body).encode())
            self.assertEqual(net._admit(req())[1],'POST')
            body['options']['num_predict']=3000
            with self.assertRaises(SecurityDenied):net._admit(req())
        auth.operator_call('local_model',{'prompt':'synthetic','model':'fixture'},effect,route='local')
