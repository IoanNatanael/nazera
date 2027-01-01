"""Actual ordinary guarded embedding adapter; synthetic bytes, no socket/model."""
import http.client
from io import BytesIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

import execution_authority as auth
import export_guard
import secure_http
import semantic_memory as memory
from storage_fixtures import isolated_storage


class SocketBytes:
    def __init__(self,body):self.body=body
    def makefile(self,*args,**kwargs):
        return BytesIO(b'HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: '
                       +str(len(self.body)).encode()+b'\r\n\r\n'+self.body)


class ProtocolTests(unittest.TestCase):
    def setUp(self):
        self.directory=Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(isolated_storage(self.directory))
        self.enterContext(patch.object(export_guard,'known_secrets',return_value=set()))
        for name in ('socket.socket','socket.create_connection','socket.getaddrinfo'):
            spy=self.enterContext(patch(name,side_effect=AssertionError('network forbidden')))
            self.addCleanup(spy.assert_not_called)
        memory.add('fixture','red car with gold rims',embed=lambda xs:[[1,0] for x in xs])
        memory.add('other','unrelated',embed=lambda xs:[[0,1] for x in xs])
        memory.add('foreign','foreign sentinel',scope='f'*12,embed=lambda xs:[[1,0] for x in xs])
        self.before=(memory.root()/'memory.sqlite').read_bytes()
        self.sequence=0

    def envelope(self,**changes):
        obj={'model':memory.MODEL,'embeddings':[[1.,0.]]}
        obj.update(changes)
        return json.dumps(obj).encode()

    def reply(self,raw,*,ingest=False,text='replacement'):
        calls=[]
        self.sequence+=1
        query='vehicle '+str(self.sequence)
        def open_response(request,timeout):
            body=json.loads(request.data)
            self.assertEqual(request.full_url,'http://127.0.0.1:11434/api/embed')
            self.assertEqual(body['model'],memory.MODEL)
            self.assertIs(body['truncate'],False)
            self.assertEqual(auth.effect_payload(),{'texts':body['input']})
            calls.append(body['input'])
            self.execution=auth.current().execution_id
            # Actual first-byte ledger gate; no actual transport occurs.
            with secure_http.LAUNCH_GATE:auth.begin_transport()
            response=http.client.HTTPResponse(SocketBytes(raw));response.begin()
            return response
        opener=Mock();opener.open.side_effect=open_response
        with patch.object(secure_http,'_build_opener',return_value=opener):
            try:
                if ingest:return memory.add('fixture',text,authorized=True)
                return auth.operator_call('memory',{'query':query},lambda:memory.search(query),route='local')
            finally:
                self.assertEqual(len(calls),1)
                self.assertIsNone(auth.current())
                self.assertIsNone(auth.control().activity())

    def test_exact_singleton_and_model_search(self):
        # Ollama /api/embed response example uses the bare model; its model
        # naming implementation and published tags define :latest as default.
        # docs.ollama.com/api/embed ; github.com/ollama/ollama/blob/main/types/model/name.go
        # ollama.com/library/embeddinggemma/tags (no loaded digest is inferred).
        for model in (memory.MODEL,memory.MODEL+':latest'):
            hits=self.reply(self.envelope(model=model))
            self.assertEqual([x['source'] for x in hits],['fixture','other'])
            self.assertEqual(hits[0]['text'],'red car with gold rims')
            self.assertEqual(hits[0]['score'],1.0)
        self.assertEqual((memory.root()/'memory.sqlite').read_bytes(),self.before)

    def test_wrong_model_extra_missing_and_mixed_vectors_denied(self):
        for raw in (self.envelope(model='another-model'),self.envelope(model='embeddinggemma:other'),
                    self.envelope(error='RAW_PRIVATE_SENTINEL'),b'{"embeddings":[[1,0]]}',
                    self.envelope(embeddings=[[1,0],[0,1]]),self.envelope(embeddings=[]),
                    self.envelope(embeddings=[[1,0],[0,1,0]])):
            with self.subTest(raw=raw):
                with self.assertRaises(ValueError) as err:self.reply(raw)
                self.assertNotIn('RAW_PRIVATE_SENTINEL',str(err.exception))
                self.assertEqual(auth.control().state(self.execution),'uncertain')
        self.assertEqual((memory.root()/'memory.sqlite').read_bytes(),self.before)

    def test_duplicate_envelope_fields_and_nonfinite_denied(self):
        for raw in (b'{"model":"other","model":"embeddinggemma","embeddings":[[1,0]]}',
                    b'{"model":"embeddinggemma","embeddings":[[0,1]],"embeddings":[[1,0]]}',
                    self.envelope(embeddings=[[float('nan'),0]]),
                    self.envelope(embeddings=[[True,0]]),self.envelope(embeddings=[[0,0]])):
            with self.subTest(raw=raw):
                with self.assertRaises(ValueError) as err:self.reply(raw)
                self.assertNotIn('RAW_PRIVATE_SENTINEL',str(err.exception))
                self.assertEqual(auth.control().state(self.execution),'uncertain')
        self.assertEqual((memory.root()/'memory.sqlite').read_bytes(),self.before)

    def test_ingestion_rejects_mixed_batch_before_overwrite(self):
        text='a'*1500
        with self.assertRaises(ValueError):self.reply(self.envelope(embeddings=[[1,0],[0,1,0]]),ingest=True,text=text)
        self.assertEqual(auth.control().state(self.execution),'uncertain')
        self.assertEqual((memory.root()/'memory.sqlite').read_bytes(),self.before)
        self.assertEqual(memory.search('q',embed=lambda xs:[[1,0]])[0]['text'],'red car with gold rims')

    def test_valid_ingestion_then_query_and_unresolved_effect_no_replay(self):
        result=self.reply(self.envelope(embeddings=[[3,4]]),ingest=True,text='red automobile with gold wheels')
        self.assertEqual(result['chunks'],1)
        self.assertEqual(auth.control().state(self.execution),'succeeded')
        hits=self.reply(self.envelope(embeddings=[[3,4]]))
        self.assertEqual(hits[0]['text'],'red automobile with gold wheels')
        self.assertAlmostEqual(hits[0]['score'],1.0)
        with self.assertRaises(ValueError):self.reply(self.envelope(embeddings=[]))
        self.assertEqual(auth.control().state(self.execution),'uncertain')
        query='vehicle '+str(self.sequence)
        with patch.object(secure_http,'_build_opener') as opener:
            with self.assertRaises(auth.SecurityDenied):
                auth.operator_call('memory',{'query':query},lambda:memory.search(query),route='local')
            opener.assert_not_called()

    def test_guard_rejects_unadmitted_embedding(self):
        with patch.object(secure_http,'_build_opener') as opener:
            with self.assertRaises(auth.SecurityDenied):memory.embed_local(['unapproved'])
            opener.assert_not_called()
