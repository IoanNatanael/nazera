"""Fixed offline acceptance of the new memory policy; no product START."""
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

ROOT=Path(__file__).absolute().parents[2]
MAX_OUTPUT=65536
HOLD='HOLD_COMPLETE_MEMORY_TRIAL | fără START sau reluare automată'
FINAL='PASS_COMPLETE_MEMORY_TRIAL | 4/4 | OPERATIONAL_AUTHORITY_FALSE | HOLD_CURRENT_START'
PINS={
    'tools/operator_rehearsal/complete_operator_trial.py':'2fdc3533f20ee474bf177f7618d1b7b523dec5f649f9b74452ad8a07564d07e8',
    'project_local_memory_context_packet.py':'ecd9c3b0dcd4d327a465f052f0e69eb2442c94882cf83a801bb45ee0a4a14671',
    'project_local_proof_context_packet.py':'3b60d3525f918dab75ed152e8393b783e3d849a383972f6923955e7677878010',
    'project_selected_local_context_request_v2.py':'0c5dbaf7c354895d2871a7ca0e3561c496924e79a2b773e371185fdf1b0ff0fa',
    'project_selected_local_context_response_v2.py':'83e347bb26eb4f425604a10dafdb5b6e54fbe0cd5ca35d1bad32da0cd869e092',
    'project_selected_local_v2_ledger_fixture.py':'1f53b40b39c33e3ea6383626bf7e20ac16343400056f8efa77b1e4e322599be4',
    'factual_source_correction_fixture.py':'5cc044f030234d9db066d5b3809ff9779cc86f8d3abdb053f0a7dd979782ebe3',
    'project_factual_cross_correction_ui_fixture.py':'ab203369345576f0065dbd0298a98756f0d9d3642d61d383e08d02caf425d772',
    'factual_model_proposal_fixture.py':'0be56bbb9721748748cfd2044bdb709b794fd6dba4c849226c4fcd1d8904a4bd',
    'tests/test_project_selected_local_hybrid_response_ledger.py':'c5a69e13a19d088adacd92718e3a44caa5e69906ac438fa5f676b3b55e37b959',
    'tests/test_project_selected_local_hybrid_request.py':'02e3ffcfce2f0535f837537a6e60838e34fd55d63cc024cbd762862db3ffe0d1',
    'tests/test_project_local_memory_hybrid_ranking.py':'ffd7617f752902cb0e1cb46ac5a887922cdbd2f8087924fe017ec6843b4b5ee3',
    'tests/test_factual_source_correction_fixture.py':'d05845e1fec3cbd26337075590ba59b0de28dd898005d48ffcf711220376fd33',
    'tests/test_project_factual_cross_correction_ui_fixture.py':'69be6ba20be659d08f401e39042f6327266522f2682a24e516c601bd6193e390',
    'tests/test_factual_model_proposal_fixture.py':'df54b2dad4d4090708eb7a2e64030472cb4d3ce45193b3b43de2f2446f8fb49a',
    'tests/test_project_selected_local_context_request_v2.py':'b8d2a02bd4ac3ecf08073dce9a41d9a4fe361f410e6616ecb79d454e9560acad',
    'tests/test_project_selected_local_context_response_v2.py':'2c68fa7dda6516817873c369b938fe458e94d89c40ad78f33a7bbfee1eaba589',
    'tests/test_project_selected_local_v2_ledger_fixture.py':'e96ed838368b0e2ab9740277ab27cafa22504dd03be29fc8733c6c8b1b66e3ec',
    'tests/test_project_selected_local_memory_turn.py':'3fd3786f01373ca0db720e48a47ddd855631b682dfe418d8397dfd47d66a75ed',
    'tests/test_selected_local_turn_execution.py':'812eff92c099eddd123db90e53e32a6c3d27aa6ffbd6c034460e4e4d57cd7de4',
    'tests/test_project_local_proof_context_packet.py':'0cf7204418914727e783226ff7fe2cbf8399073689f08b0d20692ccafcd4deee',
    'tests/test_project_local_memory_context_packet.py':'1bdfa16d6f84c12fb842bed86b299000b74c157bdb2d2884b2851355bad73fe0',
    'tests/test_factual_preview_v2_fixture.py':'bcc95585ef81ef6b42fd7c8024ac4c8736de47f0ba535bb5f9af36630d07fd01',
    'tests/test_factual_semantic_query_fixture.py':'1b923b2f8289fd214fe095580a056fadb11a0c49be36d75e9544d09576863099',
    'tests/test_memory_proof_store_fixture.py':'1f22e833724568459760ee15ebd23e12eab7dcfa23eab72d5c2dbd98c0dfbfbe',
    'factual_preview_v2_fixture.py':'e205960fd1c785f7b880593bc0b19fea2c2700c2e2f0c6e32b55a4780f41f59c',
    'factual_semantic_query_fixture.py':'3da9eeb8951656268471d110274632541a125cbb870908d8cce63576d06ef6dd',
    'memory_proof_store_fixture.py':'61fd75b24a6e30fa690352d81e6e9f25d858c936557ec2329922b943f3b8686e',
    'factual_record_codec.py':'5e59647dc8aedef3175b1991fc280bd18069f41af3e68eb1e1a04659b42b04c0',
    'factual_pending_fixture.py':'fc754488d3eeec4aa89ac61e7f18d1db0f8fbc2bbd6ddf89506f7c49bd36cde3',
    'factual_pending_review_fixture.py':'0faaec814485cd97f9f7ecde4e0c914e50b0aa59b476333174b242f7940267d4',
    'factual_store_fixture.py':'d2897ae122d43e8ff9047f53c0ba903440a6079da0c407cac33d224f6921c2a6',
}
GROUPS=(
 ('Memorie hibridă V3',(
  'test_project_selected_local_hybrid_response_ledger.Tests.test_actual_full_hybrid_request_response_atomic_accounting',
  'test_project_selected_local_hybrid_response_ledger.Tests.test_stop_after_dispatch_proves_atomic_rollback_and_no_replay',
  'test_project_selected_local_hybrid_response_ledger.Tests.test_uncertain_synthetic_director_has_no_calculate_or_replay',
  'test_project_selected_local_hybrid_response_ledger.Tests.test_proof_drift_between_validated_response_and_ledger_baseline_is_denied'),
  'Analogie semantică: mașină roșie cu jante aurii; ⭐ relevant, două dovezi REUSE_FACT. V3 NOT_SENT, calcul pur 4.0, STOP/UNCERTAIN, V1 READY neschimbat.'),
 ('Corecție între surse',(
  'test_factual_source_correction_fixture.CrossSourceCorrectionTests.test_atomic_pending_to_accepted_and_old_tombstone_restart',
  'test_project_factual_cross_correction_ui_fixture.Test.test_exact_projection_and_explicit_atomic_readback',
  'test_project_factual_cross_correction_ui_fixture.Test.test_modified_literal_digest_revision_scope_and_controls_hold'),
  'Corecție integrală numai cu acord explicit; nota veche retrasă după restart, modificarea parțială neautorizată refuzată.'),
 ('Propunere de memorie',(
  'test_factual_model_proposal_fixture.ModelProposalTests.test_actual_pending_review_chain_no_storage_without_separate_action',
  'test_factual_model_proposal_fixture.ModelProposalTests.test_exact_but_partial_sentence_refused',
  'test_factual_model_proposal_fixture.ModelProposalTests.test_extra_authority_importance_confidence_and_model_star_refused'),
  'Propunere sintetică validată: doar pending după acțiune separată; fără acceptare, stea sau atribuire de autoritate de către model.'),
)
CHILD='''import contextlib,os,sys,unittest
root=sys.argv[1];names=sys.argv[2:];sys.path[:0]=[root,os.path.join(root,'tests')]
def audit(event,args):
    if event.startswith('socket.') or event in {'urllib.Request','subprocess.Popen','os.system','os.exec','os.spawn','os.startfile','webbrowser.open'}:raise PermissionError('offline')
sys.addaudithook(audit)
with open(os.devnull,'w') as sink,contextlib.redirect_stdout(sink),contextlib.redirect_stderr(sink):
    suite=unittest.defaultTestLoader.loadTestsFromNames(names)
    result=unittest.TestResult();suite.run(result)
if not result.wasSuccessful() or result.testsRun!=len(names) or result.skipped or result.expectedFailures or result.unexpectedSuccesses:sys.exit(3)
print('PASS_FIXED_MEMORY_ASSERTIONS | '+str(result.testsRun))
'''


def need(ok):
    if not ok:raise RuntimeError('HOLD')


def identity(st):return st.st_dev,st.st_ino,st.st_mode,st.st_size,st.st_mtime_ns,st.st_ctime_ns


def verify_pins():
    for rel,digest in PINS.items():
        path=ROOT/rel
        for parent in path.parents:need(stat.S_ISDIR(parent.lstat().st_mode))
        before=path.lstat();need(stat.S_ISREG(before.st_mode) and 0<before.st_size<=131072)
        fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
        try:
            with os.fdopen(fd,'rb',closefd=False) as f:raw=f.read(131073)
            after=os.fstat(fd)
            need(len(raw)==before.st_size and identity(before)==identity(after)==identity(path.lstat())
                 and hashlib.sha256(raw).hexdigest()==digest)
        finally:os.close(fd)


def capture(argv,timeout):
    started=time.monotonic()
    with tempfile.TemporaryDirectory(prefix='nazera-memory-trial-',dir='/tmp') as tmp:
        private=Path(tmp);need(stat.S_IMODE(private.stat().st_mode)==0o700)
        env={'LANG':'C.UTF-8','LC_ALL':'C.UTF-8','TZ':'UTC','HOME':tmp,'TMPDIR':tmp,
             'XDG_CONFIG_HOME':tmp,'XDG_DATA_HOME':tmp,'XDG_CACHE_HOME':tmp,'NAZERA_SESSION_POLICY':'restricted'}
        with subprocess.Popen([sys.executable,'-I','-S','-B',*argv],cwd=private,env=env,stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE,stderr=subprocess.PIPE,close_fds=True,start_new_session=True,umask=0o077) as proc:
            streams=[bytearray(),bytearray()]
            try:
                with selectors.DefaultSelector() as sel:
                    for i,p in enumerate((proc.stdout,proc.stderr)):
                        os.set_blocking(p.fileno(),False);sel.register(p,selectors.EVENT_READ,i)
                    while sel.get_map():
                        remaining=started+timeout-time.monotonic();need(remaining>0)
                        events=sel.select(remaining);need(bool(events))
                        for key,_ in events:
                            try:chunk=os.read(key.fd,8192)
                            except BlockingIOError:continue
                            if not chunk:sel.unregister(key.fileobj);continue
                            streams[key.data].extend(chunk);need(sum(map(len,streams))<=MAX_OUTPUT)
                remaining=started+timeout-time.monotonic();need(remaining>0)
                need(proc.wait(timeout=remaining)==0 and not streams[1])
                return bytes(streams[0]).decode('utf-8','strict'),time.monotonic()-started
            except BaseException:
                try:os.killpg(proc.pid,signal.SIGINT)
                except ProcessLookupError:pass
                try:proc.wait(timeout=4)
                except subprocess.TimeoutExpired:
                    try:os.killpg(proc.pid,signal.SIGKILL)
                    except ProcessLookupError:pass
                    proc.wait(timeout=2)
                raise


def main(argv=None):
    argv=sys.argv[1:] if argv is None else argv
    if argv or os.name!='posix' or os.geteuid()==0 or sys.version_info<(3,12) or not sys.flags.isolated or not sys.flags.no_site or not sys.dont_write_bytecode or 'RSA_DATA' in os.environ or os.environ.get('NAZERA_SESSION_POLICY','restricted').strip().lower()!='restricted':
        print(HOLD);return 3
    try:
        verify_pins();rows=[]
        # Old suite owns its exact subprocess/source checks and remains unmodified.
        text,elapsed=capture([str(ROOT/'tools/operator_rehearsal/complete_operator_trial.py')],260)
        marker='PASS_COMPLETE_OPERATOR_TRIAL | 5/5 | OPERATIONAL_AUTHORITY_FALSE | HOLD_CURRENT_START'
        need(text.endswith(marker+'\n') and text.splitlines().count(marker)==1 and not any(line.startswith('HOLD_') for line in text.splitlines()))
        rows.append(('Baza offline',elapsed,'5/5 probe existente, inclusiv 6 verificări inițiale.'))
        for label,names,summary in GROUPS:
            verify_pins();text,elapsed=capture(['-c',CHILD,str(ROOT),*names],60)
            need(text=='PASS_FIXED_MEMORY_ASSERTIONS | '+str(len(names))+'\n')
            rows.append((label,elapsed,summary))
        verify_pins()
        for i,(label,elapsed,summary) in enumerate(rows,1):print(f'[{i}/4] {label}: PASS ({elapsed:.2f} s) | {summary}')
        print('Fixture offline; apeluri AI reale 0; instalarea Windows, modelul și START rămân necalificate.')
        print(FINAL);return 0
    except (Exception,KeyboardInterrupt):
        print(HOLD);return 3


if __name__=='__main__':raise SystemExit(main())
