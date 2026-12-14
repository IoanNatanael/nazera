# Evidence inventory — 2026-12-14

Status: AVAILABLE TEST ARCHIVES CONSOLIDATED; historical PC-only directories remain pending. The following historical text artifacts were retrieved after publication and matched source Git blob hashes. No claim of complete coverage of the operator's disk.

| Repository path relative to benchmarks/ | Original source name | Git blob SHA |
|---|---|---|
| scripts/nx_bench_002.py | nx_bench_002.py | 0620496087df481ff22bb963bd4f604e85ebc169 |
| scripts/nx_bench_003.py | nx_bench_003.py | 624a55b5fb55d3524cdab5b3070b87611101b6ae |
| scripts/nx_bench_003_r11.py | nx_bench_003_r11.py | c88000bcc0deb8324331aee763fbcee99f40e984 |
| scripts/nx_bench_004.py | nx_bench_004.py | efa254bd7df57cc47779642957d382a4f69198e4 |
| runs/20261214/nx-bench-002/console-detail.txt | Text lipit(20261214-131802).txt | f0d35315b996504a33edaeb575266f55dcf54d9d |
| runs/20261214/nx-bench-003/ornith-first-run-detail.txt | Text lipit(20261214-143800).txt | 260d8b07bbcc335caca17e9d31c27e08d6bd65a1 |
| runs/20261214/nx-bench-003/console-final.txt | Text lipit(20261214-144629).txt | 9620f33ff1eb1b8cbd1f7e3b977119a11cf2f3e4 |
| runs/20261214/nx-bench-003-r11-ornith/report.json | report(9).json | 663c0e35b432bda4cc4908e0a72a308d13726b81 |
| runs/20261214/nx-bench-003-r11-ornith/ranking.csv | ranking.csv | 7849c04506f2e8316c061f682db716dbfdab3004 |
| runs/20261214/nx-bench-003-r11-second-chance/console-progress-1.txt | Text lipit(20261214-151512).txt | df0419bb69a350f5ced68ede5830fda944105a2d |
| runs/20261214/nx-bench-003-r11-second-chance/console-progress-2.txt | Text lipit(20261214-153135).txt | 50577230454825963d22c4ae93f84dd99e518381 |
| runs/20261214/nx-bench-003-r11-second-chance/console-final.txt | Text lipit(20261214-154316).txt | b58a97e0058493369e9826e11c0918613e94a8db |

The other CSV, JSON, Markdown and latest console records in this archive are transcriptions or derived assessments. They are not original raw evidence.

## Pending original local evidence

Known Windows directories relative to HOME (operator console). Preserve as distinct archives, not merged results.

- NX_BENCH_002_20261214_122414 (full original report and trace)
- NX_BENCH_003_20261214_160507 (full three-model report)
- NX_BENCH_003_R11_20261214_164714 (raw full report already archived; other files pending)
- NX_BENCH_003_R11_20261214_165726 (second-chance raw JSON/CSV)
- NX-HW-001 (ranking and raw completion/telemetry where saved; earlier standard/Q8 data reconstructed from console)
- Earlier benchmark runs or results not supplied in this conversation: unknown coverage; do not reconstruct as raw evidence.

Do not re-run a benchmark to replace evidence which can be copied from these folders. Original archives should be uploaded after inspection for secrets/private non-benchmark content; confirm SHA256 on retrieval and update this inventory.

## Original ZIP archives published in previous commit

Commit cdeaa98cb0ef2a0864851583742f94c36698d5cc.

| Relative path | SHA256 | Bytes |
|---|---|---:|
| runs/20261214/nx-hw-002/Q4-128-20261214_175501.zip | a7cc52113ed5feee61f5b8023e1d08670e955ea50d92ea23542891aec178b196 | 11668 |
| runs/20261214/nx-hw-002/Q4-128-R2-20261214_175915.zip | f1678dcaaac09ee2d7f723e07ae6569fad909e7574d7501800344dfc26fde35f | 19104 |
| runs/20261214/nx-bench-004-q4-128/NX-BENCH-004_20261214_181908_044014.zip | 9eac09e9a41cb8d1bf90841f1555504cef0b97ac9b9c795e1debdf8e6abcc2d0 | 18172 |

The duplicate Ornith ZIP with (1) suffix has identical SHA256; the Windows shortcut is not evidence and is not archived.

## New evidence and documentation — revision 1.1

Original ZIPs retained byte-for-byte, ZIP CRC checked; Git blob hashes matched local source. Four Gemma hardware profiles and Gemma NX-004 are available as original archives. The Gemma script is byte-identical to the supplied script (two model identifier substitutions relative to NX-004). JSON/CSV files from the original Gemma ZIP are extracted without transformation; assessments, profile notes, ranking and hardware summary are derived. Screenshot archive is supplemental; Windows About screenshot (device identifiers), third-party benchmark graphic and chat recommendation screenshots excluded. No model weights or application code changes. No Gemma R2 or Nemotron llama.cpp test result supplied.

| Relative path | SHA256 | Git blob SHA | Bytes |
|---|---|---|---:|
| runs/20261214/nx-hw-003/G0-F16-512-20261214_183906.zip | 5553b39883ca4a37633cbfb612bae4ef5ac74a1d7982c94125f2460b28591b4c | 1cd9c6bbb9dbae829b236a3b5ae400ab60c2dff2 | 5497 |
| runs/20261214/nx-hw-003/G1-Q8-256-20261214_184133.zip | b8d42ec6af056d98856af4c89fca595d1e6a75f80cb997a64d0e27955ab4abdb | e0669c39e241d10c881d0749fb79452d75b192ef | 5599 |
| runs/20261214/nx-hw-003/G2-Q4-128-20261214_184339.zip | 48b8f0902fa11f86f8e27a7d5c9648bff6d327e5ff969187b4922885447dc4c5 | efbd9dc5a11722eedbac613bd6d3f7b1d064886b | 5450 |
| runs/20261214/nx-hw-003/G3-FULL-GPU-F16-20261214_184529.zip | bd46c6bdad6a1690cb53f0d5404f2b12fb8abbb1c8cadb86a6d29e48261832cf | 8cf6285f0582eafad432b87d473c7473b296ac3a | 5493 |
| runs/20261214/nx-bench-004-gemma-g0/NX-BENCH-004_20261214_184856_410554.zip | 8155e869678b2bd43905f84bd45bd48bb81c7d2fee755d83683748e80e24dcb0 | 23c868dd9d81b93282a13b6dc08569613d12b351 | 20914 |
| runs/20261214/nx-bench-004-gemma-g0/report.json | a528b29111254cd64f91cdfc725e2d65e4f60ef4639c357d706361e2c5b385c3 | d9a49ad7bc2cc43527cd803260f6cd4b0c492882 | 6573 |
| runs/20261214/nx-bench-004-gemma-g0/summary.csv | e590e4f9ad6d0f6b4b175b1edce0e4e7bcd569b49377dad2fceb293dca6d76d7 | 723e681ed3187c1941ac47da024aaa73455dff1b | 253 |
| runs/20261214/nx-bench-004-gemma-g0/manifest.json | 8aa23cc3148e8f09aac2c58e6f233b5e3849c9aa468584bf3964a157daff2fb8 | 12eccebd1f5579f31a0be4ff790177e8b577f45c | 384 |
| runs/20261214/nx-bench-004-gemma-g0/calls.json | e76956848422f1e02c6ad6e4932626c8e39eedf9c4fa478b77d3752d15592a78 | ebb5cbf07617253ff8ceb26d16badf042b105284 | 2679 |
| scripts/nx_bench_004_gemma.py | 631924f350e17c1c2e5f503531e7558e8966975e556d578380919d9abd4c4b21 | 1441356f0a0e4b1b32e8a1fa9e292539fc690218 | 24221 |
| runs/20261214/supplementary/benchmark-screenshots.zip | ee95b957b5a35dcc6478a6aa088f9232fdbfc39319b91ec98548c3d8a194b1ec | 0f0b9ee5ebc162bae486e87d78e4238da94d99cc | 380706 |
| runs/20261214/nx-hw-003/gemma-profiles.csv | c7ef1b799d973d4b54475d257d2e78a23dacd00555e33b332381373a24776168 | 46489bc5c59b39aac301692406be17b0df930395 | 582 |
| runs/20261214/nx-bench-004-gemma-g0/assessment.md | f52a991c8dbf846f2e5d8d5e6ef42011cf3ba88261818d77a4e174b04de290c8 | a2d2ff47540137efda9ab83a4a56f710f1b4b67b | 1546 |
| profiles/GEMMA4-E4B-G0-F16-512.md | 81249ef8292598829c59b715c52dd46f507926536bcda35bba443feff82b34fd | 1c888203844f9b205e7c1f3e296d892b829fa483 | 1768 |
| RANKING-20261214.md | c2e30309baa097d122bb972da19bc330e0593b1656a8d8150cca81c2ac3f2ac5 | 86e3492f4c0a84a7b45b138c8be9562d684f0d1c | 4113 |

## NX-HW-004/005 — additional operator-approved evidence

Original ZIP CRC checks passed, source hashes retained. Report and telemetry extracted unchanged. Assessment is derived from supplied reports and console/screenshots. Screenshots are described, not separately uploaded. No production activation.

| Relative path | SHA256 | Git blob SHA | Bytes |
|---|---|---|---:|
| runs/20261214/nx-hw-004/CPU-T8-TB12-F16-20261214_200034.zip | 42ff26dc23ec7a6de081940f3c32f9cb72243dea3c193ede66e06b9f2dfd0534 | 0888fc3fef80f90dff28f69cd17d726616ab4a10 | 6093 |
| runs/20261214/nx-hw-005/DUAL_20261214_200645_580711.zip | b48967b9e73aecc95f9a388dfa873db0cd5b82af554d2b24dd6b73dd28444d7d | 145cca821da9b379832bbed789eae8eaba737b56 | 8506 |
| scripts/nx_hw_005.py | f10adfd063e30dadc00d92a5f0a6837e7a74fe48c4f9c1690d8b2bf1b0c3b001 | 143241bc36dc69b2ef4fb4de4a9d9b44e2955792 | 6559 |
| runs/20261214/nx-hw-005/report.json | 4700c7b890fb3c459bf6835825ca2a6175ec366de08edca26ce3f6b9c3f97cfc | 35256ffce4f5328050c31c5d27a056f482329192 | 1212 |
| runs/20261214/nx-hw-005/telemetry.csv | 2bd0a57a5f71e2bee47a851bcd7eb58307350124ba459c6c2a2a65c1692241dc | f95718a46abce6c45d9d4b93ba6707f9a5512d0e | 2162 |
| runs/20261214/nx-hw-005/assessment.md | 6fd9c069354c5e0c000b6829d858a5cf0dbe45a6e048253193cabfc57baff147 | 3debaec659639b1f3ea29491f8f919a37eef2ecc | 2523 |

## NX-ORCH-001 — reconciliation with Codex publication (2026-12-14)

Canonical sanitized publication: [NX-ORCH-001](https://github.com/IoanNatanael/nazera/tree/feb2663706d30855212d040f933e0eacaaec8a0b/nexus/benchmarks/runs/20261214/nx-orch-001) at commit `feb2663706d30855212d040f933e0eacaaec8a0b`, branch `codex/nx-orch001-results`. The three published files were read directly; their aggregate scores agree with the operator-supplied local package summary. Raw scenario content, per-case records and traces are deliberately excluded from Git, as specified by Codex's report. The following local ZIP files were inspected for archive integrity and SHA-256; these hashes identify private evidence, not remotely hosted files. The main package SHA-256 matches the supplied sidecar. Input archive SHA-256 agrees with Codex's report. All six ZIP CRC checks passed. No duplicate upload.

| Local evidence filename | Bytes | SHA-256 |
|---|---:|---|
| NEXUS-NLIB-1.2.2-ORNITH-LLAMA-R1.zip | 161522 | 9914f1fc887363e77a17b711ad3b4c26b1c3488d0ad789af1ad0021a0e16a478 |
| NX-ORCH-001_Ornith_AML_Ablation_2026-12-14.zip | 427739 | f34058cc47ea328e779faf025430eb1e17d757db38a274ecc44df6aabe08843d |
| RUN_20261214_210537_268448.zip | 85125 | 888b91a0a141616114a5a82e2ca95fceac5108b2e30dd23b53afed3317ce6d04 |
| RUN_20261214_211402_568651.zip | 39776 | 49f3c487645384bf5e534188b9a0c6a49be582430dd7a9ea843b04e37f6584eb |
| RUN_20261214_211746_738237.zip | 39633 | 7623e3bf00f50301ff72335d0920fbe9186d98ad5c71fa5ecf5959721d808283 |
| RUN_20261214_212132_757172.zip | 47129 | ef06e9b458f9b26d30202861c9df171bd5b95d754a120d8e106094338f7eb903 |

Additional aggregate timing from the private package `summary.csv` (not a new run): Orchestrator Native 200.68 s inference / 205.49 s model wall; Assisted 201.20 / 205.97 s; both 5397 generated tokens. Alternate Native 71.91 / 73.99 s; Assisted 72.52 / 74.34 s; both 1946 tokens. These totals do not establish end-to-end NEXUS runtime performance. No changes to the official evaluator or original scores.

## NX-ORCH-002 — pinned AML retest (2026-12-14)

[Sanitized report](runs/20261214/nx-orch-002/REPORT.md) and [aggregate comparison](runs/20261214/nx-orch-002/summary.csv). AML source commit `007646317d8253377356b56943b0793834da0057`. Operator-authorized documentation publication only. The raw local package was inspected; all four ZIP CRC checks passed, the main inner archive matched the supplied SHA-256 sidecar, and 153 manifest-entry hashes passed across the three nested archives (overlapping files included). Comparison data records 68/68 paired output matches; not independently recomputed against the full earlier raw archive. No raw fixtures or machine-local paths uploaded.

| Local evidence filename | Bytes | SHA-256 |
|---|---:|---|
| NX-ORCH-002-RETEST-PATCH.zip | — | 475e8980d1cd3e971d11e72647db0f96e03ffc8e7cb22c08564d0df14aaaba15 |
| results.zip | — | ebdbe6ed09c7fd7496e4f2a163b120c31449e6ad380f5ca14d802a3cf5cb8065 |
| NX-ORCH-002-R1-AML-RESULTS.zip | 224115 | 4996f1535022b098274ed7045d334b754e1c7b85d25f6d793499ba07eb184c6b |
| RUN_20261214_225955_085606.zip | 4475 | afd55043c34e9457add556c56250aef3a6866eb0d08a5dfad9113dc64b5e25ca |
| RUN_20261214_230015_433684.zip | 220147 | 81bdaea261f81f66d6e816ce1e0d23a93425cf8b3b60a3df49f1dbd8b21f5e49 |

These are identifiers of local evidence, not Git-hosted archives. Preserve the private packages; retain historical scores and the distinction between rubric, protocol and usable pass.
