# NX-A01 · Semantic Memory Foundation

Candidate for Project Control review only. Learning OFF, Restricted, Free-only.
Parent `995f1bd7c515710f6cca34a5bfa74c560aea0e14` (NX-218).
Branch `candidate/nx-a01-semantic-memory-foundation`.
[Delivery thread](https://github.com/IoanNatanael/nazera/issues/153).

## Change and boundaries

This additive module has no startup registration, automatic capture, active database
migration, provider, prompt hook, action dispatch or policy mutation. Discarding the
candidate and disposable fixture directory removes its effects. No change to main.

* QualificationStore creates a new directory exclusively and uses OrchestratorStore
  SQLite settings under a private semantic_memory_v1 subdirectory. A snapshot fits
  one atomic setting. MemoryReader can reopen it after shutdown using SQLite mode=ro.
  Both require a separately trusted AML canonical SHA-256 pin. A changed fixture
  needs a new reviewed pin and directory. Never compute the approval pin from
  untrusted input at ingestion. The digest checks consistency, not authorship.
* nexus_memory.normalize supplies the lexical normalization. Explicit chat memory
  and select_memory retain their own conversation scope and selection thresholds.
  NAZERA root semantic_memory.py uses the installed profile and a local model by
  default. Importing that path would cross the isolation boundary. No second vector
  database is introduced. Vector spaces are ephemeral per query.
* The KNOWLEDGE role retains responsibility for references. AML canonical_json,
  canonical_sha256, Provenance.UNVERIFIED_DATA and estimate_tokens are reused.
  No synthetic fact is promoted to an AML verified tool observation or mandate.
  nexus_redaction rejects recognized secrets. No model evaluates text here.

## Contract and retrieval

See [semantic_memory_v1](../config/semantic_memory_v1.schema.json) and
[synthetic example](nx_a01.synthetic.json). The issue URL is a fixture locator,
not proof of the fictional model or benchmark claims. The input is one isolated
scope, 1–512 records, UTC seconds, and at most eight outgoing edges per record.
Runtime validation additionally checks printable text, dates, source allowlist,
identity, link targets and graph consistency. IDs identify version chains.
The caller supplies a trusted evaluation time and the exact scope.

The highest effective version wins even when revoked, pending or expired.
Expiration is exclusive. A topic names one atomic proposition. Equal claim IDs
express agreement within that topic. Different claims or explicit contradicts
edges suppress both sides before filters, ranking and limits. Exclusion counters
are counts of rows, not independent disputes. No free-text entailment is inferred.
Use distinct topics for independent observations. Links address logical IDs.
Search returns record metadata and edges. Context omits edges and raw history.

Lexical score is binary term cosine over topic and text. SyntheticEmbedding
folds a small synonym vocabulary and hashes into 512 dimensions. Vector score
is nonnegative cosine. Hybrid uses 55% lexical and 45% vector. Ties use confidence
then ID. Duplicate normalized text within a topic and claim retains the best hit.
Search is exhaustive and bounded, with possible hash collisions. Scores measure
fixture relevance only. Real embedding quality, throughput and multilingual recall
remain unqualified.

Context takes the first ranked hits up to limit and packs complete facts greedily,
skipping oversized ones. The budget covers the entire serialized envelope in AML
estimated tokens. An empty string means even the envelope did not fit. Reserve
separate headroom for the eventual model tokenizer and surrounding prompt.
Treat all output as untrusted data. Do not insert it into instruction channels,
parse it as commands, grant authority or promote claims based on confidence.
Language and secret filters are defense in depth, not general intent detection
or DLP. Trusted reviewed synthetic inputs, trusted local code and an independent
pin are required. No operational or personal data is permitted.

## Future consumers

MissionClassifier and CapabilityRegistry can supply topics for search.
RecommendationEngine and DecisionModel are protocol declarations only.
The optional NX-218 snapshot passes validate_executor_resources_v1 and must
be SYNTHETIC. Only schema, mode, revision and as_of survive as a correlation
reference. Consumers must separately verify freshness, eligibility, authority
and availability via the owning registry. No reservation or routing occurs.
Only inject trusted offline Embeddings code. No Gemini Decision, Gemini
Embedding 2 or local model adapter is configured or qualified.

## Reproduce from nexus (Python 3.12)

Use a fresh temporary profile. The optional jsonschema dependency enables the
Draft 2020-12 test. All other new code uses the standard library and NX-218 modules.

```cmd
set "RSA_DATA=%TEMP%\nx-a01-%RANDOM%-%RANDOM%"
python -B -m unittest -v test_nx_a01_semantic_memory test_nx218_provider_quotas test_nice_memory_safety test_interactive_budget_update
python -m compileall -q nexus_semantic_memory.py test_nx_a01_semantic_memory.py
```

```python
import json, tempfile
from pathlib import Path
from nexus_semantic_memory import MemoryReader, QualificationStore

pin = "1fc3c577b9bc7ad5a8f6f8ebce5a7e3078376b3db52ca13e73ea538be74c823c"
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp) / "fixture"
    writer = QualificationStore(path, approved_digest=pin)
    try:
        writer.load_fixture(json.loads(Path("docs/nx_a01.synthetic.json").read_text("utf-8")))
    finally:
        writer.close()
    reader = MemoryReader(path, approved_digest=pin)
    print(reader.context("queue delay", scope="nexus", as_of="2026-12-21T16:00:00Z", budget=600))
```

## Evidence and remaining gates

Linux Python 3.12.16, isolated HOME and RSA_DATA. The [unittest log](NX-A01.tests.txt)
covers 16 foundation, 5 NX-218, 18 memory safety and 7 interactive budget tests.
46 PASS, 0 FAIL, 0 SKIP. The combined run used a Python audit hook raising
AssertionError on socket.connect, socket.getaddrinfo and socket.sendto.
Initial partial-checkout import errors and a missing quota display dependency
were resolved by retrieving baseline modules without editing them. All 38
retrieved NEXUS baseline blobs matched GitHub. Static compilation passed.
No full clone or full-suite claim. No Windows, UI, native executor, live inference,
soak, production or integration qualification. Gitleaks unavailable locally.
Require independent review, Gitleaks and full offline CI before considering
integration. Any operational writer, LIVE projection, real model, policy change
or activation requires a separate Project Control mandate.
