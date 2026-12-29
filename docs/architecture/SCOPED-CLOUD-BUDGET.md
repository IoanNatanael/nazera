# Buget cloud agregat atomic: candidat sintetic detașat

**GO_SYNTHETIC_ATOMIC_SCOPED_RESERVATION / GO_RESTART_NO_REPLAY.**
Nu este autorizare de transport/model, activare sau dovadă de cont real.
Learning OFF, Restricted, Free-only, Decision2 OFF.

## Problema concretă și reprezentarea aleasă

Actual `quotas._reserve_scoped` verifică mission_count și ferestrele
modelului; `settle` înlocuiește estimate input cu input raportat.
Nu există asociere proiect/cont independentă pentru classic; nici plafon
cumulativ total token proiect sau comun account/shared pe mai multe modele.

`security_state.RELATED['quota.sqlite']` fixează exact cele patru tabele
calls, external_calls, quota_execution_links, cooldown; snapshot hash
include definițiile și fiecare rând, ordonat rowid. Un tabel separat de
scope nu ar fi acoperit de anchor-ul existent fără o extindere a hostului.
Din acest motiv, **nu** adăugăm un tabel, coloană, DB, ledger sau anchor.
`scoped_cloud_budget.reserve` (default disabled, explicit fixture only)
adaugă exact un calls row și un link pe aceeași tranzacție reală
`HostConnection BEGIN IMMEDIATE`. Link ledger are prefix rezervat
`synthetic_scope_v1:` + JSON canonical bounded cu generation/policy pin,
project/mission/execution/account/config/shared/route/input_upper/total_upper.
Execution ID exact din aprobarea independentă. UNIQUE(ledger,row_id) și PK
existente; verificăm suplimentar bijecție calls ↔ links, exact catalog și
absență legacy/external/cooldown. Scope metadata este însăși asocierea
ancorată, nu un duplicat de contabilizare.

Important: **nu** emitem un link `ledger='calls'` pentru această priză.
Actual `quotas.reservation_matches`, folosit de record_quota/begin_transport,
refuză explicit tagged scope; testat efectiv. Nicio asociere sintetică
nu poate constitui receipt operațional legacy. Nu se modifică quotas.py,
security_state, authority, schema, Gemini, engine, registru, UI sau teste
originale. Nu se modifică semantica de reserve/settle legacy. Dacă este
utilizată accidental o operație legacy în aceeași fixture, drift-ul sau
orice row neclasificat produce HOLD (chiar și după expirarea ferestrei).
Operațiile legacy nu sunt conectate la candidat. Nu pretindem că hostul
classic izolează proprietari ostili sau poate bloca toate mutațiile raw.

## Intrări și limite

Owner este port intern de provisioning independent, nu endpoint, AI sau
input al utilizatorului. Approval imutabil pin-able: exact scope, generation,
source digest, profil/DB identități private POSIX owned nonroot, interval
max 30 sec, 1–32 Intent imutabile. Owner returnează exact aprobarea și
observă din nou identitatea actuală; verificări reale directory/regular
file/inode/dev/uid/nlink/mode, path canonical, anchor existent privat și
fixture STOP absent. Nu se folosește workspace ambient sau ID pentru a
căuta rădăcina. Nu se creează DB în reserve; acceptă numai quota.sqlite
fresh pre-bootstrap existent prin quota.connection reală. Inventar integral
bounded <=128, exact schema, zero unclassified. Path brut nu este publicat
în scope, doar digestul policy imutabil.

Fiecare Intent fixează mission, execution, project, group shared, account
și config, route Gemini exact, limitele misiunii calls și total tokens,
ProjectLimit, Account/Route/Quotas/Window din evaluator existent și
conservative input/total upper bound; total include input + max output
și orice overhead aprobat. Nu se inferă upper bound din prompt sau din
estimate optimist. FREE literal, zero/no fallback, entitlement/binding,
eligibility, freshness/cooldown, context și identity exact; necunoscute
refuz. Același proiect/mission/account/config/shared/model nu poate primi
capuri/legături diferite în aceeași aprobare; nu există circuit de
rebind după persistare. Project cloud calls e min(calls, cloud) şi total
tokens cumulativ; mission calls și total separat. Nu calificăm celelalte
plafonuri de step/tool/action sau orchestrarea reală.

Ferestre suportate: RPM/RPD pe apel și TPM **input** pe fiecare dintre
three scopes: provider + shared group (across accounts/models/projects),
account ID (across models/projects), account+route/model. Toate 3 pentru
fiecare scope obligatoriu cunoscute, restul explicit NOT_APPLICABLE.
Observed used e baseline extern al fixturei, independent de rândurile
locale; nu duplică măsurarea locală. Sumă distinctă per plafon; o rezervare
apare o singură dată în fiecare, nu se însumează plafoanele între ele.
Distinct shared/account positive numai cu identități independent aprobate.
Fără auto reset/rollover, observații expirate, actual token settlement ori
refund. Altă policy nu poate reinterpreta rânduri deja scrise.

În writer lock: validate old anchor, owner/freshness/caps, exact integral
read, duplicate execution reject, compute total+window caps cu noua
rezervare, INSERT calls upper input + INSERT tagged link upper total.
Recheck inventar/owner/caps înainte de commit. Existing host commit scrie
anchor înainte de SQLite commit; fresh guarded read_transaction după
commit verifică own row și toate scopes/caps/current owner. Dacă efectul
commit poate exista și orice readback lipsește: HOLD_UNCERTAIN, fără row
receipt pozitiv, fără cleanup/refund/retry. Readback lost cu row durabil
rămâne contabilizat. Duplicate se refuză inclusiv în proces nou.

## Oracole și rezultate

10 metode noi; a zecea este un singur oracle cu două invocări coordonate
în procese guard distincte, același profil/DB și aceeași aprobare independentă.
Nu se lansează proces din product sau test, nu se reexecută rezervarea
incertă; B verifică refuzul replay/cap/digest. PID diferit confirmat,
același anchor final de restart:
`609011e55efb91ce57745bf9687f47e961eb6eaef03b995bd551b028807585e6`.

1. Project call cap 1: a doua misiune distinctă HOLD; exact 1 call/link.
   Actual legacy reservation_matches false.
2. Total project cap 599: 300+300 refuz, chiar dacă input 100+100 încape.
3. Account/shared across distinct models/projects, shared across accounts,
   baseline extern și model TPM: toate deny a doua rezervare.
4. Izolare independentă group/account: 2 pozitive, 2 rows/2 links.
5. Default, necunoscut, stale, mismatch, inconsistent caps, STOP: zero
   efecte, anchor și rows identice.
6. Conflict injectat **după** INSERT calls înainte de link: actual rollback,
   zero orphans, independent execution ulterior positive, duplicate deny.
7. Actual commit + lost readback: HOLD_UNCERTAIN; row păstrat; fresh owner,
   duplicate și alt policy/cap refuzate.
8. Legacy unclassified / legacy settle drift refuz; raw alter tagged link
   în fixture → actual anchor mismatch, no reanchor.
9. Două thread-uri bounded sincronizate într-un process, SQLite guarded
   BEGIN IMMEDIATE: 1 exact RESERVED, 1 HOLD, 1 durabil call/link.
10. Restart distinct proces la A/B: aceeași aprobare controlată de harness
    (digest înainte de rezervare), uncertain durable, no replay/no refund.

Regresii separate: original Gemini Director t01, original local Director
t04, original selected complete cu 3 download-uri verificate; toate PASS.
Python 3.12.16; SQLite 3.55.0; UID1000, umask0077, source readonly, env-i,
-I -S -B, 55s bounds; guard audit deny network/process/native/credentials,
fișiere externe și DB în afara disposable studio.sqlite/quota.sqlite.
Import ctypes/SQLite anterior audit doar bootstrap, fără calificare
kernel/systemd/hostile-thread sau Windows. Zero audit denials. Raw logs mai
jos păstrează și campaniile preliminare în profile complet distincte;
fără repetarea unui MID incert în același ledger.

## Limite și pasul următor

Nu e atomic între provider external, studio.sqlite și quota.sqlite și
nu este cap real al unui cont. Policy expiră, fără migrare/adopție/reopen
a unui ledger unclassified; fresh synthetic only. Nu este autoritate
selectată: classic nu are association durabilă p/c/MID. Pentru un mod real
nou ar fi necesar owner selectat independent cu acea asociere verificată,
scope account/config și current quota evidence, explicit policy/activation,
binding lease/execution la receipt atomic/accounting, STOP și reconciliere
cross-store; separarea actuală a tagged link de calls receipt intenționat
păstrată. Nicio conectare runtime, provider/model, native, main, CI, repin,
activation sau I6 replay.

## Raw SHA-256

| Run | Observed | Raw SHA-256 |
|---|---|---|
| first | 9/9 preliminary | 306e2763adcbd6d5844c6addf36d7cbb5e1427d539602d34009121a0acc1e7cd |
| final | 9/9 plus direct metadata tamper before final fence | abb148d2d2bf2f77b37acf0c7622fb59173421b034591618dd791a60393de5db |
| restartA | A PASS preliminary | 7f4118d9405c2d4358501ae8a83a8c3c2549d12790e691bbbb67290163326c15 |
| restartB | B PASS preliminary distinct process | 12848c3ad03aa144d462d218b21e111d37d28ce47db6df292d7713cf618d6b10 |
| finalfence | 9/9 final | 51c11e607cbd7e3a972b1dfbd14681050794a45f5b5cbe9aa6cf3c5306685c00 |
| restartfinalA | A PASS final | d309b9b250dfcb0a566584f9da0fa54c6d575e5a63350295eb213954cd9b318e |
| restartfinalB | B PASS final distinct process | ca90dc8bdf120ba25fb8085ecdda4e934132aff2ac16f9d6a0cd1b0b079a248a |
| gemreg | 1/1 original Gemini | a08c11011b57d17617c40196f4ac15d132bc9c0e75fa3d2c5c7f63e7fa5b30b3 |
| localreg | 1/1 original local | 9d3b68d3750fe1519d583958a37d437f788827d9a84fae52eb2b86b391bc2b3d |
| selectedreg | 1/1 original selected | f5ab4a22d9fa48e2587619b88526f90eb974af081f239219f4c9aee303d4f18b |
