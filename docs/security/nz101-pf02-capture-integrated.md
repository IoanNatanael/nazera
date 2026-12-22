# NZ-101 Windows transport evidence

Branch candidate/nz101-pf02-capture-integrated
on 0acb66dcb00f4548f4b2a5077dd67078ec7a467a.
Imported dd3726ed55a5f84ea005f46e6ef58dd606efb94f.
The NZ-100 note and eight tests are historical and unchanged.
Only the public input length and digest changed in the capture module.
NZ-099 build_script() returned 19766 bytes with SHA-256
9f73c62994ba39dfc0ed27434bc0d4bdf68cd4d50a7b6d6bccbc131754972890.
No staging, contract or authority changes.

## One campaign

Windows CPython 3.13.3 -I -S -B, temporary RSA_DATA, NZ101_LOCAL=1.
unittest ran all methods in test_wsl_pf02_staging_probe (12 synthetic),
test_wsl_pf02_probe_capture (8 fake including work timeout, reserved drain,
shared overflow, missing EOF or exit and uncertain cleanup), then
test_wsl_pf02_probe_capture_windows (test_local_child and test_pin).
22 passed in 1.080 s, no skips or retries. Pin dispatch was mocked.
Only the private synthetic seam reached a physical child. The model argv
is metadata. The child ran fixed inline Python, read marker and text
through EOF and had no file, network or subprocess operations in its payload.

Session nz101-local, PID 29388, monotonic 297654.2421715 to 297654.3406632.
SHA-256 of verified executable and actual transport bytes

~~~text
python.exe d87063e5597f257004c731b66c59c56c91038861c6877b1a3dca6b8c4e919125
stdin 1513 2843e54c8519ade01fbdaebbe2b85fc9c8a8e56e41edb622e7d7fec3f10a9459
stdout 16 3ffc082266ad38dc55b5f31252a851f71f2e4f4e779a3a2bccaf4189923662d2
stderr 12 2a6a9ada955cdc0cf854cbc4d23aa35ce50352460bef78c35fc2161a94586f5a
~~~

Input chunks at most 1024 bytes, stdin closed. Exact binary stdout
NZ101 accepted\x00\n and stderr diagnostic\xff\n, both EOFs, exit 7.
Expected model HOLD due to stderr and exit. No fault or stop.
Cleanup confirmed by bounded wait, cached exit, closed process handle
and all three closed pipe objects. Forced termination was not exercised.
Synchronous Windows process creation cannot be preempted by this fixture.
This is a fixed local test, without sandbox qualification.

## Git blob SHA-256 before and after integration

~~~text
capture before f35e22705fa458ce6899cd4b535a945455abe66fc8c7820a25a39e83dfac8a14
capture after  8ac8e8a2faa51f6d79f77442942fcf3d8b3383ac64cb11584ba0f940179c9643
NZ100 tests both c8eef13d923e38ae178082b7e509a28eda63554a835bb496fa4e434cd5138b0d
NZ100 note both baae69af47722bca3a56d215eede37da58e22247dc0c58c89cc529d34e37111b
Windows fixture 4c26bcfb31060f64062bb4a4e37f1a35ae2236d825623cc61232baedc902e0be
~~~

Root trust UNQUALIFIED. Native admission HOLD. NZ-097 cleanup UNKNOWN.
Learning OFF, Restricted, Free-only. No WSL authorization or retry.
Next review should independently confirm the five-file diff, two pin
edits and cleanup evidence without launching a process.
