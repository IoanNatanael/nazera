"""Restricted-session simulator denial; all effects and approvals are synthetic."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import textwrap
import time
import unittest
from unittest.mock import patch

import autonomous_engine as ae
import autonomous_tools as at
import engineering_execution as ex
import engineering_runtime as rt
import engineering_specs as specs
import native_registry as nr
import restricted_policy as policy
from security_control import SecurityDenied
from experience_errors import ExecutionError
from storage_fixtures import isolated_storage


class RestrictedPolicyTests(unittest.TestCase):
    def _process_env(self, root, policy):
        env={k:v for k,v in os.environ.items() if k.upper() not in {
            'GEMINI_API_KEY','GOOGLE_API_KEY','GROQ_API_KEY','NVIDIA_API_KEY',
            'NVIDIA_NIM_API_KEY','OPENROUTER_API_KEY','COHERE_API_KEY',
            'CLOUDFLARE_API_TOKEN','OPENAI_API_KEY','ANTHROPIC_API_KEY'}}
        env.update(RSA_DATA=str(root/'data'),LOCALAPPDATA=str(root/'localappdata'),
                   GEMINI_API_KEY='',PYTHONUTF8='1',PYTHONIOENCODING='utf-8',
                   PYTHONNOUSERSITE='1',PYTHONPATH=str(Path(__file__).resolve().parents[1]))
        env.pop('NAZERA_SESSION_POLICY',None)
        if policy is not None:env['NAZERA_SESSION_POLICY']=policy
        return env

    def _run_process(self, code, env):
        result=subprocess.run([sys.executable,'-B','-X','utf8','-c',textwrap.dedent(code)],
                              cwd=Path(__file__).resolve().parents[1],env=env,
                              capture_output=True,text=True,timeout=45)
        self.assertEqual(result.returncode,0,result.stdout+'\n'+result.stderr)
        return result.stdout.strip()

    def test_real_policy_and_authority_guards_in_independent_processes(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td).resolve()
            self._run_process("""
                import execution_authority as authority
                assert authority.RESTRICTED_SESSION is True
            """,self._process_env(root,None))
            self._run_process("""
                import execution_authority as authority
                assert authority.RESTRICTED_SESSION is True
            """,self._process_env(root,'future-policy'))

            mission_id=self._run_process("""
                import json, sqlite3
                from unittest.mock import patch
                import autonomous_engine as ae
                import autonomous_tools as at
                import execution_authority as authority
                assert authority.RESTRICTED_SESSION is False
                with patch.object(ae.tools.engineering,'available_models',
                                  return_value=['mesh_rectangle']):
                    mission=ae.create('synthetic historical grant',limits={'local':1},
                                      engineering=True)
                    mission=ae.claim(mission['id'])
                assert 'simulate' in authority.autonomous_grant(mission).capabilities
                ae.terminate(mission['id'],'interrupted','synthetic fixture complete')
                assert authority.operator_call('calculate',{'expression':'2+2'},
                                                lambda:at.arithmetic('2+2')) == 4
                with authority.operator_session({'simulate'},set(),1,0) as session:
                    assert authority.operator_leaf(session,'simulate',
                        {'model':'mesh_rectangle'},lambda:'synthetic standard control') == 'synthetic standard control'
                print(mission['id'])
            """,self._process_env(root,'standard'))

            restricted=self._process_env(root,'restricted')
            restricted['NAZERA_TEST_MISSION_ID']=mission_id
            self._run_process("""
                import json, os, sqlite3, sys, tempfile, time
                from datetime import datetime, timezone
                from pathlib import Path
                from unittest.mock import patch
                import autonomous_engine as ae
                import autonomous_tools as at
                import engineering_execution as ex
                import engineering_runtime as rt
                import managed_process
                import native_registry as nr
                import execution_authority as authority
                from security_control import SecurityDenied
                assert authority.RESTRICTED_SESSION is True
                mission_id=os.environ['NAZERA_TEST_MISSION_ID']
                mission=ae.get(mission_id)
                os.environ['NAZERA_SESSION_POLICY']='standard'
                assert authority.RESTRICTED_SESSION is True
                registry=nr.registry_path()
                assert not registry.exists()
                exe=Path(sys.executable).resolve()
                record={'path':str(exe),'sha256':nr.digest_file(exe),'version':'synthetic-fixture',
                        'templates':['mesh_rectangle'],'profile':'trusted-native','status':'approved',
                        'approved_at':datetime.now(timezone.utc).isoformat()}
                registry.parent.mkdir(parents=True,exist_ok=True)
                registry.write_text(json.dumps({'schema':1,'executables':{'gmsh':record}}),encoding='utf-8')
                assert nr.approved('gmsh',exe,'mesh_rectangle') is True
                effective=authority.autonomous_grant(mission)
                assert 'simulate' not in effective.capabilities
                db_path=authority.control().path
                def rows():
                    with sqlite3.connect(db_path) as db:
                        return (db.execute('SELECT COUNT(*) FROM executions').fetchone()[0],
                                db.execute("SELECT COUNT(*) FROM executions WHERE action='simulate'").fetchone()[0])
                before_caps=sqlite3.connect(db_path).execute(
                    'SELECT capabilities FROM grants WHERE mission=?',(mission_id,)).fetchone()[0]
                assert 'simulate' in json.loads(before_caps)  # legacy record is preserved
                before=rows()
                action={'kind':'simulate','reason':'synthetic denial',
                        'args':{'model':'mesh_rectangle','parameters':{}},'evidence':[]}
                def denied(callback):
                    try:callback()
                    except SecurityDenied:return
                    raise AssertionError('Restricted simulation request was not denied')
                with tempfile.TemporaryDirectory() as scratch_name:
                    scratch=Path(scratch_name).resolve()
                    runner=rt.Runner(scratch,scratch/'logs',time.monotonic()+10,
                                     approved={exe:'gmsh'},template='mesh_rectangle')
                    with patch('subprocess.Popen') as popen, \\
                         patch.object(managed_process,'start_windows') as windows_start:
                        denied(lambda:authority.request({'id':mission_id,'deadline':time.time()+300},
                                                        'simulate',action))
                        denied(lambda:authority.operator_call('simulate',action,
                                                              lambda:(_ for _ in ()).throw(AssertionError())))
                        def operator_session():
                            with authority.operator_session({'simulate'},set(),1,0):pass
                        denied(operator_session)
                        denied(lambda:authority.operator_leaf(
                            authority.OperatorSession('operator:synthetic',time.time()+300),
                            'simulate',action,lambda:None))
                        denied(lambda:ae._admit(mission_id,'action',action,kind='simulate'))
                        denied(lambda:at.execute(mission,action,scratch,scratch))
                        denied(lambda:ex.run(action,scratch))
                        denied(lambda:runner.call(exe,['-c','pass'],scratch,'synthetic-denial'))
                        popen.assert_not_called()
                        windows_start.assert_not_called()
                assert rows()==before, (before,rows())
                after_caps=sqlite3.connect(db_path).execute(
                    'SELECT capabilities FROM grants WHERE mission=?',(mission_id,)).fetchone()[0]
                assert after_caps==before_caps
                assert authority.operator_call('calculate',{'expression':'2+2'},
                                                lambda:at.arithmetic('2+2')) == 4
                assert rows()[0]==before[0]+1
                assert rows()[1]==before[1]
            """,restricted)

    def test_startup_policy_is_captured_and_unknown_values_fail_closed(self):
        code=("import os,restricted_policy as p; os.environ['NAZERA_SESSION_POLICY']='standard'; "
              "assert p.native_simulation_denied()")
        env={**os.environ,'NAZERA_SESSION_POLICY':'restricted'}
        result=subprocess.run([sys.executable,'-B','-c',code],env=env,capture_output=True,text=True,timeout=10)
        self.assertEqual(result.returncode,0,result.stderr)
        env={**os.environ,'NAZERA_SESSION_POLICY':'unexpected'}
        result=subprocess.run([sys.executable,'-B','-c',code],env=env,capture_output=True,text=True,timeout=10)
        self.assertEqual(result.returncode,0,result.stderr)

    def test_all_seven_templates_denied_at_public_and_internal_execution(self):
        native=[name for name,definition in specs.MODELS.items() if 'openfoam' not in definition['tools']]
        self.assertEqual(len(native),7)
        with patch.object(policy,'RESTRICTED_SESSION',True),tempfile.TemporaryDirectory() as td:
            for name in native+['diffusion_1d']:
                action={'model':name,'parameters':specs.defaults(name)}
                with self.subTest(template=name):
                    with self.assertRaises(SecurityDenied):ex.run(action,Path(td))
                    with self.assertRaises(SecurityDenied):ex._run_impl(action,Path(td))

    def test_ten_native_command_variants_denied_before_any_process_launch(self):
        variants=[
            ('freecad',['-c'], 'freecad',"exec(compile(open('model.py').read(),'model.py','exec'))"),
            ('gmsh',['mesh.geo','-2','-format','msh2','-o','mesh.msh','-nt','1','-v','3'],'gmsh-rectangle',None),
            ('gmsh',['bar.geo','-3','-format','msh2','-o','bar.msh','-nt','1','-v','3'],'gmsh-bar','bar_mesh_fem'),
            ('calculix',['-i','bar'],'ccx-bar','axial_bar'),
            ('ngspice',['-b','rc.cir'],'ngspice-rc','rc_charge'),
            ('openmodelica',['run.mos'],'openmodelica-decay','first_order_decay'),
            ('paraview',['integrate.py'],'paraview-integral','volume_integral'),
            ('openfoam',['--host','tcp://127.0.0.1:2375','create','--name','stage','--pull','never','--network','none'],'foam-create','diffusion_1d'),
            ('openfoam',['--host','tcp://127.0.0.1:2375','cp','case/.','stage:/input'],'foam-copy','diffusion_1d'),
            ('openfoam',['--host','tcp://127.0.0.1:2375','run','--name','job','--pull','never','--network','none'],'foam-run','diffusion_1d'),
        ]
        self.assertEqual(len(variants),10)
        with patch.object(policy,'RESTRICTED_SESSION',True),tempfile.TemporaryDirectory() as td,\
             patch.object(rt.subprocess,'Popen') as launch:
            scratch=Path(td).resolve();exe=Path(sys.executable).resolve()
            for index,(tool,args,label,template) in enumerate(variants):
                runner=rt.Runner(scratch,scratch/f'logs-{index}',time.monotonic()+20,approved={exe:tool},template=template or 'mesh_rectangle')
                with self.subTest(label=label),self.assertRaises(SecurityDenied):
                    runner.call(exe,args,scratch,label,docker=label.startswith('foam-'))
            launch.assert_not_called()

    def test_registry_change_and_environment_change_cannot_relax_live_policy(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td).resolve();exe=root/'solver.exe';exe.write_bytes(b'synthetic solver')
            registry=root/'approved-executables.json'
            approved={'schema':1,'executables':{'gmsh':{
                'path':str(exe),'sha256':nr.digest_file(exe),'version':'fixture',
                'templates':['mesh_rectangle'],'profile':'trusted-native','status':'approved',
                'approved_at':'2026-01-01T00:00:00+00:00'}}}
            with patch.object(policy,'RESTRICTED_SESSION',True),patch.object(nr,'registry_path',return_value=registry),\
                 patch.dict(os.environ,{'NAZERA_SESSION_POLICY':'standard'}):
                registry.write_text('{"schema":1,"executables":{}}',encoding='utf-8')
                self.assertFalse(nr.approved('gmsh',exe,'mesh_rectangle'))
                registry.write_text(json.dumps(approved),encoding='utf-8')
                self.assertTrue(nr.approved('gmsh',exe,'mesh_rectangle'))
                self.assertTrue(policy.native_simulation_denied())
                with self.assertRaises(SecurityDenied):ex.run({'model':'mesh_rectangle','parameters':{}},root)

    def test_ui_api_and_historical_grants_cannot_enable_simulation(self):
        with tempfile.TemporaryDirectory() as td,isolated_storage(td),\
             patch.object(at.engineering,'available_models',return_value=list(specs.MODELS)):
            with patch.object(policy,'RESTRICTED_SESSION',False):
                mission=ae.create('synthetic historical mission',limits={'local':1},engineering=True)
                mission=ae.claim(mission['id'])
            with patch.object(policy,'RESTRICTED_SESSION',True):
                with patch.object(at.engineering,'available_models') as detect:
                    with self.assertRaises(ValueError):ae.create('synthetic Restricted policy',engineering=True)
                    detect.assert_not_called()
                self.assertNotIn('simulate',ae.decision_state({**mission,'engineering_models':['rc_charge']})['allowed_actions'])
                self.assertNotIn('rc_charge',ae.decision_prompt({**mission,'engineering_models':['rc_charge']}))
                action={'kind':'simulate','reason':'synthetic','args':{'model':'rc_charge','parameters':{}},'evidence':[]}
                with self.assertRaises(ExecutionError):ae.validate({**mission,'engineering_models':['rc_charge']},action)
                with self.assertRaises(SecurityDenied):ae._admit(mission['id'],'action',action,kind='simulate')
                with patch.object(ae,'get') as load:
                    with self.assertRaises(SecurityDenied):at.execute(mission,action,Path(td),Path(td))
                    load.assert_not_called()
                with self.assertRaises(SecurityDenied):at._execute_impl(mission,action,Path(td),Path(td))

    def test_positive_control_non_simulator_calculation_remains_available(self):
        with tempfile.TemporaryDirectory() as td,isolated_storage(td),patch.object(policy,'RESTRICTED_SESSION',True):
            mission=ae.create('synthetic positive control',mode='demo')
            action={'kind':'calculate','reason':'synthetic positive control',
                    'args':{'expression':'2+2','unit':'1'},'evidence':[]}
            normalized=ae.validate(mission,action)
            self.assertEqual(normalized['kind'],'calculate')
            self.assertEqual(at.arithmetic('2+2'),4)


if __name__=='__main__':
    unittest.main()
