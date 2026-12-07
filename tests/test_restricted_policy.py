"""Restricted-session simulator denial; all effects and approvals are synthetic."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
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
