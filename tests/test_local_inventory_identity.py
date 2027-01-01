"""Actual fixed read-only inventory parser, no socket or local model."""
import http.client
from io import BytesIO
import json
from unittest.mock import Mock,patch
import unittest
import secure_http as net

D='a'*64

class ReplySocket:
    def __init__(self,body):self.body=body
    def makefile(self,*args,**kwargs):
        return BytesIO(b'HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: '
                       +str(len(self.body)).encode()+b'\r\n\r\n'+self.body)

class InventoryTests(unittest.TestCase):
    def setUp(self):
        for name in ('socket.socket','socket.create_connection','socket.getaddrinfo'):
            spy=self.enterContext(patch(name,side_effect=AssertionError('network forbidden')))
            self.addCleanup(spy.assert_not_called)

    def fetch(self,raw,callback=None):
        response=http.client.HTTPResponse(ReplySocket(raw));response.begin()
        opener=Mock();opener.open.return_value=response
        with patch.object(net,'_build_opener',return_value=opener) as factory:
            try:return callback() if callback else net.local_inventory()
            finally:
                opener.open.assert_called_once_with('http://127.0.0.1:11434/api/tags',timeout=2)
                self.assertEqual(factory.call_args.args[0].proxies,{})
                self.assertIsInstance(factory.call_args.args[1],net.NoRedirect)

    def envelope(self,*models):return json.dumps({'models':models}).encode()

    def test_conflicting_json_members_are_not_inventory(self):
        for raw in (b'{"models":[],"models":[{"name":"embeddinggemma"}]}',
                    b'{"models":[{"name":"other","name":"embeddinggemma"}]}',
                    b'{"models":[{"name":"embeddinggemma","digest":"bad","digest":"'+D.encode()+b'"}]}'):
            with self.subTest(raw=raw):
                with self.assertRaises((ValueError,net.SecurityDenied)):self.fetch(raw)

    def test_invalid_identity_is_not_inventory(self):
        for raw in (b'[]',b'{"models":null}',self.envelope({'name':'embeddinggemma','model':'other'}),
                    self.envelope({'name':'embeddinggemma','digest':'bad'}),self.envelope({'name':'embeddinggemma'}, {'name':'embeddinggemma:latest'}),
                    self.envelope({'name':'embeddinggemma\x00'}),self.envelope({'name':'embeddinggemma','digest':None})):
            with self.subTest(raw=raw):
                with self.assertRaises((ValueError,net.SecurityDenied)):self.fetch(raw)

    def test_old_name_only_and_current_reported_digest(self):
        rows=self.fetch(self.envelope({'name':'embeddinggemma'}, {'name':'qwen3:4b','model':'qwen3:4b','digest':D}))
        self.assertEqual(rows,{'models':[{'name':'embeddinggemma'},{'name':'qwen3:4b','model':'qwen3:4b','digest':D}]})

    def test_exact_target_identity_status_and_no_digest_fabrication(self):
        rows=self.fetch(self.envelope({'name':'embeddinggemma:latest','model':'embeddinggemma','digest':D}, {'name':'qwen3:4b'}))
        self.assertEqual(net.local_inventory_model_identity(rows,'embeddinggemma'),
                         {'status':'DIGEST_REPORTED','reported_name':'embeddinggemma:latest','reported_digest':D})
        self.assertEqual(net.local_inventory_model_identity(rows,'qwen3:4b'),
                         {'status':'NAME_ONLY','reported_name':'qwen3:4b','reported_digest':None})
        self.assertEqual(net.local_inventory_model_identity(rows,'embeddinggemma:other'),
                         {'status':'NOT_LISTED','reported_name':None,'reported_digest':None})

    def test_existing_product_path_rejects_ambiguous_memory_availability(self):
        import engine
        with patch.object(engine.gemini_api,'status',return_value={'configured':False}), \
             patch.object(engine.xp,'all_status',return_value={}), \
             patch.object(engine.python_lab,'status',return_value={'ready':False}), \
             patch.object(engine,'MODEL','qwen3:4b'):
            bad=b'{"models":[],"models":[{"name":"embeddinggemma"},{"name":"qwen3:4b"}]}'
            denied=self.fetch(bad,engine.available)
            self.assertFalse(denied['memory']);self.assertFalse(denied['ollama'])
            self.assertEqual(denied['models'],[])
            good=self.fetch(self.envelope({'name':'embeddinggemma:latest','digest':D},
                                          {'name':'qwen3:4b'}),engine.available)
            self.assertTrue(good['memory']);self.assertTrue(good['ollama'])
            self.assertEqual(good['models'],['embeddinggemma:latest','qwen3:4b'])
