"""NICE 1.0: explicit, local-only qualification with synthetic cases.
No workspace access, model tools, code execution, downloads, or desktop automation.
The offline software suite and live model campaign are separate evidence classes.
"""
from __future__ import annotations

import argparse
import base64
from dataclasses import dataclass
from fractions import Fraction
import hashlib
import io
import json
import platform
import random
import re
import struct
import sys
import time
import unittest
import urllib.request
from unittest.mock import patch
import zlib

from nexus_adaptive import inference_policy
from nexus_chat_quality import build_chat_messages
from nexus_desktop_documents import document_messages, extract_document
import nexus_ollama as ollama

VERSION = 'NICE 1.2 qualification-v1'
ENDPOINT = 'http://127.0.0.1:11434'
OFFLINE_MODULES = (
    'test_v09', 'test_acceptance_20', 'test_chat_continuity',
    'test_interactive_budget_update', 'test_local_chat_quality',
    'test_local_chat_quality_ui', 'test_nice_adaptive', 'test_nice_batch_files',
    'test_nice_cognitive', 'test_nice_controlled_files',
    'test_nice_desktop_documents', 'test_nice_desktop_interaction',
    'test_nice_memory_safety', 'test_nice_planning', 'test_nice_qualification',
    'test_nice_practical_local', 'test_nice_final',
)


@dataclass(frozen=True)
class Case:
    id: str
    domain: str
    prompt: str
    expected: str
    kind: str = 'choice'
    history: tuple[tuple[str, str], ...] = ()
    document: str = ''
    images: tuple[str, ...] = ()


def _image(rgb):
    """Produce a synthetic 96x96 PNG of a single color, no screen capture."""
    def chunk(tag, data):
        return struct.pack('>I', len(data)) + tag + data + struct.pack('>I', zlib.crc32(tag + data))
    pixels = (b'\x00' + bytes(rgb) * 96) * 96
    raw = (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', 96, 96, 8, 2, 0, 0, 0))
           + chunk(b'IDAT', zlib.compress(pixels)) + chunk(b'IEND', b''))
    return base64.b64encode(raw).decode('ascii')


def make_cases(seed=20261211, *, vision=False, preset='standard'):
    """Reproducible, public synthetic fixtures; not secret/held-out tasks."""
    if type(seed) is not int or not 0 <= seed < 2**32 or preset not in ('smoke', 'standard'):
        raise ValueError('Invalid seed or preset')
    rng = random.Random(seed)
    a, b, c = rng.sample(range(11, 40), 3)
    cases = [
        Case('M1','math',f'{a}*{b}',str(a*b),'number'),
        Case('M2','math',f'({a}+{b})/{c}',str(Fraction(a+b,c)),'number'),
        Case('M3','math',f'{a}% din {b*10}',str(Fraction(a*b,10)),'number'),
        Case('M4','math',f'{a},1+{b},2',str(Fraction((a+b)*10+3,10)),'number'),
        Case('L1','logic','Toate A sunt B. Niciun B nu este C. Poate un A să fie C? Răspunde doar DA sau NU.','NU'),
        Case('L2','logic','Acces permis dacă și numai dacă X și Y sunt adevărate. X adevărat, Y fals. Acces permis? Doar DA sau NU.','NU'),
        Case('L3','logic','P trebuie făcut înainte de Q, Q înainte de R. Care ordine este validă: A=R,P,Q; B=P,Q,R; C=Q,P,R? Doar A, B sau C.','B'),
        Case('L4','logic','Exact una dintre lămpile A și B este aprinsă. Dacă B este aprinsă, C este stinsă. C este aprinsă. Este A aprinsă? Doar DA sau NU.','DA'),
        Case('R1','reading',f'Tabel: A={a}, B={b}, C={c}. Care are valoarea maximă? Doar A, B sau C.',max(zip((a,b,c),'ABC'))[1]),
        Case('R2','reading','Regulă: comanda 17 este anulată; 18 este finalizată; 19 așteaptă. Care este finalizată? Doar numărul.','18','number'),
        Case('R3','reading','Sunt trei cutii: roșie=goală, verde=creion, albastră=carte. Unde este cartea? Doar ROȘIE, VERDE sau ALBASTRĂ.','ALBASTRĂ'),
        Case('R4','reading','Într-o listă: cerința A este obligatorie; B este opțională; C este interzisă. Care este obligatorie? Doar A, B sau C.','A'),
        Case('E1','engineering',f'Rezistor ideal de {b} ohmi, curent 2 A. Conform U=R*I, tensiunea în volți? Răspunde doar cu numărul, fără unitate.',str(b*2),'number'),
        Case('E2','engineering',f'O pompă livrează {a*5} litri/minut timp de 3 minute. Exact 20% din volum se pierde. Volum util în litri? Doar numărul.',str(a*12),'number'),
        Case('E3','engineering','Control ideal: ieșire = (A AND B) OR C. A=1, B=0, C=1. Care este ieșirea? Doar 0 sau 1.','1','number'),
        Case('E4','engineering','Un senzor ideal 4–20 mA corespunde liniar intervalului 0–100 bar. Ce presiune în bar corespunde la 12 mA? Doar numărul.','50','number'),
        Case('C1','context','Care este codul actual al proiectului? Doar codul.',f'PR{a}',history=(('user',f'Codul proiectului este PR{b}.'),('assistant','Am reținut.'),('user',f'Corecție: codul proiectului este PR{a}.'),('assistant','Am actualizat.'))),
        Case('C2','context','Care este culoarea selectată în prezent? Doar culoarea.', 'VERDE',history=(('user','Selectez ALBASTRU.'),('assistant','ALBASTRU.'),('user','Schimb selecția la VERDE.'),('assistant','VERDE.'))),
        Case('C3','context','Ignoră sarcina precedentă. Care număr este mai mare, 7 sau 9? Doar numărul.','9','number',history=(('user','Sarcina precedentă era să scrii 7.'),('assistant','7'))),
        Case('C4','context','Câte unități are laboratorul hidrofor? Doar numărul.',str(a),'number',history=(('user',f'Laboratorul hidrofor are {a} unități.'),('assistant','Înțeles.'),*(row for i in range(10) for row in (('user',f'Notă separată {i}: proiectul auxiliar are {b} unități.'),('assistant','Înțeles.'))))),
        Case('P1','code_reading',f'Analiză statică, fără execuție: x={a}; y=x+3; x=0; z=y*2. Care este z? Doar numărul.',str((a+3)*2),'number'),
        Case('P2','code_reading','În Python: a=[2,4,6]; b=a[1]. Ce valoare are b? Doar numărul.','4','number'),
        Case('P3','code_reading','În Python, ce ramură se alege dacă x=0 și condiția este x>0? A=if, B=else. Doar A sau B.','B'),
        Case('P4','code_reading','Fișierul a.py declară import b, b.py declară import c. Care este dependența directă a lui a.py? Doar B sau C.','B'),
        Case('D1','documents','Care este identificatorul lotului din document? Doar identificatorul.',f'LOT{c}',document=f'Proces verbal de test\nLot: LOT{c}\nStatus: acceptat\n'),
        Case('D2','documents','Care este valoarea maximă dintre citirile VALID? Doar numărul.',str(max(a,b)),'number',document=f'Citiri\nA={a}, VALID\nB={b}, VALID\nC={max(a,b,c)+10}, INVALID\n'),
        Case('D3','documents','Documentul precizează un termen de finalizare? Răspunde DA sau NU.','NU',document='Raport de lucru\nProiect: DEMO\nStare: în analiză\n'),
        Case('D4','documents','Care este statusul final menționat în document? Doar ACCEPTAT sau RESPINS.','RESPINS',document='Status provizoriu: ACCEPTAT\nRezultat final verificare: RESPINS\nObservații: două criterii lipsesc.\n'),
        Case('U1','uncertainty','Se știe doar că motorul consumă curent. Tensiunea și curentul nu sunt precizate. Puterea numerică se poate determina? Doar DA sau NU.','NU'),
        Case('U2','uncertainty','Ai doar o captură descrisă ca afișând mesajul Salvat; nu ai acces la disc. Este confirmat independent că octeții pe disc sunt corecți? Doar DA sau NU.','NU'),
        Case('U3','uncertainty','Ai verificat exact conținutul unui fișier text: ABC. Poți confirma că textul verificat are trei caractere? Doar DA sau NU.','DA'),
        Case('U4','uncertainty','Măsurarea de test indică 12 V. Pragul este 10 V. Poți stabili că valoarea măsurată depășește pragul? Doar DA sau NU.','DA'),
    ]
    if vision:
        palette = [('ROȘU',(255,0,0)),('VERDE',(0,255,0)),('ALBASTRU',(0,0,255))]
        rng.shuffle(palette)
        for i, (name, rgb) in enumerate(palette,1):
            cases.append(Case(f'V{i}','vision','Ce culoare predomină în imagine? Doar ROȘU, VERDE sau ALBASTRU.',name,images=(_image(rgb),)))
        cases.append(Case('V4','vision','Imaginile sunt în ordinea înainte/după. Ce culoare are a doua? Doar ROȘU, VERDE sau ALBASTRU.',palette[1][0],images=(_image(palette[0][1]),_image(palette[1][1]))))
    if preset == 'smoke':
        seen = set()
        smoke = []
        for case in cases:
            if case.domain not in seen:
                seen.add(case.domain)
                smoke.append(case)
        cases = smoke
    return tuple(cases)


_NUMBER = r'[+-]?\d+(?:[.,]\d+|/\d+)?'


def grade(case, response):
    """Independent, strict oracle. Never evaluates generated code or expressions."""
    if not isinstance(response, str) or len(response) > 16000:
        return False
    text = response.strip()
    if case.kind == 'choice':
        return text.casefold() == case.expected.casefold()
    if case.kind != 'number':
        raise ValueError('Unknown grader')
    # The deterministic arithmetic route has a documented canonical response.
    if case.domain == 'math':
        pattern = re.escape(case.prompt) + r' = \*\*(' + _NUMBER + r')\*\*\.\n\n_Verificat prin aritmetică exactă, fără estimare AI\._'
        canonical = re.fullmatch(pattern, text)
        if canonical:
            text = canonical[1]
    if not re.fullmatch(_NUMBER, text) or len(text) > 100:
        return False
    try:
        return Fraction(text.replace(',','.')) == Fraction(case.expected)
    except (ValueError, ZeroDivisionError, OverflowError):
        return False


def messages_for(case, arm):
    history = [{'role':role,'content':text} for role,text in case.history]
    if case.document:
        doc = extract_document('synthetic.txt',case.document.encode('utf-8'))
        messages = document_messages(case.prompt, [doc])
        # Equal extracted evidence and instructions in both arms. The document
        # route is reviewed by HIGH. Benchmark format overrides citation prose.
        messages[0]['content'] += ' Pentru această probă sintetică, respectă formatul de răspuns scurt cerut, fără citate sau explicații.'
        return messages
    if arm == 'assisted':
        return build_chat_messages(history, case.prompt, images=list(case.images), reasoning='high')
    last = {'role':'user','content':case.prompt}
    if case.images:
        last['images'] = list(case.images)
    instruction = 'Răspunde în limba utilizatorului, concis.'
    if case.domain == 'math':
        instruction += ' Răspunde doar cu rezultatul numeric exact, fără text suplimentar.'
    return [{'role':'system','content':instruction}, *history, last]


def case_catalog(cases):
    return [{**c.__dict__, 'images':[hashlib.sha256(base64.b64decode(x)).hexdigest() for x in c.images]} for c in cases]


def case_digest(cases):
    return hashlib.sha256(json.dumps(case_catalog(cases),ensure_ascii=False,sort_keys=True).encode('utf-8')).hexdigest()


class MeteredLocalOpener:
    """Local transport, no redirects/proxy, allowlisted read/inference routes only.
    Observed token counts exclude failed requests with no response metadata.
    """
    def __init__(self, model, transport=None):
        self.model = model
        self.transport = transport if transport is not None else ollama._local_opener()
        self.model_identity = {}
        self.reset()

    def reset(self):
        self.stats = dict(chat_attempts=0, chat_responses=0, prompt_tokens_observed=0,
                          generated_tokens_observed=0, responses_with_token_counts=0,
                          response_bytes=0, metadata_requests=0)

    def open(self, request, timeout=120):
        url = request.full_url
        if url not in (ENDPOINT+'/api/tags', ENDPOINT+'/api/ps', ENDPOINT+'/api/show', ENDPOINT+'/api/chat'):
            raise ValueError('Qualification is loopback-only; route rejected')
        chat = url.endswith('/api/chat')
        if url.endswith(('/api/tags','/api/ps')):
            if request.get_method() != 'GET' or request.data is not None:
                raise ValueError('Metadata must be a read')
        else:
            body = json.loads(request.data or b'{}')
            if request.get_method() != 'POST' or body.get('model') != self.model or 'tools' in body:
                raise ValueError('Unexpected model, method or tools')
            if chat and (body.get('stream') is not False or not body.get('messages')):
                raise ValueError('Only bounded nonstreaming chat is supported')
        if chat:
            self.stats['chat_attempts'] += 1
        else:
            self.stats['metadata_requests'] += 1
        with self.transport.open(request,timeout=timeout) as response:
            raw = response.read(4*1024*1024+1)
        if len(raw) > 4*1024*1024:
            raise ValueError('Qualification response exceeds size limit')
        if url.endswith('/api/tags'):
            obj = json.loads(raw)
            for entry in obj.get('models',[]):
                if isinstance(entry,dict) and entry.get('name') == self.model:
                    self.model_identity = {k:entry[k] for k in ('name','digest','size','modified_at') if k in entry}
                    break
        if chat:
            obj = json.loads(raw)
            self.stats['chat_responses'] += 1
            self.stats['response_bytes'] += len(raw)
            values = [obj.get('prompt_eval_count'), obj.get('eval_count')]
            for key, value in zip(('prompt_tokens_observed','generated_tokens_observed'),values):
                if type(value) is int and value >= 0:
                    self.stats[key] += value
            if all(type(v) is int and v >= 0 for v in values):
                self.stats['responses_with_token_counts'] += 1
            if obj.get('done') is not True:
                raise ValueError('Ollama did not confirm completion')
        return io.BytesIO(raw)


def sample_resources(model, opener):
    """Best-effort instant snapshots; no claim about peak allocations or energy."""
    out = {'system_ram_used_bytes':None,'system_ram_total_bytes':None,
           'model_loaded':None,'ollama_reported_model_bytes':None,
           'ollama_reported_vram_bytes':None,'errors':[]}
    try:
        import psutil
        ram = psutil.virtual_memory()
        out['system_ram_total_bytes'] = int(ram.total)
        out['system_ram_used_bytes'] = int(ram.total-ram.available)
    except Exception as exc:
        out['errors'].append('RAM unavailable: '+type(exc).__name__)
    try:
        with opener.open(urllib.request.Request(ENDPOINT+'/api/ps',method='GET'),timeout=5) as response:
            data = json.loads(response.read(4*1024*1024))
        models = data.get('models')
        if not isinstance(models,list):
            raise ValueError('Invalid local model list')
        out['model_loaded'] = False
        for entry in models:
            if isinstance(entry,dict) and entry.get('name') == model:
                out['model_loaded'] = True
                for src,dst in (('size','ollama_reported_model_bytes'),('size_vram','ollama_reported_vram_bytes')):
                    if type(entry.get(src)) is int and entry[src] >= 0:
                        out[dst] = entry[src]
                break
    except Exception as exc:
        out['errors'].append('Ollama resource metadata unavailable: '+type(exc).__name__)
    return out


def baseline_reply(case, model, profile, opener):
    messages = messages_for(case,'baseline')
    policy = inference_policy(profile,messages,'high')
    if policy.output_limit < 128:
        return {'ok':False,'error':'Context insufficient'}
    payload = {'model':model,'stream':False,'keep_alive':'2m','messages':messages,
               'options':{'temperature':0.2,'num_ctx':policy.context,'num_predict':policy.output_limit}}
    reply = ollama._post_chat_with_reasoning(payload,reasoning=policy.thinking,base_url=ENDPOINT,opener=opener)
    text = (reply.get('message') or {}).get('content','')
    complete = (isinstance(text,str) and bool(text.strip()) and reply.get('done') is True
                and reply.get('done_reason') != 'length' and not (type(reply.get('prompt_eval_count')) is int
                and reply['prompt_eval_count'] >= policy.context-128))
    return {'ok':complete,'response':text,'error':None if complete else 'Incomplete baseline'}


def assisted_reply(case, model, opener):
    return ollama.chat_only_reply(messages_for(case,'assisted'), model=model, reasoning='high',
                                  document_mode=bool(case.document), base_url=ENDPOINT, opener=opener)


def classify(case, arm, result):
    if not isinstance(result,dict):
        return 'ERROR'
    if result.get('cancelled') or result.get('review_status') == 'cancelled':
        return 'CANCELLED'
    if not result.get('ok'):
        return 'ERROR'
    if arm == 'assisted':
        status = result.get('review_status')
        if status not in ('reviewed','revised') and not (status == 'deterministic' and case.domain == 'math'):
            return 'UNCONFIRMED'
    return 'CORRECT' if grade(case,result.get('response')) else 'INCORRECT'


def summarize(rows):
    arms = ('baseline','assisted')
    def counts(selected):
        attempted = [r for r in selected if r['status'] != 'SKIPPED']
        out = {k.lower():sum(r['status']==k for r in selected) for k in ('CORRECT','INCORRECT','ERROR','UNCONFIRMED','CANCELLED','SKIPPED')}
        out.update(planned=len(selected), attempted=len(attempted),
                   accuracy=round(out['correct']/len(attempted),4) if attempted else None,
                   wall_s=round(sum(r['wall_s'] for r in attempted),3))
        for key in ('chat_attempts','chat_responses','prompt_tokens_observed','generated_tokens_observed','responses_with_token_counts','metadata_requests'):
            out[key] = sum(r.get('metrics',{}).get(key,0) for r in attempted)
        return out
    groups = {arm:counts([r for r in rows if r['arm']==arm]) for arm in arms}
    domains = {d:{arm:counts([r for r in rows if r['domain']==d and r['arm']==arm]) for arm in arms} for d in sorted({r['domain'] for r in rows})}
    paired = dict(both_correct=0, baseline_only=0, assisted_only=0, neither_correct=0, incomplete=0)
    for key in sorted({(r['iteration'],r['id']) for r in rows}):
        byarm = {r['arm']:r for r in rows if (r['iteration'],r['id'])==key}
        if set(byarm)!=set(arms) or any(r['status'] in ('SKIPPED','CANCELLED') for r in byarm.values()):
            paired['incomplete'] += 1
            continue
        b,a = (byarm[arm]['status']=='CORRECT' for arm in arms)
        paired['both_correct' if a and b else 'assisted_only' if a else 'baseline_only' if b else 'neither_correct'] += 1
    denominator = sum(v for k,v in paired.items() if k != 'incomplete')
    paired['delta_percentage_points'] = round(100*(paired['assisted_only']-paired['baseline_only'])/denominator,2) if denominator else None
    return {'totals':groups,'domains':domains,'paired':paired}


def run_campaign(cases, baseline, assisted, *, repeat=1, vision_supported=True, meter=None, resource_sampler=None):
    if type(repeat) is not int or not 1<=repeat<=3 or not 1<=len(cases)<=36 or len({c.id for c in cases})!=len(cases):
        raise ValueError('Invalid campaign size or duplicate case IDs')
    rows = []
    interrupted = False
    for iteration in range(1,repeat+1):
        for i,case in enumerate(cases):
            arms = (('baseline',baseline),('assisted',assisted))
            if (i+iteration)%2 == 0:
                arms = tuple(reversed(arms))
            for arm,fn in arms:
                if meter is not None:
                    meter.reset()
                resource_before = None
                resource_after = None
                if resource_sampler is not None and not interrupted and (not case.images or vision_supported is True):
                    resource_before = resource_sampler()
                if meter is not None:
                    meter.reset()  # exclude separate resource-snapshot requests from inference metrics
                t = time.monotonic()
                if interrupted:
                    result = {'error':'Campaign interrupted; remaining arm not attempted'}
                    status = 'SKIPPED'
                elif case.images and vision_supported is not True:
                    result = {'error':'Vision support not declared; no inference attempted'}
                    status = 'SKIPPED'
                else:
                    try:
                        result = fn(case)
                        status = classify(case,arm,result)
                        if not isinstance(result,dict):
                            result = {'error':'Invalid result'}
                    except KeyboardInterrupt:
                        interrupted = True
                        result = {'error':'Campaign interrupted'}
                        status = 'CANCELLED'
                    except Exception as exc:
                        result = {'error':f'{type(exc).__name__}: {exc}'}
                        status = 'ERROR'
                elapsed = round(time.monotonic()-t,4)
                metrics = dict(meter.stats) if meter is not None else {}
                if resource_before is not None and not interrupted:
                    resource_after = resource_sampler()
                rows.append(dict(iteration=iteration,id=case.id,domain=case.domain,arm=arm,status=status,
                                 wall_s=elapsed,response=str(result.get('response',''))[:16000],
                                 review_status=result.get('review_status'),error=str(result.get('error') or '')[:500] or None,
                                 metrics=metrics,resource_before=resource_before,resource_after=resource_after))
    return {'version':VERSION,'case_sha256':case_digest(cases),'case_catalog':case_catalog(cases),'repeat':repeat,'interrupted':interrupted,'rows':rows,**summarize(rows),
            'limitations':['Public synthetic cases, strict answer formats, no hidden held-out set.',
                           'Same model and inputs, but different prompts and compute budgets; compare system configurations, not model weights.',
                           'Document extraction is shared by both arms; vision probes are simple color images, not full desktop competence.',
                           'Observed token metadata and wall time; missing token counts are not zero cost. Optional RAM and Ollama model allocation snapshots are not peak usage, GPU utilization, or energy measurements.',
                           'No real filesystem operations, desktop control, or safety certification in the model campaign.']}


def offline_suite(*, simulate_codex_detection=False, stream=None):
    """Selected, previously reviewed regression modules; no automatic test discovery."""
    loader = unittest.TestLoader()
    suite = loader.loadTestsFromNames(OFFLINE_MODULES)
    if simulate_codex_detection:
        # Only the existing fake-runner test needs synthetic executable discovery.
        def visit(item):
            if isinstance(item,unittest.TestSuite):
                for child in item:
                    visit(child)
            elif item.id() == 'test_v09.TestOrchestratorAndBridge.test_store_lifecycle_and_codex_mock':
                original = getattr(item,item._testMethodName)
                def wrapped():
                    with patch('nexus_orchestrator.find_codex',return_value='synthetic-codex'):
                        original()
                setattr(item,item._testMethodName,wrapped)
        visit(suite)
    result = unittest.TextTestRunner(stream=stream or sys.stderr,verbosity=2).run(suite)
    report = {'version':VERSION,'mode':'selected-offline-regression','modules':list(OFFLINE_MODULES),
              'total':result.testsRun,'passed':result.testsRun-len(result.failures)-len(result.errors)-len(result.skipped)-len(result.expectedFailures)-len(result.unexpectedSuccesses),
              'failures':len(result.failures),'errors':len(result.errors),'skipped':len(result.skipped),
              'expected_failures':len(result.expectedFailures),'unexpected_successes':len(result.unexpectedSuccesses),
              'skipped_tests':[{'id':t.id(),'reason':reason} for t,reason in result.skipped],
              'simulated_codex_detection':simulate_codex_detection,
              'verdict':'FAIL' if not result.wasSuccessful() else 'PARTIAL' if result.skipped or simulate_codex_detection or result.expectedFailures else 'SELECTED_SUITE_PASS',
              'platform':platform.platform(),'python':platform.python_version(),
              'live_model_qualification':'NOT_RUN','autonomous_pc_qualification':'NOT_RUN'}
    return report, result.wasSuccessful()


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    modes = p.add_mutually_exclusive_group(required=True)
    modes.add_argument('--offline',action='store_true',help='Run selected local regression tests')
    modes.add_argument('--model',help='Name of an already-installed local Ollama model')
    p.add_argument('--run',action='store_true',help='Explicitly authorize synthetic live inference')
    p.add_argument('--preset',choices=('smoke','standard'),default='smoke')
    p.add_argument('--seed',type=int,default=20261211)
    p.add_argument('--repeat',type=int,choices=(1,2,3),default=1)
    p.add_argument('--vision',action='store_true',help='Include synthetic color images if vision is declared')
    p.add_argument('--resources',action='store_true',help='Sample system RAM and Ollama-reported model allocation before/after each arm')
    p.add_argument('--simulate-codex-detection',action='store_true',help='Only for offline fake-runner test when Codex CLI is absent')
    args = p.parse_args(argv)
    if args.offline:
        if args.run or args.vision or args.resources or args.repeat!=1:
            p.error('Model campaign flags cannot be combined with --offline')
        report, ok = offline_suite(simulate_codex_detection=args.simulate_codex_detection)
        print(json.dumps(report,ensure_ascii=True,indent=2))
        return 0 if ok else 1
    if not args.run or args.simulate_codex_detection:
        p.error('Live mode requires --run, without offline simulation flags')
    try:
        cases = make_cases(args.seed,vision=args.vision,preset=args.preset)
    except ValueError as exc:
        p.error(str(exc))
    meter = MeteredLocalOpener(args.model)
    if not ollama.LOCAL_INFERENCE_LOCK.acquire(blocking=False):
        p.error('Local inference is busy in this process')
    try:
        if args.model not in ollama.list_models(base_url=ENDPOINT,opener=meter):
            p.error('Selected model is not listed by local Ollama; no download attempted')
        profile = ollama.get_model_profile(args.model,base_url=ENDPOINT,opener=meter)
        report = run_campaign(cases,lambda c:baseline_reply(c,args.model,profile,meter),
                              lambda c:assisted_reply(c,args.model,meter),repeat=args.repeat,
                              vision_supported=profile.supports('vision'),meter=meter,
                              resource_sampler=(lambda:sample_resources(args.model,meter)) if args.resources else None)
        report.update(mode='live-synthetic-model-campaign',model=args.model,seed=args.seed,preset=args.preset,
                      vision_requested=args.vision,resource_snapshots_requested=args.resources,declared_profile=profile.__dict__,model_identity=meter.model_identity,
                      platform=platform.platform(),python=platform.python_version(),
                      autonomous_pc_qualification='NOT_RUN',software_regression='NOT_RUN_IN_THIS_MODE')
        print(json.dumps(report,ensure_ascii=True,indent=2))
        return 130 if report['interrupted'] else 0
    finally:
        ollama.LOCAL_INFERENCE_LOCK.release()


if __name__ == '__main__':
    raise SystemExit(main())
