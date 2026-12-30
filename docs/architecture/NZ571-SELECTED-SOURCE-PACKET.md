# NZ571 — Pachet local de sursă selectată, înainte de indexare

**GO_SYNTHETIC_SELECTED_SOURCE_PACKET / HOLD_INGESTION_EMBEDDING_RUNTIME / HOLD_R2.** Candidat independent, nu produs activ. Baza exactă `e892fef61ec59201e369bf7e770c2fd270dcecab`, tree `41fe404eae82d6395de6fe6a8874b5361fcf967b` (681 blobs). Delta numai 3 ADD; niciun fișier anterior modificat. Learning OFF · Restricted · Free-only · Decision2 OFF · Capture OFF. B467 HOLD; I6 UNKNOWN/HOLD NO_REPLAY.

## 1. Contract și utilitate

Pasul 3 din roadmap: fișierul selectat devine date locale fragmentate cu proveniență verificabilă, pregătite pentru o **viitoare** revizuire/ingestie independent autorizată. Text literal, nu instrucțiuni Director, nu vectori, nu grant, nu modificare DB, nu fișier nou în proiect. O singură citire proaspătă aprobată. NZ366 Explorer și separarea NZ367 rămân, nu apare buton nou și nu se extinde HTTP. Import NZ562–567 și R1 NZ569–570 sunt alte lane-uri; F01/F02 R1 acceptate anterior, nu reluate. R2 rămâne neautorizat.

`prepare_source_packet(issuer, approval, project_id, conversation_id, revision, relative_dir, name, mode="P")` este un port privat detached, fără înregistrare în Handler, fără implementare issuer de producție. `SourcePacketApproval` frozen are pointer exact al issuerului independent, pointer exact al FileTextOwner și FileTextApproval proaspăt, source_id/approval_id hex32 nenule distincte, politica fixă, SHA fișier independent și SHA pachet așteptat independent. FileTextApproval include exact DirectoryOwner și DirectoryApproval cu scope p/c/rev, root, leaf, generation, session, Store/pin/lease/anchor/pair. Câmpurile vechi se validează prin originalul file._shape/tree._shape, nu o gramatică paralelă. ID-urile nu sunt derivate din solicitare, nici pachetul nu se aprobă singur. O altă instanță de issuer, chiar cu același obiect aprobat, este refuzată. Înainte de orice callback sau I/O: shape/composite/name/mode, proof digest equality, identități distincte și originalul spent/active. Foreign/stale syntactic mismatch nu citește owner/root.

Rezervare one-use per pin exact sub lock scurt, 128 încercări maxim (3 ID-uri ale încercării), fără evicție cât pinul este viu, fără callback sau I/O sub lock. După rezervare IDs rămân spent, inclusiv refuzul; reentry refuzat. Registru separat doar pentru **denial** și preparare, nu autoritate în originalul writer/reader. Marker observat mixt/orfan/replaced, import A1/A2 în registru/HTTP/R1 activ sau attempted, tree/text HTTP înregistrat chiar cu marker șters, other lane/handoff/execution, toate interzise. Nu importăm un runtime pentru a-l verifica. Originalele STOP, policy, storage, lease și guard sunt mandatate neschimbat. Nu adoptăm un FileTextApproval spent prin preview; nici pachetul nu îl readmite. Dacă originalul context a fost invocat dar nu poate confirma întregul rezultat, interzicem **orice nouă preparare de pachet pe acel pin** (chiar și altă aprobare), până la disposal; nu modificăm registrul/autoritatea cititorului existent. Este o carantină voluntară conservatoare din cauza lipsei unui rezultat tipizat de close certainty în contextul vechi.

## 2. Citirea și gardul de release

1. Observație issuer independentă nouă egală la valori și identică la pointerii issuer/file owner/file approval; nu răspunsul aprobat însuși sau observații repetate. Observații proaspete file și directory owner, exact leaf/directory proof pointers, boundary sintetic exact pm._boundary_bound, real tree._checked_store (owner/lease), file._ordinary, raw anchor, latch/STOP. Nu acceptăm callback sau content ca grant.
2. **O singură** intrare în vechiul `file._checked_file`, argumente exact selectate, fără _http_scope. Același writer-guarded ProtectedFixtureStore query_only: _owned înainte de _scope/recheck în originalul tree._checked_selection, primul checked exit, apoi descriptorii nofollow din _pinned, stat/fstat, size+1 EOF o singură achiziție, digest original și decode strict. Nu duplicăm cititorul, nu redeschidem leaf-ul, nu citim semantic DB. _checked_file continuă să facă propriile observații, inclusiv guard asupra numelui și textului integral.
3. Cu descriptorii originali încă deschiși, candidat temporar exact FileTextPreview. Verificare metadata chain/leaf (`_metadata_snapshot`), issuer și owner actuali, produce din textul deja verificat. SHA exact așteptat, limită canon ASCII, actual pm._guard_record(asdict(packet)) și exact boundary.checked_text pentru întreaga serializare ASCII. Nu guard pe fiecare fragment în loc de întreg (marker dummy care trece granița fragmentului rămâne refuzat de guard original asupra textului întreg). Reobservăm issuer/owner înainte de release. Folosim originalul `release(candidate)` exact o dată: al doilea checked exit, originalul owner/leaf/alias/chain fence înainte de return. Metadata snapshot neschimbat.
4. Numai după ce **întregul context original a ieșit pozitiv** (leaf close, parent/ancestor closes, final _ordinary): observație issuer/file/directory independentă nouă, checked Store/lease/latch/raw anchor și boundary, apoi comparația finală metadata exactă după toate callback-urile. Snapshot-ul suplimentar verifică fiecare componentă a căii fixate independent, pe rând, prin lstat (niciun open, scan sau read nou); identitatea dev/ino/uid/dir, full fingerprint pentru directoarele private, leaf full fingerprint inclusiv size/nlink/mode/mtime/ctime. Snapshot înainte de release și cel de după close trebuie să coincidă; nu acceptăm înlocuire same bytes. Nu se folosește o cale furnizată de caller și nu se expune root/path. Gardul final este **observație metadata** în fixture POSIX privat cu cooperare, nu post-close FD și nu dovadă de atomicitate/containment împotriva unui atacator same-UID. Guardurile originale descriptor-relative, inclusiv alias limit și checked exit, rămân obligatorii. Dacă pierdem custodia, identitatea, issuer/owner, STOP, guard, anchor, citirea ori close, doar SourcePacketHold (status HOLD, operational_authority false), fără fragment/bytes/digest în rezultat și fără replay. Nu pretindem că putem anula citirea deja efectuată.

Nu adăugăm un callback arbitrar la cititorul vechi și nu schimbăm niciunul dintre porturile sale. Nu se pretinde atomicitate între FS și DB, izolare OS față de procese ostile, durabilitate antirollback sau continuitate după restart. Registrul este volatil limitat, numai în fixture original protejat și cooperant. Pentru o integrare reală ar trebui calificat separat host-ul fizic și un binding explicit de lifetime/owner; nu tratăm pachetul local drept dovadă de ingestie.

## 3. Format înghețat

Domain literal `NAZERA/selected-source-packet/v1`, policy `utf8-scalar-greedy-1024-no-overlap-v1`. Greedy de la offset 0: adaugă scalari UTF8 întregi până când următorul ar depăși 1024 bytes; închide fragmentul, începe următorul exact la end_byte precedent. Fără overlap, fără normalizare Unicode sau newline, fără strip, CRLF se reconstruiește bit-exact. Interval [start_byte,end_byte), ordinals 0..n-1, n 1..128, 1..65536 bytes fișier UTF8 strict primit de la original; reject, nu trunchiere. Deoarece scalarul poate ocupa max4 bytes, fragmentele nonfinale ocupă >=1021 bytes, astfel plafonul 128 este conservator. Text literal poate include markup, nu îl interpretăm.

Fiecare SourceChunk frozen include în ordine source_id, project_id, conversation_id, revision, ordinal, start_byte, end_byte, content_sha256 (SHA256 octeți UTF8 exact ai fragmentului), text. SourcePacket frozen include ordine: domain, policy, source_id, project_id, conversation_id, revision, content_bytes, content_sha256, chunks, status, operational_authority, embedding, token_count. JSON ASCII compact (ensure_ascii=True, separators comma/colon, allow_nan=False, fără LF adăugat sau sortare arbitrară); tuple de chunks devine array. Exact canonical_bytes <=262144; packet_sha256 = SHA256 a întregului JSON, proprietate derivată neincluzându-se recursiv. Status literal SOURCE_PACKET_SYNTHETIC_NOT_INDEXED, operational_authority false, embedding UNKNOWN, token_count UNKNOWN. Niciun vector, id din semantic DB, model, space, cale absolută, token, grant, fișier de output sau log de conținut. IDs de sursă și scope sunt opace locale; niciuna nu implică autoritate. Digestul diferă legitim între fixture proaspete cu IDs independente; oracle-ul e reatașat fiecărei aprobări înainte de producer, nu pin arbitrar al unui fixture anterior.

Oracle independent în test: taie **octeții** la limita 1024 și retrage end peste octeți de continuare UTF8, nu aceeași buclă de acumulare scalari din producer. Construiește explicit toate câmpurile și SHA-uri din bytes cunoscuți de provisioner, independent de reader. Compară fiecare octet al JSON-ului întors, reconstrucție completă, SHA fișier/chunk/pachet, offseturi și identități. Nu derivăm aprobarea din rezultat.

## 4. Rezultate efective și limite

| Fixture independent | Bytes fișier | Chunks | Bytes JSON ASCII | SHA fișier | SHA pachet actual |
|---|---:|---:|---:|---|---|
| Alpha root | 36 | 1 | 846 | `cb16757a81849979f43220d9a56a37669f83daa1aeaeb595281acd4dc1581c03` | `9d74f0f671522aef7b3401fff2bbc888c781ca7bf6301ada34b58d7babaef22d` |
| Beta independent | 58 | 1 | 862 | `38d16e223bf3ba6b2b23744f0130974b1a84736112c7484c077d095b908761d8` | `108fcb86cc8190217b589334fdbe089995aadc1aa8e7e1487339d63730732dfd` |
| Multibyte/CRLF subdir | 2049 | 3 | 3464 | `95b87c87d0da67766fdae2c636f5f73544b45dc052c17e67dfccd8a1063c78af` | `5c86215e3666333c846aff56189b74eaaeb9aec92a2cfa9cf2163b55bba778fc` |
| 64 KiB, worst escape astral | 65536 | 64 | 216655 | `7abd945a537167b0859569b6ab124722f821340276e7a23bdbf22875db11e74e` | `729c56e03cc69adf513412593910ba67ca4b0d2e96dc984d02688f10c2a06e38` |

Toate patru: 1 leaf acquisition real + 2 read syscalls (data, EOF0; prima cerere = exact size+1), 2 original checked exits, 0 reader nou/replay, 0 writer/grant/vector/model. Exact DB/anchor bytes/inode, rândurile/ledger, source/peer inclusiv bytes, inode/full fingerprint neschimbate; testul folosește spioni la syscall-urile reale, nu valori fabricate. Alpha36/Beta58 sunt două fixture distincte, Beta rev1; primitivele actuale originale rămân. Multibyte 2049B intervals 0–1023, 1023–2047, 2047–2049; max exact65536B/64 chunks câte1024, 216655B JSON. Testul s05/s16 include și pozitiv minim 1 byte și refuz reentrant. Nu păstrăm în raport textul fișierelor, p/c/source IDs, root, lease/session sau approval records.

Oracole negative efective:
- s05 scope/mode/rev bool/path/issuer/ID/policy/hash shape înainte de callback/root/open; s06 issuer/owner/directory stale or equal-distinct, no opens; s07 SHA canonic valid ca formă dar greșit → real one acquisition, zero packet, no retry; s08 preview original a consumat exact approval, nu se adoptă; s09 invalid UTF8/BOM/NUL, empty/+1; s10 symlink/hardlink, same bytes replacement, root lost; s11 marker orfan/mixed și restoration sticky chiar cu file approval nou.
- s12 export actual întreg pachet: issuer/owner, STOP, leaf, guard, anchor drift, exact one acquisition și HOLD; s13 real checked exits cu pierdere 1/2, 0/1 acquisition, no partial; s14 leaf/parent close loss, late issuer/owner/leaf/STOP/parent drift. s15 issuer callback efectiv după close înlocuiește leaf cu aceeași valoare, comparația metadata finală refuză. s16 nested call zero extra reads, sentinel împărțit peste chunk boundary refuzat de guard original. s17 actual tree HTTP binding apoi marker removed/restored, status registru503, zero owner/leaf I/O. s18 actual A1 host binding nou (fără preview/consent/effect), niciun source packet, parity; nu reluăm import istoric. s19 real read result lost după date și issuer schimbat în actual read, o singură achiziție, no output. s20 validly shaped foreign root actual / stale revision în real protected selection înainte de pinned root, fără leaf open. s21 close lost după real close, interzice și a doua aprobare independentă pe același pin (zero issuer/IO). Niciun negative nu e considerat ingestie/autoritate; fault injection numai în fixture aprobate, nicio pozitivă mock.
 
**81/81 PASS efectiv**, 21 noi + 18 original NZ559 text + 17 original NZ556 metadata tree + 20 original P read-only + 2 original STOP + 3 original bounded metadata = 60 regresii, fiecare selector separat, procese proaspete. Toate 81 logs confirmă exit0, Ran 1 test, OK, AUDIT_DENIALS 0. No skipped-as-pass. Fără R1/R2/browser/Node/provider, niciun replay de diagnostice istorice, niciun test de inferență sau B467. Nu revendicăm rerun al întregii suite de produs. Dezvoltare anterioară: prima s01 pozitivă și patru noi focalizate pozitive, două campanii intermediare 80/80 fiecare înainte de întărirea explicită issuer pointer/physical parity și apoi pin quarantine; acestea nu sunt numărate în 81. Nu a existat eșec neașteptat în campaniile de dezvoltare. Logurile intermediare rămân în harnessul de lucru.

Linux x86_64, UID1000 nonroot, Python 3.12.16/SQLite 3.55.0, UMask077, -I -S -B, env-i HOME/TMPDIR/LC_ALL/NAZERA_SESSION_POLICY=restricted, source read-only, own disposable roots, 90s/selector. Guard Python refuză socket, subprocess, exec, ctypes/native, provider/credentials/model imports, orice SQLite în afara exactului studio.sqlite din fixture, scrieri/opens în afara fixture/source/stdlib permise. Stdlib ctypes/wintypes preload fără apel nativ pentru importuri existente. Old P/STOP/bounds folosesc doar harnessul original cu stubs și RSA_DATA privat, nu runtime bootstrap. Nicio rețea, OS socket, real data/credentials/inference. Această dovadă e audit Python + paritate, nu sandbox kernel/Windows/WSL sau proof hostile FS. Guard SHA256 `b14b963234e24001a334440ee4e08c156ca7745f4738015e7b9678871cc99941`, old guard `4c3d3bb1ae5e6ac61bcabf8f5965b44817cdefdac2637066ee6cfe16c56c5e2a`.
 
## 5. Relația cu memoria existentă

NZ432 P fixture `project_memory_scope.SPACE="fixture:project-vector:v1"`, DIMENSION=8, MAX_ROWS128, MAX_TEXT4096; chunk_identity conține VERSION, project_id, SPACE, source_id, ordinal, SHA content. Nu calculăm acest ID: spațiul este fix și nu se potrivește cu viitorul EmbeddingGemma2 768d. Existing semantic_memory._deny_project_scope refuză proiecte în legacy add/search/delete; add/_add_impl solicită embedding și scriu, complet neapelate, niciun lookup semantic/memory.sqlite. Existing context_packet/_memory_result și local multi-skill bundle primesc hits aprobate și normalizate; pachetul nostru nu este hit/context/model instruction, nici slot de memorie indexat. NZ534 asset pins/model pilot rămân HOLD_ASSETS_NOT_STAGED/HOLD_INFERENCE_NOT_AUTHORIZED. Pas viitor separat: owner review exact source/packet/selected identity și retention/export/delete policy, independent approval pentru real local embedding + immutable space descriptor (backend/model/revision/quant/prefix/dim/usage), new protected inventory/identity/transaction contract în aceeași schemă deja demonstrată, nu al doilea DB sau bypass legacy. Zero cross-project și no replay după uncertainty, fără provider/embedding/START autorizate aici. Nu scriem, nu reindexăm 8d, nu repin, nu folosim vectori sintetici ca dovadă de calitate. No runtime, browser/live, client/native, credentials/provider, payments, merge/main/CI/activation.
 
## 6. Pini product source (baza exactă)

| Path | Git blob exact | Locator |
|---|---|---|
| `docs/design/NZ366-PROJECT-CONVERSATION-UX.md` | `8f46828579a74b74c49bb05ce1b144beea84ad29` | §§2–6 selected project/files UX |
| `docs/architecture/NZ367-PROJECT-SCOPE-CONTRACT.md` | `d88588198b55e6abd4843d94d0d8076f80424949` | Slice B read only; C separately |
| `docs/architecture/NZ432-PROJECT-MEMORY-SCOPE.md` | `e0227f5188e3b9c7e1e65ca05781df49836adf85` | scope/SPACE/dimension and no ingestion |
| `docs/architecture/NZ534-EMBEDDINGGEMMA-LOCAL-PILOT.md` | `f7c9e57d2ba733bcb9b32ac55f0e0ff83a10b31c` | §§2–5 separate staged assets, pilot, space |
| `docs/architecture/NZ559-SELECTED-FILE-TEXT-PREVIEW.md` | `93494653606507e7ddb6114e0b38181a1e695325` | strict selected text host port |
| `docs/architecture/NZ560-SELECTED-FILE-TEXT-PREVIEW-HTTP.md` | `bfb672123172c87915584dba756ec435166960ef` | actual detached and HTTP distinction |
| `docs/architecture/NZ562-SELECTED-FILE-IMPORT-CONTRACT.md` | `f653147c4343c647f5cd373ab0871dd045e5d3dc` | separate independent import consent |
| `docs/architecture/NZ570-REHEARSAL-RELEASE-FENCE.md` | `8ecdd110a0fac6a26a9de2f96867201ce499a5b7` | F01/F02, R1 socketless, R2 HOLD |
| `project_file_text_preview_fixture.py` | `d6b731cf3fb75c8ca529646083b0fcd5d8e81dee` | 74–163 shape/ordinary/read_once/decode; 166–288 actual context and checked release/close |
| `project_file_tree_fixture.py` | `6ee62ab4f114cf0c3bae865b2defb79ff50e2d8f` | 126–202 shape/ordinary/anchor/checked selection; 248–300 pinned descriptors |
| `project_file_tree_http.py` | `31e7cc860e0d88075fdd05115682ec1a63233ae6` | bind/registered sticky |
| `project_file_text_preview_http.py` | `2fe65bf52c935a80a19cadedaf94954c59fd836a` | registered/known independent file slots |
| `project_file_import_fixture.py` | `5866e234d025546a9788e7a82ab0790baf96e390` | 198–215 detached; 369–398 lane registration/disposal |
| `project_file_import_reconciliation.py` | `9d3135f1e3104cd9d86150fccd545dedeb36419e` | separate read permit registry |
| `project_file_import_http.py` | `81d3fd7233ca30317f4028b303965cc982bb85fa` | 74–102 registered/observed sticky |
| `project_file_import_rehearsal.py` | `cbc48744a71c29f15e4742c1c7c55a1ecb6a941e` | 46 State, 121 structural |
| `project_file_import_rehearsal_fixture.py` | `7db57f5a5798e66a6ddb71e986dafc130241234a` | sticky _ATTEMPTED typed bootstrap |
| `project_read_only_http.py` | `839772a2c099072f7136e55c6943f27782b0d815` | 40–61 _checked_store |
| `project_native_transaction_owner.py` | `c785bee443620d6032ec731756f7510d1a2cd448` | protected Store/lease/read transaction |
| `project_memory_scope.py` | `0a8697bf378198825194a9c6abd324508912ac3d` | 33–44 fixed space/caps; 110–125 fixture guard; 186 chunk_identity; 453–465 actual guard |
| `semantic_memory.py` | `6755481cdb93314ff20b922976161c90a8dec345` | 10 project scope legacy denial; 42–87 embed/add/writer forbidden |
| `project_context_packet.py` | `6c9d0b0b49edcb27641dbd60b9870188dd03387c` | 201–220 memory_result/final |
| `project_local_bundle_prompt.py` | `46ddaa550854f7a0fa05e93af4629cb0926c106b` | 276–307 ordinary/preview |
| `security_state.py` | `57a2bde352abae668b75f1f8500a973b8489149a` | 738 metadata_stop_observed, registered pin/anchor |
| `tests/test_project_file_text_preview_fixture.py` | `79a7f650ccea3396ef3e8a6e904ead3bfb038871` | independent_leaf, original FileOwner, actual leaf_spy |
| `tests/test_project_file_tree_fixture.py` | `ce2a1012b651cdb1099023019741117e0de6cc06` | independent proof/owner/Fixture/actual P |
| `tests/test_project_file_import_fixture.py` | `a936e52bb4601fc82f4f7499deec1cfe2c767c4b` | actual host-only prepared/bind |
| `tests/test_project_read_only_http.py` | `4003eeaa096530a5db5cf239a06e0b2765d225c9` | original P socketless regressions |
| `tests/test_project_metadata_bounds.py` | `6c4eb96db1bc4b33562155f050215b2ee6a8eeea` | actual bounded fixture, old regressions |
| `tests/test_stop_admission.py` | `3dd9ecd833287e19d77209caa967266b9335b992` | old latch-first STOP |

## 7. Delta și evidence hashes

681/681 blob-uri & modes originale verificate efectiv la staging și după campanie; 683/683 tested source (681+2 noi) manifest SHA256 înainte/după identic `5990cd00b19b337ed99b2e459c28c1cdf8037501e7431ce6eb0d3d03bbb9204e`; raportul este generat după teste, nu se execută. Arborele final 684 blobs, 3 ADD, niciun M/D. Manifest SHA calculat din linii sortate SHA256 mode path; fiecare Git blob comparat sha1 header+exact bytes. Parent tree exact mai sus; commit/tree final și SHA raport prin readback după publicare (nu se poate include recursiv).
| ADD | Git blob | SHA256 |
|---|---|---|
| `project_file_source_packet.py` | `6b7ca8214787e563805207e6c07651e16bf541b3` | `1613f42f6c8b8455c47e9f0980a826a7a37599f51514037ca8be024763e6701b` |
| `tests/test_project_file_source_packet.py` | `cae13f7b7ad2cfb32b85c0f323ed872005e03282` | `4b4da24c99edda823c901b49e4753f0942bba389f8d2b5acae87fce072f06c6e` |
| `docs/architecture/NZ571-SELECTED-SOURCE-PACKET.md` | readback final | readback final |

### Raw log SHA256, un selector/proces

| Label | Exact unittest selector | Seconds | Exit/Audit | Raw combined stdout+stderr SHA256 |
|---|---|---:|---|---|
| new1 | `test_project_file_source_packet.PacketTests.test_s01_alpha_36_exact` | 0.071 | 0/0 | `83d2ed5da91e72f0ac458cfb0d5e3bbe4c55d7339adf1cd0a0e24189cf67ccaf` |
| new2 | `test_project_file_source_packet.PacketTests.test_s02_beta_58_exact` | 0.066 | 0/0 | `3858635ce8cb275b9d8757fc2055b07eb5a69967022bfee5d7a3f36513bada54` |
| new3 | `test_project_file_source_packet.PacketTests.test_s03_multibyte_boundary_crlf` | 0.073 | 0/0 | `c2682d7612a50f8b79333140f0538a6bf2969ead7b9585493f29d58632175f2e` |
| new4 | `test_project_file_source_packet.PacketTests.test_s04_max_64k_worst_escape` | 0.086 | 0/0 | `7c37a699eecaa491827ba1d383f2433c7d8812f29c6abf73bebef24f6ececb2d` |
| new5 | `test_project_file_source_packet.PacketTests.test_s05_invalid_shape_before_callbacks` | 0.071 | 0/0 | `a556fb98bd1036e7d153e306ff327cae73c334ed5b31499864dead1df63fde79` |
| new6 | `test_project_file_source_packet.PacketTests.test_s06_stale_issuer_observation_before_read` | 0.185 | 0/0 | `9526c991e8d65a0177de7ededf391205b6c2fc1b63252f202671f2f5c10d1f2d` |
| new7 | `test_project_file_source_packet.PacketTests.test_s07_wrong_packet_digest_after_single_read` | 0.061 | 0/0 | `038f2ccaf12066a65a726b9b802a86a5800fbc41dc06606df7428d9f0f7e93b8` |
| new8 | `test_project_file_source_packet.PacketTests.test_s08_prior_file_preview_never_adopted` | 0.058 | 0/0 | `1b21b58e7c1fb8347e2d41e053408b2f05fac429a04ac89bc462b44ce84501be` |
| new9 | `test_project_file_source_packet.PacketTests.test_s09_invalid_bytes_and_cap` | 0.255 | 0/0 | `c8d4ab014b1352c97f490ab8411146c5cb0d0c906a6329b32064ae2f45a0a728` |
| new10 | `test_project_file_source_packet.PacketTests.test_s10_link_root_and_same_bytes_replacement` | 0.185 | 0/0 | `d52431c0c51ca515e19316429cfc8aa217455044aba50cd9bcb462948275df40` |
| new11 | `test_project_file_source_packet.PacketTests.test_s11_mixed_orphan_sticky_before_content` | 0.229 | 0/0 | `e54084bca5981b49b544ef50d31fc4110206eb77fe2588bd753467d68596ab9c` |
| new12 | `test_project_file_source_packet.PacketTests.test_s12_late_export_owner_stop_and_guard` | 0.370 | 0/0 | `91399045fffa017d8d3d7f3eb37a2af2b2225c013371d9057ae8aaeb3892c55d` |
| new13 | `test_project_file_source_packet.PacketTests.test_s13_checked_exit_loss` | 0.106 | 0/0 | `46b1582fc9c7616a364b1c79382908461ba4c0c301211f870896ca0f5a4f9c95` |
| new14 | `test_project_file_source_packet.PacketTests.test_s14_close_loss_and_postclose_drift` | 0.480 | 0/0 | `939220aefbbc65610285b806a834963a149779a619b9b58998252c1822a4f9fe` |
| new15 | `test_project_file_source_packet.PacketTests.test_s15_postclose_callback_detects_physical_drift` | 0.087 | 0/0 | `d4b70e68cb13a01d64d3a16539d7f83681577613009b92774053005c45aaeb02` |
| new16 | `test_project_file_source_packet.PacketTests.test_s16_reentry_and_dummy_secret_no_packet` | 0.125 | 0/0 | `dafd20308009f495a869c9c95dfd01fa56f6ca09e0284176a6cc2e83cb6414bd` |
| new17 | `test_project_file_source_packet.PacketTests.test_s17_actual_registered_http_then_removed` | 0.060 | 0/0 | `19e09f6d868e571bdf8c117a686b5a34cc8ee2f313881479dc39e6196b86c95f` |
| new18 | `test_project_file_source_packet.PacketTests.test_s18_actual_import_lane_not_adopted` | 0.083 | 0/0 | `df30d48e11bdc7393713d991790daca12a5cabfc62702ccf12537e9ed62dff8f` |
| new19 | `test_project_file_source_packet.PacketTests.test_s19_actual_read_loss_and_midread_purpose_loss` | 0.106 | 0/0 | `628d26f3e73125ca2cb2cd5b5b6c1d0fb3c6c4e6c75153b68296d76852439129` |
| new20 | `test_project_file_source_packet.PacketTests.test_s20_actual_forged_selected_root_and_revision` | 0.099 | 0/0 | `4b88c64bce0b0acc9759eb6a3bdb7bf22c9eabe3a36e01dda9715a3bd79c036a` |
| text1 | `test_project_file_text_preview_fixture.TextPreviewTests.test_t01_actual_alpha_root_and_subdir_literal_text` | 0.118 | 0/0 | `07fd321552502b31329da6973aa0634c1874f77fb6ee6def2cff0cb55fe27035` |
| text2 | `test_project_file_text_preview_fixture.TextPreviewTests.test_t02_actual_independent_beta` | 0.059 | 0/0 | `61d84e6e5b8f1127c8a87b5d5f2a38b41f56f5f2d7fd88a0b2677cc1ad4c4175` |
| text3 | `test_project_file_text_preview_fixture.TextPreviewTests.test_t03_foreign_and_directory_permission_alone_before_owner_io` | 0.062 | 0/0 | `9eec061eab1860b5518cec9463b2e4aa7d5d144143565f4cb241b55e9a92e82d` |
| text4 | `test_project_file_text_preview_fixture.TextPreviewTests.test_t04_exact_64k_and_plus_one_empty` | 0.159 | 0/0 | `57fac5e7549d3ef373f6e21029d553951b2b39b2408ef98f0372a4ad2a788c09` |
| text5 | `test_project_file_text_preview_fixture.TextPreviewTests.test_t05_invalid_utf8_bom_nul_and_control_actual_read` | 0.339 | 0/0 | `57df0a01662f33d7255425edb5349c6f1938b875c668e6fb153fd382b5c9227e` |
| text6 | `test_project_file_text_preview_fixture.TextPreviewTests.test_t06_unsupported_names_paths_extensions_before_io` | 0.044 | 0/0 | `b4681688828371f6aa3e40f44614cc50a6984993164a5756a7866a55e25eaad9` |
| text7 | `test_project_file_text_preview_fixture.TextPreviewTests.test_t07_symlink_hardlink_fifo_and_alias_preopen` | 0.191 | 0/0 | `f1a121d0862325ffd46ace02f360702e768ec42cd6af1706947f83022b26413d` |
| text8 | `test_project_file_text_preview_fixture.TextPreviewTests.test_t08_replaced_same_bytes_mode_size_and_digest` | 0.253 | 0/0 | `0a6b1f5058f8f36b0a4ef480502f2dca5183f2adbf5d655d1e73d5b5a5ea0cb0` |
| text9 | `test_project_file_text_preview_fixture.TextPreviewTests.test_t09_root_parent_replacement_before_open` | 0.130 | 0/0 | `7c09e0506884a48c7e386de955b6a94bbf5a5403267a78b49ac688696ec76ec7` |
| text10 | `test_project_file_text_preview_fixture.TextPreviewTests.test_t10_late_drift_during_actual_read` | 0.220 | 0/0 | `9510f7312b83317e8b3b99c53709cb01ba77a019fb3c3f161e9a5a84d912e964` |
| text11 | `test_project_file_text_preview_fixture.TextPreviewTests.test_t11_late_actual_export_drift_owner_stop_session` | 0.484 | 0/0 | `2ef913957414104ca0bf51714bbb66a3dab8a7d42b81ad7b07151ba221f712ec` |
| text12 | `test_project_file_text_preview_fixture.TextPreviewTests.test_t12_actual_checked_exit_loss_before_after_read` | 0.100 | 0/0 | `dfeda335a38d0ec0cdb6e54dfb171684853807e3061e2d1a25bae5ffbab2eaaf` |
| text13 | `test_project_file_text_preview_fixture.TextPreviewTests.test_t13_leaf_and_parent_close_loss` | 0.141 | 0/0 | `fc3481219f48e6ecb9cc3a0539b0a6defe2fa0f26b88c93bc98115b401b9f93e` |
| text14 | `test_project_file_text_preview_fixture.TextPreviewTests.test_t14_dummy_secret_guard_unbound_and_stop` | 0.168 | 0/0 | `b04fea524f56139a6f1307fd83be6c31ba087f6e011de8b59c7e059627f2846e` |
| text15 | `test_project_file_text_preview_fixture.TextPreviewTests.test_t15_wrong_observations_and_marker_modes` | 0.046 | 0/0 | `5c84bc604349b20531fdccf6c5271dc8a5a3783450249025093f17c6b58c84d3` |
| text16 | `test_project_file_text_preview_fixture.TextPreviewTests.test_t16_actual_poststat_replacement_before_fstat_no_content` | 0.099 | 0/0 | `06cbc84ac3c85c8abc2629b471c4bed49ca1dc5977dfae0c702ed5312b0f57aa` |
| text17 | `test_project_file_text_preview_fixture.TextPreviewTests.test_t17_alias_count_cap_and_short_syscalls` | 0.212 | 0/0 | `05027434f8069efe97f034ecc14857428f8a09562602bbe4e92be11ebeec84da` |
| text18 | `test_project_file_text_preview_fixture.TextPreviewTests.test_t18_name_guard_drift_before_root_and_close_content_drift` | 0.101 | 0/0 | `18f05d6ddf644132c89e7c912e84451f838fa52d67e0891189e523b398e10938` |
| tree1 | `test_project_file_tree_fixture.FileTreeTests.test_01_actual_two_projects_root_child_empty_no_content` | 0.101 | 0/0 | `a0116ac06fb574f82b553a1bb1b247afb9448d389175194ce9c63cd7f776b4e3` |
| tree2 | `test_project_file_tree_fixture.FileTreeTests.test_02_foreign_and_unapproved_before_owner_root_io` | 0.046 | 0/0 | `fcdd9ddd3a8c5177fca746854756113a286b392a5753d56ed89eb2258b103f63` |
| tree3 | `test_project_file_tree_fixture.FileTreeTests.test_03_path_tokens` | 0.044 | 0/0 | `4576e02fff32b212d76d4debd20d8ff5136076f31bb056101268024707566b59` |
| tree4 | `test_project_file_tree_fixture.FileTreeTests.test_04_bad_names_case_and_hidden` | 0.504 | 0/0 | `816f45a33858ea20fc09022e94d6de72f6d97b3cff904b7f34fe01446e4d359d` |
| tree5 | `test_project_file_tree_fixture.FileTreeTests.test_05_symlink_hardlink_fifo_no_content_open` | 0.143 | 0/0 | `0667e36b2eeb3800d6586e71a1e1dc98343a1630026634e8fb81dd36da84f38b` |
| tree6 | `test_project_file_tree_fixture.FileTreeTests.test_06_exact_128` | 0.078 | 0/0 | `6c7caaa07d8958038049a11565c28e14d6c0b32807e50ef99540aaac42312782` |
| tree7 | `test_project_file_tree_fixture.FileTreeTests.test_07_129_hold` | 0.062 | 0/0 | `bccceebd81e9e77b6fef13d99ae4dcc47cc0d8b1a5391b4e68509429d9dc3e79` |
| tree8 | `test_project_file_tree_fixture.FileTreeTests.test_08_root_and_subdir_replacement` | 0.090 | 0/0 | `4af9478ec29aed31ecb9f840c6485b0cb0b73d6cd93df014a1348209b5adca23` |
| tree9 | `test_project_file_tree_fixture.FileTreeTests.test_09_late_drift_during_enum` | 0.210 | 0/0 | `e9ebc0d895240fe8e5ad97fb4761bde0caa87cd5d64f0fdc420c3080e5b85e36` |
| tree10 | `test_project_file_tree_fixture.FileTreeTests.test_10_owner_stop_and_mixed` | 0.046 | 0/0 | `aa6d56755e10fa30af8d76cbcaa191d11c0739e81505bce1b5de29668b315b93` |
| tree11 | `test_project_file_tree_fixture.FileTreeTests.test_11_late_owner_stop_export` | 0.202 | 0/0 | `8fe4897f3c74affdb2134ce71931c8eaf4f9d29664731a8f805604f8d47ecda4` |
| tree12 | `test_project_file_tree_fixture.FileTreeTests.test_12_checked_exit_loss_before_and_after_enumeration` | 0.144 | 0/0 | `6d49c5951d3983ec646cbed7141288e4aeddbc7ed8cbf235b26cdfff1821647e` |
| tree13 | `test_project_file_tree_fixture.FileTreeTests.test_13_stale_revision_pair_and_root_proof` | 0.133 | 0/0 | `bc0c7ead6e69c7ab689b300141b640350ddf569b8a0bc91d1a7e51bcd6622e58` |
| tree14 | `test_project_file_tree_fixture.FileTreeTests.test_14_late_same_bytes_inode_and_stop_marker` | 0.102 | 0/0 | `0286569c99c459838e06c1e0f78e4b59d3915d9313d1c4e57c6635ba717fc279` |
| tree15 | `test_project_file_tree_fixture.FileTreeTests.test_15_owner_observation_anchor_and_unbound_guard` | 0.055 | 0/0 | `94624e01e614465221d9d1dc5208152906ad2c499abf2273fd0dd8ba0e93c767` |
| tree16 | `test_project_file_tree_fixture.FileTreeTests.test_16_root_and_child_symlink_and_wrong_identity` | 0.147 | 0/0 | `1215120259bca1e1d3b7af52718681ce0a20cc04d387087c6df8cb83b1804add` |
| tree17 | `test_project_file_tree_fixture.FileTreeTests.test_17_orphan_isolation_and_forged_profile_no_marker_io` | 0.065 | 0/0 | `12f5cf560325d773e7f964ebedd0bd2ed6dae1365ca027a08d5ff9118af39749` |
| new21 | `test_project_file_source_packet.PacketTests.test_s21_unknown_close_no_new_source_lane` | 0.064 | 0/0 | `64d85df00c57be9f49ce3c8b16a9f267ca9fbc90c62bae3f7c5df49f8f21d305` |
| read1 | `test_project_read_only_http.ProjectReadOnlyTests.test_exact_project_inventory_and_detail_no_root_metadata` | 0.243 | 0/0 | `473f01e90882ccf5fdf4089f7b481d611e36f1a2607c55739c8422d74f0d55e8` |
| read2 | `test_project_read_only_http.ProjectReadOnlyTests.test_exact_conversation_inventory_scoped_duplicate_names_and_empty` | 0.315 | 0/0 | `676050535230578800c0a7ed219460eb6f1bb7d7995147451c938b407c466605` |
| read3 | `test_project_read_only_http.ProjectReadOnlyTests.test_exact_selected_messages_no_draft_read_or_foreign_data` | 0.294 | 0/0 | `84badcfc145d2a71a07b952aa180b7f243066c1aacdfb9c2734c222dfec2ff42` |
| read4 | `test_project_read_only_http.ProjectReadOnlyTests.test_not_found_same_fixed_body_for_wrong_project_unknown_conversation_and_project` | 0.244 | 0/0 | `3f2464d63f660d92264c37a90d6a418ede512434ac56b74a2ef280d704183721` |
| read5 | `test_project_read_only_http.ProjectReadOnlyTests.test_missing_root_status_and_scoped_hold_no_content_or_foreign_root_oracle` | 0.261 | 0/0 | `75addbf6209c5d1c8903a566868d6d61826f57e67513b8edea8aef50dad5e106` |
| read6 | `test_project_read_only_http.ProjectReadOnlyTests.test_root_verifier_exception_sanitized_no_echo` | 0.278 | 0/0 | `d85e53f2156adebc1930bf724ea6c0e4ecb5c318ef30d454da126dcef4cb1a40` |
| read7 | `test_project_read_only_http.ProjectReadOnlyTests.test_default_off_and_untrusted_injection_no_database_access` | 0.280 | 0/0 | `74c2837a118b957eaf67039794eeee2e06546197bcb40d25b9e7b0219b0bc52f` |
| read8 | `test_project_read_only_http.ProjectReadOnlyTests.test_unbounded_mode2_and_mode1_rejected_before_projection` | 0.136 | 0/0 | `54e05e2231b405eedfe8c116b202669ec26d078205a74559cbef72047c49b0e2` |
| read9 | `test_project_read_only_http.ProjectReadOnlyTests.test_poisoned_binding_denies` | 0.242 | 0/0 | `22087ea1475ad2a8066cb72291f4cd2d2f609ca81f7bb426d4a046c0800fc868` |
| read10 | `test_project_read_only_http.ProjectReadOnlyTests.test_invalid_missing_duplicate_tokens_refused_before_any_fixture_call` | 0.240 | 0/0 | `6c69d95e3aea23314abcd3c6176114bafb68bfdea6a967b89b1b8938b6b3fa73` |
| read11 | `test_project_read_only_http.ProjectReadOnlyTests.test_host_origin_fetch_site_and_ambiguous_headers_rejected` | 0.243 | 0/0 | `3de72c925e908ef65123f69f943c506b2f52800ef03a3857bf9d7cabd5bd5df3` |
| read12 | `test_project_read_only_http.ProjectReadOnlyTests.test_exact_route_allowlist_no_encoding_queries_or_extra_routes` | 0.214 | 0/0 | `9e2fe4dd0cd56a71026d28ed240a85284c86d04821516e2ef099c2f78792de4c` |
| read13 | `test_project_read_only_http.ProjectReadOnlyTests.test_get_body_transfer_encoding_and_post_denied_without_mutation` | 0.235 | 0/0 | `d38107027b0061c434d274db5f0e648f7eef2faa707d66117f4b98009bd9ed09` |
| read14 | `test_project_read_only_http.ProjectReadOnlyTests.test_exact_encoded_256k_cap_and_overflow_no_partial_response` | 0.280 | 0/0 | `16bbe7d6dd429aff2b16c0d99252d0ddb4f861a9866bc63bfa6cad65dbc47eea` |
| read15 | `test_project_read_only_http.ProjectReadOnlyTests.test_actual_export_boundary_called_with_exact_bytes_and_token_refusal` | 0.328 | 0/0 | `657acfaea9c48b2e62125e1b41bffe86f00a93befb356eaf2173a7cc953e4bbd` |
| read16 | `test_project_read_only_http.ProjectReadOnlyTests.test_reads_keep_anchor_exact_db_rows_and_ledger_no_mutation` | 0.259 | 0/0 | `6af3e2a2035df5c05db6f625e94c648281bf0eb57a0ac15e78161b7975915216` |
| read17 | `test_project_read_only_http.ProjectReadOnlyTests.test_anchor_tamper_fixed_hold_no_data_and_no_repair` | 0.240 | 0/0 | `226c2d29dab58f6017b5c90dba656b625fdd7605a204abbcf60945e22cc4edfe` |
| read18 | `test_project_read_only_http.ProjectReadOnlyTests.test_pairing_stop_latch_and_globals_unchanged` | 0.257 | 0/0 | `277e7748a21f951bc99315caddb3568b44ee88ea720f890727239cc4d3daf4d0` |
| read19 | `test_project_read_only_http.ProjectReadOnlyTests.test_owner_lock_loss_checked_before_read_and_no_other_store` | 0.256 | 0/0 | `f4cf3ced40eefb04bef3c3e15ea391fb97c196f6cd13453fa9f846da3b25e098` |
| read20 | `test_project_read_only_http.ProjectReadOnlyTests.test_protected_read_exit_failure_no_success_bytes_or_repair` | 0.311 | 0/0 | `39ef5687c1ce81b91875f5bcd948e71cdc401537563f2bbf7411d2ffee1657fd` |
| stop1 | `test_stop_admission.StopAdmission.test_h02_01_saturated_ordinary_authenticated_stop` | 0.042 | 0/0 | `5fa89c8cc9766f1fa5bcb1d8cdbaf016af1458aa7121056da67abd99fb16a340` |
| stop2 | `test_stop_admission.StopAdmission.test_h02_14_ordinary_route_and_ordinary_stop_parser` | 0.183 | 0/0 | `03b6ff088f932a435016456dac7f84dc963038971bbefc2707c5af068a418823` |
| bounds1 | `test_project_metadata_bounds.BoundsTests.test_policy_pin_lifetime_and_no_unselected_or_conflicting_owner` | 0.016 | 0/0 | `dc0138e6ab1094bdea2e71baa682c91b30513486ca2ff26e6433756029b2d95e` |
| bounds2 | `test_project_metadata_bounds.BoundsTests.test_draft_replacement_subtract_old_and_append_clears` | 0.682 | 0/0 | `f278ec998419c55e7f089b7b101bb9f7ab04eafcc179adaaf14785130fd4ae18` |
| bounds3 | `test_project_metadata_bounds.BoundsTests.test_already_observed_latch_aborts_valid_edit_without_publication` | 0.032 | 0/0 | `ee31a967d569e63e42665e16f5bdda4b7103db4587d0498873b4f2db8ae2f9c9` |

Actual evidence only; source packet is not indexed, current source pins unchanged, no activation.
