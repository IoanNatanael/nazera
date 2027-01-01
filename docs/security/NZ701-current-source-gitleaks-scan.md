# NZ701 — Branch-only static credential scan (public source snapshot)

## Observed scope and result

The exact public source snapshot (not Git history or a running application) was
staged and independently verified at commit
`559ca0167790ba94305cab4e9b4543b35d1320f7` and tree
`fa0c59d95271b2bf790ba38aa488ec9c0146bb96` (900 regular files, 12,981,477
bytes). This scan reads only that extracted snapshot.

Pinned Gitleaks 8.30.1 binary digest (SHA-256):

`88f91962aa2f93ac6ab281d553b9e125f5197bbbce38f9f2437f7299c32e5509`

The scanner ran with an empty environment apart from private HOME and locale,
default rules, no allow-comment exceptions, no symlink following or archive
traversal, 1 MB per-file maximum, 45-second timeout, 100% redaction, in a
separate private output directory. No source file exceeded the per-file limit.
No network call, provider verification, history scan, or real credential was
used. Gitleaks reported about 12,943,925 bytes scanned in 675 ms; exit 1, six
redacted detections of rule `generic-api-key` in five files.

## Source-context triage (no detected values copied)

| Source at this exact snapshot | Line(s) | Context |
|---|---:|---|
| `docs/security/nz217-artifact-identity.md` | 530, 584 | 64-hex digest fields in historical SHA-256 source inventory |
| `docs/security/nz220-public-read-liveness.md` | 359 | 64-hex digest field in historical SHA-256 inventory |
| `docs/security/nz242-final-integrated-qualification.md` | 433 | 64-hex digest field in historical manifest inventory |
| `docs/security/nz155-r2-input-corrections.md` | 30 | 40-hex file blob identity in historical Git source inventory |
| `tests/test_classic_artifact_provenance.py` | 415 | Fixed synthetic feedback marker in `test_c03_public_projection_no_internal_feedback_or_arbitrary_output`; same literal injected as test data and asserted absent from exported public projection |

These contexts support artifact-digest and synthetic-marker classifications.
The old digest values were not re-derived from their historical objects in
this scan. No actual credential was confirmed. Raw findings are not copied
into the repository and no scanner rules or allowlists were weakened.
A positive scan signal is not proof of an exposed credential and a negative
classification is not an external validation of a credential. The scan is
not proof that the repository or Git history contains no other secrets.

Static evidence only; Restricted, Free-only, Learning OFF, Capture OFF and
all native/runtime HOLD gates remain unchanged.
