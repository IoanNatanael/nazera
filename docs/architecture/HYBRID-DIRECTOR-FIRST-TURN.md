# Director hibrid: primul turn cu transport local sintetic

**GO_SYNTHETIC_INITIAL_SELECTION / GO_SYNTHETIC_LOCAL_FIRST_TURN.** Candidatul
nu activează niciun model, cont sau rută reală. Learning OFF, Restricted,
Free-only, Decision2 OFF. Modul implicit rămâne neschimbat; selecția nouă
este explicit dezactivată implicit. Nu este autoritate operațională.

## Contract și separarea dintre selecție și admitere

`autonomous_tools.director_route` și `tool_ecosystem.route_preview` rămân
istorice: ultimul exclude `zero_price is False`, ceea ce nu dovedește cost zero
pentru UNKNOWN. Nu apelăm acest preview pentru selecția hibridă. Nici o
configurare/confirmare a unui cont sau a unei rute nu este dovada unui tarif.

`hybrid_director.select` este un punct de intrare nou, pur, cu enable explicit.
Un host de fixture furnizează separat un Approval exact, imutabil (sursă,
obiectiv, proiect, clasificare, offline, suită, observație, expirare și digesturi
ordonate), și 1–8 RouteProof imutabile. Nu se acceptă aprobarea din request,
model, registry, deducție din denumire sau din utilizarea unei chei. Digestul
este pin de egalitate cu aprobarea independentă, nu semnătură/permisiune.
Observațiile candidaților trebuie să împartă exact același inventar, grant,
proiect, hard caps, observații cont și rute; doar Directorul și propunerea
prospectivă proprie diferă. Scope exclusiv ISOLATED_SYNTHETIC, step/ordinal 1,
zero istoric al misiunii, STOP false și timpul snapshot egal cu timpul furnizat
de host. Fiecare candidat folosește evaluatorul existent
`adaptive_resource_budget.evaluate` (același model de hard limits, grant,
context, cont/model/shared quotas ca snapshot-ul NZ473; fără ledger nou).
Propunerea prospectivă fixează digestul obiectivului și limitele de context,
nu pretinde că deja există promptul sau execution ID efectiv.

Doar producție/eligibilitate sintetic pozitivă, score aprobat >0 din suita
curentă, FREE literal, zero_price true, no_fallback true, model/route/account
exact și observații proaspete. Pentru cloud, budget-ul verifică inclusiv
entitlement, account/config binding, identitatea şi valabilitatea ferestrelor,
context, plafon rezervare 32768, deadline; filtrul cere separat ferestre
cunoscute shared **și** model. Public + export explicit: Gemini eligibil
preferat, apoi alte cloud eligibile ordonate după scor, apoi local dovedit.
Private/offline: doar local dovedit, altfel HOLD. Fără retry/fallback după
dispatch. Unknown, trial, paid, disabled, stale, inconsistent, exhaustion
și data neaprobată nu pot da pozitiv pentru ruta respectivă. Rezultatul
SYNTHETIC_CHOSEN indică ruta/modelul și costul estimat al **unui** apel;
nu modifică niciun buget. HOLD fără rută.

Aprobarea nu este derivată de select din probe, iar modulul nu are I/O,
secret access, provider, registry, persistență sau admitere. Caller-ul
trebuie să respecte oprirea și cutoff-ul și să obțină autoritate reală
separată. În acest candidat numai harness-ul sintetic conectează selecția
la create explicit; NU conectăm auto/HTTP/UI sau gate real la noua alegere.
Timpul și observațiile sunt fixture, nu dovadă independentă a contului real.

## Dovada practică

Fixture nouă clasică, nu P/READY_ONLY/selected-demo (mode intern engine
`live` necesar pentru Director, **doar** în profil sintetic ermetic, nu live
operator). Goal benign fix 2+2, bugete 4/1/0/1/600. Alegerea locală pozitivă
din contract este transmisă explicit în create; modelul fix din engine
bootstrap este `fixture-inert`. Grant efectiv exact un apel/32768 tokeni,
8 acțiuni, 600s, doar ruta local; ledger inițial gol. Project caps sintetice
verificate de evaluator (nu persistate în profilul clasic). Claim și
begin_decision reale. `at.invoke` face admit_decision → actual reserve/
dispatch → scope/use_model → actual `_invoke_impl` → actual
provider_sink → actual secure_http._admit/ACL/wire/response framing.

Singurul efect local de transport este înlocuit sub request și validarea
sa: opener in-memory, `_FencedSend.send` real cu MemorySocket inert,
`authority.begin_transport` real și actual ledger flag, bytes în memorie,
răspuns Ollama JSON complet explicit încadrat. Nu socket, conexiune, Ollama
sau inferență. Actual quotas.estimate_input și benchmark_policy.delivery;
quotas import refresh_catalog primește numai catalog gol sintetic, ulterior
orice registry lookup sau quota reserve este interzis. Unrelated import
stubs refuză operații, export seam locală bounded din fixture anterioară;
nu califică registry/export real. Verifică URL local exact, model și
format structurat, prompt digest exact în active/effect/ledger, body,
context bound. Usage raportat sintetic 190 input + 42 output = 232.
Actual validate → begin_action → execute calculator → capture/finish_action
→ actual result_receipt și verified_record. Valoare 4.0, unit 1; nu
evaluare de inteligență. Șase evenimente; 1 step, 1 local, 0 cloud, 1 tool;
director succeeded reserved calls=1/tokens=32768, observed calls=1/tokens=232,
cleanup=1, synthetic transport claim=1; calculator succeeded 0/0 observed,
cleanup=1 și transport=0. Prompt SHA-256 observat în ultimul run:
`5fd6bca8040b1d20298719e4e1ab042c75483714a934206d0dad8cdeede3e55c`.
Fără inflight/uncertainty în pozitiv; buget local epuizat, cutoff explicit
paused și eliberare activity, fără încă un efect; nu pretindem misiune
completed. Wrong model, JSON invalid, loss, STOP latch după write: exact
un transport sintetic, ledger uncertain (rezervarea rămâne), pause,
re-entry refuzat. Original real persistent STOP-before-claim test separat.

Gemini este **doar** selecție prospectivă sintetică. Nicio cerere cloud.
Pentru activare viitoare: observație independentă a contului/modelului,
production free/no paid fallback, dovadă export pentru payload efectiv,
actual project/global caps și atomicitate la admitere, păstrarea identității
la sink, strict response identity și metrics (adaptorul legacy permite
unele câmpuri de răspuns lipsă; nu îl calificăm live), consimțământ separat.
Niciun START selectat, HTTP, UI, native sau rollout.

## Oracole și raw SHA-256

Python 3.12.16, SQLite 3.55.0, UID nonroot 1000, umask0077,
source read-only, `-I -S -B`, environment minim, root temporar separat
pentru fiecare selector cu efect. 55s timeout. Guard audit: blocare
socket/process/ctypes/registry/credential/importuri efective și fișiere
în afara source/stdlib/root; ctypes/SQLite import pre-audit exclusiv
bootstrap cunoscut (nu calificare kernel/systemd/native). Fake socket
este obiect Python fără OS socket. Zero audit denials în toate logurile.

| Run | rezultat | SHA-256 raw |
|---|---|---|
| inițial select 1–3 | 3 PASS | ddf449db50591f63ac4ecfacff9928792d2901b7e0618ebdf0f3b8ce4d82855c |
| inițial turn import | FAIL, bootstrap registry.load refuzat înainte de create | 3d8a8115dc6fb99218391c73a91d8c8de77b77e5d55722b91a8780fbd9c48f3a |
| separat turn read oracle | ERROR după synthetic dispatch: result_binding încă absent înainte de action; reader convertește SQL error în reconciliation_required | dc25d017c6f037e857d228c430084e0833e8ef1ef9a3dd014889ca28f7a6c249 |
| profil nou, oracle schema corect | 1 PASS, nu reluarea MID-ului | 67b6b63a4e7ad653761983766fc4aab220f7c6b1a34ff8034079afb1162c98c9 |
| final select 1–3 | 3 PASS | c1961dd81f9ae7a4b54dc74c82363d7eb59060a35044282a241699e343760ce6 |
| final 04 actual turn | 1 PASS | e003df86206339cda874272b8b265a1b95af0cf2cc0e84c46cdbd60c32e0c0e7 |
| final 05 model mismatch | 1 PASS | 1a11f46f88f316829f03be4c530606e32380b0ba12f25bbb66683ac2af34fc27 |
| final 06 bad JSON | 1 PASS | 3696d4457bdc382b8bbec16980683ebe949d8b88c9daa9569c4e90605be1c779 |
| final 07 lost response | 1 PASS | cd28da3766318d31025ae3122788994302e4f222ed390f969f8c433306e0c0a7 |
| final 08 STOP latch | 1 PASS | ee50e98c27c3982bd655a238cfa265728f32cae38179b8729b30cc637602a1df |
| classic unchanged actual closure | 1 PASS | 0175bdbb0520dcc3d80d819b051141d8ef94e241ff9191294f73528cb4861319 |
| classic unchanged STOP | 1 PASS | dd1858cec536aaa027d84ed19c296862a72d7277fa08c970b781844f89c37af2 |
| selected initial import | NOT_RUN missing staged test dependency | 93fa7e747e1ac2f3fdb64b35c0b39ee4b755a457049f0c3d159623c023363e7e |
| selected unchanged actual full closure | 1 PASS, 3 verified downloads | cfac6b655b12bd57f07aef02bb9475e44709d3c85053f9eb794bb6baebe9fe98 |

Initial additional exploratory negative logs also retained: wrong-model
c13db1337dd7d6b6b73da410cbb6fff306b17b2325f355e58448b1434a545c22;
bad JSON 12e7659832765f1e2b95358022edf21d0baa4734bb273179180e9a09bcdf88a8;
loss 41e37fffc1ce910448078074ea768b3e5893df287631943e8d204499d7051d20;
STOP 826d430ee2fde4383622ccd7aa88acd708b4adcad3bf737ae783d0c13c5bb542.
Niciun MID dispus/ambiguu nu a fost reluat. Doar oracle/harness nou corectat.

Final 8/8 noi + 3/3 regresii selectate, zero denials. Original tests,
engine, schema, authority, registry, quota code și toate UI/HTTP rămân
identice. Alte suite și browser/listener/native/model real NOT_RUN/HOLD.
