# NZ148 H07-B R2 operator input

**HOLD ? Windows fixture blocked before campaign.** Candidate only. Parent 20e1903fb6128fa53179906c947ce55aca22e202 on candidate/nz142-classic-derived-report. Target candidate/nz148-classic-operator-input. No integration or release.

## Changes and limits

A waiting live ChatGPT work task retains a single exclusive UTF-8 INPUT_ONLY file (300000 characters, 1200000 bytes maximum). Canonical path, mission, task digest, attempt, file identity, length and SHA-256 are checked on use. The checkpoint is unanchored and does not establish human authorship, OS identity or authenticity before first consumption. A coordinated rewrite before binding is outside this guarantee. Legacy answers receive no upgrade. No input receipt, execution, output download, automatic dispatch or new grant. The last submission leaves the mission interrupted for explicit retry.

Only a later authorized Gemini, external AI or Ollama work task can consume the input. Its existing ordered source witness carries the typed input record and exact UTF-8 fragment and rendering digests. The existing dependent prompt and receipt bind the selection. Admission, dispatch, successful callback completion, persisted and proposed selection and subsequent reads rebuild the context. Callback drift should yield uncertainty. Mixed R1 reports remain HOLD. UI labels distinguish input and qualify derived reconstruction and root prompt freshness. No scientific or objective certification. Review/revision, demo, memory, data, native and CLE excluded. Learning OFF, Restricted, Free-only. No real provider, WSL, listener, CI invocation, M130, main, merge or deployment.

## Evidence

Windows Python 3.13.3 -I -S -B, isolated temporary profile. NZ142 runner with NZ146 per-fixture SQLite allowlist and Windows drive URI normalization, I profiler, 47 count and setup gate. Compiled 24 staged Python sources and runner. Original 37 B/C/D/R test file prefix byte-identical. I01?I10 added. node --check static/ui.js and git diff --check succeeded. No code change following preflight.

    IMPORT OK COLLECTED 47
    BODIES_ENTERED 0 FORBIDDEN_AUDIT_ATTEMPTS 1 ['ctypes.dlopen']
    ClassicProvenance.setUp -> engine.workspace -> safe_artifacts._directory:160
    import ctypes -> blocked DLL load -> AttributeError kernel32
    PREFLIGHT_EXIT 1
    CAMPAIGN NOT STARTED / NO RETRY / NO PASS CLAIM

Raw local log SHA-256 20e1c559f982027ed9d671ebccae43eb00e0e7dd6e784d16da84a740fdaeecf0. Both sorted 26-file manifest SHA-256 values equal 2ed68bdbec306b76068f8bcff3ae7140b22a8b8e2178b5b13ac2e252b8d7639c. Each entry rechecked against candidate sources or temporary runner. File bytes hashed directly, LF manifest lines.

## Next gate

Separately authorize a compatible isolated mock environment. Require successful fixture setup under unchanged audit restrictions, 47/47 bodies passing, zero forbidden attempts and unchanged hashes before qualification. Windows compatibility remains unverified.

## Identical pre/post manifest

~~~text
af121e0d778767d9f7a31f705ebc1bcd4f773dc309d655b4c6ed2e53573ac045  app.py
cbf98683b4e42e7fbf31fc6b6e3067a6a104c8e22ba8e1ac57fe3e369d6fb3d0  autonomous_engine.py
5877e5eea997ba3bb168b81b97a257e9df9a1f3422c2045a26649f26b33cc66f  autonomous_tools.py
cdb3e9f6fa9606bf286f63ae7efd16914bd0eae37f2241809ac58421bb9b13d2  cle_budget.py
de90245e2d76c749e0512f2d726d5b5f3cd3d79c32dcae7a3811172d345f3f8e  engine.py
091c071f1458c77b11b629cfd5d894d282c5cc70b0b6c1b2f81c36546d07ec0a  engineering_specs.py
d04f665a3d5416cddd5c62a735bc2c3e6d2cfc555f22e4bab02f5cffa7c1f8cb  evidence_integrity.py
282a2ad1ab4c5a11e07e779572c3b533160431986271b43ad27e3771548e75b2  execution_authority.py
6c71ba0fa6a1927490cb6ed5560872aa3bcaee9c04bcd7ffc9b923ff78bcdd2b  experience_errors.py
e85577bafd8483344ac84d8127b8df97007b48eecdfc2e6a15c79b3eee217e40  experience_journal.py
383581317a35092e637cc3411d47fd892d96e4f78dcc3f9e13412e44500a8474  gemini_api.py
c985648abb719e7250ae603dd51b158c3604f95bb12c6eb4321759a67e1ff752  http_routes.py
bc541f1010502e1a04fd625f0cf18572b15e2ba5c5e442219f0742dafa87cc46  identity.py
c3dc211a1c11945a90fd6b66404a9d7a13c438a8a2a626cbb9bc4622e1729b5e  profile_guard.py
95eb51eed80f45a75366c8167a248ce6265b437e88e7f778930784c01d85e6e3  restricted_policy.py
ed84d356569549fdc5b99c4d35b01666c3fbec4f0f0135f3b982f92db72ed704  runner.py
be4420d6975069ecd78e731c926e99ef411219dbc5bdab4d6a870c64e0d376d6  safe_artifacts.py
f90506262849ab034a79865ceef1704a750dddb4bdee69f549626a7241bf0608  secure_http.py
f0601b7992f8fc59732ab3a29663b6bffcd30a0bdbe72adaf86a5ad1aa8a6a6b  security_control.py
8cd2b33d97c6ebdc5819bafdfda9c39b47daacbadd5dd09e62c33b884aaa9d8c  security_state.py
f554c26042e0804e5f6e0343a7c2e01eaaa2270012141aed01acd3166f880504  static/ui.js
e38d2d286f2072bf2f259a377040135ae4128a148133d7edae6fc9b93dc7914b  stop_signal.py
b5493d64c0763b064b46a7bdcd4a85cb823f000b19fdbaead214b3b3d8f75741  storage_paths.py
5fd74b22af4bd3a873fdc6d81e3667095bf6c662a171d3897a31d7de3850f0b3  tests/test_artifact_provenance.py
1749faa531996d59fcb91a2478748509950e288415469bbada4a6385408e71b2  tests/test_classic_artifact_provenance.py
e77821f612da90743195d44b41ca5c8d3169dd019cd94bfaacc5af49771faa7e  tool_ecosystem.py
~~~

## Temporary runner source

~~~python
import sys,unittest,os,sqlite3,socket,subprocess
from pathlib import Path
from urllib.parse import urlsplit,unquote
from importlib.abc import MetaPathFinder
work=Path.cwd();private=Path(os.environ['TMPDIR']).resolve()
sys.path.insert(0,str(work));sys.path.insert(0,str(work/'tests'))
import tempfile
allowed=set()
original=tempfile.TemporaryDirectory
class Fixture(original):
    def __init__(self,*args,**kw):
        super().__init__(*args,**kw)
        db=(Path(self.name)/'studio.sqlite').resolve()
        assert db.parent.parent==private
        allowed.add(db)
    def cleanup(self):
        allowed.discard((Path(self.name)/'studio.sqlite').resolve())
        super().cleanup()
tempfile.TemporaryDirectory=Fixture
blocked=[]
class DenyEffects(MetaPathFinder):
    def find_spec(self,fullname,path=None,target=None):
        if fullname.split('.')[0] in {'credentials','cle_active_profile','specialist_tools','app','learning_host','gemini_api','tool_ecosystem','external_providers','research_tools','python_lab','data_engine','semantic_memory','engineering_execution','wind_demo'}:
            blocked.append('import:'+fullname);raise ImportError('Forbidden effect module')
sys.meta_path.insert(0,DenyEffects())
def audit(event,args):
    denied=False
    if event=='sqlite3.connect':
        s=str(args[0]);p=unquote(urlsplit(s).path) if s.startswith('file:') else s
        if s.startswith('file:') and len(p)>3 and p[0]=='/' and p[2:4]==':/':
            p=p[1:]
        denied=(Path(p).resolve() not in allowed or
                (s.startswith('file:') and (urlsplit(s).netloc or urlsplit(s).query not in ('mode=rw','mode=rwc'))))
    elif event.startswith('socket.') or event in {'subprocess.Popen','os.system','os.exec','os.posix_spawn','os.fork','os.forkpty','ctypes.dlopen'}:
        denied=True
    elif event=='open' and isinstance(args[0],(str,bytes,os.PathLike)):
        p=Path(os.fsdecode(args[0])).absolute();flags=args[2] or 0
        if flags & (os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND):
            denied=not p.is_relative_to(private) and not (not Path(os.fsdecode(args[0])).is_absolute() and p.is_relative_to(work))
        elif any(x in {'credentials.py','.env','.aws','.ssh'} for x in p.parts):
            denied=True
    if denied:
        blocked.append(event);raise PermissionError('Forbidden real effect: '+event)
sys.addaudithook(audit)
import test_classic_artifact_provenance as test
entered=[]
def profile(frame,event,arg):
    if event=='call' and frame.f_code.co_filename==str(work/'tests/test_classic_artifact_provenance.py') and frame.f_code.co_name.startswith(('test_b','test_c','test_d','test_r','test_i')):
        entered.append(frame.f_code.co_name)
suite=unittest.defaultTestLoader.loadTestsFromModule(test)
print('PYTHON',sys.version.replace('\n',' '),flush=True)
print('COLLECTED',suite.countTestCases(),flush=True)
assert suite.countTestCases()==47
if sys.argv[1]=='preflight':
    print('IMPORT OK COLLECTED 47',flush=True)
    case=test.ClassicProvenance('test_i01_submit_input_only')
    try:
        case.setUp()
        assert case.e.get(case.mid)['id']==case.mid
    finally:
        case.doCleanups()
        print('BODIES_ENTERED',len(entered),'FORBIDDEN_AUDIT_ATTEMPTS',len(blocked),blocked,flush=True)
    sys.exit(int(bool(blocked)))
sys.setprofile(profile)
try:result=unittest.TextTestRunner(verbosity=2).run(suite)
finally:sys.setprofile(None)
print('METHODS',result.testsRun,'PASS',result.testsRun-len(result.failures)-len(result.errors)-len(result.skipped),'FAIL',len(result.failures),'ERROR',len(result.errors),'SKIP',len(result.skipped))
print('BODIES_ENTERED',len(entered),entered)
print('FORBIDDEN_AUDIT_ATTEMPTS',len(blocked),blocked)
sys.exit(0 if result.wasSuccessful() and len(entered)==47 and not blocked and not result.skipped else 1)
~~~
