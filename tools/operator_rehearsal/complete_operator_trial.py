"""One fixed comprehensive offline operator rehearsal; no product START.

Runs the published six-probe suite as one child (it owns its own subprocess
deadlines/audit fences), plus four actual independent walkthrough commands.
Each child has a private cwd/HOME, clean environment, bounded output and
deadline. Exact script pins and terminal/observation checks fail closed.
Trusted quiescent checkout, not a hostile-code or native sandbox.
"""
from dataclasses import dataclass
import hashlib
import os
from pathlib import Path
import re
import selectors
import signal
import stat
import subprocess
import sys
import tempfile
import time

HERE=Path(__file__).absolute().parent
MAX_SOURCE=65536
MAX_OUTPUT=65536
FINAL='PASS_COMPLETE_OPERATOR_TRIAL | 5/5 | OPERATIONAL_AUTHORITY_FALSE | HOLD_CURRENT_START'
HOLD='HOLD_COMPLETE_OPERATOR_TRIAL | fără START sau reluare automată.'


@dataclass(frozen=True,slots=True)
class Step:
    label:str
    file:str
    sha256:str
    argv:tuple
    timeout:int
    terminal:str
    required:tuple
    summary:str


STEPS=(
    Step('Bază: 6 probe','operator_trial_suite.py',
         '881ed64fdb276f2c52d5164b7eef987ee745dff4776ec5f011562d5b01cbce8c',(),210,
         'PASS_OPERATOR_TRIAL_OFFLINE | 6/6 | OPERATIONAL_AUTHORITY_FALSE | HOLD_CURRENT_START',(),
         '6/6 probe: proiecte, memorie, corecții, dovezi, buget V1 și exemple software/inginerie/research.'),
    Step('Director LOCAL V2','local_director_v2_walkthrough.py',
         '1ced8d30c606c33acf22b21282bd5bfca75fe3f664420487dd47bd50a7d9a6cc',('--walkthrough',),30,
         'PASS_LOCAL_DIRECTOR_V2 | SQLITE_MEMORY_CLOSED | TEMP_REMOVED | OPERATIONAL_AUTHORITY_FALSE | HOLD_CURRENT_START',
         ('Context: memorie semantică exactă și dovadă REUSE_FACT incluse în corpul LOCAL V2; SHA verificat, NOT_SENT.',
          'Răspuns: fixture sintetic independent, JSON strict validat; evaluator pur: 2+2 = 4.0, unitatea 1.',
          'Registru SQLite: Director local=1 sintetic, cloud=0, calcul=1 contabilizat; rezervat 32768 tokeni.',
          'Utilizare declarată de fixture: 2000 + 42 = 2042 tokeni. Utilizare AI reală: NECUNOSCUTĂ; apeluri reale 0.',
          'Grant sintetic revocat; chitanță fixture verificată. V1 READY neschimbat, fără grant sau acțiune reală.',
          'UNCERTAIN: rezervarea sintetică rămâne, calculul nu este contabilizat, grant revocat, fără reluare.',
          'STOP după dispatch sintetic: rollback atomic verificat; fără chitanță, acțiune, transport sau reluare.'),
         'Context exact în cerere NOT_SENT; răspuns sintetic, calcul pur 4.0, registru SQLite, STOP și UNCERTAIN.'),
    Step('Router modele FREE','provider_router_walkthrough.py',
         '18ebcf20c6c017b506095e6494803babe130dbe9c7725a1ecb625cdad922c980',('--walkthrough',),30,
         'PASS_PROVIDER_ROUTER | TEMP_FIXTURE_CLOSED | OPERATIONAL_AUTHORITY_FALSE',
         ('Același export cu date PRIVATE: HOLD, fără cloud.',
          'Pool aprobat, PRIVATE sau offline: LOCAL, fără export.',
          'Gemini indisponibil înainte de apel: alt model FREE aprobat poate fi ales (Groq sintetic).',
          'Ruta unică, preț necunoscut: HOLD.',
          'După rezultat UNCERTAIN: evaluatorul refuză altă rută; fără fallback/replay.',
          '  Fereastră comună/cont: 1/1 consumat; două modele NU înseamnă două cote.',
          '  Cont separat cu cotă disponibilă: HOLD la plafonul global 2/2.',
          'Date, prețuri și ferestre strict sintetice; nicio eligibilitate de producție dovedită.'),
         'Rute sintetice LOCAL/PUBLIC, ferestre comune de cotă și plafon global; fără eligibilitate reală dovedită.'),
    Step('Plan Director cu istoric','historical_director_planning_walkthrough.py',
         '59b2aa52bfed328e699af8498a0513f85a2f39757f9c89dd6d26b805c10a6b9c',('--walkthrough',),30,
         'PASS_HISTORICAL_DIRECTOR | SQLITE_MEMORY_CLOSED | OPERATIONAL_AUTHORITY_FALSE',
         ('Istoric: 5 lucrări similare, P90 observat 4 apeluri / 16000 tokeni / 80s durată de job.',
          'P90 rezervat: 4 apeluri / 131072 tokeni / 720s sumă timeout-uri, NU durata jobului.',
          'Plan consultativ: 4 apeluri / 16000 tokeni / 80s; rezervare conservatoare dacă ar fi admis: 131072 tokeni.',
          'Plafon existent: 8 apeluri / 262144 tokeni / 600s; neschimbat.',
          'Doar 4 lucrări: INSUFFICIENT_EVIDENCE, fără estimare istorică.',
          'Plafon 3 apeluri: HOLD_HARD_CAP, fără extindere implicită.',
          'STOP/OFF: HOLD. Istoricul nu este permisiune de execuție.'),
         'Estimare consultativă pe 5 lucrări sintetice, P90 observat separat de rezervat; plafon neschimbat.'),
    Step('Buget adaptiv V2','adaptive_budget_v2_walkthrough.py',
         '1ec9a83c945c6dcd1ba13cee5c109860bb6fb86be0073b63daa37cf1fcc716a1',('--walkthrough',),30,
         'PASS_BUDGET_V2_FIXTURE | SQLITE_MEMORY_CLOSED | PRODUCTION_ADMISSION_FALSE',
         ('  Rezultat: 2→5 specialist; 10/10 apeluri, 327680 rezervați / 1000 tokeni observați sintetic.',
          '  Rezultat: 2→6 specialist; 12/12 apeluri, 393216 rezervați / 1200 tokeni observați sintetic.',
          'Plafon global 10: +4 ar cere 12 apeluri totale. HOLD; rămân 4 rezervări.',
          'STOP activ: HOLD; nicio rezervare nouă.',
          'Rezultat incert: UNCERTAIN; rămân 5 apeluri și 163840 tokeni rezervați. Continuare automată refuzată.',
          'Fără model, furnizor, facturare, fallback plătit sau admitere în producție.'),
         'Extensiile +3/+4 validate în fixture V2 cu plafon 10/12; V1 rămâne limitat, producție neadmisă.'),
)

BASE_LABELS=('Proiecte și fișiere','Memorie automată','Corecție și uitare',
             'Reutilizare dovezi','Buget adaptiv','Software, inginerie, research')


class TrialHold(RuntimeError):pass


def _need(condition,reason):
    if not condition:raise TrialHold(reason)


def _identity(st):
    return st.st_dev,st.st_ino,st.st_mode,st.st_size,st.st_mtime_ns,st.st_ctime_ns


def _pinned_path(step):
    _need(any(step is known for known in STEPS),'UNKNOWN_STEP')
    path=HERE/step.file
    for parent in path.parents:
        _need(stat.S_ISDIR(parent.lstat().st_mode),'SOURCE_PIN')
    before=path.lstat()
    _need(stat.S_ISREG(before.st_mode) and 0<before.st_size<=MAX_SOURCE,'SOURCE_PIN')
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    try:
        _need(_identity(os.fstat(fd))==_identity(before),'SOURCE_PIN')
        raw=bytearray()
        while len(raw)<=MAX_SOURCE:
            part=os.read(fd,min(8192,MAX_SOURCE+1-len(raw)))
            if not part:break
            raw.extend(part)
        _need(len(raw)==before.st_size and _identity(os.fstat(fd))==_identity(path.lstat())==_identity(before)
              and hashlib.sha256(raw).hexdigest()==step.sha256,'SOURCE_PIN')
    finally:os.close(fd)
    return path


def _environment(private):
    return {'LANG':'C.UTF-8','LC_ALL':'C.UTF-8','TZ':'UTC','NAZERA_SESSION_POLICY':'restricted',
            'HOME':str(private),'XDG_CONFIG_HOME':str(private),'XDG_DATA_HOME':str(private),
            'XDG_CACHE_HOME':str(private),'TMPDIR':str(private)}


def _stop(proc):
    # The nested six-step suite catches SIGINT and terminates its own
    # independently sessioned children. Give cleanup a bounded chance.
    try:os.killpg(proc.pid,signal.SIGINT)
    except ProcessLookupError:pass
    try:proc.wait(timeout=4)
    except subprocess.TimeoutExpired:
        try:os.killpg(proc.pid,signal.SIGKILL)
        except ProcessLookupError:pass
        try:proc.wait(timeout=2)
        except subprocess.TimeoutExpired:pass
        raise TrialHold('CLEANUP_UNCERTAIN') from None


def _capture(step):
    path=_pinned_path(step)
    started=time.monotonic()
    with tempfile.TemporaryDirectory(prefix='nazera-complete-',dir='/tmp') as name:
        private=Path(name)
        _need(stat.S_IMODE(private.stat().st_mode)==0o700,'PRIVATE_CWD')
        proc=None
        try:
            # Exact existing CLI commands. Each includes its own audit fence;
            # wrapping the nested suite with a Popen-denying hook would stop
            # its six independently audited child workflows.
            proc=subprocess.Popen([sys.executable,'-I','-S','-B',str(path),*step.argv],
                cwd=private,env=_environment(private),stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,stderr=subprocess.PIPE,close_fds=True,start_new_session=True,
                umask=0o077)
            deadline=started+step.timeout
            captured={'stdout':bytearray(),'stderr':bytearray()}
            with selectors.DefaultSelector() as selector:
                for key,pipe in (('stdout',proc.stdout),('stderr',proc.stderr)):
                    os.set_blocking(pipe.fileno(),False)
                    selector.register(pipe,selectors.EVENT_READ,key)
                while selector.get_map():
                    remaining=deadline-time.monotonic()
                    _need(remaining>0,'TIMEOUT')
                    events=selector.select(remaining)
                    _need(bool(events),'TIMEOUT')
                    for key,_ in events:
                        try:chunk=os.read(key.fd,8192)
                        except BlockingIOError:continue
                        if not chunk:
                            selector.unregister(key.fileobj)
                            continue
                        captured[key.data].extend(chunk)
                        _need(sum(map(len,captured.values()))<=MAX_OUTPUT,'OUTPUT_LIMIT')
                remaining=deadline-time.monotonic()
                _need(remaining>0,'TIMEOUT')
                try:code=proc.wait(timeout=remaining)
                except subprocess.TimeoutExpired:raise TrialHold('TIMEOUT') from None
            return code,bytes(captured['stdout']),bytes(captured['stderr']),time.monotonic()-started
        except BaseException:
            if proc is not None:_stop(proc)
            raise
        finally:
            if proc is not None:
                for pipe in (proc.stdout,proc.stderr):
                    if pipe is not None:pipe.close()


def _validate(step,code,stdout,stderr):
    _need(type(code) is int and code==0,'NONZERO')
    _need(type(stdout) is bytes and type(stderr) is bytes and len(stdout)+len(stderr)<=MAX_OUTPUT,'OUTPUT_LIMIT')
    _need(not stderr,'STDERR')
    try:text=stdout.decode('utf-8','strict')
    except UnicodeError:raise TrialHold('ENCODING') from None
    _need(text.endswith('\n') and not text.endswith('\n\n') and '\r' not in text and '\0' not in text,'MARKER_MISMATCH')
    lines=text[:-1].split('\n')
    _need(lines[-1]==step.terminal and lines.count(step.terminal)==1
          and all(lines.count(line)==1 for line in step.required),'MARKER_MISMATCH')
    _need(not any(line.startswith(('PASS_','HOLD_','EXPECTED_OFFLINE_DEMO_OBSERVATIONS'))
                  for line in lines[:-1]),'AMBIGUOUS_MARKER')
    if step is STEPS[-1]:
        _need(lines.count('  V1: tentativa pentru specialist 5 rămâne SOFT_LIMIT.')==2,'MARKER_MISMATCH')
    if step is STEPS[0]:
        rows=[line for line in lines if re.match(r'^\[[0-9]+/6\]',line)]
        _need(len(rows)==6,'BASE_NOT_6_OF_6')
        for i,(label,row) in enumerate(zip(BASE_LABELS,rows),1):
            _need(re.fullmatch(r'\['+str(i)+r'/6\] '+re.escape(label)+r': PASS \([0-9]+\.[0-9]{2} s\) \| .+',row) is not None,
                  'BASE_NOT_6_OF_6')
        _need(sum(re.fullmatch(r'Rezultat: 6/6; durată totală [0-9]+\.[0-9]{2} s\.',line) is not None
                  for line in lines)==1,'BASE_NOT_6_OF_6')


def main(argv=None):
    argv=sys.argv[1:] if argv is None else argv
    if (argv!=[] or os.name!='posix' or os.geteuid()==0 or sys.version_info<(3,12)
        or not sys.flags.isolated or not sys.flags.no_site or not sys.dont_write_bytecode
        or 'RSA_DATA' in os.environ
        or os.environ.get('NAZERA_SESSION_POLICY','restricted').strip().lower()!='restricted'):
        print(HOLD);return 3
    if hasattr(sys.stdout,'reconfigure'):sys.stdout.reconfigure(encoding='utf-8')
    print('NAZERA | PROBĂ COMPLETĂ OFFLINE | HOLD_CURRENT_START',flush=True)
    total=time.monotonic();completed=0
    try:
        _need(len(STEPS)==5,'UNKNOWN_STEP')
        for step in STEPS:_pinned_path(step)
        for i,step in enumerate(STEPS,1):
            t=time.monotonic()
            try:
                code,out,err,elapsed=_capture(step)
                _validate(step,code,out,err)
            except (TrialHold,OSError,KeyboardInterrupt) as exc:
                reason=str(exc) if type(exc) is TrialHold else 'START_OR_INTERRUPT'
                known={'UNKNOWN_STEP','SOURCE_PIN','PRIVATE_CWD','TIMEOUT','OUTPUT_LIMIT','CLEANUP_UNCERTAIN',
                       'NONZERO','STDERR','ENCODING','MARKER_MISMATCH','AMBIGUOUS_MARKER','BASE_NOT_6_OF_6','START_OR_INTERRUPT'}
                print(f'[{i}/5] {step.label}: HOLD ({time.monotonic()-t:.2f} s) | '
                      +(reason if reason in known else 'HOLD'),flush=True)
                raise TrialHold('STEP_HOLD') from None
            completed+=1
            print(f'[{i}/5] {step.label}: PASS ({elapsed:.2f} s) | {step.summary}',flush=True)
    except (Exception,KeyboardInterrupt):
        print(f'Rezultat: {completed}/5 etape; restul nu au fost executate.',flush=True)
        print(HOLD,flush=True)
        return 3
    print(f'Rezultat: {completed}/5 etape (prima include 6 probe); durată totală {time.monotonic()-total:.2f} s.',flush=True)
    print('Fixture-uri sintetice POSIX; fără AI/API real, facturare, START, instalator, calificare Windows sau clienți reali.',flush=True)
    print(FINAL,flush=True)
    return 0


if __name__=='__main__':
    raise SystemExit(main())
