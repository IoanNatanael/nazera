# Rezultat proiect cercetare · diagnostic G3-PLC (NZ678)

Preview static separat, fără server, cont sau AI. Contractul existent
RESEARCH/NZ527 rămâne neschimbat: acesta califică un set exact de
artefacte bibliografice și nu poate fi reutilizat drept execuție NZ674.

Din rădăcina distribuției verificate, POSIX, utilizator obișnuit:

```sh
python -I -S -B tools/operator_rehearsal/controlled_diagnostic_result_preview.py > nazera-diagnostic.html
```

Dacă rezultatul comenzii este zero, deschide HTML-ul autonom (și pe
Windows după copiere). Selectează **Atlas → Diagnostic G3-PLC →
Verifică raportul selectat**.

Generatorul verifică SHA-256 al sursei NZ674 și execută experimentul
offline efectiv. Output-ul trebuie să coincidă byte-for-byte cu raportul
comis. Raportul generat este scris doar în rădăcina sintetică temporară
și recitit prin adaptorul protejat de fișiere al proiectului și
conversației reale din fixture. După închiderea fixture-ului, preview-ul
reprezintă doar un snapshot; UI nu pretinde o misiune de producție.

Verificarea manuală folosește WebCrypto SHA-256, verifică dimensiunea
și identitatea exactă a raportului, afișează SHA-256 sursă/raport/holdout
și literalul raportului. Se anulează la schimbarea proiectului,
conversației, generației/sesiunii, vizibilității sau STOP local.
Nu adaugă endpoint, START, cereri de rețea ori import/export de date reale.

Concluzia verificată este **NECONFIRMAT**: 149/200 (74,5%) → 159/200
(79,5%), +5 pp ca estimare punctuală; IC95% −1,5…+10,5 pp include zero.
Recall congestie scade 95% → 60%, iar acoperirea 87,5% → 80,5%.
Sunt loguri dimensionless sintetice; nu există măsurătoare fizică,
stack PLC, PDR, latență, transmitere sau generalizare hardware.
Rezultatul nu dovedește o îmbunătățire.

Teste:

```sh
node --test tests/test_controlled_diagnostic_result_preview.cjs tests/test_controlled_project_visual_preview.cjs
python -B -m unittest discover -s tests -p test_nz674_diagnostic_experiment.py -v
```

DOM simulat cu WebCrypto real; browserul fizic și runtime-ul NAZERA rămân
necalificate. Nu introduce date personale: fișierul include ambele
proiecte sintetice, iar separarea afișajului nu este izolare nativă.
