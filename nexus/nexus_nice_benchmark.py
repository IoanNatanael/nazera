"""Opt-in, local-only smoke benchmark. No tools, real files, memory or external data.
Run manually: python nexus_nice_benchmark.py --model NAME --run
Public fixed cases are regression probes, not a held-out intelligence benchmark.
"""
from dataclasses import dataclass
from fractions import Fraction
import argparse
import json
import re
import time

from nexus_chat_quality import build_chat_messages
from nexus_cognitive import exact_arithmetic
from nexus_adaptive import inference_policy
import nexus_ollama as ollama

@dataclass(frozen=True)
class Case:
    id: str
    domain: str
    prompt: str
    expected: str

CASES = (
    Case('M1','math','12*15','180'),
    Case('M2','math','0,1+0,2','0,3'),
    Case('M3','math','(17-5)/8','1,5'),
    Case('M4','math','15% din 240','36'),
    Case('L1','logic','Dacă toate A sunt B și niciun B nu este C, poate un A să fie C? Răspunde doar DA sau NU.','NU'),
    Case('L2','logic','O regulă spune: acces permis doar dacă X și Y sunt adevărate. X este adevărat și Y este fals. Acces permis? Răspunde doar DA sau NU.','NU'),
    Case('D1','reading','Tabel: Ana=12, Radu=9, Mia=15. Cine are valoarea maximă? Răspunde doar cu numele.','Mia'),
    Case('D2','reading','Text: motorul A este oprit, motorul B este pornit. Care motor este pornit? Răspunde doar A sau B.','B'),
)


def grade(case, response):
    if not isinstance(response,str):
        return False
    text = response.strip()
    if case.domain == 'math':
        # Accept a bare number, or NICE's exact canonical rendering. No arbitrary
        # substring search: mentioning the right number does not earn credit.
        calculation = exact_arithmetic(case.prompt)
        if calculation and text == calculation.answer():
            return calculation.value == Fraction(case.expected.replace(',','.'))
        if not re.fullmatch(r'[+-]?\d+(?:[.,]\d+|/\d+)?',text):
            return False
        try:
            return Fraction(text.replace(',','.')) == Fraction(case.expected.replace(',','.'))
        except (ValueError, ZeroDivisionError, OverflowError):
            return False
    return text.casefold() == case.expected.casefold()


def run_campaign(baseline, assisted, *, cases=CASES):
    rows = []
    for i, case in enumerate(cases):
        # Alternate order to reduce systematic warm-up bias, not eliminate it.
        for name, fn in ((('baseline',baseline),('assisted',assisted)) if i % 2 == 0 else (('assisted',assisted),('baseline',baseline))):
            started = time.monotonic()
            try:
                result = fn(case.prompt)
                status = result.get('review_status')
                ok = bool(result.get('ok')) and status not in ('uncertain','not_reviewed','cancelled')
                response = result.get('response','')
                correct = grade(case,response) if ok else False
                error = None if ok else str(result.get('error') or status or 'unconfirmed')[:300]
            except Exception as exc:
                correct, error, response = False, str(exc)[:300], ''
            rows.append({'id':case.id,'domain':case.domain,'arm':name,'correct':correct,
                         'error':error,'wall_s':round(time.monotonic()-started,3), 'response':str(response)[:1000]})
    totals = {arm:{'correct':sum(r['correct'] for r in rows if r['arm']==arm),
                  'total':sum(r['arm']==arm for r in rows),
                  'errors':sum(r['error'] is not None for r in rows if r['arm']==arm),
                  'wall_s':round(sum(r['wall_s'] for r in rows if r['arm']==arm),3)} for arm in ('baseline','assisted')}
    return {'version':'NICE 0.6 smoke-v1','totals':totals,'rows':rows,
            'limitations':'Public fixed synthetic tasks; exact-match grading, single run, warm-up effects; not a general intelligence or safety qualification.'}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--model', required=True)
    p.add_argument('--run', action='store_true',help='Explicitly authorize local inference on the selected installed model')
    args = p.parse_args()
    if not args.run:
        p.error('Use --run to explicitly start local inference.')
    # No downloads, no automatic model switches, no custom endpoint.
    if args.model not in ollama.list_models():
        p.error('Selected model is not reported by local Ollama. No model downloaded.')
    if not ollama.LOCAL_INFERENCE_LOCK.acquire(blocking=False):
        p.error('Local inference is busy.')
    try:
        declared = ollama.get_model_profile(args.model)
        def baseline(prompt):
            messages = [{'role':'system','content':'Răspunde în limba utilizatorului, concis.'},{'role':'user','content':prompt}]
            policy = inference_policy(declared,messages,'high')
            if policy.output_limit < 128:
                return {'ok':False,'error':'Context insufficient'}
            payload = {'model':args.model,'stream':False,'keep_alive':'2m','messages':messages,
                       'options':{'temperature':0.2,'num_ctx':policy.context,'num_predict':policy.output_limit}}
            r = ollama._post_chat_with_reasoning(payload,reasoning=policy.thinking)
            text = str((r.get('message') or {}).get('content') or '').strip()
            valid = bool(text) and r.get('done') is not False and r.get('done_reason') != 'length' and not (isinstance(r.get('prompt_eval_count'),int) and r['prompt_eval_count'] >= policy.context-128)
            return {'ok':valid,'response':text,'error':None if valid else 'Incomplete baseline'}
        def assisted(prompt):
            return ollama.chat_only_reply(build_chat_messages([],prompt,reasoning='high'),model=args.model,reasoning='high')
        report = run_campaign(baseline,assisted)
        report['model'] = args.model
        report['declared_context'] = declared.declared_context
        print(json.dumps(report,ensure_ascii=False,indent=2))
    finally:
        ollama.LOCAL_INFERENCE_LOCK.release()

if __name__ == '__main__':
    main()
