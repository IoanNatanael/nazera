"""NZ448: actual receipt-backed benign ISA and wind-energy report fixtures.

In-memory transport spies and private temporary SQLite/artifacts only.
Malformed historical producer outputs are sealed by the real fixture host,
not by stubbing verified_record or coverage. No measured-data claim.
"""
from copy import deepcopy
import csv
import hashlib
import io
import json
import unittest
from unittest.mock import patch

import execution_authority as auth
import safe_artifacts as safe
import security_control as sc
import test_research_report_sources as research


class ISAReportTests(unittest.TestCase):
    def setUp(self):
        self.h=research.ResearchReportTests()
        self.addCleanup(self.h.doCleanups)
        self.h.setUp()
        self.f=self.h.f;self.ae=self.h.ae;self.rt=self.h.rt

    def params(self,altitudes=(0,11000,20000),wind=None):
        return self.rt.validate_wind(dict(altitudes_m=list(altitudes),wind_ms=wind,
                                          area_m2=10,cp=.4))
    def actual(self,args=None,refs=()):
        args=self.params() if args is None else args
        a=self.f.action('isa',args,refs)
        ident,execution,_,_=self.f.perform(a)
        r=auth.control().result_receipt(self.f.mid,execution,ident,'evidence')
        self.assertEqual((r['kind'],r['terminal_state']),('isa','succeeded'))
        self.assertEqual(r['record_sha256'],sc.result_record_digest(self.f.item()))
        return ident

    def folder(self,ident):return self.f.root/'steps'/ident
    def section(self,report):
        return report.split('## Sinteză ISA — MODEL_ASSUMPTIONS_NOT_MEASURED',1)[1].split('## Review',1)[0]

    def render(self,ids,**kw):
        report,*rest=self.h.finish(ids,**kw)
        return self.section(report),rest

    def historical(self,action_args,parameters,wind):
        # The actual execute/capture/seal path, with an inert historical
        # producer providing declared bytes instead of the current writer.
        def deliver(args,folder):
            if parameters is not None:safe.write_snapshot(folder,'parameters.json',parameters)
            if wind is not None:safe.write_snapshot(folder,'wind.csv',wind)
            return 'synthetic historical ISA artifact'
        with patch.object(self.rt,'wind',side_effect=deliver):
            return self.actual(action_args)

    def inputs(self,args=None):
        args=self.params() if args is None else args
        ident=self.actual(args)
        return args,(self.folder(ident)/'parameters.json').read_bytes(),(self.folder(ident)/'wind.csv').read_bytes()

    def test_I01_actual_standard_atmosphere_reference_and_missing_wind(self):
        ident=self.actual()
        section,rest=self.render([ident]);seen=rest[-1]
        rows=list(csv.DictReader(io.StringIO((self.folder(ident)/'wind.csv').read_text())))
        # Independent published-standard approximations, not values obtained
        # from atmosphere() or the report implementation.
        for r,(h,t,p,d) in zip(rows,[(0,288.15,101325,1.225),(11000,216.65,22632.1,.363918),
                                    (20000,216.65,5474.89,.088035)],strict=True):
            self.assertEqual(float(r['altitude_m']),h)
            self.assertAlmostEqual(float(r['temperature_k']),t,places=2)
            self.assertAlmostEqual(float(r['pressure_pa']),p,delta=1)
            self.assertAlmostEqual(float(r['density_kg_m3']),d,delta=.00001)
            self.assertEqual((r['wind_ms'],r['gross_power_kw']),('',''))
            self.assertIn('| '+' | '.join([r[k] for k in ('altitude_m','temperature_k','pressure_pa','density_kg_m3')]+['lipsă','lipsă'])+' |',section)
        self.assertIn('ISA_ONLY',section);self.assertIn('omise: 0',section)
        self.assertNotIn('Arie (m²):',section)
        for name in ('parameters.json','wind.csv'):
            raw=(self.folder(ident)/name).read_bytes()
            self.assertIn(name+' · SHA-256 '+hashlib.sha256(raw).hexdigest(),section)
            self.assertEqual(seen['paths'].count('steps/'+ident+'/'+name),1)

    def test_I02_assumed_benign_turbine_power_and_units(self):
        ident=self.actual(self.params((0,),[10]))
        section,_=self.render([ident])
        row=list(csv.DictReader(io.StringIO((self.folder(ident)/'wind.csv').read_text())))[0]
        self.assertAlmostEqual(float(row['gross_power_kw']),2.45,delta=.0001)
        self.assertIn('Arie (m²): 10 · Cp: 0.4',section)
        self.assertIn('Putere brută (kW)',section)
        self.assertIn('| 10 | '+row['gross_power_kw']+' |',section)
        self.assertIn('nu verificare independentă',section)

    def test_I03_selected_only_order_and_research_catalogue_preserved(self):
        first=self.actual(self.params((10,)))
        other=self.actual(self.params((20,)))
        second=self.actual(self.params((30,)),refs=[first])
        source,_,_=self.h.current([{'title':['SOURCEKEEP'],'DOI':'synthetic'}])
        report,*rest=self.h.finish([second,source,first])
        section=self.section(report)
        self.assertLess(section.index(second),section.index(first))
        self.assertNotIn(other,section)
        self.assertIn('SOURCEKEEP',self.h.section(report))
        paths=rest[-1]['paths']
        for name in ('parameters.json','wind.csv'):
            self.assertEqual(paths.count('steps/'+first+'/'+name),1)
            self.assertEqual(paths.count('steps/'+second+'/'+name),1)
            self.assertNotIn('steps/'+other+'/'+name,paths)

    def test_I04_legacy_missing_file_no_values(self):
        args,parameters,wind=self.inputs()
        ids=[self.historical(args,parameters,None),self.historical(args,None,wind)]
        section,_=self.render(ids)
        self.assertEqual(section.count('UNSUPPORTED_MISSING —'),2)
        self.assertNotIn('| Altitudine',section)

    def test_I05_parameter_fingerprint_mismatch(self):
        args,parameters,wind=self.inputs()
        ident=self.historical(self.params((1,11000,20000)),parameters,wind)
        section,_=self.render([ident])
        self.assertIn('UNSUPPORTED_SCHEMA_OR_INCONSISTENT',section)
        self.assertNotIn('| Altitudine',section)

    def test_I06_csv_inconsistent_numeric_and_wrong_units(self):
        args,parameters,wind=self.inputs()
        variants=[wind.replace(b'101325.0',b'101326.0'),
                  wind.replace(b'pressure_pa',b'pressure_kpa'),
                  wind.replace(b'ISA_only',b'assumed',1)]
        self.assertTrue(all(v!=wind for v in variants))
        ids=[self.historical(args,parameters,v) for v in variants]
        section,_=self.render(ids)
        self.assertEqual(section.count('UNSUPPORTED_SCHEMA_OR_INCONSISTENT'),3)
        self.assertNotIn('| Altitudine',section)

    def test_I07_csv_row_order_count_and_nonfinite(self):
        args,parameters,wind=self.inputs()
        head,*rows=wind.splitlines(keepends=True)
        variants=[head+b''.join(reversed(rows)),head+b''.join(rows[:-1]),
                  wind+rows[-1],wind.replace(b'288.15',b'NaN',1)]
        ids=[self.historical(args,parameters,v) for v in variants]
        section,_=self.render(ids)
        self.assertEqual(section.count('UNSUPPORTED_SCHEMA_OR_INCONSISTENT'),4)
        self.assertNotIn('NaN',section)

    def test_I08_duplicate_boolean_and_injected_parameter_value(self):
        args,parameters,wind=self.inputs()
        variants=[parameters.replace(b'"altitudes_m":',b'"altitudes_m":[],"altitudes_m":',1),
                  parameters.replace(b'    0,',b'    true,',1),
                  parameters.replace(b'    0,',b'    "<script>MARKER</script>",',1)]
        self.assertTrue(all(v!=parameters for v in variants))
        ids=[self.historical(args,v,wind) for v in variants]
        section,_=self.render(ids)
        self.assertEqual(section.count('UNSUPPORTED_SCHEMA_OR_INCONSISTENT'),3)
        self.assertNotIn('MARKER',section);self.assertNotIn('<script>',section)

    def test_I09_oversize_payload_not_parsed(self):
        args,parameters,wind=self.inputs()
        ids=[self.historical(args,b' '* (16*1024+1),wind),
             self.historical(args,parameters,b' '*(64*1024+1))]
        with patch.object(self.ae,'_report_isa_values',side_effect=AssertionError('oversize parsed')) as parse:
            section,_=self.render(ids)
            parse.assert_not_called()
        self.assertEqual(section.count('UNSUPPORTED_SIZE'),2)

    def test_I10_bounded_display_checks_even_omitted_rows(self):
        args,parameters,wind=self.inputs(self.params(tuple(range(200))))
        bad=wind.replace(b'199,',b'198,',1) if b'199,' in wind else wind+b'bad'
        ident=self.historical(args,parameters,bad)
        # Use the first actual producer receipt (not the malformed one).
        good=self.ae.get(self.f.mid)['evidence'][0]['id']
        section,_=self.render([good,ident])
        self.assertIn('Rânduri totale: 200 · afișate: 20 · omise: 180',section)
        self.assertIn('UNSUPPORTED_SCHEMA_OR_INCONSISTENT',section)
        self.assertEqual(sum(line.startswith('| ') for line in section.splitlines()),21)
        self.assertLessEqual(len(section.encode()),self.ae._REPORT_ISA_SECTION_LIMIT)

    def test_I11_same_length_tamper_no_report(self):
        ident=self.actual()
        p=self.folder(ident)/'wind.csv';raw=p.read_bytes()
        p.write_bytes(raw.replace(b'288.15',b'288.16',1))
        self.assertEqual(len(p.read_bytes()),len(raw))
        self.h.denied_render(self.ae.get(self.f.mid),[ident])

    def test_I12_replaced_same_bytes_identity_denied(self):
        ident=self.actual()
        p=self.folder(ident)/'parameters.json';q=p.with_name('replacement')
        q.write_bytes(p.read_bytes());q.replace(p)
        self.h.denied_render(self.ae.get(self.f.mid),[ident])

    def test_I13_foreign_mission_receipt_denied_before_reads(self):
        self.actual()
        mid,root=self.f.mid,self.f.root
        self.ae.terminate(mid,'paused','fixture switch')
        other=self.ae.create('other synthetic mission',limits={'steps':12,'tool':10,'seconds':600})
        self.ae.claim(other['id']);self.f.mid=other['id'];self.f.root=self.ae.workspace(self.f.mid)
        try:
            foreign=self.actual();item=deepcopy(self.f.item())
            self.assertEqual(auth.control().result_receipt(self.f.mid,item['execution_id'],foreign,'evidence')['mission_id'],self.f.mid)
        finally:self.f.mid=mid;self.f.root=root
        m=self.ae.get(mid);m['evidence'].append(item)
        with patch.object(safe,'read_snapshot',wraps=safe.read_snapshot) as read:
            self.h.denied_render(m,[foreign]);read.assert_not_called()

    def test_I14_terminal_drift_no_report_receipt(self):
        ident=self.actual()
        _,rest=self.render([ident],terminal=False)
        finish,execution,result,capture,_=rest
        p=self.folder(ident)/'wind.csv';p.write_bytes(p.read_bytes().replace(b'288.15',b'288.16',1))
        with self.assertRaises((sc.SecurityDenied,ValueError,OSError)):
            self.ae.finish_action(self.f.mid,finish,result=result,capture=capture)
        self.assertIsNone(self.ae.get(self.f.mid)['report'])
        with self.assertRaises(sc.SecurityDenied):auth.control().result_receipt(self.f.mid,execution,finish,'report')

    def test_I15_stop_after_prepare_no_success_receipt(self):
        ident=self.actual()
        _,rest=self.render([ident],terminal=False)
        finish,execution,result,capture,_=rest
        auth.control().emergency_stop()
        try:self.ae.finish_action(self.f.mid,finish,result=result,capture=capture)
        except sc.SecurityDenied:pass
        self.assertIsNone(self.ae.get(self.f.mid)['report'])
        self.assertNotEqual(auth.control().state(execution),'succeeded')
        with self.assertRaises(sc.SecurityDenied):auth.control().result_receipt(self.f.mid,execution,finish,'report')

    def test_I16_required_review_not_relaxed(self):
        ident=self.actual()
        self.f.checkpoint(lambda m:m.update(require_review=True))
        self.h.denied_render(self.ae.get(self.f.mid),[ident],'Review invalid')

    def test_I17_deterministic_repeat_and_section_budget(self):
        ident=self.actual(self.params((0,100),[4,5]))
        m=self.ae.get(self.f.mid)
        checked=self.h.tools.evidence_rows(m,[ident],self.f.root)
        first=self.ae._isa_report_evidence(checked);second=self.ae._isa_report_evidence(checked)
        self.assertEqual(first,second)
        with patch.object(self.ae,'_REPORT_ISA_SECTION_LIMIT',100):
            self.h.denied_render(m,[ident],'isa_report_section_limit')
        section,_=self.render([ident])
        self.assertIn('omise: 0',section)
        self.assertIn('\n\n'.join(first[1:]),section)

    def test_I18_non_isa_calculate_report_no_section(self):
        ident,_,_,_=self.f.perform()
        report,*_=self.h.finish([ident])
        self.assertNotIn('Sinteză ISA',report)
        self.assertNotIn('MODEL_ASSUMPTIONS_NOT_MEASURED',report)

    def test_I19_assumed_power_density_and_extra_parameter_refused(self):
        args,parameters,wind=self.inputs(self.params((0,),[10]))
        row=list(csv.DictReader(io.StringIO(wind.decode())))[0]
        changed=wind.replace(row['gross_power_kw'].encode(),b'999.0',1)
        self.assertNotEqual(changed,wind)
        altered_density=wind.replace(row['density_kg_m3'].encode(),b'1.2',1)
        extra=json.dumps({**args,'extra':'NOEXPORTMARKER'},indent=2).encode()
        ids=[self.historical(args,parameters,changed),
             self.historical(args,parameters,altered_density),
             self.historical(args,extra,wind)]
        section,_=self.render(ids)
        self.assertEqual(section.count('UNSUPPORTED_SCHEMA_OR_INCONSISTENT'),3)
        self.assertNotIn('| Altitudine',section);self.assertNotIn('NOEXPORTMARKER',section)
