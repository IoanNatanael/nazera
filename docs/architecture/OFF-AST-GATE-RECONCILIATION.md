# OFF AST gate reconciliation — test-only qualification

**Scope:** GO_STATIC_OFF_R02_RECONCILED / HOLD_RUNTIME_OFF_QUALIFICATION /
HOLD_LESSON_PREVIEW / HOLD_CLE_ADMISSION. Worker observation only; independent
acceptance remains separate. No runtime, policy, authority, grant, catalogue,
data, learning, or credential changes. Learning OFF, Restricted, Free-only,
Decision2 OFF, Capture OFF. B467 HOLD; I6 UNKNOWN/HOLD NO_REPLAY.

## 1. Baseline and cause

The exact single parent is `71b1f97e0ff4f2db29b70b4a624203ca8b341fc9`,
tree `3491aebf22b3024deaff44b2ac546dcdb0cc2061`. Its previously recorded full
OFF_R02 failure (raw SHA-256
`7fdcbbb1d2a5f0b98e3db8ddb538074c55d873f498858b898ba457200add544b`)
remains a historical failure; neither a pass nor a runtime replay.

Here an independent-in-this-process **static per-file enumeration of the old
scanner**, using the exact test source and all 138 root Python files, actually
reported 136/138 pass and exactly two failures:
`engine.py: forbidden CLE import cle_budget`;
`security_control.py: unapproved CLE access cle_budget.reserve_execution in SecurityControl._reserve_checked`.
The original root iteration is not shortened. The old unsupported wrapper
names and Cartesian product of attributes/functions do not name the reviewed
defensive sites now present in those unchanged files.

| Original path | Git blob | Relevant source |
|---|---|---|
| security_control.py | be045b2144a85779b10e5e8f05ecfa6f6791ddc4 | 20, 1406, 1449, 1496, 1661, 1672, 1686, 1750–1751, 1862–1863 |
| engine.py | 8a5bfe7317bd188cf4bd68aeb106a1474eda5e18 | 1358–1364, 1486–1502 |
| cle_budget.py | a4eb9e978ed63dc391dc66520b90b484804f9a18 | 59–64, 160–190, 197–211 |
| tests/test_learning_off_boundary.py | c7551303fecf0457b39d1fbeb03d7059d13c9421 | original scanner and original complete OFF_R02 method |
| tests/test_cle_host_components.py | 40bdc9c8ffa39ed3a9dfb654de16d8d5f610ea18 | 57–65, optional component not executed |

The nine security-control attribute occurrences are exactly:

| Qualified method (SecurityControl) | Attribute and reviewed expression/statement | Line |
|---|---|---:|
| _reserve_checked | reserve_execution(db,ident,request,self._now()) | 1406 |
| _dispatch_checked | check_execution(db,lease.execution_id,request,self._now()) | 1449 |
| _check_running_checked | check_running_execution(db,execution_id,mission_id,self._now()) | 1496 |
| revoke_mission | revoke(db,mission_id) | 1661 |
| emergency_stop | revoke(db) | 1672 |
| recover | recover(db) | 1686 |
| _scanner_catalog | TABLES (set intersection condition) | 1750 |
| _scanner_catalog | SCHEMA (catalogue expected SQL loop guarded by that condition) | 1751 |
| _scanner_dispatch_fixture | installed(db) guarding only the exact existing deadline-minimization UPDATE | 1862 |

One existing module-level `import cle_budget` in security_control; no new
imports permitted there. Engine has exactly two existing **lazy** unaliased
imports, in `_revision_proposal` and `start_revision`, followed by
`if cle_budget.installed(db):raise SecurityDenied('classic_revision_cle_hold')`.
The latter is inside the existing LAUNCH_GATE/LOCK and conn() context.
Both immediately follow the joined SecurityControl assignment and immediately
precede the original selected checkpoint assignment.

In cle_budget.installed the existing sqlite_master read rejects an incomplete
CLE table set. reserve_execution, check_execution, check_running_execution,
revoke and recover have no CLE charge/operation mutation when there is no
installed ledger; with installed tables these are existing defensive accounting,
expiry, revocation and conservative recovery hooks, not an instruction to install
or activate anything. _scanner_catalog only recognizes the existing catalogue
if already present. The scanner deadline check can only reduce the existing
charge deadline in its original transaction. These are source observations,
not runtime execution claims.

## 2. Narrow change

Only `tests/test_learning_off_boundary.py` is modified. Its original
`test_OFF_R02_import_boundary` (all root files, all 20 negative controls) and
all nine original test method bodies are byte-for-byte unchanged, verified as
source segments and structural AST. All other original scanner branches remain
in force.

* For the two target modules the map is **function -> exact attributes**.
  No cross product for those modules, no wrapper permission, no wildcard.
* The additional exact check requires one matching AST statement per site,
  exact call arguments and expression shape, exact reviewed class/function
  body and transaction contexts, not a match anywhere in the function. The
  guarded catalogue and deadline statements include their complete bodies.
* The two engine checks require exact adjacent import/guard/ledger/checkpoint
  statements, and exact nested transaction context where present. One
  ordinary top-level import is allowed only in security_control. Every
  cle_budget Name reference and direct import in these two files is accounted
  for; literal dynamic module references, alias/rebinding and unexpected use
  are denied. Original general literal __import__/import_module checks and
  other module/attribute/from-import rules are retained.
* The new separate test method uses the **actual source** as in-memory input,
  mutates a precise site, requires syntactically valid AST and asserts
  scanner rejection. No product file changes or runtime mocks. 45 new
  controls include swapped approved attributes, extra/missing exact sites,
  wrong arguments/keyword/revoke/transaction, catalogue scope/guard/access,
  deadline and installed checks, alias/bare reference/rebind, dynamic/eager/
  misplaced/direct imports, changed hold/return/operation, altered ordering/
  transaction context and extra or removed engine guards in both functions.

This is a narrow static regression oracle. It is not a Python sandbox, a
complete dataflow analysis, a claim to detect arbitrary computed/obfuscated
imports, or a qualification of actual runtime OFF behavior. No hash-based
skip of a module and no product imports are needed by the detached scan.

## 3. Actual execution evidence

Python 3.12.16 on the Dot Linux computer, UID 1000, source read-only,
`env -i PATH=/usr/bin:/bin HOME=/tmp LANG=C.UTF-8 python -I -S -B run_static.py {base|final}`.
Trusted harness imports stdlib only, extracts the actual scanner assignments/
functions and exact test methods via AST, does not execute the eager imports
of the original test module. The audit hook permits exact source reads,
denies write opens and relevant process/native/socket/SQLite events, and
denies designated product/runtime imports. No SQLite or runtime product imports
observed, zero audit denials. Actual status of the runtime component not
claimed. The optional ComponentTests.test_off_does_not_install_tables_or_charge
is NOT_RUN: it would require a separately qualified actual SQLite and host
shadow/plan harness; no such runtime exercise was needed or claimed.
OFF_R01 and OFF_R03 NOT_RUN (live socket/subprocess). No V, CLE admission,
model, provider, or Learning activation.

| Run | Actual outcome | Raw SHA-256 |
|---|---|---|
| old static per-file enumeration | 136 PASS, 2 historical-oracle mismatches; no old runtime replay | 4b1c4880f5066f2a36f813af2c0b8f01f183fa394f4984945441084b972c425e |
| preliminary revised test | 138 root pass, 55 negative rejects (20+35); preliminary only, not counted in final | 3788c2c919bc74997e547a41d5dc971fa0cec8edfeeb7b7ba2cbb16a76f2b32a |
| final exact original OFF_R02 + added method | 2/2 PASS; 138/138 actual root pass, 65/65 expected negative rejections (20 original +45 new), 12.897s | 2fe6c69dff779ccdefbb635df63efe9367a7b578c6ed2a17dd866c8edae3fe5f |

Final extracted AST SHA-256:
`09fa9cadc27c6f4042c18e2127226b9e915c097b5134ad460702cd81bfe878e7`;
original extracted AST:
`2f388faa34c3b7beff3e08dd14a2b3ac7ff741adae4213589ba308405ff92e6f`.
Exact original full iteration and original negatives are executed by their
original test entry body, not substituted with a hand-counted sample.

Before mutation all 705 actual original Git blob bytes checked; before and
after final static run all 705 actual paths and executable bits verified
(704/705 original bytes unchanged, only the one test differs). The full
original Git blob/mode inventory SHA-256
`9bedea7ddfc82060bcffc39318ef357c5f7c5a7eeae4c0a3344662d08c7d344d`
(no trailing LF); executing pre and post SHA-256 inventories both
`670127447d9b76e61cc2356c929a4dcc6bee6b4e42a390d46891b09c8a6ed1c2`
(one line per file, SHA256/mode/path with LF; original tree order).
Changed test Git blob `9225d87c8dfcdf95f8f11239a6eb6194a158d010`,
SHA-256 `a5e66578b7766f80418ae08101c67bc3ec2a8ac2a5ba38a3db01f12359cb08de`.
Unchanged security_control SHA-256
`50c2249793dda36af14ca61c2917f416432e01e7ab764294e4a2e960e4400f32`,
engine `34090e54c979ddfb507af4e26b3cbceeccc515d925efb747edc77ba7dbe274ca`,
cle_budget `cdb3e9f6fa9606bf286f63ae7efd16914bd0eae37f2241809ac58421bb9b13d2`.
Report is the only addition; expected final tree 706 paths, no product source
modification. Independent acceptance of this corrected static gate is still
needed before a separate lesson preview mandate.

## 4. Exact detached reproducer and logs

Runner SHA-256 `65c5caa51e0bf2655db4e1a4aedeca62922a65b4981e66cd7e55982ad135698d`.
Use the reviewed read-only checkout at the synthetic harness path, and the
original pinned test copied as base-test.py before replacing the one test.
The following is the actual final runner (not product code).

```python
import ast
import hashlib
from pathlib import Path
import os
import sys
import unittest

ROOT=Path('/tmp/nz581/source')
base=Path('/tmp/nz581/base-test.py')
candidate=ROOT/'tests/test_learning_off_boundary.py'
assert os.geteuid()!=0 and not sys.flags.ignore_environment==0
mode=sys.argv[1]
allowed={str(p) for p in ROOT.glob('*.py')}|{str(base),str(candidate)}
denials=[]
def audit(event,args):
    if event=='open':
        path,mode,flags=args
        if not isinstance(path,(str,bytes,os.PathLike)):
            return
        path=os.fsdecode(path)
        # Exact source reads only, including a stdlib fallback for unittest
        # traceback rendering (not arbitrary product files).
        stdlib=Path(ast.__file__).resolve().parent
        ok=(path in allowed or Path(path).is_relative_to(stdlib))
        if not ok or flags & (os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND):
            denials.append((event,path));raise AssertionError('unexpected open')
    if event.startswith(('socket.','sqlite3.','subprocess.','ctypes.')) or event in {'os.system','os.exec','os.fork','os.posix_spawn'}:
        denials.append((event,''));raise AssertionError('unexpected effect')
    if event=='import' and str(args[0]).split('.')[0] in {'sqlite3','socket','ctypes','subprocess','learning_core','learning_host','cle_budget','security_control','engine','app','credentials'}:
        denials.append((event,str(args[0])));raise AssertionError('unexpected import')
sys.addaudithook(audit)

def extract(path,new):
    t=ast.parse(path.read_text())
    assignments={'EXPERIMENTAL_CLE_MODULES','DETACHED_HOST_MODULES','INERT_PRODUCT_HOOKS'}
    funcs={'_scan_off_import_boundary'}
    if new: assignments.add('EXACT_OFF_SITES');funcs.add('_exact_off_sites')
    nodes=[n for n in t.body if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name) and n.targets[0].id in assignments or isinstance(n,ast.FunctionDef) and n.name in funcs]
    methods={n.name:n for n in next(n for n in t.body if isinstance(n,ast.ClassDef) and n.name=='LearningOffBoundaryTests').body if isinstance(n,ast.FunctionDef)}
    wanted=['test_OFF_R02_import_boundary']+(['test_OFF_R02_exact_existing_hook_reconciliation'] if new else [])
    mod=ast.Module(body=nodes+[methods[k] for k in wanted],type_ignores=[])
    print('extracted AST sha256',hashlib.sha256(ast.dump(mod,include_attributes=False).encode()).hexdigest(),flush=True)
    ns={'ast':ast,'ROOT':ROOT}
    exec(compile(mod,'<exact extracted static test>','exec'),ns)
    return ns,methods,wanted
if mode=='base':
    ns,_,_=extract(base,False)
    failures=[]
    for p in sorted(ROOT.glob('*.py')):
        try:ns['_scan_off_import_boundary'](p.name,p.read_text(encoding='utf-8'))
        except AssertionError as e:
            failures.append(p.name);print('BASE FAIL',p.name,str(e),flush=True)
        else:print('BASE PASS',p.name,flush=True)
    print('BASE totals',len(list(ROOT.glob('*.py')))-len(failures),len(failures),flush=True)
    assert failures==['engine.py','security_control.py']
else:
    ns,methods,wanted=extract(candidate,True)
    _,old,_=extract(base,False)
    assert set(methods)-set(old)=={'test_OFF_R02_exact_existing_hook_reconciliation'}
    for k in old:assert ast.dump(old[k],include_attributes=False)==ast.dump(methods[k],include_attributes=False),k
    print('all old test bodies unchanged',len(old),flush=True)
    original=ns['_scan_off_import_boundary'];counts={}
    def observed(filename,src):
        actual=(ROOT/filename).is_file() and src==(ROOT/filename).read_text(encoding='utf-8')
        kind='root' if actual else 'negative'
        try:
            original(filename,src)
        except AssertionError as e:
            counts[(kind,'rejected')]=counts.get((kind,'rejected'),0)+1
            print(kind,'REJECT',filename,str(e),flush=True)
            raise
        else:
            counts[(kind,'passed')]=counts.get((kind,'passed'),0)+1
            print(kind,'PASS',filename,flush=True)
    ns['_scan_off_import_boundary']=observed
    cls=type('DetachedOriginalAST',(unittest.TestCase,),{k:ns[k] for k in wanted})
    result=unittest.TextTestRunner(verbosity=2,failfast=False).run(unittest.TestSuite([cls(k) for k in wanted]))
    print('counts',counts,flush=True)
    assert result.wasSuccessful() and counts=={('root','passed'):138,('negative','rejected'):65},counts
print('audit denials',len(denials),'SQLite/runtime imports',set(sys.modules)&{'sqlite3','learning_core','learning_host','cle_budget','security_control','engine','app'})
assert not denials and not set(sys.modules)&{'sqlite3','learning_core','learning_host','cle_budget','security_control','engine','app'}
```

### Actual old scanner enumeration log

```text
extracted AST sha256 2f388faa34c3b7beff3e08dd14a2b3ac7ff741adae4213589ba308405ff92e6f
BASE PASS adaptive_budget_preview_http.py
BASE PASS adaptive_budget_snapshot.py
BASE PASS adaptive_resource_budget.py
BASE PASS app.py
BASE PASS autonomous_engine.py
BASE PASS autonomous_ready.py
BASE PASS autonomous_selftest.py
BASE PASS autonomous_tools.py
BASE PASS benchmark_policy.py
BASE PASS benchmark_selftest.py
BASE PASS capacity.py
BASE PASS ci_check.py
BASE PASS cle_active_manifest.py
BASE PASS cle_active_profile.py
BASE PASS cle_admission_registry.py
BASE PASS cle_budget.py
BASE PASS cle_exact_host.py
BASE PASS cle_shadow_profile.py
BASE PASS continuation_history_projection.py
BASE PASS continuation_partial_qualification.py
BASE PASS credentials.py
BASE PASS data_engine.py
BASE PASS decision2_advisory.py
BASE PASS docker_network_qualification.py
BASE PASS docker_stage_lifecycle.py
BASE FAIL engine.py engine.py: forbidden CLE import cle_budget
BASE PASS engineering_execution.py
BASE PASS engineering_models.py
BASE PASS engineering_runtime.py
BASE PASS engineering_selftest.py
BASE PASS engineering_specs.py
BASE PASS engineering_suite.py
BASE PASS evidence_integrity.py
BASE PASS execution_authority.py
BASE PASS experience_errors.py
BASE PASS experience_journal.py
BASE PASS export_guard.py
BASE PASS external_providers.py
BASE PASS gemini_api.py
BASE PASS hardening_docker_selftest.py
BASE PASS http_routes.py
BASE PASS hybrid_director.py
BASE PASS identity.py
BASE PASS initial_director_budget_preview.py
BASE PASS initial_director_budget_preview_http.py
BASE PASS intelligence_lab.py
BASE PASS lab_reproducibility.py
BASE PASS learning_admission_port.py
BASE PASS learning_authority_port.py
BASE PASS learning_evidence_adapter.py
BASE PASS learning_host.py
BASE PASS managed_process.py
BASE PASS model_family.py
BASE PASS model_registry.py
BASE PASS multi_provider_scoped_budget.py
BASE PASS native_registry.py
BASE PASS profile_guard.py
BASE PASS project_archive_shelf.py
BASE PASS project_context_packet.py
BASE PASS project_context_preview_http.py
BASE PASS project_file_import_fixture.py
BASE PASS project_file_import_http.py
BASE PASS project_file_import_presentation.py
BASE PASS project_file_import_reconciliation.py
BASE PASS project_file_import_rehearsal.py
BASE PASS project_file_import_rehearsal_fixture.py
BASE PASS project_file_source_packet.py
BASE PASS project_file_text_preview_fixture.py
BASE PASS project_file_text_preview_http.py
BASE PASS project_file_tree_fixture.py
BASE PASS project_file_tree_http.py
BASE PASS project_fixture_append_note_http.py
BASE PASS project_fixture_create_conversation_http.py
BASE PASS project_fixture_draft_http.py
BASE PASS project_fixture_register_http.py
BASE PASS project_goal_preflight.py
BASE PASS project_goal_preflight_http.py
BASE PASS project_goal_preflight_marker.py
BASE PASS project_local_bundle_prompt.py
BASE PASS project_local_context_prompt.py
BASE PASS project_memory_scope.py
BASE PASS project_mission_execution.py
BASE PASS project_mission_execution_http.py
BASE PASS project_mission_execution_schema.py
BASE PASS project_mission_gemini_turn_schema.py
BASE PASS project_mission_handoff.py
BASE PASS project_mission_handoff_http.py
BASE PASS project_mission_handoff_marker.py
BASE PASS project_mission_handoff_schema.py
BASE PASS project_mission_handoff_status.py
BASE PASS project_mission_local_turn_schema.py
BASE PASS project_mission_pump_http.py
BASE PASS project_mission_pump_schema.py
BASE PASS project_mission_research_http.py
BASE PASS project_mission_research_schema.py
BASE PASS project_mission_software_http.py
BASE PASS project_mission_software_schema.py
BASE PASS project_native_transaction_owner.py
BASE PASS project_pump_input.py
BASE PASS project_pump_input_http.py
BASE PASS project_pump_input_ready.py
BASE PASS project_pump_ready_history.py
BASE PASS project_pump_ready_history_http.py
BASE PASS project_pump_ready_run.py
BASE PASS project_read_only_http.py
BASE PASS project_scope.py
BASE PASS project_scope_adapter.py
BASE PASS project_selected_archive_export.py
BASE PASS project_selected_local_history.py
BASE PASS project_selected_source_ingestion.py
BASE PASS project_skill_bundle.py
BASE PASS pump_curve.py
BASE PASS pump_delivery_fixture.py
BASE PASS pump_execution_policy.py
BASE PASS python_lab.py
BASE PASS q3_evidence_harness.py
BASE PASS q3_offline_review.py
BASE PASS q3_session_controller.py
BASE PASS quotas.py
BASE PASS research_delivery_fixture.py
BASE PASS research_execution_policy.py
BASE PASS research_tools.py
BASE PASS restricted_policy.py
BASE PASS safe_artifacts.py
BASE PASS scoped_cloud_budget.py
BASE PASS secure_http.py
BASE FAIL security_control.py security_control.py: unapproved CLE access cle_budget.reserve_execution in SecurityControl._reserve_checked
BASE PASS security_state.py
BASE PASS semantic_memory.py
BASE PASS skill_registry.py
BASE PASS software_csv_validator.py
BASE PASS software_delivery_fixture.py
BASE PASS software_execution_policy.py
BASE PASS specialist_tools.py
BASE PASS stop_signal.py
BASE PASS storage_paths.py
BASE PASS tool_ecosystem.py
BASE PASS wind_demo.py
BASE totals 136 2
audit denials 0 SQLite/runtime imports set()
```

### Actual final log

```text
extracted AST sha256 09fa9cadc27c6f4042c18e2127226b9e915c097b5134ad460702cd81bfe878e7
extracted AST sha256 2f388faa34c3b7beff3e08dd14a2b3ac7ff741adae4213589ba308405ff92e6f
all old test bodies unchanged 9
test_OFF_R02_import_boundary (__main__.DetachedOriginalAST.test_OFF_R02_import_boundary) ... root PASS wind_demo.py
root PASS tool_ecosystem.py
root PASS storage_paths.py
root PASS stop_signal.py
root PASS specialist_tools.py
root PASS software_execution_policy.py
root PASS software_delivery_fixture.py
root PASS software_csv_validator.py
root PASS skill_registry.py
root PASS semantic_memory.py
root PASS security_state.py
root PASS security_control.py
root PASS secure_http.py
root PASS scoped_cloud_budget.py
root PASS safe_artifacts.py
root PASS restricted_policy.py
root PASS research_tools.py
root PASS research_execution_policy.py
root PASS research_delivery_fixture.py
root PASS quotas.py
root PASS q3_session_controller.py
root PASS q3_offline_review.py
root PASS q3_evidence_harness.py
root PASS python_lab.py
root PASS pump_execution_policy.py
root PASS pump_delivery_fixture.py
root PASS pump_curve.py
root PASS project_skill_bundle.py
root PASS project_selected_source_ingestion.py
root PASS project_selected_local_history.py
root PASS project_selected_archive_export.py
root PASS project_scope_adapter.py
root PASS project_scope.py
root PASS project_read_only_http.py
root PASS project_pump_ready_run.py
root PASS project_pump_ready_history_http.py
root PASS project_pump_ready_history.py
root PASS project_pump_input_ready.py
root PASS project_pump_input_http.py
root PASS project_pump_input.py
root PASS project_native_transaction_owner.py
root PASS project_mission_software_schema.py
root PASS project_mission_software_http.py
root PASS project_mission_research_schema.py
root PASS project_mission_research_http.py
root PASS project_mission_pump_schema.py
root PASS project_mission_pump_http.py
root PASS project_mission_local_turn_schema.py
root PASS project_mission_handoff_status.py
root PASS project_mission_handoff_schema.py
root PASS project_mission_handoff_marker.py
root PASS project_mission_handoff_http.py
root PASS project_mission_handoff.py
root PASS project_mission_gemini_turn_schema.py
root PASS project_mission_execution_schema.py
root PASS project_mission_execution_http.py
root PASS project_mission_execution.py
root PASS project_memory_scope.py
root PASS project_local_context_prompt.py
root PASS project_local_bundle_prompt.py
root PASS project_goal_preflight_marker.py
root PASS project_goal_preflight_http.py
root PASS project_goal_preflight.py
root PASS project_fixture_register_http.py
root PASS project_fixture_draft_http.py
root PASS project_fixture_create_conversation_http.py
root PASS project_fixture_append_note_http.py
root PASS project_file_tree_http.py
root PASS project_file_tree_fixture.py
root PASS project_file_text_preview_http.py
root PASS project_file_text_preview_fixture.py
root PASS project_file_source_packet.py
root PASS project_file_import_rehearsal_fixture.py
root PASS project_file_import_rehearsal.py
root PASS project_file_import_reconciliation.py
root PASS project_file_import_presentation.py
root PASS project_file_import_http.py
root PASS project_file_import_fixture.py
root PASS project_context_preview_http.py
root PASS project_context_packet.py
root PASS project_archive_shelf.py
root PASS profile_guard.py
root PASS native_registry.py
root PASS multi_provider_scoped_budget.py
root PASS model_registry.py
root PASS model_family.py
root PASS managed_process.py
root PASS learning_host.py
root PASS learning_evidence_adapter.py
root PASS learning_authority_port.py
root PASS learning_admission_port.py
root PASS lab_reproducibility.py
root PASS intelligence_lab.py
root PASS initial_director_budget_preview_http.py
root PASS initial_director_budget_preview.py
root PASS identity.py
root PASS hybrid_director.py
root PASS http_routes.py
root PASS hardening_docker_selftest.py
root PASS gemini_api.py
root PASS external_providers.py
root PASS export_guard.py
root PASS experience_journal.py
root PASS experience_errors.py
root PASS execution_authority.py
root PASS evidence_integrity.py
root PASS engineering_suite.py
root PASS engineering_specs.py
root PASS engineering_selftest.py
root PASS engineering_runtime.py
root PASS engineering_models.py
root PASS engineering_execution.py
root PASS engine.py
root PASS docker_stage_lifecycle.py
root PASS docker_network_qualification.py
root PASS decision2_advisory.py
root PASS data_engine.py
root PASS credentials.py
root PASS continuation_partial_qualification.py
root PASS continuation_history_projection.py
root PASS cle_shadow_profile.py
root PASS cle_exact_host.py
root PASS cle_budget.py
root PASS cle_admission_registry.py
root PASS cle_active_profile.py
root PASS cle_active_manifest.py
root PASS ci_check.py
root PASS capacity.py
root PASS benchmark_selftest.py
root PASS benchmark_policy.py
root PASS autonomous_tools.py
root PASS autonomous_selftest.py
root PASS autonomous_ready.py
root PASS autonomous_engine.py
root PASS app.py
root PASS adaptive_resource_budget.py
root PASS adaptive_budget_snapshot.py
root PASS adaptive_budget_preview_http.py
negative REJECT engine.py engine.py: forbidden CLE import learning_admission_port
negative REJECT engine.py engine.py: forbidden CLE import learning_authority_port
negative REJECT engine.py engine.py: forbidden CLE import cle_shadow_profile
negative REJECT engine.py engine.py: forbidden CLE import cle_active_profile
negative REJECT engine.py engine.py: forbidden CLE import cle_active_manifest
negative REJECT engine.py engine.py: forbidden CLE import cle_exact_host
negative REJECT engine.py engine.py: forbidden CLE import cle_admission_registry
negative REJECT engine.py engine.py: forbidden CLE import learning_host
negative REJECT engine.py engine.py: forbidden CLE from-import learning_core
negative REJECT engine.py engine.py: dynamic import_module of cle_active_profile
negative REJECT app.py app.py: unapproved CLE access learning_host.observe in Handler.do_GET
negative REJECT app.py app.py: unapproved CLE access learning_host.shadow in Handler.do_GET
negative REJECT app.py app.py: CLE import learning_host in unapproved function helper
negative REJECT autonomous_engine.py autonomous_engine.py: unapproved CLE access cle_budget.activate in finish_action.op
negative REJECT security_control.py security_control.py: unapproved CLE access cle_budget.operation in SecurityControl.reserve
negative REJECT security_state.py security_state.py: forbidden CLE symbol import ['activate']
negative REJECT learning_host.py learning_host.py: eager CLE/Core import ['learning_core']
negative REJECT learning_host.py learning_host.py: eager CLE/Core import ['cle_active_profile']
negative REJECT cle_budget.py cle_budget.py: unexpected CLE import cle_active_profile
negative REJECT cle_budget.py cle_budget.py: unexpected cle_active_profile access initialize
ok
test_OFF_R02_exact_existing_hook_reconciliation (__main__.DetachedOriginalAST.test_OFF_R02_exact_existing_hook_reconciliation) ... negative REJECT security_control.py security_control.py: unapproved CLE access cle_budget.activate in SecurityControl._reserve_checked
negative REJECT security_control.py security_control.py: unapproved CLE access cle_budget.check_execution in SecurityControl._reserve_checked
negative REJECT security_control.py security_control.py: exact OFF site ('SecurityControl._reserve_checked', 'one exact statement')
negative REJECT security_control.py security_control.py: exact OFF site ('SecurityControl._reserve_checked', 'one exact statement')
negative REJECT security_control.py security_control.py: exact OFF site ('SecurityControl._dispatch_checked', 'one exact statement')
negative REJECT security_control.py security_control.py: exact OFF site ('SecurityControl._reserve_checked', 'one exact statement')
negative REJECT security_control.py security_control.py: exact OFF site ('SecurityControl.revoke_mission', 'one exact statement')
negative REJECT security_control.py security_control.py: exact OFF site ('SecurityControl.revoke_mission', 'transaction context')
negative REJECT security_control.py security_control.py: exact OFF site ('SecurityControl._scanner_catalog', 'one exact statement')
negative REJECT security_control.py security_control.py: exact OFF site unapproved reference
negative REJECT security_control.py security_control.py: unapproved CLE access cle_budget.TABLES in SecurityControl._reserve_checked
negative REJECT security_control.py security_control.py: exact OFF site ('SecurityControl._scanner_catalog', 'one exact statement')
negative REJECT security_control.py security_control.py: exact OFF site ('SecurityControl._scanner_dispatch_fixture', 'one exact statement')
negative REJECT security_control.py security_control.py: exact OFF site ('SecurityControl._scanner_dispatch_fixture', 'one exact statement')
negative REJECT security_control.py security_control.py: exact OFF site unapproved reference
negative REJECT security_control.py security_control.py: exact OFF site one unaliased module import
negative REJECT security_control.py security_control.py: exact OFF site one unaliased module import
negative REJECT engine.py engine.py: eager CLE import cle_budget
negative REJECT engine.py engine.py: CLE import cle_budget in unapproved function unrelated
negative REJECT engine.py engine.py: forbidden CLE from-import cle_budget
negative REJECT engine.py engine.py: dynamic __import__ of cle_budget
negative REJECT engine.py engine.py: exact OFF site ('_revision_proposal', 'adjacent guard')
negative REJECT engine.py engine.py: exact OFF site ('_revision_proposal', 'adjacent guard')
negative REJECT engine.py engine.py: exact OFF site ('_revision_proposal', 'one exact statement')
negative REJECT engine.py engine.py: exact OFF site ('_revision_proposal', 'one exact statement')
negative REJECT engine.py engine.py: exact OFF site ('_revision_proposal', 'one exact statement')
negative REJECT engine.py engine.py: exact OFF site ('_revision_proposal', 'one exact statement')
negative REJECT engine.py engine.py: unapproved CLE access cle_budget.activate in _revision_proposal
negative REJECT engine.py engine.py: exact OFF site ('_revision_proposal', 'one exact statement')
negative REJECT engine.py engine.py: exact OFF site ('_revision_proposal', 'one exact statement')
negative REJECT engine.py engine.py: exact OFF site ('_revision_proposal', 'function body')
negative REJECT engine.py engine.py: exact OFF site ('_revision_proposal', 'adjacent guard')
negative REJECT engine.py engine.py: exact OFF site ('_revision_proposal', 'adjacent guard')
negative REJECT engine.py engine.py: exact OFF site ('_revision_proposal', 'one exact statement')
negative REJECT engine.py engine.py: exact OFF site ('_revision_proposal', 'one exact statement')
negative REJECT engine.py engine.py: exact OFF site ('start_revision', 'one exact statement')
negative REJECT engine.py engine.py: exact OFF site ('start_revision', 'one exact statement')
negative REJECT engine.py engine.py: exact OFF site ('start_revision', 'one exact statement')
negative REJECT engine.py engine.py: exact OFF site ('start_revision', 'adjacent guard')
negative REJECT engine.py engine.py: exact OFF site ('start_revision', 'one exact statement')
negative REJECT engine.py engine.py: exact OFF site ('start_revision', 'adjacent guard')
negative REJECT engine.py engine.py: exact OFF site ('start_revision', 'transaction context')
negative REJECT security_control.py security_control.py: exact OFF site unapproved import site or alias
negative REJECT security_control.py security_control.py: exact OFF site unapproved reference
negative REJECT engine.py engine.py: exact OFF site ('_revision_proposal', 'adjacent guard')
ok

----------------------------------------------------------------------
Ran 2 tests in 12.897s

OK
counts {('root', 'passed'): 138, ('negative', 'rejected'): 65}
audit denials 0 SQLite/runtime imports set()
```
