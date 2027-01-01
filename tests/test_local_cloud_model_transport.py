"""Actual ordinary local sinks + transport admission; inert first-byte boundary."""
import http.client
from io import BytesIO
import json
import tempfile
import unittest
from unittest.mock import Mock,patch
from urllib.request import Request

import autonomous_tools as at
import engine
import execution_authority as auth
import export_guard
import secure_http as net
import storage_paths
from storage_fixtures import isolated_storage

class ReplySocket:
    def __init__(self,body):self.body=body
    def makefile(self,*args,**kwargs):
        return BytesIO(b'HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: '
                       +str(len(self.body)).encode()+b'\r\n\r\n'+self.body)

class CloudModelTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(isolated_storage(self.enterContext(tempfile.TemporaryDirectory())))
        self.enterContext(patch.object(export_guard,'known_secrets',return_value=set()))
        for name in ('socket.socket','socket.create_connection','socket.getaddrinfo'):
            spy=self.enterContext(patch(name,side_effect=AssertionError('network forbidden')))
            self.addCleanup(spy.assert_not_called)
        self.sequence=0

    def turn(self,model,adapter,*,blocked):
        self.sequence+=1;prompt='private synthetic input '+str(self.sequence)
        effects=[];execution=[]
        sender=Mock();sender.gettimeout.return_value=1
        def open_response(request,timeout):
            body=json.loads(request.data)
            self.assertEqual(request.full_url,'http://127.0.0.1:11434/api/chat')
            self.assertEqual(body['model'],model)
            self.assertEqual(body['messages'],[{'role':'user','content':prompt}])
            effects.append(auth.effect_payload())
            f=net._FencedSend();f.sock=sender;f._metadata=False;f.send(request.data)
            reply={'model':model,'done':True,'done_reason':'stop',
                   'message':{'role':'assistant','content':'fixture response'}}
            response=http.client.HTTPResponse(ReplySocket(json.dumps(reply).encode()));response.begin()
            return response
        opener=Mock();opener.open.side_effect=open_response
        def effect():
            execution.append(auth.current().execution_id)
            if adapter=='classic':return engine.ollama(prompt)
            return at._invoke_impl({'local_model':model},'local',prompt)
        with patch.object(engine,'MODEL',model),patch.object(net,'_build_opener',return_value=opener) as factory:
            if blocked:
                with self.assertRaisesRegex(auth.SecurityDenied,'local_cloud_model_denied'):
                    auth.operator_call('local_model',{'prompt':prompt,'model':model},effect,route='local')
                factory.assert_not_called();sender.sendall.assert_not_called();self.assertEqual(effects,[])
            else:
                self.assertTrue(auth.operator_call('local_model',{'prompt':prompt,'model':model},effect,route='local'))
                factory.assert_called_once();sender.sendall.assert_called_once();self.assertEqual(len(effects),1)
        self.assertIsNone(auth.current());self.assertIsNone(auth.control().activity())
        with engine.conn() as db:
            row=db.execute('SELECT destination,state,transport_started,quota_receipt,effect_binding FROM executions WHERE id=?',(execution[0],)).fetchone()
        self.assertEqual(row[:4],('local','uncertain' if blocked else 'succeeded',0 if blocked else 1,None))
        self.assertEqual(row[4] is None,blocked)

    def test_explicit_cloud_tags_denied_before_ordinary_transport(self):
        for model in ('gemma4:cloud','gpt-oss:120b-cloud','other:CLOUD','repo/model:120B-CLOUD'):
            for adapter in ('classic','autonomous'):
                with self.subTest(model=model,adapter=adapter):self.turn(model,adapter,blocked=True)

    def test_ordinary_model_names_not_mistaken_for_cloud_tag(self):
        for model in ('fixture-inert','qwen3:4b','cloud-not-a-tag:local','namespace/cloud-model:latest','fixture:cloudless'):
            with self.subTest(model=model):self.turn(model,'classic',blocked=False)
        self.turn('fixture-inert','autonomous',blocked=False)

    def test_wire_independently_denies_preexisting_bound_cloud_effect(self):
        model='fixture:cloud';prompt='synthetic previously bound input';execution=[]
        body={'model':model,'messages':[{'role':'user','content':prompt}],
              'stream':False,'options':{'temperature':.2,'num_ctx':8192,'num_predict':3000}}
        def effect():
            execution.append(auth.current().execution_id)
            # Fault injection confined to the first predicate invocation: the
            # actual old ledger binding succeeds, then the actual wire check
            # must independently refuse before opener or transport.
            with patch.object(net,'_deny_local_cloud_model',return_value=None):
                auth.provider_sink('local',prompt,{'model':model})
            self.assertEqual(auth.effect_payload()['settings']['model'],model)
            return net.urlopen(Request('http://127.0.0.1:11434/api/chat',data=json.dumps(body).encode()))
        with patch.object(net,'_build_opener') as opener:
            with self.assertRaisesRegex(auth.SecurityDenied,'local_cloud_model_denied'):
                auth.operator_call('local_model',{'prompt':prompt,'model':model},effect,route='local')
            opener.assert_not_called()
        with engine.conn() as db:
            row=db.execute('SELECT state,transport_started,effect_binding FROM executions WHERE id=?',(execution[0],)).fetchone()
        self.assertEqual(row[:2],('uncertain',0));self.assertIsNotNone(row[2])
