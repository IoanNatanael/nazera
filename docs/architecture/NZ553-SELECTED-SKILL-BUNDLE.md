# NZ553 — Bundle selectiv de skills TEXT-ONLY

**GO_SYNTHETIC_SELECTED_SKILL_BUNDLE / HOLD_RUNTIME_ADMISSION.** Componentă
detașată, fără conectare la Director, memorie, motor, UI sau niciun furnizor.
Nu instalează, descarcă sau execută skills. Cele zece carduri originale au
licența `REVIEW_REQUIRED`; verdictul pozitiv din teste este exclusiv
`REVIEWED_SYNTHETIC_ONLY`, nu dovadă de licență sau eligibilitate operațională.

## Contract

- `select_bundle(issuer, approval, project_id, conversation_id, category,
  raw_catalog, cards, budget)`: un port independent `BundleAuthority`,
  un `BundleApproval` înghețat, 1–3 `CardPin` ordonate explicit, tuple
  `CardInput` cu JSON canonic **bytes**, un singur buget canonic. Nu există AUTO
  sau fallback. ID-urile de proiect/conversație/aprobare sunt distincte,
  hexazecimale de 32 caractere și sintetice.
- Aprobarea din exterior fixează manifest/content SHA-256, canonical
  host/request/review SHA-256, fiecare plafon de context, bugetul și plafonul
  agregat. Catalogul original este fixat și ca octeți și ca inventar. Codul
  validează, nu emite aprobări; identitatea portului și proveniența review-ului
  sunt premise sintetice externe, nu o autentificare a unui operator real.
- Toate formele, pinurile și bugetul sunt verificate **înainte de prima
  selecție**. Se reutilizează `reg._catalog`, `_host`, `_budget`, `_review` și
  regulile dimensionale originale. SOFTWARE → engineering; ENGINEERING →
  engineering; RESEARCH → research; SECURITY → security. Host-ul fiecărui
  card are scope_id = conversația exactă și aceleași grant_ref/policy_ref
  **și hărți**, ruta local/data LOCAL. Restricted, Free-only, Learning OFF,
  Decision2 OFF, STOP false. Topic/capacitate pot varia exclusiv în intersecția
  originală; nu se propagă capabilități, chei de grant sau autoritate agregată.
  Martori/review/licență sintetici distincți per card, martor unic de buget.
- `available = window - occupied - generation_reserve - framing_reserve`.
  Occupied include obiectivul, memoria și orice alt context deja rezervat;
  framing_reserve acoperă **întregul** envelope, nu se multiplică per card.
  Fiecare upper ≤ context_cap; suma ≤ plafonul independent agregat ≤ available.
  Plafoanele sunt furnizate și aprobate independent, nu măsurători ale
  tokenizerului. Nicio trunchiere sau reducere optimistă a rezervelor.
- Copii canonice imutabile înainte de callback; la fiecare `reg.select` se
  decodează copii noi, cu același buget. Un apel real per card valid. Aprobarea
  rămâne același obiect, cu snapshot valoric strict; fiecare observație este un
  obiect nou distinct, de tip și valoare exactă. Verificări înainte/după fiecare
  selecție și înainte de returnare. STOP este dovadă din port, nu un latch nou.
  Orice revocare, rezultat schimbat, tip incorect, excepție sau neconcordanță
  ⇒ `BundleHold()` fix, fără conținut sau diagnostic per card; chiar dacă
  primele carduri au trecut, nicio secțiune nu este eliberată parțial.
- Rezultatul `SkillBundle` conține numai secțiuni frozen/tuple cu text DATA
  original, pinuri și proveniență sintetică, plafon per card și sumă/reserve.
  Validarea rezultatului compară toate câmpurile, inclusiv tipurile,
  cu forma existentă a registrului și textul aprobat. Limite de intrare:
  catalog ≤48 KiB, host ≤4096, request ≤1024, review ≤2048, budget ≤1024 B,
  ≤3×2048 caractere text; envelope serializat canonic ≤16 KiB.
  `actual_token_count=UNKNOWN`, `runtime_eligibility=NOT_VERIFIED`,
  `admission=NOT_AUTHORIZED`, `operational_status=HOLD`,
  `operational_authority=False`. Niciun prompt sau execuție.

Acest contract presupune un emitent cooperant independent și observații
curente; nu poate demonstra actualitatea dintre ultima observație și o
acțiune viitoare. Nu transmite autoritate, nu este protecție împotriva
modificării arbitrare a procesului Python. Viitorul pas separat va compune
o singură căutare de memorie scoped și bundle-ul în previzualizarea LOCAL
advisory (obiectiv, memorie și skills marcate separat DATA), într-un buget
comun al întregului context. Nu se modifică interfețele NZ464/NZ513 și nu
se admite inferență pe baza acestei dovezi.

## Rezultate reale ale fixture-urilor

Fiecare caz: window=2048, occupied=512, generation=256, framing=128,
available=1152; plafon independent per card 384 (nu tokeni măsurați).

|Categorie|Nominalizări în ordine|Sumă|Caractere/B text|Apeluri reale select|
|---|---|---:|---:|---:|
|SECURITY|evidence-validation|384|320|1|
|ENGINEERING|engineering-analysis, mission-planning|768|621|2|
|SOFTWARE|python-review, regression-design, mission-planning|1152|897|3|
|RESEARCH|technical-research, report-writing, context-selection|1152|900|3|
|SOFTWARE +1|aceleași 3, 385+384+384|1153|0 eliberați|0 (HOLD)|

Sunt folosite efectiv cele zece carduri originale analizate de registru;
niciun text/clasament nu este inventat. Testele au pinuri host/request/review
și buget înghețate în literal, construite independent din date fixe, plus
probe negative cu martori sintetici coerenți dar nepermiși. Drift după
selecția 1/2/3 sau chiar la ultima observație, STOP, observație reutilizată,
rezultat fals și refuzul celui de-al doilea card întorc numai HOLD.
Copiile mutate de selector nu afectează următorul apel.

## Identitate surse și execuții

Bază exactă: `52238a111d176fa55b0630d85bc9388a343a029f`.
631 bloburi originale; numai trei ADD. 143 bloburi originale de cod/test
stagiate și verificate git hash-object înainte/după. Fără modificări la
catalog, registru, context, teste anterioare sau runtime.

|Fișier original|Git blob|
|---|---|
|skill_registry.py|4d22ee19018242a54528788886a0673fcab784ba|
|skills_catalog.json|6a7592d4259111f3178b975abefb423f5600cab9|
|project_context_packet.py|6c9d0b0b49edcb27641dbd60b9870188dd03387c|
|project_local_context_prompt.py|84fe33c656bed2107923362ae38688a985c857fd|
|tests/test_skill_registry.py|61c868d56a63df0b1b2e31c8e2884ca817cc521e|
|tests/test_project_context_packet.py|86bb9026d66892508d32095d935c719ce303d65a|
|tests/test_project_local_context_prompt.py|916a85e86ce1d2ca8720fde234891259cd134369|

Catalog raw SHA256 `5bb4e35ed1c67c801f44d8a01c50f28c12f948f1fe5a5cb8039894fb83d49984`;
inventory SHA256 `d56f106a6e734fc66ff757c5a36bf66b0ae78b41f65965bb7157a4c0b686cab6`.
Bundle source SHA256 `30f4c7452c3beac58409ca2435b15be09c22ebebd9292f8ff41f74d5449dd294`;
test source SHA256 `83bf82ebbab1a3991b247fac308122c24cc8eeb6d6b08fb197a8f07de4d3296b`.

Linux nonroot UID1000 Python3.12.16 SQLite3.55.0; env-i, UMask0077,
-I -S -B, surse read-only, fixture/cwd distinct per selector, timeout 90s.
Audit înainte de importul produsului; refuz rețea, proces, native/ctypes,
importuri modele/provider/credential și acces fișiere în afara fixture,
sursei read-only și stdlib. SQLite refuzat complet pentru noul modul și
registru; doar baza sintetică studio.sqlite și memory.sqlite autorizate
în regresiile existente de context. Nu este calificare OS fizică.
Guard SHA256 `c212664e6581ea58884eb63de712c32812f9788a2270319c8377258eea52036e`.

**52/52 PASS efectiv**, 17 noi +20 registre originale +7 context packet
+8 local prompt originale. Zero FAIL, ERROR, SKIP, audit denials.
Regresia prompt existent a produs efectiv 1939B, 1 draft/3 hits/1 skill,
bound 3456/4096, paritate True. Nu au fost rulate alte campanii istorice.

|Caz|Selector exact|Rezultat|SHA256 log brut|
|---|---|---|---|
|new1|test_project_skill_bundle.BundleTests.test_01_security_one|PASS|1d7255b452e6ee306eb7e6a399a3524f598909ee5f01ad3869dbec58b53cedfc|
|new2|test_project_skill_bundle.BundleTests.test_02_engineering_two|PASS|4cc1295cc04254b8122c7f43ba5f413b1c1da84719564bbf64d3d5fab4f7080d|
|new3|test_project_skill_bundle.BundleTests.test_03_software_three_at_equality|PASS|e6fe15330068323502609a49d6509934c98a1e52d725744fdf5892f4d2708280|
|new4|test_project_skill_bundle.BundleTests.test_04_research_three|PASS|dde8baca9b3d6fde4f7f3d2c636211aef6b4e2be501fbb37efddb1cbfc065ac6|
|new5|test_project_skill_bundle.BundleTests.test_05_aggregate_plus_one_even_if_each_fits|PASS|b779d724a0993a5cd6c778f4622d21970f21d47e22637ee7c0c240d7c9ecbba2|
|new6|test_project_skill_bundle.BundleTests.test_06_duplicate_card_and_witnesses|PASS|103b4c3083f09855f177a3e4138beb15959005f31db721657b77a82e5d1d506f|
|new7|test_project_skill_bundle.BundleTests.test_07_foreign_pair_category_and_scope|PASS|14236e1240e38184589424e73f94d4c3c0c5c7526111281ea0e2ad54a94fdfcf|
|new8|test_project_skill_bundle.BundleTests.test_08_host_and_policy_modes|PASS|c70cd618d298d5e4047062ddf586afb337ce3d011cf07a1ddf361f3b9663950c|
|new9|test_project_skill_bundle.BundleTests.test_09_review_and_explicit_nomination|PASS|dfc08a5ddf1bc2657f218a35d779f64fde20c46d5bb2135d3a68a6506e7cbb59|
|new10|test_project_skill_bundle.BundleTests.test_10_catalog_rehashed_tamper|PASS|b2410f63c1a427ae370337fb73df0e10928e5b5649db1842ea738d8f6f365c10|
|new11|test_project_skill_bundle.BundleTests.test_11_malformed_type_canonical_and_budget|PASS|0739afb11469e7e6aa1b37086b24759bd09cc9180c6e3caa35ea60409dd0114c|
|new12|test_project_skill_bundle.BundleTests.test_12_forged_result_and_kth_denial|PASS|cc3b4da8da77465a1fddb4397711ee668725a6702fb742a50d63db523585fb2f|
|new13|test_project_skill_bundle.BundleTests.test_13_mid_select_and_final_authority_loss|PASS|81c5cea1e141dd28f6ea9032c73c1d58bb7990a89b6269452ec3571258459b8a|
|new14|test_project_skill_bundle.BundleTests.test_14_missing_or_reused_observation_and_pin_identity|PASS|8d33336049e96fe106448cf91c7b3d064c775c758a1d1f6567971cd3a7934ce0|
|new15|test_project_skill_bundle.BundleTests.test_15_per_card_pin_and_approved_aggregate|PASS|fc1bb40f27612cc0355595762d1a4f161942fb80012a0156ffd6896eed8a7642|
|new16|test_project_skill_bundle.BundleTests.test_16_selector_mutates_its_copies_no_effect_on_next|PASS|22ada504649f95e5175cd70ab7423a0abe596bcf026ac1b5258db3557d5bc264|
|new17|test_project_skill_bundle.BundleTests.test_17_detached_no_io_and_unbounded_result_refused|PASS|8722ed03b7da88a31262244ee69877837d36c9088e8b883471ebf2cad9f15b66|
|old1|test_skill_registry.BuiltinSkillsTests.test_exact_inventory_and_independent_digest_pins|PASS|33568f84621923d3ca07d70115a7c21ae4bf17fae808fdf1fd3366a39bea762b|
|old2|test_skill_registry.BuiltinSkillsTests.test_positive_single_exact_synthetic_selection|PASS|51aeea7b07744ab39f498c0a78ac70bdf1d70484133661db6f7af9c93824b6aa|
|old3|test_skill_registry.BuiltinSkillsTests.test_other_exact_card_with_separate_pin|PASS|54401bfd9f49a6c1bd345b11bee7c671bd4da15608657457f9c9eede10e6e7df|
|old4|test_skill_registry.BuiltinSkillsTests.test_default_and_unknown_review_license_eligibility|PASS|125744771ff0b565976376224933f47e6517acdd57d78a86f772b5eb99c7996a|
|old5|test_skill_registry.BuiltinSkillsTests.test_tamper_content_and_recomputed_hash|PASS|6ed0645d832eb0fa47edf446decab35203918c73b30d090c9fbd370c1ff0171e|
|old6|test_skill_registry.BuiltinSkillsTests.test_changed_version_and_unrelated_manifest_change_hold|PASS|4923a04a69232a15017acd30fb7f5e02e68a80da2106b1adb129cd1fc865917e|
|old7|test_skill_registry.BuiltinSkillsTests.test_changed_catalog_pin_or_card_pin_or_self_approval|PASS|ff9a24e9e20424a12b3fefa7cf14c8a98ed8eb429cc122443546841a58407b2e|
|old8|test_skill_registry.BuiltinSkillsTests.test_scope_topic_and_exact_unknown_no_fallback|PASS|875422cb2408b2fd9b5e486d92040c87e1e2fe8dc22ee68409fa018b13be99ab|
|old9|test_skill_registry.BuiltinSkillsTests.test_model_cannot_expand_current_task|PASS|07df9c36b663d4df48e717c58640855b6c74180319ee1ccb34511a168431f874|
|old10|test_skill_registry.BuiltinSkillsTests.test_independent_current_host_and_budget_binding|PASS|c1e157c76ddb0866ddf9921e628db38ec674fa92d705f1f0ded62a8dc43ca2bf|
|old11|test_skill_registry.BuiltinSkillsTests.test_policy_and_grant_intersection_even_with_matching_review|PASS|7580874622f69cab3db09162ba6862850fe066f1eecfdb540ac8dfaddf405410|
|old12|test_skill_registry.BuiltinSkillsTests.test_stop_unknown_route_cost_learning_decision2|PASS|54e4b081658f85b8df6f8a09e5ddddc3949ec9f64f559c87c695e4780eccc908|
|old13|test_skill_registry.BuiltinSkillsTests.test_budget_limit_no_fallback_and_exact_alternate|PASS|889d3a493f74c87f008615e4daf296793cbe34fb581b77db3766056f825f4860|
|old14|test_skill_registry.BuiltinSkillsTests.test_unknown_invalid_budget_and_bool|PASS|9d9b1d9bd628ea9090f1829f51f11e6b803a3bbd9047962364da3f24688a44ee|
|old15|test_skill_registry.BuiltinSkillsTests.test_duplicate_keys_ids_malformed_utf8_and_depth|PASS|473a7c3bc1225c906521703dab3ea3726627bdcd89bdc7d82e73c94df70405fe|
|old16|test_skill_registry.BuiltinSkillsTests.test_unsafe_metadata_and_unknown_license_manifest|PASS|03c77013266c2422a7fd3af8d811496089a888b974089bdf35cab44ae10e64c9|
|old17|test_skill_registry.BuiltinSkillsTests.test_content_control_unicode_url_and_byte_limit|PASS|363adaa88157359bf07fe25db14152990fb937a9f31a4779934e85c3f5f6358d|
|old18|test_skill_registry.BuiltinSkillsTests.test_deterministic_order_and_immutable_inputs|PASS|ba437dd9b4be6bd79a74953dc4ec2710bb6b8a43be254d90afcc10ca26b5073f|
|old19|test_skill_registry.BuiltinSkillsTests.test_exact_max_context_and_unknown_actual_token_count|PASS|15ce56620b132213fe3b6dc05b64189e38f6d496810cabcca47e43c2946acd84|
|old20|test_skill_registry.BuiltinSkillsTests.test_no_catalog_self_approval_or_partial_listing_on_corrupt_item|PASS|bdab5402c36ccf83965468531f5a5b8121e82d69960ea2044e81394d782df851|
|packet1|test_project_context_packet.PacketTests.test_exact_project_hits_one_reviewed_skill_and_budget|PASS|94a933a17d56d44454ca4dc5e776c9464099fb796836006cceb4a0293bb444c9|
|packet2|test_project_context_packet.PacketTests.test_wrong_owned_pair_before_root_or_content_and_foreign_owner|PASS|4b4f09265b5ca4a71517548b91a0874da79b533fb637a5e7a766cf69becac5bd|
|packet3|test_project_context_packet.PacketTests.test_unapproved_or_malformed_inputs_stop_before_calls|PASS|7d4becb32e51dea9f1ef9505c0b21e8421430ad65c230f6856447cc07735fa8b|
|packet4|test_project_context_packet.PacketTests.test_combined_cap_and_exact_boundary|PASS|f670c73cb29e104f720f8cea884cb08cb3da0033981af76da1e1350cce6d5e95|
|packet5|test_project_context_packet.PacketTests.test_no_match_denied_and_tampered_skill_or_memory_no_fallback|PASS|8f0bfe350f419ec5010276c0a8847d6d02363029cdf8c32ae8c1d38e53c2a255|
|packet6|test_project_context_packet.PacketTests.test_final_export_owner_pin_and_stop_readback|PASS|84806ece186d137795cc11f7e80d3f7304ddc89c71d26a07d48430ee325d125e|
|packet7|test_project_context_packet.PacketTests.test_exact_limits_no_truncation_or_cross_scope|PASS|cca2da23bce7f33768ab413f20dd892c2a2f99376c6aa1b9eaf121c4db05a145|
|local1|test_project_local_context_prompt.LocalPromptTests.test_01_actual_same_store_and_literal_prompt|PASS|0ccd658fa22fcc4b0e642de65300226b8264e2571d8ff0bbc82770aab5eade6b|
|local2|test_project_local_context_prompt.LocalPromptTests.test_02_wrong_pair_before_root_and_content|PASS|244c6ccc92ba64e9b29580736f30a98f5c9db93e16dc88d83008fccb989b6734|
|local3|test_project_local_context_prompt.LocalPromptTests.test_03_stale_draft_and_wrong_digest|PASS|e7fc2888aa6325ed0d90b2228030851865487eaf79531260d3d91528391de193|
|local4|test_project_local_context_prompt.LocalPromptTests.test_04_combined_budget_and_whole_bytes|PASS|d9d1152976c77a4d8a4071596e4d63a1818bba4c63b558fbc9d4a63f620035f8|
|local5|test_project_local_context_prompt.LocalPromptTests.test_05_tampered_packet_no_fallback|PASS|febf95108ded55944ad285819c53c0fcb3c78c938ecd2f2e5ceac6f444911da6|
|local6|test_project_local_context_prompt.LocalPromptTests.test_06_owner_and_memory_drift_after_actual_compose|PASS|25c8e1a61fb01b92a2fec3ba4414dfaf51a2752ead0947f1ae232025fd1cc743|
|local7|test_project_local_context_prompt.LocalPromptTests.test_07_stop_and_modes|PASS|534ba4a91bdb5dd1deb7a887eeeb3dafb3628bb67f193255b22640fcce5a40f0|
|local8|test_project_local_context_prompt.LocalPromptTests.test_08_secret_boundary|PASS|96a83188220d0129733e8f68669fe9d9654933537b2b79dfecc07fe3555f499a|

Limite neschimbate: Runtime/inference/admission/browser/native/START HOLD,
nicio activare sau calificare reală de provider/licență. B467 HOLD,
I6 UNKNOWN/HOLD NO_REPLAY. Fără replay al incidentelor istorice; fără
main/merge/CI/repin/activare/plăți. Learning OFF · Restricted · Free-only ·
Decision2 OFF.
