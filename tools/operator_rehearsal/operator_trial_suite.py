"""One fixed offline operator trial of existing synthetic POSIX workflows.

Trusted quiescent checkout; not hostile-code isolation or product START.
No user supplied path, command, argument, input, model, provider or payment.
Each child receives a minimal environment, a private temporary cwd/HOME,
a Python audit deny-effect fence, bounded pipes, and an independent deadline.
Child output is validated in memory and never relayed or logged.
"""
from dataclasses import dataclass
import hashlib
import os
from pathlib import Path
import selectors
import signal
import stat
import subprocess
import sys
import tempfile
import time

HERE=Path(__file__).absolute().parent
MAX_SOURCE=64*1024
MAX_OUTPUT=64*1024
STEP_TIMEOUT=30.0
LIMITS='Exemple sintetice POSIX; nu sunt clienți reali, instalator, START sau calificare Windows.'
FINAL='PASS_OPERATOR_TRIAL_OFFLINE | 6/6 | OPERATIONAL_AUTHORITY_FALSE | HOLD_CURRENT_START'
HOLD='HOLD_OPERATOR_TRIAL | fără pornire produs sau reluare automată.'

# Fixed child-only Python audit fence, supplementary to the existing five
# walkthrough fences. Not an OS sandbox or defense against hostile native code.
_BOOTSTRAP=r"""
import sys, runpy
def deny(event, args):
    if (event.startswith("socket.") or event in
        {"subprocess.Popen","os.system","os.posix_spawn","os.spawn","os.exec",
         "os.fork","os.forkpty","os.startfile","webbrowser.open","urllib.Request"}):
        raise PermissionError("offline trial")
sys.addaudithook(deny)
path=sys.argv[1]
sys.argv=sys.argv[1:]
runpy.run_path(path,run_name="__main__")
"""


@dataclass(frozen=True,slots=True)
class Step:
    label:str
    file:str
    sha256:str
    argv:tuple
    terminal:str
    observations:tuple
    summary:str


STEPS=(
    Step('Proiecte și fișiere','controlled_project_preview.py',
         'd5d59b7c6f5df9b2392d6a814c36ef9a220a1353347be23596b8afb4978f2e72',('--walkthrough',),
         'PASS_PREVIEW_OFFLINE | TEMP_REMOVED | OPERATIONAL_AUTHORITY_FALSE',
         ('Conversație nouă creată în proiectul selectat.','Ciornă salvată și recitită.',
          'Notă salvată și recitită.','date-demo.txt: Atlas: 12 V.','date-demo.txt: Lumen: 24 V.',
          'HOLD: STOP fixture; acțiune refuzată.'),
         'Conversații, ciorne, note, fișiere și separare proiecte; STOP verificat.'),
    Step('Memorie automată','automatic_memory_walkthrough.py',
         'f34c4d3b267ca3dc8f0b0487bb7be6026d7fb838314726300a898707fb51f4ed',('--walkthrough',),
         'PASS_AUTOMATIC_MEMORY | TEMP_REMOVED | OPERATIONAL_AUTHORITY_FALSE',
         ('PENDING: preferință 6/10; NU este fapt acceptat.',
          'După 3 zile simulate și redeschidere: propunerea exactă persistă; confirmare necesară.',
          'Acceptat atomic, propunerea retrasă; repetarea nu dublează.',
          'Lumen: niciun fapt din Atlas.','OFF și STOP: context refuzat, fără reluare.'),
         'Propunere păstrată după 3 zile simulate, acceptare explicită, izolare și STOP.'),
    Step('Corecție și uitare','controlled_memory_preview.py',
         '1089d31cfb3b7911bc1fba1ae39a8bcf81cf01fbb855fb00a1a9479a5de4af8e',('--walkthrough',),
         'PASS_MEMORY_PREVIEW | TEMP_REMOVED | OPERATIONAL_AUTHORITY_FALSE',
         ('SAVED_VERIFIED · Corecție recitită.',
          'Memorie activă · revizie 2 · declarat de utilizator: mașină albastră cu jante argintii',
          'SQLite redeschis · Memorie activă: goală · uitare logică verificată.',
          'STOP fixture · fără reluare.'),
         'Corecție confirmată și recitită; uitare logică persistentă, nu ștergere forensică.'),
    Step('Reutilizare dovezi','proof_reuse_walkthrough.py',
         'dcbf19fd44e4338d9368c404b9c0eb54cd2f64c260270a6794a46e4c6b81c5c8',('--walkthrough',),
         'PASS_PROOF_REUSE | TEMP_REMOVED | OPERATIONAL_AUTHORITY_FALSE',
         ('Conversația 3, după redeschidere și 3 zile simulate: REUSE_FACT.',
          'Cont nou B: REVERIFY_SPECIFIC — nicio dovadă pentru acest cont.',
          'Expirare: REVERIFY_SPECIFIC — data de valabilitate a trecut.',
          'Contradicție: REVERIFY_SPECIFIC — dovada veche nu este folosită.'),
         'Două dovezi reutilizate; cont nou, expirare și contradicție cer reverificare. Nu dovedește facturare.'),
    Step('Buget adaptiv','adaptive_budget_walkthrough.py',
         'd5947756a4d5482d8a0ce4d6cd9e904ab02fb92732abde7d8edd7506b41817a5',('--walkthrough',),
         'PASS_ADAPTIVE_BUDGET | TEMP_REMOVED | OPERATIONAL_AUTHORITY_FALSE',
         ('Rută fără preț zero dovedit: FREE_UNKNOWN, fără fallback plătit.',
          'Extensie admisă de evaluator: +2 specialist; 4 Director + 4 specialist = 8/8.',
          'Al 5-lea apel specialist: SOFT_LIMIT. +3/+4 suplimentare NU sunt încă implementate.',
          'Rezervare SQLite peste plafonul global: budget_exhausted.',
          'STOP activ: evaluator și rezervare refuzate.'),
         'Evaluare și registru SQLite sintetic: 8/8, plafon și STOP; extensia +3/+4 încă nu este implementată.'),
    Step('Software, inginerie, research','verify_demo_examples.py',
         '33ea01b0e476d113d86358e7a1d5f42da74b0dd6c5c8a8e2823d05c82b200282',(),
         'EXPECTED_OFFLINE_DEMO_OBSERVATIONS',
         ('SOFTWARE: VALID rows=2 / INVALID QUANTITY',
          'INGINERIE: Q=2 m3/h H=10.2849896312 m Ph=55.9410871032 W Pshaft=86.063210928 W; model nemasurat, 3/3 artefacte identice la octet',
          'RESEARCH: INCOMPLETE 18/17, lipseste E18; corectie numai in memorie PASS (integritate, nu surse verificate)'),
         'CSV valid/invalid; model pompă și 3 artefacte; research 18/17, corecție integritate 18/18 în memorie.'),
)


class TrialHold(RuntimeError):
    pass


def _need(condition,reason):
    if not condition:raise TrialHold(reason)


def _identity(st):
    return st.st_dev,st.st_ino,st.st_mode,st.st_size,st.st_mtime_ns,st.st_ctime_ns


def _pinned_path(step):
    _need(any(step is known for known in STEPS),'UNKNOWN_STEP')
    path=HERE/step.file
    # Fixed checkout path; no symlink directories or script replacement.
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
    finally:
        os.close(fd)
    return path


def _environment(private):
    # Explicit allowlist, not a copy of the user's environment.
    return {'LANG':'C.UTF-8','LC_ALL':'C.UTF-8','TZ':'UTC',
            'NAZERA_SESSION_POLICY':'restricted','HOME':str(private),
            'XDG_CONFIG_HOME':str(private),'XDG_DATA_HOME':str(private),
            'XDG_CACHE_HOME':str(private),'TMPDIR':str(private)}


def _kill(proc):
    try:
        os.killpg(proc.pid,signal.SIGKILL)
    except ProcessLookupError:
        pass
    try:
        proc.wait(timeout=2)
    except subprocess.TimeoutExpired:
        raise TrialHold('CLEANUP_UNCERTAIN') from None


def _capture(step):
    path=_pinned_path(step)
    started=time.monotonic()
    with tempfile.TemporaryDirectory(prefix='nazera-trial-',dir='/tmp') as name:
        private=Path(name)
        _need(stat.S_IMODE(private.stat().st_mode)==0o700,'PRIVATE_CWD')
        proc=None
        try:
            proc=subprocess.Popen([sys.executable,'-I','-S','-B','-c',_BOOTSTRAP,str(path),*step.argv],
                cwd=private,env=_environment(private),stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,stderr=subprocess.PIPE,close_fds=True,start_new_session=True,
                umask=0o077)
            deadline=started+STEP_TIMEOUT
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
                        try:
                            chunk=os.read(key.fd,8192)
                        except BlockingIOError:
                            continue
                        if not chunk:
                            selector.unregister(key.fileobj)
                            continue
                        captured[key.data].extend(chunk)
                        _need(sum(map(len,captured.values()))<=MAX_OUTPUT,'OUTPUT_LIMIT')
                remaining=deadline-time.monotonic()
                _need(remaining>0,'TIMEOUT')
                try:
                    code=proc.wait(timeout=remaining)
                except subprocess.TimeoutExpired:
                    raise TrialHold('TIMEOUT') from None
            return code,bytes(captured['stdout']),bytes(captured['stderr']),time.monotonic()-started
        except BaseException:
            if proc is not None:_kill(proc)
            raise
        finally:
            if proc is not None:
                for pipe in (proc.stdout,proc.stderr):
                    if pipe is not None:pipe.close()


def _validate(step,code,stdout,stderr):
    _need(type(code) is int and code==0,'NONZERO')
    _need(type(stdout) is bytes and type(stderr) is bytes and len(stdout)+len(stderr)<=MAX_OUTPUT,'OUTPUT_LIMIT')
    _need(not stderr,'STDERR')
    try:
        text=stdout.decode('utf-8','strict')
    except UnicodeError:
        raise TrialHold('ENCODING') from None
    # A terminal line must be exact, unique and literally last (one LF).
    _need(text.endswith('\n') and not text.endswith('\n\n') and '\r' not in text and '\0' not in text,'MARKER_MISMATCH')
    lines=text[:-1].split('\n')
    _need(lines[-1]==step.terminal and lines.count(step.terminal)==1
          and all(line in lines for line in step.observations),'MARKER_MISMATCH')
    _need(not any(line.startswith(('PASS_','HOLD_','EXPECTED_OFFLINE_DEMO_OBSERVATIONS'))
                  for line in lines[:-1]),'AMBIGUOUS_MARKER')
    if not step.argv:
        _need(tuple(lines)==(*step.observations,step.terminal),'MARKER_MISMATCH')


def main(argv=None):
    argv=sys.argv[1:] if argv is None else argv
    if (argv!=[] or os.name!='posix' or os.geteuid()==0 or sys.version_info<(3,12)
        or not sys.flags.isolated or not sys.flags.no_site or not sys.dont_write_bytecode
        or 'RSA_DATA' in os.environ
        or os.environ.get('NAZERA_SESSION_POLICY','restricted').strip().lower()!='restricted'):
        print(HOLD)
        return 3
    if hasattr(sys.stdout,'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    print('NAZERA | PROBĂ OPERATOR OFFLINE | HOLD_CURRENT_START',flush=True)
    print(LIMITS,flush=True)
    total=time.monotonic()
    completed=0
    try:
        _need(len(STEPS)==6,'UNKNOWN_STEP')
        for step in STEPS:_pinned_path(step)
        for i,step in enumerate(STEPS,1):
            t=time.monotonic()
            try:
                code,out,err,elapsed=_capture(step)
                _validate(step,code,out,err)
            except (TrialHold,OSError,KeyboardInterrupt) as exc:
                reason=str(exc) if type(exc) is TrialHold else 'START_OR_INTERRUPT'
                # Never relay exceptions from child OS/process paths.
                reasons={'UNKNOWN_STEP','SOURCE_PIN','PRIVATE_CWD','TIMEOUT','OUTPUT_LIMIT','CLEANUP_UNCERTAIN',
                         'NONZERO','STDERR','ENCODING','MARKER_MISMATCH','AMBIGUOUS_MARKER','START_OR_INTERRUPT'}
                print(f'[{i}/6] {step.label}: HOLD ({time.monotonic()-t:.2f} s) | '
                      +(reason if reason in reasons else 'HOLD'),flush=True)
                raise TrialHold('STEP_HOLD') from None
            completed+=1
            print(f'[{i}/6] {step.label}: PASS ({elapsed:.2f} s) | {step.summary}',flush=True)
    except (Exception,KeyboardInterrupt):
        print(f'Rezultat: {completed}/6; restul nu au fost executate.',flush=True)
        print(HOLD,flush=True)
        return 3
    print(f'Rezultat: {completed}/6; durată totală {time.monotonic()-total:.2f} s.',flush=True)
    print('Fără apeluri reale AI/API; exemplele research nu confirmă autenticitatea surselor.',flush=True)
    print(FINAL,flush=True)
    return 0


if __name__=='__main__':
    raise SystemExit(main())
