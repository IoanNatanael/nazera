"""M-118 synthetic checks; all NOT_RUN at publication."""
import io
import json
import tempfile
import unittest
from unittest.mock import patch, Mock
from contextlib import ExitStack
import os
from pathlib import Path
from urllib.error import HTTPError

# Import application modules only inside a dedicated pre-isolated test process.
# The documented launcher uses ci_check.test_env before unittest discovery.
MODEL='gemini-3.5-flash-lite'
F03=dict(energy_kwh=533/120,capped_kwh=1247/360,valid_min=60,missing_min=32,mean_kw=533/120)
F04=dict(agl_m=2200,gross_mean_kw=350,net_mwh=1.86,net_test_cf_pct=25.833333333333333)

F03_A="{\"energy_kwh\":4.441666666666667,\"capped_kwh\":3.463888888888889,\"valid_min\":60,\"missing_min\":32,\"mean_kw\":4.441666666666667,\"explanation\":\"Valid segments 0-7, 7-21, 53-80 and 80-92 total 60 minutes; 21-53 has missing endpoints, no extrapolation. Trapezoid areas 24.5+56+162+24 kW min divided by 60 give energy. Crossings at 14/3 and 14 minutes remove excess triangular areas 7/6 and 3.5 kW min; the last two capped areas are 108 and 24. Mean uses only 60 valid minutes, i.e. one hour.\"}"
F03_B="{\"energy_kwh\":4.441666666666667,\"capped_kwh\":4.441666666666667,\"valid_min\":60,\"missing_min\":32,\"mean_kw\":4.441666666666667,\"explanation\":\"Integrate the four valid segments only; exclude 21-53 entirely, never extrapolate. The observed duration is one hour, so divide energy by one hour for mean power. I did not calculate the cap crossings.\"}"
F04_A="{\"agl_m\":2200,\"gross_mean_kw\":350,\"net_mwh\":1.86,\"net_test_cf_pct\":25.833333333333333,\"explanation\":\"S2 reports 4000 m AMSL over a site at 1800 m, six test hours, 2.1 MWh gross export and 0.8 MW peak. S3 requires subtraction of 0.24 MWh auxiliary imports. Using S1 claimed 1.2 MW nominal as denominator yields test net CF 25.83%, not annual CF. S1 projects 55% annually; S2/S3 do not establish that projection or disprove it for a whole year. S5 reports three tethered days, not three days of generation evidence. S4 claims maturity and 45 EUR/MWh LCOE but lacks lifetime, annual output, availability and OPEX; no defensible LCOE or commercial maturity conclusion. Retain the prototype as a test candidate only, not a validated commercial investment. Next obtain timestamped calibrated gross/auxiliary meters, longer representative tests with weather and downtime logs, independent availability verification and lifecycle CAPEX/OPEX/lifetime data before annual CF and LCOE claims.\"}"
F04_B="{\"agl_m\":2200,\"gross_mean_kw\":350,\"net_mwh\":1.86,\"net_test_cf_pct\":25.833333333333333,\"explanation\":\"S2 reports six hours, 2.1 MWh gross and 0.8 MW peak; subtract S3 auxiliary imports. S1 nominal capacity is the denominator, not proof of annual CF. S1 projection of 55% annual CF is not established by this six-hour test. S5 reports three tethered days without additional energy records. S4 claims maturity and 45 EUR/MWh LCOE without lifetime, annual energy, availability or OPEX; neither claim is established. Treat the prototype as experimental only; the observed test CF cannot establish annual CF and is not by itself a contradiction of an annual projection.\"}"
F04_C="{\"agl_m\":2200,\"gross_mean_kw\":350,\"net_mwh\":2.1,\"net_test_cf_pct\":25.833333333333333}"

def context(tid='E03',version='fixture-v1',out=2048,seconds=90):
    return dict(provider='gemini',model=MODEL,test=tid,expected_model_version=version,
        catalog_version='catalog-fixture-1',config_ref='fixture-config-a',
        adapter_revision=g.CLASSIC_ADAPTER,method_revision='classic-capture-1',
        authorization_ref='fixture-authorization',request_form=g.CLASSIC_FORM,defaults=g.CLASSIC_DEFAULTS,
        expected_effective=dict(max_output_tokens=out,temperature=.2,timeout_seconds=seconds))

def catalog(out=2048):
    return dict(updated=1,profiles={},probes={},catalog={MODEL:dict(version='catalog-fixture-1',present=True,
        candidate=True,alias=False,input=8192,output=out)})

class ClassicQualification(unittest.TestCase):
    def setUp(self):
        global g, il
        from ci_check import test_env
        root=Path(self.enterContext(tempfile.TemporaryDirectory()))
        env=test_env(root)
        env['NAZERA_SESSION_POLICY']='restricted'
        self.enterContext(patch.dict(os.environ,env,clear=True))
        import restricted_policy
        self.assertTrue(restricted_policy.RESTRICTED_SESSION)
        self.assertEqual(os.environ['NAZERA_SESSION_POLICY'],'restricted')
        self.addCleanup(self.assertEqual,os.environ.get('NAZERA_SESSION_POLICY'),'restricted')
        import storage_paths
        self.enterContext(patch.object(storage_paths,'_session_paths',None))
        import credentials
        self.enterContext(patch.object(credentials,'load',return_value=None))
        import gemini_api as g
        import intelligence_lab as il
        from storage_fixtures import isolated_storage
        self.enterContext(isolated_storage(root/'data'))

    def test_v01_defaults(self):
        self.assertEqual(g.classic_settings(),dict(max_output_tokens=4096,temperature=.2,timeout_seconds=120))
        cfg=g.classic_settings();cfg['temperature']=0
        self.assertEqual(g.classic_settings()['temperature'],.2)
        legacy=il.benchmark_settings('gemini',MODEL,{'output':4096})
        self.assertEqual((legacy['temperature'],legacy['timeout_seconds'],legacy['max_output_tokens']),(.1,180,4096))

    def test_v02_scope(self):
        with patch.object(g,'generate') as call:
            for provider,model,tid,auth,c in [('ollama',MODEL,'E03',True,context()),
                ('gemini','alias','E03',True,context()),('gemini',MODEL,'E02',True,context()),
                ('gemini',MODEL,'E03',False,context()),('gemini',MODEL,'E03',True,None),
                ('gemini',MODEL,'E04',True,context())]:
                with self.assertRaises(ValueError):
                    il.run(provider,model,tid,authorized=auth,mode=g.CLASSIC_MODE,context=c)
            call.assert_not_called()

    def test_v03_effective(self):
        c=context()
        self.assertEqual(g._classic_effective(MODEL,c,90,catalog()),c['expected_effective'])
        for x,seconds,cat in [(context(out=4096),90,catalog()),(context(seconds=120),90,catalog()),
                              (c,90,catalog(1024)),(c,90,catalog(None))]:
            with self.assertRaises(ValueError):g._classic_effective(MODEL,x,seconds,cat)
        c['expected_effective']['temperature']=.1
        with self.assertRaises(ValueError):g.classic_context(c,MODEL)

    def mock_run(self,tid='E03',version='fixture-v1',failure=None,reason='STOP',
                 expected=None,drift=None,wire_count=1,stale=False,revoke=False,initial=None,stop=False):
        import execution_authority as a
        import secure_http as net
        from dataclasses import replace
        from contextlib import contextmanager
        c=expected or context(tid)
        payload=dict(candidates=[dict(content=dict(parts=[dict(text=json.dumps(F03 if tid=='E03' else F04))]))],
            usageMetadata=dict(promptTokenCount=120,candidatesTokenCount=80,totalTokenCount=200))
        if reason is not None:payload['candidates'][0]['finishReason']=reason
        if version is not None:payload['modelVersion']=version
        original=a.operator_session
        @contextmanager
        def bounded(*args,**kwargs):
            with original(*args,**kwargs) as session:
                # Deadline source fixture: request computes floor(91)-1 = 90.
                with patch.object(a.time,'time',return_value=session.deadline-91):
                    yield replace(session,deadline=session.deadline)
        fake=Mock();fake.gettimeout.return_value=90
        observed=[]
        def open_wire(request,timeout):
            active=a.current()
            self.assertEqual(active.seconds,90)
            self.assertEqual(timeout,90)
            self.assertEqual(active.route,'gemini:'+MODEL)
            self.assertEqual(a.effect_payload()['settings'],c['expected_effective'])
            self.assertTrue(a.control().quota_receipt(active.execution_id))
            conn=net._HTTPS('generativelanguage.googleapis.com');conn._metadata=False;conn.sock=fake
            try:
                if revoke:a.revoke_mission(active.mission_id)
                if stop:a.emergency_stop()
                conn.send(request.data)
                self.assertTrue(active.transport_claimed)
                second=net._HTTPS('generativelanguage.googleapis.com');second._metadata=False;second.sock=fake
                try:
                    with self.assertRaises(a.SecurityDenied):second.send(request.data)
                finally:second.sock=None
            finally:conn.sock=None
            observed.append(active.execution_id)
            if failure:raise failure
            response=Mock()
            response.read1.side_effect=[json.dumps(payload).encode(),b'']
            return response
        reads=0
        drift_deliveries=[]
        def load():
            nonlocal reads
            # Direct replacement preserves the real adapter caller frame.
            import sys
            caller=sys._getframe(1)
            if caller.f_globals.get('__name__')=='gemini_api':
                reads+=1
                if drift is not None and reads==3:
                    active=a.current()
                    self.assertIsNotNone(active)
                    self.assertEqual(caller.f_code.co_name,'_generate_impl')
                    self.assertTrue(active.effect_used)
                    self.assertFalse(active.transport_claimed)
                    receipt=a.control().quota_receipt(active.execution_id)
                    self.assertTrue(receipt)
                    self.assertTrue(g.quotas.reservation_matches(
                        active.execution_id,MODEL,int(receipt.split(':')[1])))
                    # Compare independently with initial catalog; record the exact
                    # returned snapshot and durable reservation before refusal.
                    self.assertNotEqual(drift,catalog())
                    drift_deliveries.append((active.execution_id,receipt,drift))
                    return drift
            return initial if initial is not None else catalog()
        with ExitStack() as stack:
            for name,value in [('KEY','synthetic-key'),('FREE',True),('ENABLED',{MODEL}),('USAGE',dict(g.USAGE)),('VERIFIED',set()),('TESTED',False)]:
                stack.enter_context(patch.object(g,name,value))
            stack.enter_context(patch.object(g.registry,'load',new=load))
            stack.enter_context(patch.object(a,'operator_session',side_effect=bounded))
            opener=Mock();opener.open.side_effect=open_wire
            stack.enter_context(patch.object(net,'_build_opener',return_value=opener))
            if stale:
                generate=g.generate
                def reuse(*args,**kwargs):
                    kwargs['metrics'].update(modelVersion='fixture-v1',finishReason='STOP',requests=9,totalTokenCount=999)
                    return generate(*args,**kwargs)
                stack.enter_context(patch.object(g,'generate',side_effect=reuse))
            rec=il.run('gemini',MODEL,tid,authorized=True,mode=g.CLASSIC_MODE,context=c)
            self.assertEqual(opener.open.call_count,wire_count)
            self.assertEqual(fake.sendall.call_count,0 if revoke or stop else wire_count)
            if drift is not None:
                self.assertEqual(reads,3)
                self.assertEqual(len(drift_deliveries),1)
                execution_id,receipt,snapshot=drift_deliveries[0]
                self.assertIs(snapshot,drift)
                q=rec['qualification']
                self.assertEqual(q['execution_id'],execution_id)
                self.assertEqual(q['quota_receipt'],receipt)
                self.assertTrue(q['reserved'])
                self.assertFalse(q['attempted'])
                self.assertFalse(q['transport_started'])
                self.assertFalse(q['response_received'])
                self.assertEqual(rec['usage']['requests'],0)
                self.assertEqual(q['attempt_state'],'reserved_refused')
                self.assertFalse(q['eligible'])
                self.assertEqual(a.control().quota_receipt(execution_id),receipt)
                self.assertTrue(g.quotas.reservation_matches(execution_id,MODEL,int(receipt.split(':')[1])))
                self.assertEqual(il.get(rec['id'])['qualification'],q)
            if wire_count:
                sent=json.loads(opener.open.call_args.args[0].data)
                self.assertEqual(sent,dict(contents=[dict(parts=[dict(text=il.TESTS[tid]['prompt'])])],
                    generationConfig=dict(maxOutputTokens=2048,temperature=.2)))
                if not (revoke or stop):self.assertEqual(rec['qualification']['execution_id'],observed[0])
        return rec

    def test_v03_v08_transport(self):
        r=self.mock_run()
        self.assertEqual(r['usage']['requests'],1)
        self.assertEqual(r['qualification']['effective'],context()['expected_effective'])
        self.assertTrue(r['qualification']['eligible'])
        self.assertEqual(r['evaluation']['automatic'],85)
        self.assertNotIn('synthetic-key',json.dumps(r['qualification']))
        self.assertNotIn(il.TESTS['E03']['prompt'],json.dumps(r['qualification']))
        self.assertIsNone(il.get(r['id'])['score'])

    def test_v04_versions(self):
        for v in ('fixture-v2',None):
            r=self.mock_run(version=v)
            self.assertFalse(r['qualification']['eligible'])
            self.assertEqual(r['usage']['requests'],1)
        c=context();e=c['expected_effective'];d=g.classic_identity(c,e,'fixture-v1')
        self.assertEqual(d,g.classic_identity(dict(reversed(list(c.items()))),dict(reversed(list(e.items()))),'fixture-v1'))
        self.assertNotEqual(d,g.classic_identity(c,e,'fixture-v2'))
        self.assertNotEqual(d,g.classic_identity(c,{**e,'timeout_seconds':91},'fixture-v1'))

    def test_v05_numeric_and_manual(self):
        for tid,fixture,auto,manual in [('E03',F03,85,15),('E04',F04,40,60)]:
            r=il.store('gemini',MODEL,tid,json.dumps(fixture))
            self.assertEqual(r['evaluation']['automatic'],auto)
            self.assertIsNone(il.get(r['id'])['score'])
            with self.assertRaises(ValueError):il.grade(r['id'],manual+1,'invalid')
            self.assertEqual(il.grade(r['id'],manual,'synthetic grade')['score'],100)
        self.assertEqual(il.evaluate('E03',json.dumps({**F03,'capped_kwh':533/120}))['automatic'],68)
        self.assertEqual(il.evaluate('E04',json.dumps({**F04,'net_mwh':2.1}))['automatic'],30)
        for tid,answer in [('E03','{"energy_kwh":NaN}'),('E04','{"agl_m":2200,"agl_m":2200}')]:
            self.assertEqual(il.evaluate(tid,answer)['state'],'invalid_format')

    def test_v06_segregation(self):
        legacy=il.store('gemini',MODEL,'E03',json.dumps(F03))
        il.grade(legacy['id'],15,'synthetic')
        p=il.profiles()[0];il.approve(p['id'])
        before=il.approved();memory=il.memory_prompt()
        for tid,points in [('E03',15),('E04',60)]:
            r=self.mock_run(tid);il.grade(r['id'],points,'synthetic')
        self.assertEqual(il.profiles(),[p])
        q=il.classic_profiles()[0]
        self.assertEqual(q['scores'],{'data':100,'research':100})
        self.assertEqual(q['samples'],{'data':1,'research':1})
        self.assertIsNone(q['overall'])
        with self.assertRaises(ValueError):il.approve(q['id'])
        self.assertEqual(il.approved(),before)
        self.assertEqual(il.memory_prompt(),memory)

    def test_v07_failure(self):
        r=self.mock_run(failure=HTTPError('https://example.invalid',503,'',{},None))
        self.assertEqual(r['usage']['requests'],1)
        self.assertFalse(r['qualification']['eligible'])
        self.assertIsNone(il.get(r['id'])['score'])

    def test_v09_suite_unchanged(self):
        import engineering_suite as suite
        self.assertEqual(il.VERSION,'engineering-advanced-2.1')
        self.assertEqual(il.TESTS,{t['id']:t for t in suite.public()})
        self.assertEqual(suite.RUBRICS['E03'][0],85)
        self.assertEqual(suite.RUBRICS['E04'][0],40)

    def test_f01_f02_final_drift(self):
        for field,value in [('input',1),('output',1024),('version','changed'),('alias',True),('present',False)]:
            with self.subTest(field=field):
                changed=catalog();changed['catalog'][MODEL][field]=value
                r=self.mock_run(drift=changed,wire_count=0)
                self.assertEqual(r['usage']['requests'],0)
                self.assertEqual(r['qualification']['attempt_state'],'reserved_refused')
                self.assertFalse(r['qualification']['eligible'])

    def test_s2_independent_expectations(self):
        for c in (context(out=4096),context(seconds=120)):
            r=self.mock_run(expected=c,wire_count=0)
            self.assertEqual(r['usage']['requests'],0)
            self.assertFalse(r['qualification']['eligible'])

    def test_s3_missing_finish_and_version(self):
        for v,reason in [('', 'STOP'),('fixture-v1',None)]:
            r=self.mock_run(version=v,reason=reason)
            self.assertFalse(r['qualification']['eligible'])

    def test_f04_capture_mutations(self):
        r=self.mock_run()
        il.grade(r['id'],15,'synthetic')
        row=il.get(r['id'])
        for key,value in [('mode','legacy'),('caps',None),('identity_digest','wrong'),
                          ('effective',{**context()['expected_effective'],'max_output_tokens':2048.0})]:
            q={**row['qualification'],key:value}
            self.assertEqual(il.classic_profiles([{**row,'qualification':q}]),[])
        self.assertNotIn(r['id'],il.export('csv'))
        self.assertIn(r['id'],il.export('json'))

    def test_f05_boundaries(self):
        for tid,fixture,updates,score in [
            ('E03',F03,{'energy_kwh':4.44},85),('E03',F03,{'valid_min':59.5},85),
            ('E03',F03,{'valid_min':59},68),('E04',F04,{'gross_mean_kw':'350'},30),
            ('E04',F04,{'gross_mean_kw':True},30)]:
            self.assertEqual(il.evaluate(tid,json.dumps({**fixture,**updates}))['automatic'],score)
        self.assertEqual(il.evaluate('E04',json.dumps({k:v for k,v in F04.items() if k!='net_mwh'}))['automatic'],30)
        for tid,answer in [('E03','[]'),('E03','not JSON'),('E03','{"energy_kwh":NaN}'),('E04','{"agl_m":2200,"agl_m":2200}')]:
            r=il.store('gemini',MODEL,tid,answer)
            self.assertEqual(r['outcome'],'invalid_format')
            with self.assertRaises(ValueError):il.grade(r['id'],0,'invalid')
            self.assertIsNone(il.get(r['id'])['score'])
        for usage,error,outcome in [({'finishReason':'MAX_TOKENS'},None,'truncated'),({},'HTTP 503','server_error'),({},None,'no_final_text')]:
            r=il.store('gemini',MODEL,'E04','',usage=usage,error=error)
            self.assertEqual(r['outcome'],outcome)
            self.assertIsNone(il.get(r['id'])['score'])
        for tid,fixture,points,score in [('E03',{**F03,'capped_kwh':533/120},9,77),
                                        ('E04',F04,50,90),('E04',{**F04,'net_mwh':2.1},0,30)]:
            r=il.store('gemini',MODEL,tid,json.dumps(fixture))
            for invalid,notes in [(-1,'bad'),(True,'bad'),(0,'')]:
                with self.assertRaises(ValueError):il.grade(r['id'],invalid,notes)
            self.assertIsNone(il.get(r['id'])['score'])
            self.assertEqual(il.grade(r['id'],points,'synthetic independent grade')['score'],score)

    def test_a_cohort_matrix(self):
        import copy
        legacy=il.store('gemini',MODEL,'E03',F03_A,usage={'modelVersion':'fixture-v1'},
                        settings=il.benchmark_settings('gemini',MODEL,{'output':4096}))
        il.grade(legacy['id'],15,'independent fixture')
        lp=il.profiles()[0];il.approve(lp['id'])
        before=(il.approved(),il.current_approvals(),il.memory_prompt(),
                il.priority(MODEL,'general',il.current_approvals()),
                (il.storage()/'agent_memory.json').read_bytes())
        def seed(tid,answer,points,version='fixture-v1',expected='fixture-v1',out=2048,mutation=None):
            c=context(tid,version=expected,out=out)
            q=dict(mode=g.CLASSIC_MODE,context=c,effective=c['expected_effective'].copy(),
                execution_id='synthetic-fixture',quota_receipt='gemini:1',reserved=True,
                attempted=True,response_received=True,transport_started=True,captured_at=1,
                capture_method=g.CLASSIC_ADAPTER,reported_model_version=version,finish_reason='STOP',
                caps=dict(input=8192,output=out,estimated_input=100,authority_seconds=90,
                          catalog_version='catalog-fixture-1',catalog_updated=1),
                identity_digest=g.classic_identity(c,c['expected_effective'],version) if version else None)
            if mutation:mutation(q)
            usage={'requests':1,'finishReason':'STOP'}
            if version:usage['modelVersion']=version
            r=il.store('gemini',MODEL,tid,answer,usage=usage,qualification=q,
                       settings={**g.classic_settings(),'policy':g.CLASSIC_MODE})
            if points is not None:il.grade(r['id'],points,'independent synthetic grade')
            return il.get(r['id'])
        c1=seed('E03',F03_B,9);c2=seed('E04',F04_B,50)
        c3=seed('E03',F03_A,15,'fixture-v2','fixture-v2')
        c4=seed('E04',F04_A,60,out=3072)
        c5=seed('E03',F03_A,15,version=None)
        c6=seed('E04',F04_A,None)
        c7=seed('E04',F04_A,60,version='fixture-v2')
        c8=seed('E04',F04_A,60,mutation=lambda q:q.pop('effective'))
        c9=seed('E03','not JSON',None)
        c10=copy.deepcopy(c1);c10.update(id='C10-historical',suite='engineering-advanced-2.0')
        c11=copy.deepcopy(c1);c11.update(id='C11-prompt-drift',prompt_hash='0'*64)
        rows=[c1,c2,c3,c4,c5,c6,c7,c8,c9,c10,c11,il.get(legacy['id'])]
        profiles=il.classic_profiles(rows)
        self.assertEqual(len(profiles),3)
        def group(ids):
            return next(p for p in profiles if set(p['evidence'])==set(ids))
        a=group([c1['id'],c2['id']])
        self.assertEqual(a['scores'],{'data':77,'research':90})
        self.assertEqual(a['samples'],{'data':1,'research':1})
        self.assertEqual(sum(a['scores'].values())/2,83.5)
        self.assertEqual(group([c3['id']])['scores'],{'data':100})
        self.assertEqual(group([c4['id']])['scores'],{'research':100})
        for p in profiles:self.assertIsNone(p['overall'])
        c12=seed('E03',F03_A,15);profiles=il.classic_profiles(rows+[c12])
        a=group([c1['id'],c2['id'],c12['id']])
        self.assertEqual(a['scores'],{'data':88.5,'research':90})
        self.assertEqual(a['samples'],{'data':2,'research':1})
        self.assertEqual(sum(a['scores'].values())/2,89.25)
        self.assertIsNone(a['overall'])
        with self.assertRaises(ValueError):il.approve(a['id'])
        self.assertEqual(il.profiles(),[lp])
        self.assertEqual(before,(il.approved(),il.current_approvals(),il.memory_prompt(),
                il.priority(MODEL,'general',il.current_approvals()),
                (il.storage()/'agent_memory.json').read_bytes()))

    def test_b_stale_buffer_and_identity(self):
        r=self.mock_run(version=None,reason=None,stale=True)
        self.assertEqual(r['usage']['requests'],1)
        self.assertEqual(r['usage']['totalTokenCount'],200)
        for k in ('modelVersion','finishReason'):self.assertNotIn(k,r['usage'])
        self.assertIsNone(r['qualification']['reported_model_version'])
        self.assertIsNone(r['qualification']['finish_reason'])
        self.assertFalse(r['qualification']['eligible'])
        il.grade(r['id'],15,'synthetic')
        self.assertEqual(il.classic_profiles(),[])
        c=context();e=c['expected_effective'];d=g.classic_identity(c,e,'fixture-v1')
        for k,v in [('max_output_tokens',3072),('temperature',.1),('timeout_seconds',91)]:
            self.assertNotEqual(d,g.classic_identity(c,{**e,k:v},'fixture-v1'))
        for k,v in [('config_ref','other'),('adapter_revision','other'),('catalog_version','other')]:
            self.assertNotEqual(d,g.classic_identity({**c,k:v},e,'fixture-v1'))
        self.assertEqual(d,g.classic_identity({**c,'authorization_ref':'different','test':'E04',
            'run_id':'other','captured_at':2,'prompt_hash':'other','mode':'other'},e,'fixture-v1'))

    def test_c_legacy_routed_forecast_cli(self):
        import execution_authority as a
        with patch.object(g.quotas,'route',return_value=[MODEL]),patch.object(g,'generate',return_value='ok') as gen,patch.object(a,'classic_call',side_effect=lambda mid,kind,args,callback,route:callback()) as call:
            self.assertEqual(g.routed('synthetic','general','balanced',mission='fixture'),('ok',MODEL,[]))
            self.assertEqual(call.call_args.args[2]['settings'],g.classic_settings())
            self.assertEqual(gen.call_args.kwargs['benchmark_settings'],g.classic_settings())
        with patch.object(g.registry,'load',return_value=catalog(4096)):
            plan=il.plan_run('gemini',MODEL,['E03','E04'])
        self.assertEqual(plan['settings']['temperature'],.1)
        self.assertEqual(plan['settings']['timeout_seconds'],180)
        self.assertEqual(plan['pending'],['E03','E04'])
        import sys
        args=['lab','classic-run','--model',MODEL,'--test','E03','--context','unused.json','--execute']
        with patch.object(il,'run') as run:
            for extra in (['E04'],['--repeat'],['--tests','E04']):
                with patch.object(sys,'argv',args+extra),self.assertRaises(SystemExit) as exc:il.main()
                self.assertEqual(exc.exception.code,2)
            run.assert_not_called()

    def test_c_integrated_catalog_refusal(self):
        for field,value in [('output',None),('alias',True),('input',1),('version','other')]:
            cat=catalog();cat['catalog'][MODEL][field]=value
            r=self.mock_run(initial=cat,wire_count=0)
            self.assertEqual(r['usage']['requests'],0)
            self.assertFalse(r['qualification']['eligible'])

    def test_d_literal_oracles(self):
        for tid,answer,auto,manual,total,bad in [
            ('E03',F03_A,85,15,100,None),('E03',F03_B,68,9,77,'capped_kwh'),
            ('E04',F04_A,40,60,100,None),('E04',F04_B,40,50,90,None),
            ('E04',F04_C,30,0,30,'net_mwh')]:
            r=il.store('gemini',MODEL,tid,answer)
            ev=r['evaluation']
            self.assertEqual(ev['state'],'scored')
            self.assertEqual(ev['automatic'],auto)
            self.assertEqual(ev['automatic_max'],85 if tid=='E03' else 40)
            self.assertEqual(ev['manual_max'],15 if tid=='E03' else 60)
            self.assertEqual({k for k,v in ev['checks'].items() if not v},{bad} if bad else set())
            self.assertIsNone(il.get(r['id'])['score'])
            self.assertEqual(il.grade(r['id'],manual,'independent synthetic grade')['score'],total)

    def test_e_failed_claim_and_receipt(self):
        import execution_authority as a
        r=self.mock_run(failure=HTTPError('https://example.invalid',503,'',{},None))
        q=r['qualification'];self.assertTrue(q['transport_started'])
        self.assertFalse(q['response_received'])
        self.assertEqual(q['attempt_state'],'attempt_uncertain')
        self.assertIsNone(q['reported_model_version']);self.assertIsNone(q['finish_reason'])
        self.assertEqual(a.control().quota_receipt(q['execution_id']),q['quota_receipt'])
        self.assertEqual(a.control().state(q['execution_id']),'uncertain')
        with g.quotas.connection() as db:
            self.assertEqual(db.execute('SELECT count(*) FROM calls').fetchone()[0],1)
        self.assertTrue(g.quotas.reservation_matches(q['execution_id'],MODEL,int(q['quota_receipt'].split(':')[1])))
        self.assertEqual(il.get(r['id'])['qualification'],q)
        self.assertFalse(q['eligible'])

    def test_e_revocation_before_send(self):
        r=self.mock_run(revoke=True)
        q=r['qualification'];self.assertTrue(q['reserved'])
        self.assertFalse(q['transport_started'])
        self.assertFalse(q['response_received'])
        self.assertFalse(q['eligible'])

    def test_e_stop_before_send(self):
        r=self.mock_run(stop=True)
        q=r['qualification']
        self.assertTrue(q['reserved'])
        self.assertFalse(q['transport_started'])
        self.assertFalse(q['response_received'])
        self.assertFalse(q['eligible'])

    def test_e_reserved_refusal_receipt(self):
        changed=catalog();changed['catalog'][MODEL]['input']=1
        r=self.mock_run(drift=changed,wire_count=0)
        q=r['qualification']
        self.assertEqual(q['attempt_state'],'reserved_refused')
        self.assertEqual(r['usage']['requests'],0)
        self.assertTrue(g.quotas.reservation_matches(q['execution_id'],MODEL,int(q['quota_receipt'].split(':')[1])))

    def test_d_f05_exact_invalid_and_delivery(self):
        for tid,answer in [('E04','{"agl_m":2200,"agl_m":2200}'),('E03','{"energy_kwh":NaN}'),('E03','[]'),('E03','not JSON')]:
            r=il.store('gemini',MODEL,tid,answer)
            self.assertEqual(r['evaluation'],dict(state='invalid_format',automatic=None,
                automatic_max=40 if tid=='E04' else 85,manual_max=60 if tid=='E04' else 15,checks={'json':False}))
            with self.assertRaises(ValueError):il.grade(r['id'],0,'invalid')
            self.assertIsNone(il.get(r['id'])['score'])
        for answer,usage,error,outcome in [(F04_A,{'finishReason':'MAX_TOKENS'},None,'truncated'),
                                          ('',{},'HTTP 503','server_error'),('',{},None,'no_final_text')]:
            r=il.store('gemini',MODEL,'E04',answer,usage=usage,error=error)
            self.assertEqual(r['outcome'],outcome)
            self.assertIsNone(r['evaluation'])
            self.assertIsNone(il.get(r['id'])['score'])
        r=il.store('gemini',MODEL,'E03',json.dumps(F03))
        self.assertEqual(r['evaluation']['automatic'],85)
        self.assertIsNone(il.get(r['id'])['score'])

    def test_m126_a_repeated_cli_test_refused(self):
        import sys
        args=['lab','classic-run','--model',MODEL,'--test','E03',
              '--context','unused.json','--execute']
        with patch.object(il,'run') as dispatch,patch.object(Path,'read_text') as read:
            for extra in (['--test','E03'],['--test','E04'],['--test=E03'],['--test=E04']):
                with self.subTest(extra=extra):
                    with patch.object(sys,'argv',args+extra),self.assertRaises(SystemExit) as exc:
                        il.main()
                    self.assertEqual(exc.exception.code,2)
            dispatch.assert_not_called()
            read.assert_not_called()

    def test_m126_b_identity_and_temperature_refusal(self):
        import execution_authority as a
        import secure_http as net
        cases=[]
        for key in ('expected_model_version','catalog_version','config_ref','adapter_revision',
                    'method_revision','authorization_ref','request_form','defaults'):
            c=context();del c[key];cases.append((key+' missing',c))
            for value in ('','   '):
                c=context();c[key]=value;cases.append((key+' empty',c))
        c=context();c['expected_effective']['temperature']=.1;cases.append(('legacy temperature',c))
        with patch.object(a,'operator_call',wraps=a.operator_call) as authority,patch.object(net,'_build_opener') as wire:
            for name,c in cases:
                with self.subTest(name=name),self.assertRaises(ValueError):
                    il.run('gemini',MODEL,'E03',authorized=True,mode=g.CLASSIC_MODE,context=c)
            authority.assert_not_called()
            wire.assert_not_called()
        self.assertEqual(il.records(),[])

    def test_m126_c_boundary_exact_checks(self):
        for label,tid,answer,key,value,score,bad in [
            ('F05-01','E03',F03_A,'energy_kwh',4.44,85,None),
            ('F05-02','E03',F03_A,'valid_min',59.5,85,None),
            ('F05-03','E03',F03_A,'valid_min',59,68,'valid_min'),
            ('F05-04-string','E04',F04_A,'gross_mean_kw','350',30,'gross_mean_kw'),
            ('F05-04-bool','E04',F04_A,'gross_mean_kw',True,30,'gross_mean_kw'),
            ('F05-05','E04',F04_A,'net_mwh',None,30,'net_mwh')]:
            with self.subTest(label=label):
                obj=json.loads(answer)
                if label=='F05-05':del obj[key]
                else:obj[key]=value
                keys=('energy_kwh','capped_kwh','valid_min','missing_min','mean_kw') if tid=='E03' else (
                    'agl_m','gross_mean_kw','net_mwh','net_test_cf_pct')
                expected=dict(state='scored',automatic=score,automatic_max=85 if tid=='E03' else 40,
                    manual_max=15 if tid=='E03' else 60,checks={k:k!=bad for k in keys})
                r=il.store('gemini',MODEL,tid,json.dumps(obj))
                self.assertEqual(r['evaluation'],expected)
                self.assertEqual(r['outcome'],'scored')
                self.assertIsNone(il.get(r['id'])['score'])

    def test_m126_d_real_classic_and_forecast(self):
        import engine
        import execution_authority as a
        import secure_http as net
        import capacity
        fake=Mock();fake.gettimeout.return_value=120
        observed=[]
        payload={'candidates':[{'content':{'parts':[{'text':F03_A}]},'finishReason':'STOP'}],
            'modelVersion':'fixture-v1','usageMetadata':{'promptTokenCount':120,'candidatesTokenCount':80,'totalTokenCount':200}}
        prompt=il.TESTS['E03']['prompt']
        def wire(request,timeout):
            active=a.current()
            expected_temp,expected_timeout=(.2,120) if active.mission_id==mission['id'] else (.1,180)
            self.assertEqual(timeout,expected_timeout)
            self.assertEqual(active.route,'gemini:'+MODEL)
            body=json.loads(request.data)
            self.assertEqual(body,{'contents':[{'parts':[{'text':prompt}]}],
                'generationConfig':{'maxOutputTokens':4096,'temperature':expected_temp}})
            bound=a.effect_payload()['settings']
            self.assertEqual(bound['temperature'],expected_temp)
            self.assertEqual(bound['max_output_tokens'],4096)
            self.assertEqual(bound['timeout_seconds'],expected_timeout)
            receipt=a.control().quota_receipt(active.execution_id)
            self.assertTrue(g.quotas.reservation_matches(active.execution_id,MODEL,int(receipt.split(':')[1])))
            conn=net._HTTPS('generativelanguage.googleapis.com');conn._metadata=False;conn.sock=fake
            try:
                conn.send(request.data)
                self.assertTrue(active.transport_claimed)
            finally:conn.sock=None
            observed.append((active.execution_id,expected_temp))
            response=Mock();response.read1.side_effect=[json.dumps(payload).encode(),b'']
            return response
        mission=dict(id='0123456789ab',mode='live',providers=['gemini'],models=[MODEL],
                     budget=2,status='running',profile='balanced')
        row=dict(provider='gemini',model=MODEL,limits={'rpm':15,'tpm':250000,'rpd':500},
                 shared={},usage={},shared_usage={},neurons=0,reason='',context=8192,
                 telemetry={},output=4096)
        with ExitStack() as stack:
            for name,value in [('KEY','synthetic-key'),('FREE',True),('ENABLED',{MODEL}),
                               ('USAGE',dict(g.USAGE)),('VERIFIED',set()),('TESTED',False)]:
                stack.enter_context(patch.object(g,name,value))
            stack.enter_context(patch.object(g.registry,'load',return_value=catalog(4096)))
            opener=Mock();opener.open.side_effect=wire
            stack.enter_context(patch.object(net,'_build_opener',return_value=opener))
            engine.save(mission,admit=True)
            try:
                self.assertEqual(g.routed(prompt,'general','balanced',mission=mission['id'],
                                          cap=2,allowed={MODEL}),(F03_A,MODEL,[]))
                self.assertEqual(len(observed),1)
                self.assertEqual(a.control().state(observed[0][0]),'succeeded')
            finally:
                mission['status']='completed';engine.save(mission)
            before=capacity.forecast(rows=[row],tests=['E03','E04'],headroom=0)
            self.assertEqual(before['planned'],2)
            self.assertEqual(before['rows'][0]['output_tokens_reserved'],4096)
            self.assertEqual(before['rows'][0]['timeout_seconds'],180)
            self.assertEqual(before['jobs'][0]['cost']['tpm'],g.quotas.estimate_input(prompt))
            plan=il.plan_run('gemini',MODEL,['E03','E04'])
            self.assertEqual(plan['settings']['temperature'],.1)
            rec=il.run('gemini',MODEL,'E03',authorized=True)
            self.assertEqual(rec['outcome'],'scored')
            self.assertEqual(rec['settings'],plan['settings'])
            self.assertEqual(rec['usage']['requests'],1)
            self.assertEqual(rec['evaluation']['automatic'],85)
            self.assertNotIn('qualification',rec)
            after=capacity.forecast(rows=[row],tests=['E03','E04'],headroom=0)
            self.assertEqual(after['planned'],1)
            self.assertEqual([j['test'] for j in after['jobs']],['E04'])
            self.assertEqual(il.plan_run('gemini',MODEL,['E03','E04'])['completed'],['E03'])
            self.assertEqual(opener.open.call_count,2)
            self.assertEqual(fake.sendall.call_count,2)
            self.assertEqual([v for _,v in observed],[.2,.1])
            self.assertNotEqual(observed[0][0],observed[1][0])
