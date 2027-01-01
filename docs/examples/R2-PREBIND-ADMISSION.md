# NZ676 — Admitere pre-bind R2, fără listener

Candidat restrâns, nu un serviciu web și nu un înlocuitor al R1. Modulul
`project_file_import_r2_admission.py` implementează registru typed de
clasificare înainte de orice posibil bind, cu încercare/consimțământ
one-use, observații independente, expirare și STOP. Nu alocă niciun socket
și nu schimbă `app.py`, R1, pairing, START sau rutarea actuală.
Chiar și o dovadă typed completă produce doar `PREBIND_READY_ONLY`,
`synthetic_only=true`, `operational_authority=false`, `live_bind_allowed=false`.
`request_bind` refuză necondiționat.

## Ce se leagă exact

Commit verificat: `b2487c00300f716b242d138c093619bc8744a4ed`;
tree `52cb68a4e05951a682dd9e4dca069cae61dc1093`;
manifest SHA-256 `52e3f7e898e3484b16803db20ee83737c394f3baf3ec73c3f1b71395152c417f`.
NZ613 a verificat efectiv inventarul extern complet de 839 fișiere
pentru această versiune, fără pornire. Adapterul recitește independent
cei patru seam-i actuali (app/R1/fixture/CLI) și refuză drift-ul.
Hashurile nu sunt semnături și nu autorizează o repinare.

Autoritatea cooperantă trebuie să furnizeze separat planul aprobat exact,
identitatea manifest/owner/profil/lock/namespace/browser și observații
curente distincte pentru toate cele 13 condiții explicite: sursă, owner,
profil nou, locks, izolare, egress, loopback, browser curat și în aceeași
namespace, port, Restricted/Learning OFF/Free-only, STOP, consimțământ.
Consimțământul este consumat o dată prin portul independent și reobservat.
Nicio valoare HTTP/CLI nu construiește această autoritate; dovezile typed
din teste nu autentifică observații fizice. Registrul este process-local;
consumul durabil rămâne responsabilitatea autorității independente.

R2 are un tip separat, fără socket. Markerul pierdut sau orfan și un
STOP/expiry/drift/loss rămân HOLD, fără reactivare. Clasificarea nu
atribuie acces ordinary nici obiectelor necunoscute. R1 are în continuare
exact tipul `project_file_import_rehearsal.Server`; app.LocalServer și
app._serve refuză R2. STOP-ul pre-bind este doar un latch, nu dovadă
de persistare STOP/ledger sau de terminare a proceselor reale.

## Dovadă și limită

- 10 teste noi efective pentru sursă, tipul real R1, one-use, lipsa fiecărei
  observații, namespace diferită, marker/orfan, replay, expiry, STOP în
  timpul callback-ului și pierderea consimțământului.
- R1 actual: bootstrap Alpha și traseul socketless Alpha trecute în două
  procese fresh, cu inventar independent read-only de 839 fișiere și
  audit care refuză socket/subprocess; app LocalServer rămâne HOLD.
- Nu există bind/port/network/browser/host configuration, profil real,
  provider sau plată. Calitatea izolării fizice nu este calificată.

Comandă de regresie din checkout-ul verificatorului, fără pornirea app:

```sh
python -I -S -B -c 'import sys,unittest; sys.path[:0]=[".","tests"]; unittest.main(module="test_project_file_import_r2_admission")'
```

Următorul pas necesită o implementare R2 review-uită care primește numai
identitatea pre-bind exact clasificată înainte de construcția listenerului,
păstrează R1 neschimbat, reutilizează Handler/pairing/STOP și verifică
namespace/browser fizic în același mediu izolat aprobat. Nu se introduce
acum niciun apel în app sau în host; niciun marker/receipt typed nu este
un shortcut către START. Fără repinare automată.
