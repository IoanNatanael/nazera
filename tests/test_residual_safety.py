"""Product-bound residual regressions. All effects are mocks; no Docker/provider I/O."""
import base64
import hashlib
import inspect
import io
import json
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, Mock, patch
from urllib.request import Request

import autonomous_engine as ae
import capacity
import engine
import execution_authority as auth
import export_guard as guard
import hardening_docker_selftest as fixed
import python_lab as lab
import secure_http as net
import specialist_tools as st
from security_control import SecurityDenied

IMAGE='sha256:'+'1'*64
HOST='unix:///var/run/docker.sock'
VISION='nvidia/cosmos3-nano-reasoner'
PARSE='nvidia/nemotron-3.5-parse'
PROGRAM={'code':'print(1)','tests':'assert True'}
MARKER='synthetic-residual-marker-4739'
RAW=b'\x89PNG\r\n\x1a\nXX'+MARKER.encode()+b'\x00tail'
PROFILE={'--pull':'never','--network':'none','--cap-drop':'ALL',
         '--security-opt':'no-new-privileges','--user':'65534:65534',
         '--memory':'1g','--memory-swap':'1g','--cpus':'1','--pids-limit':'64',
         '--ipc':'none','--log-driver':'none'}


def assert_profile(test,args):
    for key,value in PROFILE.items():
        test.assertEqual(args.count(key),1,key)
        test.assertEqual(args[args.index(key)+1],value,key)
    test.assertEqual(args.count('--read-only'),1)
    for key in ('--privileged','--pid','--device','--bind','-v','--volume','-e','--env'):
        test.assertNotIn(key,args)
    test.assertEqual(args[-1],IMAGE)


class ResidualSafetyTests(unittest.TestCase):
    def test_aud_i_11_decoded_marker_and_registry_failure_block_both_attachments(self):
        value=base64.b64encode(RAW).decode('ascii')
        # Original raw secret scanner over the compound Base64 value misses this fixture.
        self.assertTrue(guard.contains_secret(RAW,{MARKER}))
        self.assertFalse(guard.contains_secret(value.encode(),{MARKER}))
        for model in (PARSE,VISION):
            args={'image_base64':value,'prompt':'synthetic question'}
            with self.subTest(model=model),patch.object(guard,'known_secrets',return_value={MARKER}),patch.object(st,'build_opener') as transport:
                with self.assertRaisesRegex(SecurityDenied,'known_secret_or_registry_unavailable'):
                    st.build(model,args)
                transport.assert_not_called()
            with patch.object(guard,'known_secrets',side_effect=RuntimeError('synthetic unavailable')):
                with self.assertRaisesRegex(SecurityDenied,'known_secret_or_registry_unavailable'):
                    st.build(model,args)
            with patch.object(guard,'known_secrets',return_value=set()):
                url,wire,mime=st.build(model,args)
                self.assertIsInstance(wire,bytes)
                self.assertTrue(url.startswith('https://'))

    def test_aud_i_11_blocks_before_operator_reservation(self):
        with patch.object(guard,'known_secrets',return_value={MARKER}),patch.object(auth,'operator_call') as reserve:
            with self.assertRaises(SecurityDenied):
                st.call(VISION,{'image_base64':base64.b64encode(RAW).decode(),'prompt':'synthetic'},confirmed=True,authorized=True)
            reserve.assert_not_called()

    def test_aud_i_11_wire_guard_rechecks_current_registry(self):
        with patch.object(guard,'known_secrets',return_value=set()):
            url,wire,mime=st.build(VISION,{'image_base64':base64.b64encode(RAW).decode(),'prompt':'synthetic'})
        req=Request(url,data=wire,headers={'Content-Type':mime})
        settings={'specialist':VISION,'wire_url':url,'wire_sha256':hashlib.sha256(wire).hexdigest(),'wire_mime':mime}
        active=SimpleNamespace(route='nvidia:'+VISION)
        from urllib.parse import urlsplit
        with patch.object(auth,'effect_payload',return_value={'settings':settings}):
            with patch.object(guard,'known_secrets',return_value=set()):
                net._wire_effect(active,req,urlsplit(url),'POST',urlsplit(url).path)
            for registry in (Mock(return_value={MARKER}),Mock(side_effect=RuntimeError('unavailable'))):
                with patch.object(guard,'known_secrets',registry):
                    with self.assertRaisesRegex(SecurityDenied,'known_secret_or_registry_unavailable'):
                        net._wire_effect(active,req,urlsplit(url),'POST',urlsplit(url).path)

    def test_conf_ii_01_capacity_uses_secure_inventory_only(self):
        with patch.object(capacity.xp,'all_status',return_value={}),patch.object(capacity.g,'status',return_value={'configured':False}),patch.object(capacity.shutil,'which',return_value=None):
            with patch.object(capacity,'local_inventory',return_value={'models':[{'name':'synthetic:1'},{'name':'embeddinggemma'}, {'name':7},None]}) as inventory:
                rows=capacity.inventory();inventory.assert_called_once_with()
                self.assertEqual([x['model'] for x in rows],['synthetic:1'])
            with patch.object(capacity,'local_inventory',side_effect=SecurityDenied('response_size_limit')):
                self.assertEqual(capacity.inventory(),[])
        self.assertNotIn('urllib.request import urlopen',inspect.getsource(capacity))

    def test_conf_ii_01_secure_inventory_no_redirect_proxy_or_unbounded_read(self):
        opener=MagicMock();response=Mock();response.read.return_value=b'{"models":[]}'
        opener.open.return_value.__enter__.return_value=response
        with patch.object(net,'_build_opener',return_value=opener) as factory:
            self.assertEqual(net.local_inventory(),{'models':[]})
            handlers=factory.call_args.args
            self.assertEqual(handlers[0].proxies,{})
            self.assertIsInstance(handlers[1],net.NoRedirect)
            self.assertIsNone(handlers[1].redirect_request())
            opener.open.assert_called_once_with('http://127.0.0.1:11434/api/tags',timeout=2)
            response.read.assert_called_once_with(1024*1024+1)
            response.read.return_value=b'x'*(1024*1024+1)
            with self.assertRaisesRegex(SecurityDenied,'response_size_limit'):net.local_inventory()

    def test_conf_ii_02_autonomous_rejects_unqualified_lab_before_workspace(self):
        with patch.object(ae.export_guard,'checked_text',side_effect=lambda s:s),patch.object(ae,'workspace') as workspace:
            with self.assertRaisesRegex(ValueError,'calificarea independentă'):
                ae.create('synthetic',lab=True)
            workspace.assert_not_called()
        self.assertNotIn('rulează SETUP_LAB.bat',inspect.getsource(engine.create))

    def test_q3_stg_01_full_security_profile(self):
        with tempfile.TemporaryDirectory() as td,patch.object(lab.subprocess,'run',return_value=Mock(returncode=0)) as run:
            lab.stage_inputs(['docker','--host',HOST],'stage',Path(td),IMAGE)
            create=run.call_args_list[0].args[0]
            assert_profile(self,create)
            assert_profile(self,lab.command(['docker','--host',HOST],'work','stage',IMAGE))

    def test_q3_stg_02_never_starts_staging(self):
        with tempfile.TemporaryDirectory() as td,patch.object(lab.subprocess,'run',return_value=Mock(returncode=0)) as run:
            lab.stage_inputs(['docker'],'stage',Path(td),IMAGE)
            self.assertEqual([c.args[0][1] for c in run.call_args_list],['create','cp'])
            self.assertEqual(run.call_args_list[1].args[0][-1],'stage:/input')

    def test_q3_stg_03_volume_transfer_and_read_only_consumption(self):
        with tempfile.TemporaryDirectory() as td,patch.object(lab.subprocess,'run',return_value=Mock(returncode=0)) as run:
            lab.stage_inputs(['docker'],'stage',Path(td),IMAGE)
            create,copy=(c.args[0] for c in run.call_args_list)
            self.assertEqual(create[create.index('--mount')+1],'type=volume,target=/input,volume-nocopy')
            self.assertEqual(copy,['docker','cp',os.path.join(td,'.'),'stage:/input'])
            command=lab.command(['docker'],'work','stage',IMAGE)
            self.assertEqual(command[command.index('--volumes-from')+1],'stage:ro')
            self.assertNotIn('--mount',command)

    def test_q3_stg_04_revocation_blocks_copy_and_cleanup_attempted(self):
        with tempfile.TemporaryDirectory() as td,patch.object(auth,'recheck',side_effect=[None,SecurityDenied('revoked')]),patch.object(lab.subprocess,'run',return_value=Mock(returncode=0)) as run:
            with self.assertRaisesRegex(SecurityDenied,'revoked'):
                lab.stage_inputs(['docker'],'stage',Path(td),IMAGE,checked=True)
            self.assertEqual(run.call_count,1)
            self.assertEqual(run.call_args.args[0][1],'create')
        with tempfile.TemporaryDirectory() as td,patch.object(lab,'lab_image',return_value=(['docker','--host',HOST],IMAGE)),patch.object(lab,'stage_inputs',side_effect=SecurityDenied('revoked')),patch.object(lab,'remove_container') as cleanup,patch.object(lab,'bounded_run') as run:
            attempt=Path(td)/'attempt'
            with self.assertRaisesRegex(SecurityDenied,'revoked'):
                lab._run_impl(PROGRAM,[],attempt,checked=True,docker_executable='docker',expected_host=HOST)
            run.assert_not_called();cleanup.assert_called_once()
            self.assertEqual(cleanup.call_args.args[2:],('--volumes',))
            self.assertEqual(cleanup.call_args.kwargs,{'verify':True})
            self.assertEqual(json.loads((attempt/'runtime.json').read_text())['cleanup'],'pending')

    def test_q3_reg_01_production_lab_stays_blocked(self):
        with patch.dict(os.environ,{'NAZERA_LAB_IMAGE_ID':IMAGE}),patch.object(lab,'_run_impl') as effect:
            self.assertIs(lab.status()['ready'],False)
            with self.assertRaisesRegex(SecurityDenied,'lab_runtime_not_qualified'):
                lab.run(PROGRAM,[],Path('must-not-exist'))
            effect.assert_not_called()

    def test_q3_stg_reg_mutations_killed(self):
        original=inspect.getsource(lab.security_profile)
        for key,value in PROFILE.items():
            # Mutate one flag's value at a time; the independent expected profile must fail.
            old=repr(key)+','+repr(value)
            self.assertEqual(original.count(old),1,old)
            ns={};exec(compile(original.replace(old,repr(key)+','+repr('MUTANT')), '<synthetic-profile-mutant>','exec'),ns)
            with patch.object(lab,'security_profile',ns['security_profile']):
                with self.assertRaises(AssertionError):
                    assert_profile(self,lab.command(['docker'],'work','stage',IMAGE))
        with patch.object(lab,'status',return_value={'ready':True}):
            with self.assertRaises(AssertionError):self.assertIs(lab.status()['ready'],False)

    def test_fixed_probe_original_interface_check_never_substitutes_for_evidence(self):
        for iface_ok in (True,False):
            with self.subTest(iface_ok=iface_ok),tempfile.TemporaryDirectory() as td:
                exe=Path(td)/'docker-fixture';exe.write_bytes(b'fixed synthetic fixture')
                args=['selftest','--docker-exe',str(exe.resolve()),'--docker-sha256',hashlib.sha256(exe.read_bytes()).hexdigest(),'--image-id',IMAGE,'--host',HOST]
                def run_mock(program,inputs,attempt,**kwargs):
                    (attempt/'output').mkdir(parents=True)
                    checks={k:True for k in ('nonroot','socket_absent','host_sentinel_absent','input_correct','root_readonly','input_readonly','runner_readonly')}
                    checks['no_nonloopback_interface']=iface_ok
                    (attempt/'output'/'checks.json').write_text(json.dumps(checks))
                    (attempt/'runtime.json').write_text(json.dumps({'cleanup':'container_absence_verified'}))
                    return {'success':True}
                with patch.dict(os.environ,{},clear=True),patch('sys.argv',args),patch.object(auth,'operator_call',side_effect=lambda k,a,e:e()),patch.object(auth,'tool_sink'),patch.object(lab,'_run_impl',side_effect=run_mock),patch('sys.stdout',new_callable=io.StringIO) as out:
                    self.assertEqual(fixed.main(),1)
                    result=json.loads(out.getvalue())
                self.assertEqual(result['status'],'BLOCKED')
                self.assertIs(result['checks']['no_nonloopback_interface'],iface_ok)
                self.assertFalse(result['network_qualification']['network_isolation_verified'])
                self.assertFalse(result['production_lab_ready'])

    def test_ext_qwen_01_type_errors_are_typed_denials_before_binding(self):
        active=SimpleNamespace(action='research',route='crossref',effect_used=False,arguments={'query':'synthetic'})
        with patch.object(auth,'recheck',return_value=active),patch.object(auth,'control') as control:
            for bad in (None,[],{'not':'text'},7):
                with self.assertRaisesRegex(SecurityDenied,'provider_effect_denied'):
                    auth.provider_sink('local',bad,{})
            for bad in (None,[],7,'synthetic'):
                with self.assertRaisesRegex(SecurityDenied,'tool_effect_denied'):
                    auth.tool_sink('research','crossref',bad)
            active.arguments={'args':[]}
            with self.assertRaisesRegex(SecurityDenied,'tool_arguments_changed'):
                auth.tool_sink('research','crossref',{'query':'synthetic'})
            control.assert_not_called()
        active.arguments={'query':'synthetic'};active.execution_id='fixture';active.mission_id='fixture'
        with patch.object(auth,'recheck',return_value=active),patch.object(auth,'control') as control,patch.object(guard,'permitted',return_value=True):
            self.assertIs(auth.tool_sink('research','crossref',{'query':'synthetic'}),active)
            control.return_value.bind_effect.assert_called_once()

    def test_ext_qwen_01_wire_nontext_never_matches_absent_digest(self):
        from urllib.parse import urlsplit
        settings={'model':'synthetic','temperature':.2,'context_window_tokens':8192,'max_output_tokens':3000}
        body={'model':'synthetic','messages':[{'role':'user','content':7}],'stream':False,'options':{'temperature':.2,'num_ctx':8192,'num_predict':3000}}
        url='http://127.0.0.1:11434/api/chat'
        req=Request(url,data=json.dumps(body).encode())
        active=SimpleNamespace(route='local',action='local_model')
        with patch.object(auth,'effect_payload',return_value={'settings':settings,'prompt_sha256':None}):
            with self.assertRaisesRegex(SecurityDenied,'transport_effect_denied'):
                net._wire_effect(active,req,urlsplit(url),'POST','/api/chat')

if __name__=='__main__':unittest.main()
