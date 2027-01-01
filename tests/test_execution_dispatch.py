"""End-to-end host admission tests with temporary data and synthetic effects."""
import sqlite3
import tempfile
import threading
import unittest
from unittest.mock import patch
import autonomous_engine as ae
import autonomous_tools as at
from security_control import SecurityControl, SecurityDenied
from storage_fixtures import isolated_storage

class DispatchTests(unittest.TestCase):
    def setUp(self):
        self.root=self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(isolated_storage(self.root))
        # Every disposable profile simulates a distinct process, not a way
        # to reset a consumed STOP flight inside one actual process. The
        # generic storage fixture already isolates the fast memory latch.
        import execution_authority as auth
        self.enterContext(patch.multiple(auth,_STOP_FLIGHT=threading.Lock(),
                                        _STOP_RESULT=None,_STOP_COMPLETE=threading.Event()))

    def pending(self,*,create_folder=True):
        mid=ae.create('synthetic',mode='demo')['id']
        ae.claim(mid)
        m=ae.begin_decision(mid)
        a=ae.validate(m,{'kind':'calculate','reason':'synthetic','args':{'expression':'2+2','unit':'1'},'evidence':[]})
        m=ae.begin_action(mid,a,{})
        root=ae.workspace(mid)
        folder=root/'steps'/m['inflight']['id']
        if create_folder:folder.mkdir(parents=True)
        return m,a,root,folder

    def test_adapter_rejects_modified_arguments_and_replay(self):
        m,a,root,folder=self.pending(create_folder=False)
        altered={**a,'args':{'expression':'9+9','unit':'1'}}
        ident=m['inflight']['id']
        # Match the actual run loop: exclusive capture, canonical action
        # record, durable execution binding, then close before finalization.
        with ae.safe.capture_result(root,m['id'],ident) as capture:
            ae.safe.write_text(root,'steps/'+ident+'/action.json',ae.dump(ae.journal.action_summary(a)),exclusive=True)
            with patch.object(at,'arithmetic',wraps=at.arithmetic) as effect:
                with self.assertRaises(SecurityDenied):
                    at.execute(m,altered,root,folder)
                effect.assert_not_called()
                result=at.execute(m,a,root,folder)
                self.assertEqual(effect.call_count,1)
                with self.assertRaises(SecurityDenied):
                    at.execute(m,a,root,folder)
                self.assertEqual(effect.call_count,1)
        self.assertTrue(capture.closed)
        sec=ae.get(m['id'])['inflight']['security_execution']
        with patch.object(ae,'save',side_effect=sqlite3.OperationalError('synthetic interruption')):
            with self.assertRaises(sqlite3.OperationalError):
                ae.finish_action(m['id'],ident,result,capture=capture)
        ledger=SecurityControl(ae.storage_paths.workspace_data()/'studio.sqlite')
        self.assertEqual(ledger.state(sec),'started')
        ae.finish_action(m['id'],ident,result,capture=capture)
        self.assertEqual(ledger.state(sec),'succeeded')
        self.assertEqual(len(ae.get(m['id'])['evidence']),1)

    def test_adapter_without_result_capture_denies_before_effect(self):
        m,a,root,folder=self.pending()
        with patch.object(at,'arithmetic') as effect:
            with self.assertRaisesRegex(ValueError,'^Result capture identity denied$'):
                at.execute(m,a,root,folder)
            effect.assert_not_called()
            # Even a missing capture cannot be used to retry a consumed lease.
            with self.assertRaises(SecurityDenied):
                at.execute(m,a,root,folder)
            effect.assert_not_called()
        fresh=ae.get(m['id'])
        self.assertEqual(fresh['evidence'],[])
        ledger=SecurityControl(ae.storage_paths.workspace_data()/'studio.sqlite')
        self.assertEqual(ledger.state(fresh['inflight']['security_execution']),'started')

    def test_direct_model_without_checkpoint_denied(self):
        m=ae.create('synthetic')
        with patch.object(at,'urlopen') as effect:
            with self.assertRaises(SecurityDenied):
                at.invoke(m,'local','arbitrary',True)
            effect.assert_not_called()

    def test_missing_lease_cannot_finalize_success(self):
        m,a,root,folder=self.pending()
        with self.assertRaises(SecurityDenied):
            ae.finish_action(m['id'],m['inflight']['id'],{'summary':'forged','files':[],'usage':{},'review':None})
        self.assertEqual(ae.get(m['id'])['evidence'],[])

    def test_revocation_prevents_real_adapter_dispatch(self):
        m,a,root,folder=self.pending()
        ledger=SecurityControl(ae.storage_paths.workspace_data()/'studio.sqlite')
        ledger.revoke_mission(m['id'])
        with patch.object(at,'arithmetic') as effect:
            with self.assertRaises(SecurityDenied):
                at.execute(m,a,root,folder)
            effect.assert_not_called()

    def test_classic_direct_model_and_cross_engine_exclusion(self):
        import engine
        m={'id':'0123456789ab','mode':'live','goal':'synthetic','providers':[],
           'status':'planning','events':[],'tasks':[],'budget':2}
        with patch.object(engine,'urlopen') as effect:
            with self.assertRaises(SecurityDenied):
                engine.ollama('unapproved')
            effect.assert_not_called()
        engine.save(m,admit=True)
        other=ae.create('synthetic',mode='demo')
        with self.assertRaises((SecurityDenied,ValueError)):
            ae.claim(other['id'])
        from execution_authority import classic_call
        with patch.object(engine,'ollama',return_value='synthetic response') as effect:
            self.assertEqual(engine.classic_model(m,'approved'),'synthetic response')
            with self.assertRaises(SecurityDenied):
                engine.classic_model(m,'approved')
            self.assertEqual(effect.call_count,1)
        with self.assertRaises(SecurityDenied):
            classic_call(m['id'],'research',{'query':'unauthorized'},lambda:self.fail('unexpected effect'),route='crossref')
        m['status']='approval';engine.save(m)
        ae.claim(other['id'])

    def test_native_cli_is_fail_closed(self):
        import engine
        with patch.object(engine.subprocess,'run') as effect:
            with self.assertRaises(SecurityDenied):
                engine.cli_response('codex','synthetic',ae.storage_paths.workspace_data())
            effect.assert_not_called()

    def test_provider_effect_requires_authority_and_is_single_use(self):
        import execution_authority as auth
        import gemini_api as g
        import external_providers as xp
        with patch.object(g,'urlopen') as net,patch.object(xp,'request') as remote:
            with self.assertRaises(SecurityDenied):
                g.generate('unapproved',model='gemini-4-hydrogen')
            with self.assertRaises(SecurityDenied):
                xp.generate('groq','a','unapproved',{}, {})
            net.assert_not_called();remote.assert_not_called()
        def effect():
            auth.provider_sink('groq:a','synthetic',{})
            with self.assertRaises(SecurityDenied):
                auth.provider_sink('groq:a','synthetic',{})
            return 'ok'
        self.assertEqual(auth.operator_call('delegate',{'prompt':'synthetic'},effect,route='groq:a'),'ok')

    def test_provider_effect_rejects_changed_prompt(self):
        import execution_authority as auth
        def effect():
            with self.assertRaises(SecurityDenied):
                auth.provider_sink('groq:a','changed',{})
            return 'blocked'
        self.assertEqual(auth.operator_call('delegate',{'prompt':'synthetic'},effect,route='groq:a'),'blocked')

    def test_emergency_stop_is_model_independent_and_latched(self):
        import execution_authority as auth
        import threading
        events=[]
        with patch.object(auth,'_STOP',threading.Event()),patch.object(auth,'_LIVE',{}):
            def effect():
                obj,token=auth.tracked_launch(lambda:'synthetic-process',lambda h:events.append(h))
                result=auth.emergency_stop()
                self.assertTrue(result['stopped'])
                self.assertTrue(result['persisted'])
                self.assertEqual(events,['synthetic-process'])
                self.assertEqual(auth.emergency_stop(),result)
                self.assertEqual(events,['synthetic-process'])
                with self.assertRaises(SecurityDenied):
                    auth.tracked_launch(lambda:events.append('unexpected'),lambda h:None)
                auth.untrack(token)
            with self.assertRaises(SecurityDenied):
                auth.operator_call('calculate',{'fixture':True},effect)
            self.assertTrue(auth.control().status()['stopped'])
            self.assertEqual(events,['synthetic-process'])
            with self.assertRaises(SecurityDenied):
                auth.operator_call('calculate',{'fixture':False},lambda:events.append('unexpected'))
            self.assertEqual(events,['synthetic-process'])

    def test_operator_configuration_excludes_active_execution(self):
        import execution_authority as auth
        marker=[]
        m,a,root,folder=self.pending()
        with self.assertRaises(SecurityDenied):
            auth.operator_configuration(lambda:marker.append('unexpected'))
        self.assertEqual(marker,[])
        ae.interrupt(m['id'])
        auth.operator_configuration(lambda:marker.append('operator'))
        self.assertEqual(marker,['operator'])

    def test_unknown_effect_cannot_be_replayed_in_new_operator_session(self):
        import execution_authority as auth
        import quotas
        seen=[]
        def interrupted():
            auth.provider_sink('gemini:gemini-4-hydrogen','synthetic',{'timeout_seconds':15})
            row=quotas.reserve('gemini-4-hydrogen',100,execution_id=auth.current().execution_id)
            auth.record_quota('gemini:gemini-4-hydrogen','gemini:'+str(row))
            auth.begin_transport()
            seen.append('dispatch')
            raise TimeoutError('synthetic')
        with self.assertRaises(TimeoutError):
            auth.operator_call('delegate',{'prompt':'synthetic'},interrupted,route='gemini:gemini-4-hydrogen')
        auth.startup_recover()
        def replay():
            auth.provider_sink('gemini:gemini-4-hydrogen','synthetic',{'timeout_seconds':10})
            seen.append('duplicate')
        with self.assertRaises(SecurityDenied):
            auth.operator_call('delegate',{'prompt':'synthetic'},replay,route='gemini:gemini-4-hydrogen')
        self.assertEqual(seen,['dispatch'])

    def test_quota_reservation_rolls_back_duplicate_execution_link(self):
        import quotas
        ident='synthetic-reservation'
        quotas.reserve_external_mission('mission',3,execution_id=ident)
        with self.assertRaises(quotas.QuotaError):
            quotas.reserve_external_mission('mission',3,execution_id=ident)
        with quotas.connection() as c:
            self.assertEqual(quotas.mission_count(c,'mission'),1)
            self.assertEqual(c.execute('SELECT count(*) FROM quota_execution_links').fetchone()[0],1)

    def test_transport_requires_durable_quota_receipt_and_is_single_use(self):
        import execution_authority as auth
        import quotas
        def effect():
            auth.provider_sink('gemini:gemini-4-hydrogen','synthetic',{})
            with self.assertRaises(SecurityDenied):auth.begin_transport()
            with self.assertRaises(SecurityDenied):auth.record_quota('gemini:gemini-4-hydrogen','gemini:1')
            row=quotas.reserve('gemini-4-hydrogen',100,execution_id=auth.current().execution_id)
            auth.record_quota('gemini:gemini-4-hydrogen','gemini:'+str(row))
            auth.begin_transport()
            with self.assertRaises(SecurityDenied):auth.begin_transport()
            return 'ok'
        self.assertEqual(auth.operator_call('delegate',{'prompt':'synthetic'},effect,route='gemini:gemini-4-hydrogen'),'ok')

    def test_scope_and_mutated_arguments_match_consumed_lease(self):
        import execution_authority as auth
        m,a,root,folder=self.pending()
        f=ae.admit_action(m['id'],a)['inflight']
        ident=f['security_execution'];seconds=f['security_seconds']
        for changed in ({**a,'args':{'expression':'99','unit':'1'}},{}):
            with self.assertRaises(SecurityDenied):
                with auth.scope(m['id'],ident,a['kind'],seconds=seconds,args=changed,refs=a['evidence']):pass
        with auth.scope(m['id'],ident,a['kind'],seconds=seconds,args=a,refs=a['evidence']) as active:
            self.assertIs(auth.recheck(),active)
            active.arguments['args']['expression']='99'
            with self.assertRaises(SecurityDenied):auth.recheck()

    def test_stop_marker_blocks_effect_before_watchdog_or_database_update(self):
        import execution_authority as auth,stop_signal
        import threading
        m,a,root,folder=self.pending()
        f=ae.admit_action(m['id'],a)['inflight']
        with patch.object(auth,'_STOP',threading.Event()):
            with auth.scope(m['id'],f['security_execution'],a['kind'],seconds=f['security_seconds'],args=a,refs=a['evidence']):
                stop_signal.request(ae.storage_paths.workspace_data())
                self.assertTrue(auth.is_stopped())
                self.assertFalse(auth.control().status()['stopped'])
                with self.assertRaises(SecurityDenied):auth.recheck()
            auth.startup_recover()
            self.assertTrue(auth.control().status()['stopped'])
            with self.assertRaises(SecurityDenied):auth.operator_call('calculate',{},lambda:self.fail('unexpected'))

    def test_recovery_cannot_clear_idle_leaf_of_live_operator_session(self):
        import execution_authority as auth
        with auth.operator_session({'calculate'},set(),2,0) as session:
            with self.assertRaises(SecurityDenied):auth.startup_recover()
            self.assertEqual(auth.control().activity(),(session.owner,'operator'))
            self.assertEqual(auth.operator_leaf(session,'calculate',{'fixture':1},lambda:7),7)
        auth.startup_recover()
        self.assertIsNone(auth.control().activity())

    def test_memory_delete_excluded_while_mission_active(self):
        import semantic_memory as memory
        memory.add('fixture','ordinary synthetic text',embed=lambda batch:[[1.,0.] for _ in batch])
        m,a,root,folder=self.pending()
        with self.assertRaises(SecurityDenied):memory.delete('fixture')
        self.assertEqual(memory.status()['indexes'][0]['chunks'],1)
        ae.interrupt(m['id'])
        self.assertEqual(memory.delete('fixture'),1)
