"""Fixed, guarded offline delivery-fixture supervisor (NZ712/713).

Run from a separate exact, read-only staged checkout:
  python -I -S -B tests/run_selected_delivery_guarded.py [software|research|pump|all]
Default: software + research + the ten qualified pump selectors. The caller
must verify the checkout and prepare immutable tracked source files; this
runner never chmods, repins, downloads, starts NAZERA, or relaxes product gates.
Each selector runs once in a fresh nonroot private child. The Python audit
hook is a cooperating fixture control, not an OS sandbox or live qualification.
"""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
SOFTWARE = (
    'test_selected_software_delivery.SelectedSoftwareTests.test_01_actual_ready_claim_narrow_grant',
    'test_selected_software_delivery.SelectedSoftwareTests.test_02_wrong_scope_policy_and_source',
    'test_selected_software_delivery.SelectedSoftwareTests.test_03_stale_draft_and_c_orphan',
    'test_selected_software_delivery.SelectedSoftwareTests.test_04_no_dispatch_and_exact_register_grant',
    'test_selected_software_delivery.SelectedSoftwareTests.test_05_stop_before_claim',
    'test_selected_software_delivery.SelectedSoftwareTests.test_06_consumption_loss_poison',
    'test_selected_software_delivery.SelectedSoftwareTests.test_07_anchor_loss_after_publication',
    'test_selected_software_delivery.SelectedSoftwareTests.test_08_actual_commit_readback_loss',
    'test_selected_software_delivery.SelectedSoftwareTests.test_b01_actual_full',
    'test_selected_software_delivery.SelectedSoftwareTests.test_b02_wrong_pins_and_old_claim',
    'test_selected_software_delivery.SelectedSoftwareTests.test_b03_stop',
    'test_selected_software_delivery.SelectedSoftwareTests.test_b04_consume_loss',
    'test_selected_software_delivery.SelectedSoftwareTests.test_b05_reviewed_bytes_vectors',
    'test_selected_software_delivery.SelectedSoftwareTests.test_b06_stop_mid_artifact',
    'test_selected_software_delivery.SelectedSoftwareTests.test_b07_collision_denied',
    'test_selected_software_delivery.SelectedSoftwareTests.test_b08_tamper_before_finalization',
    'test_selected_software_delivery.SelectedSoftwareTests.test_b09_wrong_action_and_scope',
    'test_selected_software_delivery.SelectedSoftwareTests.test_b10_anchor_ack_loss',
    'test_selected_software_delivery.SelectedSoftwareTests.test_b11_terminal_readback_loss',
)

RESEARCH = (
    'test_selected_research_delivery.SelectedResearchTests.test_01_actual_ready_claim_narrow_grant',
    'test_selected_research_delivery.SelectedResearchTests.test_02_wrong_scope_policy_and_source',
    'test_selected_research_delivery.SelectedResearchTests.test_03_stale_draft_and_c_orphan',
    'test_selected_research_delivery.SelectedResearchTests.test_04_no_dispatch_and_exact_register_grant',
    'test_selected_research_delivery.SelectedResearchTests.test_05_stop_before_claim',
    'test_selected_research_delivery.SelectedResearchTests.test_06_consumption_loss_poison',
    'test_selected_research_delivery.SelectedResearchTests.test_07_anchor_loss_after_publication',
    'test_selected_research_delivery.SelectedResearchTests.test_08_actual_commit_readback_loss',
    'test_selected_research_delivery.SelectedResearchTests.test_11_wrong_category_and_unclassified_routes',
    'test_selected_research_delivery.SelectedResearchTests.test_b01_actual_full',
    'test_selected_research_delivery.SelectedResearchTests.test_b02_wrong_pins_and_old_claim',
    'test_selected_research_delivery.SelectedResearchTests.test_b03_stop',
    'test_selected_research_delivery.SelectedResearchTests.test_b04_consume_loss',
    'test_selected_research_delivery.SelectedResearchTests.test_b05_parser_mismatch',
    'test_selected_research_delivery.SelectedResearchTests.test_b06_stop_mid_artifact',
    'test_selected_research_delivery.SelectedResearchTests.test_b07_collision_denied',
    'test_selected_research_delivery.SelectedResearchTests.test_b08_tamper_before_finalization',
    'test_selected_research_delivery.SelectedResearchTests.test_b09_wrong_action_and_scope',
    'test_selected_research_delivery.SelectedResearchTests.test_b10_anchor_ack_loss',
    'test_selected_research_delivery.SelectedResearchTests.test_b11_terminal_readback_loss',
    'test_selected_research_delivery.SelectedResearchTests.test_b12_old_claim_not_adopted',
    'test_selected_research_delivery.SelectedResearchTests.test_b13_exact_envelope_rejects_unknown',
    'test_selected_research_delivery.SelectedResearchTests.test_b14_extra_file_denied',
    'test_selected_research_delivery.SelectedResearchTests.test_b15_same_bytes_inode_tamper',
    'test_selected_research_delivery.SelectedResearchTests.test_b16_stop_before_reserve',
    'test_selected_research_delivery.SelectedResearchTests.test_b17_stop_after_sealed_readback',
)

PUMP = (
    'test_selected_pump_delivery.SelectedPumpTests.test_b01_actual_full',
    'test_selected_pump_delivery.SelectedPumpTests.test_b02_wrong_scope_and_no_claim_only',
    'test_selected_pump_delivery.SelectedPumpTests.test_b03_stop',
    'test_selected_pump_delivery.SelectedPumpTests.test_b04_consume_loss',
    'test_selected_pump_delivery.SelectedPumpTests.test_b05_stop_mid_capture',
    'test_selected_pump_delivery.SelectedPumpTests.test_b06_wrong_args',
    'test_selected_pump_delivery.SelectedPumpTests.test_b07_tamper_after_capture',
    'test_selected_pump_delivery.SelectedPumpTests.test_b08_foreign_mixed_before_effect',
    'test_selected_pump_delivery.SelectedPumpTests.test_b09_stale_independent_pair',
    'test_selected_pump_delivery.SelectedPumpBTests.test_b01_actual_full',
)

SELECTORS = {'software': SOFTWARE, 'research': RESEARCH, 'pump': PUMP}
ALL = SOFTWARE + RESEARCH + PUMP
REQUIRED = {
    'software': ('software_csv_validator.py', 'tests/test_software_csv_validator.py',
                 'docs/examples/software-csv-validator/README.md'),
    'research': ('research_tools.py', 'autonomous_engine.py',
                 'docs/examples/nz479-research-demo/fixture-response.json',
                 'docs/examples/nz479-research-demo/verification.json'),
    'pump': ('pump_curve.py', 'docs/examples/nz533-pump-engineering/pump_curve.py'),
}
# Independent fixed reviewed-byte prerequisites from the existing B oracles.
# Do not repin on failure. autonomous_engine has an identity fence, not a
# separate historical content pin; exact checkout verification is mandatory.
PINNED_BYTES = {
    'software_csv_validator.py': (5653, '4b2b5798be45b379679009491395737a2803233b0422a630f181155fed3400ae'),
    'tests/test_software_csv_validator.py': (6428, '406f82bee5f3714567d36d6312c76b491eade1b429d81b342127e614128cc5c4'),
    'docs/examples/software-csv-validator/README.md': (2130, '934df951cc6b3385eb83ed1bbf3a77053d5d5c5e34f49f810840195c5afbb73c'),
    'research_tools.py': (11895, '73fb0a293203922a611a8fbe2ac35561316c84bac5a9c2b45a677ba1c13e2ca5'),
    'docs/examples/nz479-research-demo/fixture-response.json': (599, '3eade0e0637a899de7aed0cffbcff14488c7570b6c3f4e2264de30383076bf8b'),
    'docs/examples/nz479-research-demo/verification.json': (4323, '5cc8186e4d147b26b72e955275974bb4ab710977a503593377af1611a0ffce1f'),
    'pump_curve.py': (11047, 'cca14c9f0e9d1ff2329eca117478fdb4958adacd6cc5a5f9119a73861c0de742'),
    'docs/examples/nz533-pump-engineering/pump_curve.py': (11047, 'cca14c9f0e9d1ff2329eca117478fdb4958adacd6cc5a5f9119a73861c0de742'),
}
FORBIDDEN = {'credentials', 'gemini_api', 'external_providers', 'python_lab',
             'ollama', 'openai', 'anthropic'}
ENV = {'HOME', 'TMPDIR', 'RSA_DATA', 'LC_ALL', 'NAZERA_SESSION_POLICY'}


def require(ok, reason):
    if not ok:
        raise RuntimeError('HOLD: '+reason)


def signature(info):
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns, info.st_mode


def preflight(lanes):
    require(ROOT.stat().st_uid == os.geteuid() and not ROOT.stat().st_mode & 0o077,
            'use a fresh private staged checkout, not the user checkout')
    for lane in lanes:
        for name in REQUIRED[lane]:
            p = ROOT / name
            info = p.lstat()
            require(p.resolve(strict=True) == p and stat.S_ISREG(info.st_mode)
                    and info.st_nlink == 1 and not info.st_mode & 0o222,
                    'stage exact read-only source: '+name)
            if name in PINNED_BYTES:
                size, digest = PINNED_BYTES[name]
                require(info.st_size == size, 'reviewed source size mismatch: '+name)
                with p.open('rb') as f:
                    data = f.read(size+1)
                require(len(data) == size and hashlib.sha256(data).hexdigest() == digest
                        and signature(p.lstat()) == signature(info), 'reviewed source proof mismatch: '+name)
    # Product recipes independently verify their reviewed bytes and identities.
    require(len(ALL) == 55 and len(set(ALL)) == 55, 'selector inventory')


def child(selector):
    require(selector in ALL, 'unknown selector')
    require(os.umask(0o077) == 0o077, 'umask')
    require(set(os.environ) == ENV and os.environ['NAZERA_SESSION_POLICY'] == 'restricted',
            'child environment')
    base = Path(os.environ['HOME']).parent
    require(base.parent == Path('/tmp') and base.name.startswith('nz712-delivery-')
            and base.resolve(strict=True) == base and base.stat().st_uid == os.geteuid()
            and not base.stat().st_mode & 0o077, 'private fixture root')
    for key in ('HOME', 'TMPDIR', 'RSA_DATA'):
        p = Path(os.environ[key])
        require(p.parent == base and p.resolve(strict=True) == p and p.is_dir()
                and p.stat().st_uid == os.geteuid() and not p.stat().st_mode & 0o077,
                'private fixture directory')
    lane = next(name for name, names in SELECTORS.items() if selector in names)
    preflight((lane,))
    denied = []

    def reject(label):
        denied.append(label)
        raise PermissionError('offline delivery fixture')

    def guard(event, args):
        if ((event == 'import' and args and args[0].split('.', 1)[0] in FORBIDDEN)
                or event.startswith('socket.') or event in {'subprocess.Popen', 'os.system',
                'os.posix_spawn', 'os.spawn', 'os.exec', 'os.startfile', 'webbrowser.open',
                'urllib.Request', 'os.fork', 'os.forkpty'}):
            reject(event)
        if event == 'sqlite3.connect':
            raw = os.fsdecode(args[0])
            if raw != ':memory:':
                parsed = urlsplit(raw)
                if parsed.scheme not in {'', 'file'} or parsed.netloc:
                    reject('outside fixture SQLite')
                p = Path(unquote(parsed.path)).resolve()
                if not p.is_relative_to(base) or p.name != 'studio.sqlite':
                    reject('outside fixture SQLite')
        if event == 'open' and isinstance(args[0], (str, bytes)) and isinstance(args[2], int):
            raw = Path(os.fsdecode(args[0]))
            # Safe-artifact code legitimately uses fd-relative open. Python's
            # open audit does not expose dir_fd, so do not claim kernel isolation.
            if raw.is_absolute():
                p = raw.resolve()
                if args[2] & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND):
                    if not p.is_relative_to(base):
                        reject('outside fixture absolute write')
                elif any(p.is_relative_to(protected) for protected in
                         (Path('/home/agent'), Path('/root'), Path('/workspace/shared'))):
                    reject('outside fixture private read')
            elif '..' in raw.parts:
                reject('parent traversal open')

    sys.addaudithook(guard)
    sys.path[:0] = [str(ROOT), str(ROOT / 'tests')]
    suite = unittest.defaultTestLoader.loadTestsFromName(selector)
    require(suite.countTestCases() == 1, 'exact selector')
    result = unittest.TextTestRunner(verbosity=2, failfast=True).run(suite)
    print('AUDIT_DENIALS', len(denied), flush=True)
    require(not denied and result.testsRun == 1 and not result.skipped, 'audit or test count')
    return 0 if result.wasSuccessful() else 1


def run_one(selector):
    with tempfile.TemporaryDirectory(prefix='nz712-delivery-', dir='/tmp') as td:
        base = Path(td)
        for name in ('home', 'temp', 'profile'):
            (base / name).mkdir(mode=0o700)
        env = {'HOME': str(base / 'home'), 'TMPDIR': str(base / 'temp'),
               'RSA_DATA': str(base / 'profile'), 'LC_ALL': 'C.UTF-8',
               'NAZERA_SESSION_POLICY': 'restricted'}
        try:
            result = subprocess.run([sys.executable, '-I', '-S', '-B', str(Path(__file__).resolve()),
                                     '--child', selector], cwd=ROOT, env=env,
                                    timeout=90, text=True, capture_output=True)
            return selector, result.returncode == 0, result.stdout + result.stderr
        except subprocess.TimeoutExpired:
            return selector, False, 'HOLD: timeout; no retry\n'


def main():
    require(os.name == 'posix' and os.geteuid() != 0 and sys.flags.isolated
            and sys.flags.no_site and sys.flags.dont_write_bytecode, 'use nonroot -I -S -B')
    if len(sys.argv) == 3 and sys.argv[1] == '--child':
        return child(sys.argv[2])
    require(len(sys.argv) in (1, 2), 'usage')
    mode = sys.argv[1] if len(sys.argv) == 2 else 'all'
    require(mode in ('all', *SELECTORS), 'unknown lane')
    lanes = tuple(SELECTORS) if mode == 'all' else (mode,)
    preflight(lanes)
    os.umask(0o077)
    chosen = tuple(selector for lane in lanes for selector in SELECTORS[lane])
    failed = []
    with ThreadPoolExecutor(max_workers=4) as pool:
        for selector, passed, log in pool.map(run_one, chosen):
            print('SELECTOR', selector, 'PASS' if passed else 'HOLD_OR_FAIL', flush=True)
            print(log, end='', flush=True)
            if not passed:
                failed.append(selector)
    print('TOTAL', len(chosen)-len(failed), '/', len(chosen), 'PASS', flush=True)
    if failed:
        print('FAILED', *failed, sep='\n')
    return int(bool(failed))


if __name__ == '__main__':
    raise SystemExit(main())
