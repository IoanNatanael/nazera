"""NEXUS controlled OpenCode transport for approved engineering and qualification."""
import argparse, base64, json, os, subprocess, time, urllib.request as web
import hashlib, uuid, threading
from nexus_provider_transport import Direct
from pathlib import Path
from aml.provider_budget import ProbeBudget, default_budget_path, PROBE_NAMES, mark_daily_limit, agent_call

ROOT=Path(__file__).resolve().parent
LAB = ROOT / 'NX_E8_live'
MODELS={'nemotron':('NVIDIA_API_KEY','https://integrate.api.nvidia.com/v1/chat/completions'),
        'nvidia/nemotron-3.5-super-vl-120b-a12b':('NVIDIA_API_KEY','https://integrate.api.nvidia.com/v1/chat/completions'),
        'poolside/laguna-xs-2.1':('NVIDIA_API_KEY','https://integrate.api.nvidia.com/v1/chat/completions'),
        'nvidia/nemotron-3.5-lightning-30b-a3b':('NVIDIA_API_KEY','https://integrate.api.nvidia.com/v1/chat/completions'),
        'gemini-3.5-flash-lite':('GEMINI_API_KEY','https://generativelanguage.googleapis.com/v1beta/openai/chat/completions'),
        'gemini-3.1-flash-lite':('GEMINI_API_KEY','https://generativelanguage.googleapis.com/v1beta/openai/chat/completions'),
        'gemini-3.8-flash':('GEMINI_API_KEY','https://generativelanguage.googleapis.com/v1beta/openai/chat/completions'),
        'openai/gpt-oss-120b':('GROQ_API_KEY','https://api.groq.com/openai/v1/chat/completions'),
        'qwen/qwen3.8-27b':('GROQ_API_KEY','https://api.groq.com/openai/v1/chat/completions')}
MODELS['gemini-4-hydrogen'] = MODELS['gemini-3.8-flash']
MODELS['gemini-auto'] = MODELS['gemini-3.8-flash']

MODEL_FAMILIES={
    'gemini-3.1-flash-lite':'gemini',
    'gemini-3.5-flash-lite':'gemini',
    'gemini-3.8-flash':'gemini',
    'gemini-4-hydrogen':'gemini',
    'gemini-auto':'gemini',
    'nemotron':'nvidia',
    'nvidia/nemotron-3.5-super-vl-120b-a12b':'nvidia',
    'nvidia/nemotron-3.5-lightning-30b-a3b':'nvidia',
    'poolside/laguna-xs-2.1':'poolside',
    'openai/gpt-oss-120b':'openai_oss',
    'qwen/qwen3.8-27b':'qwen',
}
CASCADE_ORDER=(
    'gemini-3.1-flash-lite',
    'gemini-3.5-flash-lite',
    'nvidia/nemotron-3.5-super-vl-120b-a12b',
    'poolside/laguna-xs-2.1',
    'openai/gpt-oss-120b',
    'nvidia/nemotron-3.5-lightning-30b-a3b',
)
MAX_ESCALATION_TOKENS=4500


def select_cross_family_pair(primary_model=None, excluded=()):
    """Select (step1_model, step2_model) from distinct model families for 2-step cascade."""
    blocked = set(excluded or ())
    candidates = [m for m in CASCADE_ORDER if m in MODELS and m not in blocked]
    if primary_model and primary_model in MODELS and primary_model not in blocked:
        step1 = primary_model
    elif candidates:
        step1 = candidates[0]
    else:
        return None, None
    fam1 = MODEL_FAMILIES.get(step1, step1)
    step2 = next((m for m in candidates if m != step1 and MODEL_FAMILIES.get(m, m) != fam1), None)
    return step1, step2


def run_cross_family_with_gate(primary_fn, escalate_fn, gate_fn, *, primary_model='gemini-3.1-flash-lite',
                               max_escalation_tokens=MAX_ESCALATION_TOKENS, excluded=()):
    """Run Step 1 + deterministic test gate; escalate at most once to a different family on failure."""
    if not callable(gate_fn):
        raise ValueError('Deterministic gate_fn is required')
    step1, step2 = select_cross_family_pair(primary_model, excluded=excluded)
    if step1 is None:
        return {'ok': False, 'steps': 0, 'escalate_to_next_executor': True, 'reason': 'NO_ELIGIBLE_MODEL'}
    res1 = primary_fn(step1)
    gate1 = gate_fn(res1) if res1.get('ok') else {'ok': False, 'error': res1.get('error', 'PRIMARY_FAILED')}
    if res1.get('ok') and gate1.get('ok'):
        return {'ok': True, 'steps': 1, 'model': step1, 'family': MODEL_FAMILIES.get(step1), 'result': res1, 'gate': gate1}
    if step2 is None:
        return {'ok': False, 'steps': 1, 'model': step1, 'escalate_to_next_executor': True,
                'reason': gate1.get('error', 'NO_CROSS_FAMILY_FALLBACK')}
    compact_error = str(gate1.get('error') or '')[:max_escalation_tokens * 3]
    res2 = escalate_fn(step2, compact_error=compact_error, max_tokens=max_escalation_tokens)
    gate2 = gate_fn(res2) if res2.get('ok') else {'ok': False, 'error': res2.get('error', 'ESCALATION_FAILED')}
    if res2.get('ok') and gate2.get('ok'):
        return {'ok': True, 'steps': 2, 'model': step2, 'family': MODEL_FAMILIES.get(step2), 'result': res2, 'gate': gate2}
    return {'ok': False, 'steps': 2, 'primary_model': step1, 'escalation_model': step2,
            'escalate_to_next_executor': True, 'reason': gate2.get('error', 'GATE_FAILED')}


def _run_deterministic_gate(gate_cmd, cwd=None, timeout=120, *, sandboxed=True):
    """Execute a deterministic verification command inside the bwrap sandbox by default."""
    if not isinstance(gate_cmd, (list, tuple)) or not gate_cmd:
        raise ValueError('gate_cmd must be a non-empty argv sequence')
    argv = list(gate_cmd)
    if sandboxed:
        work = Path(cwd).resolve() if cwd else LAB.resolve()
        argv = sandbox(int(timeout)) + ['--ro-bind', linux(work), '/work', *argv]
        run_cwd = None
    else:
        run_cwd = cwd
    proc = subprocess.run(argv, cwd=run_cwd, capture_output=True, text=True, timeout=timeout, shell=False)
    if proc.returncode == 0:
        return {'ok': True, 'returncode': 0, 'sandboxed': bool(sandboxed)}
    err = (proc.stderr or proc.stdout or f'exit {proc.returncode}')[-2000:]
    return {'ok': False, 'returncode': proc.returncode, 'sandboxed': bool(sandboxed), 'error': err}


def run_cascade(remaining, reserve, spent=0, *, job=None, cancel=None,
                primary_model='gemini-3.1-flash-lite', gate_cmd=None, gate_fn=None,
                runner_fn=None, max_escalation_tokens=MAX_ESCALATION_TOKENS, excluded=()):
    """Execute OpenCode 2-step cross-family cascade wired to run() and a deterministic gate."""
    exec_run = runner_fn if callable(runner_fn) else run
    shared_key = (job.get('key') if job and job.get('key') else uuid.uuid4().hex)
    base_folder = Path(job['folder']) if job and job.get('folder') else (LAB / ('run-' + shared_key[:10]))
    if gate_fn is None:
        if gate_cmd is None:
            raise ValueError('Either gate_cmd or deterministic gate_fn is required')
        gate_fn = lambda res: _run_deterministic_gate(gate_cmd, cwd=(res or {}).get('folder') or base_folder, sandboxed=True)

    def _step_job(step_suffix: str, extra_error: str = ''):
        if job:
            step_job = dict(job)
            step_job.setdefault('calls', 20)
            step_job.setdefault('seconds', 600)
        else:
            step_job = {
                'calls': 20,
                'seconds': 600,
                'task': (ROOT / 'qualification' / 'NX-TEST-001.txt').read_text(encoding='utf8'),
            }
        step_job['key'] = shared_key
        step_job['folder'] = base_folder.parent / (base_folder.name + step_suffix)
        if extra_error:
            base_task = str(step_job.get('task') or '')
            step_job['task'] = (base_task + '\n\n[GATE_ERROR]:\n' + extra_error)[:max_escalation_tokens * 4]
        return step_job

    def _primary(model):
        step_job = _step_job('-s1')
        ok = bool(exec_run(model, remaining, reserve, spent=spent, job=step_job, cancel=cancel))
        return {'ok': ok, 'model': model, 'folder': step_job['folder']}

    def _escalate(model, *, compact_error='', max_tokens=max_escalation_tokens):
        step_job = _step_job('-s2', compact_error)
        ok = bool(exec_run(model, remaining, reserve, spent=spent, job=step_job, cancel=cancel))
        return {'ok': ok, 'model': model, 'folder': step_job['folder']}

    return run_cross_family_with_gate(
        _primary,
        _escalate,
        gate_fn,
        primary_model=primary_model,
        max_escalation_tokens=max_escalation_tokens,
        excluded=excluded,
    )


def reserve_route(budget, job, model, body, remaining, reserve, cap):
    for actual in (tuple(PROBE_NAMES) if model == 'gemini-auto' else (model,)):
        payload = dict(body)
        if actual != 'nemotron':
            payload['model'] = actual
        data = json.dumps(payload, ensure_ascii=False).encode()
        if len(data)>900000 or (actual!='nemotron' and len(data)+8192>250000):
            return 'payload limit', actual, data
        state = agent_call(budget, job, actual, len(data)+8192, remaining, reserve, cap)
        if state != 'DAILY_LIMIT':
            return state, actual, data
    return 'DAILY_LIMIT', actual, data


FILES=('energy_monitor.py','test_energy_monitor.py','example_data.json','REPORT.md')
def qualification_summary():
    """Offline evidence only. Never selects or starts an executor."""
    evidence=json.loads((LAB/'qualification.json').read_text(encoding='utf8'))
    rows=[]
    for item in evidence['results']:
        folder=LAB/item['folder']
        if folder.resolve().parent!=LAB.resolve():
            raise ValueError('invalid run')
        for name in ('energy_monitor.py','test_energy_monitor.py','example_data.json','verification.json','numeric.txt'):
            path=folder/name
            if (path.is_symlink() or path.stat().st_size>500000 or
                    hashlib.sha256(path.read_bytes()).hexdigest()!=item['sha256'][name]):
                raise ValueError('evidence changed')
        rows.append(f"{item['label']} · {item['passed']}/{item['tests']} teste · {item['score']}/100")
    return "NX-TEST-001 · probe izolate, fără calificare autonomă\n" + "\n".join(rows)


def linux(p):
    p=p.resolve()
    return '/mnt/'+p.drive[0].lower()+p.as_posix()[2:]

def sandbox(seconds):
    return ['wsl.exe','-d','Ubuntu','--exec','timeout','-k','1',str(seconds),'bwrap',
        '--unshare-all','--unshare-user','--disable-userns','--new-session','--die-with-parent',
        '--ro-bind','/usr/bin','/usr/bin','--ro-bind','/usr/lib','/usr/lib','--symlink','usr/bin','/bin',
        '--symlink','usr/lib','/lib','--symlink','usr/lib64','/lib64','--ro-bind','/usr/lib64','/usr/lib64',
        '--proc','/proc','--dev','/dev','--tmpfs','/tmp','--clearenv','--setenv','HOME','/tmp',
        '--setenv','PATH','/usr/bin','--tmpfs','/work','--chdir','/work']

def run(model,remaining,reserve,spent=0,*,job=None,cancel=None):
    cap=job['calls'] if job else 20
    seconds=job['seconds'] if job else 600
    if not 1<=cap<=40 or not 30<=seconds<=900: raise ValueError('budget')
    key,url=MODELS[model]
    binary=LAB/'opencode'
    with binary.open('rb') as binary_file:
        digest=hashlib.file_digest(binary_file,'sha256').hexdigest()
    if digest!='68a16c6e3c1ee6d1872bfdc8d5f42aeedfed863cfff3fc4a69e895678d9e025b':
        raise ValueError('CLI integrity')
    auth=os.environ[key]
    budget=ProbeBudget(default_budget_path())
    if model!='nemotron' and (remaining-reserve<cap-spent or reserve<0):
        raise ValueError('Insufficient agent budget')
    folder=job['folder'] if job else LAB/('run-'+uuid.uuid4().hex[:10])
    folder.mkdir()
    print(folder,flush=True)
    task=job['task'] if job else (ROOT/'qualification/NX-TEST-001.txt').read_text(encoding='utf8')
    if not 0<=spent<cap: raise ValueError('spent')
    args=sandbox(seconds-10)+['--ro-bind',linux(binary),'/opencode','--ro-bind',linux(ROOT/'qualification/nx_worker.py'),'/worker.py','/usr/bin/python3','/worker.py']
    started=time.monotonic()
    def log(**row):
        with (folder/'audit.jsonl').open('a',encoding='utf8') as f:
            f.write(json.dumps(dict(t=round(time.monotonic()-started,3),**row))+'\n')
    log(model='nvidia/nemotron-3.5-lightning-30b-a3b' if model=='nemotron' else model,task=hashlib.sha256(task.encode()).hexdigest())
    proc=subprocess.Popen(args,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
            env={k:v for k,v in os.environ.items() if k.upper() in ('SYSTEMROOT','WINDIR','PATH','USERPROFILE','LOCALAPPDATA','TEMP','TMP')})
    timer=threading.Timer(seconds-3,proc.kill)
    def watch():
        while proc.poll() is None:
            if cancel.wait(0.25):
                proc.kill()
                return
    if cancel is not None: threading.Thread(target=watch,daemon=True).start()
    timer.start()
    def send(**item):
        proc.stdin.write(json.dumps(item).encode()+b'\n')
        proc.stdin.flush()
    count=0
    finished=False
    ready=False
    try:
        send(model=model,task=task,**({k:job[k] for k in ('source','write','commands','text_only') if k in job} if job else {}))
        while True:
            line=proc.stdout.readline(4000000)
            if not line: break
            msg=json.loads(line)
            if msg.get('isolated') is True:
                ready=True
                log(isolated=True)
            elif 'call' in msg:
                body=msg['call']
                if not ready or count+spent>=cap or body['model']!=model or not body.get('stream'):
                    log(stop='call guard',stream=body.get('stream'))
                    send(status=400,body=base64.b64encode(b'{"error":{"message":"budget exhausted"}}').decode())
                    break
                if model=='nemotron':
                    body['model']='nvidia/nemotron-3.5-lightning-30b-a3b'
                    body['chat_template_kwargs']={'enable_thinking':False}
                if job and job.get('text_only'):
                    for option in ('tools','tool_choice','parallel_tool_calls'):
                        body.pop(option, None)
                while True:
                    while True:
                        if time.monotonic()-started>seconds-10 or proc.poll() is not None or (cancel and cancel.is_set()): raise TimeoutError
                        state,actual,data=reserve_route(budget,job['key'] if job else folder.name,model,body,remaining,reserve,cap)
                        if state not in ('TPM_LIMIT','RPM_LIMIT'): break
                        time.sleep(2)
                    if state!='ATTEMPT_RESERVED':
                        log(stop=state)
                        return False
                    count+=1
                    log(call=count,size=len(data),actual_model=actual)
                    req=web.Request(url,data,{'Authorization':'Bearer '+auth,'Content-Type':'application/json','User-Agent':'NEXUS-Qualification/0.12'})
                    try:
                        with web.build_opener(web.ProxyHandler({}),Direct()).open(req,timeout=min(50,max(1,seconds-6-(time.monotonic()-started)))) as res:
                            raw=res.read(2500000)
                        log(http=200,bytes=len(raw))
                    except (TimeoutError,web.URLError) as e:
                        if not isinstance(e, web.HTTPError):
                            log(stop=type(e).__name__)
                            return False
                        log(http=e.code)
                        if e.code == 429 and model == 'gemini-auto':
                            reason = e.read(65536).lower()
                            if any(tag in reason for tag in (b'perday', b'per_day', b'per day', b'requests/day')):
                                mark_daily_limit(budget,actual)
                                log(daily_limit=actual)
                                if count+spent < cap:
                                    continue
                        if e.code in (429,503) and count+spent<cap:
                            time.sleep(4)
                            send(status=e.code,body=base64.b64encode(b'{"error":{"message":"temporary unavailability"}}').decode())
                            break
                        return False
                    send(status=200,body=base64.b64encode(raw).decode())
                    break
            elif job and 'snapshot' in msg:
                if msg.get('violations') or not set(msg['snapshot']).issubset(job['write']):
                    log(stop='unauthorized change',violations=msg.get('violations'))
                    break
                tmp=folder/'checkpoint.tmp'
                tmp.write_text(json.dumps(msg['snapshot']),encoding='utf8')
                tmp.replace(folder/'checkpoint.json')
                log(checkpoint=hashlib.sha256((folder/'checkpoint.json').read_bytes()).hexdigest())
            elif not job and msg.get('file') in FILES:
                with (folder/msg['file']).open('wb') as f:
                    f.write(base64.b64decode(msg['data'],validate=True))
                log(saved=msg['file'])
            else:
                if msg.get('exit')==0: finished=True
                log(**msg)
    finally:
        timer.cancel()
        if proc.poll() is None:
            proc.stdin.close()
            try: proc.wait(timeout=2)
            except subprocess.TimeoutExpired: proc.kill()
        log(total_calls=count)
    if job and job.get('text_only'):
        return finished and proc.returncode == 0
    if job: return finished and (folder/"checkpoint.json").exists() and proc.returncode==0
    return finished and all((folder/f).is_file() for f in FILES)

def fallback_preflight(store, cancel=None):
    """Shared OpenCode fallback prerequisites, before either execution path."""
    import shutil, sqlite3
    def fail(code, detail):
        return dict(ok=False, response='', code=code, detail=detail)
    if cancel and cancel.is_set():
        return fail('CANCELLED', 'Operator STOP.')
    if store.get_setting('opencode_text_fallback', '0') != '1':
        return fail('NOT_AUTHORIZED', 'OpenCode/Gemini nu este autorizat în Configurare → Ordine de fallback.')
    if not os.environ.get('GEMINI_API_KEY', '').strip():
        return fail('MISSING_API_KEY', 'GEMINI_API_KEY lipsește din mediul NEXUS.')
    if not (LAB/'opencode').is_file():
        return fail('MISSING_ISOLATED_CLI', 'Executabilul OpenCode izolat lipsește.')
    if not shutil.which('wsl.exe'):
        return fail('MISSING_WSL', 'WSL nu este disponibil pentru sandboxul OpenCode.')
    # The same read-only ledger used by reporting and the actual reservation
    # guard can establish a hard daily block without launching an executor.
    # Unknown or temporarily rate-limited counters are not a daily block.
    try:
        from aml.provider_budget import gemini_quota_snapshot
        snapshot = gemini_quota_snapshot(default_budget_path(), time.time())
        models = snapshot['models']
        if models and all(r['state'] in ('DISABLED', 'LOCAL_DAILY_LIMIT', 'DAILY_LIMIT_OBSERVED')
                          for r in models):
            return fail('DAILY_LIMIT', 'Toate modelele Gemini din ruta configurată sunt dezactivate sau la limita zilnică.')
    except (OSError, ValueError, TypeError, KeyError, ImportError, sqlite3.Error):
        pass  # The actual transactional budget guard remains authoritative.
    return None


def text_fallback_detailed(store, prompt, cancel=None):
    """Text-only fallback with safe diagnostic codes. Never expose API keys or raw logs."""
    import tempfile, sqlite3

    def fail(code, detail):
        return dict(ok=False, response='', code=code, detail=detail)

    rejected = fallback_preflight(store, cancel)
    if rejected:
        return rejected
    if len(prompt.encode()) > 180000:
        return fail('PROMPT_TOO_LARGE', 'Textul depășește limita autorizată.')
    try:
        with tempfile.TemporaryDirectory(prefix='nexus-opencode-text-') as tmp:
            folder = Path(tmp)/'reply'
            job = dict(folder=folder, key=uuid.uuid4().hex, calls=3, seconds=120,
                       task='Fără instrumente sau acces la fișiere. Răspunde doar pe baza textului. '
                            'Dacă ai nevoie de acces extern sau operații locale, răspunde BLOCKED.\n'+prompt,
                       text_only=True, source={}, write=[], commands=[])
            ok = run('gemini-auto', 3, 0, job=job, cancel=cancel)
            if cancel and cancel.is_set():
                return fail('CANCELLED', 'Operator STOP.')
            audit = folder/'audit.jsonl'
            if not audit.is_file():
                return fail('NO_AUDIT', 'OpenCode nu a furnizat jurnalul de execuție.')
            rows = [json.loads(line) for line in audit.read_text(encoding='utf8').splitlines()]
            # Only known diagnostic categories may leave the temporary workspace.
            allowed = {'AGENT_LIMIT', 'DAILY_LIMIT', 'TPM_LIMIT', 'RPM_LIMIT',
                       'payload limit', 'call guard', 'TimeoutError', 'URLError',
                       'unauthorized change'}
            stops = [r.get('stop') for r in rows if 'stop' in r]
            if stops:
                code = stops[-1] if isinstance(stops[-1], str) and stops[-1] in allowed else 'RUN_GUARD'
                return fail(code, 'OpenCode oprit de transport/buget/sandbox: ' + code)
            if not ok:
                http = [r['http'] for r in rows if type(r.get('http')) is int]
                detail = ('Ultimul HTTP: ' + str(http[-1]) + '.') if http else 'Procesul izolat nu a terminat cu succes.'
                return fail('RUN_FAILED', detail)
            parts = []
            for row in rows:
                if 'event' not in row:
                    continue
                try:
                    event = json.loads(row['event'])
                except ValueError:
                    continue
                if event.get('type') in ('error','tool_use'):
                    return fail('INVALID_TEXT_RESULT', 'OpenCode a raportat eroare sau a cerut instrumente.')
                if event.get('type') == 'text':
                    parts.append(event['part']['text'])
            answer = '\n'.join(parts).strip()
            if answer and not answer.upper().startswith(('BLOCKED','UNCERTAIN','CLARIFY')):
                return dict(ok=True, response=answer, code='OK', detail='Rezultat text disponibil.')
            return fail('NO_USABLE_RESULT', 'Răspuns absent, blocat sau incert.')
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError, AttributeError, sqlite3.Error) as exc:
        # Never forward exception messages, which may contain local paths or credentials.
        code = 'CLI_INTEGRITY' if isinstance(exc, ValueError) and str(exc) == 'CLI integrity' else type(exc).__name__
        return fail(code, 'Transport OpenCode eșuat: ' + code)


def text_fallback(store, prompt, cancel=None):
    """Compatibility API for callers that only require the text."""
    result = text_fallback_detailed(store, prompt, cancel)
    return result['response'] if result['ok'] else None


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('--model',choices=MODELS,required=True)
    cli.add_argument('--remaining',type=int,required=True)
    cli.add_argument('--reserve',type=int,required=True)
    cli.add_argument('--confirmed-free',action='store_true',required=True)
    cli.add_argument('--spent',type=int,default=0)
    args=cli.parse_args()
    raise SystemExit(0 if run(args.model,args.remaining,args.reserve,args.spent) else 1)

