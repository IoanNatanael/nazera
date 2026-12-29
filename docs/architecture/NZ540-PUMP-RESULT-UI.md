# NZ540 — rezultat hidraulic selectat, prezentare privată

**CANDIDATE / F01_CLOSED_SYNTHETIC / UI_VM_PASS / HOLD_HTTP_B_REQUALIFICATION.**
Nu este o lansare. NZ535 §5 și NZ366: conservăm shell Graphite/Mint, rail conversație, header STOP, card activitate; nu adăugăm un editor de parametri, pregătire ori execuție. H/Ph/Pshaft sunt rezultate ale unor ipoteze, nu măsurători, selecție de pompă sau putere electrică.

## Limite și implementare
- F01: cele două clasificări sticky deja existente (PUMP și RESEARCH) sunt acum excluse reciproc în `_mixed` și în renderer-ele private. Detectarea unui marker orfan este o clasificare de refuz, inclusiv după eliminarea atributului; nu o permisiune. Captura/pinned refuză înainte de portul owner și de I/O selectat. C fără marker rămâne neschimbat. Defectul inițial a fost observat static, nu afirmăm o scurgere operațională.
- `project_mission_pump_http.presentation`: binding C registrat, exact p/c/MID, pin și witness/claim binding originale, consumul independent, sesiune/STOP/expirare, metadata goal._current și hand._claim, observații independente, anchor bytes pre/post. Fără acces la DB, draft, root/conținut, fișiere rezultat, sursa calculatorului sau producător. App citește numai șablonul HTML, adaugă 4 atribute opaque și revalidează înainte/după; nicio autorizare de /, /static, listener sau START.
- `static/ui.js`: prezentare izolată, token lexical deja asociat independent, montare privată explicită, nu autentificare publică. Inițial neutru HOLD; un click manual cere GET terminal exact. Format compact strict: constante identice NZ539, counts 7/1/1step/1tool/local0/cloud0, H/Ph/Pshaft numeric finit nonnegativ, 4 manifest entries în ordinea MIME fixă, integer bytes 1..16384 per membru, sumă <=65536, SHA lowercase64, fără duplicate/chei suplimentare. Nu există whitelist de manifest A/B.
- Patru click-uri separate: curve.csv, curve.svg, report.md, verification.json. Folosim numai manifestul terminal curent verificat, exact GET, MIME, length, disposition, stream bounded și UTF-8 strict, WebCrypto SHA256, apoi Blob URL atașament explicit și revocare. SVG doar fișier, fără markup, imagine sau preview. Nicio încărcare automată, retry, polling, export generic sau START.
- Marker incomplet/mixat/tardiv, înlocuire/eliminare DOM sau root, schimbare sesiune/peer, lock, STOP, pagehide/hidden, timeout, invalid manifest sau hash: anulare, ștergere valori, blocare fișiere, revocare URL; STOP canon un singur POST {}, solicitat/persistență și terminare neconfirmate. Timp local afișare 30s nu este dovada valabilității permisiunii.
- Neschimbate: producător, formule, descriptor, schema, DB/authority, HTTP routes, generic export_guard (SVG denial), testele originale. Nu există listener, browser real, activare sau execuție nativă.

## Dovezi actuale și cutoff
Nonroot Linux uid1000, source readonly, CPython -I -S -B, env-i, umask0077, audit deny socket/native/OS process/credential/provider access, bounded timeout90s per fresh fixture. Guard SHA256 857eafd863dc7bcdb0f9498ab008f31d8e59c7a0f8a6490ed8fb58b68d189cd5. Nu este dovadă de izolare fizică OS. Node v24.24.0 --permission, readonly explicit files, whole HTML/JS synthetic DOM, real WebCrypto/Blob, fake fetch. Fiecare fixture B inițiat o singură dată pe profil nou și aruncat. 
- PUMP p01 A și p01 B: B real o dată, C permit independent, private marker pozitiv; spies interzic read/source/root/DB/producător și verifică parity DB/anchor/peer/fișiere. F01 p06/p07 inverse: PUMP și RESEARCH reale inițial pozitive, orfan sibling și eliminarea sa refuză renderer/capture/pinned/execute înainte de owner/IO. Negative metadata/pair/STOP/anchor/late HTML PASS.
- HTTP A original actual, 5 GET200, patru corpuri byte-identical cu cele șase fișiere sigilate/4 mostre portabile; 10358 B, H10.2849896312m Ph55.9410871032W Pshaft86.063210928W. HTTP B original: terminal pozitiv, în bucla de atașamente a primit 503, nu 200 (line57); nu se poate afirma toate 4 corpuri. Cauza exactă neconfirmată, nu schimbăm HTTP C sau producător. Log brut păstrat; diagnostic observativ pe un profil distinct (nu replay MID) a întâlnit ScopeError STORE_ERROR la execute line442, B a revenit HOLD înainte de C, fără calificare/efecte finale confirmate. Trace poate adăuga overhead; nu atribuim cauza fără probă. Oprit B, nu retry/adopt/reset, B HTTP acceptance HOLD. Separat A negative și vechile scopes/STOP au trecut.
- Node 15/15 noi inclusiv ambele seturi (A 10358 B, B 10378 B) și 132/132 originale, D standalone PASS. Demonstrate în VM cele patru fișiere exacte pentru fiecare manifest diferit, nu declarăm browser/native. A H10.2849896312, B H8.69162028856; SHA obținut din bytes mostrelor reale pin-uite NZ538, nu folosite ca whitelist în UI.
- Python 18 PASS / 2 FAIL actuale, zero audit denials; prima nereușită HTTP B și diagnosticul B distinct rămân FAIL, nu sunt eliminate din rezultate. Alte oracole Python neenumerate NOT_RUN. Nicio acceptare end-to-end B până la verificare independentă; nu se lărgește mandatul. 

### Executări Python (log brut SHA256; exact selector)

| Grup | Selector | Rezultat | SHA256 |
|---|---|---|---|
| bdiag | `test_project_mission_pump_http.PumpHTTPBTests.test_s01_actual_get_terminal_four_attachments` | FAIL | `1c05d3d6f967be10a61fb2cb830f67ee4ad6d41bc532eb7be80937d317c5a17e` |
| httpa | `test_project_mission_pump_http.PumpHTTPTests.test_s01_actual_get_terminal_four_attachments` | PASS | `48e1585805083976062fb0abfc014d9005ba6c620292e9f1f448e140d94f566c` |
| httpb | `test_project_mission_pump_http.PumpHTTPBTests.test_s01_actual_get_terminal_four_attachments` | FAIL | `22fff5ecd51a5e1bb20c409eaa14dcd382e69bc797f00d4a44fdefb7aea43229` |
| httpneg0 | `test_project_mission_pump_http.PumpHTTPTests.test_s02_foreign_and_malformed_before_owner_io` | PASS | `6a2744fd7f435579c9d48958d478333e879ab4330697451dcc09301e3b84e178` |
| httpneg1 | `test_project_mission_pump_http.PumpHTTPTests.test_s05_late_nonselected_tamper` | PASS | `52425bb75567d2e35cc8294648f8728d598aa1a54628dfd0fab307a7aca34427` |
| httpneg2 | `test_project_mission_pump_http.PumpHTTPTests.test_s06_late_stop_during_terminal_export` | PASS | `cd7ebac20d6c5ef65ba36c707d39f6a18d1a8e755f40bc184b8eb13a8f673e1f` |
| httpneg3 | `test_project_mission_pump_http.PumpWireTests.test_s17_late_second_protected_read_exit_loss` | PASS | `8079838c5d43b2e3fc7ba5883fb5d77e20f4e68e4ff2ca151e82570e6390396e` |
| oldstop | `test_stop_admission.StopAdmission.test_h02_14_ordinary_route_and_ordinary_stop_parser` | PASS | `eccf8a193c183c38dc35d9fa3591f2cad40fe1c13141c1d46558950b37ea893c` |
| p01 | `test_project_mission_pump_presentation.PumpPresentationTests.test_p01_actual_private_renderer_no_selected_content_public_denied` | PASS | `90e32c39aa5a8abf24ee79dafc81f6cc8c52b6d2666901524ad09549a3f09621` |
| p01b | `test_project_mission_pump_presentation.PumpPresentationBTests.test_p01_actual_private_renderer_no_selected_content_public_denied` | PASS | `1b04f33c1b74105aed42bf6a6c1193bc8615c987bd737f96bd3e80545f838b1f` |
| p06 | `test_project_mission_pump_presentation.PumpPresentationTests.test_p06_research_orphan_is_sticky_before_owner` | PASS | `eab36d405600376c75ca54a950750a317d5a49cd45049b04e36da405d814feba` |
| p07 | `test_project_mission_pump_presentation.SiblingResearchTests.test_p07_pump_orphan_is_sticky_before_owner` | PASS | `0cf5e7d34123bdfe2c4b0714225f988484a7fd61d9cc6d8d266a2b50abcd19a4` |
| p2 | `test_project_mission_pump_presentation.PumpPresentationTests.test_p02_orphan_wrong_modes_and_owner_drift` | PASS | `c56c4def956eb09674475b1b313d92938ade4f7aa1166b860f56b5285263fa4c` |
| p3 | `test_project_mission_pump_presentation.PumpPresentationTests.test_p03_pair_rotation_and_stop` | PASS | `6edfaeba7dd3dffbe5442716f02709803f526b2886abef19088436118cdfcd73` |
| p4 | `test_project_mission_pump_presentation.PumpPresentationTests.test_p04_anchor_drift_marker_denied` | PASS | `f7735c90d779f23c0246bc0cda0185024399f3a64c173fe0672beed50eb7582f` |
| p5 | `test_project_mission_pump_presentation.PumpPresentationTests.test_p05_late_drift_after_actual_html_read` | PASS | `30c5794aeacd41815900adc19cc19e6479685b81e04a7c75f35041a6430851a3` |
| res | `test_project_mission_research_presentation.ResearchPresentationTests.test_p01_actual_private_renderer_no_selected_content_public_denied` | PASS | `e0cbb63ea63bbb5077b677e166d9f38fe7ecd1dffac0809561405b53bd318719` |
| reshttp | `test_project_mission_research_http.ResearchHTTPTests.test_s01_actual_get_terminal_four_attachments` | PASS | `f203306e49b55555139c2638e93e554b237782a0ff8689c99f7ed742691e20c6` |
| soft | `test_project_mission_software_presentation.SoftwarePresentationTests.test_p01_actual_private_renderer_no_selected_content_public_denied` | PASS | `ec0176ecab86dd631125e4ed9ad8c142420f8bc89015584f153b0dd7899d63d3` |
| stop | `test_project_mission_pump_http.PumpWireTests.test_s18_canonical_stop_latch_before_owner` | PASS | `f08fa3561509cc2100bcc908492ea1b2b52d7f073f44c8f24a46225ad47b8e5b` |

### Executări Node (exact fișier original, cu excepția noului oracle)

| Test | PASS | SHA256 log |
|---|---:|---|
| d | D PASS | `9f1037f83c77217c4131a2b24efaf50468eb53fda1c09fef8f60fdae4e8695cd` |
| test_adaptive_budget_preview_ui | 7 | `0cad1cdd188bf0835795363a49f259c1eb38f876804cec77ed6bbbc0547f0743` |
| test_initial_director_budget_ui | 7 | `1b5a4218854eec203e4910ceddfdba9a18cdb2a470f59a204350b94f5b599b25` |
| test_integrated_i5_ui | 5 | `593984dba876b1d31ed7f051d233f194445be7c8d7376ec04e7790c8ada0d078` |
| test_offline_isa_export | 7 | `309026b0cc9991b88b5937252a2d417d818dc6343cbe35f42992f575a9bd636d` |
| test_project_append_note_ui | 7 | `d28d28f076d7dc3d93859b530ea7664298436c157d94c253dc80eb6479ec55ac` |
| test_project_context_preview_ui | 7 | `c1b28dacec5c13b29b4f8f1eb0265bc498c2c995ee47f1753b1156dff85b538a` |
| test_project_create_conversation_ui | 7 | `ba4fe05c1610597265e8bf4857fa02bc2dc49a111eca7233b2b53d148047bfa4` |
| test_project_fixture_draft_ui | 7 | `e4adcb8f45c98b450c48fa9228c6b28949a498366625618c012b78c0fc28be16` |
| test_project_goal_preflight_ui | 8 | `114d1f4a8dedf3e3bddee1b95e71efdf3b8254d5ef2b3a0da9bcb519a606416a` |
| test_project_mission_execution_ui | 8 | `9be2ed32291fb01c7a89c0c12a126fc4506a827369631e10b13c89a6eb1bd892` |
| test_project_mission_handoff_ui | 13 | `dc6325be8fd66935b53792885351236db9ed96238aa11c841faea59205285b41` |
| test_project_mission_pump_ui | 15 | `494a613de7e742a2bd70ac1f5aecb5cb81821b1f43293f51f07b259e7fef8533` |
| test_project_mission_research_ui | 12 | `73e3d7811c3cf9b3d879b0b18cbb20a19fd70a9f06a5e398b1592ed2571ffa1a` |
| test_project_mission_software_ui | 10 | `9e8cad8e9b3ee36ec0899e6dfec7e1b35b97622a8f4baaa91072d0ca3406f699` |
| test_project_read_only_ui | 20 | `a834cc17fc324df6469602d1c6161e80f87aafa60f224c2d4600846048fa27c6` |
| test_project_registration_ui | 7 | `6f6ad9c793d13a1bc8e9c697a23ee1b75f189f8a9b990dc0329f8bd0ae8f43a5` |

Rulare dezvoltare distinctă 14/14 înainte de ultimele întăriri: 0c3122a33b102bfe8884e0bc093e6651d065cd2873dcccf4ad99934ad34b264d.

235 bloburi originale stadializate exact, 229 identice după modificări, 6 modificări permise, 3 adăugări. Verificarea integrală a tree-ului Git la publicare este distinctă de staging. I6 UNKNOWN/HOLD NO_REPLAY; B467 HOLD; Learning OFF · Restricted · Free-only · Decision2 OFF.
