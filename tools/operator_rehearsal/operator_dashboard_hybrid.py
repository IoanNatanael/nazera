"""Selected V3 preparation metadata for offline dashboard; no runner or START.

Uses the existing audited synthetic fixture and emits only strict aggregates.
The parent dashboard may independently run the unchanged complete trial only
on its separate explicit flag. No raw request, source identity or text here.
"""
from contextlib import ExitStack,redirect_stdout,redirect_stderr
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
PINS={
 'project_director_hybrid_prepared_preview_fixture.py':'392d5709e539f4f2adc53b77e41bb8ad4138a5077aab89696d07f6ae189e37dc',
 'tests/test_project_director_hybrid_prepared_preview_fixture.py':'f42029c44c6f7734c9fcd420b3864668c68fb78a700c08b83de15ee89adc36be',
 'tools/operator_rehearsal/complete_memory_trial.py':'151e00dc5b1699b43567ec33bcdee4a14dfc503361602de8f562326349d07103',
}
COUNTS=('selected_accepted','selected_pending_unconfirmed','semantic_only','no_shared_word_analogies','selected_stars',
    'independent_proof_count','proof_metadata_count','input_bytes','overhead_tokens','input_limit','output_limit',
    'context_window','factual_reserve_bytes','proof_reserve_bytes')
FIELDS=(*COUNTS,'proof_state','proof_reason','actual_token_count','v3_reservation','runtime_admission')


def need(x):
    if not x:raise ValueError('HOLD_DASHBOARD_HYBRID')


def pins():
    for rel,digest in PINS.items():
        p=ROOT/rel;before=p.lstat()
        need(p.resolve()==p and p.is_file() and not p.is_symlink() and before.st_nlink==1 and 0<before.st_size<=131072)
        raw=p.read_bytes();after=p.lstat()
        need((before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns)==(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns)
             and sha256(raw).hexdigest()==digest)
    from complete_memory_trial import verify_pins
    verify_pins()


def validate(data):
    need(type(data) is dict and set(data)==set(FIELDS) and all(type(data[k]) is int for k in COUNTS))
    d=data
    need(0<=d['selected_accepted']<=5 and 0<=d['selected_pending_unconfirmed']<=3
         and 0<=d['no_shared_word_analogies']<=d['semantic_only']<=d['selected_accepted']
         and 0<=d['selected_stars']<=d['selected_accepted']
         and 1<=d['input_bytes']<=4800 and 0<=d['overhead_tokens']<=256 and 1<=d['input_limit']<=4800
         and d['input_bytes']+d['overhead_tokens']<=d['input_limit'] and d['output_limit']==3000 and d['context_window']==8192
         and 1<=d['factual_reserve_bytes']<=3072 and 1<=d['proof_reserve_bytes']<=1536
         and d['actual_token_count']=='UNKNOWN' and d['v3_reservation']=='NOT_RESERVED'
         and d['runtime_admission']=='NOT_AUTHORIZED_NEW_PROTECTED_POLICY_REQUIRED')
    need((d['proof_state']=='REUSE_FACT' and d['proof_reason']=='EXACT_VERIFIED_PROOFS'
          and 2<=d['independent_proof_count']<=256 and d['proof_metadata_count']==2)
         or (d['proof_state']=='REVERIFY_SPECIFIC' and d['proof_reason'] in ('MISSING_OR_INVALID_EVIDENCE',
             'INSUFFICIENT_INDEPENDENT_EVIDENCE','EXPIRED_OR_FUTURE_PROOF','CONFLICT_OR_INVALIDATION','UNVERIFIED_PROOF')
             and d['independent_proof_count']==d['proof_metadata_count']==0))
    return d


def build():
    pins()
    from test_project_director_hybrid_prepared_preview_fixture import Tests
    import project_director_hybrid_prepared_preview_fixture as preview
    harness=Tests('test_exact_metadata_actual_hybrid_analogy_star_proof_and_ready_readback')
    try:
        with harness.fixture() as (owner,args,*_):
            v,a=harness.make_view(owner,args);result=preview.preview(v,a)
            need(set(result)=={'status','operational_authority','preview'} and result['status']=='PREPARED_NOT_SENT'
                 and result['operational_authority'] is False and preview.preview(v,a)==preview.hold())
            p=result['preview'];need(p['version']==preview.VERSION and p['role']=='director' and p['route']=='local'
                 and p['model']=='fixture-inert' and p['transport_started'] is False and p['cloud_export'] is False and p['billing_inference'] is False)
            return validate({k:p[k] for k in FIELDS})
    finally:need(harness.doCleanups());pins()


def main():
    if (len(sys.argv)!=1 or os.name!='posix' or os.geteuid()==0 or not sys.flags.isolated or not sys.flags.no_site
        or not sys.dont_write_bytecode or 'RSA_DATA' in os.environ or os.environ.get('NAZERA_SESSION_POLICY','restricted').strip().lower()!='restricted'):
        print('HOLD_DASHBOARD_HYBRID',file=sys.stderr);return 3
    sys.path[:0]=[str(HERE),str(ROOT),str(ROOT/'tests')]
    from local_director_v2_walkthrough import _deny_effects,_denied,_Silent
    sys.addaudithook(_deny_effects)
    previous=os.umask(0o077);temp=None
    try:
        temp=tempfile.TemporaryDirectory(prefix='nz734-hybrid-',dir='/tmp');home=Path(temp.name)
        env={'LANG':'C.UTF-8','LC_ALL':'C.UTF-8','TZ':'UTC','HOME':str(home),'NAZERA_SESSION_POLICY':'restricted',
            'TMPDIR':str(home),'XDG_CONFIG_HOME':str(home),'XDG_DATA_HOME':str(home),'XDG_CACHE_HOME':str(home)}
        with ExitStack() as stack:
            stack.enter_context(patch.dict(os.environ,env,clear=True));stack.enter_context(patch.object(tempfile,'tempdir',str(home)))
            import storage_paths,export_guard
            need(storage_paths._session_paths is None)
            for name in ('session_paths','user_data_root','workspace_data','migrate_workspace'):
                stack.enter_context(patch.object(storage_paths,name,side_effect=_denied))
            stack.enter_context(patch.object(export_guard,'known_secrets',side_effect=_denied))
            quiet=_Silent()
            with redirect_stdout(quiet),redirect_stderr(quiet):data=build()
            need(quiet.count==0 and storage_paths._session_paths is None)
        temp.cleanup();need(not home.exists())
        print(json.dumps(data,sort_keys=True,separators=(',',':'),ensure_ascii=True));return 0
    except Exception:
        print('HOLD_DASHBOARD_HYBRID',file=sys.stderr);return 3
    finally:
        if temp is not None:temp.cleanup()
        os.umask(previous)


if __name__=='__main__':raise SystemExit(main())
