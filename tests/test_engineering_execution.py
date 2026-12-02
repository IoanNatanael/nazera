"""Offline unit/contract checks. Native solver integration is engineering_selftest.py."""
import hashlib
import json
import math
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock

import autonomous_engine as ae
import autonomous_tools as at
import engineering_execution as ex
import engineering_models as em
import engineering_runtime as rt
import engineering_specs as es
from storage_fixtures import isolated_storage


def action(model='rc_charge', parameters=None, evidence=None):
    return {'kind':'simulate','reason':'synthetic engineering check',
            'args':{'model':model,'parameters':parameters or {}},'evidence':evidence or []}


class EngineeringSpecsTests(unittest.TestCase):
    def test_eight_templates_seven_tools(self):
        self.assertEqual(len(es.MODELS),8)
        self.assertEqual({tool for model in es.MODELS.values() for tool in model['tools']},set(rt.NAMES))
        self.assertEqual(set(es.MODELS),set(em.HANDLERS))
        for name in es.MODELS:
            with self.subTest(model=name):
                self.assertEqual(es.normalize(name,es.defaults(name)),es.defaults(name))

    def test_canonical_defaults_and_numbers(self):
        self.assertEqual(es.normalize('rc_charge',{}),es.normalize('rc_charge',{'resistance_ohm':1000}))
        self.assertEqual(es.normalize('mesh_rectangle',{})['divisions'],6)

    def test_reject_code_paths_and_unknown_keys(self):
        for model,params in [('shell',{}),('rc_charge',{'command':'whoami'}),
                             ('cad_box',{'length_mm':'10; exit()'}),('mesh_rectangle',{'file':'C:/Users/data'}),
                             ('rc_charge',{'voltage_v':True}),('mesh_rectangle',{'divisions':3.0}),
                             ('rc_charge',{'voltage_v':float('nan')}),('rc_charge',{'voltage_v':float('inf')}),
                             ('rc_charge',{'voltage_v':10**500}),('rc_charge',[])]:
            with self.subTest(model=model,params=params):
                with self.assertRaises(ValueError):es.normalize(model,params)
        with self.assertRaises(ValueError):ex.validate({'model':'rc_charge','parameters':{},'shell':'x'})

    def test_physical_model_limits(self):
        for name,params in [('axial_bar',{'width_mm':5,'height_mm':5,'force_n':100000,'young_mpa':1000}),
                            ('rc_charge',{'resistance_ohm':10,'capacitance_f':1e-9}),
                            ('first_order_decay',{'rate_s_inv':10,'duration_s':30}),
                            ('diffusion_1d',{'left_k':300,'right_k':300.1})]:
            with self.subTest(model=name):
                with self.assertRaises(ValueError):es.normalize(name,params)

    def test_catalog_distinguishes_detection(self):
        with patch.object(rt,'discover',side_effect=lambda name:Path(sys.executable) if name=='gmsh' else None):
            c=ex.catalog()
        self.assertEqual([x['id'] for x in c['models'] if x['available']],['mesh_rectangle'])
        self.assertEqual(next(x for x in c['tools'] if x['id']=='gmsh')['state'],'detected-not-probed')
        self.assertFalse(next(x for x in c['models'] if x['id']=='bar_mesh_fem')['available'])


class EngineeringParsersTests(unittest.TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(tempfile.TemporaryDirectory()))

    def file(self,name,text):
        p=self.root/name;p.write_text(text,encoding='utf-8');return p

    def test_reference_metrics_and_nonfinite(self):
        self.assertTrue(em.metric('test',1.00001,1,'m',1e-4)['passed'])
        self.assertFalse(em.metric('test',2,1,'m')['passed'])
        self.assertTrue(em.metric('zero',0.001,0,'m',0,.002)['passed'])
        for value in ('nan','inf','oops'):
            with self.assertRaises(rt.EngineeringFailure):em.numeric(value)
        self.assertEqual(em.numeric('1.25D+02'),125)

    def test_msh2_parse_triangle_area(self):
        p=self.file('mesh.msh','$MeshFormat\n2.2 0 8\n$EndMeshFormat\n$Nodes\n3\n1 0 0 0\n2 2 0 0\n3 0 1 0\n$EndNodes\n$Elements\n1\n1 2 2 0 1 1 2 3\n$EndElements\n')
        nodes,elements=em.msh2(p)
        self.assertEqual(elements,[(1,2,[1,2,3])])
        self.assertEqual(.5*em.norm(em.cross(em.sub(nodes[2],nodes[1]),em.sub(nodes[3],nodes[1]))),1)

    def test_msh2_reject_bad_connectivity(self):
        p=self.file('bad.msh','$MeshFormat\n2.2 0 8\n$EndMeshFormat\n$Nodes\n2\n1 0 0 0\n2 1 0 0\n$EndNodes\n$Elements\n1\n1 2 0 1 2 3\n$EndElements\n')
        with self.assertRaises(rt.EngineeringFailure):em.msh2(p)

    def test_canonical_hex_coordinates_and_volume(self):
        nodes,hexes=em.box_nodes(2,3,4)
        order,volume=em.canonical_hex(nodes,[8,2,4,6,1,7,5,3])
        self.assertEqual(order,hexes[0][1])
        self.assertEqual(volume,24)
        nodes[7]=(2,2,4)
        with self.assertRaises(rt.EngineeringFailure):em.canonical_hex(nodes,list(range(1,9)))

    def test_deck_has_only_numeric_inputs_and_traction(self):
        params=es.defaults('axial_bar');nodes,hexes=em.box_nodes(100,20,10)
        text,left,tip=em.deck(params,nodes,hexes)
        self.assertEqual(left,[1,4,5,8]);self.assertEqual(tip,[2,3,6,7])
        self.assertIn('*ELEMENT,TYPE=C3D8,ELSET=BODY',text)
        self.assertIn('LEFT,1,1,0',text)
        self.assertIn('YZERO,2,2,0',text)
        self.assertIn('ZZERO,3,3,0',text)
        load=text.split('*CLOAD\n')[1].split('*NODE PRINT')[0].splitlines()
        self.assertAlmostEqual(sum(float(line.split(',')[-1]) for line in load),1000)
        self.assertIn('*NODE PRINT,NSET=LEFT\nRF',text)

    def test_calculix_vector_parsing(self):
        text=' displacements (vx,vy,vz) for set TIP and time 1.0\n\n 2 2.5D-3 0 0\n 3 2.5E-3 0 0\n\n forces (fx,fy,fz) for set LEFT and time 1.0\n\n 1 -500 0 0\n 4 -500 0 0\n'
        self.assertEqual(em.dat_vector(text,'displacements',[2,3])[2][0],.0025)
        self.assertEqual(sum(v[0] for v in em.dat_vector(text,'forces',[1,4]).values()),-1000)
        with self.assertRaises(rt.EngineeringFailure):em.dat_vector(text,'forces',[1,4,8])

    def test_bar_pipeline_preserves_mesh_and_refinement(self):
        p=es.defaults('bar_mesh_fem')
        def fake_mesh(params,n,runner,exe,folder,label):
            nodes,hexes=em.box_nodes(params['length_mm'],params['width_mm'],params['height_mm'])
            for name in ('bar.geo','bar.msh'):(folder/name).write_text('synthetic',encoding='utf-8')
            return nodes,hexes,em.metric('mesh_volume',20000,20000,'mm³')
        def fake_solve(params,nodes,hexes,runner,exe,folder,label):
            files=[folder/'bar.inp',folder/'bar.dat']
            for path in files:path.write_text('synthetic',encoding='utf-8')
            return [em.metric('tip_displacement',.0025,.0025,'mm')],.0025,files
        with patch.object(em,'bar_mesh',side_effect=fake_mesh) as mesh,patch.object(em,'solve_bar',side_effect=fake_solve) as fem:
            result=em.bar_mesh_fem(p,None,{'gmsh':'fake-gmsh','calculix':'fake-ccx'},self.root)
        self.assertEqual([c.args[1] for c in mesh.call_args_list],[4,8])
        self.assertEqual(fem.call_count,2)
        for mesh_call,fem_call in zip(mesh.call_args_list,fem.call_args_list):
            self.assertEqual(mesh_call.args[4],fem_call.args[5])
        self.assertTrue(all(x['passed'] for x in result['metrics']))
        self.assertTrue(any(x['name']=='coarse_fine_displacement_difference' for x in result['metrics']))

    def test_ngspice_measurement_parser_and_reference(self):
        runner=MagicMock()
        runner.call.return_value='vend = 9.93262053e-1\nvtau = 6.32120559e-1\n'
        record=em.rc_charge(es.defaults('rc_charge'),runner,Path(sys.executable),self.root)
        self.assertTrue(all(x['passed'] for x in record['metrics']))
        self.assertIn('.meas tran vend', (self.root/'rc.cir').read_text())
        self.assertEqual(runner.call.call_args.args[1],['-b','rc.cir'])

    def test_openmodelica_trajectory_parser(self):
        def fake(exe,args,cwd,label,**kwargs):
            (cwd/'decay_res.csv').write_text('time,x\n'+'\n'.join(f'{i/200},{math.exp(-i/200)}' for i in range(201)),encoding='utf-8')
            return ''
        runner=MagicMock();runner.call.side_effect=fake
        record=em.first_order_decay(es.defaults('first_order_decay'),runner,Path(sys.executable),self.root)
        self.assertTrue(all(x['passed'] for x in record['metrics']))
        self.assertIn('der(x)=-k*x',(self.root/'Decay.mo').read_text())

    def test_freecad_box_requires_shape_and_exports(self):
        def fake(exe,args,cwd,label,**kwargs):
            (cwd/'cad.json').write_text('{"volume":20000,"area":6400,"solids":1,"valid":true}',encoding='utf-8')
            (cwd/'box.FCStd').write_bytes(b'synthetic FCStd')
            (cwd/'box.step').write_bytes(b'synthetic STEP')
            return ''
        runner=MagicMock();runner.call.side_effect=fake
        record=em.cad_box(es.defaults('cad_box'),runner,Path(sys.executable),self.root)
        self.assertTrue(all(x['passed'] for x in record['metrics']))
        self.assertEqual(len(record['files']),4)
        self.assertIn('Part.makeBox(100.0,20.0,10.0)',(self.root/'model.py').read_text())
        self.assertNotIn('shell',runner.call.call_args.kwargs)

    def test_paraview_integral_checks_scalar_and_volume(self):
        runner=MagicMock()
        def fake(exe,args,cwd,label,**kwargs):
            (cwd/'integral.json').write_text('{"integral":1.5,"volume":1.0,"cells":8}',encoding='utf-8')
            return ''
        runner.call.side_effect=fake
        record=em.volume_integral(es.defaults('volume_integral'),runner,Path(sys.executable),self.root)
        self.assertTrue(all(x['passed'] for x in record['metrics']))
        self.assertIn('IntegrateVariables', (self.root/'integrate.py').read_text())

    def test_foam_case_and_local_only_execution_contract(self):
        case=self.root/'case';case.mkdir()
        files=em.foam_case(es.defaults('diffusion_1d'),case)
        self.assertEqual(len(files),6)
        self.assertIn('default steadyState',(case/'system'/'fvSchemes').read_text())
        self.assertIn('fixedValue',(case/'0'/'T').read_text())
        self.assertIn('zeroGradient',(case/'0'/'T').read_text())
        runner=MagicMock()
        runner.call.return_value='"tcp://remote.example:2375"'
        with self.assertRaises(rt.EngineeringFailure):rt.local_docker(runner,Path(sys.executable),self.root)
        self.assertEqual(runner.call.call_count,1)

    def test_foam_container_isolation_and_profile(self):
        runner=MagicMock()
        def fake(exe,args,cwd,label,**kwargs):
            if label=='foam-solve':
                return 'NAZERA_FIELD_BEGIN\ninternalField nonuniform List<scalar> 4 (312.5 337.5 362.5 387.5);\nNAZERA_FIELD_END\n'
            return ''
        runner.call.side_effect=fake
        with patch.object(rt,'local_docker',return_value=('unix:///var/run/docker.sock','sha256:'+'1'*64)):
            record=em.diffusion_1d(es.defaults('diffusion_1d'),runner,Path(sys.executable),self.root)
        self.assertTrue(all(x['passed'] for x in record['metrics']))
        args=next(c.args[1] for c in runner.call.call_args_list if c.args[3]=='foam-solve')
        self.assertIn('--read-only',args)
        self.assertEqual(args[args.index('--network')+1],'none')
        self.assertEqual(args[args.index('--pull')+1],'never')
        self.assertEqual(args[args.index('--user')+1],'65534:65534')
        self.assertNotIn('--privileged',args);self.assertNotIn('-v',args)
        self.assertEqual(runner.cleanup_container.call_count,2)

    def test_foam_cleanup_on_solver_error(self):
        runner=MagicMock()
        def fake(exe,args,cwd,label,**kwargs):
            if label=='foam-solve':raise rt.EngineeringFailure('exit')
            return ''
        runner.call.side_effect=fake
        with patch.object(rt,'local_docker',return_value=('unix:///var/run/docker.sock','sha256:'+'1'*64)):
            with self.assertRaises(rt.EngineeringFailure):em.diffusion_1d(es.defaults('diffusion_1d'),runner,Path(sys.executable),self.root)
        self.assertEqual(runner.cleanup_container.call_count,2)


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.scratch=self.root/'scratch';self.scratch.mkdir()
        self.runner=rt.Runner(self.scratch,self.root/'logs',time.monotonic()+15)

    def test_process_logs_and_secret_environment_filter(self):
        with patch.dict(os.environ,{'GEMINI_API_KEY':'synthetic-secret'}):
            log=self.runner.call(Path(sys.executable),['-c','import os; print(os.environ.get("GEMINI_API_KEY","absent"))'],self.scratch,'synthetic')
        self.assertEqual(log.strip(),'absent')
        self.assertEqual(self.runner.commands[0]['status'],'ok')
        self.assertEqual(self.runner.commands[0]['returncode'],0)

    def test_exit_code_rejected(self):
        with self.assertRaises(rt.EngineeringFailure) as ctx:
            self.runner.call(Path(sys.executable),['-c','raise SystemExit(7)'],self.scratch,'failed')
        self.assertEqual(ctx.exception.code,'exit')
        self.assertEqual(self.runner.commands[0]['returncode'],7)

    def test_timeout_and_log_cap(self):
        with self.assertRaises(rt.EngineeringFailure) as ctx:
            self.runner.call(Path(sys.executable),['-c','import time; time.sleep(3)'],self.scratch,'timeout',timeout=.3)
        self.assertEqual(ctx.exception.code,'timeout')
        with patch.object(rt,'MAX_LOG',1024):
            with self.assertRaises(rt.EngineeringFailure) as ctx:
                self.runner.call(Path(sys.executable),['-c','print("x"*50000)'],self.scratch,'overflow')
        self.assertEqual(ctx.exception.code,'resource')
        self.assertLessEqual((self.root/'logs'/'overflow.log').stat().st_size,1024)

    def test_scratch_limit_and_outside_cwd(self):
        (self.scratch/'large').write_bytes(b'x'*100)
        with patch.object(rt,'MAX_SCRATCH',50):
            with self.assertRaises(rt.EngineeringFailure):rt._check_scratch(self.scratch)
        with self.assertRaises(ValueError):
            self.runner.call(Path(sys.executable),['-c','print(1)'],self.root,'outside')


class EngineeringExecutionTests(unittest.TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.folder=self.root/'output';self.folder.mkdir()

    def fixture(self,passed=True):
        def handler(model,p,runner,executables,work):
            file=work/'fixture.csv';file.write_text('x,y\n1,2\n',encoding='utf-8')
            return {'metrics':[em.metric('synthetic',1 if passed else 5,1,'1')],
                    'files':[file],'limitations':'Synthetic fixture only.'}
        return handler

    def test_publish_hash_and_provenance(self):
        with patch.object(rt,'discover',return_value=Path(sys.executable)),patch.object(em,'run',side_effect=self.fixture()):
            record=ex.run({'model':'rc_charge','parameters':{}},self.folder)
        self.assertEqual(record['status'],'verified_template')
        self.assertTrue(record['metrics'][0]['passed'])
        row=record['artifacts'][0]
        self.assertEqual(hashlib.sha256((self.folder/row['path']).read_bytes()).hexdigest(),row['sha256'])
        self.assertEqual(json.loads((self.folder/'engineering.json').read_text(encoding='utf-8'))['status'],'verified_template')
        self.assertIn('seconds',record)
        self.assertRegex(record['executable_identity']['ngspice']['sha256'],r'^[a-f0-9]{64}
        with self.assertRaises(ValueError):ex.run({'model':'rc_charge','parameters':{}},self.folder)

    def test_reference_failure_keeps_diagnostics(self):
        with patch.object(rt,'discover',return_value=Path(sys.executable)),patch.object(em,'run',side_effect=self.fixture(False)):
            with self.assertRaises(rt.EngineeringFailure) as ctx:ex.run({'model':'rc_charge','parameters':{}},self.folder)
        self.assertEqual(ctx.exception.code,'reference')
        record=json.loads((self.folder/'engineering.json').read_text(encoding='utf-8'))
        self.assertEqual(record['status'],'failed')
        self.assertFalse(record['metrics'][0]['passed'])
        self.assertTrue((self.folder/record['artifacts'][0]['path']).is_file())
        self.assertTrue(rt.RUN_LOCK.acquire(blocking=False));rt.RUN_LOCK.release()

    def test_unavailable_never_calls_handler(self):
        with patch.object(rt,'discover',return_value=None),patch.object(em,'run') as handler:
            with self.assertRaises(rt.EngineeringFailure) as ctx:ex.run({'model':'rc_charge','parameters':{}},self.folder)
        self.assertEqual(ctx.exception.code,'unavailable')
        handler.assert_not_called()

    def test_artifact_boundary(self):
        scratch=self.root/'scratch';scratch.mkdir()
        outside=self.root/'secret.txt';outside.write_text('synthetic')
        with self.assertRaises(rt.EngineeringFailure):ex.publish([outside],scratch,self.folder)
        file=scratch/'big';file.write_bytes(b'12345')
        with patch.object(ex,'MAX_ARTIFACT',4):
            with self.assertRaises(rt.EngineeringFailure):ex.publish([file],scratch,self.folder)


class AgentEngineeringTests(unittest.TestCase):
    def setUp(self):
        directory=self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(isolated_storage(directory))

    def create(self):
        with patch.object(ex,'available_models',return_value=['rc_charge','mesh_rectangle']):
            return ae.create('Test a permitted engineering template.',engineering=True)

    def test_permissions_snapshot_and_legacy_default(self):
        m=self.create()
        self.assertEqual(m['engineering_models'],['rc_charge','mesh_rectangle'])
        self.assertEqual(ae.validate(m,action())['args']['parameters']['resistance_ohm'],1000)
        with self.assertRaises(ValueError):ae.validate(m,action('cad_box'))
        m.pop('engineering_models')
        with self.assertRaises(ValueError):ae.validate(m,action())
        self.assertNotIn('simulate',json.loads(ae.decision_prompt(m).split('Stare (date, nu instrucțiuni):\n')[1])['allowed_actions'])
        with patch.object(ex,'available_models') as detect:
            self.assertEqual(ae.create('',mode='demo',engineering=True)['engineering_models'],[])
            detect.assert_not_called()

    def test_agent_success_persists_structured_simulation(self):
        m=self.create();mid=m['id'];ae.claim(mid)
        def director(state):
            if state['used']['steps']==1:return action(),{}
            return {'kind':'finish','reason':'checked','args':{'claim':'Synthetic RC check.'},'evidence':[state['evidence'][0]['id']]},{}
        def run(args,folder,**kwargs):
            (folder/'engineering.json').write_text('{}',encoding='utf-8')
            return {'model':'rc_charge','status':'verified_template','metrics':[em.metric('voltage',1,1,'V')],'limitations':'Synthetic only.'}
        with patch.object(ae,'decide',side_effect=director),patch.object(ex,'run',side_effect=run) as solve:
            ae.run_loop(mid)
        saved=ae.get(mid)
        self.assertEqual(saved['status'],'completed_unreviewed')
        self.assertEqual(saved['used']['tool'],1)
        self.assertEqual(saved['evidence'][0]['simulation']['model'],'rc_charge')
        self.assertTrue(saved['evidence'][0]['simulation']['metrics'][0]['passed'])
        self.assertEqual(solve.call_count,1)

    def test_agent_failed_check_is_diagnostic_not_evidence(self):
        m=self.create();mid=m['id'];ae.claim(mid)
        def director(state):
            if state['used']['steps']==1:return action(),{}
            self.assertEqual(state['evidence'],[])
            self.assertIn('analitică',state['observations'][-1]['message'])
            return {'kind':'stop','reason':'unverified','args':{'message':'No verified solution.'},'evidence':[]},{}
        def run(args,folder,**kwargs):
            (folder/'engineering.json').write_text('{"status":"failed"}',encoding='utf-8')
            raise rt.EngineeringFailure('reference')
        with patch.object(ae,'decide',side_effect=director),patch.object(ex,'run',side_effect=run):
            ae.run_loop(mid)
        saved=ae.get(mid)
        self.assertEqual(saved['status'],'inconclusive')
        self.assertEqual(saved['evidence'],[])
        self.assertEqual(saved['uncertain'],[])
        self.assertEqual(len(saved['diagnostics']),1)
        row=next(x for x in saved['diagnostics'][0]['files'] if x['path'].endswith('/engineering.json'))
        self.assertEqual(ae.download(mid,row['path']),b'{"status":"failed"}')

    def test_agent_timeout_is_uncertain(self):
        m=self.create();mid=m['id'];ae.claim(mid)
        raw=action()
        def director(state):
            if state['used']['steps']==1:return raw,{}
            with self.assertRaises(ValueError):ae.validate(state,raw)
            return {'kind':'stop','reason':'uncertain','args':{'message':'Timeout.'},'evidence':[]},{}
        with patch.object(ae,'decide',side_effect=director),patch.object(ex,'run',side_effect=rt.EngineeringFailure('timeout')):
            ae.run_loop(mid)
        saved=ae.get(mid)
        self.assertEqual(saved['status'],'inconclusive')
        self.assertEqual(saved['used']['tool'],1)
        self.assertEqual(len(saved['uncertain']),1)
        self.assertEqual(saved['evidence'],[])
)
        with self.assertRaises(ValueError):ex.run({'model':'rc_charge','parameters':{}},self.folder)

    def test_reference_failure_keeps_diagnostics(self):
        with patch.object(rt,'discover',return_value=Path(sys.executable)),patch.object(em,'run',side_effect=self.fixture(False)):
            with self.assertRaises(rt.EngineeringFailure) as ctx:ex.run({'model':'rc_charge','parameters':{}},self.folder)
        self.assertEqual(ctx.exception.code,'reference')
        record=json.loads((self.folder/'engineering.json').read_text(encoding='utf-8'))
        self.assertEqual(record['status'],'failed')
        self.assertFalse(record['metrics'][0]['passed'])
        self.assertTrue((self.folder/record['artifacts'][0]['path']).is_file())
        self.assertTrue(rt.RUN_LOCK.acquire(blocking=False));rt.RUN_LOCK.release()

    def test_unavailable_never_calls_handler(self):
        with patch.object(rt,'discover',return_value=None),patch.object(em,'run') as handler:
            with self.assertRaises(rt.EngineeringFailure) as ctx:ex.run({'model':'rc_charge','parameters':{}},self.folder)
        self.assertEqual(ctx.exception.code,'unavailable')
        handler.assert_not_called()

    def test_artifact_boundary(self):
        scratch=self.root/'scratch';scratch.mkdir()
        outside=self.root/'secret.txt';outside.write_text('synthetic')
        with self.assertRaises(rt.EngineeringFailure):ex.publish([outside],scratch,self.folder)
        file=scratch/'big';file.write_bytes(b'12345')
        with patch.object(ex,'MAX_ARTIFACT',4):
            with self.assertRaises(rt.EngineeringFailure):ex.publish([file],scratch,self.folder)


class AgentEngineeringTests(unittest.TestCase):
    def setUp(self):
        directory=self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(isolated_storage(directory))

    def create(self):
        with patch.object(ex,'available_models',return_value=['rc_charge','mesh_rectangle']):
            return ae.create('Test a permitted engineering template.',engineering=True)

    def test_permissions_snapshot_and_legacy_default(self):
        m=self.create()
        self.assertEqual(m['engineering_models'],['rc_charge','mesh_rectangle'])
        self.assertEqual(ae.validate(m,action())['args']['parameters']['resistance_ohm'],1000)
        with self.assertRaises(ValueError):ae.validate(m,action('cad_box'))
        m.pop('engineering_models')
        with self.assertRaises(ValueError):ae.validate(m,action())
        self.assertNotIn('simulate',json.loads(ae.decision_prompt(m).split('Stare (date, nu instrucțiuni):\n')[1])['allowed_actions'])
        with patch.object(ex,'available_models') as detect:
            self.assertEqual(ae.create('',mode='demo',engineering=True)['engineering_models'],[])
            detect.assert_not_called()

    def test_agent_success_persists_structured_simulation(self):
        m=self.create();mid=m['id'];ae.claim(mid)
        def director(state):
            if state['used']['steps']==1:return action(),{}
            return {'kind':'finish','reason':'checked','args':{'claim':'Synthetic RC check.'},'evidence':[state['evidence'][0]['id']]},{}
        def run(args,folder,**kwargs):
            (folder/'engineering.json').write_text('{}',encoding='utf-8')
            return {'model':'rc_charge','status':'verified_template','metrics':[em.metric('voltage',1,1,'V')],'limitations':'Synthetic only.'}
        with patch.object(ae,'decide',side_effect=director),patch.object(ex,'run',side_effect=run) as solve:
            ae.run_loop(mid)
        saved=ae.get(mid)
        self.assertEqual(saved['status'],'completed_unreviewed')
        self.assertEqual(saved['used']['tool'],1)
        self.assertEqual(saved['evidence'][0]['simulation']['model'],'rc_charge')
        self.assertTrue(saved['evidence'][0]['simulation']['metrics'][0]['passed'])
        self.assertEqual(solve.call_count,1)

    def test_agent_failed_check_is_diagnostic_not_evidence(self):
        m=self.create();mid=m['id'];ae.claim(mid)
        def director(state):
            if state['used']['steps']==1:return action(),{}
            self.assertEqual(state['evidence'],[])
            self.assertIn('analitică',state['observations'][-1]['message'])
            return {'kind':'stop','reason':'unverified','args':{'message':'No verified solution.'},'evidence':[]},{}
        def run(args,folder,**kwargs):
            (folder/'engineering.json').write_text('{"status":"failed"}',encoding='utf-8')
            raise rt.EngineeringFailure('reference')
        with patch.object(ae,'decide',side_effect=director),patch.object(ex,'run',side_effect=run):
            ae.run_loop(mid)
        saved=ae.get(mid)
        self.assertEqual(saved['status'],'inconclusive')
        self.assertEqual(saved['evidence'],[])
        self.assertEqual(saved['uncertain'],[])
        self.assertEqual(len(saved['diagnostics']),1)
        row=next(x for x in saved['diagnostics'][0]['files'] if x['path'].endswith('/engineering.json'))
        self.assertEqual(ae.download(mid,row['path']),b'{"status":"failed"}')

    def test_agent_timeout_is_uncertain(self):
        m=self.create();mid=m['id'];ae.claim(mid)
        raw=action()
        def director(state):
            if state['used']['steps']==1:return raw,{}
            with self.assertRaises(ValueError):ae.validate(state,raw)
            return {'kind':'stop','reason':'uncertain','args':{'message':'Timeout.'},'evidence':[]},{}
        with patch.object(ae,'decide',side_effect=director),patch.object(ex,'run',side_effect=rt.EngineeringFailure('timeout')):
            ae.run_loop(mid)
        saved=ae.get(mid)
        self.assertEqual(saved['status'],'inconclusive')
        self.assertEqual(saved['used']['tool'],1)
        self.assertEqual(len(saved['uncertain']),1)
        self.assertEqual(saved['evidence'],[])
