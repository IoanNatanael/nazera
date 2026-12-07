"""R-II-06/07/08. Docker effects are mocks; no daemon is contacted."""
import inspect
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch
from types import SimpleNamespace
import python_lab as lab
import docker_stage_lifecycle as life
import execution_authority as auth
from security_control import SecurityDenied

IMAGE='sha256:'+'1'*64
CID='2'*64
VOL='3'*64
PROGRAM={'code':'print(1)','tests':'assert True'}
PROFILE={'--pull':'never','--network':'none','--cap-drop':'ALL','--security-opt':'no-new-privileges','--user':'65534:65534','--memory':'1g','--memory-swap':'1g','--cpus':'1','--pids-limit':'64','--ipc':'none','--log-driver':'none','--restart':'no','--cgroupns':'private'}

class StagingTests(unittest.TestCase):
    def assert_profile(self,args):
        for k,v in PROFILE.items():
            self.assertEqual(args.count(k),1,k);self.assertEqual(args[args.index(k)+1],v,k)
        for k in ('--read-only','--no-healthcheck'):self.assertEqual(args.count(k),1,k)

    def test_rstg_01_stage_only_protection_mutation(self):
        good=lab.security_profile()
        self.assert_profile(lab.command(['docker'],'work','stage',IMAGE))
        with tempfile.TemporaryDirectory() as td,patch.object(lab.subprocess,'run',return_value=Mock(returncode=0)) as run:
            lab.stage_inputs(['docker'],'stage',Path(td),IMAGE)
            self.assert_profile(run.call_args_list[0].args[0])
            for k in (*PROFILE,'--read-only','--no-healthcheck'):
                with self.subTest(flag=k):
                    mutant=good.copy();idx=mutant.index(k);del mutant[idx:idx+(2 if k in PROFILE else 1)]
                    run.reset_mock()
                    with patch.object(lab,'security_profile',return_value=mutant):lab.stage_inputs(['docker'],'stage',Path(td),IMAGE)
                    with self.assertRaises(AssertionError):self.assert_profile(run.call_args_list[0].args[0])
                    self.assert_profile(lab.command(['docker'],'work','stage',IMAGE))

    def scenario(self,*,revoke=False,volume_left=False):
        def cli(args,lc,phase):
            lc.begin(phase+'_pending',**({'stage_attempted':True} if phase=='create' else {}))
            if phase=='create':lc.acknowledged('create_acknowledged',stage_id=CID);return CID.encode()
            if phase=='inspect':
                lc.acknowledged('inspect_acknowledged')
                return json.dumps([{'Id':CID,'Name':'/'+lc.state['containers'][1],'Image':IMAGE,'State':{'Running':False,'Status':'created','Pid':0},'Mounts':[{'Type':'volume','Driver':'local','Destination':'/input','RW':True,'Name':VOL}]}]).encode()
            self.assertEqual(args[-1],CID+':/input')
            if revoke:raise SecurityDenied('revoked_during_copy')
            lc.acknowledged('copy_acknowledged');return b''
        result={'files':{'sample.txt':'YQ=='},'stages':[{'stage':'main','exit_code':0,'log':''},{'stage':'tests','exit_code':0,'log':''}]}
        with tempfile.TemporaryDirectory() as td,patch.object(lab,'lab_image',return_value=(['docker'],IMAGE)),patch.object(life,'tracked_cli',side_effect=cli) as cli_mock,patch.object(life,'exact_absent',side_effect=lambda d,k,i:not(volume_left and k=='volume')),patch.object(lab,'remove_container') as rm,patch.object(lab,'bounded_run',return_value=result) as run,patch.object(auth,'recheck'):
            attempt=Path(td)/'attempt'
            if revoke or volume_left:
                with self.assertRaisesRegex(RuntimeError,'cleanup uncertain'):lab._run_impl(PROGRAM,[],attempt,checked=True,docker_executable='docker')
            else:self.assertTrue(lab._run_impl(PROGRAM,[],attempt,checked=True,docker_executable='docker')['success'])
            receipt=json.loads((attempt/'runtime.json').read_text())
            self.assertEqual(receipt['stage_id'],CID);self.assertEqual(receipt['input_volume'],VOL)
            self.assertEqual(receipt['cleanup'],'uncertain' if revoke or volume_left else 'container_and_volume_absence_verified')
            self.assertIs(receipt['daemon_uncertain'],revoke)
            if revoke:run.assert_not_called();self.assertEqual(rm.call_count,1)
            else:run.assert_called_once();self.assertEqual(rm.call_count,2)
            self.assertEqual([x.args[2] for x in cli_mock.call_args_list],['create','inspect','copy'])

    def test_rstg_02_revoked_copy_and_uncertain_cleanup(self):self.scenario(revoke=True)
    def test_rstg_02_volume_remaining(self):self.scenario(volume_left=True)
    def test_rstg_02_acknowledged_clean_positive(self):self.scenario()

    def test_rstg_02_create_timeout_never_certifies_late_daemon(self):
        with tempfile.TemporaryDirectory() as td:
            lc=life.Lifecycle(Path(td)/'receipt.json','work','stage',IMAGE)
            p=Mock();p.poll.return_value=None
            with patch.object(life.subprocess,'Popen',return_value=p),patch.object(auth,'tracked_launch',side_effect=lambda launch,cancel:(launch(),'fixture')),patch.object(auth,'current',return_value=SimpleNamespace(seconds=0)),patch.object(auth,'recheck'),patch.object(auth,'untrack'):
                with self.assertRaisesRegex(RuntimeError,'timeout_daemon_uncertain'):life.tracked_cli(['docker','create'],lc,'create')
            p.kill.assert_called_once();p.wait.assert_called_once_with(timeout=5)
            with patch.object(life,'exact_absent',return_value=True):
                with self.assertRaises(RuntimeError):life.cleanup(['docker'],lc,Mock())
            self.assertTrue(lc.state['daemon_uncertain']);self.assertEqual(lc.state['cleanup'],'uncertain')

    def test_rstg_02_revocation_at_launch_fence(self):
        with tempfile.TemporaryDirectory() as td:
            lc=life.Lifecycle(Path(td)/'receipt.json','work','stage',IMAGE)
            with patch.object(auth,'tracked_launch',side_effect=SecurityDenied('revoked')),patch.object(life.subprocess,'Popen') as launch:
                with self.assertRaises(SecurityDenied):life.tracked_cli(['docker','create'],lc,'create')
                launch.assert_not_called()
            self.assertTrue(lc.state['daemon_uncertain'])

    def test_rstg_02_cancellation_cannot_acknowledge_success(self):
        with tempfile.TemporaryDirectory() as td:
            lc=life.Lifecycle(Path(td)/'receipt.json','work','stage',IMAGE)
            p=Mock();p.poll.return_value=0;p.returncode=0
            def tracked(launch,cancel):
                h=launch();cancel(h);return h,'fixture'
            with patch.object(life.subprocess,'Popen',return_value=p),patch.object(auth,'tracked_launch',side_effect=tracked),patch.object(auth,'current',return_value=SimpleNamespace(seconds=5)),patch.object(auth,'recheck'),patch.object(auth,'untrack'):
                with self.assertRaises(SecurityDenied):life.tracked_cli(['docker','create'],lc,'create')
            self.assertTrue(lc.state['daemon_uncertain']);self.assertIsNone(lc.state['stage_id'])

    def test_rlab_02_denial_mutation(self):
        with patch.object(lab,'_run_impl') as effect:
            with self.assertRaises(SecurityDenied):lab.run(PROGRAM,[],Path('unused'))
            effect.assert_not_called()
            source=inspect.getsource(lab.run)
            mutant=source.replace("raise SecurityDenied('lab_runtime_not_qualified')","return _run_impl(program,inputs,attempt)")
            self.assertNotEqual(source,mutant)
            ns=dict(lab.__dict__);exec(compile(mutant,'<synthetic-mutant>','exec'),ns)
            ns['run'](PROGRAM,[],Path('unused'));effect.assert_called_once()

class HistoricalLabTests(unittest.TestCase):
    def test_rlab_01_historical_request_and_preexisting_grant(self):
        import autonomous_engine as ae
        from storage_fixtures import isolated_storage
        with tempfile.TemporaryDirectory() as td,isolated_storage(td):
            raw={'kind':'lab','reason':'synthetic','args':PROGRAM,'evidence':[]}
            with patch.object(lab,'status',return_value={'ready':True}):
                m=ae.create('historical synthetic',lab=True);mid=m['id'];ae.claim(mid)
                state=ae.begin_decision(mid);action=ae.validate(state,raw)
            self.assertTrue(ae.get(mid)['lab'])
            self.assertNotIn('lab',ae.decision_state(ae.get(mid))['allowed_actions'])
            self.assertNotIn('lab args',ae.decision_prompt(ae.get(mid)).lower())
            self.assertNotIn('lab',auth.autonomous_grant(ae.get(mid)).capabilities)
            with self.assertRaises(ae.errors.ExecutionError):ae.validate(ae.get(mid),raw)
            before=ae.get(mid)
            with self.assertRaises(SecurityDenied):ae.begin_action(mid,action,{})
            self.assertEqual(before['used'],ae.get(mid)['used']);self.assertEqual(before['inflight'],ae.get(mid)['inflight'])
            # Simulate a durable legacy checkpoint created before this correction.
            with patch.object(lab,'status',return_value={'ready':True}):ae.begin_action(mid,action,{})
            before=ae.get(mid)
            with patch.object(ae.SecurityControl,'reserve') as reserve:
                with self.assertRaises(SecurityDenied):ae.admit_action(mid,action)
                reserve.assert_not_called()
            self.assertEqual(before['inflight'],ae.get(mid)['inflight']);self.assertTrue(ae.get(mid)['lab'])

    def test_rlab_01_classic_preflight_before_artifact_read(self):
        import engine
        with patch.object(engine,'lab_inputs') as inputs:
            with self.assertRaises(SecurityDenied):engine.lab_task({}, {},'synthetic',Path('unused'))
            inputs.assert_not_called()

    def test_rlab_01_benchmark_recheck_denied_before_persistence(self):
        import intelligence_lab as il
        with patch.object(il,'get') as get,patch.object(il,'evaluate') as evaluate,patch.object(il,'db') as db:
            with self.assertRaises(ValueError):il.recheck('historical-fixture')
            get.assert_not_called();evaluate.assert_not_called();db.assert_not_called()
