"""Explicit deterministic Docker checks; no model inference, no production data."""
import argparse
import json
import os
import tempfile

ALARM = '''
import math

def alarm_states(samples):
    alarm = False
    start = previous = None
    result = []
    for t, value in samples:
        if previous is not None and t - previous > 2:
            start = None
        previous = t
        valid = value is not None and math.isfinite(value)
        qualifies = valid and (value <= 8 if alarm else value >= 10)
        if not qualifies:
            start = None
        else:
            if start is None:
                start = t
            if t - start >= (3 if alarm else 4):
                alarm = not alarm
                start = None
        result.append(alarm)
    return result
'''

ENERGY = '''
import math

def energy_stats(t, p):
    if not isinstance(t, list) or not isinstance(p, list) or len(t) != len(p) or len(t) < 2:
        raise ValueError("invalid length")
    if any(type(x) not in (int, float) or not math.isfinite(x) for x in t + p):
        raise ValueError("invalid sample")
    if any(b <= a for a, b in zip(t, t[1:])) or any(x < 0 for x in p):
        raise ValueError("invalid time or power")
    energy = math.fsum((b-a)*(x+y)/120 for a,b,x,y in zip(t,t[1:],p,p[1:]))
    return {"energy_kwh": energy, "average_kw": energy/((t[-1]-t[0])/60), "net_kwh": .9*energy}
'''

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute', action='store_true', help='Run four isolated Docker fixtures')
    parser.add_argument('--candidate', action='store_true', help='Test only the fixed locked candidate tag, not production')
    args = parser.parse_args()
    if not args.execute:
        print('Dry-run: E01 reference/constant OFF and E10 reference/always reject. Add --execute. No inference.')
        return 0
    with tempfile.TemporaryDirectory(prefix='nazera-benchmark-check-') as temporary:
        os.environ['RSA_DATA'] = temporary
        os.environ['LOCALAPPDATA'] = temporary
        os.environ['GEMINI_API_KEY'] = ''
        # Imports after selecting the isolated profile. No calls to il.run/store.
        import intelligence_lab as il
        import engineering_suite as suite
        if args.candidate:
            from lab_reproducibility import CANDIDATE
            il.python_lab.IMAGE = CANDIDATE  # This standalone process only; never retag production.
        state = il.python_lab.status()
        if not state['ready']:
            print(json.dumps({'status':'Docker unavailable','reason':state['reason']},ensure_ascii=False))
            return 1
        if args.candidate:
            diagnostic=il.python_lab.diagnostic()
            if not diagnostic.get('success'):
                print('FAIL: candidate scientific lab diagnostic');return 1
            print('PASS: candidate scientific lab diagnostic',flush=True)
        e10 = dict(suite.REFS['E10'])
        checks = [
            ('E01 reference', 'E01', {'code':ALARM}, 100),
            ('E01 constant OFF', 'E01', {'code':'def alarm_states(samples): return [False]*len(samples)'}, 12.5),
            ('E10 reference', 'E10', {**e10,'code':ENERGY}, 70),
            ('E10 always reject', 'E10', {**e10,'code':'def energy_stats(t,p): raise ValueError("invalid")'}, 55),
        ]
        ok = True
        for name, tid, payload, expected in checks:
            actual = il.evaluate(tid,json.dumps(payload))
            passed = actual.get('state') == 'scored' and actual.get('automatic') == expected
            ok = ok and passed
            print(json.dumps({'probe':name,'expected':expected,'passed':passed,'evaluation':actual},ensure_ascii=False),flush=True)
        print('PASS: 4/4 Docker benchmark probes' if ok else 'FAIL: inspect probe output')
        return 0 if ok else 1

if __name__ == '__main__':
    raise SystemExit(main())
