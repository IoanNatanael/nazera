# NZ136 classic uncertainty

HOLD_TEST_SETUP. Candidate only, parent 979c70d17f2f514d8736fcb26a3053aa4795f129.
Branch candidate/nz136-classic-uncertainty. No runtime qualification.

## Change and limits

NZ134-F01 rejects either uncertain operand even when both match. Recursive
snapshots call that comparison before cache lookup. Preparation rejects
uncertain targets. Terminal reload converts uncertainty to the existing
uncertain outcome. Selection checks the running persisted task and proposed
done task separately through check_classic_sources before its empty-source
return, including each dependency closure through snapshots. No new ledger
state, authority, retry path or attempt to clear uncertainty. Historical
receipts remain stored. Checks cover observed checkpoints only.

NZ134-F02 LOW remains open. A low-level root without dependencies binds
the exact historical prompt digest when supplied and an empty source list.
That witness cannot establish context freshness or correspondence to a
modified mission goal. No route expansion. R1 aggregate excluded.

## Single offline Windows campaign log

Python 3.13.3 AMD64 -IB, temporary isolated staging, RSA_DATA and fixture
database target. NZ132 document POST SHA256 manifest verified against all
23 parent blobs including secure_http.py. Twenty unchanged inputs plus the
three replacements below. Original test prefix byte-identical including
13 stubs, B01-B18 and C01-C06. Initial runner extraction used the wrong
Markdown fence and failed compilation before any runner launch. Corrected
extraction, 24/24 compiled. NZ132 audit unchanged, extended profiler to D
and count to 27, added exit logging and fixture preflight before suite.
D01 targets stale and current consumption plus transitive dependencies,
D02 callback drift, D03 proposed and persisted selection without redispatch.

    parent hashes verified 23
    test module, H07-A helper and secure_http imports OK
    discovered classic methods 27
    runner.py:37 probe.setUp()
    tests/test_classic_artifact_provenance.py:66 save(admit=True)
    engine.py:34 save -> engine.py:26 conn
    security_state.py:161 sqlite3.connect(path.as_uri() + mode, uri=True, ...)
    runner.py:27 audit
    PermissionError: Forbidden real effect: sqlite3.connect
    Bodies 0 blocked ['sqlite3.connect']
    exit 1 post equal True

Fixture stopped before workspace creation, autonomous engine and router
probes. No test verdicts. No retry, WSL, provider, network test, native
run or CI requested. Likely Windows file URI conversion in the audit
(urlsplit path retains the slash before the drive). No guard bypass.

Pre and post SHA256 identical for all 24 inputs. Remaining 20 hashes
are the unchanged NZ132 POST entries in nz132-classic-current-dependencies.md.

    3a236e921ba5032ebaf11775262ffae903ffdea6f252a6a745bd38171b47be5d engine.py
    c4262d2f8f5c2a5095395c7f8aa42a0f3570a832e4c40804112062cbcc7a931a execution_authority.py
    312358796d3c006c1f5cdc240882374fd7e4aa2766d72bad9a933c9951c59d21 tests/test_classic_artifact_provenance.py
    1aa4bb6c4b90a43d04786743a40bd7331d6e6c35a891f60f9fe6a04915c916f7 temporary runner.py

Next mandate should qualify the offline harness including SQLite URI
containment and Windows directory pinning under the audit. Require fixture
completion, 27 distinct bodies passing, zero skips or forbidden attempts
and identical pre/post hashes. Keep aggregate R1 separate.
