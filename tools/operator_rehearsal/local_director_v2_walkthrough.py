"""Actual offline V2 Director lifecycle, synthetic owners only.

Existing socketless test fixtures import the actual application module with
deny-only provider stubs; no app START, socket, model, real profile or
transport. NZ679/NZ682/NZ685 execute unmodified, including pure arithmetic
and the actual disposable accounting transaction.
"""
from contextlib import ExitStack,redirect_stdout,redirect_stderr
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent
FINAL='PASS_LOCAL_DIRECTOR_V2 | SQLITE_MEMORY_CLOSED | TEMP_REMOVED | OPERATIONAL_AUTHORITY_FALSE | HOLD_CURRENT_START'
HOLD='HOLD_LOCAL_DIRECTOR_V2'
DENIED_IMPORTS={'credentials','engine','external_providers','gemini_api',
                'engineering_execution','intelligence_lab','python_lab','data_engine'}


def need(ok):
    if not ok:raise ValueError(HOLD)


def _deny_effects(event,args):
    # The existing selected fixture uses the actual app/engine-adjacent
    # Python modules with explicit deny-only provider stubs. Block real
    # provider imports and all audited process/network sinks.
    if event=='import' and args and args[0].split('.',1)[0] in DENIED_IMPORTS:
        raise PermissionError(HOLD)
    if (event.startswith('socket.') or event in
        {'subprocess.Popen','os.system','os.posix_spawn','os.spawn','os.exec',
         'os.fork','os.forkpty','os.startfile','webbrowser.open','urllib.Request'}):
        raise PermissionError(HOLD)


def _denied(*args,**kwargs):
    raise PermissionError(HOLD)


class _Silent:
    """Never relay private/raw fixture output or diagnostic paths."""
    def __init__(self):self.count=0
    def write(self,text):
        self.count+=len(text)
        need(self.count<=65536)
        return len(text)
    def flush(self):pass


def _case(mode):
    need(mode in ('SUCCESS','UNCERTAIN','STOP'))
    from test_project_selected_local_v2_ledger_fixture import Tests
    import project_selected_local_v2_ledger_fixture as ledger
    import project_selected_local_context_request_v2 as request
    import project_mission_execution as execution
    import security_state as host
    from security_control import SecurityControl

    harness=Tests('test_actual_lifecycle_atomic_receipt_and_original_ready_unchanged')
    paths=()
    db=None
    captured=[]
    try:
        with harness.fixture(uncertain=mode=='UNCERTAIN') as (owner,args,turn,ctx,factual,proof,db,data):
            paths=(Path(factual),Path(proof),turn.f.profile.parent,ctx.path)
            before=(turn.snap(),ctx.state(),factual.read_bytes(),proof.read_bytes())
            protected_paths=(turn.f.path,turn.f.marker,ctx.f.path,ctx.f.marker)
            protected_before=tuple(p.read_bytes() for p in protected_paths)
            ledger_before=ledger._snapshot(owner.a.ledger,False)
            real_prepare=request.prepare_request
            def prepare(*a,**kw):
                # Observe actual typed packet; never substitute bytes or
                # generate model output here.
                value=real_prepare(*a,**kw)
                need(type(value) is request.PreparedContextRequest and value.status=='PREPARED_NOT_SENT'
                     and value.transport_started is False and value.operational_authority is False)
                receipt=owner.a.response_approval.receipt
                need(value.request_sha256==receipt.request_sha256==sha256(value.request_body).hexdigest())
                body=json.loads(value.request_body)
                content=body['messages'][0]['content']
                need(content.startswith(request.FRAME))
                context_raw=content[len(request.FRAME):].encode('ascii')
                need(sha256(context_raw).hexdigest()==receipt.source_sha256)
                source=json.loads(context_raw)
                facts=source['context']['factual_memory']['accepted']['records']
                need(any(r['value']=='mașină roșie cu jante aurii' and
                         r['provenance']=='USER_REPORTED' and r['match']=='semantic' for r in facts)
                     and source['proof_advisory']['state']=='REUSE_FACT'
                     and source['proof_advisory']['billing_inference'] is False
                     and source['proof_advisory']['independent_count']==2)
                captured.append((value.request_sha256,value.source_sha256))
                return value
            with ExitStack() as stack:
                stack.enter_context(patch.object(request,'prepare_request',side_effect=prepare))
                stack.enter_context(patch.object(execution,'run_local_turn',side_effect=_denied))
                stack.enter_context(patch.object(turn.ae.tools,'invoke',side_effect=_denied))
                stack.enter_context(patch.object(turn.ae.tools,'execute',side_effect=_denied))
                if mode=='STOP':
                    real_dispatch=SecurityControl.dispatch
                    def stop(control,lease,req):
                        result=real_dispatch(control,lease,req)
                        ctx.f.latch.set()
                        return result
                    stack.enter_context(patch.object(SecurityControl,'dispatch',autospec=True,side_effect=stop))
                result=ledger.run_ledger(owner,owner.a,*args[2:])
                need(len(captured)==1 and ledger.run_ledger(owner,owner.a,*args[2:])==ledger.HOLD
                     and len(captured)==1)
            need((turn.ro.calls,turn.x.calls)==(0,0) and not (turn.folder/'steps').exists())
            if mode=='STOP':
                need(result==ledger.ROLLED_BACK and ledger._snapshot(owner.a.ledger,False)==ledger_before
                     and ctx.f.latch.is_set())
                # Never clear STOP to repeat protected reads.
                need(factual.read_bytes()==before[2] and proof.read_bytes()==before[3]
                     and tuple(p.read_bytes() for p in protected_paths)==protected_before)
            else:
                need((turn.snap(),ctx.state(),factual.read_bytes(),proof.read_bytes())==before)
                with host.read_transaction(turn.f.path,fixture=turn.f.pin) as original:
                    mission=json.loads(original.execute('SELECT payload FROM agent_missions').fetchone()[0])
                    need(mission['status']=='ready' and mission['used']=={'steps':0,'local':0,'cloud':0,'tool':0}
                         and original.execute('SELECT COUNT(*) FROM grants').fetchone()==(0,)
                         and original.execute('SELECT COUNT(*) FROM executions').fetchone()==(0,))
                stored=db.execute('SELECT binding_sha256,receipt_sha256,canonical FROM v2_fixture_receipt').fetchone()
                need(stored is not None and stored[:2]==(result.binding_sha256,result.receipt_sha256)
                     and sha256(stored[2].encode('ascii')).hexdigest()==result.receipt_sha256)
                receipt=json.loads(stored[2])
                need(receipt['binding']==data and receipt['synthetic_only'] is True
                     and receipt['transport_started'] is False and receipt['operational_authority'] is False
                     and db.execute('SELECT revoked,routes,cloud_data FROM grants').fetchall()==[(1,'["local"]','[]')])
                rows=db.execute('SELECT action,state,calls,tokens,transport_started,observed_calls,observed_tokens '
                                'FROM executions ORDER BY rowid').fetchall()
                if mode=='UNCERTAIN':
                    need(result.status=='UNCERTAIN_SYNTHETIC_ACCOUNTING' and result.arithmetic_result is None
                         and rows==[('director','uncertain',1,32768,0,1,2042)])
                else:
                    need(result.status=='SYNTHETIC_LEDGER_VERIFIED' and result.arithmetic_result==4.0
                         and result.operational_authority is False and result.billing_inference is False
                         and rows==[('director','succeeded',1,32768,0,1,2042),
                                    ('calculate','succeeded',0,0,0,0,0)])
                need((result.synthetic_reserved_calls,result.synthetic_reserved_tokens)==(1,32768))
    finally:
        need(harness.doCleanups())
    need(paths and all(not p.exists() for p in paths))
    try:db.execute('SELECT 1')
    except sqlite3.ProgrammingError:pass
    else:raise ValueError(HOLD)


def run(emit):
    _case('SUCCESS')
    emit('Context: memorie semantică exactă și dovadă REUSE_FACT incluse în corpul LOCAL V2; SHA verificat, NOT_SENT.')
    emit('Răspuns: fixture sintetic independent, JSON strict validat; evaluator pur: 2+2 = 4.0, unitatea 1.')
    emit('Registru SQLite: Director local=1 sintetic, cloud=0, calcul=1 contabilizat; rezervat 32768 tokeni.')
    emit('Utilizare declarată de fixture: 2000 + 42 = 2042 tokeni. Utilizare AI reală: NECUNOSCUTĂ; apeluri reale 0.')
    emit('Grant sintetic revocat; chitanță fixture verificată. V1 READY neschimbat, fără grant sau acțiune reală.')
    emit('Repetarea aceleiași aprobări: HOLD, fără reluare.')
    _case('UNCERTAIN')
    emit('UNCERTAIN: rezervarea sintetică rămâne, calculul nu este contabilizat, grant revocat, fără reluare.')
    _case('STOP')
    emit('STOP după dispatch sintetic: rollback atomic verificat; fără chitanță, acțiune, transport sau reluare.')
    emit('Calificare necesară înainte de runtime: politică V2 protejată, transport/răspuns, buget/STOP, model local și platformă nativă.')


def main(argv=None):
    argv=sys.argv[1:] if argv is None else argv
    if (argv!=['--walkthrough'] or os.name!='posix' or os.geteuid()==0
        or not sys.flags.isolated or not sys.flags.no_site or not sys.dont_write_bytecode
        or 'RSA_DATA' in os.environ
        or os.environ.get('NAZERA_SESSION_POLICY','restricted').strip().lower()!='restricted'
        or any(name in sys.modules for name in ('app','autonomous_engine',*DENIED_IMPORTS))):
        print(HOLD,file=sys.stderr);return 3
    sys.path[:0]=[str(HERE),str(ROOT),str(ROOT/'tests')]
    sys.addaudithook(_deny_effects)
    previous=os.umask(0o077)
    temp=None
    try:
        if hasattr(sys.stdout,'reconfigure'):sys.stdout.reconfigure(encoding='utf-8')
        temp=tempfile.TemporaryDirectory(prefix='nz689-v2-',dir='/tmp')
        home=Path(temp.name)
        env={'LANG':'C.UTF-8','LC_ALL':'C.UTF-8','TZ':'UTC','HOME':str(home),
             'NAZERA_SESSION_POLICY':'restricted','TMPDIR':str(home),
             'XDG_CONFIG_HOME':str(home),'XDG_DATA_HOME':str(home),'XDG_CACHE_HOME':str(home)}
        lines=[]
        with ExitStack() as stack:
            stack.enter_context(patch.dict(os.environ,env,clear=True))
            stack.enter_context(patch.object(tempfile,'tempdir',str(home)))
            import storage_paths,export_guard
            need(storage_paths._session_paths is None)
            for name in ('session_paths','user_data_root','workspace_data','migrate_workspace'):
                stack.enter_context(patch.object(storage_paths,name,side_effect=_denied))
            stack.enter_context(patch.object(export_guard,'known_secrets',side_effect=_denied))
            quiet=_Silent()
            with redirect_stdout(quiet),redirect_stderr(quiet):
                run(lines.append)
            need(quiet.count==0 and storage_paths._session_paths is None)
        temp.cleanup()
        need(not home.exists())
        print('NAZERA · DIRECTOR LOCAL V2 · DEMO OFFLINE SINTETICĂ · HOLD_CURRENT_START')
        for line in lines:print(line)
        print(FINAL)
        return 0
    except (Exception,KeyboardInterrupt):
        print(HOLD,file=sys.stderr)
        return 3
    finally:
        if temp is not None:temp.cleanup()
        os.umask(previous)


if __name__=='__main__':
    raise SystemExit(main())
