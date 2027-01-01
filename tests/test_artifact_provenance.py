"""NZ116 actual isolated host ledger, checkpoint, safe IO and autonomous adapters.
No provider, native/lab process, server or actual workspace is used.
"""
from contextlib import closing
from copy import deepcopy
import hashlib
import importlib
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import time
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import Mock, patch
import uuid

import security_control as sc
import security_state
import safe_artifacts as safe
import execution_authority as auth
import storage_paths

class EngineeringFailure(Exception):pass

class ProvenanceTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base=Path(temp.name)
        self.path=self.base/'studio.sqlite'
        names=('autonomous_engine','autonomous_tools','experience_errors','benchmark_policy',
               'engineering_execution','data_engine','external_providers','gemini_api',
               'intelligence_lab','python_lab','quotas','research_tools','tool_ecosystem','engine',
               'capacity','export_guard')
        stubs={n:ModuleType(n) for n in names if n not in ('autonomous_engine','autonomous_tools','experience_errors')}
        stubs['benchmark_policy'].delivery=Mock()
        stubs['engineering_execution'].runtime=SimpleNamespace(EngineeringFailure=EngineeringFailure)
        stubs['engine'].MODEL='qwen3:4b'
        stubs['capacity'].group=lambda p,m:p+':'+m
        stubs['quotas'].QuotaError=type('QuotaError',(Exception,),{})
        self.lab=stubs['python_lab']
        self.lab.status=Mock(return_value={'ready':True})
        self.lab.spec=lambda x:x
        self.lab.INPUT_EXT={'.json','.txt','.csv'}
        self.lab.NAME=Mock()
        self.lab.run=Mock(side_effect=AssertionError('real lab forbidden'))
        self.lab.NAME.fullmatch=Mock(return_value=True)
        stubs['intelligence_lab'].parse=json.loads
        guard=stubs['export_guard']
        guard.checked_bytes=lambda b:b
        guard.checked_text=lambda s:s
        guard.diagnostic=str
        guard.permitted=lambda b:True
        p=patch.dict(sys.modules,stubs);p.start();self.addCleanup(p.stop)
        for n in ('autonomous_engine','autonomous_tools','experience_errors'):
            sys.modules.pop(n,None)
        self.ae=importlib.import_module('autonomous_engine')
        self.tools=self.ae.tools
        p=patch.object(storage_paths,'workspace_data',return_value=self.base);p.start();self.addCleanup(p.stop)
        p=patch.object(auth,'is_stopped',return_value=False);p.start();self.addCleanup(p.stop)
        for target in ('socket.socket','socket.getaddrinfo','socket.create_connection','subprocess.Popen'):
            p=patch(target,side_effect=AssertionError('real external effect forbidden'))
            mock=p.start();self.addCleanup(p.stop);self.addCleanup(mock.assert_not_called)
        m=self.create_fixture_mission()
        self.mid=m['id'];self.root=self.ae.workspace(self.mid)
        self.ae.claim(self.mid)
        self.assertTrue(auth.native_simulation_denied())
        with closing(security_state.connect(self.path)) as db:
            self.assertNotIn('result_binding',{r[1] for r in db.execute('PRAGMA table_info(executions)')})

    def create_fixture_mission(self):
        return self.ae.create('synthetic objective',limits={'steps':40,'local':20,'tool':24,'seconds':3600},
                              public_network=True,lab=True)

    def action(self,kind='calculate',args=None,refs=(),route=None):
        a={'kind':kind,'args':args if args is not None else {'expression':'2+3','unit':'m'},
           'evidence':list(refs),'route':route,'reason':'fixture'}
        a['fingerprint']=hashlib.sha256(self.ae.dump({'kind':kind,'args':a['args'],'evidence':sorted(a['evidence'])}).encode()).hexdigest()
        return a

    def pending(self,a,ident=None):
        ident=ident or uuid.uuid4().hex
        def op(c,m):
            self.ae.reserve(c,m,'steps')
            kind=a['kind']
            bucket=('local' if a['route']=='local' else 'cloud') if kind in ('delegate','review') else 'tool' if kind not in ('finish','stop') else None
            if bucket:self.ae.reserve(c,m,bucket)
            summary=self.ae.journal.action_summary(a)
            started=self.ae.event(c,m,'action_started',{'id':ident,'step':m['used']['steps'],
                'kind':kind,'route':summary['route'],'evidence':summary['evidence'],'action':summary})
            m['inflight']={'phase':'action','step':m['used']['steps'],'id':ident,
                'action':{k:a[k] for k in ('kind','route','evidence','fingerprint')},
                'started_event_seq':started,'security_action_binding':self.ae._action_binding(a)}
            m['attempts'].setdefault(a['fingerprint'],[]).append('running')
        return ident,self.ae.change(self.mid,op)

    def perform(self,a=None,*,finish=True,err=None,uncertain=False,prewrite=None,ident=None):
        a=a or self.action()
        ident,m=self.pending(a,ident)
        with safe.capture_result(self.root,self.mid,ident) as capture:
            safe.write_text(self.root,'steps/'+ident+'/action.json',self.ae.dump(self.ae.journal.action_summary(a)),exclusive=True)
            folder=self.root/'steps'/ident
            if a['kind']=='finish':
                m=self.ae.admit_action(self.mid,a);f=m['inflight']
                with auth.scope(self.mid,f['security_execution'],'finish',seconds=f['security_seconds'],args=a,refs=a['evidence']):
                    safe.bind_result_execution(self.mid,f['security_execution'],ident)
                    result=self.ae.final_report(m,a,self.root,folder)
            else:
                result=self.tools.execute(m,a,self.root,folder)
            if prewrite:prewrite(folder)
        current=self.ae.get(self.mid);execution=current['inflight']['security_execution']
        if finish:
            self.ae.finish_action(self.mid,ident,result=None if err else result,error=err,
                                  uncertain=uncertain,capture=capture)
        return ident,execution,result,capture

    def item(self):
        return self.ae.get(self.mid)['evidence'][-1]

    def checkpoint(self,callback):
        with self.ae.db() as c:
            c.execute('BEGIN IMMEDIATE')
            m=self.ae.load(c,self.mid);callback(m);self.ae.save(c,m)

    def denies(self,fn):
        with self.assertRaises((sc.SecurityDenied,ValueError,KeyError,OSError)):fn()

    def legacy_item(self,ident=None):
        ident=ident or uuid.uuid4().hex
        path='steps/'+ident+'/result.txt'
        digest=safe.write_text(self.root,path,'coherent legacy',exclusive=True)
        return {'id':ident,'kind':'calculate','summary':'coherent legacy','route':None,'evidence':[],
                'files':[{'path':path,'bytes':15,'sha256':digest}],'usage':{}}

    def test_h07_01_coherent_manifest_without_receipt_rejected(self):
        item=self.legacy_item()
        self.checkpoint(lambda m:m['evidence'].append(item))
        m=self.ae.get(self.mid)
        self.denies(lambda:self.tools.evidence_bundle(m,[item['id']],self.root,1000))
        self.denies(lambda:self.ae.download(self.mid,item['files'][0]['path']))
        self.assertEqual(self.ae.detail(self.mid)['evidence'],[])
        self.assertEqual(self.ae.decision_state(m)['evidence'],[])
        self.denies(lambda:self.ae.validate(m,{'kind':'inspect','reason':'x','args':{'path':item['files'][0]['path'],'offset':0,'count':4},'evidence':[item['id']]}))

    def test_h07_02_cross_mission_execution_action_and_checkpoint_identity(self):
        ident,execution,_,_=self.perform()
        item=self.item()
        m=self.ae.get(self.mid)
        for key in ('id','execution_id'):
            forged={**item,key:'f'*32}
            self.denies(lambda:self.tools.verified_record(m,forged,'evidence',self.root))
        self.denies(lambda:auth.control().result_receipt('f'*32,execution,ident,'evidence'))
        self.denies(lambda:auth.control().result_receipt(self.mid,execution,'f'*32,'evidence'))
        self.denies(lambda:auth.control().result_receipt(self.mid,execution,ident,'review'))
        # Exact live capture but a manipulated checkpoint cannot be sealed.
        ident2,execution2,result,capture=self.perform(self.action(args={'expression':'8+9','unit':'m'}),finish=False)
        self.checkpoint(lambda v:v['inflight']['action'].update(evidence=[ident]))
        self.denies(lambda:self.ae.finish_action(self.mid,ident2,result=result,capture=capture))
        self.assertEqual(auth.control().state(execution2),'started')

    def test_h07_03_role_path_size_hash_summary_and_file_identity(self):
        self.perform()
        item=self.item();m=self.ae.get(self.mid)
        for key,value in [('path','steps/'+item['id']+'/other.txt'),('bytes',10),('sha256','0'*64)]:
            forged=deepcopy(item);forged['files'][-1][key]=value
            self.denies(lambda:self.tools.verified_record(m,forged,'evidence',self.root))
        self.denies(lambda:self.tools.verified_record(m,{**item,'summary':'forged'},'evidence',self.root))
        row=item['files'][-1];path=self.root/row['path']
        data=path.read_bytes()
        path.write_bytes(b'changed')
        self.denies(lambda:self.ae.download(self.mid,row['path']))
        path.write_bytes(data)
        # Replacing with identical bytes still changes object identity.
        replacement=path.with_name('replacement')
        replacement.write_bytes(data);replacement.replace(path)
        self.denies(lambda:self.ae.download(self.mid,row['path']))

    def test_h07_04_failed_and_uncertain_diagnostic_only(self):
        for i,uncertain in enumerate((False,True)):
            ident,execution,_,_=self.perform(self.action(args={'expression':str(i)+'+7','unit':'m'}),
                                            err='synthetic failure',uncertain=uncertain)
            m=self.ae.get(self.mid);item=m['diagnostics'][-1]
            self.assertEqual(m['evidence'],[])
            receipt=auth.control().result_receipt(self.mid,execution,ident,'diagnostic')
            self.assertEqual(receipt['terminal_state'],'uncertain' if uncertain else 'failed')
            self.assertTrue(self.ae.download(self.mid,item['files'][-1]['path']))
            self.denies(lambda:self.tools.verified_record(m,item,'evidence',self.root))
            self.denies(lambda:auth.control().result_receipt(self.mid,execution,ident,'review'))
        self.assertEqual(len(self.ae.detail(self.mid)['diagnostics']),2)

    def test_h07_05_live_capture_crash_pre_finalize_and_preexisting(self):
        ident,execution,result,_=self.perform(finish=False)
        self.denies(lambda:auth.control().result_receipt(self.mid,execution,ident,'evidence'))
        self.ae.interrupt(self.mid)
        self.denies(lambda:auth.control().result_receipt(self.mid,execution,ident,'evidence'))
        forged={'id':ident,'execution_id':execution,'kind':'calculate','route':None,'summary':result['summary'],'files':result['files'],'evidence':[],'usage':{}}
        self.checkpoint(lambda m:m['evidence'].append(forged))
        self.denies(lambda:self.ae.download(self.mid,result['files'][-1]['path']))
        with self.assertRaises((OSError,ValueError)):
            with safe.capture_result(self.root,self.mid,ident):pass

    def test_h07_06_partial_restore_and_unattributed_file(self):
        self.perform()
        item=self.item();m=self.ae.get(self.mid)
        self.checkpoint(lambda v:v.update(evidence=[]))
        self.denies(lambda:self.ae.download(self.mid,item['files'][-1]['path']))
        self.checkpoint(lambda v:v['evidence'].append(item))
        (self.root/item['files'][0]['path']).unlink()
        self.denies(lambda:self.ae.download(self.mid,item['files'][-1]['path']))
        self.assertEqual(self.ae.detail(self.mid)['evidence'],[])
        ident,execution,_,_=self.perform(self.action(args={'expression':'9+1','unit':'m'}),
                                      prewrite=lambda p:(p/'unknown.txt').write_text('not a captured write'))
        self.assertEqual(auth.control().state(execution),'uncertain')
        self.denies(lambda:auth.control().result_receipt(self.mid,execution,ident,'evidence'))

    def test_h07_07_legacy_terminal_and_anchor_inconsistent(self):
        ledger=auth.control()
        req=sc.ExecutionRequest.create(self.mid,'calculate',{'fixture':'old'},seconds=1)
        lease=ledger.reserve(req);ledger.dispatch(lease,req)
        ledger.finalize(lease.execution_id,sc.ExecutionOutcome('succeeded',True))
        self.denies(lambda:ledger.result_receipt(self.mid,lease.execution_id,'f'*32,'evidence'))
        self.perform()
        self.denies(lambda:auth.control().result_receipt(self.mid,lease.execution_id,'f'*32,'evidence'))
        with closing(sqlite3.connect(self.path)) as db:
            with db:db.execute('UPDATE executions SET result_binding=NULL WHERE id=?',(self.item()['execution_id'],))
        self.denies(lambda:auth.control())
        self.denies(lambda:self.ae.detail(self.mid))

    def test_h07_08_positive_consume_inspect_review_report_and_download(self):
        ident,execution,_,_=self.perform()
        m=self.ae.get(self.mid);item=self.item()
        self.assertEqual(auth.control().result_receipt(self.mid,execution,ident,'evidence')['terminal_state'],'succeeded')
        row=item['files'][-1]
        self.assertIn(b'"value": 5.0',self.ae.download(self.mid,row['path']))
        self.assertIn('5.0',self.tools.evidence_bundle(m,[ident],self.root,2500)[0])
        self.assertEqual(self.ae.detail(self.mid)['evidence'],[item])
        self.assertEqual(self.ae.decision_state(m)['evidence'][0]['id'],ident)
        a=self.ae.validate(m,{'kind':'inspect','reason':'fixture','args':{'path':row['path'],'offset':0,'count':120},'evidence':[ident]})
        inspect_id,_,_,_=self.perform(a)
        self.assertEqual(self.item()['id'],inspect_id)
        self.checkpoint(lambda v:v.update(director='gemini:gemini-2.5-flash'))
        a=self.action('review',{'claim':'fixture claim'},[ident],'local')
        with patch.object(self.tools,'invoke',return_value=(json.dumps({'verdict':'pass','findings':'fixture review'}),{'requests':1})):
            review_id,_,_,_=self.perform(a)
        m=self.ae.get(self.mid)
        self.assertEqual(self.ae.matching_review(m,'fixture claim',[ident])['id'],review_id)
        finish=self.action('finish',{'claim':'fixture claim'},[ident])
        self.perform(finish)
        detail=self.ae.detail(self.mid)
        self.assertEqual(detail['status'],'completed')
        self.assertIn(b'fixture claim',self.ae.download(self.mid,detail['report']['path']))

    def test_h07_09_forged_review_finish_lab_and_inspect_no_effect(self):
        ident,_,_,_=self.perform()
        item=self.item()
        self.checkpoint(lambda m:m.update(director='gemini:fixture',require_review=True))
        self.checkpoint(lambda m:m['reviews'].append({'id':ident,'execution_id':item['execution_id'],
            'verdict':'pass','claim':'fake','evidence':[ident],'route':'local','findings':'fake','files':item['files']}))
        m=self.ae.get(self.mid)
        self.assertIsNone(self.ae.matching_review(m,'fake',[ident]))
        self.denies(lambda:self.ae.final_report(m,self.action('finish',{'claim':'fake'},[ident]),self.root,self.root/'unused'))
        self.checkpoint(lambda v:v['evidence'][0].update(summary='mutated'))
        m=self.ae.get(self.mid)
        for kind,args in [('lab',{'code':'pass','tests':'pass'}),('inspect',{'path':item['files'][-1]['path'],'offset':0,'count':10})]:
            self.denies(lambda:self.tools._execute_impl(m,self.action(kind,args,[ident]),self.root,self.root/'unused'))
        self.lab.run.assert_not_called()

    def test_h07_10_commit_rollback_no_receipt_crossref_gate_preserved(self):
        ident,execution,result,capture=self.perform(finish=False)
        with patch.object(self.ae,'save',side_effect=RuntimeError('synthetic checkpoint failure')):
            with self.assertRaises(RuntimeError):self.ae.finish_action(self.mid,ident,result=result,capture=capture)
        self.assertEqual(auth.control().state(execution),'started')
        self.denies(lambda:auth.control().result_receipt(self.mid,execution,ident,'evidence'))
        self.assertEqual(self.ae.get(self.mid)['evidence'],[])
        req=sc.ExecutionRequest.create(self.mid,'research',{'query':'synthetic'},destination='crossref',seconds=1)
        self.denies(lambda:auth.control().reserve(req))
        self.assertEqual(len(self.ae.get(self.mid)['evidence']),0)

    def test_h07_11_unconfirmed_success_and_review_not_in_context(self):
        item=self.legacy_item()
        review={'id':uuid.uuid4().hex,'verdict':'pass','claim':'FAKE_CLAIM',
                'evidence':[item['id']],'route':'local','findings':'FAKE_FINDINGS','files':item['files']}
        def forge(m):
            m['evidence'].append(item);m['reviews'].append(review)
            m['observations'] += [{'kind':'action_success','message':'FAKE_SUCCESS'},
                                  {'kind':'review_pass','message':'FAKE_PASS'}]
        self.checkpoint(forge)
        raw=self.ae.get(self.mid)
        state=self.ae.decision_state(raw)
        self.assertEqual(state['evidence'],[])
        self.assertEqual(state['reviews'],[])
        self.assertEqual(state['recent_observations'],[{'kind':'history','provenance':'UNCONFIRMED'}])
        detail=self.ae.detail(self.mid)
        self.assertEqual(detail['evidence'],[])
        self.assertEqual(detail['reviews'],[])
        self.assertEqual(detail['observations'],state['recent_observations'])
        self.assertNotIn('FAKE_',self.ae.decision_prompt(raw))
        self.assertNotIn('FAKE_',self.ae.dump(detail))
        self.assertEqual(self.ae.get(self.mid),raw)

    def test_h07_12_arbitrary_kind_and_event_payload_never_projected(self):
        marker='UNTRUSTED_RESULT_TEXT'
        def forge(m):
            m['observations']=[{'kind':'budget','message':marker},{'kind':marker,'message':marker}]
            m['uncertain']=[{'kind':marker,'id':marker,'step':marker,'reason':marker}]
            m['reason']=marker;m['attempts']={marker:['success']}
            m['invented_result']={'verdict':'pass','message':marker}
        self.checkpoint(forge)
        with self.ae.db() as c:
            m=self.ae.load(c,self.mid)
            for kind in ('action_finished','completed','started',marker):
                self.ae.event(c,m,kind,{'reason':marker,'status':'completed','review_verdict':'pass'})
        raw=self.ae.get(self.mid)
        detail=self.ae.detail(self.mid)
        self.assertNotIn(marker,self.ae.decision_prompt(raw))
        self.assertNotIn(marker,self.ae.dump(detail))
        self.assertEqual(detail['attempts'],{})
        self.assertEqual(detail['uncertain'],[{'provenance':'UNCONFIRMED'}])
        self.assertTrue(all(e['detail']=={'provenance':'HISTORICAL_UNCONFIRMED'} for e in detail['events']))
        self.assertNotIn('completed',[e['kind'] for e in detail['events']])
        self.assertNotIn('action_finished',[e['kind'] for e in detail['events']])
        with self.ae.db() as c:
            self.assertEqual(c.execute("SELECT COUNT(*) FROM agent_events WHERE mission=? AND payload LIKE ?",
                                       (self.mid,'%'+marker+'%')).fetchone()[0],4)
        self.assertEqual(self.ae.get(self.mid),raw)

    def test_h07_13_report_invalid_absent_or_dependency_missing_consistent(self):
        ident,_,_,_=self.perform()
        self.perform(self.action('finish',{'claim':'fixture claim'},[ident]))
        valid=self.ae.get(self.mid)
        self.assertEqual(self.ae.detail(self.mid)['status'],'completed_unreviewed')
        def check_unconfirmed():
            raw=self.ae.get(self.mid)
            detail=self.ae.detail(self.mid)
            brief=next(e for e in self.ae.list_missions() if e['id']==self.mid)
            for view in (detail,brief):
                self.assertEqual(view['status'],'interrupted')
                self.assertEqual(view['provenance'],'UNCONFIRMED')
                self.assertIn({'role':'report','status':'UNCONFIRMED'},view['provenance_unconfirmed'])
            self.assertIsNone(detail['report'])
            self.assertEqual(self.ae.get(self.mid),raw)
        self.checkpoint(lambda m:m['report'].update(sha256='0'*64))
        check_unconfirmed()
        self.checkpoint(lambda m:m.update(report=deepcopy(valid['report']),evidence=[]))
        check_unconfirmed()
        self.checkpoint(lambda m:m.update(report=None,evidence=deepcopy(valid['evidence'])))
        check_unconfirmed()

    def test_h07_14_valid_report_independent_of_legacy_diagnostic(self):
        ident,_,_,_=self.perform()
        self.perform(self.action('finish',{'claim':'fixture claim'},[ident]))
        diag=self.legacy_item()
        self.checkpoint(lambda m:(m['diagnostics'].append(diag),m.update(status='completed')))
        raw=self.ae.get(self.mid)
        detail=self.ae.detail(self.mid)
        brief=next(e for e in self.ae.list_missions() if e['id']==self.mid)
        for view in (brief,detail):
            self.assertEqual(view['status'],'completed_unreviewed')
            self.assertIn({'role':'diagnostic','id':diag['id'],'status':'UNCONFIRMED'},view['provenance_unconfirmed'])
            self.assertNotEqual(view.get('provenance'),'UNCONFIRMED')
        self.assertEqual(detail['report'],raw['report'])
        self.assertEqual(detail['diagnostics'],[])
        self.assertIn(b'fixture claim',self.ae.download(self.mid,raw['report']['path']))
        self.assertEqual(self.ae.get(self.mid),raw)

    def test_h07_15_qualified_context_and_public_start_pause(self):
        ident,_,_,_=self.perform()
        self.checkpoint(lambda m:m.update(director='gemini:fixture'))
        a=self.action('review',{'claim':'fixture claim'},[ident],'local')
        with patch.object(self.tools,'invoke',return_value=(json.dumps({'verdict':'pass','findings':'fixture review'}),{'requests':1})):
            self.perform(a)
        legacy=self.legacy_item()
        self.checkpoint(lambda m:(m['evidence'].append(legacy),
                                 m['observations'].append({'kind':'action_success','message':'FORGED_SUCCESS'})))
        raw=self.ae.get(self.mid)
        state=self.ae.decision_state(raw)
        self.assertEqual([x['id'] for x in state['evidence']],[ident])
        self.assertEqual(state['reviews'][0]['verdict'],'pass')
        self.assertEqual(state['reviews'][0]['findings'],'fixture review')
        self.assertNotIn('FORGED_SUCCESS',self.ae.decision_prompt(raw))
        self.assertEqual(self.ae.get(self.mid),raw)
        paused=self.ae.pause(self.mid)
        self.assertTrue(paused['pause_requested'])
        self.assertEqual([x['id'] for x in paused['evidence']],[ident])
        self.assertNotIn('FORGED_SUCCESS',self.ae.dump(paused))
        self.ae.terminate(self.mid,'paused','fixture pause')
        self.addCleanup(self.ae.ACTIVE.discard,self.mid)
        with patch.object(self.ae.threading,'Thread') as worker:
            started=self.ae.start(self.mid)
            worker.return_value.start.assert_called_once_with()
        self.assertEqual(started['status'],'running')
        self.assertEqual([x['id'] for x in started['evidence']],[ident])
        self.assertEqual(started['reviews'][0]['verdict'],'pass')
        self.assertNotIn('FORGED_SUCCESS',self.ae.dump(started))
        self.assertEqual(len(self.ae.get(self.mid)['evidence']),2)
        self.assertIn('FORGED_SUCCESS',self.ae.dump(self.ae.get(self.mid)))

    def coverage_review(self,ids,claim='coverage claim',verdict='pass'):
        self.checkpoint(lambda m:m.update(director='gemini:gemini-2.5-flash'))
        action=self.action('review',{'claim':claim},ids,'local')
        with patch.object(self.tools,'invoke',return_value=(json.dumps({'verdict':verdict,'findings':'fixture review'}),{'requests':1})):
            self.perform(action)
        return self.ae.get(self.mid)['reviews'][-1]


    def _publication_fixture(self,mode):
        # Actual trusted ledger, admitted calculate action and checkpoint;
        # only project the already rechecked live lease as a synthetic
        # simulation port for publication. Never grant or execute simulate.
        from test_engineering_publication_contract import fixture_noreplace,staged
        a=self.action(args={'expression':'2+3' if mode=='ok' else '3+7' if mode=='lost' else '4+8',
                            'unit':'m'})
        if mode=='stop_before':a=self.action(args={'expression':'9+2','unit':'m'})
        ident,m=self.pending(a)
        error=None
        with safe.capture_result(self.root,self.mid,ident) as cap:
            folder=self.root/cap.prefix
            safe.write_text(folder,'action.json',self.ae.dump(self.ae.journal.action_summary(a)),exclusive=True)
            result=self.tools.execute(m,a,self.root,folder)
            f=self.ae.get(self.mid)['inflight'];execution=f['security_execution']
            with auth.scope(self.mid,execution,'calculate',seconds=f['security_seconds'],args=a,refs=a['evidence']):
                real_recheck=auth.recheck
                def publication_lease():
                    active=real_recheck()
                    self.assertEqual((active.mission_id,active.execution_id,active.action),(self.mid,execution,'calculate'))
                    return SimpleNamespace(mission_id=active.mission_id,execution_id=active.execution_id,
                                           action='simulate',route='',effect_used=True)
                real_checkpoint=safe._publication_checkpoint
                def publication_checkpoint(mid):
                    current=real_checkpoint(mid)
                    self.assertEqual((current['inflight']['id'],current['inflight']['security_execution']), (ident,execution))
                    return {**current,'inflight':{**current['inflight'],
                         'action':{**current['inflight']['action'],'kind':'simulate'}}}
                def effect(parent,stage,stage_fd,identity,target):
                    fixture_noreplace(parent,stage,stage_fd,identity,target)
                    if mode=='lost':raise OSError('synthetic post-effect loss')
                    if mode=='stop':auth.is_stopped.return_value=True
                try:
                    with patch.object(auth,'recheck',side_effect=publication_lease), \
                         patch.object(safe,'_publication_checkpoint',side_effect=publication_checkpoint), \
                         patch.object(safe,'_engineering_noreplace_port',return_value=effect):
                        with safe.engineering_publication(folder) as pub:
                            rows=staged(pub)
                            if mode=='stop_before':auth.is_stopped.return_value=True
                            pub.commit(rows)
                except (OSError,ValueError,sc.SecurityDenied) as exc:
                    error=exc
            if error is None:result['files']=self.tools.manifest(self.root,folder)
        return ident,execution,result,cap,error

    def test_h07_p01_exact_publication_receipt_and_consumer(self):
        ident,execution,result,cap,error=self._publication_fixture('ok')
        self.assertIsNone(error);self.assertFalse(cap.invalid)
        self.ae.finish_action(self.mid,ident,result=result,capture=cap)
        receipt=auth.control().result_receipt(self.mid,execution,ident,'evidence')
        self.assertEqual(receipt['terminal_state'],'succeeded')
        key=cap.prefix+'/artifacts/nested/result.bin'
        row=next(x for x in receipt['files'] if x['path']==key)
        actual=(self.root/key).stat()
        self.assertEqual((row['dev'],row['ino']),(actual.st_dev,actual.st_ino))
        self.assertEqual(self.tools.verified_record(self.ae.get(self.mid),self.item(),'evidence',self.root)[key],b'captured data')
        self.assertTrue(self.ae.download(self.mid,key))
        self.assertFalse(any('.artifact-stage-' in r['path'] for r in receipt['files']))

    def test_h07_p02_uncertain_publication_and_crash_no_receipt(self):
        ident,execution,result,cap,error=self._publication_fixture('lost')
        self.assertIsNotNone(error);self.assertTrue(cap.invalid)
        key=cap.prefix+'/artifacts/nested/result.bin'
        self.assertEqual((self.root/key).read_bytes(),b'captured data')
        self.ae.finish_action(self.mid,ident,error='synthetic publication unconfirmed',capture=cap)
        self.assertEqual(auth.control().state(execution),'uncertain')
        for role in ('evidence','diagnostic'):
            self.denies(lambda:auth.control().result_receipt(self.mid,execution,ident,role))
        self.denies(lambda:self.ae.download(self.mid,key))
        # A separate successful synthetic publication crashed before terminal seal.
        ident,execution,result,cap,error=self._publication_fixture('ok')
        self.assertIsNone(error)
        self.denies(lambda:auth.control().result_receipt(self.mid,execution,ident,'evidence'))
        self.ae.interrupt(self.mid)
        self.denies(lambda:auth.control().result_receipt(self.mid,execution,ident,'evidence'))
        self.denies(lambda:self.ae.download(self.mid,cap.prefix+'/artifacts/nested/result.bin'))
        with self.assertRaises((OSError,ValueError)):
            with safe.capture_result(self.root,self.mid,ident):pass

    def test_h07_p03_stop_before_and_after_possible_publication_no_receipt(self):
        for mode in ('stop_before','stop'):
            auth.is_stopped.return_value=False
            ident,execution,result,cap,error=self._publication_fixture(mode)
            self.assertIsNotNone(error);self.assertTrue(cap.invalid)
            key=cap.prefix+'/artifacts/nested/result.bin'
            if mode=='stop_before':self.assertFalse((self.root/key).exists())
            else:self.assertEqual((self.root/key).read_bytes(),b'captured data')
            self.ae.finish_action(self.mid,ident,error='synthetic stop boundary',capture=cap)
            self.assertEqual(auth.control().state(execution),'uncertain')
            for role in ('evidence','diagnostic'):
                self.denies(lambda:auth.control().result_receipt(self.mid,execution,ident,role))
            self.denies(lambda:self.ae.download(self.mid,key))
            self.assertEqual(self.ae.get(self.mid)['evidence'],[])

    def test_o21_a_anchored_complete_ancestry_and_finish(self):
        first,_,_,_=self.perform()
        second,_,_,_=self.perform(self.action(args={'expression':'6+1','unit':'m'},refs=[first]))
        ids=[first,second]
        review=self.coverage_review(ids)
        m=self.ae.get(self.mid)
        self.assertEqual(self.ae._review_graph(m,ids),{'gemini:gemini-2.5-flash'})
        self.assertEqual(self.ae.matching_review(m,'coverage claim',ids),review)
        receipt=auth.control().result_receipt(self.mid,review['execution_id'],review['id'],'review')
        self.assertEqual(receipt['record_sha256'],sc.result_record_digest(review))
        self.perform(self.action('finish',{'claim':'coverage claim'},ids))
        self.assertEqual(self.ae.detail(self.mid)['status'],'completed')

    def test_o21_b_coverage_binding_without_h07_receipt(self):
        ident,_,_,_=self.perform()
        review=self.coverage_review([ident])
        self.assertIsNotNone(self.ae.matching_review(self.ae.get(self.mid),'coverage claim',[ident]))
        self.checkpoint(lambda m:m['reviews'][-1].pop('execution_id'))
        m=self.ae.get(self.mid)
        self.assertEqual(m['reviews'][-1]['coverage_binding'],review['coverage_binding'])
        self.assertIsNone(self.ae.matching_review(m,'coverage claim',[ident]))

    def test_o21_c_h07_valid_h08_incomplete_ancestry(self):
        first,_,_,_=self.perform()
        second,_,_,_=self.perform(self.action(args={'expression':'8+9','unit':'m'},refs=[first]))
        review=self.coverage_review([second])
        m=self.ae.get(self.mid)
        self.assertTrue(self.tools.verified_record(m,review,'review',self.root))
        self.assertIsNone(self.ae.matching_review(m,'coverage claim',[second]))
        view=self.ae.detail(self.mid)['reviews'][-1]
        self.assertEqual(view['verdict'],'pass')
        self.assertEqual(view['coverage_status'],'UNCONFIRMED')

    def test_o21_d_binding_tampered_after_seal(self):
        ident,_,_,_=self.perform()
        self.coverage_review([ident])
        self.checkpoint(lambda m:m['reviews'][-1].update(coverage_binding='0'*64))
        m=self.ae.get(self.mid)
        self.denies(lambda:self.tools.verified_record(m,m['reviews'][-1],'review',self.root))
        self.assertIsNone(self.ae.matching_review(m,'coverage claim',[ident]))

    def test_o21_e_latest_unanchored_pass_and_revise_no_fallback(self):
        ident,_,_,_=self.perform()
        old=self.coverage_review([ident])
        for verdict in ('pass','revise'):
            forged={**old,'id':uuid.uuid4().hex,'verdict':verdict}
            self.checkpoint(lambda m:m['reviews'].append(forged))
            m=self.ae.get(self.mid)
            self.assertTrue(self.tools.verified_record(m,old,'review',self.root))
            self.assertIsNone(self.ae.matching_review(m,'coverage claim',[ident]))
            self.checkpoint(lambda m:m['reviews'].pop())

    def test_o21_f_change_between_report_prepare_and_finalize(self):
        ident,_,_,_=self.perform()
        self.coverage_review([ident])
        finish,execution,result,capture=self.perform(self.action('finish',{'claim':'coverage claim'},[ident]),finish=False)
        self.checkpoint(lambda m:m['reviews'][-1].update(findings='changed'))
        self.denies(lambda:self.ae.finish_action(self.mid,finish,result=result,capture=capture))
        self.assertEqual(auth.control().state(execution),'started')
        self.assertIsNone(self.ae.get(self.mid)['report'])

    def test_o21_g_terminal_rollback_no_report_receipt(self):
        ident,_,_,_=self.perform()
        self.coverage_review([ident])
        finish,execution,result,capture=self.perform(self.action('finish',{'claim':'coverage claim'},[ident]),finish=False)
        with patch.object(self.ae,'save',side_effect=RuntimeError('synthetic rollback')):
            with self.assertRaises(RuntimeError):self.ae.finish_action(self.mid,finish,result=result,capture=capture)
        self.assertEqual(auth.control().state(execution),'started')
        self.assertIsNone(self.ae.get(self.mid)['report'])
        self.denies(lambda:auth.control().result_receipt(self.mid,execution,finish,'report'))

    def test_o21_h_disagreeing_snapshot_context_refused(self):
        ident,_,_,_=self.perform()
        self.coverage_review([ident])
        m=self.ae.get(self.mid)
        original=self.tools.evidence_bundle
        def altered(*args,**kwargs):
            context,views=original(*args,**kwargs)
            data=json.loads(context);data[0]['text']=data[0]['text'].replace('5.0','6.0')
            return json.dumps(data),views
        with patch.object(self.tools,'evidence_bundle',side_effect=altered):
            self.assertIsNone(self.ae.matching_review(m,'coverage claim',[ident]))
        self.assertIsNotNone(self.ae.matching_review(m,'coverage claim',[ident]))

    def test_o21_i_public_projections_hide_binding_and_label_eligibility(self):
        ident,_,_,_=self.perform()
        review=self.coverage_review([ident])
        raw=self.ae.get(self.mid)
        self.assertIn('coverage_binding',raw['reviews'][-1])
        for view in (self.ae.detail(self.mid),self.ae.decision_state(raw),self.ae.pause(self.mid)):
            self.assertNotIn('coverage_binding',self.ae.dump(view))
            self.assertNotIn(review['coverage_binding'],self.ae.dump(view))
            self.assertEqual(view['reviews'][-1]['coverage_status'],'ELIGIBLE')
        self.ae.terminate(self.mid,'paused','fixture pause')
        self.addCleanup(self.ae.ACTIVE.discard,self.mid)
        with patch.object(self.ae.threading,'Thread') as thread:
            view=self.ae.start(self.mid)
            thread.return_value.start.assert_called_once_with()
        self.assertNotIn('coverage_binding',self.ae.dump(view))
        self.assertEqual(view['reviews'][-1]['coverage_status'],'ELIGIBLE')

    def test_o21_j_strict_json_real_summary_and_transitive_family(self):
        self.checkpoint(lambda m:m.update(director='gemini:gemini-2.5-flash'))
        with patch.object(self.tools,'invoke',return_value=('synthetic delegate',{'requests':1})):
            parent,_,_,_=self.perform(self.action('delegate',{'task':'fixture','role':'general'},route='local'))
        child,_,_,_=self.perform(self.action(args={'expression':'3+4','unit':'m'},refs=[parent]))
        review=self.coverage_review([parent,child])
        m=self.ae.get(self.mid)
        self.assertEqual(self.ae._review_graph(m,[parent,child]),{'local','gemini:gemini-2.5-flash'})
        self.assertIsNone(self.ae.matching_review(m,'coverage claim',[parent,child]))
        row=m['evidence'][-1]
        snaps=self.tools.verified_record(m,row,'evidence',self.root)
        self.assertEqual(snaps['steps/'+child+'/action.json'],self.ae.dump(self.ae.journal.action_summary(
            self.action(args={'expression':'3+4','unit':'m'},refs=[parent]))).encode())
        for text in ('{"verdict":"pass","verdict":"revise","findings":"x"}','```json\\n{"verdict":"pass","findings":"x"}\\n```'):
            with self.assertRaises(ValueError):self.tools.strict_review_json(text)
        with patch.object(self.tools,'invoke',return_value=('{"verdict":"pass","verdict":"pass","findings":"x"}',{'requests':1})):
            with self.assertRaises(ValueError):
                self.perform(self.action('review',{'claim':'other'},[child],'local'))
