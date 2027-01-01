# Starea pornirii NAZERA, pe înțelesul operatorului (NZ681)

Acesta este **doar un afișaj read-only**, nu un gate nou și nu un
verificator. Nu rulează preflight-ul, nu accesează profiluri sau
porturi, nu pornește aplicația, browserul ori modelele.

Din checkout-ul de încredere, după obținerea JSON-ului original
NZ653 sau NZ656, afișează-l cu:

```sh
python -I -S -B tools/operator_rehearsal/current_readiness_view.py --platform linux < linux-preflight.json
python -I -S -B tools/operator_rehearsal/current_readiness_view.py --platform windows < windows-preflight.json
```

În Windows, măsurarea originară NZ656 trebuie efectuată într-un CMD
interactiv, fără administrator, conform `WINDOWS-TARGET-PREFLIGHT.md`.
Nu redirecționa stdin/stdout/stderr ale **măsurării native** doar pentru
a obține JSON: ar strica verificarea handle-urilor consolei. Copiază
ulterior JSON-ul în fișier și rulează afișajul separat.

Pentru exemple fără măsurare:

```sh
python -I -S -B tools/operator_rehearsal/current_readiness_view.py --platform windows --demo
```

Rezultatul este marcat vizibil ca **DEMO SINTETIC**, fără valabilitate
asupra laptopului. Exit code 3 este intenționat în toate cazurile.
Afișajul separă paritatea octeților de DACL/owner/lock-uri native,
consolă, port snapshot, profil nou, egress/loopback și browser.
Fără observație nativă, Windows rămâne NOT_RUN.

Pinii sondei NZ653 și NZ656 se referă la pachetele istorice de 773,
respectiv 782 de fișiere. Nu trebuie schimbați pentru a face o distribuție
mai recentă să treacă. Hashul nu demonstrează semnătura ori autenticitatea
unui JSON primit. Afișajul validează schema, pinii și vocabularul cunoscut,
refuză conținutul necunoscut și prezintă numai etichete fixe, fără
a reproduce căi, SID-uri sau text brut.

Pe checkout-ul curent (NZ672–675), am executat măsurările read-only
împotriva distribuției mai recente de 839 fișiere: verificatoarele locale
4/4 și 7/7 au coincis, dar pachetul nu este cel istoric fixat.
Ambele au produs HOLD_EXACT_PACKAGE_BYTES. Windows native și
profilul/izolarea ulterioare nu au fost măsurate în acea rulare.
Acesta este un rezultat real de refuz, nu o regresie a pachetului nou
și nu o nouă calificare a lui.

**START_HOLD / HOLD_CURRENT_START rămâne întotdeauna**, indiferent câte
prerechizite au fost observate. Următoarele probe necesită calificare
separată, fără ocolirea gate-ului.
