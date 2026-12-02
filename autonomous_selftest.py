"""Deterministic end-to-end NAZENT acceptance probes, using a temporary profile."""
import argparse
import json
import os
import tempfile

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute',action='store_true')
    args=parser.parse_args()
    if not args.execute:
        print('Dry-run: offline agent loop and interruption recovery. No inference.')
        return 0
    with tempfile.TemporaryDirectory(prefix='nazent-selftest-') as td:
        os.environ['RSA_DATA']=td
        os.environ['LOCALAPPDATA']=td
        os.environ['GEMINI_API_KEY']=''
        import autonomous_engine as ae
        import autonomous_tools as at
        from unittest.mock import patch
        with patch.object(at,'invoke',side_effect=AssertionError('No model allowed')),patch.object(at.data_engine,'fetch',side_effect=AssertionError('No network allowed')),patch.object(at.research_tools,'literature',side_effect=AssertionError('No network allowed')):
            m=ae.create('',mode='demo');mid=m['id']
            ae.claim(mid);ae.run_loop(mid);m=ae.detail(mid)
            report=ae.download(mid,m['report']['path']).decode() if m['report'] else ''
            checks={'demo_completed':m['status']=='completed_unreviewed','zero_inference':m['used']['local']==m['used']['cloud']==0,
                    'replanned_after_failure':any(e['kind']=='action_failed' for e in m['events']) and len(m['evidence'])==1,
                    'report_integrity':bool(report) and 'SHA-256' in report,
                    'no_false_validation':'Fără review independent' in report}
            other=ae.create('Synthetic restart',mode='demo')
            mid=other['id'];ae.claim(mid);current=ae.begin_decision(mid)
            raw={'kind':'calculate','reason':'synthetic','args':{'expression':'2+2','unit':'1'},'evidence':[]}
            a=ae.validate(current,raw);ae.begin_action(mid,a,{})
            ae.recover();saved=ae.get(mid)
            checks['recovered_uncertain']=saved['status']=='interrupted' and saved['attempts'][a['fingerprint']]==['uncertain'] and saved['used']['tool']==1
            try:ae.claim(mid)
            except ValueError:checks['explicit_resume_required']=True
            else:checks['explicit_resume_required']=False
            if checks['explicit_resume_required']:
                ae.claim(mid,True)
                try:ae.validate(ae.get(mid),raw)
                except ValueError:checks['no_identical_replay']=True
                else:checks['no_identical_replay']=False
                ae.interrupt(mid)
            else:checks['no_identical_replay']=False
        print(json.dumps(checks,ensure_ascii=False,indent=2))
        passed=sum(checks.values());total=len(checks)
        print(f'{"PASS" if passed==total else "FAIL"}: {passed}/{total} offline autonomous acceptance checks')
        return 0 if passed==total else 1

if __name__=='__main__':
    raise SystemExit(main())
