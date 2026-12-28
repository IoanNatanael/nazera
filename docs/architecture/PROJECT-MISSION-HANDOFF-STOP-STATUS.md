# READY_ONLY: stare STOP limitată la pregătire

## Contract și motiv

Versiunea anterioară returna pentru orice sesiune handoff clasificată
`{"stopped":true,"available":false,"pending":null}`. UI cerea simultan
`available===true && stopped===false` pentru deschiderea draftului/proiectului.
Acel HOLD a fost real, nu o lipsă de autoritate care trebuie relaxată.

Pentru aceeași rută privată, canonică, GET bodyless `/api/security/status`,
răspunsul fixture are exclusiv forma fixă:

```json
{"stopped":true,"available":false,"pending":null,"fixture":"READY_ONLY","fixture_stop_clear":true,"operational_authority":false}
```

Ultimul rezultat de pregătire este punctual; `fixture_stop_clear` poate fi
false. Disponibilitatea globală rămâne false, stopped true, pending null,
autoritatea false chiar și în cazul pozitiv. Statusul obișnuit este nemodificat.
Cererea invalidă/neasociată rămâne refuzată. Exportul refuzat sau incert
eliberează exclusiv răspunsul negativ fix, fără conținut. Nu este grant,
consimțământ, permisiune START, confirmare STOP persistat/terminare fizică.

## Limită și fence

- Clasificarea sticky handoff și C/D exclusion sunt neschimbate. Se captează
  exact server/token, binding, read permit independent, goal approval, pin,
  latch comun. Se refolosesc verificările reale non-content ale markerului,
  nu markerul HTML ca autoritate. Controlul actual include proprietarul independent,
  pin mode2 înregistrat PROJECT_MISSION_HANDOFF_V1, STOP clear și expiry.
- Un singur `security_state.read_transaction` pe DB-ul fixture independent.
  Reader mode=ro/query_only, timeout existent .1s, catalog, ledger, metadata
  și ancoră validate la intrare și ieșire. Exact singleton control (1,0),
  tip int; zero grants, executions, execution_activity și legacy missions.
  Verificarea completă a digestului existent include rândurile metadata;
  nu există lookup selectat de draft/root/file sau export de date de proiect.
- Înainte/după citire și după export: owner, permit, session, pin și STOP
  actuale; bytes ancoră identice cu observația validată. Nicio a doua citire
  SQLite, nicio reparare, niciun writer sau ambient status/control/DB.
  Un snapshot punctual nu este atomic cu o viitoare cerere sau cu un scriitor
  fizic ostil; pregătirea își păstrează propriile verificări.
- UI acceptă doar markerul handoff actual și formatul JSON canonic ≤256 bytes,
  media și lungime exacte, UTF-8 strict, fără duplicate/aliasuri/câmpuri extra.
  Eticheta pozitivă: **Fixture pregătire disponibilă · execuție blocată**.
  Status generic pozitiv/malformat sau marker schimbat țin gate HOLD.
  Butonul STOP rămâne utilizabil anterior cererii STOP, iar poll-ul după
  STOP păstrează incertitudinea existentă. Gate partajat doar pregătire P;
  fără schimbare de rută, consimțământ, handle, START sau auto-replay.

## Probe efective

Linux cloud, UID1000, Python 3.12.16 / SQLite 3.55.0 / Node 24.24.0.
Fresh disposable protected fixtures, umask0077, env-i, Python -I -S -B,
audit deny socket/subprocess/credential-model imports/ambient filesystem,
exact synthetic studio.sqlite only; 55s wall timeout per Python process.
Actual socketless Handler/FakeSocket, independently injected fixture owner,
actual Store/anchor/read/write path. Existing export seam mocked solely for
synthetic tests; no actual credential registry. Node permission mode with
actual static UI/HTML and isolated fake fetch, 40s per process.

New StatusTests 8/8: exact scoped wire and one reader; actual status →
project inventory/detail/conversations/selected draft → single POST →
exact independent historical GET → actual authenticated fake-socket STOP
memory latch 202 PERSISTENCE_UNCONFIRMED → negative status and denied
prepare/read/draft/global routes. One durable claim/created trio;
project rows and ledger unchanged; DB/anchor bytes unchanged after STOP.
Also framing/foreign/orphan/C/D/expired/poisoned anchor/export refusal,
post-export owner/token/STOP/anchor drift, original ordinary status.
Zero ambient effects under explicit spies; no persistence worker.

Old marker oracle revised only for its former conservative status assertion;
all three marker bodies and content spies otherwise retained. Historical
prior status unavailable and corresponding VM HOLD were correct for the
prior commit; not retroactively called a pass of interaction. Old VM
mock updated to scoped contract, three additional oracles cover exact
label and gate, generic/malformed response (incl duplicate key), marker
drift/actual STOP-shaped unavailable. All 10 original test IDs retained.

### Actual transcript SHA-256 (raw; no runtime/secret content in this document)

| Transcript | Result | SHA-256 |
| --- | --- | --- |
| New status initial | 8/8 PASS; 0 audit | `3ef00b5f15ec16d25f695c02d1e9a3ef1f072a1b74322984d22a3709ea74d69f` |
| New status final | 8/8 PASS; 0 audit | `3ef00b5f15ec16d25f695c02d1e9a3ef1f072a1b74322984d22a3709ea74d69f` |
| Marker revised final | 3/3 PASS; 0 audit | `f25ed25fad04462be1f3be4840e79558425f785aa529e0c9b7d16aed3574a37c` |
| Original handoff HTTP final | 10/10 PASS; 0 audit | `c6ae3a4af69ddb63ae4fcca75fdb3b0f8e2074ac773b722048e623feaa14e30a` |
| Original handoff journey | 10/10 PASS; 0 audit | `28cd6ccf9b2bb1c65bcd910bd880b0c0b10351857c9eba87e01acdda1e0f043f` |
| Original host | 10/10 PASS; 0 audit | `713c168aa1698dcfe1be940ed9a299d2e7fccbdc4422d3e44de985f36ac585e9` |
| Original read HTTP | 20/20 PASS; 0 audit | `05eebe785882b26e3cd1e786f202ccdf5ba033bb7df93b7f51c5616222f3d430` |
| Original draft HTTP | 8/8 PASS; 0 audit | `0daad6a4422b016d891d5b1898928c31b1a6d6c042013958c38f9635995e9179` |
| Original goal HTTP initial | NOT_RUN; staging import error | `60098b0420db9715047e660dd8bd570918ac1ecc23a03b90e942054d46b07250` |
| Original goal HTTP fresh exact file | 8/8 PASS; 0 audit | `8a471590a79180294f0a730335a0f30df305f421cb6f49d19ee9fbe2fca11599` |
| Handoff VM initial | 13/13 PASS | `d97fd81e1bb622bf8f5f1c10c15f423da369b00c4b46e8a3eca1ff233738b56e` |
| adaptive_budget_preview VM final | 7/7 PASS | `3e06f9a4c37975356cec34b3cdf779dfe9d020a49c26ca441cfd62dccaae7d6d` |
| initial_director_budget VM final | 7/7 PASS | `592f7afd846552e28b7f4020ea76c41c0cf5dce9bd1a647111a64d99648b0271` |
| integrated_i5 VM final | 5/5 PASS | `57c83b28c07beb9d9a43fac0f80151ae041cdd725f285d969adafb24e7321eca` |
| offline_isa_export VM final | 7/7 PASS | `e6cb7ac4f524866f093f7a7ca4e15df0d19928b30f980e8473115851fffdc102` |
| project_append_note VM final | 7/7 PASS | `7fc703d305f0035c0842797c9d283f5fa081106bc253147e40a87586ed00d47f` |
| project_context_preview VM final | 7/7 PASS | `2ab6a7397f8dc2e0e3b5e07bdfa2f326f51f7d8ccca4f16197a833f36afeca5e` |
| project_create_conversation VM final | 7/7 PASS | `4cf253d2ee024c15ed35e91faf654c7ab5e98d0df5193acae8692a20d3d0e8fb` |
| project_fixture_draft VM final | 7/7 PASS | `5be234f2bee2a4efff5c8da87c84dac2f221362cf765c35bed54ca2fc73bdc7b` |
| project_goal_preflight VM final | 8/8 PASS | `0c9e87d8a7e6309315d7a0bfde126067187f30536c8bba50e495144ab385468f` |
| project_mission_handoff VM final | 13/13 PASS | `dcb15d443461421040de89e90e84206551a9c661cf94f760fa0d17229b7862f7` |
| project_read_only VM final | 20/20 PASS | `561dc8a67de1d2dbfaebeedffde0e150a6176a09361200dad19ead5e61d5ad11` |
| project_registration VM final | 7/7 PASS | `c37747f9d49cfa973fc55fda1935de79b066e2438ef46fba9ae8d42a9fa141ed` |
| Standalone D VM | PASS | `9f1037f83c77217c4131a2b24efaf50468eb53fda1c09fef8f60fdae4e8695cd` |


Initial goal regression import failed because the original test file had
not yet been staged; zero methods ran, raw hash retained above. Fresh
exact source staging then 8/8; no original goal test modifications.
The first new status/VM run also passed; final status and VM repeated
after tightening anchor/expiry and marker drift fences. VM old groups
total 89/89, new handoff group 13/13, standalone D separately PASS.

## Verdict

GO isolated socketless preparation/status and actual-HTML VM only.
No physical browser/listener/profile/native, external service, inference,
actual execution, persistence or termination qualification. No rollout or
launcher change. Integration, activation and live authority remain HOLD.
