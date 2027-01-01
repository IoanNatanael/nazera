# NZ683 — Gard R2 socketless pentru clasificarea cererilor

Candidat privat după NZ676 PREBIND_READY. Nu pornește produsul, listener,
browser sau handler HTTP. Nu returnează răspuns wire, pagină, asset, token,
rezultat de import sau autoritate. `CLASSIFIED_SOCKETLESS_ONLY` înseamnă
exclusiv că o cerere sintetică îndeplinește forma și faza; toate rezultatele
au `operational_authority=false`, `live_dispatch_allowed=false`,
`wire_response=false`.

## Fluxul restrâns

Un server identity NZ676 deja clasificat PREBIND_READY primește un
consimțământ separat de sesiune, typed, one-use. Se leagă exact generation,
sesiune, owner, p/c/revision/slot, expirare și observații curente. Intent
R2, marker orfan/pierdut, replay, expirare, STOP și drift păstrează refuzul
fără ordinary fallback. Nu există conversie din date HTTP/CLI în autoritate.
Consimțământul și tokenul folosite aici sunt exclusiv sintetice; nu se
emit credențiale de pairing reale. Registrul este process-local.

| Fază | Clasificare posibilă fără efect |
|---|---|
| LOCKED | GET pagină, CSS și JS exacte, o dată fiecare, după pagină |
| LOCKED + resurse | POST pair exact 33 B, cod sintetic 22 caractere, max 5 încercări |
| PAIRED | GET pagină enrolled cu token sintetic exact 43 caractere |
| SERVED | GET preview exact al p/c/revizie/slot, clasificat o singură dată |
| Confirm/reconcile | HOLD: necesită witness/consimțământ/permit original real, nu există aici |
| STOP | Canonical HTTP/1.1 + JSON exact `{}`, token sintetic paired; numai latch prebind, fără persistență live |

Reader in-memory limitat la 4096 B linie, 8192 B headere, 256 B body.
Nu acceptă pipelining, duplicate, query/encoding, header forwarding/cookie,
scope străin, pairing vechi, rute ordinary sau fallback. Folosește efectiv
`project_file_import_rehearsal._parse` (R1), `http_routes.parse` și
`project_file_import_http.is_route`, cu pinii de sursă verificați. Nu
apelează `R1.handle`, pairing-ul din app, asset renderer sau bridge bind.
Faza LOCKED este serializată în această clasificare; nu califică concurența
wire reală/R1. STOP este un subset canonical mai strict decât parserul
actual effectful `app._stop_exchange`; acesta NU este apelat, deoarece ar
seta autoritatea produsului real și ar încerca răspuns wire.

## Dovadă și următorul seam

Regresii:
```sh
python -I -S -B -c 'import sys,unittest; sys.path[:0]=[".","tests"]; unittest.main(module="test_project_file_import_r2_dispatch_fence")'
```

10 teste noi verificate; 32/32 cumulat cu NZ676 și gate NZ609. Testele
apelează parserul actual R1 și verifică distinct că handlerul effectful
nu este apelat. Nu sunt probe ale browserului, rețelei sau pairingului
live. Sursa app și R1, incluzând gate-ul actual START, rămân nemodificate.

Integrarea viitoare review-uită trebuie să clasifice R2 înainte de orice
bind/ordinary path, creeze un server live distinct numai după aprobarea
exactă și dovada fizică a host/browser/namespace, păstreze actualele
garduri LOCKED/pair/STOP, și utilizeze handlerul real numai cu owner/slot
tipate și witness/permit real. `app.LocalServer.__init__` și `app._serve`
încă refuză R2; R1 structural acceptă numai tipul său Server socketless.
Niciun rezultat al acestui gard nu permite eliminarea acelor protecții.
