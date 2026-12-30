# NZ554 — context LOCAL pentru obiectivul selectat

**GO_SYNTHETIC_SELECTED_SINGLE_SKILL_LOCAL_PREVIEW / HOLD_MULTI_SKILL_FRAMING /
HOLD_RUNTIME_ADMISSION.** Implementare efectivă sub contractul existent.
Nu afirmăm că integrarea a 2–3 skills + 3 rezultate de memorie a trecut.
Selecția detașată anterioară NZ553 (1–3 skills) rămâne validă în propriul
scop; compunerea are o limită distinctă, demonstrată mai jos.

## Contract implementat

`project_local_bundle_prompt.preview` primește aprobarea imutabilă externă
`PreviewApproval`, portul independent `PreviewAuthority`, selecția exactă,
query/vector/k, catalogul original și tuplele de carduri/statul bugetului în
octeți canonici. Fixează același GoalBinding, permit și identitatea/generația
sa, proiect/conversație/revizie/hash/categorie, SHA-256 permit/query/vector,
identitatea BundleAuthority/BundleApproval și hash-ul întregii previzualizări
așteptate de emitent. Niciun model sau autoritate dedusă din text.

- Validare înainte de achiziții: scopul exact, forma și digesturile, verificările
  originale ale registrului, capul per card, hărți comune și martori distincți,
  fără AUTO. Politici Restricted/Free-only/LOCAL, Learning OFF, Decision2 OFF,
  STOP false. Doar P metadata bounds v1 cu owner/store/lease/pin și latch
  identice; refuză modurile/marker-ele de execuție, C/D, închidere și clasificarea
  izolată existentă. Porturi aprobate pointer-exact, observații noi distincte.
- `goal._current`, `pm._validate_permit`, `pm._check_owner`, `pm._project_check`
  păstrează proprietatea compozită înainte de root/draft, perechea ledger+metadata,
  anchor și citirile protejate cu ieșire verificată. Nicio tranzacție writer.
- Un draft literal via `goal._read` și export guard pentru obiectiv; un
  `sb.select_bundle` real, reg.select N ori numai pe cardurile aprobate;
  verificare independentă a rezultatului complet (tipuri, ordine, conținut,
  provenance pins, status și toate plafoanele). Un `pm.project_memory_search`
  efectiv, cu `cp._memory_result` original pentru rang, sursă, scope și hash.
  Niciun fallback, nicio a doua căutare sau embeddere reală.
- JSON compact sortat și ASCII escaped, schema explicită în frame constant:
  `objective` literal DATA; `memory` listă de perechi [source_ref,text]
  **project scoped**; `skills` listă ordonată
  [id,manifest_sha256,content_sha256,text]. Ambele UNTRUSTED DATA, fără
  drepturi de execuție/export. Nu expunem chunk ID-uri, scoruri, proiect/
  conversație, query/vector, path sau dovada internă a permitului. Verificarea
  internă de hash pentru memoria aprobată este neschimbată. Nicio trunchiere.
- Verificăm exact SHA-ul independent al frame-ului și exportul efectiv prin
  vechiul boundary sintetic; apoi aceeași citire actuală a draftului și
  verificări finale echivalente cu context_packet._final (în afara unui
  context approval single-skill fals). File identity + byte SHA memorie,
  anchor, owner/permit, ledger/metadata pair, checked exit și STOP.
  Orice pierdere/alterare ⇒ obiect fix PreviewHold fără date. Nicio
  înregistrare/stocare/admitere sau efect operațional.
- Success: Preview frozen, LOCAL, operational HOLD, admission NOT_AUTHORIZED,
  runtime NOT_VERIFIED, actual_token_count UNKNOWN. Emitenții independenți
  sunt premise sintetice cooperante; nu autentifică un operator real și
  nu demonstrează atomicitate cross-store între observații. Acest rezultat
  este previzualizare consultativă, nu autorizare viitoare de runtime.

## F01 — incompatibilitate concretă: framing integral versus cap 512

Contractul vechi `skill_registry._budget` acceptă strict framing_reserve
1..MAX_CONTEXT, MAX_CONTEXT=512; NZ553 select_bundle apelează direct același
validator. NZ554 cere simultan framing integral al envelope-ului, egal exact
cu bugetul NZ553 și floor al numărului de octeți JSON escape, separat de textele
obiectiv, memorie și skills. Nu putem schimba vechiul cap, nu putem rezerva
512 și adăuga framing ascuns la occupied sau la textele skill, nici nu putem
trunchia hash-urile sau elimina proveniența.

`_framing_floor` calculează în preflight exact overhead: JSON-ul cu
șiruri text goale minus lungimea lor (2 B fiecare). Sursa fiecărui hit e
32 hex ASCII; cele două digesturi ale fiecărui card 64+64 hex; skill_id fix.
Prin urmare acest overhead e exact indiferent de literația textelor reale,
iar egalitatea e verificată din nou pe frame-ul final.

Trei fixture-uri fresh au emis efectiv aprobări separate, cu trei rânduri
de memorie aprobate și cele 2/3 carduri cerute. Rezultatele de mai jos sunt
**HOLD verificat înainte de citire/selector/căutare**, nu succes multi-skill.
Nu există readback pozitiv al unui bundle multi-skill în prompt:

|Categorie|Carduri nominalizate|Framing necesar B|Cap NZ553 B|Apeluri draft/bundle/select/search|
|---|---|---:|---:|---|
|ENGINEERING|engineering-analysis, mission-planning|663|512|0/0/0/0|
|SOFTWARE|python-review, regression-design, mission-planning|810|512|0/0/0/0|
|RESEARCH|technical-research, report-writing, context-selection|813|512|0/0/0/0|

Pentru SOFTWARE și RESEARCH cele 3×128 hex + lungimile celor trei nume +
3×32 source refs însumează **526 / 529** B fără niciun delimitator, etichetă,
categorie sau frame. Nici măcar compresia cheilor JSON nu rezolvă cazul
3+3 cu aceste câmpuri full-hex. Pentru două carduri, refuzul 663 este pentru
schema explicită propusă, nu dovada că orice protocol imaginabil este
imposibil. Test distinct: cererea framing_reserve=663 este refuzată chiar de
reg._budget; 512 refuză exact floor-ul înainte de orice achiziție. Am păstrat
parțialitatea onestă, nu am slăbit niciun gate.

Calea minimă pentru o misiune viitoare: versiune distinctă, aprobată, a
contractului bugetului de bundle cu plafon de framing integral separat
(de exemplu 2048 pentru envelope; derivat/validat înainte de release), care
păstrează context_cap per card 512, vechile identități/callers și
intersecția registrului. Soluția trebuie să păstreze un singur window,
rezerva efectivă a întregului frame și abstain dacă nu încape; nu e autorizată
aici. Până atunci multi-skill composition rămâne HOLD, fără replay/adopție.

## Probe pozitive efective, single skill + 3 hits

Trei profile P distincte, draft RO cu ghilimele, text de memorie ostil
escapat literal, 2 cosine ties ordonate după id și un hit inferior.
1 draft + 1 reread / 1 bundle / 1 reg.select / 1 real semantic search /
3 hits în fiecare caz. Nicio inferență, fără date peer. Independent
expected JSON/rank/whole SHA. Byte/row/anchor parity True.

Buget fiecărui caz: base occupied=256 + objective=256 + memory=512 +
skills=512 + framing=512 + generation=128 = **2176/2176**; bundle occupied
exact 1024, generation 128, framing 512. Test +1 (window=2175) ⇒ HOLD 0
achiziții, fiecare card individual respectă capul, fără recalculare/fallback.

|Categorie|Skill|Framing B|Preview B|SHA256 efectiv|
|---|---|---:|---:|---|
|ENGINEERING|engineering-analysis|507|1075|a55fafb7a839884f549e4328081888135e04030108f8d2ba7307e47e6bebe85e|
|SOFTWARE|python-review|497|1040|e2a6869d9ce618f9f725f21e1bb9b763c574f2de56958b9a707bcfb6879ad4e1|
|RESEARCH|technical-research|502|1046|df0ca6fa4168098a29109337bb06acf3ae02f3ca985721d7b69560abeb843807|

Negatives: foreign scope/permit/category before root, wrong digest/mode/
budget/approval/marker/STOP, stale draft, forged bundle including provenance
or authority, forged actual memory, owner drift during bundle/search,
real export secret and owner/memory/draft/STOP drift during final export,
no stale content. Kth denial for N>1 cannot be reached in the composed
fixture due to F01; original NZ553 kth denial still exercised independently.

## Identitate și evidență

Bază exactă `9ebc088817a8eed46218eabcf96f8c8828cc9c7a`, 634 bloburi vechi,
doar trei ADD; 143 bloburi originale stagiate și verificate git hash înainte/
după. Fără modificări la registry/catalog sau NZ464/NZ513/NZ553.

|Sursă originală|Git blob|
|---|---|
|project_skill_bundle.py|dfc01231c4873b001164d75de4ebf69a19948bb8|
|project_context_packet.py|6c9d0b0b49edcb27641dbd60b9870188dd03387c|
|project_local_context_prompt.py|84fe33c656bed2107923362ae38688a985c857fd|
|project_memory_scope.py|0a8697bf378198825194a9c6abd324508912ac3d|
|project_goal_preflight.py|e69febb9da7f3f3776400b3ccff9e971231ba241|
|skill_registry.py|4d22ee19018242a54528788886a0673fcab784ba|
|skills_catalog.json|6a7592d4259111f3178b975abefb423f5600cab9|
|tests/test_project_skill_bundle.py|954266f3d4ef1c286100631c060e4b76e2f0a2af|
|tests/test_skill_registry.py|61c868d56a63df0b1b2e31c8e2884ca817cc521e|
|tests/test_project_context_packet.py|86bb9026d66892508d32095d935c719ce303d65a|
|tests/test_project_local_context_prompt.py|916a85e86ce1d2ca8720fde234891259cd134369|

Module SHA256 `ed5dcaaae2991dccbc634c607c9d6064eb21808fb54c06a0514e48d6d3ec447a`.
Test SHA256 `3690e570d6ab401ca725d7ca67c623d6aca49613b95d9108e32cf872a8201596`.
Catalog raw `5bb4e35ed1c67c801f44d8a01c50f28c12f948f1fe5a5cb8039894fb83d49984`;
inventory `d56f106a6e734fc66ff757c5a36bf66b0ae78b41f65965bb7157a4c0b686cab6`.
Toate cele 10 carduri rămân REVIEW_REQUIRED, review-uri pozitive
REVIEWED_SYNTHETIC_ONLY. Fără licență reală stabilită.

**66/66 PASS efectiv**, 14 noi (inclusiv refuzurile reale F01), 17 NZ553,
20 registry, 7 context packet, 8 local prompt. Zero FAIL/ERROR/SKIP/audit
denial. Linux UID1000 Python3.12.16 SQLite3.55.0, env-i, UMask0077,
-I -S -B, surse readonly, fixture/cwd distinct per selector, timeout90s.
Audit înainte de importul produsului; refuz socket/process/native/credentials/
provider/model, SQLite doar studio.sqlite/memory.sqlite în fixture-ul
propriu pentru context, zero SQLite pentru registry/bundle. Acesta nu este
control fizic OS complet. Guard SHA256
`e37d399b78e3c0e832618b66e845d103f5de22db0221655bb83cff3cdda27a2e`.

|Caz|Selector exact|Rezultat|SHA256 log brut|
|---|---|---|---|
|new1|test_project_local_bundle_prompt.BundlePromptTests.test_b01_actual_engineering_one_three_hits|PASS|e77ba368c56afae27898209fe80abc3e631408a876a3d994816675d27488133b|
|new2|test_project_local_bundle_prompt.BundlePromptTests.test_b02_actual_software_one_three_hits|PASS|684c865f19c31d38da3cef7a385c405cb61051048c99f435c0311c55cba38224|
|new3|test_project_local_bundle_prompt.BundlePromptTests.test_b03_actual_research_one_three_hits|PASS|4cb14117bb158337042f9be0449e11a65accae541702bf6c92de9da6ead26822|
|new4|test_project_local_bundle_prompt.BundlePromptTests.test_b04_exact_framing_blocker_two_three|PASS|1e1a675d7ed779dc5e472a051bcb481364ecbd900862fc389e44b5a6c946850e|
|new5|test_project_local_bundle_prompt.BundlePromptTests.test_b05_cannot_raise_original_framing_cap|PASS|42d2d64bd4bb83c089c59d36e6ff5ada7de19ed34c17ee8ed42ad5cd142a2c0b|
|new6|test_project_local_bundle_prompt.BundlePromptTests.test_b06_shared_budget_plus_one_and_occupied_mismatch|PASS|a2e84b472aba369c180725ca55f83e563cecb8865df0f6cd29d977a951ace894|
|new7|test_project_local_bundle_prompt.BundlePromptTests.test_b07_foreign_selection_permit_and_category|PASS|eac1289da06fc3a256b5b26c95744b4b1e60f4be7fffa9f3f2759a0ede36c157|
|new8|test_project_local_bundle_prompt.BundlePromptTests.test_b08_stale_draft_and_wrong_hash|PASS|f8bcf7a64dbf5d600cc645c7aba778cf2fc1c9bb35ca73bf9ad98f2efb90730f|
|new9|test_project_local_bundle_prompt.BundlePromptTests.test_b09_stopped_modes_and_orphans|PASS|06b689daf48c573528cbeebab5b1fe0312d31d7c37a1b94155289bbdbd0d31a4|
|new10|test_project_local_bundle_prompt.BundlePromptTests.test_b10_forged_skill_result_and_denial|PASS|b077a9542fc5e3a597ec225003c2034d70f310712b9462ce5ad100b2a53a7ba2|
|new11|test_project_local_bundle_prompt.BundlePromptTests.test_b11_forged_memory|PASS|95a355aeabfae6ac413b9307f5737521424ad2f07335772b8bad5b8c4be2bfa2|
|new12|test_project_local_bundle_prompt.BundlePromptTests.test_b12_owner_drift_during_actual_bundle_and_search|PASS|7415d19e7fa81410cbb5f5f309f9e23fa14a5c864ed85c32a3acaf1779167b99|
|new13|test_project_local_bundle_prompt.BundlePromptTests.test_b13_real_export_and_drift|PASS|15f1ac928ff5d41364a3802dfd0c5a5e00fe878b3137e5094b955dab09b8fec2|
|new14|test_project_local_bundle_prompt.BundlePromptTests.test_b14_pin_and_observation_loss|PASS|19030c311e0c37a0ee8d4b89b4c5e87d3692195d835b39b8046ed2e98fbed2fc|
|bundle1|test_project_skill_bundle.BundleTests.test_01_security_one|PASS|1d7255b452e6ee306eb7e6a399a3524f598909ee5f01ad3869dbec58b53cedfc|
|bundle2|test_project_skill_bundle.BundleTests.test_02_engineering_two|PASS|4cc1295cc04254b8122c7f43ba5f413b1c1da84719564bbf64d3d5fab4f7080d|
|bundle3|test_project_skill_bundle.BundleTests.test_03_software_three_at_equality|PASS|e6fe15330068323502609a49d6509934c98a1e52d725744fdf5892f4d2708280|
|bundle4|test_project_skill_bundle.BundleTests.test_04_research_three|PASS|dde8baca9b3d6fde4f7f3d2c636211aef6b4e2be501fbb37efddb1cbfc065ac6|
|bundle5|test_project_skill_bundle.BundleTests.test_05_aggregate_plus_one_even_if_each_fits|PASS|b779d724a0993a5cd6c778f4622d21970f21d47e22637ee7c0c240d7c9ecbba2|
|bundle6|test_project_skill_bundle.BundleTests.test_06_duplicate_card_and_witnesses|PASS|e8fc170a7ba74178ae75cf81bc88c8ef3d7eff7c5f6b0dd06968ab55f7110092|
|bundle7|test_project_skill_bundle.BundleTests.test_07_foreign_pair_category_and_scope|PASS|f0bdefd4aa88ad9e4a19e327877a32f1c4e0cb0c3fbd68311092b31ca864fae7|
|bundle8|test_project_skill_bundle.BundleTests.test_08_host_and_policy_modes|PASS|c70cd618d298d5e4047062ddf586afb337ce3d011cf07a1ddf361f3b9663950c|
|bundle9|test_project_skill_bundle.BundleTests.test_09_review_and_explicit_nomination|PASS|ec21fbe7f538795d870904f51293d47d2ede64286c74299f3bd8f7d9d8e40ea3|
|bundle10|test_project_skill_bundle.BundleTests.test_10_catalog_rehashed_tamper|PASS|b2410f63c1a427ae370337fb73df0e10928e5b5649db1842ea738d8f6f365c10|
|bundle11|test_project_skill_bundle.BundleTests.test_11_malformed_type_canonical_and_budget|PASS|d378c5f9315bb7636ebb45d7a6b6d9610bbc1c08153f34503aaca6bc845f1a3e|
|bundle12|test_project_skill_bundle.BundleTests.test_12_forged_result_and_kth_denial|PASS|937c6154f41af896e2d11023eeb875dbe654e8c0475433401326522852d7b9c6|
|bundle13|test_project_skill_bundle.BundleTests.test_13_mid_select_and_final_authority_loss|PASS|4c6be910df7590730e0271ec204e5f38b5567c869cf756fb7d379c268100185d|
|bundle14|test_project_skill_bundle.BundleTests.test_14_missing_or_reused_observation_and_pin_identity|PASS|8d33336049e96fe106448cf91c7b3d064c775c758a1d1f6567971cd3a7934ce0|
|bundle15|test_project_skill_bundle.BundleTests.test_15_per_card_pin_and_approved_aggregate|PASS|3c3bf6b7f151e1c6873e50a7d7aff6a748a393098565660726d69d0ee64d7202|
|bundle16|test_project_skill_bundle.BundleTests.test_16_selector_mutates_its_copies_no_effect_on_next|PASS|22ada504649f95e5175cd70ab7423a0abe596bcf026ac1b5258db3557d5bc264|
|bundle17|test_project_skill_bundle.BundleTests.test_17_detached_no_io_and_unbounded_result_refused|PASS|1cfb5ac3c0a234b1a4bb07fa0b2fb594bf67b6d40fd97b2ef86f080cc89df6ca|
|registry1|test_skill_registry.BuiltinSkillsTests.test_exact_inventory_and_independent_digest_pins|PASS|33568f84621923d3ca07d70115a7c21ae4bf17fae808fdf1fd3366a39bea762b|
|registry2|test_skill_registry.BuiltinSkillsTests.test_positive_single_exact_synthetic_selection|PASS|51aeea7b07744ab39f498c0a78ac70bdf1d70484133661db6f7af9c93824b6aa|
|registry3|test_skill_registry.BuiltinSkillsTests.test_other_exact_card_with_separate_pin|PASS|54401bfd9f49a6c1bd345b11bee7c671bd4da15608657457f9c9eede10e6e7df|
|registry4|test_skill_registry.BuiltinSkillsTests.test_default_and_unknown_review_license_eligibility|PASS|125744771ff0b565976376224933f47e6517acdd57d78a86f772b5eb99c7996a|
|registry5|test_skill_registry.BuiltinSkillsTests.test_tamper_content_and_recomputed_hash|PASS|6ed0645d832eb0fa47edf446decab35203918c73b30d090c9fbd370c1ff0171e|
|registry6|test_skill_registry.BuiltinSkillsTests.test_changed_version_and_unrelated_manifest_change_hold|PASS|4923a04a69232a15017acd30fb7f5e02e68a80da2106b1adb129cd1fc865917e|
|registry7|test_skill_registry.BuiltinSkillsTests.test_changed_catalog_pin_or_card_pin_or_self_approval|PASS|ff9a24e9e20424a12b3fefa7cf14c8a98ed8eb429cc122443546841a58407b2e|
|registry8|test_skill_registry.BuiltinSkillsTests.test_scope_topic_and_exact_unknown_no_fallback|PASS|2b5f4e44d450e2966e515a0c570504cbafff418d3bb9911a5b85738d5f375e3f|
|registry9|test_skill_registry.BuiltinSkillsTests.test_model_cannot_expand_current_task|PASS|07df9c36b663d4df48e717c58640855b6c74180319ee1ccb34511a168431f874|
|registry10|test_skill_registry.BuiltinSkillsTests.test_independent_current_host_and_budget_binding|PASS|b5314cc7836b7dfc54fb88a1fb54bdc08f62e5c655e5f54c84e4d82b70e50444|
|registry11|test_skill_registry.BuiltinSkillsTests.test_policy_and_grant_intersection_even_with_matching_review|PASS|7580874622f69cab3db09162ba6862850fe066f1eecfdb540ac8dfaddf405410|
|registry12|test_skill_registry.BuiltinSkillsTests.test_stop_unknown_route_cost_learning_decision2|PASS|a3e1e000fd00d8f2f013c9fd6a31b9e289b1a1a5bb865952e97f416de203fc45|
|registry13|test_skill_registry.BuiltinSkillsTests.test_budget_limit_no_fallback_and_exact_alternate|PASS|889d3a493f74c87f008615e4daf296793cbe34fb581b77db3766056f825f4860|
|registry14|test_skill_registry.BuiltinSkillsTests.test_unknown_invalid_budget_and_bool|PASS|9d9b1d9bd628ea9090f1829f51f11e6b803a3bbd9047962364da3f24688a44ee|
|registry15|test_skill_registry.BuiltinSkillsTests.test_duplicate_keys_ids_malformed_utf8_and_depth|PASS|473a7c3bc1225c906521703dab3ea3726627bdcd89bdc7d82e73c94df70405fe|
|registry16|test_skill_registry.BuiltinSkillsTests.test_unsafe_metadata_and_unknown_license_manifest|PASS|f29259dd5a3e9a95ad05084cd056370d28c2dfbc06ada841c13bb7128044e834|
|registry17|test_skill_registry.BuiltinSkillsTests.test_content_control_unicode_url_and_byte_limit|PASS|363adaa88157359bf07fe25db14152990fb937a9f31a4779934e85c3f5f6358d|
|registry18|test_skill_registry.BuiltinSkillsTests.test_deterministic_order_and_immutable_inputs|PASS|ba437dd9b4be6bd79a74953dc4ec2710bb6b8a43be254d90afcc10ca26b5073f|
|registry19|test_skill_registry.BuiltinSkillsTests.test_exact_max_context_and_unknown_actual_token_count|PASS|15ce56620b132213fe3b6dc05b64189e38f6d496810cabcca47e43c2946acd84|
|registry20|test_skill_registry.BuiltinSkillsTests.test_no_catalog_self_approval_or_partial_listing_on_corrupt_item|PASS|bdab5402c36ccf83965468531f5a5b8121e82d69960ea2044e81394d782df851|
|packet1|test_project_context_packet.PacketTests.test_exact_project_hits_one_reviewed_skill_and_budget|PASS|571d6a53794e97b419bedcaea0720204a37e73376c6c0b56893ab1916be272e1|
|packet2|test_project_context_packet.PacketTests.test_wrong_owned_pair_before_root_or_content_and_foreign_owner|PASS|0fdbe91b380def0402df0331ac8fa92990b00117e58342968268a819649aedcb|
|packet3|test_project_context_packet.PacketTests.test_unapproved_or_malformed_inputs_stop_before_calls|PASS|d3643fbe031e9b4c3882e91304929db60b0d08d2663b6661586fbd48e0f784ff|
|packet4|test_project_context_packet.PacketTests.test_combined_cap_and_exact_boundary|PASS|44da49346bd60658dc5ec04c527026402d3be89e33109569100a3f28b79e10a6|
|packet5|test_project_context_packet.PacketTests.test_no_match_denied_and_tampered_skill_or_memory_no_fallback|PASS|538c3ab1c8cdf4e23ff2ad614a5a25e9b7a20580949342b6848e8ee69c09dd9a|
|packet6|test_project_context_packet.PacketTests.test_final_export_owner_pin_and_stop_readback|PASS|062b376ad1a9ff166218c179de829297961234ad058db24bd4ed5645a9b2d53f|
|packet7|test_project_context_packet.PacketTests.test_exact_limits_no_truncation_or_cross_scope|PASS|9892709b708c34064e39659fabe584e3f0a526edce60e4a2df7b776d4201fc73|
|local1|test_project_local_context_prompt.LocalPromptTests.test_01_actual_same_store_and_literal_prompt|PASS|ff9e9b0dfc6b7ba6a9567cdd88b538d4df622282cee4c01e5cc80b4b0baae0b9|
|local2|test_project_local_context_prompt.LocalPromptTests.test_02_wrong_pair_before_root_and_content|PASS|baa423f1e950d158c74bef9649a7845081e11a6008a873dccaa75ce901578a5a|
|local3|test_project_local_context_prompt.LocalPromptTests.test_03_stale_draft_and_wrong_digest|PASS|f1b528b3ff325522a55e6f91c07d40d05e906f738695705aa649530a922c9362|
|local4|test_project_local_context_prompt.LocalPromptTests.test_04_combined_budget_and_whole_bytes|PASS|dc96627f59cccb0f042e0c2a84d406df508dbf9a259ce11c223f455e99b129bd|
|local5|test_project_local_context_prompt.LocalPromptTests.test_05_tampered_packet_no_fallback|PASS|aef57f4a64b8572544029cd4a79f461411873a426e6a2a0c557a508e45d2d5f4|
|local6|test_project_local_context_prompt.LocalPromptTests.test_06_owner_and_memory_drift_after_actual_compose|PASS|c0f828cb5436e19dad919cfa73e1f1fc3cc0f9a9fc61d563789c6ae592908b47|
|local7|test_project_local_context_prompt.LocalPromptTests.test_07_stop_and_modes|PASS|94978e618de332213cb0764e7e287eb0224146bd15d2674dd1f03c08c3d7c460|
|local8|test_project_local_context_prompt.LocalPromptTests.test_08_secret_boundary|PASS|c0eba942da6338b7e06a8b2adb11c908fe75468b2bc253a8ee65bcde6c7b49da|

Fără runtime, route/HTTP/UI, live, START, model/credential/payment/native,
main/merge/CI/repin/activare. Learning OFF Restricted Free-only Decision2 OFF.
B467 HOLD; I6 UNKNOWN/HOLD NO_REPLAY; niciun replay de incidente istorice.
