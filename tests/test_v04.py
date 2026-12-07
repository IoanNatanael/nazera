import json, tempfile, time, unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch
import engine as e, quotas as q, research_tools as r
from storage_fixtures import isolated_storage

class Regression04(unittest.TestCase):
    def test_long_prompt_reservation(self):
        prompt='Misiune de cercetare: parametri și calcule. '*350
        tokens=q.estimate_input(prompt)
        self.assertLess(tokens,16000)
        with tempfile.TemporaryDirectory() as d,isolated_storage(d):
            c=q.reserve('gemma-4-31b-it',tokens)
            q.settle(c,2500)
            self.assertEqual(next(x for x in q.snapshot() if x['model']=='gemma-4-31b-it')['tpm'],2500)
    def test_editable_quota_and_external_usage(self):
        with tempfile.TemporaryDirectory() as d,isolated_storage(d):
            rows={m:dict(rpm=a,tpm=b,rpd=c,external=0) for m,(a,b,c) in q.DEFAULT_LIMITS.items()}
            rows['gemini-4-hydrogen'].update(rpd=2,external=1)
            q.configure_limits(rows)
            q.reserve('gemini-4-hydrogen',100)
            with self.assertRaisesRegex(q.QuotaError,'RPD'): q.reserve('gemini-4-hydrogen',100)
            self.assertEqual(q.configuration()['limits']['gemini-4-hydrogen'][2],2)
            rows['gemini-4-hydrogen']['rpm']=0;q.configure_limits(rows)
            with self.assertRaisesRegex(q.QuotaError,'dezactivat'):q.reserve('gemini-4-hydrogen',100)
    def test_pacific_day(self):
        def ts(y,m,d,h):return datetime(y,m,d,h,tzinfo=timezone.utc).timestamp()
        self.assertEqual(q.pacific_start(ts(2026,11,30,7)),ts(2026,11,29,8))
        self.assertEqual(q.pacific_start(ts(2026,11,30,8)),ts(2026,11,30,8))
        self.assertEqual(q.pacific_start(ts(2026,7,30,7)),ts(2026,7,30,7))
        self.assertEqual(q.pacific_start(ts(2026,3,8,16)),ts(2026,3,8,8))
        self.assertEqual(q.pacific_start(ts(2026,11,1,16)),ts(2026,11,1,7))
    def test_isa_20km(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); r.wind({'altitudes_m':['100',11000,15000,20000],'wind_ms':None},p)
            self.assertAlmostEqual(r.atmosphere(20000)[2],.08803,places=4)
            self.assertIn('ISA_only',(p/'wind.csv').read_text())
            self.assertIn('20000', (p/'wind.csv').read_text())
            with self.assertRaisesRegex(ValueError,'altitudes_m'):r.validate_wind({'altitudes_m':[21000]})
            with self.assertRaisesRegex(ValueError,'cp'):r.validate_wind({'altitudes_m':[100], 'wind_ms':[10], 'area_m2':100,'cp':.9})
    def test_invalid_plan_rejected_preflight(self):
        raw={'tasks':[dict(id='one',title='ISA',prompt='Compute',provider='python',deps=[],params={'altitudes_m':[30000]}),dict(id='two',title='Summary',prompt='p',provider='ollama',deps=['one'])]}
        with self.assertRaisesRegex(ValueError,'altitudes_m'):e.validate_plan(raw,['python'])
    def test_legacy_repair_and_retry_preserves_completed(self):
        with tempfile.TemporaryDirectory() as d,isolated_storage(d):
            m={'id':'0123456789ab','mode':'live','goal':'Mission','status':'failed','events':[],'providers':['python'],'tasks':[dict(id='one',title='Bibliography',prompt='p',provider='research',deps=[],status='done',artifact='one.md'),dict(id='two',title='ISA',prompt='compute',provider='python',deps=['one'],status='failed',params={'altitudes_m':[30000]})]}
            m['tasks'][0]['artifact_digest']=e.safe.write_text(e.workspace(m['id']),'one.md','existing evidence');e.save(m)
            with self.assertRaisesRegex(ValueError,'editează'):e.start(m['id'],retry=True)
            e.edit_task(m['id'],'two',{'altitudes_m':[100,20000],'wind_ms':None})
            e.start(m['id'],retry=True)
            for _ in range(300):
                done=e.get(m['id'])
                if done['status']=='done' and m['id'] not in e.ACTIVE:break
                time.sleep(.02)
            self.assertEqual(done['status'],'done');self.assertEqual((e.workspace(m['id'])/'one.md').read_text(),'existing evidence')
            self.assertTrue((e.workspace(m['id'])/'two'/'wind.csv').exists())
    def test_long_goal_saved_intact(self):
        with tempfile.TemporaryDirectory() as d,isolated_storage(d):
            goal='Misiune de cercetare\nCentrală eoliană\n'+'X'*14000+' FINAL MARKER'
            m=e.create(goal,'demo',[])
            for _ in range(200):
                if e.get(m['id'])['status']=='approval':break
                time.sleep(.01)
            self.assertEqual(e.get(m['id'])['goal'],goal)
            self.assertEqual((e.workspace(m['id'])/'mission.md').read_text(encoding='utf-8'),goal)
            self.assertEqual(m['title'],'Centrală eoliană')
    def test_quota_wait_and_retry(self):
        import gemini_api as g
        with patch.object(g,'ENABLED',{'gemma-4-31b-it'}),patch.object(g,'generate',side_effect=[q.QuotaError('temporary',.1),'ok']),patch.object(g.time,'sleep') as sleep:
            a,m,_=g.routed('prompt','planning','balanced')
            self.assertEqual((a,m),('ok','gemma-4-31b-it'));sleep.assert_called_once_with(.1)
