# NZ-100 Windows host capture review

Candidate candidate/nz100-pf02-host-capture on 4dfe24d192bc0eae4f126349773889c5482b63d0.
SYNTHETIC_ONLY / HOLD_NATIVE. NZ-097 cleanup remains unknown. No retry.
Learning OFF, Restricted, Free-only.

## Change and review

Implements the NZ-095 constraints recorded in [NZ-098](nz098-pf02-staging-probe.md).
Only capture(port, stdin) is intended for future use. It checks immutable ASCII
bytes against the NZ-098 length and SHA-256 before dispatch. The private test
seam substitutes a synthetic pin and clock. There is no process implementation.

A trusted fresh port must independently enforce identity, one-shot ownership,
nonblocking concurrent pipe servicing and the absolute monotonic deadlines.
Work ends at +45 s, stop and timeout drain at +55 s, release at +60 s.
A partial start must remain under port control. Release must dispose of all
owned resources once, even on failure. No stop by PID or distro. A blocked
adapter cannot be preempted by this loop. Session and PID are port reports.
Timestamps are host monotonic seconds. No physical cleanup qualification.

Exit can precede either EOF. Preserve streams independently, including warnings.
At most 8192 bytes retained across both, with one extra byte inspected solely
to detect overflow. Overflow stops collection, so hashes cover retained prefixes.
Missing exit is None. Missing EOF or exit leaves cleanup unconfirmed even after
release. CAPTURED describes transport only. Future consumers must separately
validate markers, JSON and counters under NZ-098. No admission follows.

## Validation

Windows Python 3.13.3, isolated fake-only suite. CMD from candidate root

```bat
set "RSA_DATA=%TEMP%\nz100-%RANDOM%-%RANDOM%"
python -I -S -B -c "import sys; sys.stderr=sys.stdout; sys.path.insert(0,'.'); import unittest; unittest.main(module=None,argv=['unittest','discover','-s','tests','-p','test_wsl_pf02_probe_capture.py','-v'])"
```

Full final suite log and SHA-256 of Git blobs (LF)

```text
test_cleanup_uncertain_never_retried (test_wsl_pf02_probe_capture.Tests.test_cleanup_uncertain_never_retried) ... ok
test_interleaved_binary_and_exit_before_eof (test_wsl_pf02_probe_capture.Tests.test_interleaved_binary_and_exit_before_eof) ... ok
test_missing_exit_eof_or_output (test_wsl_pf02_probe_capture.Tests.test_missing_exit_eof_or_output) ... ok
test_no_stop_without_identity (test_wsl_pf02_probe_capture.Tests.test_no_stop_without_identity) ... ok
test_pin_before_dispatch (test_wsl_pf02_probe_capture.Tests.test_pin_before_dispatch) ... ok
test_shared_limit (test_wsl_pf02_probe_capture.Tests.test_shared_limit) ... ok
test_warning_stderr_only_and_nonzero (test_wsl_pf02_probe_capture.Tests.test_warning_stderr_only_and_nonzero) ... ok
test_work_timeout_then_reserved_drain (test_wsl_pf02_probe_capture.Tests.test_work_timeout_then_reserved_drain) ... ok

----------------------------------------------------------------------
Ran 8 tests in 0.002s

OK
EXIT=0
tools/wsl_pf02_probe_capture.py f35e22705fa458ce6899cd4b535a945455abe66fc8c7820a25a39e83dfac8a14
tests/test_wsl_pf02_probe_capture.py c8eef13d923e38ae178082b7e509a28eda63554a835bb496fa4e434cd5138b0d
```

Next review should verify the fixed vector and pin, reject deadline resets,
confirm single release and require both EOFs plus exit. Any future physical
adapter trial requires separate authorization. No process trial, WSL, product,
fixture execution, CI or provider call in this campaign.
