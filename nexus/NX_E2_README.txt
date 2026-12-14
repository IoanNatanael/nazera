NEXUS v0.12.0 — NX-E2 / Banc de calificare statică (increment cumulativ)

Include integral NX-E1 şi CCO-01–CCO-08. Nu este integrarea operaţională OpenCode.
Nu modifică niciun fişier din NX-E1. NEXUS rămâne local şi privat.

Instalare: închide NEXUS, opreşte Autopilot, fă backup şi verifică manifestul.
Dacă ai instalat deja NX-E1, cele 20 de fişiere din manifestul NX-E1 trebuie
să aibă hashurile respective. Dacă nu ai instalat NX-E1, verifică hashurile
baseline ale fişierelor existente înainte de a extrage patchul cumulativ.
Nu suprascrie schimbări locale neprevăzute. Nu necesită reload în Brave.

Utilizare din rădăcina aplicaţiei (Windows):
  py -3 nexus_executor_fixture.py

Acesta afişează identificatorul şi SHA-256 al fixture-ului. Copiază DOAR
qualification/nx_e2/input într-un director temporar separat pentru proba
manuală a executantului. TASK.txt şi sample.py sunt date sintetice.
Nu include evaluatorul, testele, cheile, configuraţia sau codul privat în
contextul probei. Transmite şi hashul baseline afişat de utilitar.
Salvează răspunsul JSON al candidatului separat, fără a executa codul propus.
Apoi, din rădăcina NEXUS, verifică manual fişierul explicit:
  py -3 nexus_executor_fixture.py --grade C:\cale\rezultat_sintetic.json

Scor 0–5: identitate, citirea codului original, corecţie, implementare,
cazuri de test. Validarea sursei este statică, prin compararea AST cu forme
canonice restrânse (alte implementări corecte pot necesita evaluare manuală).
Hashurile identifică numai conţinutul, nu provenienţa modelului. Un scor 5/5
nu dovedeşte execuţie reală, acces la fişiere, testare dinamică, izolare OS,
competenţă generală, facturare gratuită sau calificare operaţională.

Testare locală:
  py -3 -m unittest -v test_executor_fixture
  py -3 -m unittest -q test_cco_continuity test_cco_evidence test_cco_review test_cco_outcomes test_cco_deferred_integrity test_cco_archive_reopen test_cco_local_inspection test_cco_local_recovery test_provider_qualification test_executor_fixture

Rezultate în mediul de construcţie Linux: 14 teste noi PASS, 90 total PASS.
Niciun apel API real; OpenCode nu a fost instalat sau lansat. Nu s-au rulat
misiuni reale, codul candidat, teste Qt/Windows ori probe de izolare OS.
Rutarea, permisiunile, Browser Bridge şi furnizorul activ rămân neschimbate.

Rămân: instalare/verificare manuală OpenCode, probă reală autorizată cu date
sintetice, validarea confidenţialităţii şi a cotei, calificarea efectivă a
executanţilor. Nu se activează automat nicio alternativă. CCO-09 şi
reconcilierea rapoartelor reale rămân neconfirmate.
