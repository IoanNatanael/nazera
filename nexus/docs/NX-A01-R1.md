# NX-A01-R1 · Offline hardening

Parent `35f0cd512f796ab26840e6d97bece5341ea593fa`. This supplement supersedes
the arbitrary adapter injection and ephemeral vector guidance in NX-A01.
Learning OFF, Restricted, Free-only. No active runtime connection.

## Admission and migration

AdapterSpec identifies LOCAL or EXTERNAL, model, version and dimension.
Only the exact built-in LOCAL nx-synthetic version 1 (512) is admitted.
Omission chooses this built-in. A supplied object must be a pristine instance
of SyntheticEmbedding. The reader constructs its own encoder. Unknown,
subclassed, remote and instance-modified objects fail before encoding, even
for lexical mode. Replace previous custom backends with the default. Any new
implementation needs independent review, code allowlisting and a distinct
version whenever output semantics change. This assumes trusted Python code,
not sandboxing against a compromised interpreter.

Existing semantic_memory_v1 snapshots and their pins remain valid. Optional
facet defaults to default. A proposition is a (topic, facet) pair, invariant
across a record's versions. For example model-a/speed and model-a/capacity
can coexist. Distinct claim IDs for model-a/speed conflict. Explicit
contradicts edges take precedence across facets. These are curated assertions,
without natural-language inference. Assign facets consistently across all
versions and repin changed fixtures. Old strict readers reject new facet
fields, so update readers first.

## Trust boundaries

Search checks the caller-approved snapshot digest and structure. Each hit's
checks reports a canonical record digest and FORMAT_ONLY locator check.
UNVERIFIED covers both source existence and claim truth. A verified row
means fixture eligibility only. No GitHub source fetch or attestation occurs.
Future verification would need independently authenticated immutable evidence,
content matching and a separately reviewed claim binding.

Only context's allowlisted fact projection belongs in a data channel. It
removes validation labels and edges and fixes DATA_ONLY, authority NONE and
UNVERIFIED_DATA outside the records. Never route raw hits into instructions
or interpret returned text as commands. The lexical screen can miss imperatives.
No dispatcher, permission grant or policy interface consumes the output here.
Downstream enforcement remains necessary before any integration.

## Explicit cache

After load_fixture, a trusted qualification harness can call

```python
manifest = writer.prime_cache()
writer.close()
reader = MemoryReader(path, approved_digest=pin, cache_manifest=manifest)
```

Persist the returned JSON-compatible mapping separately under trusted harness
control for reuse across processes. Never accept pins from the fixture database.
Only verified synthetic document vectors are precomputed, including historical
versions. Eligibility is checked independently during search. The SQLite
settings key includes locality, model, version, dimension and SHA-256 of exact
UTF-8 input (topic, space, text). The external manifest binds key and vector.
No query or raw text is added to cache. Missing, malformed, mismatched or
untrusted entries trigger local recomputation without writes. Interrupted
priming can leave unused rows. Discard the isolated fixture for cleanup.
Per-document SQLite reads have not been performance-qualified.

## Budget and evidence

budget and reserve are nonnegative AML estimated tokens. Each complete
serialized envelope must fit both budget minus reserve and max_bytes
(default 65536 exact UTF-8 bytes). Oversized facts are skipped. A header
that cannot fit returns an empty string. AML uses ceil(bytes / 3.5) + 4
for nonempty input. Exact model tokens require the specific tokenizer and
fully formatted prompt including wrappers. Neither is available or claimed.

Run from nexus in a disposable profile with Python 3.12 and jsonschema
for the optional schema check.

```cmd
python -B -m unittest -v test_nx_a01_r1 test_nx_a01_semantic_memory test_nx218_provider_quotas test_nice_memory_safety test_interactive_budget_update
```

Linux Python 3.12.16. Baseline 46 passed before edits. [Candidate log](NX-A01-R1.tests.txt)
covers 58 passed, zero failures or skips including 12 R1 cases. The legacy
embedding test now requires rejection and checks malformed output on the
admitted implementation. Local discovery used only these five modules,
temporary HOME and RSA_DATA and a Python audit hook rejecting socket.connect,
socket.getaddrinfo and socket.sendto. Full CI, Windows, Gitleaks and live
qualification remain outstanding. Review independently before integration.
