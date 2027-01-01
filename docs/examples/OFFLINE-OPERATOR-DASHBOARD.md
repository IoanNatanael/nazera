# NAZERA · centru operator offline (NZ694)

Un singur index HTML, cu toate paginile locale într-o arhivă ZIP. Nu este
instalatorul sau runtime-ul NAZERA: START rămâne HOLD, nu există conturi,
modele, API, plăți, browsere pornite sau autoritate operațională.

Din checkout-ul verificat, pe POSIX, utilizator obișnuit, CPython 3.12+:

```sh
python -I -S -B tools/operator_rehearsal/operator_dashboard_index.py
```

Comanda execută generatoarele existente în copii de proces separate,
cu director privat, mediu minim, audit deny-effect fără procese copil
sau rețea, deadline și ieșiri bounded. Creează un folder nou privat
în `/tmp` și afișează calea către index, ZIP și SHA-256 al arhivei.
Descarcă/copiază ZIP-ul, extrage-l pe laptop și deschide `index.html`.
Păstrează paginile în același folder: toate legăturile sunt relative.
Nu este necesar serverul și nu este deschis browserul automat.

**Pagini:**

1. Proiecte și memorie: preview NZ654 din proiecte sintetice efective,
   fără salvare reală din HTML.
2. Diagnostic G3-PLC: NZ678 din experimentul efectiv reprodus și
   readback-ul protejat de fișier; rezultat NECONFIRMAT, hardware NOT_RUN.
3. Director LOCAL: obiectul NZ679 PREPARED_NOT_SENT și citirea autorizată
   separat prin NZ686, cu metadata de buget/context, fără prompt sau
   răspuns AI. Pagina statică nu mai are o conexiune la fixture.
4. Memorie hibridă V3: sumar efectiv NZ729 (fapte, analogii, ⭐, dovezi,
   limite) și starea probei complete NZ730. Implicit proba completă este
   **NOT_RUN**, nu PASS.
5. Buget adaptiv: NZ690, registrul sintetic real 2→5/6 și estimatorul
   istoric, fără cote live sau admitere.
6. Pregătirea pornirii: NZ681; implicit, **exemple sintetice** marcate
   clar, fără observație Windows reală.

Pentru ca pagina V3 să includă rezultatul **efectiv** al probei complete
NZ730, alege explicit:

```sh
python3 -I -S -B tools/operator_rehearsal/operator_dashboard_index.py --memory-trial
```

Această opțiune execută runnerul fixat, neschimbat, cu propriile procese
private și limite; poate dura câteva minute. Nu execută nimic din HTML.
Dashboardul afișează PASS 4/4 numai după markerul complet verificat;
un rezultat incomplet/invalid oprește generarea fără reluare automată.
După PASS, următorul pas rămâne preflight Windows nativ, nu START.
Poți combina în ordinea `--readiness-json --memory-trial` dacă ai
rapoartele originare. Implicit dashboardul nu rerulează proba completă.

Dacă deții JSON-urile originale produse de preflight-urile NZ653 și
NZ656, poți furniza explicit pe stdin un obiect JSON cu exact două chei
`linux` și `windows` (valorile sunt rapoartele originale), fără
a transmite căi private:

```sh
python -I -S -B tools/operator_rehearsal/operator_dashboard_index.py --readiness-json < readiness-pair.json
```

Schema/pinii/vocabularul sunt verificate prin afișajul NZ681. Nu se
autentifică observația retrospectivă și nu există o promisiune de
actualitate. Nu se rulează preflight-ul în dashboard. Windows nativ
nu devine calificat pe Linux. Urmează instrucțiunile din
`CURRENT-READINESS-VIEW.md` pentru măsurarea originară într-o consolă
Windows interactivă.

Paginile autonome sunt verificate la CSP exact pentru stil/script,
fără resurse externe sau alte legături; manifestul conține numai
nume relative, dimensiuni și SHA-256 ale artefactelor. Nu se reproduce
un prompt, corp de request, dovadă privată, identitate de cont sau
token de sesiune real. Preview-urile interactive existente conțin
doar identități și date **sintetice** în snapshotul local, neafișate.
Datele sintetice dintre proiecte sunt în același fișier, nu izolare
nativă. Verificarea unor surse fixate nu este o semnătură a întregului
checkout; rulează numai din distribuția verificată și de încredere.

Test:

```sh
umask 077
python -B -m unittest discover -s tests -p test_operator_dashboard_index.py -v
```

Testul generează efectiv paginile, validează arhiva și manifestul,
respinge intrările necunoscute/resursele externe și verifică sumarul
Directorului. Nu califică browserul fizic, runtime-ul sau START.
