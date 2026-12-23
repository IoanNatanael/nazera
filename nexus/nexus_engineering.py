"""Project engineering dispatch; historical snapshot helpers are qualification-only."""
import base64, hashlib, json, os, re, subprocess, time, uuid
from pathlib import Path
from nexus_opencode import run, sandbox, LAB

MODEL='gemini-3.5-flash-lite'
COMMANDS=['pwd','ls','ls -la','git status','git status --short','git diff','git diff --stat',
          'git log -1','git branch','python3 --version','python3 -m unittest discover -v',
          'python3 -m unittest discover -s python/tests -v','cd python',
          'cd python && python3 -m unittest discover -s tests -v',
          'python3 -m unittest discover -s tests -v']
def sha(data):
    return hashlib.sha256(data).hexdigest()

def encode(data):
    return base64.b64encode(data).decode()

def checked(name):
    if (not isinstance(name,str) or not re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9_./-]{0,170}',name)
        or any(not part or part.startswith('.') or part.endswith('.') or os.path.isreserved(part)
               for part in name.split('/'))):
        raise ValueError('invalid relative path')
    return name

def snapshot(root,names):
    data={}
    for name in names:
        p=root/checked(name)
        if p.resolve()!=p.absolute() or not p.resolve().is_relative_to(root) or not p.is_file():
            raise ValueError('unapproved path')
        raw=p.read_bytes()
        if len(raw)>500000: raise ValueError('file size')
        data[name]=encode(raw)
    if sum(map(len,data.values()))>1500000: raise ValueError('snapshot size')
    return data

def authorize(store,mid,*,root,read,write,criteria,restrictions,remaining,reserve,calls=40,seconds=900,
              public_files_confirmed=False,free_confirmed=False,branch=None,commit=False,tests='python3 -m unittest discover -v'):
    """Only invoked locally. Never accept this object from a browser message."""
    m=store.get(mid)
    # The same local authorization can cover the first OpenCode fallback of
    # a normal Codex mission. It is not created by a Coordinator JSON or by
    # the text-transfer checkbox. Bind it to the exact original first attempt.
    codex_fallback=bool(m and m['agent'] in ('CODEX_1','CODEX_2')
                        and m.get('requested_agent')!='NEXUS'
                        and m['state'] in ('APPROVED','PENDING_APPROVAL')
                        and int(m['attempts'] or 0)==0)
    explicit_opencode=bool(m and m['agent']=='OPENCODE' and m['state']=='PENDING_APPROVAL'
                           and m['model'] in ('default',MODEL))
    if not (public_files_confirmed is True and free_confirmed is True and m and
            (explicit_opencode or codex_fallback) and m['scope']=='LOCAL_AND_GIT'
            and read and write and criteria and restrictions
            and tests in COMMANDS and 'unittest' in tests and 0<calls<=40 and 30<=seconds<=900
            and remaining>=reserve+calls and reserve>=0):
        raise ValueError('Mandat sau buget neautorizat')
    if len(set(read+write))>128 or not tests.startswith(('python3 -m unittest','cd python && python3 -m unittest')):
        raise ValueError('Unsupported validation')
    if branch and not re.fullmatch(r'codex/[a-z0-9-]{1,60}',branch): raise ValueError('branch')
    if commit and not branch: raise ValueError('branch required')
    root=Path(root).resolve(strict=True)
    for name in write:
        if (root/checked(name)).exists() and name not in read: raise ValueError('undeclared file')
    names=set(read+write)
    if len(set(n.lower() for n in names))!=len(names): raise ValueError('ambiguous paths')
    source=snapshot(root,read)
    data=dict(auto_gemini=codex_fallback or m['model']=='default',root=str(root),read=read,write=write,criteria=criteria,restrictions=restrictions,
              remaining=remaining,reserve=reserve,calls=calls,seconds=seconds,branch=branch,commit=commit,
              tests=tests,key='engineering-'+uuid.uuid4().hex,identity=m['prompt_hash'],
              digest=sha(json.dumps(source,sort_keys=True).encode()),attempt=2 if codex_fallback else 1)
    if codex_fallback:
        data['fallback_from_attempt']=mid+'-ATT-1'
    if branch:
        data['head']=git(root,'rev-parse','HEAD').decode().strip()
        data['source_branch']=git(root,'branch','--show-current').decode().strip()
    store.set_setting('engineering:'+mid,json.dumps(data))
    if m['state']=='PENDING_APPROVAL':
        store.approve(mid)
    return data

def execution_mode(m, required=False):
    """Only clearly text-only tasks may omit an engineering source contract."""
    from nexus_local_agent import mission_required_tools
    from nexus_opencode_host import MARKER
    prompt=str(m.get('prompt') or '')
    if (required or MARKER in prompt or m.get('depends_on') not in (None,'','[]',[])
            or mission_required_tools(prompt)
            or re.search(r'(?i)\b(?:git|github|workspace|fișier\w*|fisier\w*|files?|folder\w*|repo\w*|terminal|shell|commit|push|deploy|download|descarc\w*|instaleaz[ăa]|ruleaz[ăa]|execut[ăa]|execute|run|modific[ăa]|editeaz[ăa]|șterge|salveaz[ăa]|implement\w*|fix|remediaz\w*|patch|test(?:s|ează|eaza)?)\b',prompt)):
        return 'ENGINEERING'
    if m.get('scope') in ('REVIEW','DOCUMENTATION') or re.search(
            r'(?i)\b(?:explain|explic[ăa]|summari[sz]e|rezum[ăa]|translate|tradu|describe|descrie|text.only|doar text|f[aă]r[aă] instrumente)\b',prompt):
        return 'TEXT'
    return 'ENGINEERING'


def _run_windows_local_opencode(job, combined, store):
    """Operator-authorized native Windows OpenCode CLI (PowerShell / local files / Git)."""
    import shutil, threading
    from aml.provider_budget import PROBE_NAMES, ProbeBudget, default_budget_path, agent_call
    from nexus_opencode_project import Result
    from nexus_opencode_host import blocked, MAX_REPORT
    from nexus_redaction import redact_secrets

    exe = shutil.which("opencode.cmd") or shutil.which("opencode")
    if not exe:
        return blocked("OPENCODE_CLI_UNAVAILABLE", True)
    if not (os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_GENERATIVE_AI_API_KEY")):
        return blocked("MISSING_API_KEY")
    req_model = str(job.get("model") or "").strip()
    model = "gemini-3.8-flash" if req_model in ("", "default") else req_model
    if model not in PROBE_NAMES:
        return blocked("EXPLICIT_MODEL_MISMATCH")
    prompt = str(job.get("prompt") or "").strip()
    if not prompt:
        return blocked("EMPTY_PROMPT")
    if combined.is_set():
        return blocked("STOP_OR_PAUSE", status="CANCELLED")
    try:
        est_tokens = max(256, len(prompt) // 3)
        pb = ProbeBudget(default_budget_path())
        job_key = str(job.get("attempt_id") or job.get("mission_id") or "win-local")
        deny = agent_call(pb, job_key, model, est_tokens, remaining=500, reserve=0, cap=20)
        if deny != "ATTEMPT_RESERVED":
            return blocked(deny or "QUOTA_UNAVAILABLE", deny in ("DAILY_LIMIT", "RPM_LIMIT", "TPM_LIMIT", "QUOTA_COOLDOWN"))
    except Exception:
        return blocked("QUOTA_UNAVAILABLE")
    cmd = [exe, "run", "--auto", "--standalone", "--model", f"google/{model}", prompt]
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        proc = subprocess.Popen(
            cmd, cwd=str(Path.home()), stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=flags,
        )
    except OSError:
        return blocked("OPENCODE_CLI_UNAVAILABLE", True)
    out_chunks, err_chunks = [], []
    def _drain(pipe, buf):
        try:
            for chunk in iter(lambda: pipe.read(4096), b""):
                buf.append(chunk)
        except Exception:
            pass
    t_out = threading.Thread(target=_drain, args=(proc.stdout, out_chunks), daemon=True)
    t_err = threading.Thread(target=_drain, args=(proc.stderr, err_chunks), daemon=True)
    t_out.start()
    t_err.start()
    deadline = min(float(job.get("deadline") or (time.time() + 600)), time.time() + 600)
    while proc.poll() is None:
        if combined.is_set() or time.time() >= deadline:
            try:
                subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                               capture_output=True, timeout=5, creationflags=flags)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass
            reason = "STOP_OR_PAUSE" if combined.is_set() else "WINDOWS_LOCAL_OPENCODE_TIMEOUT"
            return blocked(reason, effect="UNKNOWN", status="CANCELLED" if combined.is_set() else "UNCERTAIN")
        time.sleep(0.2)
    t_out.join(2)
    t_err.join(2)
    out = redact_secrets(b"".join(out_chunks).decode("utf-8", "replace")).strip()
    err = redact_secrets(b"".join(err_chunks).decode("utf-8", "replace")).strip()
    if proc.returncode == 0 and out:
        return Result(
            "SUCCESS", "CONFIRMED", False, "WINDOWS_LOCAL_OPENCODE_OK",
            model=model, cli_version="opencode v2.5.1", calls=1,
            evidence={"text": out[:MAX_REPORT], "text_truncated": len(out) > MAX_REPORT,
                      "stderr_excerpt": err[:1500], "mode": "WINDOWS_LOCAL_CLI"},
            version="2.0", provider="gemini",
        )
    return Result(
        "FAILED", "UNKNOWN", False, "WINDOWS_LOCAL_OPENCODE_ERR",
        model=model, cli_version="opencode v2.5.1", calls=1,
        evidence={"returncode": proc.returncode, "stdout_excerpt": out[:2000],
                  "stderr_excerpt": err[:2000], "mode": "WINDOWS_LOCAL_CLI"},
        version="2.0", provider="gemini",
    )


def dispatch(ap,m,cancel,*,replaces_attempt=None,reallocation_reason=None,mode=None,executor='OPENCODE'):
    """Claim the existing ledger attempt, run M149, and return a typed outcome.

    A fallback caller may continue ONLY on a proven no-effect eligible block.
    No file snapshot or per-mission approval is consumed by this route.
    """
    from dataclasses import asdict, replace
    import threading
    from aml.operation_actions import coordinator_execution_paused, mission_retired, is_held
    from aml.stop_control import stop_fenced
    from nexus_governance import is_coordinator_source
    from nexus_opencode_host import mandate, HostBlocked, blocked, run_host, CombinedCancel
    from nexus_redaction import redact_obj, redact_secrets
    store,mid=ap.store,m['id']
    mode=mode or execution_mode(m)
    if executor not in ('OPENCODE','ANTIGRAVITY'):
        raise ValueError('Unsupported engineering executor')
    agy = None
    if executor=='ANTIGRAVITY':
        import nexus_antigravity_executor as agy
        reason=agy.preflight(ap,m,mode)
        if reason:
            return None,blocked(reason,True)
        run_host=agy.run_host
    def fenced():
        row=store.get(mid)
        return (not row or coordinator_execution_paused(store)
                or mission_retired(store,mid) or stop_fenced(store,row) or is_held(store,row))
    combined=CombinedCancel(cancel.is_set,fenced)
    if combined.is_set():
        return None,blocked('STOP_OR_PAUSE',status='CANCELLED')
    if not is_coordinator_source(m.get('source')):
        return None,blocked('MANDATE_AUTHORITY_MISMATCH')
    label='Antigravity · project engineering' if agy else 'OpenCode · project engineering'
    attempt=store.mark_dispatched(mid,label,actual_executor=executor,
                                  replaces_attempt=replaces_attempt,reallocation_reason=reallocation_reason)
    if not attempt:
        return None,blocked('ATTEMPT_NOT_CLAIMED')
    ap._step_claim=(mid,attempt)
    control=dict(attempt_id=attempt,pause_event=threading.Event(),cancel_event=threading.Event(),
                 interventions=[],started_at=time.time(),supports_pause=True,
                 supports_stop=True,supports_intervention=False,terminal_pause=True)
    if agy:
        control['executor']=executor
    with ap._lock:
        ap._local_mission_controls[mid]=control
    def attempt_lost():
        row=store.get(mid)
        return (not row or row.get('attempt_id')!=attempt
                or row.get('actual_executor')!=executor
                or row.get('state') not in ('DISPATCHED','RUNNING'))
    combined=CombinedCancel(cancel.is_set,fenced,attempt_lost,control['cancel_event'].is_set,control['pause_event'].is_set)
    result=blocked('ENGINEERING_UNKNOWN',effect='UNKNOWN',status='UNCERTAIN')
    job=dict(mission_id=mid,attempt_id=attempt)
    reg = getattr(ap, 'resource_registry', None)
    admitted_dom = ''
    try:
        # Dependencies that are not in the authorized source tree cannot be
        # silently copied into a Gemini workspace.
        from nexus_orchestrator import required_artifacts_preflight
        ready,_,required=required_artifacts_preflight(store.artifacts,m)
        if not ready or required or m.get('depends_on') not in (None,'','[]',[]):
            result=blocked('COORDINATOR_DEPENDENCIES_REQUIRED')
        elif redact_secrets(m['prompt'])!=m['prompt']:
            result=blocked('SENSITIVE_MANDATE')
        else:
            use_windows_local = False
            if mode=='ENGINEERING':
                try:
                    mandate(m)  # malformed source/delivery contracts are typed blocks
                except HostBlocked as exc:
                    if (not agy and os.name == 'nt'
                            and exc.code in ('COORDINATOR_SOURCE_CONTRACT_REQUIRED', 'SCOPE_NOT_LOCAL_ENGINEERING')
                            and store.get_setting('opencode_windows_local_enabled', '0') == '1'):
                        use_windows_local = True
                    else:
                        raise
            elif mode!='TEXT':
                raise HostBlocked('INVALID_EXECUTION_MODE')
            if combined.is_set():
                result=blocked('STOP_OR_PAUSE',status='CANCELLED')
            else:
                if reg is not None:
                    dom_key = 'agy:local:gemini' if agy else 'opencode:dispatch'
                    admitted, adm_reason = reg.reserve_local_admission(
                        dom_key, attempt, max_concurrent=1,
                        stop_active=cancel.is_set(), pause_active=coordinator_execution_paused(store),
                        free_only_ok=True,
                    )
                    if not admitted:
                        raise HostBlocked(adm_reason, True)
                    admitted_dom = dom_key
                job=dict(mission_id=mid,attempt_id=attempt,scope=m['scope'],prompt=m['prompt'],
                         model=m.get('model','default') if m['agent']=='OPENCODE' else 'default',
                         deadline=time.time()+3600,mode='WINDOWS_LOCAL' if use_windows_local else mode)
                if agy:
                    job['executor']=executor
                # Record the exact dispatch identity for recovery; this is
                # metadata in the existing store, not a second authority ledger.
                with store._lock, store.db:
                    store.db.executemany('INSERT OR REPLACE INTO settings(key,value) VALUES(?,?)',
                        [('engineering_job:'+attempt,json.dumps(job,ensure_ascii=False)),
                         ('engineering_job_digest:'+attempt,job_digest(job))])
                store.log(mid,'AGY_ADAPTER_ENTERED' if agy else 'OPENCODE_STARTED',attempt+' '+job['mode'])
                ap._set_status(f'{label}: {mid}' if agy else f'OpenCode · Gemini execută {mid}')
                ap.on_change()
                if use_windows_local:
                    result=_run_windows_local_opencode(job,combined,store)
                else:
                    result=run_host(job,combined)
    except HostBlocked as exc:
        result=blocked(exc.code,exc.fallback)
    except Exception:
        result=blocked('ENGINEERING_EXECUTION_UNKNOWN',effect='UNKNOWN',status='UNCERTAIN')
    finally:
        if reg is not None and admitted_dom:
            reg.release_local_admission(admitted_dom, attempt)
    if reg is not None and not agy:
        try:
            reg.sync_opencode_from_store(store)
        except Exception as exc:
            store.log(None, 'TELEMETRY_SYNC_ERROR', type(exc).__name__)
    if agy:
        try:
            result=agy.normalize_result(result,job)
        except Exception:
            from nexus_opencode_project import Result
            result=Result('UNCERTAIN','UNKNOWN',False,'AGY_RESULT_IDENTITY_UNKNOWN',
                          provider='antigravity',evidence=dict(mission_id=mid,attempt_id=attempt))
    if combined.is_set():
        # A confirmed result remains available as evidence, but must not be
        # reported as accepted/completed after withdrawal or STOP.
        result=replace(result,status='UNCERTAIN' if agy and result.effect!='NONE' else 'CANCELLED',fallback_safe=False,
                       reason_code='STOP_OR_PAUSE',evidence=dict(result.evidence,original_status=result.status,
                       original_reason=result.reason_code))
    try:
        data=redact_obj(asdict(result))
        with store._lock, store.db:
            store.db.executemany('INSERT OR REPLACE INTO settings(key,value) VALUES(?,?)',
                [('engineering_result:'+attempt,json.dumps(data,ensure_ascii=False)),
                 ('engineering_result_job_digest:'+attempt,store.get_setting('engineering_job_digest:'+attempt,'') or '')])
    except Exception:
        if agy:
            from nexus_opencode_project import Result
            result=Result('UNCERTAIN','UNKNOWN',False,'AGY_RESULT_PERSISTENCE_UNKNOWN',
                          provider='antigravity',evidence=dict(result.evidence))
        else:
            result=blocked('ENGINEERING_RESULT_PERSISTENCE_UNKNOWN',effect='UNKNOWN',status='UNCERTAIN')
    finally:
        ap._finish_local_mission_control(mid,control)
    if agy:
        # A local STOP can arrive after result persistence but before the
        # active control is removed. No safe-fallback decision may escape it.
        from aml.stop_control import local_antigravity_stop_fenced
        if local_antigravity_stop_fenced(store,store.get(mid)):
            result=_agy_stopped_result(result)
    return attempt,result



def _agy_stopped_result(result):
    """Retain the sealed observation, not an accepted stopped execution."""
    from dataclasses import replace
    state='CANCELLED' if result.effect=='NONE' else 'UNCERTAIN'
    if result.reason_code == 'STOP_OR_PAUSE' and result.status == state and not result.fallback_safe:
        return result
    return replace(result, status=state, fallback_safe=False,
                   reason_code='STOP_OR_PAUSE', evidence=dict(result.evidence,
                   original_status=result.status, original_reason=result.reason_code,
                   local_stop_fenced=True))


def record_dispatch_result(ap,mid,attempt,result,*,recovery=False,executor='OPENCODE'):
    """Normal mission result/report pipeline; fence stale attempt writes."""
    from dataclasses import asdict
    from nexus_redaction import redact_obj
    from aml.operation_actions import mission_retired
    from aml.stop_control import stop_fenced, local_antigravity_stop_fenced
    if executor=='ANTIGRAVITY' and result.status=='SUCCESS':
        # Re-read the exact receipt before promotion, including recovery
        # callers; a typed result/marker alone is not authoritative.
        from nexus_antigravity_executor import normalize_result
        try:
            job=json.loads(ap.store.get_setting('engineering_job:'+attempt) or '{}')
            if (job.get('mission_id')!=mid or job.get('attempt_id')!=attempt
                    or ap.store.get_setting('engineering_job_digest:'+attempt)!=job_digest(job)):
                return False
            result=normalize_result(result,job)
        except (ValueError,TypeError,KeyError):
            return False
    state={'SUCCESS':'RESULT_READY','FAILED':'FAILED','BLOCKED':'BLOCKED',
           'UNCERTAIN':'UNCERTAIN','CANCELLED':'CANCELLED'}.get(result.status,'UNCERTAIN')
    if result.effect=='UNKNOWN' and state not in ('CANCELLED','UNCERTAIN'):
        state='UNCERTAIN'
    if result.status=='SUCCESS' and result.effect!='CONFIRMED':
        state='UNCERTAIN'
    data=redact_obj(asdict(result))
    label=('Antigravity — host-observed LOCAL evidence, not independent task acceptance' if executor=='ANTIGRAVITY' else
           'Gemini text-only (no engineering)' if result.evidence.get('delivery')=='TEXT_ONLY' else 'OpenCode/Gemini — engineering evidence')
    detail=label+' (not Coordinator acceptance)\n'+json.dumps(
        data,ensure_ascii=False,indent=2)
    if result.reason_code.startswith('COORDINATOR_'):
        detail+='\nCoordinator: supply one NEXUS_ENGINEERING: JSON line with source_ref, optional source_commit/source_path/source_blob, work_branch (required for GIT), delivery LOCAL/GIT, tests argv lists, refresh_source; or resolve required dependencies. No operator approval requested.'
    store=ap.store
    with store._lock:
        row=store.get(mid)
        if not row or row['attempt_id']!=attempt or row['actual_executor']!=executor:
            if not recovery:
                store.log(mid,executor+'_RESULT_RETAINED',attempt+': '+result.reason_code)
            return False
        if executor=='ANTIGRAVITY':
            # Only the existing dispatch/recovery store can bind this evidence.
            if (result.provider!='antigravity' or result.evidence.get('mission_id')!=mid
                    or result.evidence.get('attempt_id')!=attempt):
                return False
            if state=='RESULT_READY' and (result.evidence.get('recovery')!='VERIFIED'
                    or result.evidence.get('validation')!='HOST_FILE_HASHES_AND_TESTS'):
                state='UNCERTAIN'
        # Last promotion fence under the same store lock as the durable
        # individual STOP/PAUSE event. Do not lose the original seal.
        if executor=='ANTIGRAVITY' and local_antigravity_stop_fenced(store,row):
            result=_agy_stopped_result(result)
            state=result.status
            data=redact_obj(asdict(result))
            detail=label+' (not Coordinator acceptance)\n'+json.dumps(data,ensure_ascii=False,indent=2)
        retired=mission_retired(store,mid) or stop_fenced(store,row)
        if recovery:
            if row['state']!='UNCERTAIN':
                return False
            if retired:
                state='UNCERTAIN'
                detail+='\nMandat închis/oprit; dovezi tardive numai pentru informare, fără reactivare.'
        elif retired or row['state'] not in ('DISPATCHED','RUNNING'):
            store.log(mid,executor+'_RESULT_RETAINED',attempt+': '+result.reason_code)
            return False
        error=None if state=='RESULT_READY' else result.reason_code
        if row.get('response')==detail and row.get('error')==error and row['state']==state:
            return False
        if executor=='ANTIGRAVITY':
            store.record_result(mid,detail,state=state,error=error,session_id=data['evidence'].get('session_id',''))
        else:
            store.record_result(mid,detail,state=state,error=error)
    ap.on_change()
    return True


def job_digest(job):
    return sha(json.dumps(job,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode('utf-8'))


def reconcile_saved_attempt(ap,mission,cancel):
    """Recover exact persisted evidence. Optional host lookup is read-only."""
    from dataclasses import asdict
    from nexus_opencode_project import Result
    from nexus_redaction import redact_obj
    from nexus_governance import is_coordinator_source
    store=ap.store
    attempt=mission.get('attempt_id')
    executor=mission.get('actual_executor')
    if not attempt or executor not in ('OPENCODE','ANTIGRAVITY') or not is_coordinator_source(mission.get('source')):
        return None

    def valid_result(raw):
        try:
            result=Result(**raw)
        except (TypeError,ValueError):
            return None
        if (result.status not in ('SUCCESS','FAILED','BLOCKED','UNCERTAIN','CANCELLED')
                or result.effect not in ('NONE','CONFIRMED','UNKNOWN')
                or type(result.fallback_safe) is not bool or not isinstance(result.evidence,dict)
                or not isinstance(result.reason_code,str) or not re.fullmatch(r'[A-Z0-9_]{1,120}',result.reason_code)
                or (result.status=='SUCCESS' and result.effect!='CONFIRMED')):
            return None
        return result

    try:
        job=json.loads(store.get_setting('engineering_job:'+attempt) or '{}')
        if (not isinstance(job,dict) or job.get('mission_id')!=mission['id'] or job.get('attempt_id')!=attempt
                or job.get('prompt')!=mission.get('prompt') or job.get('scope')!=mission.get('scope')
                or job.get('mode') not in ('ENGINEERING','TEXT')):
            return None
        # Match the original mandate identity as well as the dispatch job.
        expected_prompt_hash=sha(f"{mission['agent']}|{mission['scope']}|{mission['prompt'].strip()}".encode('utf-8'))
        if mission.get('prompt_hash')!=expected_prompt_hash:
            return None
        digest=job_digest(job)
        bound=store.get_setting('engineering_job_digest:'+attempt)
        result_bound=store.get_setting('engineering_result_job_digest:'+attempt)
        if (bound and bound!=digest) or (result_bound and result_bound!=digest):
            return None
        saved=valid_result(json.loads(store.get_setting('engineering_result:'+attempt) or '{}'))
    except (ValueError,TypeError,KeyError):
        return None
    if executor=='ANTIGRAVITY':
        # Exact journal lookup is read-only, including the crash window before
        # controller result persistence. Never reallocate or replay.
        if job.get('executor')!=executor or bound!=digest or result_bound not in (None,'',digest):
            return None
        from nexus_antigravity_executor import normalize_result, recover_host
        if saved and (saved.provider!='antigravity' or saved.evidence.get('attempt_id')!=attempt
                or saved.evidence.get('mission_id')!=mission['id'] or result_bound!=digest):
            return None
        from aml.stop_control import local_antigravity_stop_fenced
        # Reuse the existing typed normalization for saved controller data.
        # If available, an exact host seal supplies the original observation.
        fallback=normalize_result(saved,job) if saved else None
        observed=None
        if not cancel.is_set():
            candidate=recover_host(job,cancel)
            if candidate.evidence.get('recovery') in ('VERIFIED','PARTIAL'):
                observed=candidate
        with store._lock:
            current=store.get(mission['id'])
            if (not current or current['attempt_id']!=attempt
                    or current['actual_executor']!='ANTIGRAVITY'):
                return None
            if (local_antigravity_stop_fenced(store,current)
                    or (saved and saved.reason_code=='STOP_OR_PAUSE')):
                retained=observed or fallback
                return _agy_stopped_result(retained) if retained else None
            return observed or fallback
    if job.get('executor') not in (None,'OPENCODE'):
        return None
    if saved and saved.status!='UNCERTAIN' and saved.effect!='UNKNOWN':
        return saved
    # M153 exports recover_host, which reads the sealed journal even after
    # authority expiry. Never substitute run_host or renew the old job.
    if cancel.is_set():
        return saved
    try:
        from nexus_opencode_host import recover_host
        observed=recover_host(job,cancel)
        result=valid_result(asdict(observed)) if isinstance(observed,Result) else None
    except Exception:
        return saved
    if result is None or result.fallback_safe or cancel.is_set():
        return saved
    recovery=result.evidence.get('recovery')
    if result.effect!='UNKNOWN' and recovery!='VERIFIED':
        return saved
    if result.effect=='UNKNOWN' and result.status!='UNCERTAIN':
        return saved
    # A missing/untrusted journal is a diagnostic, not better evidence than
    # an already conserved partial execution. Do not erase such evidence.
    if saved and recovery not in ('VERIFIED','PARTIAL'):
        return saved
    # Recheck the exact attempt and job after the read-only I/O.
    with store._lock, store.db:
        current=store.get(mission['id'])
        try:
            current_digest=job_digest(json.loads(store.get_setting('engineering_job:'+attempt) or '{}'))
        except (ValueError,TypeError):
            return None
        if (not current or current['attempt_id']!=attempt or current['actual_executor']!='OPENCODE'
                or current.get('prompt_hash')!=expected_prompt_hash
                or current.get('prompt')!=job['prompt'] or current.get('scope')!=job['scope']
                or current_digest!=digest
                or store.get_setting('engineering_job_digest:'+attempt) not in (None,'',digest)
                or store.get_setting('engineering_result_job_digest:'+attempt) not in (None,'',digest)):
            return None
        data=redact_obj(asdict(result))
        # Never overwrite a concurrently persisted final local result with a
        # partial journal observation.
        try:
            latest=valid_result(json.loads(store.get_setting('engineering_result:'+attempt) or '{}'))
        except (ValueError,TypeError):
            latest=None
        latest_digest=store.get_setting('engineering_result_job_digest:'+attempt)
        if latest and (not latest_digest or latest_digest==digest) and latest.status!='UNCERTAIN' and latest.effect!='UNKNOWN':
            return latest
        store.db.executemany('INSERT OR REPLACE INTO settings(key,value) VALUES(?,?)',
            [('engineering_result:'+attempt,json.dumps(data,ensure_ascii=False)),
             ('engineering_result_job_digest:'+attempt,digest)])
    return result


def dispatch_snapshot_fixture(ap,m,cancel,*,replaces_attempt=None,reallocation_reason=None):
    """Historical snapshot qualification only; never called by the autonomous route.

    Return False before dispatch if the fallback has no current exact snapshot
    authorization. Once a new attempt is claimed, preserve its real outcome.
    """
    store=ap.store
    mid=m['id']
    if replaces_attempt:
        try:
            candidate=json.loads(store.get_setting('engineering:'+mid) or '{}')
            current=store.get(mid)
            if (not current or current['state']!='DISPATCHED'
                    or current['attempt_id']!=replaces_attempt
                    or current['actual_executor'] not in ('CODEX_1','CODEX_2')
                    or candidate.get('fallback_from_attempt')!=replaces_attempt
                    or candidate.get('identity')!=m['prompt_hash']
                    or candidate.get('attempt')!=int(current['attempts'] or 0)+1):
                return False
            from nexus_orchestrator import required_artifacts_preflight
            ready,_,required=required_artifacts_preflight(store.artifacts,m)
            if (not ready or required or m.get('depends_on') not in (None,'','[]',[])
                    or sha(json.dumps(snapshot(Path(candidate['root']),candidate['read']),sort_keys=True).encode())!=candidate['digest']):
                return False
        except (OSError,ValueError,TypeError,KeyError,AttributeError):
            return False
    if cancel.is_set():
        return False
    attempt=store.mark_dispatched(mid,'OpenCode izolat',actual_executor='OPENCODE',
                                  replaces_attempt=replaces_attempt,reallocation_reason=reallocation_reason)
    if not attempt: return False
    ap._step_claim=(mid,attempt)
    state='BLOCKED'
    detail='Solicit autorizarea locală a fișierelor și bugetului OpenCode.'
    try:
        spec=json.loads(store.get_setting('engineering:'+mid) or '{}')
        if not spec or spec['identity']!=m['prompt_hash'] or spec['attempt']!=store.get(mid)['attempts']:
            raise PermissionError
        from nexus_orchestrator import required_artifacts_preflight
        ready,reason,required=required_artifacts_preflight(store.artifacts,m)
        if not ready or required or m.get('depends_on') not in (None,'','[]'):
            raise ValueError('Verify dependencies separately')
        source=snapshot(Path(spec['root']),spec['read'])
        if sha(json.dumps(source,sort_keys=True).encode())!=spec['digest']:
            raise ValueError('Source changed')
        folder=LAB/(spec['key']+'-'+str(spec['attempt']))
        if spec.get('resume'):
            prior=LAB/spec['resume']
            rows,progress=evidence(prior,spec)
            if sha((prior/'checkpoint.json').read_bytes())!=spec['verified']:
                raise ValueError('Checkpoint changed')
            source.update(progress)
        task=('\n'.join([m['prompt'],'Acceptance: '+spec['criteria'],'Restrictions: '+spec['restrictions'],
              'Work in /work, a synthetic Git snapshot. Read/search it, find the issue independently. '
              'Use OpenCode file tools. Only edit: '+', '.join(spec['write']),
              'Allowed shell commands: '+json.dumps(COMMANDS),
              'Test command: '+spec['tests'],
              'Inspect git diff. Do not commit yourself. NEXUS prepares the branch and commit separately. '
              'Do not install anything, access external data or delegate. Finish with concise results, '
              'test evidence, limitations and proposed commit message. If blocked start final answer with BLOCKED, '
              'CLARIFY or UNCERTAIN. Stay under '+str(spec['calls'])+' calls including overhead.']))
        if spec.get('resume'):
            task+='\nResume verified files. Do not repeat completed operations. Reconciliation: '+spec['reconciled']
        job=dict(spec,task=task,folder=folder,source=source,commands=COMMANDS,seconds=spec.get('time_left',spec['seconds']))
        state='UNCERTAIN'
        detail='Execuție întreruptă. Verifică jurnalul înainte de reluare.'
        store.log(mid,'OPENCODE_STARTED',folder.name)
        ok=run('gemini-auto' if spec.get('auto_gemini') else MODEL,spec['remaining'],spec['reserve'],job=job,cancel=cancel)
        if (folder/'checkpoint.json').exists():
            _,files=evidence(folder,job)
            (folder/'workspace.diff').write_text(diff_against(job,files),encoding='utf8')
        state,detail=finish(folder,job,ok,cancel)
    except PermissionError:
        pass
    except Exception as exc:
        detail+=' '+type(exc).__name__
    with store._lock:
        current=store.get(mid)
        if current and current['attempt_id']==attempt and current['state'] in ('DISPATCHED','RUNNING'):
            store.record_result(mid,detail,state=state,error=None if state=='RESULT_READY' else detail)
    ap.on_change()
    return True

def finish(folder,job,ok,cancel):
    rows=[json.loads(line) for line in (folder/'audit.jsonl').read_text().splitlines()]
    calls=sum('call' in row for row in rows)
    msg=f"OpenCode · {folder.name} · {calls} apeluri."
    if cancel.is_set() or not ok or any('stop' in row for row in rows):
        return 'UNCERTAIN',msg+' Execuție incompletă, verifică ultimele operații.'
    texts=[]
    for row in rows:
        try: event=json.loads(row['event'])
        except (KeyError,ValueError): continue
        if event.get('type')=='text': texts.append(event['part'].get('text',''))
    answer='\n'.join(texts)[-4000:]
    if not answer or texts[-1].lstrip().startswith(('BLOCKED','UNCERTAIN','CLARIFY')):
        return 'UNCERTAIN',msg+' '+answer
    rows,files=evidence(folder,job)
    if not diff_against(job,files):
        return 'UNCERTAIN',msg+' Nicio modificare verificabilă. '+answer
    return 'RESULT_READY',msg+' Rezultat candidat, verificare independentă necesară.\n'+answer



def evidence(folder,spec):
    rows=[json.loads(line) for line in (folder/'audit.jsonl').read_text().splitlines()]
    if not all(isinstance(row, dict) for row in rows):
        raise ValueError('Invalid audit record')
    marks=[r['checkpoint'] for r in rows if 'checkpoint' in r]
    raw=(folder/'checkpoint.json').read_bytes()
    if not marks or sha(raw)!=marks[-1] or any('violations' in r for r in rows):
        raise ValueError('Checkpoint invalid')
    def unique_object(pairs):
        result={}
        for key,value in pairs:
            if key in result:
                raise ValueError('Duplicate checkpoint key')
            result[key]=value
        return result
    files=json.loads(raw, object_pairs_hook=unique_object)
    if not isinstance(files, dict):
        raise ValueError('Invalid checkpoint object')
    if not set(files)<=set(spec['write']): raise ValueError('Unauthorized file')
    for value in files.values():
        if not isinstance(value, str):
            raise ValueError('Invalid checkpoint content')
        base64.b64decode(value, validate=True)
    return rows,files

def diff_against(spec,files):
    import difflib
    source=snapshot(Path(spec['root']),spec['read'])
    if sha(json.dumps(source,sort_keys=True).encode())!=spec['digest']:
        raise ValueError('Baseline changed')
    changes=[]
    for name,value in files.items():
        before=base64.b64decode(source.get(name,'')).decode().splitlines(True)
        after=base64.b64decode(value,validate=True).decode().splitlines(True)
        changes.extend(difflib.unified_diff(before,after,'a/'+name,'b/'+name))
    return ''.join(changes)

def git(root,*args):
    env={k:v for k,v in os.environ.items() if k.upper() in ('SYSTEMROOT','WINDIR','PATH','TEMP','TMP')}
    env.update(GIT_CONFIG_NOSYSTEM='1',GIT_CONFIG_GLOBAL=os.devnull,GIT_TERMINAL_PROMPT='0')
    return subprocess.run(['git','-c','core.hooksPath='+os.devnull,'-c','core.autocrlf=false',
        '-c','user.name=NEXUS Qualification','-c','user.email=nx@example.invalid','-C',str(root),*args],
        env=env,check=True,capture_output=True,timeout=60).stdout

def prepare_branch(spec,folder,destination):
    """No mutation of the operator's repository. Copy only allowlisted paths from HEAD."""
    rows,files=evidence(folder,spec)
    if any('stop' in r for r in rows) or not any(r.get('exit')==0 for r in rows):
        raise ValueError('Not a completed attempt')
    if not spec['branch'] or destination.exists() or destination.resolve().is_relative_to(Path(spec['root'])): raise ValueError('Branch not authorized or already prepared')
    root=Path(spec['root'])
    diff=diff_against(spec,files)
    if not diff: raise ValueError('Empty diff')
    head=git(root,'rev-parse','HEAD').decode().strip()
    if head!=spec['head']: raise ValueError('Source HEAD changed')
    for n in spec['read']:
        if git(root,'show',head+':'+n)!=(root/n).read_bytes(): raise ValueError('Uncommitted input')
    destination.mkdir()
    git(destination,'clone','--no-local','--depth=1',root.as_uri(),'.')
    if git(destination,'rev-parse','HEAD').decode().strip()!=head: raise ValueError('Clone mismatch')
    git(destination,'remote','remove','origin')
    git(destination,'switch','-c',spec['branch'])
    if git(destination,'status','--porcelain'): raise ValueError('Dirty clone')
    for name,value in files.items():
        dest=destination/checked(name)
        if dest.resolve()!=dest.absolute() or not dest.resolve().is_relative_to(destination.resolve()):
            raise ValueError('invalid export')
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_bytes(base64.b64decode(value,validate=True))
    git(destination,'add','--',*files)
    git(destination,'diff','--cached','--check')
    patch=git(destination,'diff','--cached','--binary')
    (folder/'candidate.patch').write_bytes(patch)
    return sha(patch)

def commit_reviewed(spec,folder,destination,digest,message):
    if not message.strip() or message.startswith('-'): raise ValueError('commit message')
    if not spec['commit'] or not spec['branch'] or not spec['branch'].startswith('codex/'):
        raise PermissionError
    if not (destination/'.git').is_dir() or destination.resolve()==Path(spec['root']):
        raise ValueError('Separate clone required')
    if git(destination,'branch','--show-current').decode().strip()!=spec['branch']:
        raise ValueError('branch changed')
    if git(destination,'rev-parse','HEAD').decode().strip()!=spec['head'] or git(destination,'remote'):
        raise ValueError('Unexpected commit or remote')
    paths=git(destination,'diff','--cached','--name-only','-z').decode().strip('\0').split('\0')
    if not set(paths)<=set(spec['write']) or git(destination,'diff') or git(destination,'ls-files','--others','--exclude-standard'):
        raise ValueError('unapproved changes')
    if sha(git(destination,'diff','--cached','--binary'))!=digest or sha((folder/'candidate.patch').read_bytes())!=digest:
        raise ValueError('Diff changed')
    git(destination,'commit','-m',message)
    if git(destination,'status','--porcelain') or git(destination,'rev-parse','HEAD^').decode().strip()!=spec['head']:
        raise ValueError('verify commit manually')
    (folder/'delivery.patch').write_bytes(git(destination,'format-patch','-1','--stdout'))
    return git(destination,'rev-parse','HEAD').decode().strip()


def resume_reviewed(store,mid,*,checkpoint_sha256,completed_and_next):
    """Explicit local reconciliation. A remote reply cannot unlock an ambiguous attempt."""
    row=store.get(mid)
    if row['agent']!='OPENCODE' or row['state'] not in ('UNCERTAIN','FAILED','BLOCKED','CANCELLED') or not completed_and_next.strip():
        raise ValueError('Reconcile this attempt first')
    spec=json.loads(store.get_setting('engineering:'+mid))
    if spec['attempt']!=row['attempts'] or spec['identity']!=row['prompt_hash']: raise ValueError('Stale')
    prior=LAB/(spec['key']+'-'+str(spec['attempt']))
    rows,files=evidence(prior,spec)
    if not files or sha((prior/'checkpoint.json').read_bytes())!=checkpoint_sha256:
        raise ValueError('Verify the exact checkpoint')
    if 'total_calls' not in rows[-1]: raise ValueError('No confirmed stop')
    left=spec.get('time_left',spec['seconds'])-int(rows[-1]['t'])-1
    if left<30: raise ValueError('Time budget exhausted')
    diff_against(spec,files)
    spec.update(resume=prior.name,verified=checkpoint_sha256,reconciled=completed_and_next,
                time_left=left,attempt=spec['attempt']+1)
    store.set_setting('engineering:'+mid,json.dumps(spec))
    store.log(mid,'OPENCODE_RECONCILED',checkpoint_sha256)
    store.approve(mid)


def main():
    """Local operator entrypoint. No HTTP endpoint can import permissions."""
    import argparse
    from nexus_paths import resolve_user_data_root
    from nexus_orchestrator import OrchestratorStore
    parser=argparse.ArgumentParser(description='NEXUS · OpenCode · historical snapshot evidence only')
    parser.add_argument('--registry',type=Path)
    parser.add_argument('mission')
    actions=parser.add_mutually_exclusive_group(required=True)
    actions.add_argument('--approve-public',type=Path,metavar='JSON')
    actions.add_argument('--resume-reviewed',metavar='SHA256')
    actions.add_argument('--prepare-branch',type=Path)
    actions.add_argument('--commit-reviewed',metavar='PATCH_SHA256')
    parser.add_argument('--destination',type=Path)
    parser.add_argument('--message')
    args=parser.parse_args()
    if args.approve_public or args.resume_reviewed:
        parser.error('Snapshot approval/replay retired. Use a validated project mandate; reconcile old evidence without replay.')
    root=args.registry or resolve_user_data_root()/'orchestrator-data'
    if not (root/'nexus_v09.sqlite3').is_file(): parser.error('Registru inexistent')
    store=OrchestratorStore(root)
    try:
        mid=args.mission
        spec=json.loads(store.get_setting('engineering:'+mid))
        folder=LAB/(spec['key']+'-'+str(spec['attempt']))
        if store.get(mid)['state'] not in ('RESULT_READY','REPORTED'):
            raise ValueError('Rezultat neverificat')
        if args.prepare_branch:
            print(prepare_branch(spec,folder,args.prepare_branch))
        elif args.destination and args.message:
            print(commit_reviewed(spec,folder,args.destination,args.commit_reviewed,args.message))
        else: parser.error('Specify --destination and --message')
    finally:
        store.close()

if __name__=='__main__':
    main()
