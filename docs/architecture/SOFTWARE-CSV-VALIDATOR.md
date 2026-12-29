# Trusted CSV validator — actual pure-core qualification

**GO_TRUSTED_CSV_PURE_CORE / CLI_EXECUTION_NOT_RUN / SELECTED_RUNTIME_HOLD.**
Exact product base b8678a70c47811efdb5fbaaec58626f49a51ea04.
Learning OFF · Restricted · Free-only · Decision2 OFF.

## Contract and scope

Implements the fixed syntax and independent literal V01–V14 vectors in
`docs/architecture/NZ515-SELECTED-SOFTWARE-DELIVERY.md`, §3, exact Git blob
98184fadc2f78a84698eb482e8bedd23b7dfbf2c. This is repository-owned trusted
software, not output from a model or a selected NAZENT mission. No new
capability, project policy, grant, engine, schema, DB, route, or UI.

`software_csv_validator.validate_csv_bytes(raw)` accepts exactly bytes
(not bytearray, subclasses, str or coerced input). It returns frozen slotted
`Valid(row_count)` with status VALID or `Invalid(Reason)` with status
INVALID. No reflected input, row contents, path or retained data. No I/O,
caller callbacks, regex dependency, arbitrary parsing, inference or
authority. Bounds enforced before parsing, no numeric conversion needed.

Exact ASCII header `item_id,quantity\n`, final LF mandatory, max 4096
bytes, 1–32 data rows, exactly two comma-separated fields per row.
IDs start A–Z and continue A–Z/0–9/underscore, 1–16 characters, unique.
Quantities ASCII decimal 0..9999, no leading zero except 0. No normalization
or alternate CSV dialect: CR, NUL, BOM, quotes/escape, whitespace (except
LF) and ASCII control characters/DEL refused. Blank lines count as rows
and fail field count rather than being dropped.

Fixed first-error priority:
1. INPUT_TYPE (non-exact bytes).
2. SIZE (>4096, including if also malformed).
3. ENCODING (any non-ASCII byte; includes BOM).
4. FRAMING (missing final LF, ASCII control except LF, DEL, space, single
   or double quote or backslash anywhere; no trimming).
5. HEADER, then ROW_COUNT.
6. In input row order: FIELD_COUNT, ITEM_ID, QUANTITY, DUPLICATE_ID.

CLI source exists, guarded by `if __name__ == "__main__"`, but entry point
was **NOT_RUN**. A future invocation must supply one explicit input path,
returns 0/2/3 with fixed VALID/INVALID/REFUSED messages and count/reason only,
and creates no file. Source checks final regular file and detectable
reparse/symlink, rejects UNC/device/URI-like/drive-relative spellings,
uses available no-follow/nonblocking flags, checks opened descriptor
identity/stat and named path again, reads <=4097 bytes. These are source
review observations only; no actual CLI file opening, exit-code, path race,
Windows or hostile filesystem qualification. A mounted/shared filesystem
cannot be identified reliably by this check. Do not equate this with
protected project-root authority. README describes future CLI use explicitly.

## Actual verification

Actual independent literal oracle tests import the trusted repository source
and call only the pure validator, not a copied/generated/emitted source or
delivered CLI/tests. No artifact-writing effect during tests, no CLI calls.
Fresh nonroot UID 1000 process, Python 3.12.16, umask0077, read-only staged
source, minimal environment HOME/TMPDIR/LC_ALL, `-I -S -B`, 45s bound.
External Python audit guard refused socket, subprocess, native/ctypes,
SQLite, writes, provider/runtime imports, and every audited file open/
directory listing during the pure test stage. Import was restricted to
read-only source/stdlib and exact module origins verified. Python fixture
guard only, not kernel/native containment. No actual provider, credentials,
network or native process attempted. Initial and final source/test/README
lengths and hashes unchanged; no other suite run.

Actual result: **20/20 PASS**, 0 failures, errors, skips and audit denials.
The first fourteen observations were:

```text
V01 VALID 2
V02 VALID 1
V03 INVALID HEADER
V04 INVALID DUPLICATE_ID
V05 INVALID QUANTITY
V06 INVALID QUANTITY
V07 INVALID ITEM_ID
V08 INVALID FIELD_COUNT
V09 INVALID FRAMING
V10 INVALID FRAMING
V11 INVALID ENCODING
V12 INVALID SIZE
V13 INVALID ROW_COUNT
V14 INVALID ROW_COUNT
```

Six additional test bodies cover 32 rows, ID and quantity limits, exact
4096/4097-byte boundary, encoding precedence/BOM, wrong type including a
bytes subclass whose length would raise, prohibited framing and blank rows,
multiple defects with ordered refusals, immutable typed outcomes and
non-reflection. Raw run ended `CLI_EXECUTION_NOT_RUN`, `AUDIT_DENIALS 0 []`.
No fabricated receipts or claims about a selected mission.

### Exact bytes (before and after)

| File | Bytes | SHA-256 |
|---|---:|---|
| software_csv_validator.py | 5653 | 4b2b5798be45b379679009491395737a2803233b0422a630f181155fed3400ae |
| tests/test_software_csv_validator.py | 6428 | 406f82bee5f3714567d36d6312c76b491eade1b429d81b342127e614128cc5c4 |
| docs/examples/software-csv-validator/README.md | 2130 | 934df951cc6b3385eb83ed1bbf3a77053d5d5c5e34f49f810840195c5afbb73c |

Raw actual qualification log SHA-256:
`eb92a6e74a070c1872d1b873b92d2a5f01586a780f41e506e08b33eb79b1bebb`.
External guard SHA-256:
`121e69e345f1463925d8f3dd36bf579b222f24fdc5fb87427186c68dcf1e3874`.
These are observed test/log pins, not an operator approval or an execution
ledger receipt. Only the four explicitly permitted files added.

## Future selected software authority (not implemented)

The prior NZ515 proposed private unknown-capability exception is **not
accepted**. Actual `security_control.py` blob
22db1802cba7d99488b2b10ce6ebaf5cb0db79ef L29–33,136–155,915–945,1035–1051
includes the capability list in POLICY.identity and rejects unknown grant/
request capabilities. Do not mutate legacy CAPABILITIES or label a new
software capability with legacy POLICY.identity; do not bypass registration
or the request check. Any later selected software policy must have its own
correctly hashed capability/limits identity, distinct exact owner and scope,
fresh consent/claim/anchor, and full admission/effect/capture/receipt
qualification, preserving every old policy/anchor and unknown denial.
No such policy or runtime is implemented here. A reviewed source pin and
independently observed pure vector results alone convey no execution,
publication or export authority. No reusing a disposed fixture.

CLI execution/portable behavior, selected preparation/claim/publish,
actual scoped downloadable receipt, real roots, model/provider, native
and activation remain HOLD / NOT_RUN.
