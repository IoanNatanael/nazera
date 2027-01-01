"""Actual ordinary local adapter response boundary, no live model or profile."""
import importlib.util
import json
from pathlib import Path
import sys
from types import ModuleType,SimpleNamespace
import unittest
from unittest.mock import Mock,patch

ROOT=Path(__file__).resolve().parents[1]


def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec)
    sys.modules[name]=module
    spec.loader.exec_module(module)
    return module


class Tests(unittest.TestCase):
    def setUp(self):
        # Import actual adapter and errors under names isolated from other suites.
        # Stubs exclude credentials/config/profile modules before import. The actual
        # strict JSON parser and delivery classifier remain real; only sink/IO
        # boundary observes synthetically supplied response bytes.
        names=('engineering_execution','data_engine','external_providers','gemini_api',
               'intelligence_lab','python_lab','quotas','research_tools','tool_ecosystem',
               'engine','execution_authority','capacity')
        stubs={n:ModuleType(n) for n in names}
        stubs['quotas'].QuotaError=type('QuotaError',(Exception,),{})
        stubs['quotas'].estimate_input=lambda prompt:1
        stubs['capacity'].group=lambda p,m:p+':'+m
        self.auth=stubs['execution_authority']
        self.auth.current=Mock(return_value=None)
        self.auth.provider_sink=Mock()
        self.auth.recheck=Mock()
        self.enterContext(patch.dict(sys.modules,stubs))
        self.errors=load('nz737_adapter_errors',ROOT/'experience_errors.py')
        sys.modules['experience_errors']=self.errors
        self.tools=load('nz737_actual_adapter',ROOT/'autonomous_tools.py')

    def reply(self,raw,*,structured=True):
        self.auth.provider_sink.reset_mock();self.auth.recheck.reset_mock()
        response=Mock();response.status=200;response.read.return_value=raw
        response.__enter__=Mock(return_value=response);response.__exit__=Mock(return_value=False)
        with patch.object(self.tools,'urlopen',return_value=response) as leaf:
            try:return self.tools._invoke_impl({'local_model':'fixture:1'},'local','synthetic',structured)
            finally:
                leaf.assert_called_once()
                self.auth.provider_sink.assert_called_once()
                req=leaf.call_args.args[0]
                self.assertEqual(req.full_url,'http://127.0.0.1:11434/api/chat')
                sent=json.loads(req.data)
                self.assertIs(sent['stream'],False)
                self.assertEqual(sent['model'],'fixture:1')
                self.assertEqual(sent['messages'],[{'role':'user','content':'synthetic'}])
                if structured:self.assertEqual(sent['format'],'json')

    def envelope(self,**change):
        data={'model':'fixture:1','done':True,'done_reason':'stop',
              'message':{'role':'assistant','content':'{"kind":"calculate"}'},
              'prompt_eval_count':11,'eval_count':3}
        data.update(change)
        return json.dumps(data).encode()

    def test_incomplete_or_wrong_role_is_not_delivered(self):
        for raw in (self.envelope(done=False),self.envelope(done=1),
                    self.envelope(message={'role':'user','content':'malformed'}),
                    self.envelope(message={'content':'malformed'})):
            with self.subTest(raw=raw):
                with self.assertRaises(self.errors.ExecutionError) as err:self.reply(raw)
                self.assertEqual(err.exception.causes[0].code,'invalid_protocol_response')

    def test_missing_model_and_missing_done_are_not_delivered(self):
        for key in ('model','done'):
            with self.subTest(key=key):
                obj=json.loads(self.envelope());del obj[key]
                with self.assertRaises(self.errors.ExecutionError) as err:self.reply(json.dumps(obj).encode())
                self.assertEqual(err.exception.causes[0].code,'invalid_protocol_response')

    def test_duplicate_keys_and_invalid_usage_never_delivered(self):
        raw=self.envelope().replace(b'"done": true',b'"done": false, "done": true')
        for item in (raw,self.envelope(prompt_eval_count=-1),self.envelope(eval_count=True),
                     self.envelope(eval_count='3'),self.envelope(done_reason=3),
                     self.envelope(done_reason=''),self.envelope(done_reason='unknown'),
                     self.envelope(done_reason='load'),self.envelope(done_reason='tool_calls')):
            with self.subTest(raw=item):
                with self.assertRaises(self.errors.ExecutionError) as err:self.reply(item)
                self.assertEqual(err.exception.causes[0].code,'invalid_protocol_response')

    def test_legitimate_nonstream_response_with_optional_fields(self):
        raw=self.envelope(created_at='synthetic timestamp',total_duration=200,
                          message={'role':'assistant','content':'text','thinking':'optional'})
        answer,usage=self.reply(raw,structured=False)
        self.assertEqual(answer,'text')
        self.assertEqual(usage,{'requests':1,'finishReason':'stop','modelVersion':'fixture:1',
                                'promptTokenCount':11,'candidatesTokenCount':3,'totalTokenCount':14})
        obj=json.loads(self.envelope());del obj['done_reason'],obj['prompt_eval_count'],obj['eval_count']
        answer,usage=self.reply(json.dumps(obj).encode())
        self.assertEqual(answer,'{"kind":"calculate"}')
        self.assertEqual(usage,{'requests':1,'finishReason':'','modelVersion':'fixture:1'})

    def test_existing_model_mismatch_truncation_and_empty_content_remain_denied(self):
        for raw,status in ((self.envelope(model='different:1'),'policy_restriction'),
                           (self.envelope(done_reason='length'),'response_truncated'),
                           (self.envelope(message={'role':'assistant','content':''}),'missing_model_response')):
            with self.subTest(status=status):
                with self.assertRaises(self.errors.DeliveryError) as err:self.reply(raw)
                self.assertEqual(err.exception.causes[0].code,status)
