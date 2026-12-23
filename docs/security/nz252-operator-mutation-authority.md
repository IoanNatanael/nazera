# NZ252 — NZ246-C3 operator mutation authority

**GO_CANDIDATE_C3_SYNTHETIC_SCOPED / HOLD_PHYSICAL_STOP_PERSISTENCE.**
Exact sole parent `9385e0b78f879e57ff9eb41f74e4527b13c818b9`, tree
`d0f813b8acbb2828da62b78df73ba27b7bfe6e0d`. Independent branch
candidate/nz252-operator-mutation-authority. Only engine.py, app.py (one
concrete NASA attach route), new focused test and this report. Not NZ250/R3B.

## Reachability and fix

Baseline engine.py L680–696 upload_dataset, L822–833 configure_mission,
L835–842 edit_task had only target status/ACTIVE checks under engine.LOCK;
they could create the workspace/datasets/files and/or save/log the checkpoint
without exclusive global operator authority. app.py L604–609, L634
routed all four authenticated HTTP mutations directly to these functions.
The exact app NASA path first called data_engine.verified_snapshot before
upload_dataset; _snapshots calls root(), which uses mkdir even on a
nonexistent library. Wrapping upload_dataset alone would leave this
pre-authorization directory effect reachable. No misappropriation incident
claimed. Default-branch code search for all three entrypoint names plus scan of
the exact 16 changed non-test Python modules between main and the authorized
base found only these production callers. Existing test_lab/test_v04 and
NZ242 Q04 are historical direct fixture callers, not public paths; no
unrelated lab/native/recovery qualification was performed. No runtime
reflection/external consumer exhaustiveness claimed.

- engine.py L680–691: shared `_operator_classic_configuration` calls existing
  authority.operator_configuration *outside* engine.LOCK. Actual
  operator_session acquires LAUNCH_GATE and the existing anchored exclusive
  activity slot and capability-empty operator grant using its own brief DB
  transaction; operator_mutation then holds LAUNCH_GATE and checks active
  operator owner, grant, persistent STOP and latch. Callback then takes
  engine.LOCK; rechecks independent fast STOP latch after any wait, before
  target read or workspace creation. Existing checkpoint DB transaction is
  below the lock; no nested operator session. Recheck latch just before
  directory/file effect and configure/edit log. No generic save/log, security
  control, authority, STOP, policy, shutdown/recovery changes. No direct
  tool/model dispatch. Existing start/save/claim paths under engine.LOCK
  do not acquire a new LAUNCH_GATE through the mutation helper; their actual
  authority check sees activity busy. The four HTTP callers hold no
  engine.LOCK or operator session. The NASA helper and ordinary upload share
  a private storage routine; no upload_dataset recursion inside session.
- L694–743: keep name/ext/base64/content-size and strict UTF-8 checking,
  opaque-format HOLD, aggregate size accounting from bounded verified reads,
  exclusive write_snapshot + checked bytes, target ACTIVE/status check and
  original log/metadata. Extra early size refusal avoids creating directories
  for a single already-overbound file. Only admitted operator callback may
  access/create target workspace. NASA validates target before reading source,
  refuses absent/link library without root mkdir, obtains the same existing
  verified_snapshot bytes and uses same filename and codec/limits as original.
  app.py L605 changes only /api/ecosystem/data/attach to call
  e.attach_nasa_dataset; auth/pairing/HTTP route parsing and response
  projections unchanged. No NASA network fetch.
- L871–897: configure/edit preserve original allowed status lists,
  grant budget/model changes require new mission, ordinary ungranted model
  refresh/budget changes remain possible, only unfinished Python task editable,
  exact existing wind validator, events and checkpoint persistence. Pure
  upload/config format validation may fail before operator session as before.
- Denied global STOP/busy on an existing initialized store has zero target
  file/metadata/ledger or anchor byte changes; no owner stolen. Existing
  successful session acquisition itself can create the authorized empty grant
  and activity record even if later target/validation/write fails, retained
  historical grant per original policy; finally interrupts/release/checks
  session owner and clears _OPERATOR_OWNERS. No grant created for previously
  ungranted target by configuring it, no operator execution row. No cleanup
  spoof, no new schema or override. Genuine DB/storage unavailability and
  reconciliation uncertainty remain conservative.
- STOP ingress memory latch independent of LAUNCH_GATE/LOCK/DB. If latched
  while waiting for LOCK before mutation, callback recheck refuses. If
  file publication already admitted, its original metadata/log completion
  may still occur; no physical rollback promised and no new mutation after
  observed STOP. If checkpoint fails after file creation, file remains an
  unattributed/orphan input, repeated same-name exclusive write refuses,
  no adoption or retry. Existing gate can delay STOP reconciliation (DB and
  filesystem I/O); no hard physical persistence/cancellation deadline,
  no exhaustive machine-wide deadlock claim.

## Qualification

Python 3.13.5 Linux cloud, private TMPDIR only, exact source Git blobs and
compile preflight. Existing NZ214 strict descriptor/audit guard unmodified
except selector/profile/count/footer for 10 new focused oracles; 13 expected
negative controls and actual descriptor positive. Actual anchored SQLite,
operator session/gate/STOP and engine functions, original ClassicProvenance
and Pairing fixtures; restored real is_stopped with isolated private latch
and marker (fixture reset only between independent scenarios, never runtime
reset); exact local validate_wind and NASA root/_snapshots/verified_snapshot
compiled from pinned sources into inert adapters, no effectful import.
Actual fake HTTP parser and pairing session, no server or socket. All
network/provider/credential/native/PC unavailable or denied; no CI/Codex/M130,
main, deployment, NZ250 or R3B delta.

C3-T01 four allowed idle config states and observed gate+LOCK order, empty
operator grant; ungranted budget/model refresh positive, no mission grant.
T02 three allowed attachment states, exact bytes/digest, exclusive duplicate,
aggregate and checked-byte refusal; T03 pure offline validator and invalid
input rejection. T04 memory latch, marker-only and ledger-only STOP deny all
three with DB/anchor/output unchanged. T05 classic/autonomous/SHADOW/other
operator activity and legacy running checkpoint deny with owner unchanged.
T06 target ACTIVE, waiting restrictions, grant modifications refused even
though their operator session acquired and finalized. T07 four actual
authorized-but-busy and unauthorized HTTP calls, no source read/target
workspace/metadata. T08 NASA absent library no creation, local exact
verified snapshot attachment, one session. T09 validation and checkpoint
error cleanup, orphan bytes retained, explicit duplicate refuses; no
activity/execution leak. T10 deterministic lock-held barrier, latch before
unlock, no mutation and separate persistence, second already-admitted file
effect with STOP completes metadata once then refuses new mutation.

Initial 10/10 PASS, 3.333s exit0, no unintended forbidden, 22/22 hashes;
added positive ungranted model/budget and checked-byte refusal subcases
(test-only, no product changes). Final exact 10/10 PASS, 10 bodies entered
once, 3.394s exit0, 0 FAIL/ERROR/SKIP, 22/22 hashes, 0 forbidden after the
13 expected guard controls, private directories empty. Not 20 distinct
tests or historical suites. Latch elapsed 42,904 ns in final synthetic
barrier only, persistence observed PERSISTENCE_RECORDED after unlock; no
bounded persistence or physical rollback guarantee. No post-final source edits.

### Final SHA-256 manifest, log hashes and first test SHA

```text
Python 3.13.5
5096e3a3307d8cbdd76049e04b1a3533a969070b42150a0fc28020b383702019  source/app.py
cdb3e9f6fa9606bf286f63ae7efd16914bd0eae37f2241809ac58421bb9b13d2  source/cle_budget.py
28672229c869fa8e70410037c69075ee39efa90695d66339240d14143cbe9568  source/data_engine.py
d93e8c900ac1ac44ae4a8ed1affb24201f96b13b50c01f867cd76254cb136c54  source/engine.py
528559f961b3bc3dee2ce740280598e31bced95f875c262d92a070df03605d2b  source/execution_authority.py
e97f29bf315d66c8fa2e1d6539c5923336c7e74acbe724c49fe1933ed350585f  source/http_routes.py
bc541f1010502e1a04fd625f0cf18572b15e2ba5c5e442219f0742dafa87cc46  source/identity.py
3ed32ae5eb84b6d775156d7ac2c4f2860bd6d9bd3787c0e69427dd06dba17c1a  source/model_family.py
c3dc211a1c11945a90fd6b66404a9d7a13c438a8a2a626cbb9bc4622e1729b5e  source/profile_guard.py
cf822c41f87abfb8518f86422d0f5aa27b7a5e286d8b8e1ea38060ee8628c572  source/research_tools.py
95eb51eed80f45a75366c8167a248ce6265b437e88e7f778930784c01d85e6e3  source/restricted_policy.py
ebd1d6873237d76ea59bd584fad1d9211ebc63704cf8130f15f09d42b22429ab  source/runner_nz252.py
05d05f87e4cc4febb391a8bc05315c5e6d3ce6a0fd6a242ecc2775581fefa44a  source/safe_artifacts.py
f90506262849ab034a79865ceef1704a750dddb4bdee69f549626a7241bf0608  source/secure_http.py
5ddbd139deee0669dab0a9f66c38046b5f2a5bf7b8d399471bcdf716b99e3411  source/security_control.py
ed80e3eee7be96c008d515c9e680fa36753ea20c7e74ef49e24ad386eac1b425  source/security_state.py
e38d2d286f2072bf2f259a377040135ae4128a148133d7edae6fc9b93dc7914b  source/stop_signal.py
b5493d64c0763b064b46a7bdcd4a85cb823f000b19fdbaead214b3b3d8f75741  source/storage_paths.py
e21599174f642a9c2577bf6bd981ed808490cd990ea16c0239383bc3acf8d74a  source/tests/test_classic_artifact_provenance.py
6fdff19887bfe2c97ecd6cee0ead5ec6926bd99cf76804ad8f4f350f3cc3de7c  source/tests/test_nz252_operator_mutations.py
9cbfbdb048e2ba9af0f1f5886b21fe42337cc9e7cf795452a46a07848e6ef726  source/tests/test_operator_pairing.py
bc26e3ee1e5570ab6dc1ded3a6069c6f1c0ae441cd479d0162837d9fea13e448  source/tests/test_stop_admission.py
987b3b9f00884c06fcaf682afa04e815669b448ca48fc0d97b305db692fad14a  run.log
676f0a64733b3953b543e1e02adf0d73d7b478c05bbb66430d24fdc87d669736  run-final.log
965e8de1e58320f6def669dfb6ed9057f1b11b08dd902e6bd3ffd845328be68a  source/tests/test_nz252_operator_mutations.py

```

Actual final log and hash verification:

```text
POSITIVE_PASS real descriptor open/exclusive/link/replace/unlink
NEGATIVE_PASS exterior descriptor exterior_dir_fd
NEGATIVE_PASS closed descriptor invalid_dir_fd
NEGATIVE_PASS traversal unsafe_component
NEGATIVE_PASS multi-component unsafe_component
NEGATIVE_PASS symlink symlink_leaf
NEGATIVE_PASS contextless relative write unbound_relative_open
NEGATIVE_PASS exterior rename exterior_namespace
NEGATIVE_PASS exterior link exterior_namespace
NEGATIVE_PASS exterior cleanup exterior_namespace
NEGATIVE_PASS synthetic socket audit socket.connect
NEGATIVE_PASS synthetic subprocess audit subprocess.Popen
NEGATIVE_PASS synthetic credential audit credential_path
NEGATIVE_PASS synthetic exterior sqlite audit sqlite_exterior
PREFLIGHT_EXPECTED_DENIALS 13 [('preflight', 'exterior_dir_fd'), ('preflight', 'invalid_dir_fd'), ('preflight', 'unsafe_component'), ('preflight', 'unsafe_component'), ('preflight', 'symlink_leaf'), ('preflight', 'unbound_relative_open'), ('preflight', 'exterior_namespace'), ('preflight', 'exterior_namespace'), ('preflight', 'exterior_namespace'), ('preflight', 'socket.connect'), ('preflight', 'subprocess.Popen'), ('preflight', 'credential_path'), ('preflight', 'sqlite_exterior')]
PYTHON 3.13.5 (main, Aug 10 2026, 12:06:59) [GCC 14.2.0]
COLLECTED 10
test_c3_t01_idle_config_status_and_order (test_nz252_operator_mutations.C3OperatorMutation.test_c3_t01_idle_config_status_and_order) ... ok
ORACLE test_c3_t01_idle_config_status_and_order PASS entered 1 denied 0 relative_write 0
test_c3_t02_idle_upload_bytes_exclusive_and_limits (test_nz252_operator_mutations.C3OperatorMutation.test_c3_t02_idle_upload_bytes_exclusive_and_limits) ... ok
ORACLE test_c3_t02_idle_upload_bytes_exclusive_and_limits PASS entered 1 denied 0 relative_write 3
test_c3_t03_offline_valid_edit_and_input_constraints (test_nz252_operator_mutations.C3OperatorMutation.test_c3_t03_offline_valid_edit_and_input_constraints) ... ok
ORACLE test_c3_t03_offline_valid_edit_and_input_constraints PASS entered 1 denied 0 relative_write 0
test_c3_t04_latch_marker_and_persistent_stop_refuse_zero_target_mutation (test_nz252_operator_mutations.C3OperatorMutation.test_c3_t04_latch_marker_and_persistent_stop_refuse_zero_target_mutation) ... ok
ORACLE test_c3_t04_latch_marker_and_persistent_stop_refuse_zero_target_mutation PASS entered 1 denied 0 relative_write 0
test_c3_t05_other_activity_and_legacy_running_checkpoint_deny (test_nz252_operator_mutations.C3OperatorMutation.test_c3_t05_other_activity_and_legacy_running_checkpoint_deny) ... ok
ORACLE test_c3_t05_other_activity_and_legacy_running_checkpoint_deny PASS entered 1 denied 0 relative_write 0
test_c3_t06_target_active_waiting_and_grant_change_unchanged (test_nz252_operator_mutations.C3OperatorMutation.test_c3_t06_target_active_waiting_and_grant_change_unchanged) ... ok
ORACLE test_c3_t06_target_active_waiting_and_grant_change_unchanged PASS entered 1 denied 0 relative_write 0
test_c3_t07_four_http_callers_busy_and_unauthenticated_no_effect (test_nz252_operator_mutations.C3OperatorMutation.test_c3_t07_four_http_callers_busy_and_unauthenticated_no_effect) ... ok
ORACLE test_c3_t07_four_http_callers_busy_and_unauthenticated_no_effect PASS entered 1 denied 0 relative_write 0
test_c3_t08_nasa_positive_exact_local_snapshot_single_operator_session (test_nz252_operator_mutations.C3OperatorMutation.test_c3_t08_nasa_positive_exact_local_snapshot_single_operator_session) ... ok
ORACLE test_c3_t08_nasa_positive_exact_local_snapshot_single_operator_session PASS entered 1 denied 0 relative_write 4
test_c3_t09_admitted_errors_release_owner_and_keep_orphan_unconfirmed (test_nz252_operator_mutations.C3OperatorMutation.test_c3_t09_admitted_errors_release_owner_and_keep_orphan_unconfirmed) ... ok
ORACLE test_c3_t09_admitted_errors_release_owner_and_keep_orphan_unconfirmed PASS entered 1 denied 0 relative_write 1
test_c3_t10_concurrent_stop_lock_order_and_inflight_no_rollback (test_nz252_operator_mutations.C3OperatorMutation.test_c3_t10_concurrent_stop_lock_order_and_inflight_no_rollback) ... C3_STOP_LATCH_NS 42904 persistence_after_lock_release PERSISTENCE_RECORDED
ok
ORACLE test_c3_t10_concurrent_stop_lock_order_and_inflight_no_rollback PASS entered 1 denied 0 relative_write 1

----------------------------------------------------------------------
Ran 10 tests in 3.394s

OK
METHODS 10 PASS 10 FAIL 0 ERROR 0 SKIP 0
BODIES_ENTERED 10 ['test_c3_t01_idle_config_status_and_order', 'test_c3_t02_idle_upload_bytes_exclusive_and_limits', 'test_c3_t03_offline_valid_edit_and_input_constraints', 'test_c3_t04_latch_marker_and_persistent_stop_refuse_zero_target_mutation', 'test_c3_t05_other_activity_and_legacy_running_checkpoint_deny', 'test_c3_t06_target_active_waiting_and_grant_change_unchanged', 'test_c3_t07_four_http_callers_busy_and_unauthenticated_no_effect', 'test_c3_t08_nasa_positive_exact_local_snapshot_single_operator_session', 'test_c3_t09_admitted_errors_release_owner_and_keep_orphan_unconfirmed', 'test_c3_t10_concurrent_stop_lock_order_and_inflight_no_rollback']
FORBIDDEN_AUDIT_ATTEMPTS 0 []
EXACT_CALL_CONTEXT_CLEARED True
PRIVATE_TMP_REMAINING 0
C3_SCOPED PASS
TEST_EXIT=0
source/app.py: OK
source/cle_budget.py: OK
source/data_engine.py: OK
source/engine.py: OK
source/execution_authority.py: OK
source/http_routes.py: OK
source/identity.py: OK
source/model_family.py: OK
source/profile_guard.py: OK
source/research_tools.py: OK
source/restricted_policy.py: OK
source/runner_nz252.py: OK
source/safe_artifacts.py: OK
source/secure_http.py: OK
source/security_control.py: OK
source/security_state.py: OK
source/stop_signal.py: OK
source/storage_paths.py: OK
source/tests/test_classic_artifact_provenance.py: OK
source/tests/test_nz252_operator_mutations.py: OK
source/tests/test_operator_pairing.py: OK
source/tests/test_stop_admission.py: OK
HASH_EXIT=0

```

### Exact ephemeral runner

Stage final inputs named above and run from source cwd, distinct owner-only
private TMPDIR, `env -i PATH=/usr/bin:/bin LC_ALL=C.UTF-8 HOME="$PRIVATE" TMPDIR="$PRIVATE" /usr/bin/python3 -I -S -B runner_nz252.py`.

```python
"""NZ214: one offline INT campaign, exact-call POSIX descriptor guard.

This is a trusted synthetic qualification harness, not a hostile-code sandbox.
Run only with the exact staged NZ174 files and an empty, private TMPDIR.
"""
import os
import sys
import stat
import unittest
import socket
import subprocess
from collections import Counter
from contextvars import ContextVar
from pathlib import Path
from urllib.parse import urlsplit, unquote
from importlib.abc import MetaPathFinder

NODE_PRELOAD = r"""
'use strict';
const Module = require('node:module');
const load = Module._load;
const built = process.getBuiltinModule.bind(process);
const allowed = new Set(['node:fs','node:vm','node:assert/strict']);
const main = process.argv[1];
const denied = [];
function refuse(kind) { denied.push(kind); throw Error('NZ214 denied '+kind); }
Module._load = function(request, parent, isMain) {
  if (!(allowed.has(request) || (isMain && request === main))) refuse('module');
  return load.apply(this, arguments);
};
process.getBuiltinModule = function(name) {
  if (!allowed.has(name)) refuse('builtin');
  return built(name);
};
globalThis.fetch = () => refuse('fetch');
process.on('exit', () => {
  console.error('NODE_FORBIDDEN_ATTEMPTS', denied.length, JSON.stringify(denied));
  if (denied.length) process.exitCode = 1;
});
"""

if sys.argv[1:] == ["--emit-node-guard"]:
    print(NODE_PRELOAD.strip())
    raise SystemExit(0)

work = Path.cwd().resolve()
private = Path(os.environ["TMPDIR"]).resolve(strict=True)
if not private.is_dir() or private.stat().st_uid != os.getuid() or private.stat().st_mode & 0o077:
    raise SystemExit("private TMPDIR required")
if private == work or private.is_relative_to(work) or work.is_relative_to(private):
    raise SystemExit("separate source and private fixture required")
sys.path.insert(0,str(work)); sys.path.insert(0,str(work/"tests"))
sys.dont_write_bytecode = True

DENIED_MODULES = frozenset({
    "credentials","cle_active_profile","learning_host","engineering_execution","intelligence_lab",
    "external_providers","capacity","tool_ecosystem","specialist_tools","semantic_memory","data_engine",
    "export_guard","gemini_api","research_tools","python_lab",
})
DENIED_PARTS = frozenset({"credentials.py",".env",".aws",".ssh"})
WRITE = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND
CLOEXEC = getattr(os,"O_CLOEXEC",0)
current = "preflight"
blocked = []
accepted = Counter()
permit = ContextVar("nz214_exact_open",default=None)
real_open = os.open


def deny(code):
    blocked.append((current,code))
    raise PermissionError("NZ214 denied "+code)


class DenyEffects(MetaPathFinder):
    def find_spec(self,fullname,path=None,target=None):
        if fullname.split(".")[0] in DENIED_MODULES:
            blocked.append((current,"import:"+fullname.split(".")[0]))
            raise ImportError("Forbidden effect module")


def safe_component(name):
    if (type(name) is not str or not name or name in (".","..") or "/" in name
            or "\\" in name or ":" in name or name.endswith((" ","."))
            or any(ord(c)<32 or 127<=ord(c)<=159 for c in name)
            or name in DENIED_PARTS):
        deny("unsafe_component")
    return name


def info_key(st):
    return st.st_dev,st.st_ino,stat.S_IFMT(st.st_mode)


def pinned_directory(fd):
    if type(fd) is not int or fd<0:
        deny("invalid_dir_fd")
    try:
        info=os.fstat(fd)
        named=os.readlink("/proc/self/fd/"+str(fd))
        p=Path(named)
        if not p.is_absolute() or ".." in p.parts or named.endswith(" (deleted)"):
            deny("unresolved_dir_fd")
        if not stat.S_ISDIR(info.st_mode) or p.resolve(strict=True)!=p:
            deny("not_pinned_directory")
        actual=p.lstat()
        if info_key(info)!=info_key(actual):
            deny("descriptor_identity")
        if any(part in DENIED_PARTS for part in p.parts):
            deny("credential_path")
        return p,info_key(info)
    except PermissionError:
        raise
    except (OSError,ValueError,TypeError):
        deny("invalid_dir_fd")


def child(path,fd):
    name=safe_component(os.fsdecode(path))
    parent,key=pinned_directory(fd)
    return parent/name,parent,key


def inspect_leaf(path):
    try:
        return path.lstat()
    except FileNotFoundError:
        return None


def inspect_child(path,fd,flags):
    target,parent,key=child(path,fd)
    leaf=inspect_leaf(target)
    inside=parent.is_relative_to(private)
    # _directory pins '/' then the existing ancestors of TMPDIR. No other
    # exterior relative access; this narrow read-only directory walk cannot
    # publish data or inspect an unrelated directory.
    ancestor=(private.is_relative_to(target)
              and private.is_relative_to(parent)
              and not flags & WRITE
              and flags & os.O_DIRECTORY and flags & os.O_NOFOLLOW
              and leaf is not None and stat.S_ISDIR(leaf.st_mode))
    if not inside and not ancestor:
        deny("exterior_dir_fd")
    if leaf is not None:
        if stat.S_ISLNK(leaf.st_mode):
            deny("symlink_leaf")
        if flags & WRITE and (not stat.S_ISREG(leaf.st_mode) or leaf.st_nlink!=1):
            deny("unsafe_write_leaf")
        if not (stat.S_ISDIR(leaf.st_mode) or stat.S_ISREG(leaf.st_mode)):
            deny("unsafe_open_leaf")
    return target,key


def guarded_open(path,flags,mode=0o777,*,dir_fd=None):
    if dir_fd is None:
        return real_open(path,flags,mode)
    name=os.fsdecode(path)
    target,key=inspect_child(name,dir_fd,flags)
    if permit.get() is not None:
        deny("nested_open_permit")
    claim={"name":name,"flags":flags & ~CLOEXEC,"fd":dir_fd,
           "target":target,"key":key,"consumed":False}
    token=permit.set(claim)
    try:
        # Keep the actual original dir_fd call, not a pathname substitute.
        result=real_open(path,flags,mode,dir_fd=dir_fd)
        if not claim["consumed"]:
            os.close(result)
            deny("missing_open_audit")
        return result
    finally:
        permit.reset(token)


def absolute_path(path,*,namespace=False):
    p=Path(os.fsdecode(path))
    if not p.is_absolute() or ".." in p.parts:
        deny("unbound_relative_path")
    if any(part in DENIED_PARTS for part in p.parts):
        deny("credential_path")
    if (p.parent.resolve()!=p.parent if namespace else p.resolve()!=p):
        deny("symlink_path")
    return p


def namespace_path(path,fd,op):
    if fd is None or fd==-1:
        target=absolute_path(path,namespace=True)
        parent=target.parent
    else:
        target,parent,_=child(path,fd)
    leaf=inspect_leaf(target)
    if not parent.is_relative_to(private):
        # The real artifact walk attempts mkdir on already existing ancestors
        # and handles EEXIST. Only that exact existing directory is admissible.
        if (op=="mkdir" and private.is_relative_to(target)
                and private.is_relative_to(parent) and leaf is not None
                and stat.S_ISDIR(leaf.st_mode)):
            return target
        deny("exterior_namespace")
    if leaf is not None and stat.S_ISLNK(leaf.st_mode) and op!="remove":
        deny("symlink_namespace")
    return target


def audit(event,args):
    if event=="sqlite3.connect":
        value=str(args[0]); name=unquote(urlsplit(value).path) if value.startswith("file:") else value
        p=absolute_path(name)
        if not p.is_relative_to(private):
            deny("sqlite_exterior")
    elif event.startswith("socket.") or event in {
            "subprocess.Popen","os.system","os.exec","os.posix_spawn","os.fork",
            "os.forkpty","ctypes.dlopen","os.startfile"}:
        deny(event)
    elif event=="open" and isinstance(args[0],(str,bytes,os.PathLike)):
        path,mode,flags=args
        n=os.fsdecode(path); flags=flags or 0
        claim=permit.get()
        if claim is not None:
            if (claim["consumed"] or n!=claim["name"] or flags & ~CLOEXEC!=claim["flags"]
                    or mode is not None):
                deny("open_permit_mismatch")
            target,key=inspect_child(n,claim["fd"],flags)
            if (target,key)!=(claim["target"],claim["key"]):
                deny("open_identity_drift")
            claim["consumed"]=True
            accepted[(current,"relative_write" if flags & WRITE else "relative_read")]+=1
        else:
            p=Path(n)
            if any(part in DENIED_PARTS for part in p.parts):
                deny("credential_path")
            if not p.is_absolute():
                deny("unbound_relative_open")
            if flags & WRITE:
                p=absolute_path(n)
                if not p.is_relative_to(private):
                    deny("exterior_write")
    elif event in ("os.mkdir","os.remove","os.rmdir"):
        fd=args[-1]
        op={"os.mkdir":"mkdir","os.remove":"remove","os.rmdir":"rmdir"}[event]
        namespace_path(args[0],fd,op)
        accepted[(current,event)]+=1
    elif event in ("os.rename","os.link"):
        src=namespace_path(args[0],args[2],event)
        dst=namespace_path(args[1],args[3],event)
        if event=="os.link":
            st=inspect_leaf(src)
            if st is None or not stat.S_ISREG(st.st_mode) or st.st_nlink!=1 or inspect_leaf(dst) is not None:
                deny("unsafe_link")
        accepted[(current,event)]+=1
    elif event=="os.symlink":
        # Negative control fixture is made BEFORE installing the hook. No
        # campaign symlink creation or arbitrary redirection is authorized.
        deny("symlink_creation")
    elif event in ("os.chmod","os.chown","os.truncate"):
        p=namespace_path(args[0],args[-1] if event!="os.truncate" else None,event)
        if not p.is_relative_to(private):
            deny("exterior_metadata")


# Prepare a private, harmless symlink-negative fixture before installing hooks.
probe=private/"nz214-guard-probe";probe.mkdir(mode=0o700)
(probe/"target").write_bytes(b"fixture")
(probe/"linked").symlink_to(probe/"target")

sys.meta_path.insert(0,DenyEffects())
sys.addaudithook(audit)
os.open=guarded_open


def expect_denial(name,call,code):
    before=len(blocked)
    try:
        call()
    except PermissionError as exc:
        if str(exc)!="NZ214 denied "+code:
            raise AssertionError("wrong denial "+name) from None
    else:
        raise AssertionError("negative control permitted "+name)
    if len(blocked)!=before+1 or permit.get() is not None:
        raise AssertionError("negative control count/context "+name)
    print("NEGATIVE_PASS",name,code,flush=True)


def preflight():
    fd=os.open(probe,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    exterior=os.open(work,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    closed=os.open(probe,os.O_RDONLY|os.O_DIRECTORY);os.close(closed)
    try:
        flags=os.O_WRONLY|os.O_CREAT|os.O_EXCL
        created=os.open("stage",flags,0o600,dir_fd=fd)
        try:
            os.write(created,b"preflight")
        finally:
            os.close(created)
        try:
            os.open("stage",flags,0o600,dir_fd=fd)
        except FileExistsError:
            pass
        else:
            raise AssertionError("exclusive original call was not preserved")
        assert permit.get() is None
        os.link("stage","published",src_dir_fd=fd,dst_dir_fd=fd,follow_symlinks=False)
        os.unlink("stage",dir_fd=fd)
        os.replace("published","renamed",src_dir_fd=fd,dst_dir_fd=fd)
        assert (probe/"renamed").read_bytes()==b"preflight"
        print("POSITIVE_PASS real descriptor open/exclusive/link/replace/unlink",flush=True)
        expect_denial("exterior descriptor",lambda:os.open("forbidden",flags,0o600,dir_fd=exterior),"exterior_dir_fd")
        expect_denial("closed descriptor",lambda:os.open("bad",flags,0o600,dir_fd=closed),"invalid_dir_fd")
        expect_denial("traversal",lambda:os.open("../escape",flags,0o600,dir_fd=fd),"unsafe_component")
        expect_denial("multi-component",lambda:os.open("a/b",flags,0o600,dir_fd=fd),"unsafe_component")
        expect_denial("symlink",lambda:os.open("linked",os.O_RDONLY,dir_fd=fd),"symlink_leaf")
        expect_denial("contextless relative write",lambda:real_open("bypass",flags,0o600,dir_fd=fd),"unbound_relative_open")
        expect_denial("exterior rename",lambda:os.replace("renamed","outside",src_dir_fd=fd,dst_dir_fd=exterior),"exterior_namespace")
        expect_denial("exterior link",lambda:os.link("renamed","outside",src_dir_fd=fd,dst_dir_fd=exterior),"exterior_namespace")
        expect_denial("exterior cleanup",lambda:os.unlink("outside",dir_fd=exterior),"exterior_namespace")
        expect_denial("synthetic socket audit",lambda:sys.audit("socket.connect",None,None),"socket.connect")
        expect_denial("synthetic subprocess audit",lambda:sys.audit("subprocess.Popen",None,None,None,None),"subprocess.Popen")
        expect_denial("synthetic credential audit",lambda:sys.audit("open",str(probe/".env"),None,0),"credential_path")
        expect_denial("synthetic exterior sqlite audit",lambda:sys.audit("sqlite3.connect",str(work/"outside.sqlite")),"sqlite_exterior")
        assert not (work/"forbidden").exists() and not (work/"outside").exists()
        assert (probe/"target").read_bytes()==b"fixture"
    finally:
        os.close(fd);os.close(exterior)
        for p in (probe/"renamed",probe/"linked",probe/"target"):
            p.unlink(missing_ok=True)
        probe.rmdir()
    assert permit.get() is None and not probe.exists()
    print("PREFLIGHT_EXPECTED_DENIALS",len(blocked),blocked,flush=True)


try:
    preflight()
except BaseException:
    print("PREFLIGHT_FAILED",len(blocked),blocked,flush=True)
    raise
blocked.clear()
current="import_and_collect"
import test_nz252_operator_mutations as test
entered=[]


def profile(frame,event,arg):
    if (event=="call" and frame.f_code.co_filename==str(work/"tests/test_nz252_operator_mutations.py")
            and frame.f_code.co_name.startswith("test_c3_")):
        entered.append(frame.f_code.co_name)


class PerOracle(unittest.TextTestResult):
    def startTest(self,test):
        global current
        current=test._testMethodName
        super().startTest(test)
    def stopTest(self,test):
        global current
        name=test._testMethodName
        status=("ERROR" if any(t is test for t,_ in self.errors) else
                "FAIL" if any(t is test for t,_ in self.failures) else
                "SKIP" if any(t is test for t,_ in self.skipped) else "PASS")
        print("ORACLE",name,status,"entered",entered.count(name),
              "denied",sum(1 for n,_ in blocked if n==name),
              "relative_write",accepted[(name,"relative_write")],flush=True)
        current="between_oracles"
        super().stopTest(test)


suite=unittest.defaultTestLoader.loadTestsFromTestCase(test.C3OperatorMutation)
print("PYTHON",sys.version.replace("\n"," "),flush=True)
print("COLLECTED",suite.countTestCases(),flush=True)
if suite.countTestCases()!=10 or blocked:
    raise SystemExit("pre-campaign collection/guard mismatch")
sys.setprofile(profile)
try:
    result=unittest.TextTestRunner(verbosity=2,resultclass=PerOracle).run(suite)
finally:
    sys.setprofile(None)
    os.open=real_open
print("METHODS",result.testsRun,"PASS",result.testsRun-len(result.failures)-len(result.errors)-len(result.skipped),
      "FAIL",len(result.failures),"ERROR",len(result.errors),"SKIP",len(result.skipped))
print("BODIES_ENTERED",len(entered),entered)
print("FORBIDDEN_AUDIT_ATTEMPTS",len(blocked),blocked)
print("EXACT_CALL_CONTEXT_CLEARED",permit.get() is None)
print("PRIVATE_TMP_REMAINING",len(list(private.iterdir())))
print("C3_SCOPED", "PASS" if result.wasSuccessful() and not blocked else "NOT_QUALIFIED")
raise SystemExit(0 if result.wasSuccessful() and len(entered)==10 and len(set(entered))==10
                 and not blocked and not result.skipped and permit.get() is None
                 and not list(private.iterdir()) else 1)
```

Learning OFF · Restricted · Free-only. Candidate-only; review pending.
