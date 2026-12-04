import base64, json, os, tempfile, time, unittest
from pathlib import Path
from unittest.mock import Mock, patch
import engine as e, python_lab as lab
from lab.runner import run as runner
from storage_fixtures import isolated_storage

PROGRAM={'code':"import os, json\nfrom pathlib import Path\np=Path(os.environ['STUDIO_OUTPUT'])/'results.json'\np.write_text(json.dumps({'sum':sum(i*i for i in range(10))}))", 'tests':"import os, json\nfrom pathlib import Path\nassert json.loads((Path(os.environ['STUDIO_OUTPUT'])/'results.json').read_text())['sum']==285"}
IMAGE_ID='sha256:'+'1'*64
HOST='unix:///var/run/docker.sock'

class LabTest(unittest.TestCase):
    def test_production_lab_cannot_be_enabled_by_image_environment(self):
        from security_control import SecurityDenied
        with patch.dict(os.environ,{'NAZERA_LAB_IMAGE_ID':IMAGE_ID}),patch.object(lab,'_run_impl') as effect:
            self.assertFalse(lab.status()['ready'])
            with self.assertRaisesRegex(SecurityDenied,'lab_runtime_not_qualified'):
                lab.run(PROGRAM,[],Path('must-not-exist'))
            effect.assert_not_called()

    def test_sandbox_flags(self):
        a=lab.command(['docker','--host',HOST],'test','test-input',IMAGE_ID)
        self.assertEqual(a[:4],['docker','--host',HOST,'run'])
        self.assertEqual(a[-1],IMAGE_ID)
        for flag,value in [('--network','none'),('--cap-drop','ALL'),('--memory','1g'),('--pull','never'),('--user','65534:65534')]: self.assertEqual(a[a.index(flag)+1],value)
        self.assertIn('--read-only',a);self.assertEqual(a[a.index('--volumes-from')+1],'test-input:ro');self.assertNotIn('--mount',a);self.assertNotIn('--privileged',a);self.assertNotIn('-e',a)
    def test_input_transfer_uses_docker_volume_without_host_share(self):
        with tempfile.TemporaryDirectory() as td,patch.object(lab.subprocess,'run') as command:
            command.return_value.returncode=0
            lab.stage_inputs(['docker'],'test-input',Path(td),IMAGE_ID)
            create,copy=(call.args[0] for call in command.call_args_list)
            self.assertEqual(create[1],'create')
            self.assertEqual(create[-1],IMAGE_ID)
            self.assertEqual(create[create.index('--mount')+1],'type=volume,target=/input,volume-nocopy')
            self.assertEqual(copy,['docker','cp',os.path.join(td,'.'),'test-input:/input'])

    def test_run_uses_resolved_id_for_both_containers_and_records_provenance(self):
        context=Mock(returncode=0,stdout=HOST)
        inspect=Mock(returncode=0,stdout=IMAGE_ID+' linux')
        accepted=Mock(returncode=0)
        result={'files':{'sample.txt':'YQ=='},'stages':[
            {'stage':'main','exit_code':0,'log':''},{'stage':'tests','exit_code':0,'log':''},
        ]}
        with tempfile.TemporaryDirectory() as td,patch.dict(os.environ),patch.object(
            lab.shutil,'which',return_value='docker',
        ),patch.object(lab.subprocess,'run',side_effect=[context,inspect,accepted,accepted,accepted]) as cli,patch.object(
            lab,'bounded_run',return_value=result,
        ) as run:
            os.environ['NAZERA_LAB_IMAGE_ID']=IMAGE_ID
            attempt=Path(td)/'attempt'
            summary=lab._run_impl(PROGRAM,[],attempt)
            self.assertEqual(json.loads((attempt/'execution.json').read_text(encoding='utf-8')),summary)
        inspection,create,copy,cleanup=(call.args[0] for call in cli.call_args_list[1:])
        self.assertEqual(inspection[-1],IMAGE_ID)
        self.assertEqual(create[-1],IMAGE_ID)
        self.assertEqual(run.call_args.args[0][-1],IMAGE_ID)
        for command in (inspection,create,copy,cleanup,run.call_args.args[0]):
            self.assertEqual(command[:3],['docker','--host',HOST])
        self.assertEqual(summary['image_id'],IMAGE_ID)
        self.assertTrue(summary['success'])

    def test_approved_id_is_inspected_and_mismatch_is_rejected(self):
        with patch.dict(os.environ,{'NAZERA_LAB_IMAGE_ID':IMAGE_ID}),patch.object(
            lab.subprocess,'run',side_effect=[Mock(returncode=0,stdout=HOST),
                                             Mock(returncode=0,stdout='sha256:'+'2'*64+' linux')],
        ) as cli:
            with self.assertRaisesRegex(RuntimeError,'ID-ul aprobat'):lab.lab_image('docker')
        self.assertEqual(cli.call_args.args[0][-1],IMAGE_ID)

    def test_remote_daemon_and_malformed_approval_are_rejected(self):
        with patch.dict(os.environ,{'NAZERA_LAB_IMAGE_ID':IMAGE_ID}),patch.object(
            lab.subprocess,'run',return_value=Mock(returncode=0,stdout='ssh://remote.invalid'),
        ) as cli:
            with self.assertRaisesRegex(RuntimeError,'context Docker local'):lab.lab_image('docker')
            self.assertEqual(cli.call_count,1)
            cli.reset_mock()
            with patch.dict(os.environ,{'NAZERA_LAB_IMAGE_ID':lab.IMAGE}):
                with self.assertRaisesRegex(RuntimeError,'ID complet'):lab.lab_image('docker')
            cli.assert_not_called()
    def test_no_docker_no_host_execution(self):
        with tempfile.TemporaryDirectory() as d,patch.object(lab.shutil,'which',return_value=None),patch.object(lab.subprocess,'Popen') as popen:
            with self.assertRaisesRegex(RuntimeError,'gazdă'):lab._run_impl(PROGRAM,[],Path(d)/'attempt')
            popen.assert_not_called()
    def test_runner_fixed_fixture(self):
        # Only known test fixture executed locally; production runs exclusively in Docker.
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);inp=p/'input';inp.mkdir();(inp/'data').mkdir();work=p/'work';work.mkdir()
            (inp/'main.py').write_text(PROGRAM['code']);(inp/'tests.py').write_text(PROGRAM['tests'])
            result=runner(inp,work);s=lab.decode_result(result,p/'export')
            self.assertTrue(s['success']);self.assertEqual(json.loads((p/'export/results.json').read_text())['sum'],285)
            (inp/'tests.py').write_text('assert False')
            self.assertFalse(lab.decode_result(runner(inp,work),p/'failed')['success'])
    def test_reject_traversal_and_empty_artifact(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/'output';st=[{'stage':'main','exit_code':0,'log':''},{'stage':'tests','exit_code':0,'log':''}]
            with self.assertRaises(ValueError):lab.decode_result({'stages':st,'files':{'../oops.csv':'YQ=='}},out)
            self.assertFalse(lab.decode_result({'stages':st,'files':{}},out)['success'])
            self.assertFalse((Path(d)/'oops.csv').exists())
    def test_syntax_validation(self):
        with self.assertRaises(SyntaxError):lab.spec({'code':'def :','tests':'assert True'})
    def test_dataset_and_lab_retry_end_to_end(self):
        with tempfile.TemporaryDirectory() as d,isolated_storage(d),patch.object(lab,'status',return_value={'ready':True}),patch.object(e,'ollama',return_value=json.dumps(PROGRAM)),patch.object(lab,'run') as run:
            def fake(program,inputs,attempt):
                attempt.mkdir(parents=True);self.assertIn('measurements.csv',[n for n,_ in inputs]);self.assertEqual(next(p for n,p in inputs if n=='measurements.csv').read_bytes(),b'x,y\n1,2\n')
                if run.call_count==1:return {'success':False,'stages':[{'stage':'main','exit_code':1,'log':'NameError'}],'files':[]}
                (attempt/'output').mkdir();(attempt/'output'/'results.json').write_text('{"sum":285}')
                return {'success':True,'stages':[{'stage':'main','exit_code':0,'log':''},{'stage':'tests','exit_code':0,'log':''}],'files':['results.json']}
            run.side_effect=fake
            m={'id':'0123456789ab','title':'Lab test','mode':'live','goal':'Compute','status':'approval','events':[],'providers':['lab'],'tasks':[dict(id='calc',title='Compute',prompt='Compute',provider='lab',deps=[],status='pending')]};e.save(m)
            e.upload_dataset(m['id'],'measurements.csv',base64.b64encode(b'x,y\n1,2\n').decode())
            with self.assertRaises(ValueError):e.upload_dataset(m['id'],'../secret.txt','YQ==')
            e.start(m['id'])
            for _ in range(300):
                final=e.get(m['id'])
                if final['status'] in ('done','failed') and m['id'] not in e.ACTIVE:break
                time.sleep(.02)
            self.assertEqual(final['status'],'done');self.assertEqual(run.call_count,2);self.assertTrue(any(x.endswith('results.json') for x in e.artifacts(m['id'])))
