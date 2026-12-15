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

def context(tid='E03',version='fixture-v1',out=2048,seconds=90):
    return dict(provider='gemini',model=MODEL,test=tid,expected_model_version=version,
        catalog_version='catalog-fixture-1',config_ref='fixture-config-a',
        adapter_revision=g.CLASSIC_ADAPTER,method_revision='classic-capture-1',
        authorization_ref='fixture-authorization',request_form=g.CLASSIC_FORM,defaults=g.CLASSIC_DEFAULTS,
        expected_effective=dict(max_output_tokens=out,temperature=.2,timeout_seconds=seconds))

def catalog(out=2048):
    return dict(updated=1,catalog={MODEL:dict(version='catalog-fixture-1',present=True,
        candidate=True,alias=False,input=8192,output=out)})

class ClassicQualification(unittest.TestCase):
    def setUp(self):
        global g, il
        from ci_check import test_env
        root=Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.dict(os.environ,test_env(root),clear=True))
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
                 expected=None,drift=None,wire_count=1):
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
                conn.send(request.data)
                self.assertTrue(active.transport_claimed)
            finally:conn.sock=None
            observed.append(active.execution_id)
            if failure:raise failure
            response=Mock()
            response.read1.side_effect=[json.dumps(payload).encode(),b'']
            return response
        reads=0
        def load():
            nonlocal reads
            # Count adapter catalog loads only, not registry reads by quota/guard.
            import sys
            if sys._getframe(1).f_globals.get('__name__')=='gemini_api':
                reads+=1
                if drift is not None and reads>=3:return drift
            return catalog()
        with ExitStack() as stack:
            for name,value in [('KEY','synthetic-key'),('FREE',True),('ENABLED',{MODEL}),('USAGE',dict(g.USAGE)),('VERIFIED',set()),('TESTED',False)]:
                stack.enter_context(patch.object(g,name,value))
            stack.enter_context(patch.object(g.registry,'load',side_effect=load))
            stack.enter_context(patch.object(a,'operator_session',side_effect=bounded))
            opener=Mock();opener.open.side_effect=open_wire
            stack.enter_context(patch.object(net,'_build_opener',return_value=opener))
            rec=il.run('gemini',MODEL,tid,authorized=True,mode=g.CLASSIC_MODE,context=c)
            self.assertEqual(opener.open.call_count,wire_count)
            self.assertEqual(fake.sendall.call_count,wire_count)
            if wire_count:
                sent=json.loads(opener.open.call_args.args[0].data)
                self.assertEqual(sent,dict(contents=[dict(parts=[dict(text=il.TESTS[tid]['prompt'])])],
                    generationConfig=dict(maxOutputTokens=2048,temperature=.2)))
                self.assertEqual(rec['qualification']['execution_id'],observed[0])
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
