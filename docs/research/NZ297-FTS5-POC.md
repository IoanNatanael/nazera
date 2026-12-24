# NZ297 — FTS5 isolated lexical retrieval contract (research-only)

**SYNTHETIC_POC_PASS / FTS5_AVAILABLE_IN_CLOUD / NO_ADOPTION.** An independent bounded in-memory synthetic experiment, not a retry, fallback or continuation of OpenCode NZ296. The returned status of NZ296 (stopped before effect, zero calls, no commit) and billing eligibility HOLD remain unchanged; this task did not inspect, touch, resume or use OpenCode. Product freeze, Route C and native/physical/REAL HOLD remain. Learning OFF · Restricted · Free-only.

## 1. Identity and existing source (read-only)

- Private `IoanNatanael/nazera`; exact research/technology-watch HEAD and only parent `130d36992788b4833a66bb33d1e718d7bcdd8672`, tree `ba50fbb25a28ea6c3040990a75e3d40058a55180`. Frozen product `f535ecdf9f92dab36965cf6942ca76a710a730e5`, tree `8167ab41853c3ac31cb862d36a0739d3e170e635`. Full recursive trees nontruncated: 259 parent blobs / 255 frozen; no removal, delta only four docs added and one previously accepted evidence-test change. No product differences.
- Canonical Git tree metadata manifest: 259 UTF-8 lines in path ASCII order, `<mode> <40 hex git blob>\t<repo relative path>\n`, SHA256 `1edc27391c9a0909ba106cd78a5e59d5d33320734b1332a9589baa765c11efa6`. Calculated from actual Git metadata, not a PC filesystem scan. Branch `research/nz297-fts5-isolated-poc` absence exact Git reference 404 verified before publication. Only additions `tests/test_nz297_fts5_retrieval_contract.py` and this report. Not based on NZ285 or NZ289; no imports, combining, changes or adoption of those experiments.
- Read actual [semantic_memory.py](../../semantic_memory.py), Git blob `3b9cf61c5cbd2c04b98951025eb27dfe0e3e71f2` identical at base and frozen product. L10–24 creates actual semantic/memory.sqlite via storage_paths and chunks table (id, space, source, scope, content, vector, ts), primary key id/space. L26–39 validates and normalizes vectors, actual embed_local uses authority.tool_sink together with loopback embedding endpoint and configured model. L41–81 requires explicit authorization for real ingestion, chunks 1600 characters with 200 overlap, batches max 8, validates vectors, source/scope/space and content, then writes through existing operator mutation. L83–93 search obtains rows filtered by exact space/scope before embedding/similarity, performs Python dot product and returns ranked source text. Status/delete use existing persistent path and operator configuration. The original source is unchanged and **not imported**: this PoC is neither a migration nor another path to real retrieval, indexing, learning, authority or the model provider. Current semantic scope accepts global or 12-hex mission; toy scopes here deliberately do not model global access/mission identity or real space.
- Read [NZ273 Memory/Skills fit](NZ273-MEMORY-SKILLS-FIT.md), actual blob `9debf41623d1d8fa0dd809639d4b11cd0f709bbd`: lexical baseline conditional on verified FTS5, scope/space/source access checks before top-k, derived index, no destructive migration or re-index in OFF. Need measured benefit before semantic/hybrid/vector adoption; no measured bottleneck. [NZ275 research/optimization fit](NZ275-DEEP-RESEARCH-OPTIMIZATION-FIT.md), actual blob `db4ef241e81fe6bf91d9534cc91adc654ca0bf5f`: exact source/claim provenance; untrusted contents are data; no authority, implicit expansion, export or learning; matched baseline before promotion. Source design docs are not implementation or deployment authority. Existing source selection, DAG and v1/v2 exact prompt/receipt binding remain untouched.

## 2. Bounded synthetic contract

Only the test module, Python stdlib (sqlite3, hashlib and testing helpers). No disk persistence, database path parameter, product import, environment discovery/installer, external data/model/network, runtime hook, generated prompt, export, learning or permission changes.

`retrieve(records, inventory, permitted_scope, requested_scope, terms, limit)` uses detached synthetic in-memory inputs; caller cannot add fields, forge eligibility by matching a text label, or nominate a different scope. The host-provided inventory and permitted_scope are **separate trusted synthetic parameters**, not an authenticated real authorization service.

| Field / bound | Exact contract |
|---|---|
| Records | list/tuple, 0..32 exact-key dictionaries `source_id,scope,text`. Opaque ID exactly 16 lowercase hex, no raw source path or title. Text nonempty str with <=1024 UTF-8 bytes; strict encoding, C0 controls refused other than LF/TAB, DEL refused. Maximum 32 KiB raw text corpus. No bool coercion or custom encoders. |
| Host inventory | list/tuple, 0..32 exact-key dictionaries `source_id,scope,sha256`. Exact ID/scope/SHA256 raw UTF-8 bytes. All supplied records must exist in the inventory and exactly match its scope/digest; exact ID sets must agree (missing approved corpus refuses rather than silently changing ranking). Unknown IDs, changed bytes/scope, missing pins, extra fields, duplicate inventory IDs, duplicate source IDs or same-scope duplicate byte digest all refuse. Different scopes may contain equal bytes but are not jointly indexed. Synthetic test builder only produces fixture pins; real source approval must be independently acquired, not derived from untrusted input. |
| Scope | only exact scope-a or scope-b; permitted_scope (host) must equal requested_scope. Unknown, wrong, bool, or globally nominated scope not accepted. No wildcard, combined scope, fallback, cross-scope expansion. |
| Query terms | list/tuple of 1..4 nonempty distinct casefolded terms, each 1..32 chars and <=64 UTF-8 bytes, str Unicode alphanumeric only. Reject punctuation/quotes/operators-as-expressions, colon, wildcard, spaces, raw MATCH text, invalid type or repeated casefolded terms. Even the individual strings OR, NOT and NEAR are quoted literal words, not syntax. Sort terms deterministically, join with internally provided OR grammar. No user-controlled SQL or FTS5 operators. Unicode61 lexical behavior is engine-specific; decomposed combining-mark strings are rejected by this small term grammar, no general tokenizer correctness claim. |
| Limit | exact integer 1..5, bool/float/0/>5 invalid. |
| Output | ranked list of <=5 rows ({source_id, snippet, sha256, classification: DATA_ONLY}); snippet is the complete bounded exact synthetic source text, no transformation or arbitrary extraction, SHA256 exact UTF-8 bytes. At most 5 KiB actual snippet bytes. No scope-external content, score, hidden source ID, global totals, free-form query echo or inferred authorization. Top-level authority NOT_ESTABLISHED, grant/admission NOT_AUTHORIZED, learning OFF, tokenizer_proof NOT_VERIFIED. |

All validation and filtering run before SQLite opens. Caller-supplied records are all synthetic and inspected in memory for integrity, but only exact permitted scope rows are passed to SQLite. There is deliberately **no global FTS index**, no ranking over hidden rows, and no global top-k with postfilter. The prototype cannot serve as a real authorization or confidentiality boundary against a caller who already supplies/has another scope's raw data; future collectors must prevent unauthorized data from reaching the module at all. Digest labels do not imply privacy, authenticity or declassification. No real data used.

## 3. FTS5 SQL and independent oracle

For each valid request, after eligibility:
1. Open a new connection **only** to literal `:memory:`; `PRAGMA temp_store=MEMORY`, require returned setting 2 and empty filename for each `PRAGMA database_list` entry. No ATTACH, no persistent DB/backup, no extension loading. FTS5 virtual table is fixed `corpus(source_id UNINDEXED, text, tokenize='unicode61 remove_diacritics 0')`. Populate via one parameterized `executemany` from only eligible rows sorted by opaque ID. Empty corpus is valid and returns no matches.
2. Static SELECT uses parameterized MATCH expression and limit, `ORDER BY bm25(corpus), source_id COLLATE BINARY LIMIT ?`; only lower BM25 ranks first, exact ties by opaque ID ascending. FTS literal expression generated from allowed individual words. No caller expressions, no interpolation into SQL. The input list/terms are not mutated.
3. Recheck memory-only DB settings and result membership/exact text against eligible snapshots before returns; fail closed on SQLite errors, mismatched result, duplicates or overflow. Close connection in finally. FTS5 unavailable (exact missing module) => FTS5Unavailable / test readiness skip, HOLD/NOT_RUN; never install or run alternate retrieval. No false successful result from absent module. A low result count/no-match does not establish correctness or completeness of real-world research evidence.

**Hidden competitor oracle:** actual scope-a corpus has two equally ranked separate words (alpha red and beta blue). Nine scope-b hidden high-frequency alpha competitors are added to the supplied synthetic inventory in a second request. Spy wraps real sqlite3 connection/real executemany (not a fake ranker), asserts exactly one :memory: connection and inserts contain the two scope-a rows only. Actual ordered results and exact snippet/digests identical to scope-a-only baseline; no hidden rows indexed, therefore hidden term/corpus statistics do not enter BM25. Additional tests prove higher within-scope term frequency ranks first, independent ASCII opaque-ID tie, absent matches when hits exist only in other scope, and reversals of input/inventory/term order produce identical output. No global mixed index even in the test. This is isolation and deterministic ranking evidence for the small synthetic contract, not relevance quality improvement or real tokenizer proof.

## 4. Actual offline campaign

One actual focused Linux cloud campaign Python 3.12.16 stdlib / SQLite **3.55.0**. FTS5 actual virtual table creation and real MATCH/BM25/Unicode queries succeed. Scoped to this installed cloud build; Windows/WSL/local target FTS5 still NOT_VERIFIED here. No installation or fallback. Source staged alone plus Git tree metadata manifest; `env -i`, `-I -S -B`, private empty HOME/TMP, standard library preloaded, exact module compiled once. Audit guard installed before module execution allowed sqlite3.connect only literal :memory:, blocked all other DB paths, extension load, subsequent open/filesystem mutation/enumeration, network, subprocess, ctypes, OS process calls. Observed **20 memory connections including readiness** and zero unexpected/forbidden events. Actual DB settings verified, connections close (explicit post-close oracle), HOME/TMP empty afterward. Python audit guard is not native-SQLite syscall isolation; no physical sandbox or exhaustive filesystem proof claimed. No product import, real data/DB, provider/model, network/egress, PC, OpenCode, Codex, CI, main or deployment in campaign.

Test module blob `c9ece884b9b8ac51477d98d4e7d6dee547b130c1`; SHA256 `477eef1fef1499a99848320dc764ecc76d46899a1cd532cbc37a401ac35540b0`. Test and parent metadata manifest **2/2 pre/post hashes identical**, no post-test source change. No prior tests rerun. Actual **15 distinct methods PASS, 0 FAIL, 0 ERROR, 0 SKIP, exit 0** (negative subcases not inflated). Runtime 0.023079 s, max interpreter RSS 22228 KiB only, not product retrieval latency/RAM or benchmark. Test covers frequency/tie, cross-scope/hidden competitors and physical insertion spy, exact scope/approval/malformed/bool, literal operators, unknown/changed source, duplicates, deterministic order, empty/no-match, Unicode, limits, unchanged input, closed in-memory DB and DATA-only output.

Exact sanitized transcript:
```text
477eef1fef1499a99848320dc764ecc76d46899a1cd532cbc37a401ac35540b0  test_nz297_fts5_retrieval_contract.py
1edc27391c9a0909ba106cd78a5e59d5d33320734b1332a9589baa765c11efa6  parent.manifest
test_caps_for_records_utf8_query_and_limit (nz297_fts5.FTS5ContractTests.test_caps_for_records_utf8_query_and_limit) ... ok
test_determinism_input_and_query_order (nz297_fts5.FTS5ContractTests.test_determinism_input_and_query_order) ... ok
test_duplicate_source_content_and_inventory_refused (nz297_fts5.FTS5ContractTests.test_duplicate_source_content_and_inventory_refused) ... ok
test_empty_corpus_no_match_and_empty_query (nz297_fts5.FTS5ContractTests.test_empty_corpus_no_match_and_empty_query) ... ok
test_exact_tie_broken_by_opaque_id (nz297_fts5.FTS5ContractTests.test_exact_tie_broken_by_opaque_id) ... ok
test_hidden_competitors_never_indexed_or_affect_order (nz297_fts5.FTS5ContractTests.test_hidden_competitors_never_indexed_or_affect_order) ... ok
test_input_unchanged_memory_only_and_connection_closed (nz297_fts5.FTS5ContractTests.test_input_unchanged_memory_only_and_connection_closed) ... ok
test_malformed_inventory_and_no_implicit_authority (nz297_fts5.FTS5ContractTests.test_malformed_inventory_and_no_implicit_authority) ... ok
test_malformed_records_bool_and_controls_refused (nz297_fts5.FTS5ContractTests.test_malformed_records_bool_and_controls_refused) ... ok
test_only_requested_scope_even_if_other_has_all_matches (nz297_fts5.FTS5ContractTests.test_only_requested_scope_even_if_other_has_all_matches) ... ok
test_query_operators_are_literals_or_rejected (nz297_fts5.FTS5ContractTests.test_query_operators_are_literals_or_rejected) ... ok
test_rank_frequency_and_exact_data_digest (nz297_fts5.FTS5ContractTests.test_rank_frequency_and_exact_data_digest) ... ok
test_unicode_exact_bytes_no_diacritic_folding (nz297_fts5.FTS5ContractTests.test_unicode_exact_bytes_no_diacritic_folding) ... ok
test_unknown_scope_and_mismatched_permission_refused (nz297_fts5.FTS5ContractTests.test_unknown_scope_and_mismatched_permission_refused) ... ok
test_unknown_source_and_changed_bytes_or_scope_fail_before_db (nz297_fts5.FTS5ContractTests.test_unknown_source_and_changed_bytes_or_scope_fail_before_db) ... ok

----------------------------------------------------------------------
Ran 15 tests in 0.022s

OK
PYTHON 3.12.16 SQLITE 3.55.0 RUNTIME 0.023079 MAXRSS_KIB 22228
METHODS 15 FAIL 0 ERROR 0 SKIP 0 MEMORY_CONNECTIONS 20 FORBIDDEN 0 []
477eef1fef1499a99848320dc764ecc76d46899a1cd532cbc37a401ac35540b0  test_nz297_fts5_retrieval_contract.py
1edc27391c9a0909ba106cd78a5e59d5d33320734b1332a9589baa765c11efa6  parent.manifest
```

## 5. Separate adoption gate

**Semantic baseline, hybrid comparison, token counts, runtime relevance/quality gain, p50/p95/throughput and RAM/VRAM benefit NOT_RUN.** Future work requires explicit authorization, exact product model/context/space/budget, installed target SQLite FTS5 and license/capability verification, independently authenticated scope/source/space and access lifecycle including revocation, protected derived rebuildable index/no destructive migration, reject stale source and scope/space drift, no data leakage/gold contamination, exact byte source and prompt binding preserving current Classic receipts and STOP/recovery. Independently define matched synthetic dev/holdout ground truth and lexical/semantic/hybrid baselines with equal data, budgets and source constraints, measure uncertainty and quality/cost, require zero critical security regressions before adoption. No implicit learning or provider use; no auto-promotion. This is independent research evidence only.

**Final disposition:** ready for independent review of the synthetic contract; product remains frozen, no live retrieval or runtime adoption. OpenCode billing eligibility HOLD unaffected. Learning OFF · Restricted · Free-only.
