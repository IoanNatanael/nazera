"""Delta Q1 families not already covered by the accepted regression suite.
Requires complete candidate checkout; synthetic registry/transport, no network.
"""
import base64
import io
import json
import os
import tempfile
import unittest
from urllib.request import HTTPHandler, build_opener, Request
from urllib.response import addinfourl
from urllib.error import HTTPError
from email.message import Message
from urllib.parse import urlencode
from unittest.mock import Mock, patch

import execution_authority as auth
import external_providers as xp
import export_guard as guard
import secure_http as net
import specialist_tools as st
from security_control import SecurityDenied
from storage_fixtures import isolated_storage

VISION='nvidia/cosmos3-nano-reasoner'
PARSE='nvidia/nemotron-3.5-parse'
MARKER='fixture-only-residual-q1-marker'
RAW=b'\x89PNG\r\n\x1a\n'+MARKER.encode()+b'\0synthetic'
ARGS={'image_base64':base64.b64encode(RAW).decode(),'prompt':'synthetic question'}

class Q1AttachmentTests(unittest.TestCase):
    def test_q1_01_02_both_attachments_block_before_reservation(self):
        for model in (VISION,PARSE):
            with self.subTest(model=model),patch.object(guard,'known_secrets',return_value={MARKER}),patch.object(auth,'operator_call') as reserve:
                with self.assertRaises(SecurityDenied):st.call(model,ARGS,confirmed=True,authorized=True)
                reserve.assert_not_called()

    def scenario(self,model,late=None):
        with tempfile.TemporaryDirectory() as td,isolated_storage(td),patch.dict(xp.SESSION,{},clear=True):
            xp.configure('nvidia','synthetic-fixture-key',confirmed=True)
            xp.register_nvidia();xp.authorize_special(model,True)
            response=io.BytesIO(json.dumps({'choices':[{'message':{'content':'synthetic'}}]} if model==VISION else {'content':'synthetic'}).encode());response.status=200
            fake=Mock();fake.gettimeout.return_value=5
            opened=Mock()
            def open_mock(req,timeout):
                c=net._HTTPS('synthetic.invalid');c._metadata=False;c.sock=fake
                try:c.send(b'synthetic request bytes')
                finally:c.sock=None
                return response
            opened.open.side_effect=open_mock
            actual_reserve=xp.reserve
            with patch.object(guard,'known_secrets',return_value=set()) as registry,patch.object(net,'_build_opener',return_value=opened) as opener:
                def reserve(*args,**kwargs):
                    result=actual_reserve(*args,**kwargs)
                    if late=='marker':registry.return_value={MARKER}
                    elif late=='unavailable':registry.side_effect=RuntimeError('synthetic registry unavailable')
                    return result
                with patch.object(xp,'reserve',side_effect=reserve):
                    if late:
                        with self.assertRaises(SecurityDenied):st.call(model,ARGS,confirmed=True,authorized=True)
                        opener.assert_not_called();fake.sendall.assert_not_called()
                    else:
                        self.assertEqual(st.call(model,ARGS,confirmed=True,authorized=True)['content'],'synthetic')
                        fake.sendall.assert_called_once_with(b'synthetic request bytes')
                with xp.db() as c:
                    row=c.execute('SELECT rowid,provider,model,tokens FROM usage').fetchall()
                    links=c.execute('SELECT execution_id,usage_id FROM usage_execution_links').fetchall()
                self.assertEqual(len(row),1);self.assertEqual(len(links),1)
                self.assertEqual(row[0][1:3],('nvidia',model));self.assertEqual(links[0][1],row[0][0]);self.assertGreater(row[0][3],0)
                if late:self.assertEqual(auth.control().state(links[0][0]),'uncertain')

    def test_q1_03_04_positive_actual_adapter_and_synthetic_transport(self):
        for model in (VISION,PARSE):
            with self.subTest(model=model):self.scenario(model)
    def test_q1_05_registry_changes_after_durable_reservation(self):
        for model in (VISION,PARSE):
            with self.subTest(model=model):self.scenario(model,'marker')
    def test_q1_06_registry_unavailable_preserves_reservation(self):
        for model in (VISION,PARSE):
            with self.subTest(model=model):self.scenario(model,'unavailable')

class Q1InventoryTests(unittest.TestCase):
    def test_q1_08_redirect_refused_and_q1_09_no_proxy(self):
        calls=[]
        class SyntheticHTTP(HTTPHandler):
            def http_open(self,req):
                calls.append(req.full_url)
                headers=Message();headers['Location']='http://127.0.0.1:11435/secondary'
                r=addinfourl(io.BytesIO(b''),headers,req.full_url,302);r.msg='Found';return r
        def factory(*handlers):
            self.assertEqual(handlers[0].proxies,{})
            return build_opener(*handlers,SyntheticHTTP())
        with patch.dict(os.environ,{'http_proxy':'http://synthetic.invalid:8080','HTTP_PROXY':'http://synthetic.invalid:8080','NO_PROXY':''}),patch.object(net,'_build_opener',side_effect=factory):
            with self.assertRaises(HTTPError) as err:net.local_inventory()
            self.assertEqual(err.exception.code,302)
        self.assertEqual(calls,['http://127.0.0.1:11434/api/tags'])
    def test_q1_10_malformed_interrupted_and_oversized_inventory(self):
        opener=Mock();response=Mock();opener.open.return_value.__enter__=Mock(return_value=response);opener.open.return_value.__exit__=Mock(return_value=False)
        response.headers=Message();response.length=0
        with patch.object(net,'_build_opener',return_value=opener):
            for raw in (b'not-json',b'x'*(1024*1024+1)):
                response.read.return_value=raw
                response.headers=Message()
                response.headers['Content-Length']=str(len(raw))
                with self.assertRaises((ValueError,SecurityDenied)):net.local_inventory()
            response.read.side_effect=TimeoutError('synthetic interrupted')
            response.headers=Message();response.headers['Content-Length']='1'
            with self.assertRaises(TimeoutError):net.local_inventory()

class Q1BindingTests(unittest.TestCase):
    def test_q1_11_invalid_settings_before_binding(self):
        active=Mock(model_used=True,route='local',prompt_digest='fixture',effect_used=False)
        with patch.object(auth,'recheck',return_value=active),patch.object(auth,'control') as control:
            for settings in ([],1,'bad'):
                with self.assertRaises(SecurityDenied):auth.provider_sink('local','synthetic',settings)
            control.assert_not_called()
    def test_q1_12_invalid_kind_route_before_binding(self):
        active=Mock(action='research',route='crossref',effect_used=False,arguments={'query':'synthetic'})
        with patch.object(auth,'recheck',return_value=active),patch.object(auth,'control') as control:
            for kind,route in ((None,'crossref'),('research',[]),('wrong','crossref'),('research','wrong')):
                with self.assertRaises(SecurityDenied):auth.tool_sink(kind,route,{'query':'synthetic'})
            control.assert_not_called()
    def test_q1_14_actual_research_binding_and_synthetic_send(self):
        with tempfile.TemporaryDirectory() as td,isolated_storage(td):
            fake=Mock();fake.gettimeout.return_value=5
            def effect():
                auth.tool_sink('research','crossref',{'query':'synthetic'})
                url='https://api.crossref.org/works?'+urlencode({'query.bibliographic':'synthetic','rows':8,'select':'DOI,title,author,published,URL,type'})
                net._admit(Request(url))
                c=net._HTTPS('api.crossref.org');c._metadata=False;c.sock=fake
                try:c.send(b'synthetic')
                finally:c.sock=None
                return 'ok'
            self.assertEqual(auth.operator_call('research',{'query':'synthetic'},effect,route='crossref'),'ok')
            fake.sendall.assert_called_once_with(b'synthetic')
    def test_q1_16_actual_send_requires_receipt_and_is_single_use(self):
        import quotas
        with tempfile.TemporaryDirectory() as td,isolated_storage(td):
            fake=Mock();fake.gettimeout.return_value=5
            route='gemini:gemini-4-hydrogen'
            def effect():
                auth.provider_sink(route,'synthetic',{})
                def send():
                    c=net._HTTPS('generativelanguage.googleapis.com');c._metadata=False;c.sock=fake
                    try:c.send(b'synthetic')
                    finally:c.sock=None
                with self.assertRaises(SecurityDenied):send()
                with self.assertRaises(SecurityDenied):auth.record_quota(route,'gemini:1')
                fake.sendall.assert_not_called()
                row=quotas.reserve('gemini-4-hydrogen',100,execution_id=auth.current().execution_id)
                auth.record_quota(route,'gemini:'+str(row));send()
                with self.assertRaises(SecurityDenied):send()
                fake.sendall.assert_called_once_with(b'synthetic');return 'ok'
            self.assertEqual(auth.operator_call('delegate',{'prompt':'synthetic'},effect,route=route),'ok')
