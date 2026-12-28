# Director hibrid: primul turn Gemini, numai transport sintetic

**GO_SYNTHETIC_GEMINI_FIRST_TURN / GO_LOCAL_QUOTA_LINK_AND_STRICT_RESPONSE.**
Acesta nu este un apel Gemini real, nici dovada unui cont Free Tier real.
Learning OFF, Restricted, Free-only, Decision2 OFF. Nu activează nicio rută.

## Defect observat și corecție îngustă

Pe baza neschimbată, testul actual de identitate a eșuat pentru ambele
răspunsuri (modelVersion diferit și absent): `at.invoke` a returnat în loc să
refuze. Testul trecuse create/claim/admit/transport sintetic; vechiul
`gemini_api._generate_impl` actual efectua settle și publica metrici
înainte de validarea răspunsului. Nu reluăm niciunul dintre acele MID-uri.
Raw FAIL păstrat; nu este un PASS istoric ascuns.

Singura modificare produs: `gemini_api.py`, în adapterul checked atunci
când actual `authority.recheck().action == 'director'`. Cazurile legacy
delegate/review/unchecked continuă pe ramura originală, fără extindere
permisiuni. Nu modificăm authority, quota, schema, registry, credential,
engine, UI, hybrid selector ori teste existente.

Înainte de orice settle/usage pozitiv:
- JSON outer și JSON decizie strict, chei unice, fără NaN/Infinity;
  exact modelVersion autorizat (fără inferență de alias real).
- Un candidat cu finishReason STOP, nonblocked prompt/candidat; text
  final bounded, părți text tipizate, JSON obiect cu contractul deciziei.
  Validarea semantică existentă (acțiune/evidence/args) rămâne în engine.
- Usage obligatoriu: întregi nebool pozitivi input/output/total;
  thought/cache opționale dar tipizate, cache subset input; total = input +
  output + thought; total <= 32768 și output+thought <= maxout, plafon
  input din observație catalog. Orice ambiguitate → ModelUnavailable
  generic fără accept/settle. Nickname sau lipsă identitate refuzată.
- Actual LAUNCH_GATE și current running lease/STOP recheck în jurul
  `quotas.settle` local. Publicare usage și verified numai după validare.
  Nu se pretinde tranzacție atomică cross-store la oprire fizică sau dovadă
  de reset/entitlement a providerului. Nu se adaugă retry sau al doilea model.

## Dovada practică

Fixture distinctă proaspătă classic, intern mode=live necesar modelului
Director, **fără** live operator, listener, P sau selected READY_ONLY.
Goal public explicit `Synthetic arithmetic: calculate 2+2, unit 1.`
Aprobări independente imutabile din contractul hibrid anterior pentru ruta
exactă gemini:gemini-4-hydrogen (un model din limitele existente), cont/proiect
sintetic, FREE literal, zero/no fallback, producție/score/current suite,
shared/model/account windows proaspete. Model window exact limite locale
declarate 5 RPM/250000 TPM/20 RPD, zero observații model inițiale; celelalte
ferestre sunt dovezi sintetice, nu observații de cont real. Hard caps
4steps/0local/1cloud/1tool/600sec, project cap prospectiv 1 apel/32768
tokeni; actual grant 8 actions/1 call/32768, numai ruta Gemini. Public
network false; cloud confirm explicit doar obiectivul public sintetic.
Proiect cap nu este un ledger de proiect nativ clasic.

Selecția actuală `hybrid_director.select`, actual create/claim/begin_decision,
`at.invoke` → actual admit_decision/reserve/dispatch/scope/use_model →
actual `gemini_api.generate` și provider_sink. Legacy route_preview este
real (actual Gemini status/quotas.snapshot), dar metadata externă absentă
și suita/registry furnizate din fixture minim, imutabil logic. Credentials
inert: exact un restore-empty în bootstrap, nicio citire/scriere/forget de
secret real; placeholder inert numai în memorie, nu persistat sau imprimat.
Environment curat fără GEMINI_API_KEY înainte de import. Export seam
strict bounded deja folosită de fixture, nu calificare export registry.
Nicio simulare favorabilă de grant, quota, ledger, request, calculator sau
validare. Module fără legătură sunt inert/refuz.

Actual `quota.sqlite` reserve/model/local TPM estimation și
`quota_execution_links` cu real execution_id; actual
`reservation_matches` → `authority.record_quota` în studio.sqlite;
actual `secure_http._admit/_wire_effect` validează model URL și prompt/body,
apoi opener cu MemorySocket inert sub transport: `_FencedSend.send`,
`authority.begin_transport` și first-byte flag reale la byte sintetic,
zero DNS/TLS/socket OS. Actual _BoundedResponse framing. Headers secrete
nu sunt afișate. Singur succes: 740 tokens input estimate rezervați,
settle exact input raportat 190. Output 42 și total 232, **sintetice**.
Ledger Director reserve 1/32768, observed 1/232, cleanup 1,
transport_started 1 (memory-only). Calculator actual 2+2=4.0, receipt
verificat/digest și snapshots, ledger tool 0/0, cleanup1, transport0.
Usage mission steps1/cloud1/local0/tool1, fără inflight/uncertainty.
Exact prompt SHA-256 al run pozitiv:
`13898ed20718e54803f5a8c6fbd4027257b64704806ef04c9cbd7447db6b6945`.
Duplicate admit refuzat chiar înainte de begin_action; după cutoff explicit
paused slot eliberat, aceleași rânduri ledger/quota, fără altă cerere.

Wrong/missing model, usage missing/bool/overflow/inconsistent, blocked,
blocked candidate, MAX_TOKENS, truncare wire, JSON invalid exterior/interior,
duplicat key, HTTP429 (cooldown real), pierdere răspuns și STOP latch după
primul byte: actual ledger UNCERTAIN, cleanup0, 740 tokens estimate
nerefundate în local quota row legat de același execution_id, slot eliberat
la pause, no replay. Cutoff classic nu este completed_unreviewed.

Race quota pretransport: după advisory preview, în test înainte de apelul
real reserve se inserează prin aceeași funcție reserve 5 prior synthetic
reservations pentru alt MID (100 tokens fiecare, fără transport). Apelul
real reserve refuză la RPM=5; nici un quota link sau receipt pentru
Director, transport_started=0, zero wire. Actual Director lease deja
started rămâne conservator uncertain după failure; nu deducem cleanup.
Nu este o nouă contabilizare provider sau un concurrency proof general.

## Calificare și limitări

Python 3.12.16; SQLite 3.55.0; UID 1000 nonroot, umask0077,
source readonly, env-i, -I -S -B, 55s per selector.
Audit deny socket/process/ctypes/real registry/credential/other effects;
SQLite exclusiv studio.sqlite + quota.sqlite sub root privat. Import
ctypes/sqlite înainte audit doar bootstrap existent, nu kernel/native
izolare calificată. Fiecare selector efectiv separat; subcases au profile,
MID și module bootstrap separate în procesul selectorului. STOP test în
proces separat (latch niciodată resetat). Zero audit denials.
8 metode noi (18 profile finale distincte; 1 pozitiv + 17 negative) și
2 regresii originale selectate, toate PASS. Regresia actuală local Director
și selected closure cu 3 descărcări verificate. Nu pretinde live,
browser/listener, proiect-nativ sau calificare provider generală.

Actual local quota store limitează modelul și misiunea, **nu** verifică
account/shared entitlement/price sau atomic project-wide caps. Acele
dovezi rămân doar prospective sintetice. Un răspuns Gemini real cu
modelVersion alias necesită o politică distinctă verificată, nu fallback.
Un transport fizic și propriile facturi/cote ale contului rămân HOLD.
Nu repin, integrare, activare, merge ori I6 replay.

## Raw SHA-256

| Run | Observed | Raw SHA-256 |
|---|---|---|
| baseline02 | 1 test FAIL / 2 subcase FAIL (wrong + missing model; old adapter accepted) | 227d0063acbc738fc81f4414c3e0afe1f486224d1040e45e6ad6ec5a56067d4f |
| first01 | 1 PASS, first corrected qualification | 9ab418d22f84114ca6708e58a1c50b8dc2f89513e37c9be17a71184d134d4b3f |
| first02 | 1 PASS, first corrected qualification | 1d20f0e938b4b0439c47c4ab4c4d78f502643eebe8e60ea5cf414c9921ef1868 |
| first03 | 1 PASS, first corrected qualification | a821211832b5d84118defe96e0e3d27f1fe1516328008ed641895796e5fd420a |
| first04 | 1 PASS, first corrected qualification | 09c9f72bfdcefe5c2cbbb1c238920815c9eede115005959bab6b8a0f47ebdfb9 |
| first05 | 1 PASS, first corrected qualification | a7c82f54c990434d4981df1af7e2346f39705857b65356eaa80f33c24ffbefe0 |
| first06 | 1 PASS, first corrected qualification | 12958f06293ce948e773bf17ddf9b34b7e12d610af26e7e2ba0217aa9bebab71 |
| first07 | 1 PASS, first corrected qualification | 5528941e01f8b14af4b6065980636285d72e946aedc5d9dcde83170b546c8f79 |
| first08 | 1 PASS, first corrected qualification | 1b4a61778c9b0dd65c1780a924f69870d45e258697dc17fc02ea8ab66d1cad60 |
| final01 | 1 PASS, final candidate | 65f973fe35d3beca37bd93494d85f959ac93799050f8ecee37836742b1dec9c8 |
| final02 | 1 PASS, final candidate | 3b665140dff28a193d3691ad79b548abd4cb5f4a53fa035c84635804324b5af7 |
| final03 | 1 PASS, final candidate | c1d14b4a4d6892e2f04e6a7ec1f953fddb017d588b38f132e3ec5561df1744a8 |
| final04 | 1 PASS, final candidate | 3da3ecf4129242ba179ac8ce5e49743cff7318d51362654d6bc70cec6ebb5455 |
| final05 | 1 PASS, final candidate | 14879c898ce589463c24df563004bdd207bad27c7ba64de55b566147288ea662 |
| final06 | 1 PASS, final candidate | cd1f95f8bb75593ba7ce72c16c342406e986bed6c88370013c82d73b1649000f |
| final07 | 1 PASS, final candidate | bd50a41a400b6cf5d4b25d091f6f5fcb6385080956604d5ca568b74472f4eafd |
| final08 | 1 PASS, final candidate | e7fbf891ea56b773b95fc887d05f23010c0a4dba1f116f2188fb464b0199ddc2 |
| localreg | 1 PASS, original local actual turn | c2290301b3ec653ba3fd1611a5ce46b21438ac7c02e306afb7cac9c8d3ef85c1 |
| selectedreg | 1 PASS, original selected closure | 721d38fbd758d37286f592404ba91fb289b21e82fdf54a3406b2dced105f96dd |
